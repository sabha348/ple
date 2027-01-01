# ADR 0007: Completion gate: check that the deliverable exists before accepting "done"

- **Status:** accepted (2027-01-01). The owner diagnosed the root cause and designed the fix.
- **Context:** in the Gemma 4 E4B local test (run 2), the model zipped its deliverables into a folder it
  made itself (`/tmp/work/output/`), then ended with "packaged into `output/submission.zip`". Score 0:
  nothing at the graded path. The checkpoint's wording (ADR 0005 amendment) did not prevent it.
- **Root cause (owner):** the harness accepted the model's "done" without checking. The model's confusion
  about `output/` and its false report are contributing factors. An instruction is a request; only code
  enforces.
- **Decision:** when the model gives a final answer, the harness reads the deliverable path(s) from the
  instruction's standard preamble ("write your deliverable(s) to `<path>`") and checks them in the task
  container: `test -s` for a file, a non-empty listing for a folder ending in `/`. If any is missing, it
  sends the model back with the exact path, at most `GATE_TRIES=2` times, then accepts whatever it says.
- **Why this is not special-casing:** the same code runs for every task and uses only what the task tells
  any agent. It behaves identically on unseen tasks. No preamble, or a failing check, means no gate (fail
  open).
- **Consequences:** each bounce costs one or more extra model turns. The gate can't judge quality, only
  existence and non-emptiness. It doesn't help when a run is cut off (by the token cap or time), because
  then the model never says "done".
- **Tests:** 10 unit tests (path parsing, a file, a folder, no preamble, fail-open, quoting), plus fake-model
  end-to-end checks 6–7 (names the real path; exactly 2 bounces).
