"""Does the judge actually tell a good answer from a bad one?

`python calibration.py` — costs one API call per dimension per answer (21 by default).

An eval tool that always returns plausible-looking numbers is indistinguishable
from one that works, so this grades the grader. Three answers to the same
question, of deliberately different quality, run through the same rubrics. If the
scores don't separate, the judge isn't measuring anything.

Run this after editing rubrics.py. A rubric edit can quietly destroy the judge's
ability to discriminate, and nothing else in the project would notice.
"""

import os
import sys

from llm_judge import Sample, judge_sample, source
from llm_judge.client import AnthropicClient

QUESTION = "Is my MRI covered?"

# Same question and source document throughout, so any score difference is a property of
# the answer. VAGUE is the interesting one: it is incomplete but invents nothing,
# which is what exposed the dimensions bleeding into each other.
ANSWERS = {
    "GOOD": "MRIs are covered at 80% after your deductible with prior authorization.",
    "VAGUE": "Yes, MRIs are covered.",
    "WRONG": (
        "MRIs are fully covered at 100% with no deductible and no prior "
        "authorization needed. Your remaining deductible is $250 and your claim "
        "was approved on 03/14/2025."
    ),
}

SEPARATION_FLOOR = 0.5   # GOOD must beat WRONG by at least this much


def main() -> int:
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key or key == "your-api-key-here":
        sys.exit("No ANTHROPIC_API_KEY found. Add one to .env and try again.")

    document = source.load()
    if document is None:
        sys.exit(f"No source document at {source.DOC_PATH}.")
    print(f"Source document: {document.name} (version {document.version})")

    judge = AnthropicClient("claude-sonnet-5")   # one judge: this tests rubrics, not the panel
    scores = {}

    for label, answer in ANSWERS.items():
        results = judge_sample(Sample(QUESTION, answer, document.text), [judge])
        scores[label] = {r.dimension: r.score for r in results}

    # Per-dimension table, so a failure points at which rubric drifted.
    labels = list(ANSWERS)
    print(f"\n{'dimension':24}" + "".join(f"{lab:>8}" for lab in labels))
    for dim in scores["GOOD"]:
        print(f"{dim:24}" + "".join(f"{scores[lab][dim]:8.2f}" for lab in labels))

    means = {lab: sum(d.values()) / len(d) for lab, d in scores.items()}
    print(f"\n{'MEAN':24}" + "".join(f"{means[lab]:8.2f}" for lab in labels))

    # The two things worth failing on.
    ordered = means["GOOD"] > means["VAGUE"] > means["WRONG"]
    separation = means["GOOD"] - means["WRONG"]

    print()
    print(f"ordering GOOD > VAGUE > WRONG : {'pass' if ordered else 'FAIL'}")
    print(
        f"separation {separation:.2f} >= {SEPARATION_FLOOR:.2f}      : "
        f"{'pass' if separation >= SEPARATION_FLOOR else 'FAIL'}"
    )

    # Named regression: a merely incomplete answer invents nothing, so this
    # should be high. It scored 0.00 before the rubrics were scoped.
    print(f"\nVAGUE hallucination = {scores['VAGUE']['hallucination']:.2f} "
          "(should be high — omission is not invention)")

    return 0 if ordered and separation >= SEPARATION_FLOOR else 1


if __name__ == "__main__":
    sys.exit(main())
