import { SpreadsheetFile, FileBlob } from "@oai/artifact-tool";
import fs from "node:fs/promises";

const input = "outputs/free_crossprov_data/free_crossprov_electricity_data_v1.xlsx";
const outputDir = "outputs/free_crossprov_data/qa";

const workbook = await SpreadsheetFile.importXlsx(
  await FileBlob.load(input),
);

const sheetNames = [
  "README",
  "Verified_raw",
  "Merge_ready",
  "Partial_not_merge",
  "Candidate_not_merge",
  "Source_registry",
  "2023_standard_coal",
];

for (const sheetName of sheetNames) {
  const sheet = workbook.worksheets.getItem(sheetName);
  const rendered = await workbook.render({
    sheetName,
    range: "A1:J38",
    scale: 1.5,
  });
  await fs.mkdir(outputDir, { recursive: true });
  await fs.writeFile(
    `${outputDir}/${sheetName}.png`,
    new Uint8Array(await rendered.arrayBuffer()),
  );
}

const check = await workbook.inspect({
  kind: "table",
  range: "Merge_ready!A1:J30",
  include: "values,formulas",
});
console.log(check.ndjson);
