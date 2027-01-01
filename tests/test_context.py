"""Tests for the token-control changes in serve.py (ADR 0004).

Run: uv run --no-project --with openai --with websockets python -m unittest discover -s tests
"""
import asyncio
import os
import subprocess
import tempfile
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


PREAMBLE = ("You are working in `/filesystem/t`. The project documents are under"
            " `/filesystem/t/` (read `task.md` there first); write your deliverable"
            " to `/filesystem/t/output/submission.zip`. \n\nWrite a first COMPLETE"
            " version of `output/submission.zip` ...")


class DeliverablePaths(unittest.TestCase):

  def test_the_standard_preamble_gives_the_exact_path(self):
    self.assertEqual(serve.deliverable_paths(PREAMBLE), ["/filesystem/t/output/submission.zip"])

  def test_relative_mentions_later_in_the_text_are_ignored(self):
    self.assertNotIn("output/submission.zip", serve.deliverable_paths(PREAMBLE))

  def test_plural_wording_and_folders_are_read(self):
    text = "write your deliverables to `/filesystem/t/output/`."
    self.assertEqual(serve.deliverable_paths(text), ["/filesystem/t/output/"])

  def test_no_preamble_means_no_check(self):
    self.assertEqual(serve.deliverable_paths("Design a pump."), [])
    self.assertEqual(serve.deliverable_paths(None), [])


class GateSession(FakeSession):
  """Answers exec like a shell: exit 0 when the tested path is in `present`."""

  def __init__(self, instruction, present=(), broken=False):
    super().__init__()
    self.instruction, self.present, self.broken = instruction, set(present), broken

  async def exec(self, command, timeout_sec=120):
    if self.broken:
      raise serve.taskbridge.TaskError("container gone")
    self.commands.append(command)
    return {"exit_code": 0 if any(p in command for p in self.present) else 1}


def missing(session):
  a = types.SimpleNamespace(session=session)
  return asyncio.run(serve.Agent.missing_deliverables(a))


class MissingDeliverables(unittest.TestCase):

  def test_an_absent_deliverable_is_reported_with_its_path(self):
    self.assertEqual(missing(GateSession(PREAMBLE)), ["/filesystem/t/output/submission.zip"])

  def test_a_present_deliverable_passes(self):
    s = GateSession(PREAMBLE, present=["/filesystem/t/output/submission.zip"])
    self.assertEqual(missing(s), [])
    self.assertIn("test -s", s.commands[0])

  def test_a_folder_deliverable_is_checked_for_contents(self):
    s = GateSession("write your deliverables to `/filesystem/t/out/`.")
    self.assertEqual(missing(s), ["/filesystem/t/out/"])
    self.assertIn("ls -A", s.commands[0])

  def test_no_preamble_reports_nothing_and_runs_nothing(self):
    s = GateSession("Design a pump.")
    self.assertEqual(missing(s), [])
    self.assertEqual(s.commands, [])

  def test_a_failing_check_fails_open(self):
    self.assertEqual(missing(GateSession(PREAMBLE, broken=True)), [])

  def test_a_path_with_spaces_is_quoted(self):
    s = GateSession("write your deliverable to `/filesystem/my task/a b.zip`.")
    missing(s)
    self.assertIn("'/filesystem/my task/a b.zip'", s.commands[0])


class ShellSession(FakeSession):
  """Runs commands in a real local shell, so cp/test/stat behave for real."""

  def __init__(self, instruction, workdir):
    super().__init__()
    self.instruction, self.workdir = instruction, workdir

  async def exec(self, command, timeout_sec=120):
    r = subprocess.run(["bash", "-c", command], capture_output=True, text=True)
    return {"exit_code": r.returncode, "output": r.stdout + r.stderr}


class SubmitDeliverable(unittest.TestCase):

  def setUp(self):
    self.root = tempfile.mkdtemp()
    self.dest = os.path.join(self.root, "task", "output", "submission.zip")
    self.built = os.path.join(self.root, "work", "submission.zip")
    os.makedirs(os.path.dirname(self.built))
    with open(self.built, "w") as f:
      f.write("zipdata")

  def submit(self, instruction, path):
    session = ShellSession(instruction, os.path.join(self.root, "task"))
    a = types.SimpleNamespace(session=session)
    a.path = lambda p: serve.Agent.path(a, p)
    return asyncio.run(serve.Agent.submit_deliverable(a, path))

  def preamble(self, dest):
    return f"... write your deliverable to `{dest}`. ..."

  def test_the_file_is_copied_to_the_graded_path_and_confirmed(self):
    out = self.submit(self.preamble(self.dest), self.built)
    self.assertTrue(out.startswith(f"submitted: {self.dest} (7 bytes)"), out)
    with open(self.dest) as f:
      self.assertEqual(f.read(), "zipdata")

  def test_resubmitting_replaces_the_graded_file(self):
    self.submit(self.preamble(self.dest), self.built)
    with open(self.built, "w") as f:
      f.write("better zipdata")
    self.submit(self.preamble(self.dest), self.built)
    with open(self.dest) as f:
      self.assertEqual(f.read(), "better zipdata")

  def test_a_missing_file_is_an_error_and_nothing_is_written(self):
    out = self.submit(self.preamble(self.dest), "/nope/missing.zip")
    self.assertTrue(out.startswith("error:"), out)
    self.assertFalse(os.path.exists(self.dest))

  def test_an_empty_file_is_refused(self):
    open(self.built, "w").close()
    self.assertTrue(self.submit(self.preamble(self.dest), self.built).startswith("error:"))

  def test_submitting_the_graded_file_itself_just_confirms_it(self):
    os.makedirs(os.path.dirname(self.dest))
    with open(self.dest, "w") as f:
      f.write("abc")
    self.assertIn("(3 bytes)", self.submit(self.preamble(self.dest), self.dest))

  def test_a_relative_path_is_read_from_the_workdir(self):
    os.makedirs(os.path.join(self.root, "task"))
    with open(os.path.join(self.root, "task", "draft.zip"), "w") as f:
      f.write("rel")
    self.assertIn("(3 bytes)", self.submit(self.preamble(self.dest), "draft.zip"))

  def test_a_folder_deliverable_keeps_the_file_name(self):
    folder = os.path.join(self.root, "task", "out") + "/"
    out = self.submit(f"write your deliverables to `{folder}`.", self.built)
    self.assertTrue(os.path.exists(folder + "submission.zip"), out)

  def test_no_deliverable_path_is_a_clear_error(self):
    out = self.submit("Design a pump.", self.built)
    self.assertTrue(out.startswith("error:") and "none found" in out, out)


if __name__ == "__main__":
  unittest.main()
