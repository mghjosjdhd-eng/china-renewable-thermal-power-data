# 2025年数据扩展就绪性检查

| 检查 | 状态 | 说明 |
| --- | --- | --- |
| power_2023_2024_coverage | PASS | 62 rows; expected 62 unique province-year rows. |
| power_2024_main_panel_match | PASS | 217 of 217 province-variable cells exactly match the existing 2024 main-panel values. |
| power_2023_source_difference | PASS | 2 of 217 cells differ by at least 1%; source versions are retained separately. |
| power_manual_sample | PASS | 100 of 100 required sample cells visually reviewed. |
| controls_2024_coverage | PASS | 31 rows; expected 31 unique province-year rows. |
| controls_2024_units_and_bounds | PASS | GDP/secondary industry are positive and ordered; population is positive; share is in [0,1]. |
| controls_manual_review | PASS | 93 of 93 GDP/secondary/population source-row checks recorded as reviewed. |
| candidate_extension_panel | PASS | 248 unique rows; 31 provinces in every year; 2024 economic controls complete. |
| candidate_extension_vintage_flags | PASS | 2017-2023 and 2024 generation vintages are explicitly separated; 2024 is not marked same-source comparable to long-trend 2023. |

## 结论

- 可以构建2017—2024候选扩展面板。
- 2017—2023官方经济面板继续是正式基准，不会被替代。