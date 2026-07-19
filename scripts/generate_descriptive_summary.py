"""Generate non-causal descriptive tables for the assembled main panel."""

from __future__ import annotations

import csv
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(os.environ["PROJECT_ROOT"])
INPUT = ROOT / "data" / "processed" / "province_power_main_panel_2017_2024.csv"
OUT = ROOT / "data" / "processed"


def f(value: str) -> float | None:
    return None if value == "" else float(value)


def write(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    with INPUT.open(encoding="utf-8-sig", newline="") as handle:
        panel = list(csv.DictReader(handle))

    annual: list[dict[str, object]] = []
    for year in sorted({int(r["year"]) for r in panel}):
        subset = [r for r in panel if int(r["year"]) == year]
        output: dict[str, object] = {"year": year, "province_count": len(subset)}
        for column in [
            "total_generation_100m_kwh", "thermal_generation_100m_kwh",
            "wind_generation_100m_kwh", "solar_generation_100m_kwh",
            "wind_solar_generation_100m_kwh", "social_electricity_use_100m_kwh",
        ]:
            values = [f(r[column]) for r in subset if f(r[column]) is not None]
            output[f"{column}_sum"] = round(sum(values), 2)
            output[f"{column}_non_missing"] = len(values)
        annual.append(output)
    write(OUT / "main_panel_annual_descriptive_totals.csv", annual)

    by_province: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in panel:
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
    write(OUT / "province_annual_wind_solar_thermal_changes_2018_2024.csv", changes)

    pattern_summary: list[dict[str, object]] = []
    for year in range(2018, 2025):
        subset = [r for r in changes if r["year"] == year]
        for pattern in ["wind_solar_up_thermal_down", "wind_solar_up_thermal_up", "other"]:
            pattern_summary.append({"year": year, "descriptive_pattern": pattern, "province_year_count": sum(r["descriptive_pattern"] == pattern for r in subset)})
    write(OUT / "wind_solar_thermal_change_pattern_summary.csv", pattern_summary)
    print("Created descriptive tables in", OUT)


if __name__ == "__main__":
    main()
