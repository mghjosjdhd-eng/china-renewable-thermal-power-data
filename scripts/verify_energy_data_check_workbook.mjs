import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const filePath = process.env.WORKBOOK_PATH;
const file = await FileBlob.load(filePath);
const workbook = await SpreadsheetFile.importXlsx(file);
const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
  summary: "formula error scan",
});
console.log(errors.ndjson);
const summary = await workbook.inspect({
  kind: "table",
  range: "使用说明!A10:B14",
  include: "values,formulas",
  tableMaxRows: 10,
  tableMaxCols: 4,
});
console.log(summary.ndjson);
