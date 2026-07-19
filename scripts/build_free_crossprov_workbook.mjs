import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const root = path.resolve(import.meta.dirname, "..");
const outputDir = path.join(root, "outputs", "free_crossprov_data");

function csvRows(text) {
  // The project CSVs are simple source registers: no embedded commas or quoted fields.
  return text.trim().split(/\r?\n/).map((line) => line.split(","));
}

async function loadCsv(relativePath) {
  return csvRows(await fs.readFile(path.join(root, relativePath), "utf8"));
}

function safeText(value) {
  return value ?? "";
}

function setTableStyle(sheet, rangeAddress, headerColor = "#1F4E78") {
  const range = sheet.getRange(rangeAddress);
  range.format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
  const header = sheet.getRange(`${rangeAddress.split(":")[0]}:${rangeAddress.split(":")[0].replace(/\d+$/, "")}1`);
  // Header is styled explicitly by each caller because tables begin at different rows.
  return range;
}

const verifiedRows = await loadCsv("data/free_crossprov_electricity_raw_verified.csv");
const partialRows = await loadCsv("data/free_crossprov_electricity_partial_verified.csv");
const candidateRows = await loadCsv("data/free_crossprov_electricity_candidate_secondary.csv");
const registryRows = await loadCsv("data/free_crossprov_source_registry.csv");
const standardCoalRows = await loadCsv("data/processed/interprovincial_electricity_balance_2023_standard_coal_audit.csv");

const workbook = Workbook.create();
const readme = workbook.worksheets.add("README");
const verified = workbook.worksheets.add("Verified_raw");
const mergeSheet = workbook.worksheets.add("Merge_ready");
const partial = workbook.worksheets.add("Partial_not_merge");
const candidate = workbook.worksheets.add("Candidate_not_merge");
const registry = workbook.worksheets.add("Source_registry");
const standardCoal = workbook.worksheets.add("2023_standard_coal");

for (const sheet of [readme, verified, mergeSheet, partial, candidate, registry, standardCoal]) sheet.showGridLines = false;

readme.getRange("A1:H1").merge();
readme.getRange("A1").values = [["Free provincial electricity-transfer data - audit workbook"]];
readme.getRange("A1:H1").format = { fill: "#1F4E78", font: { bold: true, color: "#FFFFFF", size: 15 }, horizontalAlignment: "center" };
readme.getRange("A3:B12").values = [
  ["Scope", "Merge-ready data use free official provincial-yearbook sources only. Candidate data are visibly segregated. This is a growing audited collection, not a complete national panel."],
  ["Verified physical data", "Jilin (2019-2023), Fujian (2017-2021), Tianjin (2019-2023), Chongqing (2019-2023), Shanghai (2020-2023), Sichuan (2018-2022). Unit: 100 million kWh."],
  ["Partial physical data", "Jiangxi (2020-2022) reports only imports. Hainan has 2018-2019 and 2022-2023 external-system imports and exports, but its input combines other provinces with foreign systems. Both stay separate and are not merge-ready."],
  ["Candidate data", "Shandong (2019-2023) has a complete candidate series from a readable preview of the official 2024 yearbook table. It reconciles but remains outside the merge-ready panel until the direct official XLS is checked."],
  ["Sign convention", "Export is stored as a negative value. Net import = import + signed export."],
  ["Current cross-check", "The 2023 standard-coal sheet has 30 provinces from the local China Energy Statistical Yearbook 2024. It is not kWh data."],
  ["Missing values", "Never treat a blank source cell as zero before checking the original table note."],
  ["Econometric role", "Use transfers as a mechanism or matched-subsample robustness check, not an automatic baseline control."],
  ["Source lineage", "Each verified observation contains a direct official URL and table name."],
  ["Last update", "2026-07-19"],
];
readme.getRange("A3:A12").format = { fill: "#D9EAF7", font: { bold: true }, verticalAlignment: "center" };
readme.getRange("A3:B12").format.borders = { preset: "all", style: "thin", color: "#B7C9E2" };
readme.getRange("B3:B12").format.wrapText = true;
readme.getRange("A1:H12").format.autofitColumns();
readme.getRange("B3:B12").format.columnWidth = 75;
readme.getRange("A3:A12").format.columnWidth = 22;
readme.getRange("A3:B12").format.autofitRows();

verified.getRangeByIndexes(0, 0, verifiedRows.length, verifiedRows[0].length).values = verifiedRows;
verified.getRange("A1:I1").format = { fill: "#1F4E78", font: { bold: true, color: "#FFFFFF" }, wrapText: true };
verified.getRange(`A1:I${verifiedRows.length}`).format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
verified.getRange(`B2:E${verifiedRows.length}`).format.numberFormat = "0.00";
verified.freezePanes.freezeRows(1);
verified.getRange("A:I").format.autofitColumns();
verified.getRange(`F2:I${verifiedRows.length}`).format.wrapText = true;
verified.getRange("F:F").format.columnWidth = 55;
verified.getRange("G:G").format.columnWidth = 38;
verified.getRange("H:H").format.columnWidth = 55;
verified.getRange("I:I").format.columnWidth = 28;

