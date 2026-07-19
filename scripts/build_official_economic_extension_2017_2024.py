"""Build a clearly labelled 2017--2024 *candidate* extension panel.

The formal baseline is not overwritten: 2017--2023 remains the official
regression sample.  The 2024 row comes from the later Power Yearbook and is
flagged as not same-source comparable to its preceding long-trend year.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
AUDIT = ROOT / "audit"


def main() -> None:
    readiness = pd.read_csv(AUDIT / "2025_extension_readiness.csv", encoding="utf-8-sig")
    if not readiness["status"].eq("PASS").all():
        raise ValueError("The 2024 extension cannot be built until every readiness check passes.")
    baseline = pd.read_csv(DATA / "province_power_official_economic_panel_2017_2023.csv", encoding="utf-8-sig")
    power = pd.read_csv(DATA / "province_power_main_panel_2017_2024.csv", encoding="utf-8-sig")
    controls = pd.read_csv(DATA / "official_economic_controls_2024.csv", encoding="utf-8-sig")
    source_power = pd.read_csv(DATA / "power_yearbook_2025_core_2023_2024.csv", encoding="utf-8-sig")

    if len(baseline) != 217 or baseline["year"].max() != 2023:
        raise ValueError("Baseline must be the existing 31-province 2017--2023 official panel.")
    power_2024 = power.loc[power["year"] == 2024].copy()
    if len(power_2024) != 31 or power_2024["province"].duplicated().any() or len(controls) != 31:
        raise ValueError("2024 power/controls must each contain exactly 31 unique provinces.")
    source_2024 = source_power.loc[source_power["year"] == 2024].set_index("province")
    for variable in [
        "total_generation_100m_kwh", "thermal_generation_100m_kwh",
        "wind_generation_100m_kwh", "solar_generation_100m_kwh",
        "wind_solar_generation_100m_kwh", "thermal_generation_share",
        "social_electricity_use_100m_kwh",
    ]:
        candidate = power_2024.set_index("province")[variable].sort_index()
        if not candidate.equals(source_2024[variable].sort_index()):
            raise ValueError(f"2024 main-panel {variable} does not exactly match the same-source extraction.")

    baseline = baseline.copy()
    baseline["generation_data_vintage"] = "energy_yearbook_2024"
    baseline["generation_source_yearbook"] = "China Energy Statistical Yearbook 2024"
    baseline["same_source_comparable_to_previous_year"] = baseline["year"].map(lambda y: "not_applicable_first_year" if y == 2017 else "yes")

    controls_columns = [
        "province", "gdp", "secondary_industry_value_added", "resident_population",
        "secondary_industry_share", "gdp_per_resident", "gdp_source", "population_source",
    ]
    extension = power_2024.merge(controls[controls_columns], on="province", how="inner", validate="one_to_one")
    extension["economic_control_vintage"] = "official_annual_yearbook"
    extension["generation_data_vintage"] = "power_yearbook_2025"
    extension["generation_source_yearbook"] = "China Electric Power Yearbook 2025"
    extension["same_source_comparable_to_previous_year"] = "no - preceding 2023 long trend uses China Energy Statistical Yearbook 2024"
    extension = extension.reindex(columns=baseline.columns)
    combined = pd.concat([baseline, extension], ignore_index=True).sort_values(["province", "year"]).reset_index(drop=True)
    if len(combined) != 248 or combined.duplicated(["province", "year"]).any():
        raise ValueError("Candidate extension must contain 248 unique province-year rows.")
    if set(combined.loc[combined["year"] == 2024, "province"]) != set(baseline["province"]):
        raise ValueError("Candidate extension has incorrect 2024 province coverage.")
    out = DATA / "province_power_official_economic_panel_2017_2024.csv"
    combined.to_csv(out, index=False, encoding="utf-8-sig")
    note = DATA / "province_power_official_economic_panel_2017_2024_README.md"
    note.write_text(
        "# 2017—2024官方经济控制变量扩展面板\n\n"
        "这是扩展/稳健性候选样本，不替代 `province_power_official_economic_panel_2017_2023.csv` 的正式基准地位。\n\n"
        "- 2017—2023 发电数据：`energy_yearbook_2024`。\n"
        "- 2024 发电数据：`power_yearbook_2025`。\n"
        "- 因此不得把扩展面板内的 2023—2024 直接称为长期序列中的同来源同比；正式的2023—2024变化见 `province_power_same_source_2023_2024.csv`。\n"
        "- 2024 GDP、第二产业增加值和年末常住人口均已通过31省、93个源单元格的独立复核。\n",
        encoding="utf-8",
    )
    print(f"Created candidate extension panel with {len(combined)} rows: {out}")


if __name__ == "__main__":
    main()
