"""Independently audit the provincial electricity data pipeline.

The audit deliberately replays the two table-extraction scripts into temporary
folders and compares their output to the published CSV panels.  It also checks
that the local source workbooks are byte-for-byte the files stored in their
original yearbook ZIP archives, re-extracts 2024 data from the original PDF,
and reconciles both Excel verification sheets to the corresponding CSV files.

Raw yearbooks remain local and are never changed by this script.
"""

from __future__ import annotations

import csv
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

from openpyxl import load_workbook


ROOT = Path(os.environ.get("PROJECT_ROOT", Path(__file__).resolve().parents[1]))
RAW_ROOT = Path(os.environ.get("YEARBOOK_ROOT", r"D:\数据"))
PROCESSED = ROOT / "data" / "processed"
TMP = ROOT / "tmp"
AUDIT_TMP = TMP / "source_audit_replay"
OUTPUT = ROOT / "outputs" / "source_audit"
TOL = 1e-10


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def numeric_equal(left: object, right: object) -> bool:
    if left in (None, "") and right in (None, ""):
        return True
    try:
        return abs(float(left) - float(right)) <= TOL
    except (TypeError, ValueError):
        return str(left) == str(right)


results: list[dict[str, object]] = []


def record(check: str, status: str, detail: str, checked: int | None = None) -> None:
    results.append({"check": check, "status": status, "checked": checked or "", "detail": detail})


def select_zip(year: str, marker: str) -> Path:
    candidates = [path for path in RAW_ROOT.rglob("*.zip") if year in path.name and marker in str(path)]
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one {year} {marker} ZIP archive, found {len(candidates)}: {candidates}")
    return candidates[0]


def verify_archive_members(label: str, archive: Path, local_dir: Path, filenames: list[str]) -> None:
    def table_code(name: str) -> str | None:
        match = re.match(r"^(\d+-\d+)", name)
        return match.group(1) if match else None

    with zipfile.ZipFile(archive) as zipped:
        names = zipped.namelist()
        checked = 0
        mismatches: list[str] = []
        for filename in filenames:
            code = table_code(filename)
            local = next((path for path in local_dir.rglob("*") if path.is_file() and path.name == filename), None)
            # The 2021 ZIP lacks a Chinese filename encoding flag.  Its text
            # names therefore decode incorrectly in Python, but the published
            # table codes (such as 2-11 and 3-13) remain intact and unique.
            entry = next((name for name in names if table_code(PurePosixPath(name.replace("\\", "/")).name) == code), None)
            if local is None or entry is None:
                mismatches.append(f"{filename}: {'missing locally' if local is None else 'missing in archive'}")
                continue
            checked += 1
            if sha256_file(local) != sha256_bytes(zipped.read(entry)):
                mismatches.append(f"{filename}: byte hash differs")
        if mismatches:
            record(f"{label}: archive-to-local source files", "FAIL", "; ".join(mismatches), checked)
        else:
            record(f"{label}: archive-to-local source files", "PASS", "Every selected local source workbook is byte-identical to its ZIP archive entry.", checked)


def run(command: list[str], env: dict[str, str] | None = None) -> None:
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, env=env)
    if completed.returncode != 0:
        raise RuntimeError(f"Replay failed: {' '.join(command)}\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}")


def compare_csv_files(label: str, expected: Path, actual: Path) -> None:
    expected_rows = csv_rows(expected)
    actual_rows = csv_rows(actual)
    if len(expected_rows) != len(actual_rows):
        record(label, "FAIL", f"Row count differs: expected {len(expected_rows)}, actual {len(actual_rows)}.")
        return
    differences: list[str] = []
    for row_number, (left, right) in enumerate(zip(expected_rows, actual_rows), start=2):
        if list(left) != list(right):
            differences.append(f"row {row_number}: columns differ")
            continue
        for column in left:
            if not numeric_equal(left[column], right[column]):
                differences.append(f"row {row_number}, {column}: {left[column]!r} != {right[column]!r}")
                if len(differences) >= 5:
                    break
        if len(differences) >= 5:
            break
    if differences:
        record(label, "FAIL", "; ".join(differences), len(expected_rows))
    else:
        record(label, "PASS", "All rows and fields match after independent replay.", len(expected_rows))


def find_power_2025_pdf() -> Path:
    candidates = [path for path in RAW_ROOT.rglob("*.pdf") if "2025" in path.name and "电力" in str(path)]
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one 2025 power-yearbook PDF, found {len(candidates)}: {candidates}")
    return candidates[0]


