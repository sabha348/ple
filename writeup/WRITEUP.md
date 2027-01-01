# Keeping a weak model's work gradable: a zero-budget agent harness for PLE

**Entry:** `ple-harness`, model `google-cloud/gemma-4-26b`. Commit: `<final SHA>`.
**Constraint that shaped everything:** zero budget, developed from a phone in a cloud container, using a
provider's free preview (5M input tokens per 24 h), so about one full dev-task run per day.

## 1. The problem we actually had

PLE tasks are long: read dozens of project documents, resolve conflicts, calculate, and deliver files.
Our first runs with the kit's `custom-openai` sample on Gemma 4 26B scored 0. The model did real work,
but **nothing was ever at the graded path**:

- **Run 4:** 71 tool calls, 4.1M input tokens, then the daily token cap hit before any deliverable existed.
- **Run 5:** 144 tool calls, 5.3M tokens, same ending.

Token analysis of run 4's trajectory showed where the budget went: every tool result is re-sent on every
later model call, so a 5k-token `cat` at step 11 costs about 300k tokens over the run, and the 8 largest
results made up 56% of all tool output in the context. So we framed the work as **reliability first**: a
harness whose job is to make sure the model's work becomes a gradable file, and to spend tokens where
they matter.

## 2. What we built (five small layers on the sample)

Each layer is an ADR in `docs/adr/` with the alternatives and risks we considered.

1. **Cap and shorten (ADR 0004).** Results are capped at 8,000 characters (about 2k tokens) when they
   arrive, and results older than the newest 10 are shortened to 400 characters after every turn. The
   sample already had shortening, but it only ran inside compaction at 80k tokens, a trigger the run
   barely reached. A feature whose trigger is never met does nothing.
2. **Saved results (ADR 0005).** Every result over 600 characters is written whole to
   `/tmp/work/out/NNN.txt` in the task container, and its first line names the file, so a shortened
   result can be grepped instead of recomputed.
3. **Checkpoint (ADR 0005).** Every 40 tool calls the harness appends: "if the deliverable is not written
   yet, write a complete first version now and hand it over".
4. **Completion gate (ADR 0007).** When the model says "done", the harness reads the deliverable path from
   the instruction's standard preamble and checks it exists and is non-empty. If not, it sends the model
   back with the exact path, at most twice. The same code runs for every task; no preamble means no gate.
5. **Hand-over tool, `submit_deliverable` (ADR 0008).** The model decides *what* the deliverable is; the
   harness decides *where* it goes, copying the file to the graded path and confirming its size.

## 3. How we tested without tokens

Real-model tokens were the scarce resource, so we tested everything else for free:

- **37 unit tests**, some running real `cp`/`test`/`stat` in a temporary folder.
- **A scripted fake model** (`tools/fake_model`) running through the real evaluator, containers and
  protocol: 8 end-to-end checks (the saved file holds the full output; the checkpoint arrives at 40; the
  gate names the real path; the hand-over lands at the graded path). It caught an integration question
  unit tests could not (do writes to `/tmp/work/out` work in the real task container?) and two bugs in our
  own tests.
- **Small local models on CPU** (llama.cpp), entered honestly as `openai-compatible/<name>` outside the
  repo and never exported as artifacts:
  - Qwen3-4B: the harness was stable for 47 actions. It also exposed a cost we had predicted on paper:
    shortening an old message breaks the prompt cache (llama.cpp reused 38–46% of the prompt instead of
    100%). Shortening in batches every 10 turns cut cache re-reads by 70% over the first 21 calls (one
    run each, with a changed server setup, so this is indicative). It ships as `SHORTEN_EVERY`, default 1,
    because our provider's cap counted cached tokens too.
  - Gemma 4 E4B (same family as our model) followed our workflow far better than Qwen. Then it zipped its
    deliverables into a folder it invented and **reported success that was false**. That single
    observation produced layers 4 and 5.

## 4. Results

| Run | Changes | Input tokens | Ended by | Deliverable at graded path | Score |
|---|---|---|---|---|---|
| 4 | sample + new prompt | 4.1M | token cap | no | 0 |
| 5 | + cap and shorten | 5.3M | token cap | no | 0 |
| 6 | + saved results, checkpoint, gate, hand-over | **3.8M** | **model finished** | **yes (handed over)** | 0 |

In run 6 the model built all eight required files, handed them over with `submit_deliverable`, and the
kit accepted the artifacts. The gate never had to fire. The score is still 0: the grader found the
package not gradable. Checked against the task's own statement (not the grader), the structure was right
but the three plants' workbooks were byte-identical, which is placeholder content. **The harness's job now
works; the engineering content is the model's gap.**

**Limits we want to be honest about:**
- Run 6 changed four things at once, and we have one run of each configuration, so we cannot say which
  layer made the difference, or rule out luck.
- We ran one of 29 dev tasks. There are no cross-model or budget sweeps, because there were no free tokens.
- No model we tested ever read a saved file (0 uses across three models).
- Repeated reads are still high (the same extraction ran 24 times in run 6).
- A run cut off before the model builds anything still scores 0.

## 5. What we would do next

- A **write-early guard** in code for cut-off runs, since the checkpoint is only advice.
- **Self-checks against the task's stated requirements** (for example, "the three plants' numbers must
  differ") as a verification step before the hand-over.
- Understanding *why* models ignore saved files: perhaps a dedicated `recall(n)` tool works better than a
  hint.
- Proper evaluation: all 29 tasks, several runs each, with variance.

## 6. Lessons (owner to write)

<!-- OWNER: 150–250 words in your own voice. Suggested prompts: What surprised you most? Which of your
own decisions are you proudest of (e.g. the hand-over tool), and what did you get wrong and learn
(e.g. checking a hypothesis against the exact evidence)? -->

## 7. Explaining it to a non-engineer (owner to write)

<!-- OWNER: 80–120 words, no technical terms. Explain to the customer paying for this agent why the
harness checks and places the deliverable itself instead of trusting the model's "I'm done". -->

---
*Reproduce:* `eval/run.py <repo> --tasks heat-rejection-life-cycle-cost` at the commit above, with a proxy
serving `gemma-4-26b`. Records: `experiments.csv`, `notes/`, `docs/adr/`.
