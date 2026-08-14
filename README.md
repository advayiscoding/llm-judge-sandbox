# LLM as a Judge — evaluation dashboard

A skeleton for grading chatbot answers against a **source document** that can
change at any time. A foundation model does the grading; nothing here is trained
or fine-tuned. Everything lives on the filesystem — one Markdown document, two
CSVs, no database.

```bash
pip install -r requirements.txt
# put an Anthropic API key in .env — see the variable name there
streamlit run app.py     # the dashboard
python seed_logs.py      # rewrite logs.csv with fresh mock records (optional)
python demo.py           # score one answer in the terminal
python calibration.py    # does the judge still tell good answers from bad ones?
```

The dashboard writes `logs.csv` on first run if it isn't there, so it works
immediately. Nothing calls the API until you press **Evaluate**.

## How it fits together

1. `source_document.md` is the single source of truth — a Plan G coverage summary.
2. `logs.csv` holds the Q&A records to grade: **question, answer, timestamp**.
3. Pressing Evaluate reads the document *at that moment*, sends it to each judge
   with the answer, and appends the scores to `evaluations.csv`.
4. The dashboard reads both CSVs, filters by timestamp, and draws the results.

Replace the document from the sidebar (or edit the file, or delete it) and the
next evaluation uses whatever is there. Delete it entirely and groundedness is
skipped rather than scored zero — there is nothing left to ground against.

## Files

| File | What it holds |
|---|---|
| `source_document.md` | The current source of truth. Swap it whenever |
| `logs.csv` | Q&A records: question, answer, timestamp |
| `evaluations.csv` | Every score written, one row per record × dimension × judge |
| `llm_judge/source.py` | Reads the document from disk, hashes it into a version |
| `llm_judge/store.py` | The two CSVs, plus the time-window filter |
| `llm_judge/types.py` | `Sample` in, `Verdict` / `PanelResult` out |
| `llm_judge/rubrics.py` | The seven dimensions, as versioned rubric text |
| `llm_judge/client.py` | Judge-model interface + the Anthropic client |
| `llm_judge/judge.py` | One judge, one record, one dimension |
| `llm_judge/panel.py` | Multi-judge: run them all, combine, flag disagreement |
| `app.py` | Streamlit dashboard — a viewer only, no scoring logic |
| `charts.py` | The three Altair charts |
| `seed_logs.py` | Mock records, timestamped relative to now |
| `calibration.py` | Grades the grader — run it after editing a rubric |

## Dimensions

Seven per record: correctness, completeness, groundedness, relevance,
hallucination, clarity, instruction adherence. The **overall score** on the
dashboard is their mean. Every score carries the judge's one-line reason.

## Time filtering

Last hour · last 24 hours · last 7 days · last 6 months · all time · custom range.
The filter runs on each record's timestamp, and the headline metrics, both charts
and the record list all describe exactly the set of records inside the window.
The seeded log deliberately spans from twelve minutes ago to eight months ago, so
every preset changes what you see.

## Decisions worth explaining

**The document is read at evaluation time, never cached.** A judge grading
against a stale copy is worse than no judge, because the number still looks fine.

**Every score records both versions that produced it** — a hash of the rubric
text and a hash of the document (`source_version`). The document hash is taken
from the text actually sent to the judge, so it cannot drift from what the judge
saw even if the file changes mid-run. When someone asks why last month's scores
were higher, that pair of hashes is the answer.

**Scores are stored, not recomputed.** Changing the time filter re-reads a CSV;
it does not re-bill the API. Only records with no saved score are sent to a judge.

**Judges disagreeing is a signal, not noise.** Averaging 0.2 and 0.9 gives a
confident-looking 0.55 that describes neither judge. Past a threshold the panel
flags `needs_human_review` instead — and those cases are the best material for
tuning the rubric.

**A judge that can't be parsed abstains instead of scoring zero.** A malformed
reply is a missing measurement, not a failing answer. Abstentions are dropped from
the average rather than dragging it down.

**Each rubric states what it does not cover.** Without that the dimensions bleed
into each other and one flaw gets punished seven times, so the seven scores stop
being independent measurements. This wasn't a guess — see below.

## Grading the grader

An eval tool that returns plausible-looking numbers is indistinguishable from one
that works. `calibration.py` runs three answers of deliberately different quality
through the same rubrics and checks that the scores actually separate.

Measured on the **original, unscoped rubrics** (mean across seven dimensions,
consistent across two runs):

| | GOOD | VAGUE | WRONG |
|---|---|---|---|
| mean score | 0.95 | 0.25 | 0.05 |

Separation is real. But the same run exposed a defect: **VAGUE scored 0.00 on
hallucination** despite inventing nothing — it is incomplete, not fabricated. The
judge was scoring an omission as a hallucination. Clarity did the mirror image,
docking WRONG to 0.15 while calling it "simply worded."

That is what the scoping sentences in `rubrics.py` fix, and `calibration.py`
carries the case as a named regression check. A later run showed the fix only
half worked: Sonnet still scored the vague answer 0.00 on hallucination while
Haiku gave it 1.00. The next step is worked examples in the rubric text rather
than abstract "judge X only" instructions.

## Rough edges, on purpose

- The whole document goes into every prompt. Fine at this size; a real handbook
  would need retrieval, and the judge would grade against the retrieved chunk.
- No batching, retries, or concurrency — one call per judge per dimension. A
  transient API error fails the run.
- `DISAGREEMENT_LIMIT` is a guess. It should come from labelled data.
- `calibration.py` proves the judge discriminates; it does not prove the numbers
  match what a human reviewer would say.
- Scores cluster at the ceiling. The rubrics define only the endpoints; they need
  anchors for the middle of the scale.
- Nothing is redacted before it reaches a judge. Fine for made-up records; real
  member data going to multiple judge vendors would need to address it.
- Re-seeding the log changes every timestamp, and record identity is derived from
  the timestamp, so old scores are cleared with it.
