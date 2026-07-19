"""Structural and overlap checks for the 2020--2024 supplementary panel."""

from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT, AUDIT = ROOT / "data" / "processed", ROOT / "audit"
VARS = ["thermal_utilization_hours", "transmission_route_length", "grid_investment"]


def main():
    long = pd.read_csv(OUT / "power_yearbook_2025_supplementary_2020_2024_long.csv")
    wide = pd.read_csv(OUT / "province_power_supplementary_same_source_2020_2024.csv")
    overlap = pd.read_csv(AUDIT / "power_yearbook_2025_supplementary_2020_overlap_check.csv")
    assert len(long) == 465 and not long.duplicated(["province","year","variable"]).any()
    assert len(wide) == 155 and not wide.duplicated(["province","year"]).any()
    coverage = []
    for variable in VARS:
        for year, frame in long.query("variable == @variable").groupby("year"):
            coverage.append({"variable":variable,"year":year,"rows":len(frame),"nonmissing":int(frame.value.notna().sum()),"missing":int(frame.value.isna().sum()),"nonpositive":int((frame.value.dropna() <= 0).sum()),"max_label_value_y_gap":frame.label_value_y_gap.max()})
        assert overlap[f"{variable}_match"].all(), f"2020 mismatch in {variable}"
    coverage = pd.DataFrame(coverage)
    assert set(zip(long.query("variable == 'grid_investment' and value.isna()", engine="python").province, long.query("variable == 'grid_investment' and value.isna()", engine="python").year)) == {(province,year) for province in ("河北","内蒙古") for year in range(2020,2025)}
    coverage.to_csv(AUDIT / "power_yearbook_2025_supplementary_coverage_check.csv", index=False, encoding="utf-8-sig")
    report = """# 补充指标质量核对

- 粒度：31省 × 2020--2024；长表 465 行，宽表 155 行，键均唯一。
- 2020 重叠核验：火电利用小时、线路长度和电网投资与此前同口径提取逐格一致；电网投资的河北、内蒙古两边均为按设计缺失。
- 火电利用小时和线路长度为 31 省完整；电网投资为 29 省完整。河北和内蒙古未合并其官方拆分电网区域。
- 文本层修正：宁夏 2020 火电利用小时 441J→4411；新疆 2021 线路长度 J04844→104844；均经原始 PDF 页面人工可视复核。
- 本面板是同一部《2025中国电力统计年鉴》的 2020--2024 列，适用于同源时序机制分析；不改写既有主回归面板。
"""
    (AUDIT / "power_yearbook_2025_supplementary_quality_report.md").write_text(report, encoding="utf-8")
    print(coverage.to_string(index=False))


if __name__ == "__main__": main()
