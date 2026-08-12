# LLM as a Judge

The LLM-as-a-Judge box from the Evaluation Engine, on its own. Nothing else from
the diagram is here — no deterministic evaluators, no ingestion, no dashboard.
It takes a chatbot Q&A turn and returns a score per dimension.

```bash
pip install -r requirements.txt
# put an Anthropic API key in .env — see the variable name there
streamlit run app.py     # UI
python demo.py           # same thing, terminal
python calibration.py    # does the judge still tell good answers from bad ones?
```

An API key is required; both entry points call Claude for every score.
`.gitignore` keeps `.env` out of git.

## Files

| File | What it holds |
|---|---|
| `types.py` | `Sample` in, `Verdict` / `PanelResult` out |
| `rubrics.py` | The seven dimensions, as versioned rubric text |
| `client.py` | Judge-model interface + the Anthropic client |
| `judge.py` | One judge, one sample, one dimension |
| `panel.py` | Multi-judge: run them all, combine, flag disagreement |
| `app.py` | Streamlit UI — a viewer only, no scoring logic |
| `calibration.py` | Grades the grader — run it after editing a rubric |
| `samples.csv` | Five rows for the app's batch mode; also the download in the UI |

The seven dimensions and the three side boxes (Judge Models, Multi-Judge Support,
Rubric & Prompt Versioning) all map to something here.

## Decisions worth explaining

**Rubric versions are content hashes, not numbers.** `Rubric.version` hashes the
rubric text, so every score records the exact wording that produced it. Nobody has
to remember to bump a version, and last month's scores stay comparable after an edit.

**Judges disagreeing is a signal, not noise.** Averaging 0.2 and 0.9 gives a
confident-looking 0.55 that describes neither judge. Past a threshold the panel
flags `needs_human_review` instead — and those cases are the best material for
tuning the rubric.

**A judge that can't be parsed abstains instead of scoring zero.** A malformed
reply is a missing measurement, not a failing answer. Abstentions are dropped from
the average rather than dragging it down.

**Groundedness is skipped when there is no context** — there's nothing to ground
against, and scoring it anyway would invent a number.

**Each rubric states what it does not cover.** Without that, the dimensions bleed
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

That is what the scoping sentences in `rubrics.py` fix. `calibration.py` now
carries that case as a named regression check, so a future rubric edit that
reintroduces the bleed gets caught instead of silently shipping.

**The fix has not been re-measured yet** — the numbers above are pre-fix. Running
`calibration.py` is what confirms the hallucination score on VAGUE has recovered.

## Rough edges, on purpose

- No batching, retries, or concurrency — one call per judge per dimension.
- `DISAGREEMENT_LIMIT` is a guess. It should come from labelled data.
- `calibration.py` checks the judge against *hand-written* good and bad answers,
  not against human scores. It proves the judge discriminates; it does not prove
  the numbers match what a human reviewer would say.
- Scores cluster at the ceiling — GOOD hit 1.00 on four of seven dimensions, which
  leaves no room to detect improvement. The rubrics define only the endpoints; they
  need anchors for the middle of the scale.
- Nothing is redacted before it reaches a judge. Fine for made-up samples; a real
  deployment sending member data to multiple judge vendors would need to address it.
- Worth adding next: a cheap-judge-first cascade, so only borderline samples
  escalate to the full panel.
