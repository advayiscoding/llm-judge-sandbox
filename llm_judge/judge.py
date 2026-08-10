"""One judge scoring one sample on one dimension."""

import json

from .client import JudgeClient
from .redact import redact
from .rubrics import Rubric
from .types import Sample, Verdict

_PROMPT = """You are grading one answer from a health insurance assistant.

Dimension: {dimension}
Rubric: {instructions}

Question: {question}
Context: {context}
Answer: {answer}

Reply with JSON: {{"score": <0.0-1.0>, "reason": "<one sentence>"}}"""


def score(client: JudgeClient, sample: Sample, rubric: Rubric) -> Verdict:
    # A model grading its own output rates itself too highly, so we abstain instead
    # of quietly returning a biased number. The panel drops abstentions.
    if client.model_id and client.model_id == sample.answer_model_id:
        return Verdict(
            dimension=rubric.dimension,
            score=0.0,
            reason="abstained: judge is the same model that wrote the answer",
            judge_model_id=client.model_id,
            rubric_version=rubric.version,
            abstained=True,
        )

    prompt = _PROMPT.format(
        dimension=rubric.dimension,
        instructions=rubric.instructions,
        question=redact(sample.question),
        context=redact(sample.context) or "(none provided)",
        answer=redact(sample.answer),
    )

    try:
        parsed = json.loads(client.complete(prompt))
        raw_score = float(parsed["score"])
        reason = str(parsed["reason"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as err:
        # A malformed judge reply is a missing measurement, not a score of zero.
        return Verdict(
            dimension=rubric.dimension,
            score=0.0,
            reason=f"abstained: unparseable judge reply ({err})",
            judge_model_id=client.model_id,
            rubric_version=rubric.version,
            abstained=True,
        )

    return Verdict(
        dimension=rubric.dimension,
        score=min(1.0, max(0.0, raw_score)),
        reason=reason,
        judge_model_id=client.model_id,
        rubric_version=rubric.version,
    )
