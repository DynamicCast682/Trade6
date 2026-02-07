# Repository Guidelines

## Project Structure & Module Organization
- `src/` contains the core application code (brokers, market data, algorithms, database, and feeds).
- `tests/` contains unit, integration, and plotting/backtest tests organized by feature area.
- `data/` and `tests/data/` store local datasets and test fixtures (CSV candles, etc.).
- Configuration is loaded from `.env` at the repo root and wired in `src/configuration.py`.

## Build, Test, and Development Commands
- `python src/main.py`: Run the main entrypoint (currently a minimal async stub).
- `pytest`: Run the full test suite (pytest is configured in `pyproject.toml`).
- `pytest tests/broker/tinkoff -v`: Run a focused test subset while iterating.

## Coding Style & Naming Conventions
- Python code uses 4-space indentation and PEP 8–style naming.
- Modules and functions use `snake_case` (e.g., `market_data`, `get_tinkoff_client`).
- Classes use `CamelCase` (e.g., `TinkoffBroker`, `DirectionalIndexMTF`).
- No formatter/linter is currently configured; follow the existing style in `src/`.

## Testing Guidelines
- Test discovery follows pytest defaults overridden in `pyproject.toml`:
  - Files: `test_*.py`
  - Functions: `test_*`
  - Root: `tests/`
- Prefer small, focused tests and place new tests alongside similar files.
- Use `pytest -v -s` when debugging output is needed (matches project defaults).

## Commit & Pull Request Guidelines
- Git history shows short, informal messages (e.g., “refresh”, “big bug fix 1”).
  - Keep commits concise and descriptive; include scope when helpful.
- PRs should include:
  - A brief summary of changes and motivation.
  - Test results (commands run, or note if not run).
  - Any config or data file changes that affect local runs.

## Security & Configuration Notes
- Secrets (like `TINKOFF_TOKEN`) are loaded from `.env`; do not hardcode credentials.
- If a change requires new environment variables, document them in the PR.
