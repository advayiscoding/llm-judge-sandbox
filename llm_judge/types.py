"""The two data shapes everything else passes around."""

from dataclasses import dataclass, field


@dataclass
class Sample:
    """One chatbot turn to be judged. Mirrors the fields in the input-source box."""

    question: str
    answer: str
    context: str = ""              # the current source document; "" means there isn't one


@dataclass
class Verdict:
    """One judge's score on one dimension."""

    dimension: str
    score: float                   # 0.0 - 1.0
    reason: str
    judge_model_id: str
    rubric_version: str            # hash of the exact rubric text used — see rubrics.py
    source_version: str = ""       # hash of the source document used — see source.py
    abstained: bool = False        # True when the judge was not allowed to score


@dataclass
class PanelResult:
    """What the panel returns for one sample + one dimension."""

    dimension: str
    score: float
    verdicts: list[Verdict] = field(default_factory=list)
    needs_human_review: bool = False
    review_reason: str = ""
