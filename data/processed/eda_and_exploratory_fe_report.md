# EDA and exploratory model report

- Input rows: 217 (31 provinces x 7 years before the one source-table gap).
- Complete-case rows used in diagnostic FE model: 216.
- Model: log thermal generation on log wind+solar generation, log social electricity use, log GDP, secondary-industry share, province fixed effects and year fixed effects.
- Standard errors: clustered by province.
- Interpretation: diagnostic conditional association only; this design does not by itself identify causal substitution.

## Key diagnostic coefficient

| term | coefficient | clustered SE | p value |
|---|---:|---:|---:|
| ln_wind_solar_generation_100m_kwh | -0.0203 | 0.0994 | 0.8381 |
| ln_social_electricity_use_100m_kwh | 0.8587 | 0.4906 | 0.0800 |
| ln_gdp | 0.2590 | 0.1508 | 0.0860 |
| secondary_industry_share | 0.2951 | 0.5193 | 0.5698 |

The coefficient on log wind+solar generation is an elasticity conditional on the listed controls and fixed effects. It must not be described as a causal replacement rate.