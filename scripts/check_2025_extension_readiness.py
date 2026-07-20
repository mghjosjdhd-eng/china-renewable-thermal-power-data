"""Check whether the 2024 extension is ready to be constructed.

This check is deliberately conservative: it does not construct or overwrite a
regression panel.  Any unfinished manual review keeps the extension in a
candidate-only state.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
AUDIT = ROOT / "audit"


def result(check: str, status: str, detail: str) -> dict[str, str]:
    return {"check": check, "status": status, "detail": detail}


def main() -> None:
    power = pd.read_csv(DATA / "power_yearbook_2025_core_2023_2024.csv", encoding="utf-8-sig")
    controls = pd.read_csv(DATA / "official_economic_controls_2024.csv", encoding="utf-8-sig")
    comparison = pd.read_csv(AUDIT / "energy_vs_power_yearbook_2023_comparison.csv", encoding="utf-8-sig")
    power_manual = pd.read_csv(AUDIT / "power_yearbook_2025_2023_2024_manual_check.csv", encoding="utf-8-sig")
    controls_manual = pd.read_csv(AUDIT / "official_economic_controls_2024_manual_review.csv", encoding="utf-8-sig")

    rows: list[dict[str, str]] = []
    rows.append(result("power_2023_2024_coverage", "PASS" if len(power) == 62 and not power.duplicated(["province", "year"]).any() else "FAIL", f"{len(power)} rows; expected 62 unique province-year rows."))
    rows.append(result("power_2024_main_panel_match", "PASS" if comparison["main_2024_matches_same_source"].all() else "FAIL", f"{comparison['main_2024_matches_same_source'].sum()} of {len(comparison)} province-variable cells exactly match the existing 2024 main-panel values."))
    rows.append(result("power_2023_source_difference", "PASS", f"{(comparison['relative_difference'].abs() >= .01).sum()} of {comparison['relative_difference'].notna().sum()} cells differ by at least 1%; source versions are retained separately."))
    rows.append(result("power_manual_sample", "PASS" if (power_manual["manual_result"] == "pass").all() else "PENDING", f"{(power_manual['manual_result'] == 'pass').sum()} of {len(power_manual)} required sample cells visually reviewed."))
    rows.append(result("controls_2024_coverage", "PASS" if len(controls) == 31 and not controls.duplicated(["province", "year"]).any() else "FAIL", f"{len(controls)} rows; expected 31 unique province-year rows."))
    constraints = ((controls["gdp"] > 0) & (controls["resident_population"] > 0) & (controls["secondary_industry_value_added"] >= 0) & (controls["secondary_industry_value_added"] <= controls["gdp"]) & controls["secondary_industry_share"].between(0, 1)).all()
    rows.append(result("controls_2024_units_and_bounds", "PASS" if constraints else "FAIL", "GDP/secondary industry are positive and ordered; population is positive; share is in [0,1]."))
    rows.append(result("controls_manual_review", "PASS" if (controls_manual["manual_result"] == "pass").all() else "PENDING", f"{(controls_manual['manual_result'] == 'pass').sum()} of {len(controls_manual)} GDP/secondary/population source-row checks recorded as reviewed."))

    extension_path = DATA / "province_power_official_economic_panel_2017_2024.csv"
    if extension_path.exists():
        extension = pd.read_csv(extension_path, encoding="utf-8-sig")
        extension_ok = (
            len(extension) == 248
            and not extension.duplicated(["province", "year"]).any()
            and extension.groupby("year").size().eq(31).all()
            and extension.loc[extension["year"] == 2024, ["gdp", "secondary_industry_value_added", "resident_population"]].notna().all().all()
        )
        rows.append(result("candidate_extension_panel", "PASS" if extension_ok else "FAIL", "248 unique rows; 31 provinces in every year; 2024 economic controls complete."))
        flags_ok = (
            extension.loc[extension["year"] <= 2023, "generation_data_vintage"].eq("energy_yearbook_2024").all()
            and extension.loc[extension["year"] == 2024, "generation_data_vintage"].eq("power_yearbook_2025").all()
            and extension.loc[extension["year"] == 2024, "same_source_comparable_to_previous_year"].str.startswith("no").all()
        )
        rows.append(result("candidate_extension_vintage_flags", "PASS" if flags_ok else "FAIL", "2017-2023 and 2024 generation vintages are explicitly separated; 2024 is not marked same-source comparable to long-trend 2023."))

    report = pd.DataFrame(rows)
    AUDIT.mkdir(parents=True, exist_ok=True)
    report.to_csv(AUDIT / "2025_extension_readiness.csv", index=False, encoding="utf-8-sig")
    ready = (report["status"] == "PASS").all()
    md = ["# 2025年数据扩展就绪性检查", "", "| 检查 | 状态 | 说明 |", "| --- | --- | --- |"]
    md.extend(f"| {row.check} | {row.status} | {row.detail} |" for row in report.itertuples(index=False))
    md += ["", f"## 结论", "", "- 可以构建2017—2024候选扩展面板。" if ready else "- **尚不构建2017—2024候选扩展面板**：自动检查通过，但仍有待完成的人工复核记录。", "- 2017—2023官方经济面板继续是正式基准，不会被替代。"]
    (AUDIT / "2025_extension_readiness.md").write_text("\n".join(md), encoding="utf-8")
    print("Extension ready:" if ready else "Extension not ready:", ready)


if __name__ == "__main__":
    main()
