"""Evaluation dashboard: `streamlit run app.py`.

A viewer over llm_judge — no scoring logic lives here. It reads the Q&A log and
the saved evaluations from disk, filters them by time, and calls the judge panel
for records that have not been scored yet.
"""

import os
from datetime import datetime, timedelta

import streamlit as st

import charts
from llm_judge import Sample, judge_sample, source, store
from llm_judge.client import AnthropicClient
from llm_judge.rubrics import rubrics_for
from seed_logs import write_seed

st.set_page_config(page_title="LLM Judge Dashboard", layout="wide")
st.title("LLM-as-a-Judge — evaluation dashboard")
st.caption(
    "Logged answers scored against the current source document. "
    "Nothing is trained: a foundation model does the grading."
)

# --- Sidebar: the source document, then the judges ---------------------------

with st.sidebar:
    st.header("Source document")

    # Loaded fresh on every rerun, so editing or replacing the file shows up here
    # and in the next evaluation without restarting anything.
    doc = source.load()

    if doc:
        st.success(doc.name)
        st.caption(
            f"version `{doc.version}` · updated "
            f"{doc.updated_at:%b %d, %H:%M} · {len(doc.text):,} characters"
        )
        with st.expander("Preview"):
            st.markdown(doc.text)
    else:
        st.error("No source document. Groundedness will be skipped until there is one.")

    replacement = st.file_uploader("Replace it", type=["md", "txt"])
    if replacement is not None:
        source.save(replacement.getvalue().decode())
        st.rerun()

    st.divider()
    st.header("Judges")

    # Two different model families rather than two versions of one. Same-family
    # judges agree too readily, which makes the disagreement check dead weight.
    JUDGE_MODELS = ["claude-sonnet-5", "claude-haiku-4-5"]

    key = os.environ.get("ANTHROPIC_API_KEY", "")
    has_key = bool(key) and key != "your-api-key-here"

    if has_key:
        st.success("API key found")
    else:
        st.error("No ANTHROPIC_API_KEY — add one to .env to run judges.")

    picked = st.multiselect("Judge models", JUDGE_MODELS, default=JUDGE_MODELS)
    judges = [AnthropicClient(m) for m in picked] if has_key else []
    st.caption("Each judge scores every dimension independently.")

# --- Load the log, seeding it the first time ---------------------------------

if not store.LOGS_PATH.exists():
    write_seed()

logs = store.load_logs()
results = store.load_results()

# --- Time range ---------------------------------------------------------------

WINDOWS: dict[str, timedelta | None] = {
    "Last hour": timedelta(hours=1),
    "Last 24 hours": timedelta(days=1),
    "Last 7 days": timedelta(days=7),
    "Last 6 months": timedelta(days=182),
    "All time": None,
    "Custom range": None,
}

choice = st.radio("Time range", list(WINDOWS), horizontal=True, index=3)
start: datetime | None = None
end: datetime | None = None

if choice == "Custom range":
    default_start = (datetime.now() - timedelta(days=30)).date()
    picked_range = st.date_input(
        "From / to", (default_start, datetime.now().date()), format="YYYY-MM-DD"
    )
    # date_input hands back one date while the user is still picking the second.
    if isinstance(picked_range, tuple) and len(picked_range) == 2:
        start = datetime.combine(picked_range[0], datetime.min.time())
        end = datetime.combine(picked_range[1], datetime.max.time())
else:
    span = WINDOWS[choice]
    start = datetime.now() - span if span else None

window_logs = store.in_window(logs, start, end)

# Filtering results by record rather than by their own timestamp keeps the charts
# and the record list describing exactly the same set of rows.
window_results = results[results["record_id"].isin(window_logs["record_id"])]

# One row per record per dimension: panel_score is repeated on each judge's row,
# so averaging the raw rows would weight dimensions by how many judges scored them.
panel_rows = window_results.drop_duplicates(subset=["record_id", "dimension"])

per_record = (
    panel_rows.groupby("record_id", as_index=False)
    .agg(score=("panel_score", "mean"), timestamp=("timestamp", "first"))
    .merge(logs[["record_id", "question"]], on="record_id", how="left")
    .sort_values("timestamp")
)

st.caption(
    f"{len(window_logs)} of {len(logs)} logged records in range"
    + (f" · {start:%b %d, %H:%M} onwards" if start else "")
)

# --- Headline numbers ----------------------------------------------------------

scored = len(per_record)
flagged = int(panel_rows["needs_human_review"].sum()) if not panel_rows.empty else 0

a, b, c, d = st.columns(4)
a.metric("Records in range", len(window_logs))
b.metric("Evaluated", f"{scored} / {len(window_logs)}")
c.metric("Mean overall score", f"{per_record['score'].mean():.2f}" if scored else "—")
d.metric("Dimensions flagged", flagged, help="Judges disagreed enough to need a human")

# --- Run the judge on anything unscored ---------------------------------------

# Checked against every saved result, not just the window, so narrowing the range
# never re-bills a record that has already been scored.
pending = window_logs[~window_logs["record_id"].isin(results["record_id"])]
n_dimensions = len(rubrics_for(has_context=doc is not None))
n_calls = len(pending) * len(judges) * n_dimensions

