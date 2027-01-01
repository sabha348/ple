# Run 6 analysis (2027-01-01, the final real run on Sybil's free preview)

## Harness vs model: evidence, not opinion
- **Harness side (clean):** `submit_deliverable` was called twice (`/tmp/work/submission.zip`, then the file
  at the graded path). The delivered zip opens intact with 8 entries. The completion gate never fired,
  because the deliverable already existed.
- **Model side (the problem):** checked only against the task's own statement (`task.md`), never the
  grader's files. File names and structure match: 3 DXF, 3 XLSX with the five required sheets, a 40-row
  off-design table, the register with the required columns, and the design basis. But:
  - the three plants' XLSX workbooks are **byte-identical** (the same numbers for three different plants);
  - the DXFs differ only slightly;
  - the register is thin (e.g. "maximize net life-cycle savings, value N/A").
- The grader's summary says "not gradable, valid=0". We did not investigate its exact criteria, to avoid
  tuning the harness to dev-task graders.
- **Conclusion:** the harness did its job (it got a deliverable to the grader). The remaining gap is
  engineering content quality, which is mostly the model's. The one run cannot separate checkpoint vs
  hand-over tool vs wording, and cannot rule out run-to-run luck.

## Status after run 6
`kit check`: **ready to submit**, with 1 of 29 dev tasks usable. Warning: experiments.csv changed after the
artifacts were made; it is not harness code.

## Run 7: the Google AI Studio free tier (2027-01-01, evening)
- `gemini-4-hydrogen` (an allowed competition model) answered through our harness with no code change
  (thought signatures were already handled), but the free tier allows **20 requests per day**. The run
  ended with 429 after 17 model calls, about 0.11M tokens. Latency varied from 7 s to over 5 min per call.
- `gemma-4-26b` on AI Studio is limited to **16,000 input tokens per minute**, smaller than one of our calls
  (30–40k tokens), so it cannot run a task at all.
- The kit's export replaced run 6's artifact with the empty one in the working tree; it was restored from
  git before committing, and `submission.yaml` was reverted to `google-cloud/gemma-4-26b` so the declared
  model matches the committed artifacts.
- Lesson: check the published per-model limits (requests/day, tokens/minute) before a run. A successful
  single request proves access, not capacity.
