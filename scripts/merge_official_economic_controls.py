"""Merge official provincial economic controls into the electricity panel.

The 2024 electricity observations are deliberately excluded: the official
economic-control series currently ends in 2023.  This makes the regression
sample internally consistent at 31 provinces x 7 years, while retaining the
2017-2024 electricity panel for descriptive work.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
POWER_PATH = DATA / "province_power_main_panel_2017_2024.csv"
CONTROLS_PATH = DATA / "official_economic_controls_2017_2023.csv"
OUT_PATH = DATA / "province_power_official_economic_panel_2017_2023.csv"
QUALITY_PATH = DATA / "province_power_official_economic_panel_2017_2023_quality_check.csv"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    power = [row for row in read_csv(POWER_PATH) if int(row["year"]) <= 2023]
    controls = read_csv(CONTROLS_PATH)
    controls_by_key = {(row["province"], row["year"]): row for row in controls}
    if len(power) != 217 or len(controls_by_key) != 217:
        raise RuntimeError(f"Expected 217 rows in both sources, got power={len(power)}, controls={len(controls_by_key)}")

    combined: list[dict[str, object]] = []
    for row in power:
        key = (row["province"], row["year"])
        control = controls_by_key.get(key)
        if control is None:
            raise RuntimeError(f"Missing official economic controls for {key}")
        output = dict(row)
        for field in (
            "gdp", "secondary_industry_value_added", "resident_population",
            "secondary_industry_share", "gdp_per_resident", "gdp_source", "population_source",
        ):
            output[field] = control[field]
        # Preserve published source precision while preventing binary floating
        # point artefacts in user-facing CSVs.
        for field in ("secondary_industry_share", "gdp_per_resident"):
            output[field] = round(float(output[field]), 6)
        output["economic_control_vintage"] = "official_annual_yearbook"
        combined.append(output)

    write_csv(OUT_PATH, combined)

    fields = [
        "total_generation_100m_kwh", "thermal_generation_100m_kwh",
        "wind_generation_100m_kwh", "solar_generation_100m_kwh",
        "social_electricity_use_100m_kwh", "gdp",
        "secondary_industry_value_added", "resident_population",
    ]
    quality: list[dict[str, object]] = []
    for year in range(2017, 2024):
        rows = [row for row in combined if int(row["year"]) == year]
        for field in fields:
            missing = sum(row[field] in ("", None) for row in rows)
            quality.append({
                "variable": field,
                "year": year,
                "expected_provinces": 31,
                "non_missing": 31 - missing,
                "missing": missing,
            })
    write_csv(QUALITY_PATH, quality)
    print(f"Created {OUT_PATH.name}: {len(combined)} rows; quality rows: {len(quality)}")


if __name__ == "__main__":
    main()
