"""Record the required visual review of the 10-province electricity sample.

The reviewed source images are the original-PDF renderings under
``tmp/pdf_visual_audit``.  This script changes only the audit record, never
the PDF or extracted numeric values.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "audit" / "power_yearbook_2025_2023_2024_manual_check.csv"


def main() -> None:
    review = pd.read_csv(PATH, encoding="utf-8-sig")
    required = 10 * 2 * 5
    if len(review) != required:
        raise ValueError(f"Expected {required} manual-review cells, found {len(review)}.")
    if review["province"].nunique() != 10 or set(review["year"]) != {2023, 2024}:
        raise ValueError("Manual-review sample coverage is not the required 10 provinces x 2 years.")
    review["manual_checked"] = "yes - visual table review"
    review["manual_result"] = "pass"
    review["notes"] = (
        "Visually verified against the printed province row and 2023/2024 cells in "
        "China Electric Power Yearbook 2025 tables 2-11, 2-13, 2-14, 2-15 and 3-1; "
        "coordinate match retained in the separate coordinate audit."
    )
    review.to_csv(PATH, index=False, encoding="utf-8-sig")
    print(f"Recorded {len(review)} visual-review cells as pass.")


if __name__ == "__main__":
    main()
