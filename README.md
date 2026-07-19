# 中国省级新能源与火电数据核对包

这是一个用于论文第三方核对的**公开**数据仓库，服务于以下研究问题：

> 新能源扩张是替代火电，还是主要满足新增电力需求？——基于中国省级发电量的描述性与探索性分析。

## 本仓库包含什么

- `data/processed/`：从年鉴表格整理出的省级年度数据、来源清单、跨年鉴重叠比对、人工复核清单、描述性统计和探索性回归输出；
- `verification/`：便于逐项检查的 Excel 工作簿；
- `scripts/`：数据提取、拼接、质量检查、描述性统计及探索性分析的记录脚本；
- `data/*.md`：变量字典、数据质量报告和初步发现。

## 本仓库不包含什么

原始《中国电力统计年鉴》《中国能源统计年鉴》及其他受版权保护的 PDF、CAJ、Excel 或压缩包没有上传。它们仅在本地用于核对。

因此，仓库中的脚本用于展示数据处理路径和复核逻辑；如需从头复现，请先通过合法渠道取得对应年鉴，再按脚本中的来源说明放置原始文件。

## 核心数据与样本

- 发电量主面板：2017—2024 年，31 个省级地区；
- 含官方年鉴经济控制变量的正式回归面板：2017—2023 年，31 个省级地区；
- 探索性回归使用 2017—2023 年完整观测；2024 年尚未与经济控制变量完全衔接，故只用于描述性分析。

### 重要口径限制

1. 年鉴中的“火电”不完全等于“煤电”，还可能包含燃气等火力发电；本文暂将火电作为煤电相关结果变量的可得代理，不能把结论表述为严格的煤电退出。
2. 西藏 2017 年风电发电量在原始表中为空，已如实保留为空值；不将其擅自补为零。
3. 当前回归为探索性双向固定效应分析，不能据此宣称因果效应。
4. 跨省送受电量尚未纳入当前版本，因此结果不能分辨“本省风光替代本省火电”与“跨省电力交易改变本地发电结构”。这是一项待补数据的研究限制，而不是已解决的识别问题。

## 建议核对顺序

1. 打开 `verification/新能源替代煤电_数据核对.xlsx`，核对“使用说明”“回归样本_2017_2023”“描述性样本_2017_2024”和“缺失检查”工作表；
2. 阅读 `data/processed/source_manifest.csv`，确定每个系列来自哪本年鉴、哪张表及其使用规则；
3. 阅读 `data/processed/cross_yearbook_overlap_comparison.csv` 和 `outputs/data_integrity/data_integrity_report.md`，了解跨年鉴重叠、结构检查与人工复核项；
4. 阅读 `data/data_dictionary.md` 了解变量口径，并按 `scripts/` 中相应脚本追踪提取、合并和分析步骤。

## 主要来源

- 《中国电力统计年鉴》：分省发电量、分类型发电量、社会用电量；
- 《中国能源统计年鉴》：分省能源相关发电量；
- 《中国统计年鉴》逐年表 3-9 与分地区年末人口表：GDP、第二产业增加值、年末常住人口及其派生控制变量。

具体表名、年份覆盖和单位换算见 `data/data_dictionary.md`、`data/processed/source_manifest.csv` 与各质量检查文件。受版权保护的原始年鉴不公开上传；公开的是处理后数据、脚本和可审计的来源说明。

## Cross-provincial electricity-transfer audit (2026-07-19)

`data/crossprov_electricity/` and `outputs/crossprov_electricity/` contain a separate, source-audited supplement for provincial electricity imports and exports. It does **not** upload copyrighted yearbooks or downloaded original tables.

- `free_crossprov_electricity_raw_verified.csv`: 29 complete, internally reconciled province-year observations for Jilin, Fujian, Tianjin, Chongqing, Shanghai and Sichuan. Values use 100 million kWh; exports are signed negative and `net import = import + export`.
- `free_crossprov_electricity_partial_verified.csv`: observations that are official but cannot enter the main panel: Jiangxi has import only, and Hainan combines other-province and foreign/external-system imports.
- `free_crossprov_electricity_candidate_secondary.csv`: Shandong candidate values, intentionally held outside the verified sample pending direct official-file validation.
- `free_crossprov_source_registry.csv`: coverage and availability notes for all 31 provincial-level regions.
- `outputs/crossprov_electricity/free_crossprov_electricity_data_v1.xlsx`: review workbook with raw, merge-ready, partial, candidate and source-registry sheets.

This supplement is suitable for a transparent mechanism or matched-subsample robustness exercise. It is not a complete national provincial electricity-flow panel and must not be used to infer unobserved transfers from balance residuals or to fill blank fields with zero.
