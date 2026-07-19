param(
  [string]$InputDirectory = "$PSScriptRoot\..\tmp\energy2024",
  [string]$OutputDirectory = "$PSScriptRoot\..\data\processed"
)

$ErrorActionPreference = 'Stop'
$nullTokens = @('', '-', '---', 'NA', 'N/A')

function Convert-CellNumber([string]$Value) {
  $clean = ($Value -replace '[,\s]', '').Trim()
  if ($nullTokens -contains $clean) { return $null }
  $number = 0.0
  if ([double]::TryParse($clean, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$number)) { return $number }
  if ([double]::TryParse($clean, [ref]$number)) { return $number }
  return $null
}

function Get-Workbook([string]$Pattern) {
  $files = @(Get-ChildItem -Path $InputDirectory -Recurse -Filter $Pattern -File)
  if ($files.Count -ne 1) { throw "Expected one workbook matching $Pattern; found $($files.Count)" }
  return $files[0].FullName
}

function Get-ProvinceList($Sheet) {
  $items = @()
  for ($r = 4; $r -le $Sheet.UsedRange.Rows.Count; $r++) {
    $name = (([string]$Sheet.Cells.Item($r,1).Text).Trim() -replace '\s','')
    if ($name.Length -gt 0) { $items += $name }
  }
  $items = @($items | Select-Object -First 31)
  if ($items.Count -ne 31) { throw 'Could not obtain 31 provinces from the total-generation workbook.' }
  return $items
}

function Read-YearColumns($Sheet, [int]$HeaderRow, [int]$FirstColumn, [int]$LastColumn, [int[]]$Years) {
  $map = @{}
  for ($c = $FirstColumn; $c -le $LastColumn; $c++) {
    $text = ([string]$Sheet.Cells.Item($HeaderRow,$c).Text).Trim()
    if ($text -match '^20\d\d') {
      $year = [int]$text.Substring(0,4)
      if ($Years -contains $year) { $map[$year] = $c }
    }
  }
  return $map
}

New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$excel = New-Object -ComObject Excel.Application
$excel.Visible = $false
$excel.DisplayAlerts = $false
try {
  $totalBook = $excel.Workbooks.Open((Get-Workbook '3-10_*.xlsx'),0,$true)
  $thermalBook = $excel.Workbooks.Open((Get-Workbook '3-12_*.xlsx'),0,$true)
  $renewBook = $excel.Workbooks.Open((Get-Workbook '3-13_*.xlsx'),0,$true)
  try {
    $totalSheet = $totalBook.Worksheets.Item(1)
    $thermalSheet = $thermalBook.Worksheets.Item(1)
    $renewSheet = $renewBook.Worksheets.Item(1)
    $provinces = Get-ProvinceList $totalSheet
    $years = @(2016..2023)
    $totalCols = Read-YearColumns $totalSheet 3 2 30 $years
    $thermalCols = Read-YearColumns $thermalSheet 3 2 30 $years
    $windCols = Read-YearColumns $renewSheet 4 9 15 @(2017..2023)
    $solarCols = Read-YearColumns $renewSheet 4 16 22 @(2017..2023)
    if ($totalCols.Count -ne 8 -or $thermalCols.Count -ne 8 -or $windCols.Count -ne 7 -or $solarCols.Count -ne 7) { throw 'One or more expected year columns were not found.' }

    $long = @()
    foreach ($sheetSpec in @(
      @{ Sheet = $totalSheet; Columns = $totalCols; Variable = 'total_generation_100m_kwh'; Years = $years; Source = 'EnergyYearbook2024_Table3_10'; StartRow = 4; EndRow = 34 },
      @{ Sheet = $thermalSheet; Columns = $thermalCols; Variable = 'thermal_generation_100m_kwh'; Years = $years; Source = 'EnergyYearbook2024_Table3_12'; StartRow = 4; EndRow = 34 },
      @{ Sheet = $renewSheet; Columns = $windCols; Variable = 'wind_generation_100m_kwh'; Years = @(2017..2023); Source = 'EnergyYearbook2024_Table3_13'; StartRow = 5; EndRow = 35 },
      @{ Sheet = $renewSheet; Columns = $solarCols; Variable = 'solar_generation_100m_kwh'; Years = @(2017..2023); Source = 'EnergyYearbook2024_Table3_13'; StartRow = 5; EndRow = 35 }
    )) {
      for ($r = $sheetSpec.StartRow; $r -le $sheetSpec.EndRow; $r++) {
        $province = (([string]$sheetSpec.Sheet.Cells.Item($r,1).Text).Trim() -replace '\s','')
        if ($provinces -contains $province) {
          foreach ($year in $sheetSpec.Years) {
            $long += [pscustomobject]@{
              province = $province; year = $year; variable = $sheetSpec.Variable
              value = Convert-CellNumber ([string]$sheetSpec.Sheet.Cells.Item($r,$sheetSpec.Columns[$year]).Text)
              unit = '100m_kwh'; source_table = $sheetSpec.Source
            }
          }
        }
      }
    }
  }
  finally { $totalBook.Close($false); $thermalBook.Close($false); $renewBook.Close($false) }
}
finally {
  $excel.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel); [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}

$longPath = Join-Path $OutputDirectory 'energy_yearbook_2024_generation_2016_2023_long.csv'
$long | Sort-Object variable,province,year | Export-Csv -NoTypeInformation -Encoding UTF8 -Path $longPath
$panel = foreach ($province in $provinces) {
  foreach ($year in 2016..2023) {
    $row = [ordered]@{ province=$province; year=$year }
    foreach ($variable in @('total_generation_100m_kwh','thermal_generation_100m_kwh','wind_generation_100m_kwh','solar_generation_100m_kwh')) {
      $match = $long | Where-Object { $_.province -eq $province -and $_.year -eq $year -and $_.variable -eq $variable } | Select-Object -First 1
      $row[$variable] = if ($null -eq $match) { $null } else { $match.value }
    }
    $row['wind_solar_generation_100m_kwh'] = $null
    $row['thermal_generation_share'] = $null
    if ($null -ne $row['wind_generation_100m_kwh'] -and $null -ne $row['solar_generation_100m_kwh']) { $row['wind_solar_generation_100m_kwh']=[double]$row['wind_generation_100m_kwh']+[double]$row['solar_generation_100m_kwh'] }
    if ($null -ne $row['thermal_generation_100m_kwh'] -and $null -ne $row['total_generation_100m_kwh'] -and $row['total_generation_100m_kwh'] -ne 0) { $row['thermal_generation_share']=[double]$row['thermal_generation_100m_kwh']/$row['total_generation_100m_kwh'] }
    [pscustomobject]$row
  }
}
$panelPath = Join-Path $OutputDirectory 'generation_panel_2016_2023.csv'
$panel | Export-Csv -NoTypeInformation -Encoding UTF8 -Path $panelPath
$quality = $long | Group-Object variable,year | ForEach-Object { [pscustomobject]@{ variable=$_.Group[0].variable; year=$_.Group[0].year; expected_provinces=31; non_missing=@($_.Group | Where-Object {$null -ne $_.value}).Count; missing=31-@($_.Group | Where-Object {$null -ne $_.value}).Count } }
$quality | Sort-Object variable,year | Export-Csv -NoTypeInformation -Encoding UTF8 -Path (Join-Path $OutputDirectory 'generation_panel_2016_2023_quality_check.csv')
Write-Host "Created: $panelPath"
