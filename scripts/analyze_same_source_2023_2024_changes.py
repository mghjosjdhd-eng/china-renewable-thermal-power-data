"""Describe (not causally estimate) the same-source 2023--2024 changes."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "processed" / "power_yearbook_2025_same_source_change_2023_2024.csv"
OUT = ROOT / "outputs" / "same_source_2023_2024_description"

WIND_SOLAR = "wind_solar_generation_100m_kwh"
THERMAL = "thermal_generation_100m_kwh"
DEMAND = "social_electricity_use_100m_kwh"


def configure() -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 300


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    changes = pd.read_csv(INPUT, encoding="utf-8-sig")
    wide = changes.pivot(index="province", columns="variable", values=["value_2023", "value_2024", "absolute_change", "growth_rate"]).copy()
    wide.columns = [f"{metric}__{variable}" for metric, variable in wide.columns]
    wide = wide.reset_index()
    wide["wind_solar_change"] = wide[f"absolute_change__{WIND_SOLAR}"]
    wide["thermal_change"] = wide[f"absolute_change__{THERMAL}"]
    wide["demand_change"] = wide[f"absolute_change__{DEMAND}"]
    wide["pattern"] = "other"
    wide.loc[(wide["wind_solar_change"] > 0) & (wide["thermal_change"] < 0), "pattern"] = "风光增加、火电下降"
    wide.loc[(wide["wind_solar_change"] > 0) & (wide["thermal_change"] >= 0), "pattern"] = "风光增加、火电增加"
    wide.loc[(wide["wind_solar_change"] <= 0) & (wide["thermal_change"] < 0), "pattern"] = "风光未增、火电下降"
    wide.loc[(wide["wind_solar_change"] <= 0) & (wide["thermal_change"] >= 0), "pattern"] = "风光未增、火电未降"
    selected = [
        "province", "wind_solar_change", "thermal_change", "demand_change", "pattern",
        f"value_2023__{WIND_SOLAR}", f"value_2024__{WIND_SOLAR}",
        f"value_2023__{THERMAL}", f"value_2024__{THERMAL}",
        f"value_2023__{DEMAND}", f"value_2024__{DEMAND}",
    ]
    output = wide[selected].sort_values("province")
    output.to_csv(OUT / "province_same_source_changes_2023_2024.csv", index=False, encoding="utf-8-sig")

    national = changes.groupby("variable", as_index=False).agg(value_2023=("value_2023", "sum"), value_2024=("value_2024", "sum"))
    national["absolute_change"] = national["value_2024"] - national["value_2023"]
    national["growth_rate"] = national["value_2024"] / national["value_2023"] - 1
    national.to_csv(OUT / "national_same_source_totals_2023_2024.csv", index=False, encoding="utf-8-sig")
    counts = output.groupby("pattern", as_index=False).size().rename(columns={"size": "province_count"})
    counts.to_csv(OUT / "province_pattern_counts_2023_2024.csv", index=False, encoding="utf-8-sig")

    configure()
    palette = {
        "风光增加、火电下降": "#2A9D8F",
        "风光增加、火电增加": "#E76F51",
        "风光未增、火电下降": "#457B9D",
        "风光未增、火电未降": "#6C757D",
    }
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.1))
    fig.subplots_adjust(left=.07, right=.995, top=.82, bottom=.22, wspace=.18)
    for ax, x, xlabel, title in [
        (axes[0], "wind_solar_change", "风光发电量变化（亿千瓦时）", "（a）风光增量与火电变化"),
        (axes[1], "demand_change", "全社会用电量变化（亿千瓦时）", "（b）用电量变化与火电变化"),
    ]:
        for pattern, subset in output.groupby("pattern"):
            ax.scatter(subset[x], subset["thermal_change"], s=55, alpha=.88, color=palette[pattern], label=pattern, edgecolor="white", linewidth=.6)
        ax.axhline(0, color="#707070", linewidth=.8)
        ax.axvline(0, color="#707070", linewidth=.8)
        ax.set_xlabel(xlabel, fontsize=11)
        ax.set_ylabel("火力发电量变化（亿千瓦时）", fontsize=11)
        ax.set_title(title, fontsize=12)
        # Label the most informative observations without overcrowding the plot.
        largest_thermal_change_rows = output["thermal_change"].abs().nlargest(4).index
        labels = output.loc[(output["pattern"] == "风光增加、火电下降") | output.index.isin(largest_thermal_change_rows)]
        for row in labels.itertuples():
            ax.annotate(row.province, (getattr(row, x), row.thermal_change), xytext=(4, 4), textcoords="offset points", fontsize=8)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(.5, .02), fontsize=9)
    fig.suptitle("图：同来源口径下各省风光、用电与火电变化（2023—2024）", fontsize=14, y=.97)
    fig.savefig(OUT / "figure_same_source_changes_2023_2024.png", bbox_inches="tight")
    plt.close(fig)

    thermal = national.loc[national["variable"] == THERMAL].iloc[0]
    wind_solar = national.loc[national["variable"] == WIND_SOLAR].iloc[0]
    demand = national.loc[national["variable"] == DEMAND].iloc[0]
    n_down = int((output["pattern"] == "风光增加、火电下降").sum())
    n_up = int((output["pattern"] == "风光增加、火电增加").sum())
    top_down = output.loc[output["pattern"] == "风光增加、火电下降"].sort_values("thermal_change").head(8)
    top_up = output.loc[output["pattern"] == "风光增加、火电增加"].sort_values("thermal_change", ascending=False).head(8)
    report = [
        "# 同来源2023—2024变化：描述性证据\n\n",
        "## 口径与边界\n\n",
        "- 全部数值均来自《中国电力统计年鉴2025》同一张表中的2023和2024两列。\n",
        "- 这是描述性比较，不控制跨省送受电、气候、水电、机组结构或调度规则；不能识别新能源对火电的因果替代率。\n",
        "- 火力发电量不等同于严格的煤电发电量。\n\n",
        "## 全国省级加总\n\n",
        f"- 风光发电量：由 {wind_solar['value_2023']:.2f} 增至 {wind_solar['value_2024']:.2f} 亿千瓦时，增加 {wind_solar['absolute_change']:.2f} 亿千瓦时（{wind_solar['growth_rate']:.1%}）。\n",
        f"- 火力发电量：由 {thermal['value_2023']:.2f} 增至 {thermal['value_2024']:.2f} 亿千瓦时，增加 {thermal['absolute_change']:.2f} 亿千瓦时（{thermal['growth_rate']:.1%}）。\n",
        f"- 全社会用电量：由 {demand['value_2023']:.2f} 增至 {demand['value_2024']:.2f} 亿千瓦时，增加 {demand['absolute_change']:.2f} 亿千瓦时（{demand['growth_rate']:.1%}）。\n\n",
        "## 省级模式\n\n",
        f"- 在31省中，{n_down}个省出现‘风光增加、火电下降’，{n_up}个省出现‘风光增加、火电增加’。\n",
        "- 两类模式并存，说明仅根据新能源扩张不能直接判断是否发生了替代；用电需求、外送电、水电波动和系统调度都可能同时影响火电变化。\n\n",
        "## 下一步可用方式\n\n",
        "- 该图可放在论文的事实背景或描述性事实部分，图注必须保留‘同来源、描述性、非因果’三点。\n",
        "- 真正识别替代需要补充跨省送受电、火电利用小时、可再生能源消纳或政策冲击等变量。\n\n",
        "## 代表性省份\n\n",
        "### 风光增加、火电下降（按火电下降幅度）\n\n",
        top_down[["province", "wind_solar_change", "thermal_change", "demand_change"]].to_markdown(index=False) + "\n\n",
        "### 风光增加、火电增加（按火电增加幅度）\n\n",
        top_up[["province", "wind_solar_change", "thermal_change", "demand_change"]].to_markdown(index=False) + "\n",
    ]
    (OUT / "same_source_descriptive_report.md").write_text("".join(report), encoding="utf-8")
    print("Created same-source descriptive tables, report and figure.")


if __name__ == "__main__":
    main()