if not pending.empty:
    st.info(
        f"{len(pending)} record(s) in this range have not been evaluated — "
        f"{len(pending)} × {len(judges)} judges × {n_dimensions} dimensions "
        f"= **{n_calls} API calls**."
    )

if st.button(
    f"Evaluate {len(pending)} record(s)",
    type="primary",
    disabled=pending.empty or not judges,
):
    # Read the document here, at evaluation time, rather than reusing anything
    # cached: whatever is on disk right now is what these scores mean.
    current = source.load()
    document = current.text if current else ""
    progress = st.progress(0.0, text="Scoring...")

    for i, (_, record) in enumerate(pending.iterrows(), start=1):
        sample = Sample(str(record["question"]), str(record["answer"]), document)
        panel = judge_sample(sample, judges)

        store.append_results(
            [
                {
                    "record_id": record["record_id"],
                    "timestamp": record["timestamp"].isoformat(timespec="seconds"),
                    "dimension": result.dimension,
                    "judge_model_id": verdict.judge_model_id,
                    "score": verdict.score,
                    "reason": verdict.reason,
                    "abstained": verdict.abstained,
                    "panel_score": result.score,
                    "needs_human_review": result.needs_human_review,
                    "review_reason": result.review_reason,
                    "rubric_version": verdict.rubric_version,
                    "source_version": verdict.source_version,
                    "evaluated_at": datetime.now().isoformat(timespec="seconds"),
                }
                for result in panel
                for verdict in result.verdicts
            ]
        )
        progress.progress(i / len(pending), text=f"Record {i} of {len(pending)}")

    progress.empty()
    st.rerun()

st.divider()

# --- Charts --------------------------------------------------------------------

if panel_rows.empty:
    st.info("Nothing scored in this range yet.")
else:
    left, right = st.columns(2)
    with left:
        st.subheader("Score by dimension")
        st.altair_chart(charts.dimension_chart(panel_rows), width="stretch")
    with right:
        st.subheader("Overall score over time")
        st.altair_chart(charts.trend_chart(per_record), width="stretch")

# --- Per-record detail ---------------------------------------------------------

st.subheader("Records")

# Streamlit renders a collapsed expander's contents anyway, so every record here
# costs a chart whether or not anyone opens it. Cap the list rather than let a
# wide window quietly draw hundreds of them.
RECORD_LIMIT = 25
shown = window_logs.head(RECORD_LIMIT)
if len(window_logs) > RECORD_LIMIT:
    st.caption(f"Showing the {RECORD_LIMIT} most recent of {len(window_logs)}.")

overall_by_record = dict(zip(per_record["record_id"], per_record["score"]))

for _, record in shown.iterrows():
    overall = overall_by_record.get(record["record_id"])
    heading = (
        f"{record['timestamp']:%b %d, %H:%M}  ·  "
        f"{'overall ' + format(overall, '.2f') if overall is not None else 'not evaluated'}"
        f"  ·  {record['question']}"
    )

    with st.expander(heading):
        st.write(f"**Q** {record['question']}")
        st.write(f"**A** {record['answer']}")

        rows = window_results[window_results["record_id"] == record["record_id"]]
        if rows.empty:
            st.caption("No scores yet — press Evaluate above.")
            continue

        st.altair_chart(charts.record_chart(rows), width="stretch")

        for dimension in charts.DIMENSION_ORDER:
            scores = rows[rows["dimension"] == dimension]
            if scores.empty:
                continue

            panel = scores.iloc[0]
            st.write(f"**{dimension}** — {panel['panel_score']:.2f}")
            if panel["needs_human_review"]:
                st.warning(panel["review_reason"], icon="⚠️")

            # A score with no stated reason is not reviewable, which is the whole
            # point of an eval tool.
            for _, verdict in scores.iterrows():
                tag = "abstained" if verdict["abstained"] else f"{verdict['score']:.2f}"
                st.caption(
                    f"`{verdict['judge_model_id']}` **{tag}** — {verdict['reason']}"
                )

        # Which rubric wording and which document revision produced these numbers.
        st.caption(
            f"rubrics `{rows.iloc[0]['rubric_version']}` · "
            f"source document `{rows.iloc[0]['source_version']}`"
        )

# --- Add a record --------------------------------------------------------------

EXAMPLES = {
    "Good answer": "A specialist visit is a $40 copay and no referral is needed.",
    "Wrong answer": "Specialist visits are free and your deductible is already met.",
}

with st.expander("Log a new question and answer"):
    st.caption("Timestamped now, so it lands in the Last hour window.")

    preset = st.radio("Example", list(EXAMPLES), horizontal=True)
    question = st.text_input(
        "Question", "What is my copay for a specialist visit?", key=f"q-{preset}"
    )
    answer = st.text_area("Answer", EXAMPLES[preset], height=90, key=f"a-{preset}")

    if st.button("Add to log", disabled=not question.strip() or not answer.strip()):
        store.append_log(question.strip(), answer.strip())
        st.rerun()

with st.sidebar:
    st.divider()
    with st.expander("Data files"):
        st.caption(f"log: `{store.LOGS_PATH.name}` · scores: `{store.RESULTS_PATH.name}`")
        # Reseeding rewrites the timestamps, which changes every record_id, so the
        # saved scores no longer match anything and are cleared with it.
        if st.button("Reload sample data"):
            write_seed()
            store.RESULTS_PATH.unlink(missing_ok=True)
            st.rerun()
