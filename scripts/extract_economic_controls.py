"""Extract basic provincial economic controls from the local statistical panel."""

from __future__ import annotations

import csv
import os
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(os.environ["PROJECT_ROOT"])
INPUT = ROOT / "tmp" / "china_provincial_panel_1990_2023.xlsx"
OUTPUT = ROOT / "data" / "processed"
YEARS = list(range(2017, 2024))

TARGETS = {
    "地区生产总值": "gdp",
    "第二产业增加值": "secondary_industry_value_added",
    "年末常住人口": "resident_population",
}


def as_number(value: object) -> float | None:
    if value in (None, ""):
        return None
    return float(value)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    book = load_workbook(INPUT, read_only=True, data_only=True)
    sheet = book.worksheets[0]
    header = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
    year_columns = {
        int(str(value).strip()): index
        for index, value in enumerate(header)
        if str(value).strip().isdigit() and int(str(value).strip()) in YEARS
    }
    if len(year_columns) != len(YEARS):
        raise ValueError("The statistical panel does not contain all requested years.")

    observations: dict[tuple[str, int], dict[str, object]] = {}
    source_units: dict[str, str] = {}
    for row in sheet.iter_rows(min_row=2, values_only=True):
        province = row[1]
        indicator = row[5]
        if province is None or indicator not in TARGETS:
            continue
        variable = TARGETS[indicator]
        source_units[variable] = str(row[7] or "")
        for year, column in year_columns.items():
            record = observations.setdefault((str(province), year), {"province": str(province), "year": year})
            record[variable] = as_number(row[column])

    rows = list(observations.values())
    for record in rows:
        gdp = record.get("gdp")
        secondary = record.get("secondary_industry_value_added")
        population = record.get("resident_population")
        record["secondary_industry_share"] = None if gdp in (None, 0) or secondary is None else float(secondary) / float(gdp)
        record["gdp_per_resident"] = None if population in (None, 0) or gdp is None else float(gdp) / float(population)
        record["source"] = "LocalChinaProvincialPanel1990_2023"

    rows.sort(key=lambda r: (str(r["province"]), int(r["year"])))
    fields = [
        "province", "year", "gdp", "secondary_industry_value_added", "resident_population",
        "secondary_industry_share", "gdp_per_resident", "source",
    ]
    path = OUTPUT / "economic_controls_2017_2023.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    quality = []
    for field in fields[2:7]:
        for year in YEARS:
            subset = [r for r in rows if r["year"] == year]
            nonmissing = sum(r.get(field) is not None for r in subset)
            quality.append({"variable": field, "year": year, "expected_provinces": 31, "non_missing": nonmissing, "missing": 31 - nonmissing})
    with (OUTPUT / "economic_controls_2017_2023_quality_check.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(quality[0]))
        writer.writeheader()
        writer.writerows(quality)
    with (OUTPUT / "economic_controls_source_units.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["variable", "source_unit"])
        writer.writeheader()
        writer.writerows({"variable": k, "source_unit": v} for k, v in source_units.items())
    print(f"Created: {path}")


if __name__ == "__main__":
    main()
