$ErrorActionPreference = "Stop"

$caseRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$linerRoot = Split-Path -Parent $caseRoot
$python = Join-Path $linerRoot ".venv\Scripts\python.exe"
$study = Join-Path $caseRoot "studies\liner_shipping_scenario_grid.yaml"
$runs = Join-Path $linerRoot ".optpilot_runs"

if (!(Test-Path $python)) {
  throw "Could not find Liner Odyssey Python at $python"
}

Push-Location $caseRoot
try {
  & $python -m optpilot package validate .
  & $python -m optpilot validate $study
  & $python -m optpilot run $study --output-root $runs
} finally {
  Pop-Location
}
