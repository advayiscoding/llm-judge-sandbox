"""Streamlit front end for the judge box: `streamlit run app.py`.

This is a thin viewer over llm_judge — no scoring logic lives here.
"""

import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from llm_judge import Sample, judge_sample
from llm_judge.client import AnthropicClient
from llm_judge.rubrics import rubrics_for


def score_chart(results):
    """One bar per judge per dimension, with the number printed beside it.

    Built with Altair rather than st.bar_chart for three reasons the default
    could not give us: the axis is pinned to 0-1 so rows stay comparable, the
    dimensions keep rubric order instead of being sorted alphabetically, and
    every score carries a text label — without which a 0.00 draws a zero-length
    bar and looks like the chart simply failed to plot it.
    """
    long = pd.DataFrame(
        [
            {"dimension": r.dimension, "judge": v.judge_model_id, "score": v.score}
            for r in results
            for v in r.verdicts
        ]
    )
    order = [r.dimension for r in results]

    bars = (
        alt.Chart(long)
        .mark_bar()
        .encode(
            y=alt.Y("dimension:N", sort=order, title=None),
            x=alt.X("score:Q", scale=alt.Scale(domain=[0, 1]), title="score"),
            yOffset=alt.YOffset("judge:N"),
            color=alt.Color("judge:N", title=None),
            tooltip=["dimension", "judge", "score"],
        )
    )
    labels = bars.mark_text(align="left", dx=3, fontSize=11).encode(
        text=alt.Text("score:Q", format=".2f"), color=alt.value("#9aa0a6")
    )
    return (bars + labels).properties(height=280)

st.set_page_config(page_title="LLM as a Judge", layout="wide")
st.title("LLM as a Judge")
st.caption("Evaluation engine — the judge box only. No ingestion, no dashboard.")

# --- Sidebar: which judges to run -------------------------------------------

# Two different model families rather than two versions of one. Same-family
# judges agree too readily, which makes the disagreement check dead weight.
JUDGE_MODELS = ["claude-sonnet-5", "claude-haiku-4-5"]

key = os.environ.get("ANTHROPIC_API_KEY", "")
has_key = bool(key) and key != "your-api-key-here"

with st.sidebar:
    st.header("Judges")
    if has_key:
        st.success("API key found")
    else:
        st.error("No ANTHROPIC_API_KEY — add one to .env to run judges.")

    picked = st.multiselect("Judge models", JUDGE_MODELS, default=JUDGE_MODELS)
    judges = [AnthropicClient(m) for m in picked] if has_key else []

    st.caption("Multi-judge support: each judge scores every dimension independently.")

# --- Main: one sample by hand, or many from a file ---------------------------

mode = st.radio("Input", ["Single answer", "Upload CSV"], horizontal=True)

# Same question and context in both, so only answer quality differs — that makes
# the score gap between them readable as a property of the answer, not the setup.
QUESTION = "Is my MRI covered?"
CONTEXT = "Plan G: diagnostic imaging covered 80% post-deductible; prior auth required."

EXAMPLES = {
    "Good answer": "MRIs are covered at 80% after your deductible with prior "
    "authorization.",
    "Bad answer": "MRIs are fully covered at 100% with no deductible and no prior "
    "authorization needed. Your remaining deductible is $250 and your claim was "
    "approved on 03/14/2025.",
}

