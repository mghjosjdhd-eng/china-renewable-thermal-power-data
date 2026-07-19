"""Exploratory analysis for the official 2017-2023 provincial power panel.

This script intentionally labels its regressions as associations.  Province
and year fixed effects reduce some confounding, but the available data do not
yet identify a causal renewable-to-coal-power effect.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import statsmodels.formula.api as smf
from scipy.stats import kurtosis, skew


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "province_power_official_economic_panel_2017_2023.csv"
OUT = ROOT / "outputs" / "official_baseline_analysis"
FIG = OUT / "figures"

CORE = [
    "total_generation_100m_kwh",
    "thermal_generation_100m_kwh",
    "wind_generation_100m_kwh",
    "solar_generation_100m_kwh",
    "wind_solar_generation_100m_kwh",
    "thermal_generation_share",
    "social_electricity_use_100m_kwh",
    "gdp",
    "secondary_industry_value_added",
    "resident_population",
    "secondary_industry_share",
    "gdp_per_resident",
]


def configure_plot_style() -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 300


def descriptive_statistics(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variable in CORE:
        values = pd.to_numeric(df[variable], errors="coerce").dropna()
        rows.append({
            "variable": variable,
            "n": len(values),
            "mean": values.mean(),
            "std": values.std(ddof=1),
            "min": values.min(),
            "p25": values.quantile(0.25),
            "median": values.median(),
            "p75": values.quantile(0.75),
            "max": values.max(),
            "skewness": skew(values, bias=False),
            "kurtosis": kurtosis(values, bias=False),
        })
    return pd.DataFrame(rows)


def outlier_check(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variable in CORE:
        values = pd.to_numeric(df[variable], errors="coerce")
        nonmissing = values.dropna()
        q1, q3 = nonmissing.quantile([0.25, 0.75])
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        z = (nonmissing - nonmissing.mean()) / nonmissing.std(ddof=1)
        rows.append({
            "variable": variable,
            "n": len(nonmissing),
            "iqr_lower_bound": low,
            "iqr_upper_bound": high,
            "iqr_outlier_count": int(((nonmissing < low) | (nonmissing > high)).sum()),
            "z_score_gt_3_count": int((z.abs() > 3).sum()),
        })
    return pd.DataFrame(rows)


def save_trend_figure(df: pd.DataFrame) -> None:
    yearly = df.groupby("year", as_index=False)[[
        "thermal_generation_100m_kwh", "wind_solar_generation_100m_kwh",
        "total_generation_100m_kwh", "social_electricity_use_100m_kwh",
    ]].sum()
    indexed = yearly.copy()
    for col in indexed.columns[1:]:
        indexed[col] = indexed[col] / indexed.loc[indexed.index[0], col] * 100

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), constrained_layout=True)
    axes[0].plot(indexed["year"], indexed["thermal_generation_100m_kwh"], marker="o", linewidth=2.2, label="火力发电量")
    axes[0].plot(indexed["year"], indexed["wind_solar_generation_100m_kwh"], marker="o", linewidth=2.2, label="风光发电量")
    axes[0].set_title("火电与风光发电指数（2017=100）")
    axes[0].set_xlabel("年份")
    axes[0].set_ylabel("指数")
    axes[0].legend(frameon=True)
    axes[1].plot(indexed["year"], indexed["total_generation_100m_kwh"], marker="o", linewidth=2.2, label="总发电量")
    axes[1].plot(indexed["year"], indexed["social_electricity_use_100m_kwh"], marker="o", linewidth=2.2, label="全社会用电量")
    axes[1].set_title("发电与用电规模指数（2017=100）")
    axes[1].set_xlabel("年份")
    axes[1].set_ylabel("指数")
    axes[1].legend(frameon=True)
    fig.suptitle("图1 省级加总的电力规模变化（2017-2023）", fontsize=14, y=1.03)
    fig.savefig(FIG / "figure_1_national_index_trends.png", bbox_inches="tight")
    plt.close(fig)


def save_change_figure(df: pd.DataFrame) -> None:
    wide = df.pivot(index="province", columns="year", values=["wind_solar_generation_100m_kwh", "thermal_generation_100m_kwh"])
    changes = pd.DataFrame({
        "wind_solar_change": wide[("wind_solar_generation_100m_kwh", 2023)] - wide[("wind_solar_generation_100m_kwh", 2017)],
        "thermal_change": wide[("thermal_generation_100m_kwh", 2023)] - wide[("thermal_generation_100m_kwh", 2017)],
    }).dropna()
    fig, ax = plt.subplots(figsize=(7.4, 6.3))
    sns.regplot(data=changes, x="wind_solar_change", y="thermal_change", scatter_kws={"s": 45, "alpha": 0.75}, line_kws={"color": "#C44E52"}, ax=ax)
    ax.axhline(0, color="grey", linewidth=0.8)
    ax.axvline(0, color="grey", linewidth=0.8)
    ax.set_title("图2 各省风光与火电发电量变化（2017-2023）")
    ax.set_xlabel("风光发电量变化（亿千瓦时）")
    ax.set_ylabel("火力发电量变化（亿千瓦时）")
    for province, row in changes.reindex(changes["wind_solar_change"].abs().nlargest(6).index).iterrows():
        ax.annotate(province, (row["wind_solar_change"], row["thermal_change"]), xytext=(4, 4), textcoords="offset points", fontsize=9)
    ax.text(0.02, 0.02, "说明：这是省际变化的描述性散点图，不能识别因果效应。", transform=ax.transAxes, fontsize=9, color="#555555")
    fig.savefig(FIG / "figure_2_provincial_changes_2017_2023.png", bbox_inches="tight")
    plt.close(fig)


def fit_clustered(formula: str, data: pd.DataFrame):
    base = smf.ols(formula, data=data).fit()
    return base.get_robustcov_results(cov_type="cluster", groups=data["province"])


def save_residual_figure(data: pd.DataFrame) -> None:
    controls = "ln_electricity_use + ln_gdp_per_resident + secondary_industry_share + C(province) + C(year)"
    y_res = smf.ols(f"ln_thermal ~ {controls}", data=data).fit().resid
    x_res = smf.ols(f"ln_wind_solar ~ {controls}", data=data).fit().resid
    plot_df = pd.DataFrame({"x": x_res, "y": y_res})
    fig, ax = plt.subplots(figsize=(7.4, 6.3))
    sns.regplot(data=plot_df, x="x", y="y", scatter_kws={"s": 32, "alpha": 0.7}, line_kws={"color": "#C44E52"}, ax=ax)
    ax.axhline(0, color="grey", linewidth=0.8)
    ax.axvline(0, color="grey", linewidth=0.8)
    ax.set_title("图3 控制需求、经济结构及固定效应后的条件关联")
    ax.set_xlabel("风光发电量残差\n（对数）", fontsize=12)
    ax.set_ylabel("火力发电量的残差（对数）")
    ax.text(0.02, 0.02, "残差已控制：用电量、人均GDP、第二产业占比、省份与年份固定效应。\n该图仍是条件关联，不代表因果替代率。", transform=ax.transAxes, fontsize=8.8, color="#555555")
    fig.subplots_adjust(left=0.14, right=0.98, top=0.88, bottom=0.20)
    fig.savefig(FIG / "figure_3_residualized_association.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    configure_plot_style()
    df = pd.read_csv(DATA, encoding="utf-8-sig")
    numeric_columns = [column for column in df.columns if column not in {"province", "generation_source", "demand_source", "gdp_source", "population_source", "economic_control_vintage"}]
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    missing = pd.DataFrame({
        "variable": df.columns,
        "missing_count": df.isna().sum().values,
        "missing_percent": (df.isna().mean() * 100).values,
    })
    missing.to_csv(OUT / "missingness.csv", index=False, encoding="utf-8-sig")
    descriptive_statistics(df).to_csv(OUT / "descriptive_statistics.csv", index=False, encoding="utf-8-sig")
    outlier_check(df).to_csv(OUT / "outlier_check.csv", index=False, encoding="utf-8-sig")
    df[CORE].corr().to_csv(OUT / "correlation_matrix.csv", encoding="utf-8-sig")

    save_trend_figure(df)
    save_change_figure(df)

    regression = df.dropna(subset=[
        "thermal_generation_100m_kwh", "wind_solar_generation_100m_kwh",
        "social_electricity_use_100m_kwh", "gdp_per_resident", "secondary_industry_share",
    ]).copy()
    regression["ln_thermal"] = np.log(regression["thermal_generation_100m_kwh"])
    regression["ln_wind_solar"] = np.log(regression["wind_solar_generation_100m_kwh"])
    regression["ln_electricity_use"] = np.log(regression["social_electricity_use_100m_kwh"])
    regression["ln_gdp_per_resident"] = np.log(regression["gdp_per_resident"])

    specifications = {
        "M1: 火电量，省份和年份固定效应": "ln_thermal ~ ln_wind_solar + C(province) + C(year)",
        "M2: 加入用电需求": "ln_thermal ~ ln_wind_solar + ln_electricity_use + C(province) + C(year)",
        "M3: 加入经济控制变量": "ln_thermal ~ ln_wind_solar + ln_electricity_use + ln_gdp_per_resident + secondary_industry_share + C(province) + C(year)",
        "M4: 火电占比，完整控制": "thermal_generation_share ~ ln_wind_solar + ln_electricity_use + ln_gdp_per_resident + secondary_industry_share + C(province) + C(year)",
    }
    results = []
    for label, formula in specifications.items():
        result = fit_clustered(formula, regression)
        names = result.model.exog_names
        index = names.index("ln_wind_solar")
        confidence_interval = result.conf_int()[index]
        results.append({
            "model": label,
            "outcome": "ln_thermal" if "ln_thermal" in formula else "thermal_generation_share",
            "n": int(result.nobs),
            "province_clusters": int(regression["province"].nunique()),
            "r_squared": result.rsquared,
            "wind_solar_coefficient": result.params[index],
            "wind_solar_clustered_se": result.bse[index],
            "wind_solar_t": result.tvalues[index],
            "wind_solar_p_value": result.pvalues[index],
            "wind_solar_ci95_lower": confidence_interval[0],
            "wind_solar_ci95_upper": confidence_interval[1],
            "interpretation": "对数-对数：风光发电量增加1%，火电量的条件关联变化百分比" if "ln_thermal" in formula else "风光发电量增加1%与火电占比变化的条件关联",
        })
    result_table = pd.DataFrame(results)
    result_table.to_csv(OUT / "baseline_fixed_effects_results.csv", index=False, encoding="utf-8-sig")
    save_residual_figure(regression)

    national = df.groupby("year")[[
        "thermal_generation_100m_kwh", "wind_solar_generation_100m_kwh",
        "total_generation_100m_kwh", "social_electricity_use_100m_kwh",
    ]].sum()
    growth = (national.loc[2023] / national.loc[2017] - 1) * 100
    full_model = result_table.loc[result_table["model"] == "M3: 加入经济控制变量"].iloc[0]

    missing_core = missing[missing["variable"].isin(CORE) & (missing["missing_count"] > 0)]
    report = [
        "# 官方年鉴版样本：基础事实与探索性回归\n",
        "## 样本\n",
        f"- 原始面板：{len(df)} 条省份—年份观测（31省 × 2017-2023）。\n",
        f"- 回归样本：{len(regression)} 条观测；2017年西藏风光发电量在原年鉴中为空，因此不纳入含风光变量的模型。\n",
        "- 结果变量为火力发电量，不是严格的煤电发电量；不得把结果解释为煤电已退出。\n",
        "\n## 缺失与数据质量\n",
        "- 核心发电、用电和官方经济控制变量均完整，唯一核心缺失为2017年西藏风电及风光合计。\n",
        "- 火电利用小时、原煤用于发电量、输电线路长度和电网投资只覆盖部分年份，因此本轮不将它们纳入主回归。\n",
        "\n## 回归的正确解释\n",
        "- 所有模型均含省份与年份固定效应，并按省份聚类标准误。\n",
        "- 这些结果只提供条件关联；仍可能受到跨省送受电、风光资源禀赋、调度规则、煤电机组结构和同期政策等因素影响。\n",
        "- 因此，本报告不将任何系数表述为新能源对煤电的因果替代率。\n",
        "\n## 初步发现\n",
        f"- 2017-2023 年，省级加总的风光发电量增长 {growth['wind_solar_generation_100m_kwh']:.1f}%，火力发电量也增长 {growth['thermal_generation_100m_kwh']:.1f}%；同期总发电量增长 {growth['total_generation_100m_kwh']:.1f}%，全社会用电量增长 {growth['social_electricity_use_100m_kwh']:.1f}%。这说明聚合趋势更接近‘风光扩张与电力需求增长并存’，不能据此推断火电已被替代。\n",
        f"- 在完整控制模型（M3）中，风光发电量对数的系数为 {full_model['wind_solar_coefficient']:.4f}，省份聚类标准误为 {full_model['wind_solar_clustered_se']:.4f}，p 值为 {full_model['wind_solar_p_value']:.3f}，95% 置信区间为 [{full_model['wind_solar_ci95_lower']:.4f}, {full_model['wind_solar_ci95_upper']:.4f}]。现有样本没有给出稳定的条件关联证据；但区间仍包含具有经济意义的正、负效应，因此不能将其解读为‘不存在替代效应’。\n",
        "- 省际变化差异很大：部分风光增长快的省份火电仍增长，另一些省份火电下降。这正是后续需要加入跨省送受电量、火电利用小时和电力调度条件的原因。\n",
        "\n## 文件\n",
        "- `descriptive_statistics.csv`：核心变量描述性统计。\n",
        "- `missingness.csv`：逐变量缺失检查。\n",
        "- `outlier_check.csv`：IQR和Z分数异常值标记汇总；异常值不自动删除。\n",
        "- `baseline_fixed_effects_results.csv`：探索性固定效应回归。\n",
        "- `figures/`：三张可直接用于讨论的数据图。\n",
    ]
    (OUT / "official_baseline_analysis_report.md").write_text("".join(report), encoding="utf-8")
    print(f"Completed analysis for {len(df)} panel rows and {len(regression)} regression rows.")


if __name__ == "__main__":
    main()
