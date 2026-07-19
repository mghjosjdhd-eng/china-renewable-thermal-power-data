import fs from "node:fs/promises";
import path from "node:path";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const root = process.env.PROJECT_ROOT;
if (!root) throw new Error("PROJECT_ROOT is required.");
const processed = path.join(root, "data", "processed");
const outputDir = path.join(root, "outputs", "energy_data_check");

// CSV files contain source labels that may include commas and quoted text.
// This parser implements the RFC-4180 essentials rather than splitting lines.
function parseCsv(text) {
  const input = text.replace(/^\uFEFF/, "");
  const rows = [];
  let row = [];
  let value = "";
  let quoted = false;
  for (let index = 0; index < input.length; index += 1) {
    const character = input[index];
    if (character === '"') {
      if (quoted && input[index + 1] === '"') {
        value += '"';
        index += 1;
      } else {
        quoted = !quoted;
      }
    } else if (character === "," && !quoted) {
      row.push(value);
      value = "";
    } else if ((character === "\n" || character === "\r") && !quoted) {
      if (character === "\r" && input[index + 1] === "\n") index += 1;
      row.push(value);
      if (row.some((cell) => cell !== "")) rows.push(row);
      row = [];
      value = "";
    } else {
      value += character;
    }
  }
  if (quoted) throw new Error("Malformed CSV: unclosed quoted field.");
  row.push(value);
  if (row.some((cell) => cell !== "")) rows.push(row);
  const [headers, ...dataRows] = rows;
  if (!headers) return [];
  return dataRows.map((cells) => Object.fromEntries(headers.map((header, i) => [header, cells[i] ?? ""])));
}

async function readCsv(name) {
  return parseCsv(await fs.readFile(path.join(processed, name), "utf8"));
}

function valueForCell(value) {
  if (value === "" || value === undefined) return null;
  const numeric = Number(value);
  return Number.isFinite(numeric) && String(value).trim() !== "" ? numeric : value;
}

function makeMatrix(rows, fields) {
  return [fields, ...rows.map((row) => fields.map((field) => valueForCell(row[field])))];
}

function columnLetter(index) {
  let current = index;
  let output = "";
  while (current > 0) {
    const remainder = (current - 1) % 26;
    output = String.fromCharCode(65 + remainder) + output;
    current = Math.floor((current - 1) / 26);
  }
  return output;
}

