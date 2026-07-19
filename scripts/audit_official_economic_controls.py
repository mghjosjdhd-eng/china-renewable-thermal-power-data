"""Independently reconcile official economic-control CSVs with source tables."""

from __future__ import annotations

import csv
import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / "tmp" / "official_controls_raw"
DATA = ROOT / "data" / "processed"
OUT = ROOT / "outputs" / "official_controls_audit"


def load_builder():
    path = ROOT / "scripts" / "build_official_economic_controls.py"
    spec = importlib.util.spec_from_file_location("official_builder", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    if not TMP.exists():
        raise RuntimeError("Extracted official source tables are missing; run build_official_economic_controls.py first.")
    module = load_builder()
    official = {(row["province"], int(row["year"])): row for row in read_csv(DATA / "official_economic_controls_2017_2023.csv")}
    checks: list[dict[str, object]] = []

    population_title = "\u5206\u5730\u533a\u5e74\u672b\u4eba\u53e3\u6570"
    for data_year in range(2017, 2024):
        source_dir = TMP / str(data_year + 1)
        gdp_path = next(source_dir.glob("3-9_*.xls*"))
        population_path = next(path for path in source_dir.glob("*.xls*") if population_title in path.name)
        gdp_rows, gdp_values = module.read_workbook(gdp_path)
        population_rows, population_values = module.read_workbook(population_path)
        population_col = module.population_column(population_values, data_year)

        for province in module.PROVINCES:
            row = official[(province, data_year)]
            expected = {
                "gdp": round(module.as_number(gdp_values[gdp_rows[province] - 1][1]), 2),
                "secondary_industry_value_added": round(module.as_number(gdp_values[gdp_rows[province] - 1][3]), 2),
                "resident_population": round(module.as_number(population_values[population_rows[province] - 1][population_col]), 3),
            }
            for variable, source_value in expected.items():
                output_value = float(row[variable])
                passed = abs(source_value - output_value) < 1e-10
                checks.append({
                    "province": province,
                    "year": data_year,
                    "variable": variable,
                    "source_table_value": source_value,
                    "processed_value": output_value,
                    "difference": output_value - source_value,
                    "status": "PASS" if passed else "FAIL",
                })

    write_csv(OUT / "official_controls_source_reconciliation.csv", checks)
    passed = sum(row["status"] == "PASS" for row in checks)
    failed = len(checks) - passed
    (OUT / "official_controls_source_reconciliation.md").write_text(
        "# 官方经济控制变量：源表复核\n\n"
        f"- 核对单元格：{len(checks)}（217 个地区-年份单元 × 3 个原始变量）\n"
        f"- 通过：{passed}\n"
        f"- 不通过：{failed}\n\n"
        "核对方法：重新从已物化的《中国统计年鉴》表 3-9 和省级年末人口表读取数值，"
        "再按年鉴展示精度进行四舍五入后，与 `official_economic_controls_2017_2023.csv` 比较。\n",
        encoding="utf-8",
    )
    if failed:
        raise RuntimeError(f"Official-control audit failed for {failed} cells")
    print(f"PASS: {passed}/{len(checks)} source-to-processed checks")


if __name__ == "__main__":
    main()
