# Taiwan retrospective backtest protocol v1

Use the M1.3 v1 accepted weekly outcomes and its fixed release-date splits. M2 uses training rows only. Score validation releases only in this sprint. The test split stays locked for a separately authorized final evaluation of the frozen selection. The program verifies file hashes, then reads only the train and validation partitions for M3. No test outcomes enter fitting, selection, plots or metrics.

The observation scenarios use the first 2, 3 or 4 weeks of each selected 12-week block. In this protocol, “week 12” means the end of that selected block. The original published-week and release-calendar indices remain available and can differ from the selected-week index. Predictions cover each remaining weekly count and amount, and their sums. These labels exclude any preceding cumulative balance. All observation dates use Taiwan's Monday–Sunday reporting calendar.

For each validation forecast, a training release is eligible only if its complete selected outcome window ends strictly before the validation prefix's last period end. Apply the condition separately for each validation release and cutoff. Preserve the assigned train, validation and test membership. The forecast functions receive only the observed prefix and its preceding admissions balance where needed. Later cumulative totals and observed future ticket prices are excluded. Every admissions forecast is converted to ticket sales using the validation prefix's reported sales divided by its reported admissions. If prefix admissions are zero, mark the forecast unavailable. Keep the comparable sample fixed at all seven validation releases and all three cutoffs for model selection.

## Candidate specifications

- **Historical median remaining ratio.** Estimate the median across eligible training releases of remaining admissions divided by observed prefix admissions. Allocate the forecast total using componentwise median training tail shares, normalized to sum to one. If their sum is zero, use a uniform allocation. Skip a training release for a ratio whose denominator is zero.
- **Geometric decay.** Fit a shared decay rate to the mean of eligible training releases' unit-total weekly admission profiles by least squares. Fit within the decreasing geometric family and scale to the validation prefix total.
- **Weibull.** Fit shared shape and scale to the same training profiles using weekly differences of the Weibull CDF, normalized over the 12-week selected block. Scale to the validation prefix total. The model uses elapsed time from the selected block's start.
- **Classical Bass.** Use \(dN/dt=(p+qN/M)(M-N)\), with \(N(0)\) set to the preceding selected-window cumulative admissions and \(M>N(0)\). Estimate shared innovation and imitation rates using unit-total training profiles. For each training release, solve for its asymptote using only its complete training window and preceding balance. At validation time, solve for the release's asymptote using its prefix admissions and preceding balance only. Convert the cumulative curve to weekly increments. The asymptote is a nuisance parameter under this model and carries no lifetime-sales interpretation.

Normalize shape fits per release so blockbusters do not dominate calibration. Curve fits use bounded numerical optimization with fixed starts. Accept a two-parameter fit only when it converges, is interior to the predeclared search bounds, and its residual Jacobian has a smallest-to-largest singular value ratio above \(10^{-6}\). The Weibull shape and scale bounds are 0.1–8 and 0.25–144 weeks. Bass bounds are 0.0001–2 and 0.000001–4 per week for innovation and imitation. Report boundary and rank failures. Identifiability here is a local numerical diagnostic on the pooled training problem. The prefix alone cannot identify a general release-specific curve.

## Scoring and decisions

Report MAE, RMSE, WAPE and mean signed error (forecast minus actual) by cutoff and for pooled forecasts. Compute WAPE as absolute error sum divided by absolute observed sum. Report per-release weekly metrics and remaining totals, predictions and errors. Score weekly metrics on release-week pairs and remaining metrics on releases. Pooling across cutoffs yields repeated observations of the same releases and labels, so pooled metrics are descriptive.

Choose a single baseline family by lowest pooled MAE on remaining admissions among candidates with complete validation coverage. Break exact ties by the candidate order above. Report revenue and weekly metrics for all families with usable predictions and disclose any reduced coverage. Validation family selection does not constitute an independent test estimate. There is no additional parameter search on validation outcomes.

## Timing limitation and gate

These are retrospective archived outcomes. Period ends provide the simulated ordering. Historical publication times, delays and revision histories for the exact source versions are unknown. Operational cutoff timestamps remain null. A GO permits retrospective fitting under this period-end proxy only. Operational modelling and M4 Bayesian modelling require separate gates.