function styleTable(sheet, rowCount, colCount, name) {
  const lastColumn = columnLetter(colCount);
  const range = sheet.getRange(`A1:${lastColumn}${rowCount}`);
  sheet.showGridLines = false;
  sheet.getRange(`A1:${lastColumn}1`).format = {
    fill: "#1F4E78",
    font: { bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
  };
  range.format.borders = { preset: "inside", style: "thin", color: "#D9E2F3" };
  range.format.rowHeight = 18;
  sheet.getRange(`A1:${lastColumn}1`).format.rowHeight = 36;
  sheet.freezePanes.freezeRows(1);
  sheet.freezePanes.freezeColumns(2);
  sheet.tables.add(`A1:${lastColumn}${rowCount}`, true, name);
}

function setWidths(sheet, fields) {
  fields.forEach((field, index) => {
    const column = columnLetter(index + 1);
    const range = sheet.getRange(`${column}:${column}`);
    if (field === "province") range.format.columnWidth = 12;
    else if (field === "year") range.format.columnWidth = 10;
    else if (field.includes("source") || field.includes("vintage")) range.format.columnWidth = 38;
    else if (field.includes("share")) range.format.columnWidth = 16;
    else range.format.columnWidth = 19;
  });
}

const regressionRows = await readCsv("province_power_official_economic_panel_2017_2023.csv");
const descriptiveRows = await readCsv("province_power_main_panel_2017_2024.csv");
const mainQuality = await readCsv("province_power_main_panel_2017_2024_quality_check.csv");
const officialQuality = await readCsv("province_power_official_economic_panel_2017_2023_quality_check.csv");
if (!regressionRows.length || !descriptiveRows.length) throw new Error("Required processed panel is empty.");

const regressionFields = Object.keys(regressionRows[0]);
const descriptiveFields = Object.keys(descriptiveRows[0]);
const qualityRows = [
  ...mainQuality.map((row) => ({ dataset: "描述性主面板（2017–2024）", ...row })),
  ...officialQuality.map((row) => ({ dataset: "正式回归面板（官方控制变量，2017–2023）", ...row })),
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
overview.getRange("A1").values = [["新能源扩张与火力发电：数据核对工作簿"]];
overview.getRange("A1:H1").format = {
  fill: "#1F4E78", font: { bold: true, color: "#FFFFFF", size: 16 },
  horizontalAlignment: "center", verticalAlignment: "center",
};
overview.getRange("A1:H1").format.rowHeight = 30;
overview.getRange("A3:B8").values = [
  ["项目", "说明"],
  ["正式回归样本", "2017–2023 年；经济控制变量逐年取自《中国统计年鉴》官方表 3-9 与分地区年末人口表。"],
  ["描述性样本", "2017–2024 年；用于展示最新趋势。2024 年尚未合并同口径官方经济控制变量。"],
  ["年份不一致", "可以：回归识别与趋势描述承担不同任务，但论文必须分别报告样本期，不能将二者混为同一估计样本。"],
  ["主要解释变量", "风电发电量 + 太阳能发电量；使用实际发电量而非装机容量。"],
  ["主结果变量", "火力发电量。它是煤电的重要代理，但不完全等同于煤电；不得将结果直接写成煤电退出。"],
];
overview.getRange("A3:B3").format = { fill: "#D9EAF7", font: { bold: true, color: "#1F1F1F" } };
overview.getRange("A3:B8").format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
overview.getRange("A4:A8").format.font = { bold: true, color: "#1F4E78" };
overview.getRange("A3:B8").format.wrapText = true;
overview.getRange("A:A").format.columnWidth = 21;
overview.getRange("B:B").format.columnWidth = 82;
overview.getRange("A10:B14").values = [
  ["自动核对", "数值"],
  ["正式回归样本行数", null],
  ["描述性样本行数", null],
  ["描述性样本年份范围", "2017–2024"],
  ["正式回归样本年份范围", "2017–2023"],
];
overview.getRange("B11").formulas = [[`=COUNTA('回归样本_2017_2023'!A2:A${regressionRows.length + 1})`]];
overview.getRange("B12").formulas = [[`=COUNTA('描述性样本_2017_2024'!A2:A${descriptiveRows.length + 1})`]];
overview.getRange("A10:B10").format = { fill: "#70AD47", font: { bold: true, color: "#FFFFFF" } };
overview.getRange("A10:B14").format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
overview.getRange("A16:H20").merge();
overview.getRange("A16").values = [["核对建议：随机抽取北京、江苏、内蒙古、新疆等省份的 2020、2023、2024 年数值，与年鉴表逐格比对。来源目录中的 source_manifest.csv、cross_yearbook_overlap_comparison.csv 与 data_integrity_report.md 记录了来源、跨年鉴重叠核对和完整性检查。原始年鉴因版权限制不收入公开仓库。"]];
overview.getRange("A16:H20").format = { fill: "#FFF2CC", font: { color: "#7F6000" }, wrapText: true, verticalAlignment: "center" };

regression.getRangeByIndexes(0, 0, regressionRows.length + 1, regressionFields.length).values = makeMatrix(regressionRows, regressionFields);
styleTable(regression, regressionRows.length + 1, regressionFields.length, "OfficialRegressionSampleTable");
setWidths(regression, regressionFields);
regression.getRange(`B2:B${regressionRows.length + 1}`).format.numberFormat = "0";

descriptive.getRangeByIndexes(0, 0, descriptiveRows.length + 1, descriptiveFields.length).values = makeMatrix(descriptiveRows, descriptiveFields);
styleTable(descriptive, descriptiveRows.length + 1, descriptiveFields.length, "DescriptiveSampleTable");
setWidths(descriptive, descriptiveFields);
descriptive.getRange(`B2:B${descriptiveRows.length + 1}`).format.numberFormat = "0";

quality.getRangeByIndexes(0, 0, qualityRows.length + 1, qualityFields.length).values = makeMatrix(qualityRows, qualityFields);
styleTable(quality, qualityRows.length + 1, qualityFields.length, "QualityCheckTable");
setWidths(quality, qualityFields);

const dictionaryRows = [
  ["变量", "含义", "单位", "主要用途"],
  ["thermal_generation_100m_kwh", "火力发电量", "亿千瓦时", "主结果变量；煤电代理，不等于煤电"],
  ["wind_generation_100m_kwh", "风电发电量", "亿千瓦时", "核心解释变量组成"],
  ["solar_generation_100m_kwh", "太阳能发电量", "亿千瓦时", "核心解释变量组成"],
  ["wind_solar_generation_100m_kwh", "风电 + 太阳能发电量", "亿千瓦时", "核心解释变量"],
  ["social_electricity_use_100m_kwh", "全社会用电量", "亿千瓦时", "关键需求控制变量"],
  ["gdp", "地区生产总值", "亿元", "经济规模控制；官方年鉴，2017–2023"],
  ["secondary_industry_share", "第二产业增加值 / GDP", "比例", "产业结构控制；官方年鉴，2017–2023"],
  ["resident_population", "年末常住人口", "万人", "人口规模控制；官方年鉴，2017–2023"],
  ["thermal_utilization_hours", "火电平均利用小时", "小时", "补充结果；目前仅 2017–2020"],
  ["raw_coal_power_10k_ton", "电厂发电耗用原煤", "万吨", "补充结果；目前仅 2017–2020"],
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

const inspect = await workbook.inspect({ kind: "table", range: "使用说明!A1:B20", include: "values,formulas", tableMaxRows: 20, tableMaxCols: 8 });
console.log(inspect.ndjson);
const errors = await workbook.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A", options: { useRegex: true, maxResults: 100 }, summary: "formula error scan" });
console.log(errors.ndjson);
await fs.mkdir(outputDir, { recursive: true });
for (const sheetName of ["使用说明", "回归样本_2017_2023", "描述性样本_2017_2024", "缺失检查", "变量说明"]) {
  const preview = await workbook.render({ sheetName, autoCrop: "all", scale: 1, format: "png" });
  await fs.writeFile(path.join(outputDir, `${sheetName}.png`), new Uint8Array(await preview.arrayBuffer()));
}
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(path.join(outputDir, "新能源替代煤电_数据核对.xlsx"));
console.log("Workbook exported.");
