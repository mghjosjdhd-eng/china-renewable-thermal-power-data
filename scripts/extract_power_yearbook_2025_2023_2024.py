"""Extract same-source 2023--2024 provincial electricity data.

The 2025 China Electric Power Yearbook PDF is read without modifying it.  Each
value is linked to the nearest province label on the same printed table row.
Because several PDF labels have damaged text encoding, the output preserves
the label text and both y-coordinates, and only then assigns the published
province sequence.  A separate manual-review file makes that fallback fully
auditable rather than silently treating a list of values as a province panel.
"""

from __future__ import annotations

import csv
import math
import os
import re
from collections import defaultdict
from pathlib import Path

import fitz
import pandas as pd


ROOT = Path(os.environ.get("PROJECT_ROOT", Path(__file__).resolve().parents[1]))
PROCESSED = ROOT / "data" / "processed"
AUDIT = ROOT / "audit"
PDF = Path(os.environ["POWER_YEARBOOK_2025"])

PROVINCES = [
    "\u5317\u4eac", "\u5929\u6d25", "\u6cb3\u5317", "\u5c71\u897f", "\u5185\u8499\u53e4", "\u8fbd\u5b81", "\u5409\u6797", "\u9ed1\u9f99\u6c5f",
    "\u4e0a\u6d77", "\u6c5f\u82cf", "\u6d59\u6c5f", "\u5b89\u5fbd", "\u798f\u5efa", "\u6c5f\u897f", "\u5c71\u4e1c", "\u6cb3\u5357",
    "\u6e56\u5317", "\u6e56\u5357", "\u5e7f\u4e1c", "\u5e7f\u897f", "\u6d77\u5357", "\u91cd\u5e86", "\u56db\u5ddd", "\u8d35\u5dde",
    "\u4e91\u5357", "\u897f\u85cf", "\u9655\u897f", "\u7518\u8083", "\u9752\u6d77", "\u5b81\u590f", "\u65b0\u7586",
]
NUMBER = re.compile(r"-?\d+(?:\.\d+)?$")

# Exact text-layer errors confirmed against a rendered image of the original
# PDF table.  This is a transcription correction, not an interpolation.
OCR_MANUAL_CORRECTIONS = {
    ("total_generation_100m_kwh", 2023, "210S"): (2109.0, "PDF text layer read printed 2109 as 210S; visually confirmed."),
    ("total_generation_100m_kwh", 2023, "101() ".strip()): (1010.0, "PDF text layer read printed 1010 as 101(); visually confirmed."),
}

# PDF pages are one-based.  X bands were read from the printed column headers,
# then checked against all province labels rather than a value-only sequence.
TABLES = {
    "total_generation_100m_kwh": {"pdf_page": 39, "printed_page": 31, "table": "2-11 \u5206\u5730\u533a\u53d1\u7535\u91cf\uff08\u5408\u8ba1\uff09", "bands": {2023: (425, 485), 2024: (520, 575)}, "national": False},
    "thermal_generation_100m_kwh": {"pdf_page": 41, "printed_page": 33, "table": "2-13 \u5206\u5730\u533a\u53d1\u7535\u91cf\uff08\u706b\u7535\uff09", "bands": {2023: (410, 470), 2024: (495, 550)}, "national": False},
    "wind_generation_100m_kwh": {"pdf_page": 42, "printed_page": 34, "table": "2-14 \u5206\u5730\u533a\u53d1\u7535\u91cf\uff08\u98ce\u7535\uff09", "bands": {2023: (425, 485), 2024: (520, 575)}, "national": False},
    "solar_generation_100m_kwh": {"pdf_page": 43, "printed_page": 35, "table": "2-15 \u5206\u5730\u533a\u53d1\u7535\u91cf\uff08\u592a\u9633\u80fd\u53d1\u7535\uff09", "bands": {2023: (425, 485), 2024: (520, 575)}, "national": False},
    "social_electricity_use_100m_kwh": {"pdf_page": 85, "printed_page": 77, "table": "3-1 \u5206\u5730\u533a\u5168\u793e\u4f1a\u7528\u7535\u91cf", "bands": {2023: (420, 475), 2024: (510, 575)}, "national": True},
}


