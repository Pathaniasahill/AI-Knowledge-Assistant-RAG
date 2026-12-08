"""Generate an original synthetic PDF; no private or third-party documents."""

import argparse
from pathlib import Path

import pymupdf

PAGES = (
    (
        "Atlas Research - Employee Handbook",
        "This is a synthetic example organization, not a real employer policy.\n\n"
        "Annual leave\nEmployees receive 24 days of annual leave per calendar year. "
        "Up to 5 unused days can be carried forward and must be used by March 31. "
        "Leave requests must be submitted at least 7 calendar days in advance.\n\n"
        "Remote work\nEmployees may work remotely up to 3 days each week, with manager approval. "
        "Core collaboration hours are 10:00 to 15:00 in the employee's local time zone.",
    ),
    (
        "Atlas Research - Operations Guide",
        "Equipment\nThe annual home-office equipment allowance is 600 credits. "
        "Receipts must be submitted within 30 days of purchase.\n\n"
        "Security\nReport a suspected security incident to the security team within 1 hour. "
        "Use multi-factor authentication for all company accounts.\n\n"
        "Travel\nDomestic travel requires manager approval before booking. "
        "International travel also requires approval from the operations lead. "
        "This document does not specify a meal reimbursement limit.",
    ),
)


def generate(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as document:
        for title, body in PAGES:
            page = document.new_page()
            page.insert_text((50, 65), title, fontsize=18)
            page.insert_textbox(pymupdf.Rect(50, 100, 545, 750), body, fontsize=12)
        document.save(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("../examples/atlas-handbook.pdf"))
    args = parser.parse_args()
    generate(args.output)
    print(f"Created synthetic sample: {args.output}")
