# Project Structure

This repository is focused on the standalone `liner_odyssey` shipping simulation project.

## Standalone Liner Odyssey

- `backend/liner_odyssey/api`: FastAPI app and HTTP endpoints.
- `backend/liner_odyssey/config`: Settings and data-path resolution.
- `backend/liner_odyssey/data`: Built-in datasets, sample AIS loading, and importers.
- `backend/liner_odyssey/domain`: Core shipping-domain models.
- `backend/liner_odyssey/simulation`: SimPy engine, events, processes, and metrics.
- `backend/liner_odyssey/optimization`: Optimization registry and problem implementations.
- `backend/liner_odyssey/ml`: Predictor registry and model stubs.
- `frontend`: React/Vite/Cesium user interface.
- `tests`: Test suite for the standalone project.

Common entry points:

- Backend app: `backend/liner_odyssey/api/app.py`
- Frontend shell: `frontend/src/App.tsx`
- API client: `frontend/src/api/client.ts`
- Data-path policy: `backend/liner_odyssey/config/data_paths.py`
- Sample data loader: `backend/liner_odyssey/data/loader.py`

## Generated And Local-Only Content

These paths are local runtime output and should not be committed:

- `.optpilot_runs/`
- `output/`
- `*.log`
- `.pytest_cache/`
- `.ruff_cache/`
- `.mypy_cache/`
- `__pycache__/`
- `.venv/`
- `node_modules/`
- `dist/`
- `.vite/`

The repository keeps a small set of demo data under `data/`:

- `data/raw/ais_sample.csv`
- `data/processed/port_coordinates_wpi.json`

Everything else under `data/raw/` and `data/processed/` is treated as generated or external data.

## Dependency Boundaries

- `backend/liner_odyssey` may depend on normal runtime dependencies declared in `pyproject.toml`.
- `frontend` should interact with the backend through API clients and typed frontend models.
- `tests` may import backend modules directly.
- Generated outputs should live in ignored directories such as `.optpilot_runs/` or `output/`.
