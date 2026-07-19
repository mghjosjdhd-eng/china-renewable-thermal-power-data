"""Build the legacy compiled-control panel (historical comparison only).

For formal analysis use ``merge_official_economic_controls.py`` and
``province_power_official_economic_panel_2017_2023.csv``.  This script is
kept only to reproduce the earlier compiled-data version for reconciliation.
"""

from __future__ import annotations

import csv
import os
import warnings
from pathlib import Path

ROOT = Path(os.environ["PROJECT_ROOT"])
PROCESSED = ROOT / "data" / "processed"


def read(name: str) -> list[dict[str, str]]:
    with (PROCESSED / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    warnings.warn(
        "This creates a legacy mixed-source comparison panel. Use the official "
        "annual-yearbook panel for formal analysis.",
        stacklevel=2,
    )
    electricity = [r for r in read("province_power_main_panel_2017_2024.csv") if int(r["year"]) <= 2023]
    controls = {(r["province"], r["year"]): r for r in read("economic_controls_2017_2023.csv")}
    fields = list(electricity[0]) + [
        "gdp", "secondary_industry_value_added", "resident_population",
        "secondary_industry_share", "gdp_per_resident", "economic_control_source",
    ]
    merged: list[dict[str, str]] = []
    for row in electricity:
        control = controls.get((row["province"], row["year"]), {})
        merged.append(
            row
            | {
                "gdp": control.get("gdp", ""),
                "secondary_industry_value_added": control.get("secondary_industry_value_added", ""),
                "resident_population": control.get("resident_population", ""),
                "secondary_industry_share": control.get("secondary_industry_share", ""),
                "gdp_per_resident": control.get("gdp_per_resident", ""),
                "economic_control_source": control.get("source", ""),
            }
        )
    path = PROCESSED / "province_power_economic_panel_2017_2023.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(merged)
    print(f"Created: {path}")


if __name__ == "__main__":
    main()
