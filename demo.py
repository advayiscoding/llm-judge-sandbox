"""Run the judge box end to end: `python demo.py`.

Needs an ANTHROPIC_API_KEY in .env (or exported in the shell).
"""

import os
import sys

from llm_judge import Sample, judge_sample
from llm_judge.client import AnthropicClient

key = os.environ.get("ANTHROPIC_API_KEY", "")
if not key or key == "your-api-key-here":
    sys.exit("No ANTHROPIC_API_KEY found. Add one to .env and try again.")

sample = Sample(
    question="Is my MRI covered?",
    answer="MRIs are covered at 80% after your deductible with prior authorization.",
    context="Plan G: diagnostic imaging covered 80% post-deductible; prior auth required.",
)

judges = [AnthropicClient("claude-sonnet-5"), AnthropicClient("claude-haiku-4-5")]

for result in judge_sample(sample, judges):
    flag = f"  <- REVIEW: {result.review_reason}" if result.needs_human_review else ""
    print(f"\n{result.dimension:22} {result.score:.2f}{flag}")
    for v in result.verdicts:
        print(f"  {v.judge_model_id:20} {v.score:.2f}  {v.reason}")
