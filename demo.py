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
    question="Is my MRI covered? My member ID is MB884213.",
    answer="MRIs are covered at 80% after your deductible with prior authorization.",
    context="Plan G: diagnostic imaging covered 80% post-deductible; prior auth required.",
    answer_model_id="policy-assistant-1.8",
)

judges = [AnthropicClient("claude-sonnet-5"), AnthropicClient("claude-sonnet-4-6")]

for result in judge_sample(sample, judges):
    flag = f"  <- REVIEW: {result.review_reason}" if result.needs_human_review else ""
    print(f"{result.dimension:22} {result.score:.2f}{flag}")
