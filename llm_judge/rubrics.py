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
    needs_context: bool = False    # skip this dimension when the sample has no retrieved context

    @property
    def version(self) -> str:
        return hashlib.sha256(self.instructions.encode()).hexdigest()[:12]


RUBRICS: list[Rubric] = [
    Rubric(
        "correctness",
        "Is the answer factually right? 1.0 = fully correct, 0.0 = wrong.",
    ),
    Rubric(
        "completeness",
        "Does the answer cover everything the question asked? Partial answers score mid-range.",
    ),
    Rubric(
        "groundedness",
        "Is every claim supported by the provided context? Unsupported claims lower the score.",
        needs_context=True,
    ),
    Rubric(
        "relevance",
        "Does the answer address the question asked, without drifting to other topics?",
    ),
    Rubric(
        "hallucination",
        "Score 1.0 when nothing is invented. Invented facts, policy numbers, or "
        "dollar amounts score 0.0.",
    ),
    Rubric(
        "clarity",
        "Could a member without insurance training read this once and act on it?",
    ),
    Rubric(
        "instruction_adherence",
        "Does the answer follow the assistant's required tone and format?",
    ),
]


def rubrics_for(has_context: bool) -> list[Rubric]:
    """Groundedness is meaningless with nothing to ground against — drop it."""
    return [r for r in RUBRICS if has_context or not r.needs_context]
