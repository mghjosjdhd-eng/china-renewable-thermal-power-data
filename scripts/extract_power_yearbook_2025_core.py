"""Extract 2024 provincial core variables from China Electric Power Yearbook 2025.

The PDF text layer has a few garbled province labels, so values are read from
the rightmost (2024) table column and mapped by the published provincial order.
The script validates that each table yields exactly 31 observations.
"""

from __future__ import annotations

import csv
import os
import re
from pathlib import Path

import fitz

PROVINCES = [
    "北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江",
    "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南",
    "湖北", "湖南", "广东", "广西", "海南", "重庆", "四川", "贵州",
    "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆",
]

# PDF page numbers are one-based, as printed by the file viewer.
TABLES = {
    "total_generation_100m_kwh": 39,
    "thermal_generation_100m_kwh": 41,
    "wind_generation_100m_kwh": 42,
    "solar_generation_100m_kwh": 43,
    "social_electricity_use_100m_kwh": 85,
}

NUMBER = re.compile(r"-?\d+(?:\.\d+)?$")


def extract_2024_column(page: fitz.Page, expected: int) -> list[float]:
    """Return numerical words in the visual rightmost data column."""
    values: list[tuple[float, float]] = []
    for x0, y0, _x1, _y1, text, *_rest in page.get_text("words"):
        # In each relevant page, 2024 is the rightmost numeric column.
        if 500 < x0 < 600 and 90 < y0 < 780 and NUMBER.fullmatch(text):
            values.append((y0, float(text)))
    values.sort()
    result = [value for _y, value in values]
    if len(result) != expected:
        raise ValueError(
            f"Page {page.number + 1}: expected {expected} rightmost values, found {len(result)}."
        )
    return result


def extract_five_year_demand(page: fitz.Page) -> dict[int, list[float]]:
    """Read the 2020-2024 demand columns, including the national total row."""
    years = [2020, 2021, 2022, 2023, 2024]
    bands = [(180, 240), (260, 320), (340, 400), (430, 480), (515, 570)]
    result: dict[int, list[float]] = {}
    for year, (left, right) in zip(years, bands):
        values: list[tuple[float, float]] = []
        for x0, y0, _x1, _y1, text, *_rest in page.get_text("words"):
            if left < x0 < right and 120 < y0 < 780 and NUMBER.fullmatch(text):
                values.append((y0, float(text)))
        values.sort()
        column = [value for _y, value in values]
        if len(column) != 32:
            raise ValueError(f"Demand table, {year}: expected 32 values including national total, found {len(column)}.")
        result[year] = column[1:]
    return result


def main() -> None:
    pdf_path = Path(os.environ["POWER_YEARBOOK_2025"])
    out_dir = Path(os.environ["OUTPUT_DIRECTORY"])
    out_dir.mkdir(parents=True, exist_ok=True)
    document = fitz.open(pdf_path)
    columns: dict[str, list[float]] = {}
    for variable, page_no in TABLES.items():
        values = extract_2024_column(document[page_no - 1], 32 if variable.startswith("social_") else 31)
        if variable.startswith("social_"):
            # The demand table begins with one national-total row.
            values = values[1:]
        columns[variable] = values

    demand_by_year = extract_five_year_demand(document[TABLES["social_electricity_use_100m_kwh"] - 1])

    rows = []
    for index, province in enumerate(PROVINCES):
        total = columns["total_generation_100m_kwh"][index]
        thermal = columns["thermal_generation_100m_kwh"][index]
        wind = columns["wind_generation_100m_kwh"][index]
        solar = columns["solar_generation_100m_kwh"][index]
        rows.append(
            {
                "province": province,
                "year": 2024,
                "total_generation_100m_kwh": total,
                "thermal_generation_100m_kwh": thermal,
                "wind_generation_100m_kwh": wind,
                "solar_generation_100m_kwh": solar,
                "wind_solar_generation_100m_kwh": wind + solar,
                "thermal_generation_share": thermal / total,
                "social_electricity_use_100m_kwh": columns["social_electricity_use_100m_kwh"][index],
                "generation_source": "ChinaElectricPowerYearbook2025_Tables2_11_2_13_2_14_2_15",
                "demand_source": "ChinaElectricPowerYearbook2025_Table3_1",
            }
        )

    path = out_dir / "power_yearbook_2025_2024_core.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Created: {path}")

    demand_path = out_dir / "power_yearbook_2025_social_electricity_use_2020_2024.csv"
    demand_rows = [
        {"province": province, "year": year, "social_electricity_use_100m_kwh": demand_by_year[year][index], "source_table": "ChinaElectricPowerYearbook2025_Table3_1"}
        for year in demand_by_year
        for index, province in enumerate(PROVINCES)
    ]
    with demand_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(demand_rows[0]))
        writer.writeheader()
        writer.writerows(demand_rows)
    print(f"Created: {demand_path}")


if __name__ == "__main__":
    main()
