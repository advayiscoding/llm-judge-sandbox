"""The current source document — the reference every evaluation grades against.

Read from disk each time it is asked for, never cached at import. That is the
whole point: replacing or editing the file changes the next score with no
restart, and deleting it makes groundedness unmeasurable rather than zero.
"""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# Sits next to app.py rather than inside the package — it is content, not code.
DOC_PATH = Path(__file__).resolve().parent.parent / "source_document.md"


@dataclass(frozen=True)
class SourceDocument:
    name: str
    text: str
    updated_at: datetime

    @property
    def version(self) -> str:
        return version_of(self.text)


def version_of(text: str) -> str:
    """Content hash of the document, so a score records which revision it used."""
    if not text.strip():
        return "none"
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def load() -> SourceDocument | None:
    """The document as it is on disk right now, or None if there isn't one."""
    if not DOC_PATH.exists():
        return None
    text = DOC_PATH.read_text()
    if not text.strip():
        return None
    return SourceDocument(
        name=DOC_PATH.name,
        text=text,
        updated_at=datetime.fromtimestamp(DOC_PATH.stat().st_mtime),
    )


def save(text: str) -> None:
    """Replace the current document. The next evaluation picks it up on its own."""
    DOC_PATH.write_text(text)
