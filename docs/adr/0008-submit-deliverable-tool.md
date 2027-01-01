# ADR 0008: `submit_deliverable` tool: the model hands over, the harness places

- **Status:** accepted (2027-01-01). The design is the owner's.
- **Context:** the E4B local test built a correct-looking `submission.zip` in a folder it invented, then
  claimed success. The completion gate (ADR 0007) catches a false "done" but relies on the model writing
  to the right path.
- **Owner's design:** the model decides *what* the deliverable is and hands the file to the harness; the
  harness decides *where* it goes. It copies the file to the instruction's deliverable path, checks it
  is non-empty, and reports the path and size.
- **Alternatives:** a harness "rescue" that copies any same-named file from scratch space (it guesses,
  and may pick a stale file); prompt wording only (already failed twice); the harness writing the
  content itself (it needs task knowledge, which is special-casing).
- **Decision:** a new built-in tool, `submit_deliverable(path)`. Errors it reports: a missing or empty
  file, or the instruction naming no deliverable path or several. For a folder deliverable, the file name
  is kept. The checkpoint and gate messages now point to the tool. Writing to the path directly still
  works.
- **Consequences:** path confusion can no longer lose the work, if the model uses the tool. About 100
  more tokens per call for the tool description.
- **Risks:** models may ignore a new tool (both small models ignored the saved-file hint). The gate stays
  as a safety net. This is the fourth change since run 5, and it has not been tested with a real model.
- **Tests:** 8 unit tests that run real `cp`/`test`/`stat` in a temporary folder; fake end-to-end checks
  6–8, where the evaluator captured the file at the graded path.
