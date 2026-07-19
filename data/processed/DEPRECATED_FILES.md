# 历史文件与使用边界

下列文件为早期编制或历史比较材料，保留它们是为了让第三方能够复现差异核对；它们不是论文正式回归的输入。

| 文件 | 状态 | 不作为正式输入的原因 | 替代文件 |
|---|---|---|---|
| `province_power_economic_panel_2017_2023.csv` | 历史面板 | 经济控制变量来自早期汇编来源，和逐年官方年鉴来源存在可观差异。 | `province_power_official_economic_panel_2017_2023.csv` |
| `economic_controls_2017_2023.csv` | 历史控制变量 | 同上；仅用于差异比较。 | `official_economic_controls_2017_2023.csv` |
| `economic_controls_2017_2023_quality_check.csv` | 历史质量表 | 对应历史控制变量版本。 | `official_economic_controls_2017_2023_quality_check.csv` |

正式模型、核对工作簿和当前诊断脚本均使用官方年鉴版本。2017--2024 电力主面板仍用于趋势描述；2024 年未合并同口径官方经济控制变量，不能直接进入当前正式回归样本。
