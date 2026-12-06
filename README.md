# CineCast forecasting feasibility study

CineCast is a closed research feasibility study of theatrical box-office forecasting. It preserves a data-validation pipeline, chronological backtesting, statistical baselines and a bounded PyMC experiment. An initial India feasibility review led to a retrospective Taiwan study of published weekly admissions and ticket sales.

The local Taiwan dataset has 34 releases and 408 published weekly observations. Pooled adaptive shrinkage showed promise on reused validation. Classical Bass diffusion and the Bayesian experiment failed their diagnostic gates. The seven-film test set remains locked, and operational forecasting is closed.

## Forecasting comparison

The unit of evaluation is remaining demand through the end of each selected 12-week reporting block. Scores pool 21 scenarios from seven validation releases and three prefix lengths. Positive signed bias indicates overprediction.

| Experiment | Baseline | Admissions MAE | Admissions WAPE | Signed admissions bias | Revenue WAPE |
|---|---|---:|---:|---:|---:|
| Frozen M3 | Median remaining ratio | 41,203 | 180.7% | +34,573 | 202.1% |
| Frozen M3 | Geometric decay, selected winner | 39,540 | 173.5% | +32,821 | 193.8% |
| Frozen M3 | Weibull | 49,691 | 218.0% | +43,257 | 245.1% |
| Frozen M3 | Classical Bass | Unscored | — | — | — |
| Exploratory M3.1 | Last-week persistence | 97,031 | 425.7% | +91,159 | 485.9% |
| Exploratory M3.1 | Film-specific adaptive decay | 13,574 | 59.5% | −10,225 | 52.5% |
| Exploratory M3.1 | Pooled shrinkage | 9,333 | 40.9% | −3,185 | 33.6% |
| Exploratory M3.1 | Nearest-neighbour curves | 17,780 | 78.0% | +6,085 | 85.5% |
| Bounded M4 | Hierarchical Negative Binomial decay | Unscored | — | — | — |

M3.1 reused the validation set after the M3 results were known. Its lower errors are exploratory and the seven test releases remain locked. The same releases recur across cutoffs, and historical publication times and revisions remain unknown. Classical Bass hit its parameter boundary and all Bayesian folds failed the divergence gate. [Final research report](docs/FINAL_RESEARCH_REPORT.md)

## Run the synthetic demo

With uv and CPython 3.12, run:

```text
uv sync --locked
uv run --no-sync python examples/synthetic_demo.py
```

The [fixture](examples/synthetic_admissions.csv) contains three invented weeks in fictional currency units. The demo calls the geometric baseline at a fixed illustrative decay rate and prints projections for weeks 4–12. It reads only that fixture, uses no credentials or private data, and performs no fitting. The synthetic projections illustrate the interface. Historical results require the preserved private archive snapshots. Raw observations, forecasts and model artifacts stay in ignored local directories.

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

See the [charter](docs/PROJECT_CHARTER.md), [methodology](docs/RESEARCH_METHODOLOGY.md), and [governance](docs/DATA_GOVERNANCE.md). The [MIT license](LICENSE) covers original project work. [Third-party notices](THIRD_PARTY_NOTICES.md) cover data attribution and separate terms.
