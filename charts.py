"""Charts for the dashboard. Altair, because three defaults had to be overridden.

Every score axis is pinned to 0-1 so rows stay comparable, dimensions keep rubric
order instead of being sorted alphabetically, and every bar carries a text label —
without which a 0.00 draws a zero-length bar and looks like a plotting failure.
"""

import altair as alt
import pandas as pd

from llm_judge.rubrics import RUBRICS

DIMENSION_ORDER = [r.dimension for r in RUBRICS]
SCORE_AXIS = alt.Scale(domain=[0, 1])


def _labelled(bars: alt.Chart):
    labels = bars.mark_text(align="left", dx=3, fontSize=11).encode(
        text=alt.Text("score:Q", format=".2f"), color=alt.value("#9aa0a6")
    )
    return bars + labels


def dimension_chart(results: pd.DataFrame):
    """Average score per dimension across every record in the window."""
    grouped = results.groupby("dimension")["panel_score"].mean()
    means = pd.DataFrame({"dimension": grouped.index, "score": grouped.to_numpy()})
    bars = (
        alt.Chart(means)
        .mark_bar()
        .encode(
            y=alt.Y("dimension:N", sort=DIMENSION_ORDER, title=None),
            x=alt.X("score:Q", scale=SCORE_AXIS, title="mean score"),
            tooltip=["dimension", alt.Tooltip("score:Q", format=".2f")],
        )
    )
    return _labelled(bars).properties(height=240)


def record_chart(rows: pd.DataFrame):
    """One record: a bar per judge per dimension, so disagreement is visible."""
    bars = (
        alt.Chart(rows)
        .mark_bar()
        .encode(
            y=alt.Y("dimension:N", sort=DIMENSION_ORDER, title=None),
            x=alt.X("score:Q", scale=SCORE_AXIS, title="score"),
            yOffset=alt.YOffset("judge_model_id:N"),
            color=alt.Color("judge_model_id:N", title=None),
            tooltip=["dimension", "judge_model_id", "score"],
        )
    )
    return _labelled(bars).properties(height=260)


def trend_chart(per_record: pd.DataFrame):
    """Overall score of each record over time — the monitoring view."""
    line = (
        alt.Chart(per_record)
        .mark_line(point=True, color="#4c8bf5")
        .encode(
            x=alt.X("timestamp:T", title=None),
            y=alt.Y("score:Q", scale=SCORE_AXIS, title="overall score"),
            tooltip=[
                alt.Tooltip("timestamp:T", title="logged"),
                alt.Tooltip("score:Q", format=".2f"),
                alt.Tooltip("question:N"),
            ],
        )
    )
    # A flat reference line makes "is this run worse than usual" answerable at a
    # glance, which a bare line chart of two points is not.
    # A flat reference line makes "is this run worse than usual" answerable at a
    # glance, which a bare line of two points is not.
    average = (
        alt.Chart(per_record)
        .mark_rule(strokeDash=[4, 4], color="#9aa0a6")
        .encode(y="mean(score):Q")
    )
    return (line + average).properties(height=220)
