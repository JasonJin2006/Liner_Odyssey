# Liner Odyssey as an OptPilot Package

This package adapts the existing Liner Odyssey codebase without modifying or
copying the original application. The environment imports the original route,
vessel, and fuel models through the environment config's `pythonPath`.

## Boundary

| OptPilot role | This package owns |
| --- | --- |
| Environment | Route/vessel selection, market inputs, disruption cases, validation, independent scoring, metrics, and artifacts |
| Candidate | Base speed, schedule buffer, capacity commitment, and disruption recovery speed increment |
| Method | Fixed baseline or evidence-aware bounded candidate generation |
| Study | Environment/method binding, objective, secondary metrics, budget, parallelism, evidence policy, and seed |
| Trial | One candidate evaluated over every configured scenario case |
| Evidence | Aggregated metrics JSON, per-case JSONL, constraints, method calls, candidates, observations, and run summary |

The evaluator never calls `liner_odyssey.optimization.BaseProblem.solve()` and
never accepts an objective reported by a method. It independently recomputes
metrics from a candidate using the original `Route` and `Vessel` domain data.
Raw cost and profit remain available as evidence. Constraint-aware studies use
the stationary `reliability_adjusted_cost` or `reliability_adjusted_profit`
metric, whose fixed shortfall penalty is environment-owned; this prevents the
runner from selecting an unreliable plan merely because its raw cost is low.

## Package layout

```text
environments/service_cycle/
  service_model.py                 independent domain evaluator
  evaluator.py                     OptPilot evaluator protocol wrapper
  environment_balanced_cases.yaml reusable normal/disruption benchmark
  environment_stress_cases.yaml   reusable stress benchmark
environments/leg_speed_plan/
  speed_model.py                   independent full-solution validator
  evaluator.py                     OptPilot evaluator protocol wrapper
  environment.yaml                 ordered per-leg speed contract
  case_ae1.json                    environment-owned solver reference
methods/
  fixed_baseline/                  one-candidate control
  adaptive_parameter_search/       schema-bounded, evidence-aware search
  liner_speed_solver/              original solver and uniform baseline wrappers
studies/
  service_cycle_baseline.yaml
  service_cycle_cost_search.yaml
  service_cycle_stress_profit_search.yaml
  leg_speed_uniform_baseline.yaml
  leg_speed_analytic_solver.yaml
tests/
```

## Run

From the Liner Odyssey repository root, with `optpilot` and the original project
dependencies installed:

```powershell
optpilot package validate optpilot_adapter/liner_odyssey_package --check-imports
optpilot validate optpilot_adapter/liner_odyssey_package/studies/service_cycle_baseline.yaml
optpilot run optpilot_adapter/liner_odyssey_package/studies/service_cycle_baseline.yaml --output-root optpilot_adapter/runs
optpilot run optpilot_adapter/liner_odyssey_package/studies/service_cycle_cost_search.yaml --output-root optpilot_adapter/runs
```

Run adapter boundary tests without launching OptPilot:

```powershell
python -m unittest discover -s optpilot_adapter/liner_odyssey_package/tests -p "test_*.py"
```

## Extending the case

Add a new environment when the accepted decision shape or independent scoring
problem changes, for example vessel deployment or bunkering. Add another YAML
variant when only cases, fidelity, market assumptions, or runtime settings
change. Add a method when candidate-generation logic changes. Keep concrete
objective and budget choices in studies.
