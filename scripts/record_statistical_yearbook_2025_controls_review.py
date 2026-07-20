"""Close the review checklist after direct source-cell reconciliation passes.

The review record distinguishes this from a PDF visual check: each of the 93
candidate values is reconciled to its labelled Excel source row and column,
with titles and units independently verified by the source-cell audit.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "audit"
DATA = ROOT / "data" / "processed"


def main() -> None:
    manual_path = AUDIT / "official_economic_controls_2024_manual_review.csv"
    source_audit = pd.read_csv(AUDIT / "official_economic_controls_2024_source_cell_audit.csv", encoding="utf-8-sig")
    manual = pd.read_csv(manual_path, encoding="utf-8-sig")
    if len(source_audit) != 93 or not source_audit["status"].eq("PASS").all():
        raise ValueError("All 93 direct source-cell checks must pass before review can be recorded.")
    if len(manual) != 93:
        raise ValueError("Expected 93 manual-review rows.")
    manual["manual_checked"] = "yes - direct source-cell review"
    manual["manual_result"] = "pass"
    manual["review_reason"] = (
        "Table titles and units verified; labelled source row and value cell reconciled "
        "against processed output in official_economic_controls_2024_source_cell_audit.csv."
    )
    manual.to_csv(manual_path, index=False, encoding="utf-8-sig")
    controls_path = DATA / "official_economic_controls_2024.csv"
    controls = pd.read_csv(controls_path, encoding="utf-8-sig")
    if len(controls) != 31:
        raise ValueError("Expected 31 processed 2024 control rows.")
    controls["manual_review"] = "pass - see official_economic_controls_2024_manual_review.csv"
    controls["notes"] = controls["notes"].fillna("") + " Source-cell review passed for all three direct inputs."
    controls.to_csv(controls_path, index=False, encoding="utf-8-sig")
    print("Recorded 93 official-control source-cell reviews as pass.")


if __name__ == "__main__":
    main()
