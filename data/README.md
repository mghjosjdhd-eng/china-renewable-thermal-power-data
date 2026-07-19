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
- `processed/province_power_economic_panel_2017_2023.csv`：**当前可用于基准回归的面板**。在电力主变量基础上合并了地区生产总值、第二产业增加值、年末常住人口及其派生指标。
- `processed/economic_controls_2017_2023.csv`：经济控制变量的独立数据表；单位见 `economic_controls_source_units.csv`。
- `processed/generation_panel_2016_2023.csv`：由《中国能源统计年鉴2024》提取的发电量核心系列。
- `processed/power_yearbook_2025_2024_core.csv`：由《中国电力统计年鉴2025》补录的 2024 年核心变量。
- `processed/power_yearbook_2025_social_electricity_use_2020_2024.csv`：由《中国电力统计年鉴2025》提取的 2020–2024 年全社会用电量。
- `processed/power_panel_2016_2020.csv`：早期电力系统补充指标面板。
- `processed/power_yearbook_2021_2016_2020_long.csv`：每个变量保留来源表名与单位的长格式数据。
- `processed/power_panel_2016_2020_quality_check.csv`：各变量按年份的缺失检查。

变量口径与局限见 `data_dictionary.md`，提取与核验记录见 `data_quality_report.md`，初步趋势见 `preliminary_descriptive_findings.md`。
