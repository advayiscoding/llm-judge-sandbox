"""Strip obvious PHI before anything leaves for a judge model.

Health insurance: the judge is often a different vendor than the chatbot, so the
judge call is a second place member data can leave the building. A judge does not
need a real member ID to decide whether an answer was clear, so we never send one.

This is a placeholder — a real deployment would use the org's PHI scrubber. The
point is that the hook exists and sits in front of every outbound call.
"""

import re

_PATTERNS = [
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"), "[EMAIL]"),
    (re.compile(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"), "[PHONE]"),
    (re.compile(r"\bMB\d{6,}\b", re.I), "[MEMBER_ID]"),   # example member-ID format
    (re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b"), "[DATE]"),
]


def redact(text: str) -> str:
    for pattern, placeholder in _PATTERNS:
        text = pattern.sub(placeholder, text)
    return text
