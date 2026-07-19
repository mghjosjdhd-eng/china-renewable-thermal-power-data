# 年鉴原始文件—处理数据复核报告

- 检查项：12；通过：12；失败：0。
- 审计方法：源压缩包字节校验、独立回放提取、主面板重算、Excel 与 CSV 逐格核对。
- 说明：2021 与 2024 年鉴在本地以原始 Excel 压缩包提供；2025 年电力年鉴以 PDF 提供。

| 检查项 | 结果 | 已核对数量 | 说明 |
|---|---|---:|---|
| China Electric Power Yearbook 2021: archive-to-local source files | PASS | 10 | Every selected local source workbook is byte-identical to its ZIP archive entry. |
| China Energy Statistical Yearbook 2024: archive-to-local source files | PASS | 3 | Every selected local source workbook is byte-identical to its ZIP archive entry. |
| Replay: China Electric Power Yearbook 2021 / power_yearbook_2021_2016_2020_long.csv | PASS | 1490 | All rows and fields match after independent replay. |
| Replay: China Electric Power Yearbook 2021 / power_panel_2016_2020.csv | PASS | 155 | All rows and fields match after independent replay. |
| Replay: China Electric Power Yearbook 2021 / power_panel_2016_2020_quality_check.csv | PASS | 50 | All rows and fields match after independent replay. |
| Replay: China Energy Statistical Yearbook 2024 / energy_yearbook_2024_generation_2016_2023_long.csv | PASS | 930 | All rows and fields match after independent replay. |
| Replay: China Energy Statistical Yearbook 2024 / generation_panel_2016_2023.csv | PASS | 248 | All rows and fields match after independent replay. |
| Replay: China Energy Statistical Yearbook 2024 / generation_panel_2016_2023_quality_check.csv | PASS | 30 | All rows and fields match after independent replay. |
| Replay: China Electric Power Yearbook 2025 PDF / power_yearbook_2025_2024_core.csv | PASS | 31 | All rows and fields match after independent replay. |
| Replay: China Electric Power Yearbook 2025 PDF / power_yearbook_2025_social_electricity_use_2020_2024.csv | PASS | 155 | All rows and fields match after independent replay. |
| Main panel reconciliation | PASS | 248 | All 248 province-year rows match the stated source panels and derived-variable arithmetic. |
| Excel verification workbook reconciliation | PASS | 465 | Both data sheets exactly match their CSV panels; 2 count formulas and no cached spreadsheet errors were found. |
