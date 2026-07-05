# Liner Odyssey OptPilot Case

This folder adapts the Liner Odyssey shipping world model as a minimal OptPilot package.

The OptPilot boundary is:

- Environment: loads the Liner Odyssey built-in shipping world, evaluates one optimization problem, optionally runs one ML predictor, and returns normalized metrics.
- Method: proposes candidate scenario parameters.
- Study: binds the environment and method into a small smoke run.

The case intentionally uses the existing Liner Odyssey Python environment because the evaluator imports the shipping project's optimization and ML modules.

## Layout

```text
Liner_Odyssey/
  optpilot_case/
  environments/liner_shipping_analysis/
    environment.yaml
    evaluator.py
  methods/liner_scenario_grid/
    method.yaml
    method.py
  studies/
    liner_shipping_scenario_grid.yaml
    run_smoke.ps1
  .optpilot_runs/
```

## Run

From this folder:

```powershell
.\run_smoke.ps1
```

Or manually:

```powershell
$project = Split-Path -Parent (Get-Location)
$py = Join-Path $project ".venv\Scripts\python.exe"
& $py -m optpilot package validate .
& $py -m optpilot validate .\studies\liner_shipping_scenario_grid.yaml
& $py -m optpilot run .\studies\liner_shipping_scenario_grid.yaml --output-root ..\.optpilot_runs
```

## Candidate Parameters

Each OptPilot candidate is a scenario:

- `problem`: one registered Liner Odyssey optimization problem, or `none` for ML-only trials.
- `predictor`: one ML predictor, or `none` for optimization-only trials.
- `fuel_price_per_ton`
- `carbon_price`
- `demand_growth_pct`
- `congestion_multiplier`
- `reliability_target`

The default study runs 17 OptPilot trials:

- 10 optimization-only trials, one for each registered Liner Odyssey optimization problem.
- 7 ML-only trials, one for each registered Liner Odyssey predictor.

For optimization trials, the evaluator computes a `score` metric by comparing the candidate objective against a per-problem default-scenario baseline. For ML-only trials, the score is based on prediction confidence. Detailed raw objectives, predictions, lineage, and world-model evidence are still saved as JSON output files.

## Why This Matches OptPilot

OptPilot is not replacing the solver. It orchestrates the loop:

1. A method proposes scenario parameters.
2. The environment adapts those parameters to the Liner Odyssey world model.
3. Existing optimization/ML code runs.
4. OptPilot records metrics, candidate evidence, output JSON, and the best scenario.
