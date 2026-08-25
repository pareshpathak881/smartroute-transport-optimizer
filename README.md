# SmartRoute — College Transport Route & Bus Allocation Optimizer

A fully functional end-to-end optimization project built with Python, PuLP, SQLite, and Streamlit.

## Features

- **Transport Allocation Optimization**: Assigns student stops to buses using PuLP/CBC solver
- **Route Estimation**: Nearest-neighbor heuristic with Haversine distance
- **Current vs Optimized Comparison**: Compare baseline and optimized plans
- **Scenario Analysis**: What-if analysis for bus breakdowns, demand changes, etc.
- **SQLite Persistence**: All runs and assignments stored for reproducibility
- **Interactive Dashboard**: Horizontal nav, KPIs, charts, exports

## Quick Start

```bash
pip install -r requirements.txt
streamlit run streamlit_app/app.py
```

## Project Structure

```
SmartRoute/
├── data/raw/          # Sample CSVs
├── src/               # Backend modules
├── streamlit_app/     # Dashboard
├── tests/             # Pytest tests
├── output/            # Reports and exports
├── requirements.txt
└── README.md
```

## Backend Modules

- `models.py` — Data classes
- `data_loader.py` — CSV and sample data
- `optimizer.py` — PuLP allocation model
- `constraints.py` — Constraint definitions and post-solution validation
- `cost_calculator.py` — Cost computations
- `route_estimator.py` — Nearest-neighbor route heuristic
- `scenario.py` — Scenario management
- `database.py` — SQLite persistence
- `utils.py` — Haversine, validation, helpers

## Development Approach

1. Backend optimizer first (PuLP model + route estimator)
2. SQLite persistence and scenarios
3. Streamlit dashboard on top of working backend
