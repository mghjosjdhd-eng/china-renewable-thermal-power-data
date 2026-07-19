"""Build the thesis-ready province-year main panel without modifying sources."""

from __future__ import annotations

import csv
import os
from pathlib import Path

ROOT = Path(os.environ["PROJECT_ROOT"])
PROCESSED = ROOT / "data" / "processed"


def read_csv(name: str) -> list[dict[str, str]]:
    with (PROCESSED / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def number(value: str | None) -> float | None:
    return None if value in (None, "") else float(value)


def display_number(value: float | None, digits: int = 2) -> float | None:
    """Keep published precision and prevent binary floating-point artefacts."""
    return None if value is None else round(value, digits)


def main() -> None:
    generation = read_csv("generation_panel_2016_2023.csv")
    old_power = read_csv("power_panel_2016_2020.csv")
    newest = read_csv("power_yearbook_2025_2024_core.csv")
    newest_demand = read_csv("power_yearbook_2025_social_electricity_use_2020_2024.csv")

    old_by_key = {(r["province"], int(r["year"])): r for r in old_power}
    latest_demand = {(r["province"], int(r["year"])): number(r["social_electricity_use_100m_kwh"]) for r in newest_demand}

    rows: list[dict[str, object]] = []
    # 2017 is the first year with wind and solar series in the later Energy
    # Yearbook workbook, which gives the main sample a consistent core series.
    for source in generation:
        year = int(source["year"])
        if year < 2017:
            continue
        province = source["province"]
        old = old_by_key.get((province, year), {})
        thermal = display_number(number(source["thermal_generation_100m_kwh"]))
        total = display_number(number(source["total_generation_100m_kwh"]))
        wind = display_number(number(source["wind_generation_100m_kwh"]))
        solar = display_number(number(source["solar_generation_100m_kwh"]))
        demand = display_number(number(old.get("social_electricity_use_100m_kwh"))) if year <= 2020 else None
        rows.append(
            {
                "province": province,
                "year": year,
                "total_generation_100m_kwh": total,
                "thermal_generation_100m_kwh": thermal,
                "wind_generation_100m_kwh": wind,
                "solar_generation_100m_kwh": solar,
                "wind_solar_generation_100m_kwh": None if wind is None or solar is None else display_number(wind + solar),
                "thermal_generation_share": None if total in (None, 0) or thermal is None else display_number(thermal / total, 6),
                "social_electricity_use_100m_kwh": demand,
                "thermal_utilization_hours": number(old.get("thermal_utilization_hours")),
                "raw_coal_power_10k_ton": number(old.get("raw_coal_power_10k_ton")),
                "transmission_route_length": number(old.get("transmission_route_length")),
                "grid_investment": number(old.get("grid_investment")),
                "generation_source": "ChinaEnergyStatisticalYearbook2024_Tables3_10_3_12_3_13",
                "demand_source": "ChinaElectricPowerYearbook2021_Table3_1" if demand is not None else "pending",
            }
        )

    # Demand in the 2025 power yearbook is the more recent source for 2020-24.
    # It replaces the 2020 overlap and supplies 2021-24.
    for row in rows:
        key = (str(row["province"]), int(row["year"]))
        if key in latest_demand:
            row["social_electricity_use_100m_kwh"] = display_number(latest_demand[key])
            row["demand_source"] = "ChinaElectricPowerYearbook2025_Table3_1"

    for source in newest:
        total = display_number(number(source["total_generation_100m_kwh"]))
        thermal = display_number(number(source["thermal_generation_100m_kwh"]))
        wind = display_number(number(source["wind_generation_100m_kwh"]))
        solar = display_number(number(source["solar_generation_100m_kwh"]))
        rows.append({
            "province": source["province"],
            "year": 2024,
            "total_generation_100m_kwh": total,
            "thermal_generation_100m_kwh": thermal,
            "wind_generation_100m_kwh": wind,
            "solar_generation_100m_kwh": solar,
            "wind_solar_generation_100m_kwh": None if wind is None or solar is None else display_number(wind + solar),
            "thermal_generation_share": None if total in (None, 0) or thermal is None else display_number(thermal / total, 6),
            "social_electricity_use_100m_kwh": display_number(number(source["social_electricity_use_100m_kwh"])),
            "thermal_utilization_hours": None,
            "raw_coal_power_10k_ton": None,
            "transmission_route_length": None,
            "grid_investment": None,
            "generation_source": source["generation_source"],
            "demand_source": source["demand_source"],
        })

    rows.sort(key=lambda r: (str(r["province"]), int(r["year"])))
    fields = [
        "province", "year", "total_generation_100m_kwh", "thermal_generation_100m_kwh",
        "wind_generation_100m_kwh", "solar_generation_100m_kwh", "wind_solar_generation_100m_kwh",
        "thermal_generation_share", "social_electricity_use_100m_kwh", "thermal_utilization_hours",
        "raw_coal_power_10k_ton", "transmission_route_length", "grid_investment",
        "generation_source", "demand_source",
    ]
    main_path = PROCESSED / "province_power_main_panel_2017_2024.csv"
    with main_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    quality: list[dict[str, object]] = []
    for field in fields[2:13]:
        for year in range(2017, 2025):
            records = [r for r in rows if int(r["year"]) == year]
            nonmissing = sum(r.get(field) not in (None, "") for r in records)
            quality.append({"variable": field, "year": year, "expected_provinces": 31, "non_missing": nonmissing, "missing": 31 - nonmissing})
    quality_path = PROCESSED / "province_power_main_panel_2017_2024_quality_check.csv"
    with quality_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(quality[0]))
        writer.writeheader()
        writer.writerows(quality)
    print(f"Created: {main_path}")
    print(f"Created: {quality_path}")


if __name__ == "__main__":
    main()