def replay_source_extracts() -> None:
    if AUDIT_TMP.exists():
        shutil.rmtree(AUDIT_TMP)
    AUDIT_TMP.mkdir(parents=True)
    power_replay = AUDIT_TMP / "power2021"
    energy_replay = AUDIT_TMP / "energy2024"
    latest_replay = AUDIT_TMP / "power2025"
    power_replay.mkdir()
    energy_replay.mkdir()
    latest_replay.mkdir()

    run([
        "powershell.exe", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts" / "extract_power_yearbook_2021.ps1"),
        "-InputDirectory", str(TMP / "power2021"), "-OutputDirectory", str(power_replay),
    ])
    for name in ["power_yearbook_2021_2016_2020_long.csv", "power_panel_2016_2020.csv", "power_panel_2016_2020_quality_check.csv"]:
        compare_csv_files(f"Replay: China Electric Power Yearbook 2021 / {name}", PROCESSED / name, power_replay / name)

    run([
        "powershell.exe", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts" / "extract_energy_yearbook_2024.ps1"),
        "-InputDirectory", str(TMP / "energy2024"), "-OutputDirectory", str(energy_replay),
    ])
    for name in ["energy_yearbook_2024_generation_2016_2023_long.csv", "generation_panel_2016_2023.csv", "generation_panel_2016_2023_quality_check.csv"]:
        compare_csv_files(f"Replay: China Energy Statistical Yearbook 2024 / {name}", PROCESSED / name, energy_replay / name)

    env = os.environ.copy()
    env["POWER_YEARBOOK_2025"] = str(find_power_2025_pdf())
    env["OUTPUT_DIRECTORY"] = str(latest_replay)
    run([sys.executable, str(ROOT / "scripts" / "extract_power_yearbook_2025_core.py")], env=env)
    for name in ["power_yearbook_2025_2024_core.csv", "power_yearbook_2025_social_electricity_use_2020_2024.csv"]:
        compare_csv_files(f"Replay: China Electric Power Yearbook 2025 PDF / {name}", PROCESSED / name, latest_replay / name)


def check_main_panel() -> None:
    main = csv_rows(PROCESSED / "province_power_main_panel_2017_2024.csv")
    generation = {(r["province"], r["year"]): r for r in csv_rows(PROCESSED / "generation_panel_2016_2023.csv")}
    old_power = {(r["province"], r["year"]): r for r in csv_rows(PROCESSED / "power_panel_2016_2020.csv")}
    latest = {(r["province"], r["year"]): r for r in csv_rows(PROCESSED / "power_yearbook_2025_2024_core.csv")}
    latest_demand = {(r["province"], r["year"]): r for r in csv_rows(PROCESSED / "power_yearbook_2025_social_electricity_use_2020_2024.csv")}
    source_fields = ["total_generation_100m_kwh", "thermal_generation_100m_kwh", "wind_generation_100m_kwh", "solar_generation_100m_kwh"]
    differences: list[str] = []
    for row in main:
        key = (row["province"], row["year"])
        year = int(row["year"])
        source = latest[key] if year == 2024 else generation[key]
        for field in source_fields:
            if not numeric_equal(row[field], source[field]):
                differences.append(f"{key} {field}: {row[field]} != {source[field]}")
        expected_demand = latest_demand.get(key, {}).get("social_electricity_use_100m_kwh") if year >= 2020 else old_power[key]["social_electricity_use_100m_kwh"]
        if not numeric_equal(row["social_electricity_use_100m_kwh"], expected_demand):
            differences.append(f"{key} social_electricity_use_100m_kwh differs")
        wind, solar, thermal, total = (row[field] for field in ["wind_generation_100m_kwh", "solar_generation_100m_kwh", "thermal_generation_100m_kwh", "total_generation_100m_kwh"])
        # The published panel intentionally rounds these derived fields to
        # auditable display precision (0.01 for generation, six decimals for
        # the share), rather than exposing binary floating-point artefacts.
        expected_wind_solar = "" if wind == "" or solar == "" else round(float(wind) + float(solar), 2)
        expected_share = "" if thermal == "" or total in ("", "0") else round(float(thermal) / float(total), 6)
        if not numeric_equal(row["wind_solar_generation_100m_kwh"], expected_wind_solar):
            differences.append(f"{key} wind_solar_generation_100m_kwh arithmetic differs")
        if not numeric_equal(row["thermal_generation_share"], expected_share):
            differences.append(f"{key} thermal_generation_share arithmetic differs")
        if len(differences) >= 5:
            break
    if differences:
        record("Main panel reconciliation", "FAIL", "; ".join(differences), len(main))
    else:
        record("Main panel reconciliation", "PASS", "All 248 province-year rows match the stated source panels and derived-variable arithmetic.", len(main))


