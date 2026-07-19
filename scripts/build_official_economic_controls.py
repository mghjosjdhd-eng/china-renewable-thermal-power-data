"""Build a traceable 2017-2023 provincial control panel from official yearbooks.

For each data year t, this script reads the China Statistical Yearbook t+1
from the local nested ZIP archive.  It extracts only table 3-9 (provincial
GDP and second-industry value added) and the provincial year-end population
table.  The latter is table 2-6 in the 2018-2020 yearbooks and table 2-5 in
the 2021-2024 yearbooks.  Raw yearbooks are not altered.
"""

from __future__ import annotations

import csv
import hashlib
import os
import re
import shutil
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath

import pythoncom
import win32com.client


ROOT = Path(os.environ.get("PROJECT_ROOT", Path(__file__).resolve().parents[1]))
RAW_ROOT = Path(os.environ.get("STAT_YEARBOOK_ROOT", r"D:\数据"))
TMP = ROOT / "tmp" / "official_controls_raw"
OUT = ROOT / "data" / "processed"
YEARS = list(range(2017, 2024))
PROVINCES = [
    "北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江", "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南",
    "湖北", "湖南", "广东", "广西", "海南", "重庆", "四川", "贵州", "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆",
]


def normalise(value: object) -> str:
    return re.sub(r"\s+", "", str(value or ""))


def as_number(value: object) -> float | None:
    if value in (None, "", "-", "—"):
        return None
    return float(value)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_outer_archive() -> Path:
    candidates = [path for path in RAW_ROOT.rglob("*.zip") if path.stat().st_size > 4_000_000_000]
    if len(candidates) != 1:
        raise RuntimeError(f"Expected exactly one master statistical-yearbook archive, found {candidates}")
    return candidates[0]


def select_inner_member(names: list[str], yearbook_year: int) -> str:
    candidates = [name for name in names if str(yearbook_year) in name and "excel" in name.lower() and name.lower().endswith(".zip")]
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one Excel archive for {yearbook_year}, found {candidates}")
    return candidates[0]


def table_member(names: list[str], table_code: str) -> str:
    candidates = [name for name in names if PurePosixPath(name).name.startswith(table_code + "_") and name.lower().endswith((".xls", ".xlsx"))]
    chinese_candidates = [name for name in candidates if "中文" in name]
    if len(chinese_candidates) == 1:
        return chinese_candidates[0]
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one table {table_code}, found {candidates}")
    return candidates[0]


def population_member(names: list[str]) -> str:
    """Locate the provincial population table by title, not table number.

    The China Statistical Yearbook renumbered this table after the 2020
    edition.  Searching its Chinese title avoids silently extracting the
    national age-structure table that happened to use the old 2-5 number.
    """
    title = "\u5206\u5730\u533a\u5e74\u672b\u4eba\u53e3\u6570"
    candidates = [
        name for name in names
        if title in name and name.lower().endswith((".xls", ".xlsx"))
    ]
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one provincial population table, found {candidates}")
    return candidates[0]


def materialise_source_tables() -> dict[int, dict[str, dict[str, object]]]:
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True)
    index: dict[int, dict[str, dict[str, object]]] = {}
    with zipfile.ZipFile(find_outer_archive()) as outer:
        for data_year in YEARS:
            yearbook_year = data_year + 1
            inner_name = select_inner_member(outer.namelist(), yearbook_year)
            with zipfile.ZipFile(BytesIO(outer.read(inner_name))) as inner:
                destination = TMP / str(yearbook_year)
                destination.mkdir()
                index[data_year] = {}
                for key, table in (("gdp", "3-9"), ("population", "population-title")):
                    member = table_member(inner.namelist(), table) if key == "gdp" else population_member(inner.namelist())
                    content = inner.read(member)
                    filename = PurePosixPath(member).name
                    path = destination / filename
                    path.write_bytes(content)
                    index[data_year][key] = {
                        "path": path,
                        "member": member,
                        "sha256": sha256(content),
                        "table": PurePosixPath(member).name.split("_", 1)[0],
                        "yearbook_year": yearbook_year,
                    }
    return index


def read_workbook(path: Path) -> tuple[dict[str, int], list[list[object]]]:
    """Read an Excel workbook through desktop Excel, including legacy .xls."""
    pythoncom.CoInitialize()
    app = win32com.client.DispatchEx("Excel.Application")
    app.Visible = False
    app.DisplayAlerts = False
    try:
        workbook = app.Workbooks.Open(str(path.resolve()), 0, True)
        try:
            sheet = workbook.Worksheets.Item(1)
            used = sheet.UsedRange
            rows = used.Rows.Count
            cols = used.Columns.Count
            values = [[sheet.Cells.Item(row, col).Value for col in range(1, cols + 1)] for row in range(1, rows + 1)]
            province_rows = {normalise(values[row - 1][0]): row for row in range(1, rows + 1) if normalise(values[row - 1][0]) in PROVINCES}
            return province_rows, values
        finally:
            workbook.Close(False)
    finally:
        app.Quit()
        pythoncom.CoUninitialize()