def group_words_by_y(words: list[tuple], x_left: float, x_right: float, min_y: float = 115, max_y: float = 780) -> list[dict[str, object]]:
    """Group PDF words into visual rows while retaining their coordinates."""
    selected = [(x0, y0, text) for x0, y0, _x1, _y1, text, *_ in words if x_left <= x0 <= x_right and min_y <= y0 <= max_y]
    selected.sort(key=lambda row: row[1])
    rows: list[list[tuple[float, float, str]]] = []
    for item in selected:
        if not rows or abs(item[1] - sum(x[1] for x in rows[-1]) / len(rows[-1])) > 3.5:
            rows.append([item])
        else:
            rows[-1].append(item)
    result = []
    for row in rows:
        row.sort(key=lambda item: item[0])
        result.append({"y": sum(item[1] for item in row) / len(row), "text": "".join(item[2] for item in row), "x": min(item[0] for item in row)})
    return result


def table_rows(document: fitz.Document, config: dict[str, object], variable: str) -> list[dict[str, object]]:
    page = document[int(config["pdf_page"]) - 1]
    words = page.get_text("words")
    labels = group_words_by_y(words, 45, 145)
    # Some tables print a bottom-of-page note in the left margin.  It is not
    # a province label and must be removed by its visible note marker, not by
    # dropping an unexplained final observation.
    labels = [
        label for label in labels
        if not str(label["text"]).startswith("\u6ce8")
        and "\u6570\u636e\u6765\u6e90" not in str(label["text"])
    ]
    if config["national"]:
        labels = labels[1:]
    if len(labels) != 31:
        raise ValueError(f"{variable}: expected 31 printed province labels, found {len(labels)} on PDF page {page.number + 1}.")
    if any(labels[index]["y"] >= labels[index + 1]["y"] for index in range(30)):
        raise ValueError(f"{variable}: printed province-label rows are not strictly ordered.")
    records: list[dict[str, object]] = []
    for year in (2023, 2024):
        left, right = config["bands"][year]
        values = group_words_by_y(words, left, right)
        if config["national"]:
            values = values[1:]
        if len(values) != 31:
            raise ValueError(f"{variable} {year}: expected 31 values after excluding national total, found {len(values)}.")
        for index, (label, value) in enumerate(zip(labels, values)):
            y_gap = abs(float(label["y"]) - float(value["y"]))
            # One wind-table province label is vertically displaced by about
            # nine PDF points although its row order is intact.  Larger gaps
            # signal a likely row mismatch and fail extraction; all gaps are
            # retained for the manual-check file.
            if y_gap > 12:
                raise ValueError(f"{variable} {year} row {index}: label/value y-gap {y_gap:.2f} exceeds 12 points.")
            token = str(value["text"])
            correction = ""
            if NUMBER.fullmatch(token):
                numeric_value = float(token)
            elif (variable, year, token) in OCR_MANUAL_CORRECTIONS:
                numeric_value, correction = OCR_MANUAL_CORRECTIONS[(variable, year, token)]
            else:
                raise ValueError(f"{variable} {year} row {index}: non-numeric value token {token!r}.")
            records.append({
                "province": PROVINCES[index],
                "province_text": label["text"],
                "province_y_coordinate": round(float(label["y"]), 2),
                "value_y_coordinate": round(float(value["y"]), 2),
                "x_coordinate": round(float(value["x"]), 2),
                "label_value_y_gap": round(y_gap, 2),
                "year": year,
                "variable": variable,
                "value": numeric_value,
                "value_text": token,
                "transcription_correction": correction,
                "source_yearbook": "China Electric Power Yearbook 2025",
                "source_table": config["table"],
                "pdf_page_number": int(config["pdf_page"]),
                "printed_page_number": int(config["printed_page"]),
                "extraction_method": "PDF word coordinates; value matched to nearest printed province-label row",
                "manual_review": "required",
            })
    return records


