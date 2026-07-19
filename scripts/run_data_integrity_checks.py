"""Run reproducible integrity and source-overlap checks for the thesis panels.

This script does not alter source data.  It emits both strict pass/fail rules
and review flags: a large renewable year-on-year increase is a review item,
not automatically an error.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
OUT = ROOT / "outputs" / "data_integrity"
PROVINCES = [
    "北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江", "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南",
    "湖北", "湖南", "广东", "广西", "海南", "重庆", "四川", "贵州", "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆",
]


def read_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED / name, encoding="utf-8-sig")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    checks: list[dict[str, object]] = []

    def record(dataset: str, check: str, passed: bool, severity: str, affected: int, detail: str) -> None:
        checks.append({
            "dataset": dataset,
            "check": check,
            "status": "PASS" if passed else "FAIL",
            "severity_if_failed": severity,
            "affected_records": affected,
            "detail": detail,
        })

    main_panel = read_csv("province_power_main_panel_2017_2024.csv")
    official = read_csv("province_power_official_economic_panel_2017_2023.csv")
    main_panel["year"] = main_panel["year"].astype(int)
    official["year"] = official["year"].astype(int)

    # Strict main-panel checks.
    record("main_panel", "expected row count", len(main_panel) == 248, "Critical", abs(len(main_panel) - 248), "Expected 31 provinces × 8 years (2017-2024).")
    duplicate_main = main_panel.duplicated(["province", "year"], keep=False)
    record("main_panel", "province-year key uniqueness", not duplicate_main.any(), "Critical", int(duplicate_main.sum()), "Each province-year key must occur once.")
    for year in range(2017, 2025):
        subset = main_panel.loc[main_panel["year"] == year, "province"]
        missing = sorted(set(PROVINCES) - set(subset))
        unexpected = sorted(set(subset) - set(PROVINCES))
        record("main_panel", f"standard province coverage {year}", len(subset) == 31 and not missing and not unexpected, "Critical", len(missing) + len(unexpected), f"Missing={missing}; unexpected={unexpected}")

    core_nonnegative = ["total_generation_100m_kwh", "thermal_generation_100m_kwh", "wind_generation_100m_kwh", "solar_generation_100m_kwh", "social_electricity_use_100m_kwh"]
    for variable in core_nonnegative:
        invalid = main_panel[variable].notna() & (main_panel[variable] < 0)
        record("main_panel", f"non-negative {variable}", not invalid.any(), "High", int(invalid.sum()), "Generation and electricity-use quantities cannot be negative.")

    thermal_exceeds_total = main_panel["thermal_generation_100m_kwh"] > main_panel["total_generation_100m_kwh"] + 1e-9
    record("main_panel", "thermal generation does not exceed total generation", not thermal_exceeds_total.any(), "High", int(thermal_exceeds_total.sum()), "Thermal generation must not exceed total generation.")
    invalid_share = main_panel["thermal_generation_share"].notna() & ~main_panel["thermal_generation_share"].between(0, 1)
    record("main_panel", "thermal share lies in [0,1]", not invalid_share.any(), "High", int(invalid_share.sum()), "Thermal-generation share is a bounded ratio.")
    wind_solar_input = main_panel[["wind_generation_100m_kwh", "solar_generation_100m_kwh"]].notna().all(axis=1)
    wind_solar_bad = wind_solar_input & ((main_panel["wind_solar_generation_100m_kwh"] - main_panel["wind_generation_100m_kwh"] - main_panel["solar_generation_100m_kwh"]).abs() > 0.005)
    record("main_panel", "wind+solar arithmetic", not wind_solar_bad.any(), "High", int(wind_solar_bad.sum()), "Wind-solar total must equal wind plus solar to the published 0.01 unit precision.")
    share_input = main_panel[["thermal_generation_100m_kwh", "total_generation_100m_kwh"]].notna().all(axis=1) & (main_panel["total_generation_100m_kwh"] != 0)
    share_bad = share_input & ((main_panel["thermal_generation_share"] - main_panel["thermal_generation_100m_kwh"] / main_panel["total_generation_100m_kwh"]).abs() > 0.000001)
    record("main_panel", "thermal-share arithmetic", not share_bad.any(), "High", int(share_bad.sum()), "Thermal share must reconcile to thermal/total generation.")

    # Strict official economic-panel checks.
    record("official_economic_panel", "expected row count", len(official) == 217, "Critical", abs(len(official) - 217), "Expected 31 provinces × 7 years (2017-2023).")
    duplicate_official = official.duplicated(["province", "year"], keep=False)
    record("official_economic_panel", "province-year key uniqueness", not duplicate_official.any(), "Critical", int(duplicate_official.sum()), "Each province-year key must occur once.")
    for year in range(2017, 2024):
        subset = official.loc[official["year"] == year, "province"]
        missing = sorted(set(PROVINCES) - set(subset))
        unexpected = sorted(set(subset) - set(PROVINCES))
        record("official_economic_panel", f"standard province coverage {year}", len(subset) == 31 and not missing and not unexpected, "Critical", len(missing) + len(unexpected), f"Missing={missing}; unexpected={unexpected}")
    for variable in ["gdp", "secondary_industry_value_added", "resident_population"]:
        invalid = official[variable].isna() | (official[variable] <= 0)
        record("official_economic_panel", f"positive and complete {variable}", not invalid.any(), "High", int(invalid.sum()), "Core economic controls must be positive and non-missing.")
    secondary_exceeds_gdp = official["secondary_industry_value_added"] > official["gdp"] + 1e-9
    record("official_economic_panel", "secondary industry does not exceed GDP", not secondary_exceeds_gdp.any(), "High", int(secondary_exceeds_gdp.sum()), "Second-industry value added must not exceed GDP.")
    # These two published derivatives are rounded to six decimal places.
    derived_tolerance = 0.5e-6 + 1e-12
    secondary_share_bad = (official["secondary_industry_share"] - official["secondary_industry_value_added"] / official["gdp"]).abs() > derived_tolerance
    record("official_economic_panel", "secondary-share arithmetic", not secondary_share_bad.any(), "High", int(secondary_share_bad.sum()), "Secondary-industry share must reconcile to its numerator and denominator within six-decimal published precision.")
    gdppc_bad = (official["gdp_per_resident"] - official["gdp"] / official["resident_population"]).abs() > derived_tolerance
    record("official_economic_panel", "GDP-per-resident arithmetic", not gdppc_bad.any(), "High", int(gdppc_bad.sum()), "GDP per resident must reconcile to GDP/population within six-decimal published precision.")

    # Review flags: not failures, because genuine renewable expansion can be steep.
    yoy_rows: list[pd.DataFrame] = []
    repeat_rows: list[pd.DataFrame] = []
    for variable in ["total_generation_100m_kwh", "thermal_generation_100m_kwh", "wind_generation_100m_kwh", "solar_generation_100m_kwh", "social_electricity_use_100m_kwh"]:
        work = main_panel[["province", "year", variable]].sort_values(["province", "year"]).copy()
        work["previous_value"] = work.groupby("province")[variable].shift(1)
        work["yoy_change_percent"] = (work[variable] / work["previous_value"] - 1) * 100
        flagged = work[work["yoy_change_percent"].abs() >= 100].copy()
        flagged.insert(2, "variable", variable)
        flagged["review_reason"] = "Absolute year-on-year change is at least 100%; verify source table and explain genuine structural changes."
        yoy_rows.append(flagged)
        repeated = work[work[variable].notna() & work["previous_value"].notna() & (work[variable] == work["previous_value"])].copy()
        repeated.insert(2, "variable", variable)
        repeated["review_reason"] = "Adjacent annual values are identical; this is a review flag, not an automatic error."
        repeat_rows.append(repeated)
    pd.concat(yoy_rows, ignore_index=True).to_csv(PROCESSED / "main_panel_yoy_review_flags.csv", index=False, encoding="utf-8-sig")
    pd.concat(repeat_rows, ignore_index=True).to_csv(PROCESSED / "main_panel_adjacent_repeat_review.csv", index=False, encoding="utf-8-sig")

    supplement = main_panel[["province", "year", "grid_investment", "raw_coal_power_10k_ton"]].sort_values(["province", "year"]).copy()
    supplemental_flags: list[dict[str, object]] = []
    for province, group in supplement.groupby("province"):
        group = group.sort_values("year")
        for variable in ["grid_investment", "raw_coal_power_10k_ton"]:
            for current, previous in zip(group.iloc[1:].itertuples(index=False), group.iloc[:-1].itertuples(index=False)):
                current_value = getattr(current, variable)
                previous_value = getattr(previous, variable)
                if pd.notna(current_value) and pd.notna(previous_value) and current_value == previous_value:
                    supplemental_flags.append({"province": province, "year": current.year, "variable": variable, "previous_value": previous_value, "value": current_value, "flag": "exact_adjacent_repeat", "review_action": "Check original yearbook table, row and column alignment."})
                if variable == "raw_coal_power_10k_ton" and pd.notna(current_value) and pd.notna(previous_value) and previous_value != 0:
                    pct = (current_value / previous_value - 1) * 100
                    if abs(pct) >= 100:
                        supplemental_flags.append({"province": province, "year": current.year, "variable": variable, "previous_value": previous_value, "value": current_value, "flag": "yoy_change_at_least_100_percent", "review_action": f"Check original yearbook table and unit; observed change={pct:.1f}%."})
    pd.DataFrame(supplemental_flags).to_csv(PROCESSED / "supplementary_indicator_manual_review.csv", index=False, encoding="utf-8-sig")

    # Compare source-yearbook overlaps; this is a consistency report, not a claim that editions must match exactly.
    energy = read_csv("generation_panel_2016_2023.csv")
    power_old = read_csv("power_panel_2016_2020.csv")
    demand_latest = read_csv("power_yearbook_2025_social_electricity_use_2020_2024.csv")
    adopted = main_panel.set_index(["province", "year"])
    energy = energy.set_index(["province", "year"])
    power_old = power_old.set_index(["province", "year"])
    demand_latest = demand_latest.set_index(["province", "year"])
    overlap: list[dict[str, object]] = []
    for year in range(2017, 2021):
        for province in PROVINCES:
            key = (province, year)
            for variable in ["total_generation_100m_kwh", "thermal_generation_100m_kwh", "wind_generation_100m_kwh", "solar_generation_100m_kwh"]:
                old_value = power_old.loc[key, variable] if key in power_old.index else None
                newer_value = energy.loc[key, variable] if key in energy.index else None
                if pd.notna(old_value) and pd.notna(newer_value):
                    signed_difference = newer_value - old_value
                    overlap.append({"comparison": "PowerYearbook2021_vs_EnergyYearbook2024", "province": province, "year": year, "variable": variable, "older_source_value": old_value, "newer_source_value": newer_value, "signed_difference": signed_difference, "absolute_difference": abs(signed_difference), "relative_difference_percent": None if old_value == 0 else (newer_value / old_value - 1) * 100, "final_adopted_value": adopted.loc[key, variable], "adoption_rule": "Use the later Energy Statistical Yearbook 2024 for 2017-2023 generation series."})
    for province in PROVINCES:
        key = (province, 2020)
        old_value = power_old.loc[key, "social_electricity_use_100m_kwh"]
        newer_value = demand_latest.loc[key, "social_electricity_use_100m_kwh"]
        signed_difference = newer_value - old_value
        overlap.append({"comparison": "PowerYearbook2021_vs_PowerYearbook2025", "province": province, "year": 2020, "variable": "social_electricity_use_100m_kwh", "older_source_value": old_value, "newer_source_value": newer_value, "signed_difference": signed_difference, "absolute_difference": abs(signed_difference), "relative_difference_percent": None if old_value == 0 else (newer_value / old_value - 1) * 100, "final_adopted_value": adopted.loc[key, "social_electricity_use_100m_kwh"], "adoption_rule": "Use the later Power Statistical Yearbook 2025 for 2020-2024 electricity-use series."})
    pd.DataFrame(overlap).to_csv(PROCESSED / "cross_yearbook_overlap_comparison.csv", index=False, encoding="utf-8-sig")

    manifest = [
        {"yearbook_name": "中国能源统计年鉴", "publication_year": 2024, "data_years": "2016-2023", "table_number": "3-10; 3-12; 3-13", "table_title": "地区发电量、火力发电量、风力和太阳能发电量", "unit": "亿千瓦时", "source_page_or_sheet": "Excel tables 3-10, 3-12, 3-13", "extraction_script": "extract_energy_yearbook_2024.ps1", "adoption_note": "2017-2023 generation series", "raw_file_published": "No; copyright-protected local source"},
        {"yearbook_name": "中国电力统计年鉴", "publication_year": 2021, "data_years": "2016-2020", "table_number": "2-59; 2-72; 3-1; 3-24; 4-22", "table_title": "火电利用小时、发电耗煤、全社会用电量、输电线路与电网投资", "unit": "See original tables", "source_page_or_sheet": "Excel source tables", "extraction_script": "extract_power_yearbook_2021.ps1", "adoption_note": "Supplementary variables; demand series superseded for 2020", "raw_file_published": "No; copyright-protected local source"},
        {"yearbook_name": "中国电力统计年鉴", "publication_year": 2025, "data_years": "2020-2024", "table_number": "2-11; 2-13; 2-14; 2-15; 3-1", "table_title": "2024 generation and 2020-2024 social electricity use", "unit": "亿千瓦时", "source_page_or_sheet": "PDF tables; see extraction script", "extraction_script": "extract_power_yearbook_2025_core.py", "adoption_note": "2024 generation and later-vintage electricity-use series", "raw_file_published": "No; copyright-protected local source"},
    ]
    official_provenance = read_csv("official_economic_controls_provenance.csv")
    for row in official_provenance.drop_duplicates(["data_year", "variable_group"]).to_dict("records"):
        manifest.append({"yearbook_name": "中国统计年鉴", "publication_year": int(row["yearbook_year"]), "data_years": int(row["data_year"]), "table_number": row["table"], "table_title": "地区生产总值" if row["variable_group"] == "gdp" else "分地区年末人口数", "unit": "亿元" if row["variable_group"] == "gdp" else "万人", "source_page_or_sheet": row["archive_member"], "extraction_script": "build_official_economic_controls.py", "adoption_note": "Official annual economic controls", "raw_file_published": "No; copyright-protected local source"})
    pd.DataFrame(manifest).to_csv(PROCESSED / "source_manifest.csv", index=False, encoding="utf-8-sig")

    summary = pd.DataFrame(checks)
    summary.to_csv(OUT / "data_integrity_summary.csv", index=False, encoding="utf-8-sig")
    failures = summary[summary["status"] == "FAIL"]
    report = [
        "# 数据完整性与可复现性检查\n\n",
        f"- 严格检查项目：{len(summary)}\n",
        f"- 通过：{len(summary) - len(failures)}\n",
        f"- 未通过：{len(failures)}\n\n",
        "严格检查包括主键唯一性、标准省份覆盖、非负性、分项逻辑、派生变量算术关系和官方经济控制变量的一致性。\n\n",
        "同比跳升、相邻年份重复和补充指标异常均输出为人工复核清单，不自动修改或删除原始数据。\n",
    ]
    (OUT / "data_integrity_report.md").write_text("".join(report), encoding="utf-8")
    if len(failures):
        raise RuntimeError(f"Data integrity checks failed: {len(failures)}. See {OUT / 'data_integrity_summary.csv'}")
    print(f"PASS: {len(summary)} integrity checks; review files and source manifest created.")


if __name__ == "__main__":
    main()
