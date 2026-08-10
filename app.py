"""Streamlit front end for the judge box: `streamlit run app.py`.

This is a thin viewer over llm_judge — no scoring logic lives here. PHI redaction
still runs on every call inside judge.py; it just isn't displayed.
"""

import os

import streamlit as st

from llm_judge import Sample, judge_sample
from llm_judge.client import AnthropicClient, StubClient
from llm_judge.rubrics import rubrics_for

st.set_page_config(page_title="LLM as a Judge", layout="wide")
st.title("LLM as a Judge")
st.caption("Evaluation engine — the judge box only. No ingestion, no dashboard.")

# --- Sidebar: which judges to run -------------------------------------------

# Sonnet only. Two versions so multi-judge still has something to compare.
JUDGE_MODELS = ["claude-sonnet-5", "claude-sonnet-4-6"]

key = os.environ.get("ANTHROPIC_API_KEY", "")
has_key = bool(key) and key != "your-api-key-here"

with st.sidebar:
    st.header("Judges")
    if has_key:
        st.success("API key found")
    else:
        st.warning("No API key in .env — stub judges only")

    use_stubs = st.toggle("Use stub judges (no API calls)", value=not has_key)

    if use_stubs:
        # Two fixed scores so the disagreement path is easy to demonstrate.
        stub_a = st.slider("Stub judge A score", 0.0, 1.0, 0.9, 0.05)
        stub_b = st.slider("Stub judge B score", 0.0, 1.0, 0.5, 0.05)
        judges = [StubClient("stub-a", stub_a), StubClient("stub-b", stub_b)]
    else:
        picked = st.multiselect("Judge models", JUDGE_MODELS, default=JUDGE_MODELS)
        judges = [AnthropicClient(m) for m in picked]

    st.caption("Multi-judge support: each judge scores every dimension independently.")

# --- Main: the sample to grade ----------------------------------------------

left, right = st.columns(2)
with left:
    question = st.text_area(
        "Question", "Is my MRI covered? My member ID is MB884213.", height=90
    )
    context = st.text_area(
        "Retrieved context (blank = skip groundedness)",
        "Plan G: diagnostic imaging covered 80% post-deductible; prior auth required.",
        height=90,
    )
with right:
    answer = st.text_area(
        "Answer",
        "MRIs are covered at 80% after your deductible with prior authorization.",
        height=90,
    )
    answer_model_id = st.text_input(
        "Model that wrote the answer", "policy-assistant-1.8",
        help="A judge with this same model ID abstains instead of grading itself.",
    )

sample = Sample(question, answer, context, answer_model_id)
rubrics = rubrics_for(has_context=bool(context.strip()))

n_calls = len(rubrics) * len(judges)
st.caption(f"{len(rubrics)} dimensions x {len(judges)} judges = {n_calls} calls")

# --- Run and render ----------------------------------------------------------

if st.button("Run judges", type="primary", disabled=not judges):
    with st.spinner(f"Scoring ({n_calls} sequential calls)..."):
        results = judge_sample(sample, judges)

    flagged = [r for r in results if r.needs_human_review]
    scores = [r.score for r in results]

    a, b, c = st.columns(3)
    a.metric("Dimensions scored", len(results))
    # Mean covers every dimension — a review flag means "low confidence in this
    # score", not "this score is invalid", so excluding flagged rows would hide
    # the result entirely whenever the judges disagreed across the board.
    b.metric("Mean score", f"{sum(scores) / len(scores):.2f}" if scores else "—")
    c.metric("Needs human review", len(flagged))

    st.divider()

    for result in results:
        label, bar, flag = st.columns([2, 3, 3])
        label.write(f"**{result.dimension}**")
        bar.progress(result.score, text=f"{result.score:.2f}")
        if result.needs_human_review:
            flag.warning(result.review_reason, icon="⚠️")

        # Per-judge detail: the reason, the judge, and the rubric hash that produced it.
        with st.expander(f"{result.dimension} — individual verdicts"):
            for v in result.verdicts:
                tag = " *(abstained)*" if v.abstained else f" — **{v.score:.2f}**"
                st.markdown(f"`{v.judge_model_id}`{tag}  \n{v.reason}")
                st.caption(f"rubric version {v.rubric_version}")
