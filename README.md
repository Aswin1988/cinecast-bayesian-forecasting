# CineCast forecasting feasibility study

CineCast studied whether theatrical box-office forecasts could be built and validated with rights-cleared historical data. The original India objective motivated a narrower Taiwan retrospective study of published weekly admissions and ticket sales. The two-day sprint is closed.

The local Taiwan dataset has 34 releases and 408 published weekly observations. Pooled adaptive shrinkage showed promise on reused validation. Classical Bass diffusion and the Bayesian experiment failed their diagnostic gates. The seven-film test set remains locked, and operational forecasting is closed.

Start with the [final research report](docs/FINAL_RESEARCH_REPORT.md) for the results and limitations. The repository preserves the implementations, tests and frozen protocols. Raw data, processed observations, model draws and generated forecast artifacts stay in ignored local directories. Reproducing the scientific outputs requires the preserved local archive snapshots.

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
