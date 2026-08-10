"""LLM-as-a-Judge: the evaluation-engine box, on its own."""

from .panel import judge_sample
from .types import PanelResult, Sample, Verdict

__all__ = ["judge_sample", "PanelResult", "Sample", "Verdict"]
