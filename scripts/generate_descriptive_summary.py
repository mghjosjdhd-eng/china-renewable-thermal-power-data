"""Generate source-separated, non-causal descriptive tables.

The Energy Statistical Yearbook long trend ends in 2023.  The latest
2023--2024 comparison is calculated only from the two columns of the China
Electric Power Yearbook 2025.  The script intentionally does not calculate a
mixed-source 2023--2024 change.
"""

from __future__ import annotations

import csv
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(os.environ["PROJECT_ROOT"])
OUT = ROOT / "data" / "processed"
LONG_TREND = OUT / "province_power_long_trend_2017_2023.csv"
SAME_SOURCE = OUT / "province_power_same_source_2023_2024.csv"


def f(value: str) -> float | None:
    return None if value == "" else float(value)


def write(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


POWER_COLUMNS = [
    "total_generation_100m_kwh", "thermal_generation_100m_kwh",
    "wind_generation_100m_kwh", "solar_generation_100m_kwh",
    "wind_solar_generation_100m_kwh", "social_electricity_use_100m_kwh",
]


def annual_totals(panel: list[dict[str, str]], source_scope: str) -> list[dict[str, object]]:
    annual: list[dict[str, object]] = []
    for year in sorted({int(r["year"]) for r in panel}):
        subset = [r for r in panel if int(r["year"]) == year]
        output: dict[str, object] = {
            "year": year, "province_count": len(subset), "source_scope": source_scope,
        }
        for column in POWER_COLUMNS:
            values = [f(r[column]) for r in subset if f(r[column]) is not None]
            output[f"{column}_sum"] = round(sum(values), 2)
            output[f"{column}_non_missing"] = len(values)
        annual.append(output)
    return annual


def main() -> None:
    with LONG_TREND.open(encoding="utf-8-sig", newline="") as handle:
        long_trend = list(csv.DictReader(handle))
    with SAME_SOURCE.open(encoding="utf-8-sig", newline="") as handle:
        same_source = list(csv.DictReader(handle))

    write(OUT / "long_trend_annual_descriptive_totals_2017_2023.csv", annual_totals(long_trend, "China Energy Statistical Yearbook 2024, 2017-2023"))
    write(OUT / "same_source_annual_descriptive_totals_2023_2024.csv", annual_totals(same_source, "China Electric Power Yearbook 2025, 2023-2024"))

    by_province: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in same_source:
        by_province[row["province"]].append(row)

    changes: list[dict[str, object]] = []
    for province, rows in by_province.items():
        rows.sort(key=lambda r: int(r["year"]))
        for previous, current in zip(rows, rows[1:]):
            before_wind_solar = f(previous["wind_solar_generation_100m_kwh"])
            after_wind_solar = f(current["wind_solar_generation_100m_kwh"])
            before_thermal = f(previous["thermal_generation_100m_kwh"])
            after_thermal = f(current["thermal_generation_100m_kwh"])
            before_demand = f(previous["social_electricity_use_100m_kwh"])
            after_demand = f(current["social_electricity_use_100m_kwh"])
            if None in (before_wind_solar, after_wind_solar, before_thermal, after_thermal):
                continue
            delta_wind_solar = after_wind_solar - before_wind_solar
            delta_thermal = after_thermal - before_thermal
            if delta_wind_solar > 0 and delta_thermal < 0:
                pattern = "wind_solar_up_thermal_down"
            elif delta_wind_solar > 0 and delta_thermal >= 0:
                pattern = "wind_solar_up_thermal_up"
            else:
                pattern = "other"
            changes.append(
                {
                    "province": province,
                    "year": int(current["year"]),
                    "delta_wind_solar_100m_kwh": round(delta_wind_solar, 2),
                    "delta_thermal_100m_kwh": round(delta_thermal, 2),
                    "delta_social_electricity_use_100m_kwh": None if None in (before_demand, after_demand) else round(after_demand - before_demand, 2),
                    "descriptive_pattern": pattern,
                }
            )
    write(OUT / "province_same_source_wind_solar_thermal_changes_2024.csv", changes)

    pattern_summary: list[dict[str, object]] = []
    for year in sorted({r["year"] for r in changes}):
        subset = [r for r in changes if r["year"] == year]
        for pattern in ["wind_solar_up_thermal_down", "wind_solar_up_thermal_up", "other"]:
            pattern_summary.append({"year": year, "descriptive_pattern": pattern, "province_year_count": sum(r["descriptive_pattern"] == pattern for r in subset)})
    write(OUT / "same_source_wind_solar_thermal_change_pattern_summary_2024.csv", pattern_summary)
    (OUT / "descriptive_source_note.md").write_text(
        "# 描述性统计的来源边界\n\n"
        "- `long_trend_annual_descriptive_totals_2017_2023.csv` 仅用于2017—2023长期趋势，来源为《中国能源统计年鉴2024》。\n"
        "- `same_source_annual_descriptive_totals_2023_2024.csv` 与同目录的2024变化文件仅用于2023—2024同来源变化，来源为《中国电力统计年鉴2025》。\n"
        "- 本脚本不生成将两个来源拼接后的2023—2024同比。旧描述性输出保留作历史记录，不再作为正式分析输入。\n",
        encoding="utf-8",
    )
    print("Created source-separated descriptive tables in", OUT)


if __name__ == "__main__":
    main()
