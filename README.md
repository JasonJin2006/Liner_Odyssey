# Liner Odyssey

Liner Odyssey is a standalone liner-shipping simulation, optimization, and visualization project. It contains a FastAPI backend, a React/Vite/Cesium frontend, domain and simulation models, optimization stubs, AIS/WPI sample data, and tests.

## Quick Start

Install backend dependencies from the repository root:

```powershell
poetry install
```

Install frontend dependencies:

```powershell
pnpm install
```

Run the backend:

```powershell
pnpm backend
```

Run the frontend:

```powershell
pnpm dev
```

Run the main checks:

```powershell
poetry run pytest
pnpm build
```

## Repository Layout

```text
backend/          Python package: API, domain models, simulation, optimization, ML, data loaders.
frontend/         React/Vite/Cesium web app.
data/             Small committed fixtures and generated cache files required by the demo.
tests/            Backend and integration tests for the standalone Liner Odyssey project.
docs/             Planning notes and project documentation.
```

See `docs/PROJECT_STRUCTURE.md` for the dependency boundaries and generated-file policy.

## Data

The repository keeps only small demo fixtures under `data/`:

- `data/raw/ais_sample.csv`
- `data/processed/port_coordinates_wpi.json`

Other files under `data/raw/` and `data/processed/` are treated as generated or external data.

## Useful Commands

```powershell
pnpm import:wpi   # rebuild processed World Port Index coordinates
```

Local runtime output is intentionally ignored: `.optpilot_runs/`, `output/`, `*.log`, Python caches, and Node/Python dependency folders.
