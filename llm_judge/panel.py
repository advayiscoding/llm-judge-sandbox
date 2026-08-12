"""Multi-judge support: run several judges and combine their verdicts."""

from collections.abc import Sequence

from . import judge
from .client import JudgeClient
from .rubrics import rubrics_for
from .types import PanelResult, Sample

# How far two judges can disagree before we stop trusting the average.
DISAGREEMENT_LIMIT = 0.3


def judge_sample(sample: Sample, clients: Sequence[JudgeClient]) -> list[PanelResult]:
    """Score one sample on every applicable dimension, once per judge."""
    results = []
    for rubric in rubrics_for(has_context=bool(sample.context)):
        verdicts = [judge.score(client, sample, rubric) for client in clients]
        results.append(_combine(rubric.dimension, verdicts))
    return results


def _combine(dimension: str, verdicts: list) -> PanelResult:
    scored = [v for v in verdicts if not v.abstained]

    if not scored:
        return PanelResult(
            dimension=dimension,
            score=0.0,
            verdicts=verdicts,
            needs_human_review=True,
            review_reason="every judge abstained",
        )

    scores = [v.score for v in scored]
    spread = max(scores) - min(scores)

    # Judges disagreeing is a signal, not noise: averaging 0.2 and 0.9 gives a
    # confident-looking 0.55 that describes neither judge. Route it to a human
    # instead — these cases are also the best material for tuning the rubric.
    disagreed = spread > DISAGREEMENT_LIMIT

    return PanelResult(
        dimension=dimension,
        score=sum(scores) / len(scores),
        verdicts=verdicts,
        needs_human_review=disagreed,
        review_reason=f"judges disagreed by {spread:.2f}" if disagreed else "",
    )
