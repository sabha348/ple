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