const mergeHeaders = ["province", "year", "import_100m_kwh", "export_signed_100m_kwh", "net_import_formula_100m_kwh", "source_net_import_100m_kwh", "formula_difference", "merge_status"];
mergeSheet.getRangeByIndexes(0, 0, 1, mergeHeaders.length).values = [mergeHeaders];
const mergeValues = verifiedRows.slice(1).map((row) => [row[0], Number(row[1]), Number(row[2]), Number(row[3]), null, Number(row[4]), null, "verified physical data"]);
mergeSheet.getRangeByIndexes(1, 0, mergeValues.length, mergeHeaders.length).values = mergeValues;
mergeSheet.getRange("E2").formulas = [["=C2+D2"]];
mergeSheet.getRange(`E2:E${mergeValues.length + 1}`).fillDown();
mergeSheet.getRange("G2").formulas = [["=E2-F2"]];
mergeSheet.getRange(`G2:G${mergeValues.length + 1}`).fillDown();
mergeSheet.getRange("A1:H1").format = { fill: "#2E75B6", font: { bold: true, color: "#FFFFFF" }, wrapText: true };
mergeSheet.getRange(`A1:H${mergeValues.length + 1}`).format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
mergeSheet.getRange(`B2:G${mergeValues.length + 1}`).format.numberFormat = "0.00";
mergeSheet.freezePanes.freezeRows(1);
mergeSheet.getRange("A:H").format.autofitColumns();
mergeSheet.getRange("H:H").format.columnWidth = 24;

const partialValues = partialRows.map((row, rowIndex) => row.map((value, columnIndex) => {
  if (rowIndex > 0 && columnIndex >= 1 && columnIndex <= 4 && value !== "") return Number(value);
  return safeText(value);
}));
partial.getRangeByIndexes(0, 0, partialRows.length, partialRows[0].length).values = partialValues;
partial.getRange("A1:J1").format = { fill: "#C55A11", font: { bold: true, color: "#FFFFFF" }, wrapText: true };
partial.getRange(`A1:J${partialRows.length}`).format.borders = { preset: "all", style: "thin", color: "#F4B183" };
partial.getRange(`B2:E${partialRows.length}`).format.numberFormat = "0.######";
partial.freezePanes.freezeRows(1);
partial.getRange("A:J").format.autofitColumns();
partial.getRange("G:G").format.columnWidth = 65;
partial.getRange("I:I").format.columnWidth = 82;
partial.getRange("J:J").format.columnWidth = 34;
partial.getRange("G:J").format.wrapText = true;

const candidateValues = candidateRows.map((row, rowIndex) => row.map((value, columnIndex) => {
  if (rowIndex > 0 && columnIndex >= 1 && columnIndex <= 4 && value !== "") return Number(value);
  return safeText(value);
}));
candidate.getRangeByIndexes(0, 0, candidateRows.length, candidateRows[0].length).values = candidateValues;
candidate.getRange("A1:J1").format = { fill: "#A65E00", font: { bold: true, color: "#FFFFFF" }, wrapText: true };
candidate.getRange(`A1:J${candidateRows.length}`).format.borders = { preset: "all", style: "thin", color: "#F4B183" };
candidate.getRange(`B2:E${candidateRows.length}`).format.numberFormat = "0.#######";
candidate.freezePanes.freezeRows(1);
candidate.getRange("A:J").format.autofitColumns();
candidate.getRange("F:G").format.columnWidth = 60;
candidate.getRange("H:H").format.columnWidth = 36;
candidate.getRange("I:I").format.columnWidth = 72;
candidate.getRange("J:J").format.columnWidth = 40;
candidate.getRange("F:J").format.wrapText = true;

registry.getRangeByIndexes(0, 0, registryRows.length, registryRows[0].length).values = registryRows.map((row) => row.map(safeText));
registry.getRange("A1:J1").format = { fill: "#5B9BD5", font: { bold: true, color: "#FFFFFF" }, wrapText: true };
registry.getRange(`A1:J${registryRows.length}`).format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
registry.freezePanes.freezeRows(1);
registry.getRange("A:J").format.autofitColumns();
registry.getRange("C:C").format.columnWidth = 65;
registry.getRange("J:J").format.columnWidth = 58;
registry.getRange("E:J").format.wrapText = true;

standardCoal.getRangeByIndexes(0, 0, standardCoalRows.length, standardCoalRows[0].length).values = standardCoalRows.map((row) => row.map(safeText));
standardCoal.getRange("A1:L1").format = { fill: "#7F6000", font: { bold: true, color: "#FFFFFF" }, wrapText: true };
standardCoal.getRange(`A1:L${standardCoalRows.length}`).format.borders = { preset: "all", style: "thin", color: "#E7D7AF" };
standardCoal.freezePanes.freezeRows(1);
standardCoal.getRange("A:L").format.autofitColumns();
standardCoal.getRange("H:L").format.wrapText = true;
standardCoal.getRange("H:H").format.columnWidth = 40;
standardCoal.getRange("K:L").format.columnWidth = 50;

await fs.mkdir(outputDir, { recursive: true });
const preview = await workbook.render({ sheetName: "README", range: "A1:H12", scale: 1.5, format: "png" });
await fs.writeFile(path.join(outputDir, "preview.png"), new Uint8Array(await preview.arrayBuffer()));
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(path.join(outputDir, "free_crossprov_electricity_data_v1.xlsx"));
