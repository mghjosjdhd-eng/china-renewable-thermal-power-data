# 新能源替代煤电：数据工作区

本目录保存从用户本地年鉴中整理出的、可追溯的研究数据；不会修改 `sources/` 下的同步项目资料或原始年鉴。

## 当前主样本

- 观察单位：31 个省级地区 × 2017–2024 年。
- 主样本共有 248 个地区—年份单元；其中西藏 2017 年风电发电量在来源表中为空，因此涉及风光合计变量时有 247 个可用单元。
- 主要解释变量：风电发电量加太阳能发电量（`wind_solar_generation_100m_kwh`）。
- 主结果变量：火力发电量（`thermal_generation_100m_kwh`）。它是煤电的重要但不完全相等的代理指标，解释结果时不得直接称为“煤电发电量”。
- 需求控制变量：全社会用电量（`social_electricity_use_100m_kwh`）。

## 文件说明

- `processed/province_power_main_panel_2017_2024.csv`：用于基准分析的主面板。
- `processed/province_power_main_panel_2017_2024_quality_check.csv`：主面板逐变量、逐年份缺失检查。
- `processed/province_power_official_economic_panel_2017_2023.csv`：**唯一推荐用于正式回归的面板**。经济控制变量逐年取自《中国统计年鉴》表 3-9 与分地区年末人口表；具体来源见 `official_economic_controls_provenance.csv`。
- `processed/official_economic_controls_2024.csv`：从《中国统计年鉴2025》补齐的2024年GDP、第二产业增加值与年末常住人口；93个源单元格复核记录见 `../audit/official_economic_controls_2024_source_cell_audit.csv`。
- `processed/province_power_official_economic_panel_2017_2024.csv`：**候选扩展/稳健性面板**，不替代2017—2023正式基准。其发电数据来源版本已单独标记；详细边界见同名 README。
- `processed/province_power_long_trend_2017_2023.csv`：长期趋势专用面板，使用《中国能源统计年鉴2024》。
- `processed/province_power_same_source_2023_2024.csv`：最新变化专用面板，2023和2024均来自《中国电力统计年鉴2025》的同来源表列。
- `processed/power_yearbook_2025_same_source_change_2023_2024.csv`：31省、7项指标的同来源绝对变化与增长率。
- `processed/official_economic_controls_2017_2023.csv`：官方经济控制变量独立表；其逐年年鉴来源、表号与校验记录见同目录的 provenance、quality-check 与 audit 文件。
- `processed/province_power_economic_panel_2017_2023.csv` 与 `economic_controls_2017_2023.csv`：历史编制版本，仅用于与官方系列的差异核对，**不得用于正式回归或论文结论**。详见 `processed/DEPRECATED_FILES.md`。
- `processed/generation_panel_2016_2023.csv`：由《中国能源统计年鉴2024》提取的发电量核心系列。
- `processed/power_yearbook_2025_2024_core.csv`：由《中国电力统计年鉴2025》补录的 2024 年核心变量。
- `processed/power_yearbook_2025_social_electricity_use_2020_2024.csv`：由《中国电力统计年鉴2025》提取的 2020–2024 年全社会用电量。
- `processed/power_panel_2016_2020.csv`：早期电力系统补充指标面板。
- `processed/power_yearbook_2021_2016_2020_long.csv`：每个变量保留来源表名与单位的长格式数据。
- `processed/power_panel_2016_2020_quality_check.csv`：各变量按年份的缺失检查。

变量口径与局限见 `data_dictionary.md`，提取与核验记录见 `data_quality_report.md`，完整性检查、跨年鉴重叠比对与来源清单见 `processed/` 下的 `data_integrity_*`、`cross_yearbook_overlap_comparison.csv` 与 `source_manifest.csv`；初步趋势见 `preliminary_descriptive_findings.md`。

2025年补充数据的独立就绪性检查见 `../audit/2025_extension_readiness.md`。其中明确区分长期趋势、同来源2023—2024变化和2017—2024候选扩展样本，避免将不同来源版本误作连续同比。
