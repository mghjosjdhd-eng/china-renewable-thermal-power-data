"""Separate long-trend data from same-source 2023--2024 changes.

No formal year-on-year calculation is made by joining 2023 from the Energy
Statistical Yearbook to 2024 from the Electric Power Yearbook.  Instead this
script makes both versions explicit and records their differences.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
AUDIT = ROOT / "audit"
VARIABLES = [
    "total_generation_100m_kwh", "thermal_generation_100m_kwh",
    "wind_generation_100m_kwh", "solar_generation_100m_kwh",
    "wind_solar_generation_100m_kwh", "thermal_generation_share",
    "social_electricity_use_100m_kwh",
]


def sign(value: float) -> int:
    return 1 if value > 0 else -1 if value < 0 else 0


def source_table_for(row: pd.Series, variable: str) -> str:
    """Keep the provenance of derived indicators explicit."""
    if variable == "wind_solar_generation_100m_kwh":
        return f"Derived: {row['wind_source_table']} + {row['solar_source_table']}"
    if variable == "thermal_generation_share":
        return f"Derived: {row['thermal_source_table']} / {row['total_source_table']}"
    mapping = {
        "total_generation_100m_kwh": "total_source_table",
        "thermal_generation_100m_kwh": "thermal_source_table",
        "wind_generation_100m_kwh": "wind_source_table",
        "solar_generation_100m_kwh": "solar_source_table",
        "social_electricity_use_100m_kwh": "demand_source_table",
    }
    return str(row[mapping[variable]])


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    AUDIT.mkdir(parents=True, exist_ok=True)
    main_panel = pd.read_csv(DATA / "province_power_main_panel_2017_2024.csv", encoding="utf-8-sig")
    same_source = pd.read_csv(DATA / "power_yearbook_2025_core_2023_2024.csv", encoding="utf-8-sig")
    energy_2023 = main_panel[main_panel["year"] == 2023].set_index("province")
    latest_2023 = same_source[same_source["year"] == 2023].set_index("province")
    latest_2024 = same_source[same_source["year"] == 2024].set_index("province")
    current_2024 = main_panel[main_panel["year"] == 2024].set_index("province")
    provinces = sorted(latest_2023.index)
    if len(provinces) != 31 or set(provinces) != set(latest_2024.index):
        raise ValueError("Same-source 2023--2024 panel does not cover the same 31 provinces.")

    # Long-run generation series remains the Energy Statistical Yearbook
    # vintage through 2023.  Electricity-use provenance is retained as-is
    # because it is a separate electric-power-yearbook series.
    long_trend = main_panel[main_panel["year"] <= 2023].copy()
    long_trend["generation_data_vintage"] = "energy_yearbook_2024"
    long_trend["same_source_comparable_to_previous_year"] = True
    long_trend.to_csv(DATA / "province_power_long_trend_2017_2023.csv", index=False, encoding="utf-8-sig")

    same_source_output = same_source.copy()
    same_source_output["generation_data_vintage"] = "power_yearbook_2025"
    same_source_output["same_source_comparable_to_previous_year"] = same_source_output["year"].eq(2024)
    same_source_output.to_csv(DATA / "province_power_same_source_2023_2024.csv", index=False, encoding="utf-8-sig")

    changes = []
    comparisons = []
    for province in provinces:
        for variable in VARIABLES:
            old = latest_2023.at[province, variable]
            new = latest_2024.at[province, variable]
            change = new - old if pd.notna(old) and pd.notna(new) else None
            growth = None if pd.isna(old) or old == 0 or pd.isna(new) else new / old - 1
            changes.append({
                "province": province, "variable": variable, "value_2023": old, "value_2024": new,
                "absolute_change": change, "growth_rate": growth,
                "source_yearbook": "ChinaElectricPowerYearbook2025",
                "source_table": source_table_for(latest_2024.loc[province], variable),
                "manual_review": "required" if growth is not None and abs(growth) >= 1 else "not flagged",
                "notes": "Growth rate is blank where 2023 equals zero or is missing.",
            })
            energy_value = energy_2023.at[province, variable]
            current_value = current_2024.at[province, variable]
            # This comparison is strictly between two reported 2023 values.
            # Do not accidentally mix in the 2024 value when measuring a
            # source-vintage difference.
            difference = old - energy_value if pd.notna(old) and pd.notna(energy_value) else None
            relative = None if pd.isna(energy_value) or energy_value == 0 or difference is None else difference / energy_value
            old_change = current_value - energy_value if pd.notna(current_value) and pd.notna(energy_value) else None
            same_change = change
            direction_difference = None if old_change is None or same_change is None else sign(old_change) != sign(same_change)
            comparisons.append({
                "province": province, "variable": variable,
                "energy_yearbook_2023": energy_value,
                "power_yearbook_2025_2023": old,
                "absolute_difference": abs(difference) if difference is not None else None,
                "signed_difference": difference,
                "relative_difference": relative,
                "direction_difference_for_2024_change": direction_difference,
                "likely_reason": "Later-yearbook revision, table precision, or source-vintage difference; not treated as a row-alignment error without manual evidence.",
                "manual_review": "required" if relative is not None and abs(relative) >= 0.01 else "not flagged",
                "notes": "Current 2024 main-panel value is compared separately below; 2023–2024 formal growth should use the same-source file.",
                "main_panel_2024": current_value,
                "same_source_2024": new,
                "main_2024_matches_same_source": bool(pd.notna(current_value) and pd.notna(new) and abs(current_value - new) < 1e-9),
            })
    changes_frame = pd.DataFrame(changes)
    comparisons_frame = pd.DataFrame(comparisons)
    changes_frame.to_csv(DATA / "power_yearbook_2025_same_source_change_2023_2024.csv", index=False, encoding="utf-8-sig")
    comparisons_frame.to_csv(AUDIT / "energy_vs_power_yearbook_2023_comparison.csv", index=False, encoding="utf-8-sig")

    threshold_summary = []
    relative = comparisons_frame["relative_difference"].abs()
    for threshold in (0.01, 0.05, 0.10, 0.20):
        threshold_summary.append(f"- Absolute relative difference at least {threshold:.0%}: {(relative >= threshold).sum()} of {relative.notna().sum()} comparable province-variable cells.")
    direction_count = comparisons_frame["direction_difference_for_2024_change"].fillna(False).sum()
    same_2024 = comparisons_frame["main_2024_matches_same_source"].sum()
    report = [
        "# 2023来源版本比较：能源统计年鉴与电力统计年鉴",
        "",
        "## 结论边界",
        "",
        "- 2023—2024 的正式同比应使用《中国电力统计年鉴2025》同一张表中的两列，而不是将能源年鉴2023与电力年鉴2024直接拼接。",
        "- 2017—2023 长期发电趋势继续使用《中国能源统计年鉴2024》；两套版本并存，不强行拼成无缝同比序列。",
        f"- 新提取的2024值与现有主面板逐变量比较：{same_2024} 个单元完全一致。",
        f"- 采用不同2023来源后，2024变化方向发生改变的省份—变量单元：{direction_count} 个。",
        "",
        "## 2023版本差异规模",
        "",
        *threshold_summary,
        "",
        "差异本身不能证明行错位或单位错误：它也可能来自后出年鉴的修订与显示精度变化。坐标审计和人工复核清单用于继续排查。",
    ]
    (AUDIT / "energy_vs_power_yearbook_2023_comparison.md").write_text("\n".join(report), encoding="utf-8")
    print("Created long-trend, same-source, same-source-change and source-comparison files.")


if __name__ == "__main__":
    main()
