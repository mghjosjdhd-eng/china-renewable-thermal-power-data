import fs from "node:fs/promises";
import path from "node:path";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const root = process.env.PROJECT_ROOT;
if (!root) throw new Error("PROJECT_ROOT is required.");
const processed = path.join(root, "data", "processed");
const outputDir = path.join(root, "outputs", "energy_data_check");

function parseCsv(text) {
  const lines = text.replace(/^\uFEFF/, "").trim().split(/\r?\n/);
  const headers = lines[0].split(",");
  return lines.slice(1).map((line) => {
    const values = line.split(",");
    return Object.fromEntries(headers.map((header, index) => [header, values[index] ?? ""]));
  });
}

async function readCsv(name) {
  return parseCsv(await fs.readFile(path.join(processed, name), "utf8"));
}

function valueForCell(value) {
  if (value === "" || value === undefined) return null;
  const asNumber = Number(value);
  return Number.isFinite(asNumber) && String(value).trim() !== "" ? asNumber : value;
}

function makeMatrix(rows, fields) {
  return [fields, ...rows.map((row) => fields.map((field) => valueForCell(row[field])))];
}

function setDataSheetStyle(sheet, rowCount, colCount, name) {
  const lastCol = String.fromCharCode(64 + colCount);
  sheet.showGridLines = false;
  sheet.getRange(`A1:${lastCol}1`).format = {
    fill: "#1F4E78",
    font: { bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
  };
  sheet.getRange(`A1:${lastCol}${rowCount}`).format.borders = { preset: "inside", style: "thin", color: "#D9E2F3" };
  sheet.getRange(`A1:${lastCol}${rowCount}`).format.rowHeight = 18;
  sheet.getRange(`A1:${lastCol}1`).format.rowHeight = 32;
  sheet.freezePanes.freezeRows(1);
  sheet.freezePanes.freezeColumns(2);
  sheet.tables.add(`A1:${lastCol}${rowCount}`, true, name);
}

function setWidths(sheet, fields) {
  fields.forEach((field, index) => {
    const columnLetter = String.fromCharCode(65 + index);
    const range = sheet.getRange(`${columnLetter}:${columnLetter}`);
    if (field === "province") range.format.columnWidth = 12;
    else if (field === "year") range.format.columnWidth = 10;
    else if (field.includes("source")) range.format.columnWidth = 38;
    else if (field.includes("share")) range.format.columnWidth = 16;
    else range.format.columnWidth = 19;
  });
}

const regressionRows = await readCsv("province_power_economic_panel_2017_2023.csv");
const descriptiveRows = await readCsv("province_power_main_panel_2017_2024.csv");
const mainQuality = await readCsv("province_power_main_panel_2017_2024_quality_check.csv");
const economicQuality = await readCsv("economic_controls_2017_2023_quality_check.csv");

const regressionFields = Object.keys(regressionRows[0]);
const descriptiveFields = Object.keys(descriptiveRows[0]);
const qualityRows = [
  ...mainQuality.map((row) => ({ dataset: "描述性样本", ...row })),
  ...economicQuality.map((row) => ({ dataset: "经济控制变量", ...row })),
];
const qualityFields = ["dataset", ...Object.keys(mainQuality[0])];

const workbook = Workbook.create();
const overview = workbook.worksheets.add("使用说明");
const regression = workbook.worksheets.add("回归样本_2017_2023");
const descriptive = workbook.worksheets.add("描述性样本_2017_2024");
const quality = workbook.worksheets.add("缺失检查");
const dictionary = workbook.worksheets.add("变量说明");

overview.showGridLines = false;
overview.mergeCells("A1:H1");
overview.getRange("A1").values = [["新能源扩张与火电发电：数据核对工作簿"]];
overview.getRange("A1:H1").format = {
  fill: "#1F4E78", font: { bold: true, color: "#FFFFFF", size: 16 },
  horizontalAlignment: "center", verticalAlignment: "center",
};
overview.getRange("A1:H1").format.rowHeight = 30;
overview.getRange("A3:B8").values = [
  ["项目", "说明"],
  ["回归样本", "2017–2023 年；包含 GDP、第二产业占比、人口等控制变量。"],
  ["描述性样本", "2017–2024 年；用于展示最新趋势，2024 年尚未合并同口径经济控制变量。"],
  ["能否年份不同", "可以。前提是正文明确说明：回归识别和趋势描述承担不同任务，不能把两者混为同一估计样本。"],
  ["主解释变量", "风电发电量 + 太阳能发电量；使用实际发电量而非装机容量。"],
  ["主结果变量", "火力发电量。它是煤电的重要代理，但不完全等于煤电。"],
];
overview.getRange("A3:B3").format = { fill: "#D9EAF7", font: { bold: true, color: "#1F1F1F" } };
overview.getRange("A3:B8").format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
overview.getRange("A4:A8").format.font = { bold: true, color: "#1F4E78" };
overview.getRange("A3:B8").format.wrapText = true;
overview.getRange("A:A").format.columnWidth = 20;
overview.getRange("B:B").format.columnWidth = 82;
overview.getRange("A10:B14").values = [
  ["自动核对", "数值"],
  ["回归样本行数", null],
  ["描述性样本行数", null],
  ["描述性样本年份范围", "2017–2024"],
  ["回归样本年份范围", "2017–2023"],
];
overview.getRange("B11").formulas = [[`=COUNTA('回归样本_2017_2023'!A2:A${regressionRows.length + 1})`]];
overview.getRange("B12").formulas = [[`=COUNTA('描述性样本_2017_2024'!A2:A${descriptiveRows.length + 1})`]];
overview.getRange("A10:B10").format = { fill: "#70AD47", font: { bold: true, color: "#FFFFFF" } };
overview.getRange("A10:B14").format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
overview.getRange("A16:H20").merge();
overview.getRange("A16").values = [["核对建议：先随机抽取北京、江苏、内蒙古、新疆等省份的 2020、2023、2024 年数值，与年鉴表逐格比对。若准备正式写作，经济控制变量需再以国家统计局或省级统计年鉴复核口径。"]];
overview.getRange("A16:H20").format = { fill: "#FFF2CC", font: { color: "#7F6000" }, wrapText: true, verticalAlignment: "center" };

regression.getRangeByIndexes(0, 0, regressionRows.length + 1, regressionFields.length).values = makeMatrix(regressionRows, regressionFields);
setDataSheetStyle(regression, regressionRows.length + 1, regressionFields.length, "RegressionSampleTable");
setWidths(regression, regressionFields);
regression.getRange("B2:B218").format.numberFormat = "0";

descriptive.getRangeByIndexes(0, 0, descriptiveRows.length + 1, descriptiveFields.length).values = makeMatrix(descriptiveRows, descriptiveFields);
setDataSheetStyle(descriptive, descriptiveRows.length + 1, descriptiveFields.length, "DescriptiveSampleTable");
setWidths(descriptive, descriptiveFields);
descriptive.getRange("B2:B249").format.numberFormat = "0";

quality.getRangeByIndexes(0, 0, qualityRows.length + 1, qualityFields.length).values = makeMatrix(qualityRows, qualityFields);
setDataSheetStyle(quality, qualityRows.length + 1, qualityFields.length, "QualityCheckTable");
setWidths(quality, qualityFields);

const dictionaryRows = [
  ["变量", "含义", "单位", "主要用途"],
  ["thermal_generation_100m_kwh", "火力发电量", "亿千瓦时", "主结果变量；煤电代理，不等于煤电"],
  ["wind_generation_100m_kwh", "风电发电量", "亿千瓦时", "核心解释变量组成"],
  ["solar_generation_100m_kwh", "太阳能发电量", "亿千瓦时", "核心解释变量组成"],
  ["wind_solar_generation_100m_kwh", "风电+太阳能发电量", "亿千瓦时", "核心解释变量"],
  ["social_electricity_use_100m_kwh", "全社会用电量", "亿千瓦时", "关键需求控制变量"],
  ["gdp", "地区生产总值", "亿元", "经济规模控制，仅2017–2023"],
  ["secondary_industry_share", "第二产业增加值/GDP", "0–1", "产业结构控制，仅2017–2023"],
  ["resident_population", "年末常住人口", "万人", "人口规模控制，仅2017–2023"],
  ["thermal_utilization_hours", "火电平均利用小时", "小时", "补充结果，目前仅2017–2020"],
  ["raw_coal_power_10k_ton", "电厂发电耗用原煤量", "万吨", "补充结果，目前仅2017–2020"],
];
dictionary.getRangeByIndexes(0, 0, dictionaryRows.length, 4).values = dictionaryRows;
dictionary.showGridLines = false;
dictionary.getRange("A1:D1").format = { fill: "#1F4E78", font: { bold: true, color: "#FFFFFF" }, horizontalAlignment: "center" };
dictionary.getRange(`A1:D${dictionaryRows.length}`).format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
dictionary.getRange(`A1:D${dictionaryRows.length}`).format.wrapText = true;
dictionary.getRange("A:A").format.columnWidth = 38;
dictionary.getRange("B:B").format.columnWidth = 30;
dictionary.getRange("C:C").format.columnWidth = 16;
dictionary.getRange("D:D").format.columnWidth = 48;
dictionary.freezePanes.freezeRows(1);

const inspect = await workbook.inspect({ kind: "table", range: "使用说明!A1:B14", include: "values,formulas", tableMaxRows: 20, tableMaxCols: 8 });
console.log(inspect.ndjson);
const preview = await workbook.render({ sheetName: "使用说明", range: "A1:H20", scale: 1.4, format: "png" });
await fs.mkdir(outputDir, { recursive: true });
await fs.writeFile(path.join(outputDir, "preview.png"), new Uint8Array(await preview.arrayBuffer()));
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(path.join(outputDir, "新能源替代煤电_数据核对.xlsx"));
console.log("Workbook exported.");
