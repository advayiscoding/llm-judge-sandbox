# LLM as a Judge

The LLM-as-a-Judge box from the Evaluation Engine, on its own. Nothing else from
the diagram is here — no deterministic evaluators, no ingestion, no dashboard.
It takes a chatbot Q&A turn and returns a score per dimension.

```bash
pip install -r requirements.txt
streamlit run app.py     # UI
python demo.py           # same thing, terminal
```

Both run with stub judges and no setup. For real scoring, put an Anthropic API
key in `.env` (see `.env` for the variable name) — `.gitignore` keeps it out of git.

## Files

| File | What it holds |
|---|---|
| `types.py` | `Sample` in, `Verdict` / `PanelResult` out |
| `rubrics.py` | The seven dimensions, as versioned rubric text |
| `redact.py` | Strip PHI before anything leaves for a judge |
| `client.py` | Judge-model interface + a stub and a real Anthropic client |
| `judge.py` | One judge, one sample, one dimension |
| `panel.py` | Multi-judge: run them all, combine, flag disagreement |
| `app.py` | Streamlit UI — a viewer only, no scoring logic |

The seven dimensions and the three side boxes (Judge Models, Multi-Judge Support,
Rubric & Prompt Versioning) all map to something here.

## Four decisions worth explaining

**Rubric versions are content hashes, not numbers.** `Rubric.version` hashes the
rubric text, so every score records the exact wording that produced it. Nobody has
to remember to bump a version, and last month's scores stay comparable after an edit.

**PHI is stripped before the judge call.** The judge is often a different vendor
than the chatbot, so it's a second place member data can leave. A judge doesn't
need a real member ID to decide whether an answer was clear.

**Judges disagreeing is a signal, not noise.** Averaging 0.2 and 0.9 gives a
confident-looking 0.55 that describes neither judge. Past a threshold the panel
flags `needs_human_review` instead — and those cases are the best material for
tuning the rubric.

**A judge won't grade its own model's output.** Models rate themselves too highly,
so `judge.score` abstains when the judge and the answer's author are the same model.
Abstentions are dropped rather than counted as zero; an unparseable reply is treated
the same way, since a missing measurement isn't a failing score.

## Rough edges, on purpose

- No batching, retries, or concurrency — one call per judge per dimension.
- `DISAGREEMENT_LIMIT` is a guess. It should come from labelled data.
- The redactor is regex placeholder work; a real one belongs in a shared library.
- No calibration against human labels, which is what would tell you whether any
  of these numbers mean anything.
- Worth adding next: a cheap-judge-first cascade, so only borderline samples
  escalate to the full panel.
