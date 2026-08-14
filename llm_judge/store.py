"""Local storage: the Q&A log, and the evaluations run against it.

Two CSVs next to app.py. No database on purpose — the log is meant to be
openable in a spreadsheet, which is where mock data comes from in the first place.
"""

import hashlib
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
LOGS_PATH = ROOT / "logs.csv"
RESULTS_PATH = ROOT / "evaluations.csv"

LOG_COLUMNS = ["timestamp", "question", "answer"]

RESULT_COLUMNS = [
    "record_id",
    "timestamp",        # of the record, not of the evaluation — the dashboard filters on this
    "dimension",
    "judge_model_id",
    "score",
    "reason",
    "abstained",
    "panel_score",      # the judges combined, repeated on each judge's row
    "needs_human_review",
    "review_reason",
    "rubric_version",
    "source_version",
    "evaluated_at",
]


def record_id(timestamp: str, question: str, answer: str) -> str:
    """Identity of one logged turn. Editing any field makes it a different record."""
    joined = f"{timestamp}|{question}|{answer}"
    return hashlib.sha256(joined.encode()).hexdigest()[:12]


def _empty(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=pd.Index(columns))


def load_logs() -> pd.DataFrame:
    """Every logged Q&A turn, newest first, with unparseable timestamps dropped."""
    if not LOGS_PATH.exists():
        return _empty([*LOG_COLUMNS, "record_id"])

    logs = pd.read_csv(LOGS_PATH).fillna("")
    for column in LOG_COLUMNS:
        if column not in logs.columns:
            logs[column] = ""

    # record_id is built from the raw text, so it stays stable across reloads.
    logs["record_id"] = [
        record_id(str(r["timestamp"]), str(r["question"]), str(r["answer"]))
        for _, r in logs.iterrows()
    ]
    logs["timestamp"] = pd.to_datetime(logs["timestamp"], errors="coerce")
    logs = logs.dropna(subset=["timestamp"])
    return logs.sort_values("timestamp", ascending=False).reset_index(drop=True)


def append_log(question: str, answer: str, timestamp: datetime | None = None) -> None:
    """Add one turn to the log. New records arrive continuously in the real thing."""
    stamp = (timestamp or datetime.now()).isoformat(timespec="seconds")
    row = pd.DataFrame([{"timestamp": stamp, "question": question, "answer": answer}])
    row.to_csv(LOGS_PATH, mode="a", header=not LOGS_PATH.exists(), index=False)


def write_logs(rows: list[dict]) -> None:
    """Overwrite the log — used to lay down seed data."""
    pd.DataFrame(rows, columns=pd.Index(LOG_COLUMNS)).to_csv(LOGS_PATH, index=False)


def load_results() -> pd.DataFrame:
    """Every score ever written, one row per record x dimension x judge."""
    if not RESULTS_PATH.exists():
        return _empty(RESULT_COLUMNS)

    results = pd.read_csv(RESULTS_PATH)
    results["timestamp"] = pd.to_datetime(results["timestamp"], errors="coerce")
    return results.dropna(subset=["timestamp"])


def append_results(rows: list[dict]) -> None:
    frame = pd.DataFrame(rows, columns=pd.Index(RESULT_COLUMNS))
    frame.to_csv(RESULTS_PATH, mode="a", header=not RESULTS_PATH.exists(), index=False)


def in_window(frame: pd.DataFrame, start: datetime | None, end: datetime | None):
    """Rows whose timestamp falls inside the selected window. None means open-ended."""
    if frame.empty:
        return frame
    keep = pd.Series(True, index=frame.index)
    if start is not None:
        keep &= frame["timestamp"] >= start
    if end is not None:
        keep &= frame["timestamp"] <= end
    return frame[keep]
