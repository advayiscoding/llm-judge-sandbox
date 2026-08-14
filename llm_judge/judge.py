"""One judge scoring one sample on one dimension."""

import json

from .client import JudgeClient
from .rubrics import Rubric
from .source import version_of
from .types import Sample, Verdict

_PROMPT = """You are grading one answer from a health insurance assistant.

Dimension: {dimension}
Rubric: {instructions}

Source document (the only reference that counts):
{context}

Question: {question}
Answer: {answer}

Reply with JSON: {{"score": <0.0-1.0>, "reason": "<one sentence>"}}"""


def score(client: JudgeClient, sample: Sample, rubric: Rubric) -> Verdict:
    prompt = _PROMPT.format(
        dimension=rubric.dimension,
        instructions=rubric.instructions,
        question=sample.question,
        context=sample.context or "(no source document available)",
        answer=sample.answer,
    )

    # Taken from the text actually sent, so the recorded version can never drift
    # from the document the judge saw — even if the file changes mid-run.
    source_version = version_of(sample.context)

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
            source_version=source_version,
            abstained=True,
        )

    return Verdict(
        dimension=rubric.dimension,
        score=min(1.0, max(0.0, raw_score)),
        reason=reason,
        judge_model_id=client.model_id,
        rubric_version=rubric.version,
        source_version=source_version,
    )
