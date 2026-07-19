param(
  [string]$InputDirectory = "$PSScriptRoot\..\tmp\power2021",
  [string]$OutputDirectory = "$PSScriptRoot\..\data\processed"
)

$ErrorActionPreference = 'Stop'

# ASCII-only script so it also runs under Windows PowerShell 5.1.  The table
# number identifies each Chinese filename without depending on script encoding.
$tables = @(
  @{ Pattern = '2-11*.xls'; Variable = 'total_generation_100m_kwh'; Unit = '100m_kwh' },
  @{ Pattern = '2-15*.xls'; Variable = 'thermal_generation_100m_kwh'; Unit = '100m_kwh' },
  @{ Pattern = '2-17*.xls'; Variable = 'wind_generation_100m_kwh'; Unit = '100m_kwh' },
  @{ Pattern = '2-19*.xls'; Variable = 'solar_generation_100m_kwh'; Unit = '100m_kwh' },
  @{ Pattern = '2-59*.xls'; Variable = 'thermal_utilization_hours'; Unit = 'hours' },
  @{ Pattern = '2-72*.xls'; Variable = 'raw_coal_power_10k_ton'; Unit = '10k_ton' },
  @{ Pattern = '2-77*.xls'; Variable = 'thermal_unit_retirement'; Unit = 'see_source_table' },
  @{ Pattern = '3-1 *.xls'; Variable = 'social_electricity_use_100m_kwh'; Unit = '100m_kwh' },
  @{ Pattern = '3-24*.xls'; Variable = 'transmission_route_length'; Unit = 'see_source_table' },
  @{ Pattern = '4-22*.xls'; Variable = 'grid_investment'; Unit = 'see_source_table' }
)

$nullTokens = @('', '-', '---', 'NA', 'N/A')
$script:MasterProvinces = @()

function Convert-CellNumber([string]$Value) {
  $clean = ($Value -replace '[,\s]', '').Trim()
  if ($nullTokens -contains $clean) { return $null }
  $number = 0.0
  if ([double]::TryParse($clean, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$number)) { return $number }
  if ([double]::TryParse($clean, [ref]$number)) { return $number }
  return $null
}

function Get-SourceFile([string]$Pattern) {
  $files = @(Get-ChildItem -LiteralPath $InputDirectory -Filter $Pattern -File)
  if ($files.Count -ne 1) { throw "Expected one file matching $Pattern; found $($files.Count)" }
  return $files[0].FullName
}

function Get-YearbookTable($Excel, [hashtable]$Spec) {
  $path = Get-SourceFile $Spec.Pattern
  $book = $Excel.Workbooks.Open($path, 0, $true)
  try {
    $sheet = $book.Worksheets.Item(1)
    $range = $sheet.UsedRange
    $rows = $range.Rows.Count
    $cols = $range.Columns.Count
    $yearColumns = @{}
    for ($r = 1; $r -le $rows; $r++) {
      for ($c = 1; $c -le $cols; $c++) {
        $text = ([string]$sheet.Cells.Item($r, $c).Text).Trim()
        if ($text -match '^20(16|17|18|19|20)') { $yearColumns[[int]($text.Substring(0,4))] = $c }
      }
    }
    if ($yearColumns.Count -lt 5) { throw "Cannot find all year columns in $([IO.Path]::GetFileName($path))" }

    $candidateRows = @()
    for ($r = 1; $r -le $rows; $r++) {
      $name = (([string]$sheet.Cells.Item($r, 1).Text).Trim() -replace '\s','')
      $hasData = 0
      foreach ($year in 2016..2020) {
        if ($null -ne (Convert-CellNumber ([string]$sheet.Cells.Item($r, $yearColumns[$year]).Text))) { $hasData++ }
      }
      if ($name.Length -gt 0 -and $hasData -ge 3) { $candidateRows += [pscustomobject]@{ Row = $r; Name = $name } }
    }

    if ($script:MasterProvinces.Count -eq 0) {
      # The first numerical row is the national total.  The next 31 rows in
      # this standard yearbook table are the provincial observations.
      $script:MasterProvinces = @($candidateRows | Select-Object -Skip 1 -First 31 | ForEach-Object { $_.Name })
      if ($script:MasterProvinces.Count -ne 31) { throw 'Could not establish 31 provincial observations from the total-generation table.' }
    }

    $result = @()
    foreach ($record in $candidateRows) {
      if ($script:MasterProvinces -contains $record.Name) {
        foreach ($year in 2016..2020) {
          $result += [pscustomobject]@{
            province = $record.Name
            year = $year
            variable = $Spec.Variable
            value = Convert-CellNumber ([string]$sheet.Cells.Item($record.Row, $yearColumns[$year]).Text)
            unit = $Spec.Unit
            source_table = [IO.Path]::GetFileNameWithoutExtension($path)
          }
        }
      }
    }
    return $result
  }
  finally { $book.Close($false) }
}

New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$excel = New-Object -ComObject Excel.Application
$excel.Visible = $false
$excel.DisplayAlerts = $false
try {
  $long = foreach ($spec in $tables) { Get-YearbookTable $excel $spec }
}
finally {
  $excel.Quit()
  [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel)
  [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}

$longPath = Join-Path $OutputDirectory 'power_yearbook_2021_2016_2020_long.csv'
$long | Sort-Object variable, province, year | Export-Csv -NoTypeInformation -Encoding UTF8 -Path $longPath

$panel = foreach ($province in $script:MasterProvinces) {
  foreach ($year in 2016..2020) {
    $row = [ordered]@{ province = $province; year = $year }
    foreach ($spec in $tables) {
      $match = $long | Where-Object { $_.province -eq $province -and $_.year -eq $year -and $_.variable -eq $spec.Variable } | Select-Object -First 1
      $row[$spec.Variable] = if ($null -eq $match) { $null } else { $match.value }
    }
    if ($null -ne $row['wind_generation_100m_kwh'] -and $null -ne $row['solar_generation_100m_kwh']) {
      $row['wind_solar_generation_100m_kwh'] = [double]$row['wind_generation_100m_kwh'] + [double]$row['solar_generation_100m_kwh']
    }
    if ($null -ne $row['thermal_generation_100m_kwh'] -and $null -ne $row['total_generation_100m_kwh'] -and $row['total_generation_100m_kwh'] -ne 0) {
      $row['thermal_generation_share'] = [double]$row['thermal_generation_100m_kwh'] / [double]$row['total_generation_100m_kwh']
    }
    [pscustomobject]$row
  }
}

$panelPath = Join-Path $OutputDirectory 'power_panel_2016_2020.csv'
$panel | Export-Csv -NoTypeInformation -Encoding UTF8 -Path $panelPath

$quality = foreach ($spec in $tables) {
  $subset = $long | Where-Object { $_.variable -eq $spec.Variable }
  foreach ($year in 2016..2020) {
    $count = @($subset | Where-Object { $_.year -eq $year -and $null -ne $_.value }).Count
    [pscustomobject]@{ variable = $spec.Variable; year = $year; expected_provinces = 31; non_missing = $count; missing = 31-$count; unit = $spec.Unit }
  }
}
$qualityPath = Join-Path $OutputDirectory 'power_panel_2016_2020_quality_check.csv'
$quality | Export-Csv -NoTypeInformation -Encoding UTF8 -Path $qualityPath

Write-Host "Created: $panelPath"
Write-Host "Created: $longPath"
Write-Host "Created: $qualityPath"
