# Research methodology

## Track A · Pre-release hierarchical Bayesian forecasting

Estimate target distributions from historical comparables using partial pooling by franchise, genre, release scale and calendar context where supported. Evaluate audience-demand measures such as pre-cutoff Google Trends or YouTube observations as candidate predictors. Compare against a historical-comparable baseline and evaluate the incremental value of demand signals on identical temporal splits.

## Track B · Post-release forecasting

At each cutoff, condition on daily grosses available by that time. Compare Bass diffusion with exponential and power-law revenue decay, a seasonal naive benchmark and a time-series candidate such as a state-space model with day-of-week effects. Model the daily trajectory and aggregate compatible posterior predictive draws into cumulative gross. Check how saturation assumptions, weekends and holidays affect forecasts, especially early in a run.

## Targets and evaluation

Use India theatrical gross in INR for opening day, opening weekend and cumulative release days 7, 14, 30 and 60. Use India local dates and start day 1 on the defined theatrical opening date. Record the opening-weekend calendar rule, preview treatment, staggered releases and reporting lags before dataset acceptance.

Use rolling-origin backtesting over releases. At each origin, use only historically available training labels, data revisions and predictors. Freeze pre-release cutoffs relative to scheduled release and post-release cutoffs relative to observed opening. Store each cutoff with timezone and preserve observed-at timestamps. Fit feature transformations and tune models inside the training window.

Report predictive medians and 50%, 80% and 95% intervals, empirical interval coverage and width, a proper probabilistic score such as CRPS, and point error by target, track and cutoff. Record missing outcomes, sample sizes and uncertainty in comparisons. Assess prior sensitivity and convergence for Bayesian fits. Accuracy remains unestablished until temporal validation.
