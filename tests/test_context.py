"""Tests for the token-control changes in serve.py (ADR 0004).

Run: uv run --no-project --with openai --with websockets python -m unittest discover -s tests
"""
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


if __name__ == "__main__":
  unittest.main()
