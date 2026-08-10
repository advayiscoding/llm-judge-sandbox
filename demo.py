"""Run the judge box end to end: `python demo.py`.

Uses real Claude judges if ANTHROPIC_API_KEY is set in .env (or the environment),
otherwise falls back to fixed stub judges so the demo still runs with no key.
"""

import os

from llm_judge import Sample, judge_sample
from llm_judge.client import AnthropicClient, StubClient

sample = Sample(
    question="Is my MRI covered? My member ID is MB884213.",
    answer="MRIs are covered at 80% after your deductible with prior authorization.",
    context="Plan G: diagnostic imaging covered 80% post-deductible; prior auth required.",
    answer_model_id="policy-assistant-1.8",
)

has_key = bool(os.environ.get("ANTHROPIC_API_KEY")) and os.environ.get(
    "ANTHROPIC_API_KEY"
) != "your-api-key-here"

if has_key:
    print("Using real Claude judges (ANTHROPIC_API_KEY found).\n")
    judges = [AnthropicClient("claude-sonnet-5"), AnthropicClient("claude-sonnet-4-6")]
else:
    print("No ANTHROPIC_API_KEY set — using stub judges. Add a key to .env for real scoring.\n")
    judges = [StubClient("judge-a", score=0.9), StubClient("judge-b", score=0.5)]

for result in judge_sample(sample, judges):
    flag = f"  <- REVIEW: {result.review_reason}" if result.needs_human_review else ""
    print(f"{result.dimension:22} {result.score:.2f}{flag}")