def check_workbook() -> None:
    workbook_path = next((ROOT / "outputs" / "energy_data_check").glob("*.xlsx"))
    raw_book = load_workbook(workbook_path, data_only=False)
    values_book = load_workbook(workbook_path, data_only=True)
    formula_cells = [cell.coordinate for sheet in raw_book.worksheets for row in sheet.iter_rows() for cell in row if isinstance(cell.value, str) and cell.value.startswith("=")]
    error_cells = [cell.coordinate for sheet in values_book.worksheets for row in sheet.iter_rows() for cell in row if isinstance(cell.value, str) and cell.value.startswith("#")]

    checks = [
        ("回归样本_2017_2023", PROCESSED / "province_power_official_economic_panel_2017_2023.csv"),
        ("描述性样本_2017_2024", PROCESSED / "province_power_main_panel_2017_2024.csv"),
    ]
    differences: list[str] = []
    total_checked = 0
    for sheet_name, csv_path in checks:
        sheet = values_book[sheet_name]
        rows = list(sheet.iter_rows(values_only=True))
        headers = [str(value) for value in rows[0]]
        spreadsheet_rows = [dict(zip(headers, row)) for row in rows[1:] if row[0] is not None]
        source_rows = csv_rows(csv_path)
        if len(spreadsheet_rows) != len(source_rows):
            differences.append(f"{sheet_name}: row count {len(spreadsheet_rows)} != {len(source_rows)}")
            continue
        for row_number, (sheet_row, source_row) in enumerate(zip(spreadsheet_rows, source_rows), start=2):
            for field in headers:
                if not numeric_equal(sheet_row.get(field), source_row.get(field)):
                    differences.append(f"{sheet_name} row {row_number}, {field}: {sheet_row.get(field)!r} != {source_row.get(field)!r}")
                    if len(differences) >= 5:
                        break
            if len(differences) >= 5:
                break
        total_checked += len(source_rows)
    expected_counts = {"B11": 217, "B12": 248}
    count_sheet = values_book["使用说明"]
    count_mismatches = [f"{cell} cached value={count_sheet[cell].value!r}, expected={expected}" for cell, expected in expected_counts.items() if count_sheet[cell].value != expected]
    if error_cells:
        differences.append(f"cached error cells={len(error_cells)}")
    if count_mismatches:
        differences.extend(count_mismatches)
    if differences:
        record("Excel verification workbook reconciliation", "FAIL", "; ".join(differences), total_checked)
    else:
        record("Excel verification workbook reconciliation", "PASS", f"Both data sheets exactly match their CSV panels; {len(formula_cells)} count formulas and no cached spreadsheet errors were found.", total_checked)


def write_report() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "source_to_processed_audit.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["check", "status", "checked", "detail"])
        writer.writeheader()
        writer.writerows(results)
    passed = sum(result["status"] == "PASS" for result in results)
    failed = len(results) - passed
    lines = [
        "# 年鉴原始文件—处理数据复核报告",
        "",
        f"- 检查项：{len(results)}；通过：{passed}；失败：{failed}。",
        "- 审计方法：源压缩包字节校验、独立回放提取、主面板重算、Excel 与 CSV 逐格核对。",
        "- 说明：2021 与 2024 年鉴在本地以原始 Excel 压缩包提供；2025 年电力年鉴以 PDF 提供。",
        "",
        "| 检查项 | 结果 | 已核对数量 | 说明 |",
        "|---|---|---:|---|",
    ]
    lines.extend(f"| {r['check']} | {r['status']} | {r['checked']} | {r['detail']} |" for r in results)
    (OUTPUT / "source_to_processed_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    power_zip = select_zip("2021", "电力")
    energy_zip = select_zip("2024", "能源")
    verify_archive_members(
        "China Electric Power Yearbook 2021",
        power_zip,
        TMP / "power2021",
        [path.name for path in (TMP / "power2021").glob("*.xls")],
    )
    verify_archive_members(
        "China Energy Statistical Yearbook 2024",
        energy_zip,
        TMP / "energy2024",
        [path.name for path in (TMP / "energy2024").rglob("*.xlsx") if path.name.startswith(("3-10_", "3-12_", "3-13_"))],
    )
    replay_source_extracts()
    check_main_panel()
    check_workbook()
    write_report()
    if any(result["status"] != "PASS" for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
