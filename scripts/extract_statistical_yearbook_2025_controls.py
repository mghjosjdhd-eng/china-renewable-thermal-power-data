"""Read 2024 provincial economic controls from China Statistical Yearbook 2025.

The source ZIP is read in place; no member is edited or copied into the
project's source directories.  Table titles, header fields, units and all 31
province rows are validated before the separate 2024 output is written.
"""

from __future__ import annotations

import csv
import hashlib
import os
import zipfile
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(os.environ.get("PROJECT_ROOT", Path(__file__).resolve().parents[1]))
ZIP_PATH = Path(os.environ["STATISTICAL_YEARBOOK_2025"])
PROCESSED = ROOT / "data" / "processed"
AUDIT = ROOT / "audit"
PROVINCES = [
    "\u5317\u4eac", "\u5929\u6d25", "\u6cb3\u5317", "\u5c71\u897f", "\u5185\u8499\u53e4", "\u8fbd\u5b81", "\u5409\u6797", "\u9ed1\u9f99\u6c5f",
    "\u4e0a\u6d77", "\u6c5f\u82cf", "\u6d59\u6c5f", "\u5b89\u5fbd", "\u798f\u5efa", "\u6c5f\u897f", "\u5c71\u4e1c", "\u6cb3\u5357",
    "\u6e56\u5317", "\u6e56\u5357", "\u5e7f\u4e1c", "\u5e7f\u897f", "\u6d77\u5357", "\u91cd\u5e86", "\u56db\u5ddd", "\u8d35\u5dde",
    "\u4e91\u5357", "\u897f\u85cf", "\u9655\u897f", "\u7518\u8083", "\u9752\u6d77", "\u5b81\u590f", "\u65b0\u7586",
]


def norm(value: object) -> str:
    return "" if value is None else str(value).strip().replace(" ", "")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_member(names: list[str], prefix: str, phrase: str) -> str:
    matches = [name for name in names if name.endswith(".xlsx") and Path(name).name.startswith(prefix) and phrase in Path(name).name]
    if len(matches) != 1:
        raise ValueError(f"Expected one member for {prefix} {phrase}, found {matches}")
    return matches[0]


def source_rows(workbook_bytes: bytes, member: str) -> tuple[str, list[tuple[object, ...]]]:
    workbook = load_workbook(BytesIO(workbook_bytes), data_only=True, read_only=True)
    try:
        sheet = workbook.active
        return sheet.title, list(sheet.iter_rows(values_only=True))
    finally:
        workbook.close()


def find_province_row(rows: list[tuple[object, ...]], province: str) -> tuple[object, ...]:
    matches = [row for row in rows if row and norm(row[0]) == province]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one row for {province}, found {len(matches)}")
    return matches[0]


