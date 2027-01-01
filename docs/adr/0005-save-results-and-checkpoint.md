# ADR 0005: Save long results to files, and add a deliverable checkpoint every 40 tool calls

- **Status:** accepted (2026-12-31). The design is the owner's; it was implemented together.
- **Context:** run 5 (ADR 0004) cut tokens per call by 35% (57k to 37k), but tool calls doubled (71 to 144),
  so the total rose to 5.3M and hit the free cap with no deliverable. Shortened results said "run the tool
  again if needed", and the model did: the same docx extraction ran 26 times. It ignored the prompt's
  "complete first version within ~40 tool calls" and first wrote a file at step 111.
- **Root cause (owner's analysis):** the deliverable deadline was only requested in the prompt; nothing
  in the harness enforced it. The re-reads and the token cap were contributing factors and the trigger.
- **Alternatives:** keep results longer (this undoes ADR 0004); stronger prompt wording (still not
  enforced); summarising notes (these can lose exact values); stopping the run at N calls (this may stop
  a good run); detecting repeated commands (more complex, and may block legitimate reruns).
- **Decision:**
  1. `Agent.keep()`: any result over 600 characters is saved whole to `/tmp/work/out/NNN.txt` in the
     task container, and its first line names the file. Shortening keeps the first 400 characters, so the
     path survives. The note now says to grep the file instead of re-running.
  2. Every `CHECKPOINT_CALLS=40` tool calls, a generic reminder is appended to the last tool result: "if
     the deliverable is not written yet, write a complete first version now". It names no task or file.
- **Consequences:** recovering forgotten output costs a cheap grep instead of a re-extraction. The
  reminder repeats at 80, 120 and so on, which is harmless once the deliverable exists. Each saved result
  costs one extra write request but no tokens.
- **Risks:** a rushed first deliverable may be wrong, but it can be overwritten later, and something
  scores more than nothing. The model may ignore the reminder too; that is a soft enforcement, and the hard
  version (refusing to continue) was rejected for now. Writes to `/tmp/work/out` are untested against the
  real evaluator until the next run.
- **Success criterion:** a deliverable exists before 5M tokens, and fewer repeated reads than run 5.

## Amendment (2027-01-01): the checkpoint names the deliverable path
In the Gemma 4 E4B local test, the model built its deliverables in `/tmp/work` and hadn't yet copied them
to the task's output path. A cut-off run would have left nothing graded. The checkpoint now says to write
"at the exact path the task names for it (files left in /tmp/work are not graded)". It still names no
task or file. This was the owner's choice. **Trade-off:** the final real run now changes two things at
once compared with run 5 (ADR 0005 plus this wording), so a success can't be attributed to either alone.
