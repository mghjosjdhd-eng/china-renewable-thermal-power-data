"""Reproduce the same-source 2020--2024 supplementary indicator panel.

Required environment variable: POWER_YEARBOOK_2025, the lawful local path to
the original *China Electric Power Yearbook 2025* PDF.  The script reads the
PDF only; no copyrighted source file is stored in this repository.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import fitz
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PDF = Path(os.environ["POWER_YEARBOOK_2025"])
OUT = ROOT / "data" / "processed"
AUDIT = ROOT / "audit"
PROVINCES = ["北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江", "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南", "湖北", "湖南", "广东", "广西", "海南", "重庆", "四川", "贵州", "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆"]
YEARS = (2020, 2021, 2022, 2023, 2024)
NUMBER = re.compile(r"-?\d+(?:\.\d+)?$")

TABLES = {
    "thermal_utilization_hours": (60, 52, "2-34 分地区6000千瓦及以上电厂发电设备平均利用小时（火电）", "小时", (85, 165), {2020:(200,260),2021:(280,340),2022:(360,420),2023:(440,500),2024:(520,580)}, 0),
    "transmission_route_length": (98, 90, "3-14 分地区35千伏及以上输电线路回路长度", "千米", (80, 165), {2020:(180,255),2021:(265,340),2022:(350,425),2023:(435,510),2024:(520,590)}, 1),
    "grid_investment": (128, 120, "4-19 分地区电网建设本年投资完成情况", "万元", (80, 165), {2020:(180,260),2021:(265,345),2022:(350,425),2023:(435,510),2024:(520,590)}, None),
}

# 4-19 includes company headquarters/division headers.  These are the only
# province rows that map one-to-one to a printed investment figure.  Hebei and
# Inner Mongolia are deliberately excluded because each is split into two
# company territories in the official table.
GRID_ROWS = {"北京":3,"天津":4,"山西":7,"山东":9,"辽宁":11,"吉林":12,"黑龙江":13,"上海":16,"江苏":17,"浙江":18,"安徽":19,"福建":20,"湖北":22,"湖南":23,"河南":24,"四川":25,"重庆":26,"江西":27,"陕西":29,"甘肃":30,"青海":31,"宁夏":32,"新疆":33,"西藏":34,"广东":36,"广西":37,"云南":38,"贵州":39,"海南":40}
CORRECTIONS = {("thermal_utilization_hours", 2020, "宁夏"): 4411.0, ("transmission_route_length", 2021, "新疆"): 104844.0}


def group(words, left, right, low=115, high=780):
    selected = [(x0, y0, text) for x0, y0, _x1, _y1, text, *_ in words if left <= x0 <= right and low <= y0 <= high]
    selected.sort(key=lambda item: item[1]); rows = []
    for item in selected:
        if not rows or abs(item[1] - sum(x[1] for x in rows[-1]) / len(rows[-1])) > 3.5: rows.append([item])
        else: rows[-1].append(item)
    return [{"x":min(x[0] for x in row), "y":sum(x[1] for x in row)/len(row), "text":"".join(x[2] for x in sorted(row))} for row in rows]


def numeric(token, variable, year, province):
    if NUMBER.fullmatch(token): return float(token), ""
    if (variable, year, province) in CORRECTIONS:
        return CORRECTIONS[(variable, year, province)], f"PDF text-layer correction: {token!r}; visually checked on original page."
    raise ValueError(f"Non-numeric token for {variable}/{year}/{province}: {token!r}")


def standard_table(doc, variable):
    page_no, printed, table, unit, label_band, bands, trailing = TABLES[variable]
    words = doc[page_no - 1].get_text("words")
    labels = group(words, *label_band)
    if len(labels) != 32 + trailing: raise ValueError(f"Unexpected labels in {table}: {len(labels)}")
    labels = labels[1:len(labels)-trailing if trailing else None]
    records = []
    for year in YEARS:
        values = group(words, *bands[year])
        if len(values) != 32 + trailing: raise ValueError(f"Unexpected values in {table}/{year}: {len(values)}")
        values = values[1:len(values)-trailing if trailing else None]
        for province, label, value in zip(PROVINCES, labels, values):
            val, correction = numeric(value["text"], variable, year, province)
            gap = abs(label["y"] - value["y"])
            if gap > 12: raise ValueError(f"Row mismatch {variable}/{year}/{province}: y-gap {gap}")
            records.append({"province":province,"year":year,"variable":variable,"value":val,"unit":unit,"source_yearbook":"China Electric Power Yearbook 2025","source_table":table,"pdf_page_number":page_no,"printed_page_number":printed,"province_text":label["text"],"province_y_coordinate":round(label["y"],2),"value_text":value["text"],"value_y_coordinate":round(value["y"],2),"label_value_y_gap":round(gap,2),"mapping_status":"direct published province row","transcription_correction":correction})
    return records


def grid_table(doc):
    page_no, printed, table, unit, label_band, bands, _ = TABLES["grid_investment"]
    words = doc[page_no - 1].get_text("words"); labels = group(words, *label_band)
    if len(labels) != 41: raise ValueError(f"Unexpected labels in {table}: {len(labels)}")
    records = []
    for year in YEARS:
        values = group(words, *bands[year])
        if len(values) != 37: raise ValueError(f"Unexpected numeric rows in {table}/{year}: {len(values)}")
        for province in PROVINCES:
            if province not in GRID_ROWS:
                records.append({"province":province,"year":year,"variable":"grid_investment","value":None,"unit":unit,"source_yearbook":"China Electric Power Yearbook 2025","source_table":table,"pdf_page_number":page_no,"printed_page_number":printed,"province_text":None,"province_y_coordinate":None,"value_text":None,"value_y_coordinate":None,"label_value_y_gap":None,"mapping_status":"missing by design: province split across grid-company territories","transcription_correction":""})
                continue
            label = labels[GRID_ROWS[province]]; value = min(values, key=lambda item:abs(item["y"]-label["y"]))
            gap = abs(label["y"] - value["y"])
            if gap > 12: raise ValueError(f"Row mismatch grid_investment/{year}/{province}: y-gap {gap}")
            val, correction = numeric(value["text"], "grid_investment", year, province)
            records.append({"province":province,"year":year,"variable":"grid_investment","value":val,"unit":unit,"source_yearbook":"China Electric Power Yearbook 2025","source_table":table,"pdf_page_number":page_no,"printed_page_number":printed,"province_text":label["text"],"province_y_coordinate":round(label["y"],2),"value_text":value["text"],"value_y_coordinate":round(value["y"],2),"label_value_y_gap":round(gap,2),"mapping_status":"direct published grid-company territory row","transcription_correction":correction})
    return records


def main():
    OUT.mkdir(parents=True, exist_ok=True); AUDIT.mkdir(parents=True, exist_ok=True)
    with fitz.open(PDF) as doc:
        records = standard_table(doc, "thermal_utilization_hours") + standard_table(doc, "transmission_route_length") + grid_table(doc)
    long = pd.DataFrame(records).sort_values(["province","year","variable"])
    if len(long) != 465 or long.duplicated(["province","year","variable"]).any(): raise ValueError("Expected unique 31 provinces × 5 years × 3 variables")
    long.to_csv(OUT / "power_yearbook_2025_supplementary_2020_2024_long.csv", index=False, encoding="utf-8-sig")
    values = long.pivot(index=["province","year"],columns="variable",values="value").reset_index()
    mapping = long.pivot(index=["province","year"],columns="variable",values="mapping_status").reset_index().rename(columns=lambda x: x if x in {"province","year"} else f"{x}_mapping_status")
    wide = values.merge(mapping,on=["province","year"],validate="one_to_one").sort_values(["province","year"])
    wide["source_yearbook"]="China Electric Power Yearbook 2025"
    wide["notes"]="Same-source 2020--2024 panel. Grid investment is intentionally missing for Hebei and Inner Mongolia because the published table splits their grid-company territories."
    wide.to_csv(OUT / "province_power_supplementary_same_source_2020_2024.csv", index=False, encoding="utf-8-sig")
    old = pd.read_csv(OUT / "power_panel_2016_2020.csv").query("year == 2020")[["province","thermal_utilization_hours","transmission_route_length","grid_investment"]]
    new = wide.query("year == 2020")[["province","thermal_utilization_hours","transmission_route_length","grid_investment"]]
    check = old.merge(new,on="province",suffixes=("_prior","_2025"),validate="one_to_one")
    for name in ("thermal_utilization_hours","transmission_route_length","grid_investment"):
        check[f"{name}_difference"] = check[f"{name}_2025"] - check[f"{name}_prior"]
        check[f"{name}_match"] = check[f"{name}_difference"].eq(0) | (check[f"{name}_2025"].isna() & check[f"{name}_prior"].isna())
    check.to_csv(AUDIT / "power_yearbook_2025_supplementary_2020_overlap_check.csv", index=False, encoding="utf-8-sig")
    sample = long.loc[long["province"].isin(["北京","河北","内蒙古","辽宁","上海","江苏","广东","四川","新疆","西藏"])].copy()
    sample["manual_checked"] = "pending visual review"
    sample["manual_result"] = "pending"
    sample.to_csv(AUDIT / "power_yearbook_2025_supplementary_manual_review.csv", index=False, encoding="utf-8-sig")
    print("Created supplementary long/wide panels and 2020 overlap audit.")


if __name__ == "__main__": main()
