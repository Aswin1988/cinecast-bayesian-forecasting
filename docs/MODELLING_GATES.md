# Milestone gates

The feasibility sprint is closed. The [final research report](FINAL_RESEARCH_REPORT.md) records the evidence and limits for each decision.

| Gate | Final decision |
|---|---|
| Engineering feasibility | GO |
| Historical data feasibility | GO for Taiwan published weekly outcomes, with documented limits |
| Adaptive statistical forecasting | Promising exploratory results on reused validation |
| Classical Bass diffusion | NO-GO |
| Bayesian forecasting feasibility | NO-GO |
| Final locked-test evaluation | NO-GO |
| Operational forecasting | NO-GO |

M0 and the M1.1 India feasibility review are complete. Historical India gross acquisition remains closed. The [source registry](../configs/source_registry.yaml) records source permissions separately from coverage.

The Taiwan M1.2 archive pilot passed for 60 reported weekly outcomes across five releases. The sample starts with the first published week for each release. Opening-week labels remain outside the accepted scope. See the [archive audit](DATA_FEASIBILITY_REPORT.md#final-taiwan-archive-audit).

Taiwan M1.3 accepted the local v1 published-week outcomes dataset with 34 releases and 408 observations. The 30-release feasibility threshold passed and the 50-release target was unmet. Historical feature availability and revision timing remain unverified. See the [M1.3 report](TAIWAN_M13.md).

Taiwan M2 exploratory analysis is GO. A separate retrospective fitting gate passed under strict report-period-end ordering. This decision permits offline baseline comparison with archived versions. Operational forecasting remains NO-GO because exact historical publication and revision timestamps are unknown. See the [frozen backtest protocol](TAIWAN_BACKTEST_PROTOCOL.md).

Taiwan M3 baseline validation completed under the retrospective protocol. Geometric decay won the frozen rule on remaining admissions MAE across 21 release-cutoff cases. Its pooled remaining-admissions WAPE was 173.5%, with positive signed bias. Classical Bass produced no scored forecasts.

The Git-ignored reports and forecasts are under `reports/taiwan_m2_m3/v1/`. To reproduce them with the same local inputs, run `uv run --no-sync python -m cinecast.taiwan_backtest explore --output reports/taiwan_m2_m3/recheck`, then repeat the command with `validate` in place of `explore`. Use a fresh output directory.

Taiwan M3.1 passed the adaptive-decay screen on reused validation. Shrinkage reduced pooled remaining-admissions MAE from 39,540 to 9,333 and retained improvement after excluding the two largest original error contributors. It improved five of seven films, with weaker results in the lowest revenue band. See the [diagnostic specification](TAIWAN_BASELINE_DIAGNOSTIC.md) and local report under `reports/taiwan_m3_1/v1/`.

Taiwan M4 Bayesian feasibility is **NO-GO** and final locked-test evaluation is **NO-GO**. All four Negative Binomial decay folds had divergent transitions after their single diagnostic retry. No Bayesian posterior qualified for predictive scoring. Pooled shrinkage stays preferred. The calibration benchmark uses training-only residual trajectories. The test outcomes remain locked. See the [frozen M4 protocol](TAIWAN_BAYESIAN_PROTOCOL.md) and the local diagnostics and validation comparison under `reports/taiwan_m4/v1/`.

The Windows run required redirecting PyTensor's compiled cache to a Git-ignored workspace directory. An ArviZ variable-selection interface error interrupted the first corrected launch after sampling its first fold. The implementation now passes a list of parameter names and the diagnostic integration was checked with synthetic chains before the same-seed restart. These recovery steps did not change the model, priors, budgets, or advancement rule.

For a separately authorized reproduction from PowerShell, set `PYTENSOR_FLAGS` to `base_compiledir=<absolute ignored workspace directory using forward slashes>` and set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, and `NUMBA_NUM_THREADS` to `1`. Run `uv run --no-sync python -m cinecast.taiwan_m4 fit --output reports/taiwan_m4/recheck`, then run the same command with `validate` in place of `fit`. Use a fresh output directory. Closure leaves acquisition, fitting, final test access and operational forecasting closed.
