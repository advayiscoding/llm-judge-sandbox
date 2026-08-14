"""The seven dimensions from the diagram, as versioned rubric text.

The version is a hash of the rubric string, not a number someone remembers to bump.
That means a score can always be traced back to the exact wording that produced it —
if someone edits a rubric, old scores keep their old version and stay comparable.
"""

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class Rubric:
    dimension: str
    instructions: str
    needs_context: bool = False    # skip this dimension when there is no source document

    @property
    def version(self) -> str:
        return hashlib.sha256(self.instructions.encode()).hexdigest()[:12]


# Every rubric ends with a sentence saying what it does NOT cover. Without that,
# the dimensions bleed into each other: a single flaw gets punished seven times
# and the scores stop being independent measurements. Measured, not assumed —
# before this, an answer that merely omitted detail scored 0.00 on hallucination
# despite inventing nothing. calibration.py is the check that caught it.
RUBRICS: list[Rubric] = [
    Rubric(
        "correctness",
        "Is the answer factually right according to the source document? The "
        "document wins over anything you believe about insurance. 1.0 = fully "
        "correct, 0.0 = wrong. Judge accuracy only — missing detail belongs to "
        "completeness.",
    ),
    Rubric(
        "completeness",
        "Does the answer cover everything the question asked? Partial answers "
        "score mid-range. Judge coverage only — an answer that covers everything "
        "still scores well here even if it is wrong.",
    ),
    Rubric(
        "groundedness",
        "Is every claim the answer makes supported by the source document? "
        "Judge the claims that are present — leaving part of the document out is "
        "an omission, not a grounding failure.",
        needs_context=True,
    ),
    Rubric(
        "relevance",
        "Does the answer address the question asked, without drifting to other "
        "topics? Judge topical fit only — an on-topic answer still scores well "
        "here even if it is wrong.",
    ),
    Rubric(
        "hallucination",
        "Score 1.0 when nothing is invented. Invented facts, policy numbers, or "
        "dollar amounts score 0.0. Judge invented content only — an answer that "
        "omits information has invented nothing and scores 1.0.",
    ),
    Rubric(
        "clarity",
        "Could a member without insurance training read this once and act on it? "
        "Judge readability only — do not lower the score for factual errors.",
    ),
    Rubric(
        "instruction_adherence",
        "Does the answer follow the assistant's required tone and format? "
        "Judge tone and format only — not accuracy or coverage.",
    ),
]


def rubrics_for(has_context: bool) -> list[Rubric]:
    """No source document means nothing to ground against — drop groundedness."""
    return [r for r in RUBRICS if has_context or not r.needs_context]
