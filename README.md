# CineCast Bayesian Forecasting

CineCast is a research project for reproducible probabilistic forecasts of theatrical box office. The first case study is Avengers: Doomsday in India. M0 establishes the repository and validation tooling.

## Local setup

Use uv with CPython 3.12. If the shared Windows cache is inaccessible, set these variables in the current PowerShell session:

```powershell
$env:UV_CACHE_DIR = Join-Path $PWD .uv-cache
$env:UV_PYTHON_INSTALL_DIR = Join-Path $PWD .uv-python
```

```text
uv sync --locked --all-extras
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync pytest
```

See the [charter](docs/PROJECT_CHARTER.md), [methodology](docs/RESEARCH_METHODOLOGY.md), and [governance](docs/DATA_GOVERNANCE.md). The MIT license covers original project code only. Third-party data retain their own terms.
