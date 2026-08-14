"""Run the judge box end to end: `python demo.py`.

Needs an ANTHROPIC_API_KEY in .env (or exported in the shell).
"""

import os
import sys

from llm_judge import Sample, judge_sample, source
from llm_judge.client import AnthropicClient

key = os.environ.get("ANTHROPIC_API_KEY", "")
if not key or key == "your-api-key-here":
    sys.exit("No ANTHROPIC_API_KEY found. Add one to .env and try again.")

# Read at run time, exactly as the dashboard does: edit the file and the next run
# grades against the new text.
document = source.load()
if document is None:
    sys.exit(f"No source document at {source.DOC_PATH}.")

print(f"Source document: {document.name} (version {document.version})")

sample = Sample(
    question="Is my MRI covered?",
    answer="MRIs are covered at 80% after your deductible with prior authorization.",
    context=document.text,
)

judges = [AnthropicClient("claude-sonnet-5"), AnthropicClient("claude-haiku-4-5")]

for result in judge_sample(sample, judges):
    flag = f"  <- REVIEW: {result.review_reason}" if result.needs_human_review else ""
    print(f"\n{result.dimension:22} {result.score:.2f}{flag}")
    for v in result.verdicts:
        print(f"  {v.judge_model_id:20} {v.score:.2f}  {v.reason}")