def require_standard_panel(wide: pd.DataFrame, label: str) -> None:
    if len(wide) != 62 or wide.duplicated(["province", "year"]).any():
        raise ValueError(f"{label}: expected unique 31 provinces x 2 years.")
    for year in (2023, 2024):
        provinces = set(wide.loc[wide["year"] == year, "province"])
        if provinces != set(PROVINCES):
            raise ValueError(f"{label} {year}: province coverage differs: missing={set(PROVINCES)-provinces}, extra={provinces-set(PROVINCES)}")


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    AUDIT.mkdir(parents=True, exist_ok=True)
    document = fitz.open(PDF)
    try:
        coordinate_rows = [record for variable, config in TABLES.items() for record in table_rows(document, config, variable)]
    finally:
        document.close()
    coordinates = pd.DataFrame(coordinate_rows)
    wide = coordinates.pivot(index=["province", "year"], columns="variable", values="value").reset_index()
    require_standard_panel(wide, "same-source power-yearbook panel")
    wide["wind_solar_generation_100m_kwh"] = (wide["wind_generation_100m_kwh"] + wide["solar_generation_100m_kwh"]).round(2)
    wide["thermal_generation_share"] = (wide["thermal_generation_100m_kwh"] / wide["total_generation_100m_kwh"]).round(6)
    meta = coordinates.groupby(["province", "year"], as_index=False).agg(
        province_text=("province_text", lambda x: " | ".join(sorted(set(x)))),
        province_y_coordinate=("province_y_coordinate", "mean"),
        max_label_value_y_gap=("label_value_y_gap", "max"),
        manual_review=("manual_review", "first"),
    )
    output = wide.merge(meta, on=["province", "year"], validate="one_to_one")
    for variable, prefix in [
        ("total_generation_100m_kwh", "total"), ("thermal_generation_100m_kwh", "thermal"),
        ("wind_generation_100m_kwh", "wind"), ("solar_generation_100m_kwh", "solar"),
        ("social_electricity_use_100m_kwh", "demand"),
    ]:
        config = TABLES[variable]
        output[f"{prefix}_source_table"] = config["table"]
    output["source_yearbook"] = "ChinaElectricPowerYearbook2025"
    output["pdf_page_number"] = "39;41;42;43;85"
    output["printed_page_number"] = "31;33;34;35;77"
    output["extraction_method"] = "Province-label/value-coordinate matching; see coordinate audit."
    output["notes"] = "2023 and 2024 are read from the same printed table columns."
    ordered = ["province", "year", "total_generation_100m_kwh", "thermal_generation_100m_kwh", "wind_generation_100m_kwh", "solar_generation_100m_kwh", "wind_solar_generation_100m_kwh", "thermal_generation_share", "social_electricity_use_100m_kwh", "source_yearbook", "total_source_table", "thermal_source_table", "wind_source_table", "solar_source_table", "demand_source_table", "pdf_page_number", "printed_page_number", "extraction_method", "manual_review", "province_text", "province_y_coordinate", "max_label_value_y_gap", "notes"]
    output = output[ordered].sort_values(["province", "year"])
    output.to_csv(PROCESSED / "power_yearbook_2025_core_2023_2024.csv", index=False, encoding="utf-8-sig")

    selected = {"\u5317\u4eac", "\u6cb3\u5317", "\u5185\u8499\u53e4", "\u4e0a\u6d77", "\u6c5f\u82cf", "\u5e7f\u4e1c", "\u56db\u5ddd", "\u4e91\u5357", "\u65b0\u7586", "\u897f\u85cf"}
    manual = coordinates[coordinates["province"].isin(selected)].copy()
    manual["extracted_value"] = manual.pop("value")
    manual["page_number"] = manual.pop("pdf_page_number")
    manual["table_name"] = manual.pop("source_table")
    manual["manual_checked"] = "pending visual review"
    manual["manual_result"] = "pending"
    manual["notes"] = "Review the printed province label, 2023 and 2024 cell values, and y-coordinate match."
    manual = manual[["province", "year", "variable", "extracted_value", "page_number", "table_name", "province_text", "province_y_coordinate", "value_y_coordinate", "x_coordinate", "label_value_y_gap", "manual_checked", "manual_result", "notes"]]
    manual.to_csv(AUDIT / "power_yearbook_2025_2023_2024_manual_check.csv", index=False, encoding="utf-8-sig")
    coordinates.to_csv(AUDIT / "power_yearbook_2025_2023_2024_coordinate_audit.csv", index=False, encoding="utf-8-sig")
    print(f"Created {len(output)} same-source rows and {len(manual)} manual-review rows.")


if __name__ == "__main__":
    main()