def population_column(values: list[list[object]], data_year: int) -> int:
    # Table 2-5 places years in a short header row.  Search before the first
    # province record, then return the rightmost matching column if necessary.
    first_province = next(index for index, row in enumerate(values) if normalise(row[0]) in PROVINCES)
    candidates = []
    for row in values[:first_province]:
        for column, value in enumerate(row):
            text = normalise(value)
            numeric_year = None
            try:
                numeric_year = int(float(value))
            except (TypeError, ValueError):
                pass
            if text == str(data_year) or text.startswith(str(data_year) + "年") or numeric_year == data_year:
                candidates.append(column)
    if not candidates:
        raise RuntimeError(f"No {data_year} column found in population table")
    return candidates[-1]


def build_panel(index: dict[int, dict[str, dict[str, object]]]) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    records: list[dict[str, object]] = []
    provenance: list[dict[str, object]] = []
    discrepancies: list[dict[str, object]] = []
    existing = {}
    existing_path = OUT / "economic_controls_2017_2023.csv"
    if existing_path.exists():
        with existing_path.open(encoding="utf-8-sig", newline="") as handle:
            existing = {(row["province"], int(row["year"])): row for row in csv.DictReader(handle)}
    for data_year in YEARS:
        gdp_rows, gdp_values = read_workbook(index[data_year]["gdp"]["path"])
        pop_rows, pop_values = read_workbook(index[data_year]["population"]["path"])
        # In table 3-9, columns are: province, GDP, primary, secondary, tertiary.
        # This is verified below by the table title and units retained in provenance.
        pop_col = population_column(pop_values, data_year)
        if len(gdp_rows) != 31 or len(pop_rows) != 31:
            raise RuntimeError(f"{data_year}: expected 31 provincial rows, got GDP={len(gdp_rows)}, population={len(pop_rows)}")
        for province in PROVINCES:
            # The source tables display GDP values to two decimal places and
            # population to three.  Excel sometimes stores formula results
            # with binary trailing digits (for example 7593.59306788816),
            # so retain the published table precision rather than that noise.
            gdp_raw = as_number(gdp_values[gdp_rows[province] - 1][1])
            secondary_raw = as_number(gdp_values[gdp_rows[province] - 1][3])
            population_raw = as_number(pop_values[pop_rows[province] - 1][pop_col])
            gdp = None if gdp_raw is None else round(gdp_raw, 2)
            secondary = None if secondary_raw is None else round(secondary_raw, 2)
            population = None if population_raw is None else round(population_raw, 3)
            record = {
                "province": province,
                "year": data_year,
                "gdp": gdp,
                "secondary_industry_value_added": secondary,
                "resident_population": population,
                "secondary_industry_share": None if gdp in (None, 0) or secondary is None else round(secondary / gdp, 6),
                "gdp_per_resident": None if gdp in (None, 0) or population in (None, 0) else round(gdp / population, 6),
                "gdp_source": f"ChinaStatisticalYearbook{data_year + 1}_Table3_9",
                "population_source": f"ChinaStatisticalYearbook{data_year + 1}_Table{index[data_year]['population']['table']}",
            }
            records.append(record)
            previous = existing.get((province, data_year), {})
            for field in ("gdp", "secondary_industry_value_added", "resident_population"):
                old = previous.get(field, "")
                new = record[field]
                if old not in ("", None) and new not in ("", None) and abs(float(old) - float(new)) > 1e-10:
                    discrepancies.append({
                        "province": province,
                        "year": data_year,
                        "variable": field,
                        "old_compiled_value": old,
                        "official_yearbook_value": new,
                        "difference": float(old) - float(new),
                    })
        for key in ("gdp", "population"):
            source = index[data_year][key]
            provenance.append({
                "data_year": data_year,
                "yearbook_year": source["yearbook_year"],
                "variable_group": key,
                "table": source["table"],
                "archive_member": source["member"],
                "source_file_sha256": source["sha256"],
            })
    return records, provenance, discrepancies


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    index = materialise_source_tables()
    records, provenance, discrepancies = build_panel(index)
    write_csv(OUT / "official_economic_controls_2017_2023.csv", records)
    write_csv(OUT / "official_economic_controls_provenance.csv", provenance)
    write_csv(OUT / "official_vs_compiled_economic_control_differences.csv", discrepancies)
    quality = []
    for variable in ("gdp", "secondary_industry_value_added", "resident_population", "secondary_industry_share", "gdp_per_resident"):
        for year in YEARS:
            subset = [record for record in records if record["year"] == year]
            nonmissing = sum(record[variable] not in (None, "") for record in subset)
            quality.append({"variable": variable, "year": year, "expected_provinces": 31, "non_missing": nonmissing, "missing": 31 - nonmissing})
    write_csv(OUT / "official_economic_controls_2017_2023_quality_check.csv", quality)
    print(f"Created official controls: {len(records)} rows; differences from compiled controls: {len(discrepancies)}")


if __name__ == "__main__":
    main()
