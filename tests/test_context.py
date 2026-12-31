"""Tests for the token-control changes in serve.py (ADR 0004).

Run: uv run --no-project --with openai --with websockets python -m unittest discover -s tests
"""
import asyncio
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import serve  # noqa: E402


def conversation(n_results, size=1000, unread_last=0):
  """Builds a message list: one tool call and result per turn.

  The last `unread_last` results come after the final assistant turn, as they
  do when the harness has run tools but not yet sent the results to the model.
  """
  msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
  for i in range(n_results):
    if i < n_results - unread_last or i == n_results - unread_last:
      msgs.append({"role": "assistant", "content": ""})
    msgs.append({"role": "tool", "content": f"{i}:" + "x" * size})
  return msgs


def agent(msgs):
  a = types.SimpleNamespace(messages=msgs)
  a.unread = lambda: serve.Agent.unread(a)
  return a


def drop(a):
  return serve.Agent.drop_old_results(a)


class DropOldResults(unittest.TestCase):

  def test_only_results_older_than_the_newest_ten_are_shortened(self):
    a = agent(conversation(15))
    self.assertEqual(drop(a), 5)
    tools = [m["content"] for m in a.messages if m["role"] == "tool"]
    self.assertTrue(all(serve.OLD_RESULT_NOTE in t for t in tools[:5]))
    self.assertTrue(all(serve.OLD_RESULT_NOTE not in t and len(t) > 1000 for t in tools[5:]))

  def test_the_start_of_an_old_result_is_kept(self):
    a = agent(conversation(15))
    drop(a)
    self.assertTrue(a.messages[3]["content"].startswith("0:xxx"))

  def test_running_twice_changes_nothing_more(self):
    a = agent(conversation(15))
    drop(a)
    before = [m["content"] for m in a.messages]
    self.assertEqual(drop(a), 0)
    self.assertEqual(before, [m["content"] for m in a.messages])

  def test_fewer_results_than_the_window_are_left_alone(self):
    self.assertEqual(drop(agent(conversation(10))), 0)

  def test_short_results_are_left_alone(self):
    self.assertEqual(drop(agent(conversation(15, size=500))), 0)

  def test_unread_results_are_never_shortened(self):
    # 12 results all produced in one turn: none has been seen by the model yet
    a = agent(conversation(12, unread_last=12))
    self.assertEqual(drop(a), 0)


class Clip(unittest.TestCase):

  def test_long_output_is_capped_near_the_limit_keeping_head_and_tail(self):
    text = "HEAD" + "y" * 20_000 + "TAIL"
    out = serve.clip(text)
    self.assertLess(len(out), serve.RESULT_CAP_CHARS + 100)
    self.assertTrue(out.startswith("HEAD") and out.endswith("TAIL"))

  def test_short_output_is_unchanged(self):
    self.assertEqual(serve.clip("ok"), "ok")


class Crossed(unittest.TestCase):

  def test_reaching_the_multiple_counts(self):
    self.assertTrue(serve.crossed(39, 40, 40))

  def test_jumping_over_the_multiple_counts(self):
    self.assertTrue(serve.crossed(39, 41, 40))

  def test_within_one_block_does_not_count(self):
    self.assertFalse(serve.crossed(40, 79, 40))

  def test_every_later_multiple_counts(self):
    self.assertTrue(serve.crossed(79, 80, 40))

  def test_every_one_fires_on_each_turn_that_ran_a_tool(self):
    self.assertTrue(serve.crossed(5, 6, 1))
    self.assertTrue(serve.crossed(5, 8, 1))
    self.assertFalse(serve.crossed(6, 6, 1))

  def test_zero_turns_it_off(self):
    self.assertFalse(serve.crossed(0, 100, 0))


class FakeSession:
  """Stands in for taskbridge.Session: records writes, can be made to fail."""

  def __init__(self, fail=False):
    self.files, self.commands, self.fail, self.logs = {}, [], fail, []

  async def exec(self, command, timeout_sec=120):
    self.commands.append(command)
    return {"exit_code": 0}

  async def write_file(self, path, data, append=False):
    if self.fail:
      raise serve.taskbridge.TaskError("disk full")
    self.files[path] = data
    return len(data)

  async def log(self, text):
    self.logs.append(text)


def keeper(session):
  a = types.SimpleNamespace(session=session, saved=0)
  return lambda text: asyncio.run(serve.Agent.keep(a, text))


class Keep(unittest.TestCase):

  def test_short_results_are_not_saved(self):
    s = FakeSession()
    self.assertEqual(keeper(s)("ok"), "ok")
    self.assertEqual(s.files, {})

  def test_a_long_result_is_saved_whole_and_its_path_heads_the_reply(self):
    s = FakeSession()
    text = "A" * 20_000
    out = keeper(s)(text)
    self.assertEqual(s.files, {"/tmp/work/out/001.txt": text})
    self.assertTrue(out.startswith("[full output saved: /tmp/work/out/001.txt"))
    self.assertLess(len(out), serve.RESULT_CAP_CHARS + 200)

  def test_each_result_gets_its_own_file_and_mkdir_runs_once(self):
    s = FakeSession()
    keep = keeper(s)
    keep("B" * 1000)
    keep("C" * 1000)
    self.assertEqual(sorted(s.files), ["/tmp/work/out/001.txt", "/tmp/work/out/002.txt"])
    self.assertEqual(len(s.commands), 1)

  def test_a_failed_save_still_returns_the_result(self):
    out = keeper(FakeSession(fail=True))("D" * 20_000)
    self.assertNotIn("saved", out.splitlines()[0])
    self.assertTrue(out.startswith("DDD"))

  def test_the_saved_path_survives_later_shortening(self):
    s = FakeSession()
    first = keeper(s)("E" * 5000)
    msgs = [{"role": "assistant", "content": ""}, {"role": "tool", "content": first}]
    for _ in range(serve.KEEP_RECENT_RESULTS):
      msgs += [{"role": "assistant", "content": ""}, {"role": "tool", "content": "x" * 1000}]
    msgs.append({"role": "assistant", "content": ""})
    self.assertEqual(drop(agent(msgs)), 1)
    self.assertIn("/tmp/work/out/001.txt", msgs[1]["content"])


if __name__ == "__main__":
  unittest.main()
