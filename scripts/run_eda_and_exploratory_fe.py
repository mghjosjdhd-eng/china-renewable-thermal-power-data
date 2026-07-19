"""Run transparent checks and a non-causal FE diagnostic on official controls.

This is retained as a lightweight diagnostic companion to
``run_official_baseline_analysis.py``.  Both scripts deliberately use the
official annual-yearbook economic-control panel.  The older compiled-control
panel is historical only and must not be used for formal estimates.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = Path(os.environ["PROJECT_ROOT"])
DATA = ROOT / "data" / "processed" / "province_power_official_economic_panel_2017_2023.csv"
OUT = ROOT / "data" / "processed"

CORE = [
    "thermal_generation_100m_kwh", "wind_solar_generation_100m_kwh",
    "social_electricity_use_100m_kwh", "gdp", "secondary_industry_share",
]


def main() -> None:
    frame = pd.read_csv(DATA, encoding="utf-8-sig")
    numeric = [column for column in CORE if column in frame]
    missing = frame[numeric].isna().sum().rename("missing_count").to_frame()
    missing["missing_share"] = missing["missing_count"] / len(frame)
    missing.to_csv(OUT / "eda_missingness_2017_2023.csv", encoding="utf-8-sig")

    summary = frame[numeric].describe(percentiles=[0.25, 0.5, 0.75]).T
    summary["skew"] = frame[numeric].skew(numeric_only=True)
    summary.to_csv(OUT / "eda_descriptive_statistics_2017_2023.csv", encoding="utf-8-sig")
    correlations = frame[numeric].corr()
    correlations.to_csv(OUT / "eda_correlation_matrix_2017_2023.csv", encoding="utf-8-sig")

    model_frame = frame.dropna(subset=CORE).copy()
    for column in [
        "thermal_generation_100m_kwh", "wind_solar_generation_100m_kwh",
        "social_electricity_use_100m_kwh", "gdp",
    ]:
        model_frame[f"ln_{column}"] = np.log(model_frame[column])

    formula = (
        "ln_thermal_generation_100m_kwh ~ ln_wind_solar_generation_100m_kwh "
        "+ ln_social_electricity_use_100m_kwh + ln_gdp + secondary_industry_share "
        "+ C(province) + C(year)"
    )
    result = smf.ols(formula, data=model_frame).fit(
        cov_type="cluster", cov_kwds={"groups": model_frame["province"]}
    )
    results = pd.DataFrame(
        {
            "coefficient": result.params,
            "clustered_standard_error": result.bse,
            "t_value": result.tvalues,
            "p_value": result.pvalues,
            "ci_lower": result.conf_int()[0],
            "ci_upper": result.conf_int()[1],
        }
    )
    results.to_csv(OUT / "exploratory_two_way_fe_clustered_by_province.csv", encoding="utf-8-sig")

    report = [
        "# EDA and exploratory model report",
        "",
        f"- Input rows: {len(frame)} (31 provinces x 7 years before the one source-table gap).",
        f"- Complete-case rows used in diagnostic FE model: {len(model_frame)}.",
        "- Model: log thermal generation on log wind+solar generation, log social electricity use, log GDP, secondary-industry share, province fixed effects and year fixed effects.",
        "- Standard errors: clustered by province.",
        "- Interpretation: diagnostic conditional association only; this design does not by itself identify causal substitution.",
        "",
        "## Key diagnostic coefficient",
        "",
        "| term | coefficient | clustered SE | p value |",
        "|---|---:|---:|---:|",
    ]
    for term in ["ln_wind_solar_generation_100m_kwh", "ln_social_electricity_use_100m_kwh", "ln_gdp", "secondary_industry_share"]:
        report.append(
            f"| {term} | {result.params[term]:.4f} | {result.bse[term]:.4f} | {result.pvalues[term]:.4f} |"
        )
    report.extend(
        [
            "",
            "The coefficient on log wind+solar generation is an elasticity conditional on the listed controls and fixed effects. It must not be described as a causal replacement rate.",
        ]
    )
    (OUT / "eda_and_exploratory_fe_report.md").write_text("\n".join(report), encoding="utf-8")
    print("Created EDA tables and exploratory FE result files in", OUT)


if __name__ == "__main__":
    main()