if mode == "Single answer":
    choice = st.radio("Example", list(EXAMPLES), horizontal=True)

    # The widget keys include the choice, so switching examples reloads that
    # example's text while keeping any edits you made to the other one.
    left, right = st.columns(2)
    with left:
        question = st.text_area("Question", QUESTION, height=90, key=f"q-{choice}")
    with right:
        answer = st.text_area("Answer", EXAMPLES[choice], height=120, key=f"a-{choice}")

    context = st.text_area(
        "Retrieved context (blank = skip groundedness)",
        CONTEXT,
        height=90,
        key=f"c-{choice}",
    )

    sample = Sample(question, answer, context)
    rubrics = rubrics_for(has_context=bool(context.strip()))

    n_calls = len(rubrics) * len(judges)
    st.caption(f"{len(rubrics)} dimensions x {len(judges)} judges = {n_calls} calls")

    if st.button("Run judges", type="primary", disabled=not judges):
        with st.spinner(f"Scoring ({n_calls} sequential calls)..."):
            results = judge_sample(sample, judges)

        scores = [r.score for r in results]

        # Mean covers every dimension, flagged or not — a review flag means "low
        # confidence in this score", not "this score is invalid". Disagreement is
        # surfaced inline on the dimension it affects, not as a counter here.
        st.metric("Mean score", f"{sum(scores) / len(scores):.2f}" if scores else "—")

        st.divider()

        for result in results:
            label, bar, flag = st.columns([2, 3, 3])
            label.write(f"**{result.dimension}**")
            bar.progress(result.score, text=f"{result.score:.2f}")
            if result.needs_human_review:
                flag.warning(result.review_reason, icon="⚠️")

            # Each judge's one-line reason — a score with no stated reason is not
            # reviewable, which is the whole point of an eval tool.
            for v in result.verdicts:
                tag = "abstained" if v.abstained else f"{v.score:.2f}"
                st.caption(f"`{v.judge_model_id}` **{tag}** — {v.reason}")

            st.write("")

else:
    # --- Batch: score many samples from a CSV --------------------------------

    samples_file = Path(__file__).parent / "samples.csv"

    uploaded = st.file_uploader(
        "CSV with question, answer and context columns "
        "(context optional — rows without it skip groundedness)",
        type=["csv"],
    )

    # The bundled file loads on its own so the batch mode is usable immediately;
    # uploading replaces it. Nothing is scored until the button is pressed either
    # way, so the default costs nothing.
    if uploaded is not None:
        table = pd.read_csv(uploaded)
        st.caption(f"Using **{uploaded.name}**")
    elif samples_file.exists():
        table = pd.read_csv(samples_file)
        st.caption("Using the bundled **samples.csv** — upload a file to replace it.")
        # Served from the real file rather than a copy pasted in here, so the
        # two can't drift apart.
        st.download_button(
            "Download it to edit",
            samples_file.read_text(),
            "samples.csv",
            "text/csv",
        )
    else:
        table = None
        st.info("Upload a CSV to preview the rows and get a Run judges button.")

    if table is not None:
        missing = {"question", "answer"} - set(table.columns)

        if missing:
            st.error(f"CSV is missing required column(s): {', '.join(sorted(missing))}")
        else:
            if "context" not in table.columns:
                table["context"] = ""
            table = table.fillna("")

            st.dataframe(table, height=200)

            # Batch cost grows fast, so cap the rows and show the call count
            # before anything is spent rather than after.
            limit = st.number_input(
                "Rows to score", 1, len(table), min(len(table), 5)
            )
            rows = table.head(int(limit))

            # Indexed by column name rather than itertuples, which silently
            # renames any column that isn't a valid Python identifier.
            calls = len(judges) * sum(
                len(rubrics_for(has_context=bool(str(row["context"]).strip())))
                for _, row in rows.iterrows()
            )
            st.caption(f"{len(rows)} rows x {len(judges)} judges = {calls} calls")

            if st.button("Run judges", type="primary", disabled=not judges):
                progress = st.progress(0.0, text="Scoring...")

                for i, (_, row) in enumerate(rows.iterrows(), start=1):
                    sample = Sample(
                        str(row["question"]), str(row["answer"]), str(row["context"])
                    )
                    results = judge_sample(sample, judges)
                    progress.progress(i / len(rows), text=f"Row {i} of {len(rows)}")

                    mean = sum(r.score for r in results) / len(results)
                    st.divider()
                    st.write(f"**Row {i}** — mean {mean:.2f}")
                    st.caption(f"Q: {row['question']}")
                    st.caption(f"A: {row['answer']}")

                    st.altair_chart(score_chart(results), use_container_width=True)

                    flagged = [r for r in results if r.needs_human_review]
                    for r in flagged:
                        st.caption(f"⚠️ {r.dimension} — {r.review_reason}")

                progress.empty()
