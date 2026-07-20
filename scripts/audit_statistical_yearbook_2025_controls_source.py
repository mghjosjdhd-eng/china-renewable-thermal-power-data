"""Independently reconcile all 2024 controls to ZIP-contained source cells.

This is deliberately independent of the extraction script: it reopens the
read-only ZIP members, locates province labels and the 2024 population header,
then compares all 93 raw source cells with the processed candidate file.
"""

from __future__ import annotations

import csv
import os
import zipfile
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(os.environ.get("PROJECT_ROOT", Path(__file__).resolve().parents[1]))
ZIP_PATH = Path(os.environ["STATISTICAL_YEARBOOK_2025"])
DATA = ROOT / "data" / "processed"
AUDIT = ROOT / "audit"


def norm(value: object) -> str:
    return "" if value is None else str(value).replace(" ", "").strip()


def rows_from_xlsx(blob: bytes) -> list[tuple[object, ...]]:
    workbook = load_workbook(BytesIO(blob), data_only=True, read_only=True)
    try:
        return list(workbook.active.iter_rows(values_only=True))
    finally:
        workbook.close()


def province_row(rows: list[tuple[object, ...]], province: str) -> tuple[int, tuple[object, ...]]:
    matches = [(idx, row) for idx, row in enumerate(rows, start=1) if row and norm(row[0]) == province]
    if len(matches) != 1:
        raise ValueError(f"Expected one source row for {province}, found {len(matches)}")
    return matches[0]


def main() -> None:
    with zipfile.ZipFile(ZIP_PATH) as archive:
        gdp_member = next(name for name in archive.namelist() if name.endswith("3-9 地区生产总值(2024年).xlsx"))
        pop_member = next(name for name in archive.namelist() if name.endswith("2-5 分地区年末人口数.xlsx"))
        gdp_rows = rows_from_xlsx(archive.read(gdp_member))
        pop_rows = rows_from_xlsx(archive.read(pop_member))
    if "地区生产总值" not in norm(gdp_rows[0][0]) or "亿元" not in norm(gdp_rows[2][0]):
        raise ValueError("GDP table title or unit mismatch.")
    if "分地区年末人口数" not in norm(pop_rows[0][0]) or "万人" not in norm(pop_rows[1][0]):
        raise ValueError("Population table title or unit mismatch.")
    year_columns = {idx for row in pop_rows[:8] for idx, cell in enumerate(row) if norm(cell) == "2024"}
    if len(year_columns) != 1:
        raise ValueError(f"Expected one population 2024 column, found {year_columns}.")
    pop_col = year_columns.pop()
    processed = {row["province"]: row for row in csv.DictReader((DATA / "official_economic_controls_2024.csv").open(encoding="utf-8-sig", newline=""))}
    if len(processed) != 31:
        raise ValueError("Processed 2024 controls must contain 31 provinces.")
    records: list[dict[str, object]] = []
    for province, output in processed.items():
        gdp_row_no, gdp_row = province_row(gdp_rows, province)
        pop_row_no, pop_row = province_row(pop_rows, province)
        pairs = [
            ("gdp", float(gdp_row[1]), float(output["gdp"]), gdp_row_no, "B"),
            ("secondary_industry_value_added", float(gdp_row[3]), float(output["secondary_industry_value_added"]), gdp_row_no, "D"),
            ("resident_population", float(pop_row[pop_col]), float(output["resident_population"]), pop_row_no, f"column_index_{pop_col + 1}"),
        ]
        for variable, source_value, output_value, source_row, source_col in pairs:
            records.append({
                "province": province, "year": 2024, "variable": variable,
                "source_value": source_value, "processed_value": output_value,
                "absolute_difference": abs(source_value - output_value),
                "source_row": source_row, "source_column": source_col,
                "status": "PASS" if abs(source_value - output_value) < 1e-9 else "FAIL",
            })
    AUDIT.mkdir(parents=True, exist_ok=True)
    path = AUDIT / "official_economic_controls_2024_source_cell_audit.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    failures = sum(row["status"] == "FAIL" for row in records)
    print(f"Audited {len(records)} source cells; failures: {failures}.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