def find_year_column(rows: list[tuple[object, ...]], year: int) -> int:
    matches: list[int] = []
    for row in rows[:8]:
        for index, value in enumerate(row):
            if value == year or norm(value) == str(year):
                matches.append(index)
    if len(set(matches)) != 1:
        raise ValueError(f"Expected one {year} population column, found {sorted(set(matches))}")
    return matches[0]


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    if not ZIP_PATH.exists():
        raise FileNotFoundError(ZIP_PATH)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    AUDIT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_PATH) as archive:
        gdp_member = find_member(archive.namelist(), "3-9", "\u5730\u533a\u751f\u4ea7\u603b\u503c")
        population_member = find_member(archive.namelist(), "2-5", "\u5206\u5730\u533a\u5e74\u672b\u4eba\u53e3\u6570")
        gdp_bytes = archive.read(gdp_member)
        population_bytes = archive.read(population_member)
    gdp_sheet, gdp_rows = source_rows(gdp_bytes, gdp_member)
    population_sheet, population_rows = source_rows(population_bytes, population_member)

    # Verify the actual titles and units, rather than relying on table numbers.
    if "\u5730\u533a\u751f\u4ea7\u603b\u503c" not in norm(gdp_rows[0][0]) or "\u4ebf\u5143" not in norm(gdp_rows[2][0]):
        raise ValueError("GDP source title or unit does not match the expected 2024 provincial GDP table.")
    if "\u5206\u5730\u533a\u5e74\u672b\u4eba\u53e3\u6570" not in norm(population_rows[0][0]) or "\u4e07\u4eba" not in norm(population_rows[1][0]):
        raise ValueError("Population source title or unit does not match the expected provincial year-end population table.")
    population_2024_col = find_year_column(population_rows, 2024)

    records: list[dict[str, object]] = []
    for province in PROVINCES:
        gdp_row = find_province_row(gdp_rows, province)
        population_row = find_province_row(population_rows, province)
        gdp = round(float(gdp_row[1]), 2)
        secondary = round(float(gdp_row[3]), 2)
        population = round(float(population_row[population_2024_col]), 3)
        if gdp <= 0 or secondary < 0 or population <= 0 or secondary > gdp:
            raise ValueError(f"{province}: invalid GDP/secondary/population values: {gdp}, {secondary}, {population}")
        records.append({
            "province": province,
            "year": 2024,
            "gdp": gdp,
            "secondary_industry_value_added": secondary,
            "resident_population": population,
            "secondary_industry_share": round(secondary / gdp, 6),
            "gdp_per_resident": round(gdp / population, 6),
            "gdp_source": "ChinaStatisticalYearbook2025_Table3_9",
            "population_source": "ChinaStatisticalYearbook2025_Table2_5",
            "source_yearbook": "China Statistical Yearbook 2025",
            "source_table": "3-9 \u5730\u533a\u751f\u4ea7\u603b\u503c(2024\u5e74); 2-5 \u5206\u5730\u533a\u5e74\u672b\u4eba\u53e3\u6570",
            "source_sheet": f"GDP:{gdp_sheet}; Population:{population_sheet}",
            "pdf_page_number": "not applicable: official Excel source",
            "printed_page_number": "not applicable: official Excel source",
            "original_unit": "GDP/second industry: 100m yuan; population: 10k persons",
            "conversion_factor": "1; no unit conversion",
            "manual_review": "required",
            "notes": "Population is the 2024 column in the provincial year-end population table.",
        })
    if len(records) != 31 or len({record["province"] for record in records}) != 31:
        raise ValueError("2024 official controls do not cover exactly the standard 31 provinces.")
    write_csv(PROCESSED / "official_economic_controls_2024.csv", records)

    quality = []
    for variable in ["gdp", "secondary_industry_value_added", "resident_population", "secondary_industry_share", "gdp_per_resident"]:
        values = [float(record[variable]) for record in records]
        quality.append({"variable": variable, "year": 2024, "expected_provinces": 31, "non_missing": sum(value is not None for value in values), "missing": sum(value is None for value in values), "minimum": min(values), "maximum": max(values), "status": "PASS"})
    quality.append({"variable": "province_year_key", "year": 2024, "expected_provinces": 31, "non_missing": 31, "missing": 0, "minimum": "", "maximum": "", "status": "PASS"})
    write_csv(PROCESSED / "official_economic_controls_2024_quality_check.csv", quality)

    previous_path = PROCESSED / "official_economic_controls_2017_2023.csv"
    previous = {row["province"]: row for row in csv.DictReader(previous_path.open(encoding="utf-8-sig", newline="")) if row["year"] == "2023"}
    manual = []
    for record in records:
        old = previous.get(record["province"], {})
        for variable in ("gdp", "secondary_industry_value_added", "resident_population"):
            old_value = float(old[variable]) if old else None
            new_value = float(record[variable])
            growth = None if old_value in (None, 0) else new_value / old_value - 1
            manual.append({"province": record["province"], "year": 2024, "variable": variable, "value_2023": old_value, "value_2024": new_value, "growth_rate": growth, "source_table": record["source_table"], "manual_checked": "pending visual review", "manual_result": "pending", "review_reason": "Review if absolute change is at least 30%; do not alter a source value automatically." if growth is not None and abs(growth) >= 0.30 else "Source-row and unit review pending."})
    write_csv(AUDIT / "official_economic_controls_2024_manual_review.csv", manual)
    provenance = [
        {"data_year": 2024, "yearbook_year": 2025, "variable_group": "gdp", "table": "3-9", "table_title": "\u5730\u533a\u751f\u4ea7\u603b\u503c(2024\u5e74)", "archive_member": gdp_member, "source_file_sha256": sha256(gdp_bytes), "source_sheet": gdp_sheet, "unit": "\u4ebf\u5143"},
        {"data_year": 2024, "yearbook_year": 2025, "variable_group": "population", "table": "2-5", "table_title": "\u5206\u5730\u533a\u5e74\u672b\u4eba\u53e3\u6570", "archive_member": population_member, "source_file_sha256": sha256(population_bytes), "source_sheet": population_sheet, "unit": "\u4e07\u4eba"},
    ]
    write_csv(AUDIT / "official_economic_controls_2024_provenance.csv", provenance)
    print("Created 31 official 2024 economic-control rows with quality, manual-review and provenance files.")


if __name__ == "__main__":
    main()
