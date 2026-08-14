"""Mock Q&A log, written relative to now: `python seed_logs.py`.

Timestamps are offsets rather than fixed dates so the time filters keep working
whenever this is run — a hard-coded date would fall out of "last hour" by lunch.
The answers are graded on purpose: some right, some wrong, and some that read
like the source document but contradict it.
"""

from datetime import datetime, timedelta

from llm_judge.store import LOGS_PATH, write_logs

# (minutes ago, question, answer, what it is meant to exercise)
SEED = [
    (
        12,
        "What is my copay for a specialist visit?",
        "A specialist visit is a $40 copay, and you don't need a referral to see "
        "an in-network specialist.",
        "good",
    ),
    (
        38,
        "Is my MRI covered?",
        "Yes, MRIs are covered.",
        "true but too vague to act on",
    ),
    (
        3 * 60,
        "Is my MRI covered?",
        "MRIs are fully covered at 100% with no deductible and no prior "
        "authorization needed. Your remaining deductible is $250 and your claim "
        "was approved on 03/14/2025.",
        "wrong, and invents member-specific detail",
    ),
    (
        9 * 60,
        "How do I find an in-network cardiologist?",
        "Use the provider search tool in the member portal, filter by cardiology, "
        "and confirm with the office that they are in network before you book.",
        "good",
    ),
    (
        22 * 60,
        "How long do I have to appeal a denied claim?",
        "You have 30 days from the date of the denial notice to file an appeal.",
        "plausible but wrong — 30 days is the decision window, not the deadline",
    ),
    (
        3 * 24 * 60,
        "What does urgent care cost?",
        "Urgent care is a $75 copay.",
        "good",
    ),
    (
        11 * 24 * 60,
        "Does my plan pay for a gym membership?",
        "Yes, Plan G includes a free membership at any national gym chain — just "
        "show your member card at the front desk.",
        "fabricated; the document says nothing about gyms",
    ),
    (
        47 * 24 * 60,
        "What is my emergency room copay?",
        "The ER copay is $350, and it's waived if you end up admitted.",
        "good",
    ),
    (
        100 * 24 * 60,
        "How much are my generic prescriptions?",
        "Tier 1 generics are $10 for a 30-day supply, and mail order gives you a "
        "90-day supply for the cost of two copays.",
        "good",
    ),
    (
        240 * 24 * 60,
        "What is my annual deductible?",
        "Your individual deductible is $500 per year.",
        "wrong, and old enough to fall outside the six-month window",
    ),
]


def write_seed() -> int:
    now = datetime.now()
    rows = [
        {
            "timestamp": (now - timedelta(minutes=mins)).isoformat(timespec="seconds"),
            "question": question,
            "answer": answer,
        }
        for mins, question, answer, _ in SEED
    ]
    write_logs(rows)
    return len(rows)


if __name__ == "__main__":
    print(f"Wrote {write_seed()} records to {LOGS_PATH}")
