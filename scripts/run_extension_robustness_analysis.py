"""Compare the baseline panel with the 2024 candidate extension.

This is an exploratory sensitivity exercise, not a causal estimate and not a
replacement for the 2017--2023 official baseline.  The extension contains a
different generation-data vintage in 2024, which is stated in every output.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
OUT = ROOT / "outputs" / "extension_robustness_analysis"

SPECS = {
    "M1: province and year fixed effects": ("ln_thermal ~ ln_wind_solar + C(province) + C(year)", "ln_thermal"),
    "M2: add electricity use": ("ln_thermal ~ ln_wind_solar + ln_electricity_use + C(province) + C(year)", "ln_thermal"),
    "M3: full economic controls": ("ln_thermal ~ ln_wind_solar + ln_electricity_use + ln_gdp_per_resident + secondary_industry_share + C(province) + C(year)", "ln_thermal"),
    "M4: thermal generation share": ("thermal_generation_share ~ ln_wind_solar + ln_electricity_use + ln_gdp_per_resident + secondary_industry_share + C(province) + C(year)", "thermal_generation_share"),
}


def prepare(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig")
    required = [
        "thermal_generation_100m_kwh", "wind_solar_generation_100m_kwh",
        "social_electricity_use_100m_kwh", "gdp_per_resident", "secondary_industry_share",
    ]
    result = df.dropna(subset=required).copy()
    for col in ("thermal_generation_100m_kwh", "wind_solar_generation_100m_kwh", "social_electricity_use_100m_kwh", "gdp_per_resident"):
        if (result[col] <= 0).any():
            raise ValueError(f"{path.name}: log variable {col} has non-positive values.")
    result["ln_thermal"] = np.log(result["thermal_generation_100m_kwh"])
    result["ln_wind_solar"] = np.log(result["wind_solar_generation_100m_kwh"])
    result["ln_electricity_use"] = np.log(result["social_electricity_use_100m_kwh"])
    result["ln_gdp_per_resident"] = np.log(result["gdp_per_resident"])
    return result


def fit_models(df: pd.DataFrame, sample: str) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for model, (formula, outcome) in SPECS.items():
        fitted = smf.ols(formula, data=df).fit().get_robustcov_results(cov_type="cluster", groups=df["province"])
        names = fitted.model.exog_names
        idx = names.index("ln_wind_solar")
        ci_low, ci_high = fitted.conf_int()[idx]
        output.append({
            "sample": sample, "model": model, "outcome": outcome,
            "n": int(fitted.nobs), "year_min": int(df["year"].min()), "year_max": int(df["year"].max()),
            "province_clusters": int(df["province"].nunique()), "r_squared": float(fitted.rsquared),
            "wind_solar_coefficient": float(fitted.params[idx]), "clustered_se": float(fitted.bse[idx]),
            "p_value": float(fitted.pvalues[idx]), "ci95_lower": float(ci_low), "ci95_upper": float(ci_high),
        })
    return output


def totals(df: pd.DataFrame) -> pd.DataFrame:
    cols = ["thermal_generation_100m_kwh", "wind_solar_generation_100m_kwh", "total_generation_100m_kwh", "social_electricity_use_100m_kwh"]
    return df.groupby("year", as_index=False)[cols].sum()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    base = prepare(DATA / "province_power_official_economic_panel_2017_2023.csv")
    extension = prepare(DATA / "province_power_official_economic_panel_2017_2024.csv")
    results = pd.DataFrame(fit_models(base, "official baseline: 2017-2023") + fit_models(extension, "candidate extension: 2017-2024"))
    results.to_csv(OUT / "baseline_vs_extension_fixed_effects.csv", index=False, encoding="utf-8-sig")
    totals(base).to_csv(OUT / "baseline_annual_totals_2017_2023.csv", index=False, encoding="utf-8-sig")
    totals(extension).to_csv(OUT / "extension_annual_totals_2017_2024.csv", index=False, encoding="utf-8-sig")

    baseline_label = "official baseline: 2017-2023"
    extension_label = "candidate extension: 2017-2024"
    wide = results.pivot(index="model", columns="sample", values="wind_solar_coefficient")
    base_col, ext_col = baseline_label, extension_label
    wide["coefficient_difference_extension_minus_baseline"] = wide[ext_col] - wide[base_col]
    wide.reset_index().to_csv(OUT / "coefficient_comparison.csv", index=False, encoding="utf-8-sig")
    m3 = results.loc[results["model"] == "M3: full economic controls"].set_index("sample")
    b, e = m3.loc[baseline_label], m3.loc[extension_label]
    m4 = results.loc[results["model"] == "M4: thermal generation share"].set_index("sample")
    b4, e4 = m4.loc[baseline_label], m4.loc[extension_label]
    report = [
        "# 2017—2024扩展样本：稳健性比较\n\n",
        "## 定位\n\n",
        "- 这是探索性稳健性检验，不是对新能源替代煤电的因果识别。\n",
        "- 2017—2023官方经济面板仍为正式基准。2024发电数据来自《中国电力统计年鉴2025》，并且没有被标记为与长期趋势中的2023值同来源可比。\n",
        "- 因此，扩展样本主要检验‘加入最新一年后，条件关联是否对样本终点敏感’，不能把结果写成2023—2024的严格同比结论。\n\n",
        "## 可比模型结果\n\n",
        f"- 完整控制模型 M3：基准样本系数 {b['wind_solar_coefficient']:.4f}（p={b['p_value']:.3f}，95% CI [{b['ci95_lower']:.4f}, {b['ci95_upper']:.4f}]）；扩展样本系数 {e['wind_solar_coefficient']:.4f}（p={e['p_value']:.3f}，95% CI [{e['ci95_lower']:.4f}, {e['ci95_upper']:.4f}]）。\n",
        f"- 火电占比模型 M4：基准样本系数 {b4['wind_solar_coefficient']:.4f}（p={b4['p_value']:.3f}）；扩展样本系数 {e4['wind_solar_coefficient']:.4f}（p={e4['p_value']:.3f}）。\n",
        "- 上述系数均为固定效应条件关联；M1—M3中的对数—对数系数可读作风光发电量增加1%时火电量的条件关联变化百分比。\n\n",
        "## 解释边界\n\n",
        "- 若两组样本的系数方向和区间相近，只能说明基准结论对加入2024年不特别敏感；不能据此证明存在或不存在因果替代。\n",
        "- 若结果变化明显，优先把它视为最新一年、来源版本、地区异质性或其他未控制系统变化共同造成的样本敏感性，而不是直接归因于新能源。\n",
        "- 结果变量仍为火力发电量，不等同于严格煤电发电量。\n",
    ]
    (OUT / "extension_robustness_report.md").write_text("".join(report), encoding="utf-8")
    print(f"Compared {len(base)} baseline and {len(extension)} extension regression observations.")


if __name__ == "__main__":
    main()
