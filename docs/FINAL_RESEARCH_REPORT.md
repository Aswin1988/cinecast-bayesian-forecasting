# CineCast forecasting feasibility study

The two-day research sprint is closed. CineCast established an engineering workflow and a usable historical dataset for a narrow retrospective Taiwan study. Adaptive decay showed promise on reused validation. Classical Bass diffusion and the Bayesian experiment failed their respective diagnostic gates. The seven-release test set remains locked, and operational forecasting remains closed.

| Gate | Closure decision | Scope |
|---|---|---|
| Engineering feasibility | GO | Local, reproducible data preparation and evaluation |
| Historical data feasibility | GO with limitations | Taiwan published weekly ticket sales and admissions |
| Adaptive statistical forecasting | Promising exploratory results | Pooled shrinkage preferred on reused validation |
| Classical Bass diffusion | NO-GO | Imitation rate at the search boundary in every fit |
| Bayesian forecasting feasibility | NO-GO | All four training folds still diverged after their diagnostic retry |
| Final locked-test evaluation | NO-GO | Seven releases remain locked and unused |
| Operational forecasting | NO-GO | Historical publication times and revisions remain unverified |

## Research objective

The [original charter](PROJECT_CHARTER.md) proposed reproducible probabilistic forecasts for theatrical box office, with Avengers: Doomsday in India as the initial case study. It specified opening-day, opening-weekend and cumulative day-7, day-14, day-30 and day-60 gross in INR. The India review did not establish a free, reusable historical outcome source with the required geography, granularity and retention permissions. The Taiwan pilot tested a narrower question about published weekly outcomes. This sprint produced no India gross forecast, opening-week estimate or lifetime-sales estimate. [Acquisition and feasibility review](DATA_FEASIBILITY_REPORT.md)

## Acquisition, licensing and provenance

The first Taiwan pilot and the retry both recovered zero weekly rows from official endpoints. Direct historical attachments returned HTTP 403, and the API documentation returned HTTP 500. The `since2016` aggregate supplied a single response-wide period and was excluded from the weekly panel.

The archive audit retrieved 98 government CSVs and 44 XLSX files from Phate334, with 140 usable reporting weeks from October 2017 to June 2020. Original-source indexes traced reports to the Taiwan Ministry of Culture and Taiwan Film Institute. The emmaliaocode mirror extended cumulative coverage to December 2022 and corroborated 9,112 overlapping cumulative pairs. Its cumulative-only rows could not provide reported weekly outcomes. The NCHC catalogue provided metadata and no downloadable resource. The five-film archive pilot recovered 60 published weekly observations with 55 of 55 adjacent comparisons reconciled. [Archive audit](DATA_FEASIBILITY_REPORT.md#final-taiwan-archive-audit)

The Ministry lists dataset 94224 under Taiwan's Open Government Data License 1.0, which permits reuse with attribution. The dataset permissions apply separately from any repository code license. Local manifests retain source and mirror URLs, capture times, Git blob hashes and SHA-256 checksums. The archive bytes were verified against Git blobs. Original-server byte equality and the reported amounts' tax basis remain unverified. [Government dataset 94224](https://data.gov.tw/en/datasets/94224) · [Government licence](https://data.gov.tw/en/license)

## Historical dataset construction

M1.3 used already downloaded files. Release identity used normalized local title and Taiwan release date. It preserved separately dated re-releases and used U.S. production tags as a Hollywood proxy. Eligibility required the earliest usable block of 12 consecutive Monday–Sunday reports with nonnegative values and reconciling cumulative changes. The result was 34 releases from 2017–2020 and 408 observations, clearing the minimum of 30 and falling short of the target of 50. There were 374 reconciled adjacent comparisons and zero missing periods in the accepted blocks.

The wider archive had 708 mismatched adjacent comparisons. The builder quarantined 712 distinct release-period keys across all checks and performed no imputation or silent repair. Sixteen accepted blocks began after their first archived report. The builder preserves the selected-block preceding balance separately from weekly outcomes and leaves one unreliable first-archived balance null. Selected-window, published-week and release-week indices carry different meanings. The cohort contains 20 training, seven validation and seven test releases, partitioned chronologically. [Dataset construction and quality](TAIWAN_M13.md)

## Exploratory findings and frozen M3 results

M2 used only the 20 training releases and their 240 rows. Half the training releases peaked for admissions in their first selected week, and the median adjacent admissions change was −32.7%. Admissions in selected weeks 9–12 accounted for a median 11.5% of selected-window admissions. Eleven training blocks start after the first archived week. Peaks and tails describe these selected windows. Ticket sales per admission varied over the window, which limits revenue forecasts based on a fixed prefix value.

M3 froze its training eligibility, candidate models and selection rule before fitting. It scored seven validation releases at two, three and four observed weeks, giving 21 cases. Eligible training outcomes had to finish strictly before each validation prefix period end. Forecasts covered the remainder of the selected 12-week block. Future realized ticket values and cumulative totals were excluded from predictors. [Frozen M3 protocol](TAIWAN_BACKTEST_PROTOCOL.md)

| M3 candidate | Remaining admissions MAE | Admissions WAPE | Signed admissions bias | Revenue WAPE |
|---|---:|---:|---:|---:|
| Historical median remaining ratio | 41,203 | 180.7% | +34,573 | 202.1% |
| Geometric decay | 39,540 | 173.5% | +32,821 | 193.8% |
| Weibull | 49,691 | 218.0% | +43,257 | 245.1% |
| Classical Bass | Unscored | — | — | — |

Geometric decay won the frozen remaining-admissions MAE rule and substantially overpredicted demand. The Weibull fits passed the numerical checks. All four Bass fits hit the imitation-rate lower bound despite using the preceding cumulative balance as their initial condition. Bass produced no scored forecasts.

## M3.1 adaptive-decay diagnostic

The second round reused the seven validation releases after the frozen M3 results were known. It reproduced the original forecasts and found that geometric decay overpredicted the first unseen week in 20 of 21 cases. Last-week anchoring reduced remaining admissions MAE to 17,590 at the same pooled decay rate. Pooled shrinkage combined the training-derived rate with decay estimated from each film's observed prefix and reduced error further. [Diagnostic specification](TAIWAN_BASELINE_DIAGNOSTIC.md)

| M3.1 candidate | Remaining admissions MAE | Admissions WAPE | Signed admissions bias | Revenue WAPE |
|---|---:|---:|---:|---:|
| Last-week persistence | 97,031 | 425.7% | +91,159 | 485.9% |
| Frozen geometric decay | 39,540 | 173.5% | +32,821 | 193.8% |
| Film-specific adaptive geometric | 13,574 | 59.5% | −10,225 | 52.5% |
| Pooled shrinkage | 9,333 | 40.9% | −3,185 | 33.6% |
| Nearest-neighbour curves | 17,780 | 78.0% | +6,085 | 85.5% |

The two largest contributors accounted for 66.5% of the original admissions absolute error. After excluding both, shrinkage improved MAE from 18,562 to 8,892. It improved all three cutoffs and five of seven films, with worse results in the lowest revenue band. This was a promising exploratory result with no independent test estimate.

## M4 Bayesian failure and interval evidence

The single frozen PyMC experiment used hierarchical geometric decay, a Negative Binomial count likelihood, last-observed-week anchoring, and prefix-based partial pooling. Four sequential chains ran for each eligible training fold. Initial sampling used 350 draws and 450 tuning steps per chain. Each fold used its one permitted retry at 700 draws and 900 tuning steps. Prior predictive simulations passed their checks, but the retries still produced 5, 9, 2 and 4 divergent transitions. Maximum R-hat was 1.0057, and minimum bulk and tail ESS were 1,467 and 1,095. Sampling took 174.5 seconds in the completed run, with a peak Windows working set of about 344 MiB. [Frozen M4 protocol](TAIWAN_BAYESIAN_PROTOCOL.md)

No Bayesian fold met the zero-divergence gate. The run withheld posterior predictive checks, draws and forecasts for all 21 cases. It did not establish reliable separation between between-film decline variation and within-film count dispersion. No Bayesian accuracy comparison qualified for scoring, so pooled shrinkage remains preferred.

The training-only shrinkage benchmark used leave-one-release-out residual trajectories. Its nominal 80% remaining-admissions intervals covered 18 of 21 reused cases, with mean width of 546,955 admissions and a weighted interval score of 43,752. The intervals were wide, and the small empirical ensemble limits tail resolution. Revenue distributions use the observed prefix's value per admission and carry no estimate of future price uncertainty.

## Limits and future research

- Source coverage, U.S. tagging, eligible years and the requirement for a sustained 12-week run limit the cohort. Late-start blocks can omit early peaks. Genres and reissue status were not independently established. The Taiwan sales basis and India gross targets are distinct.
- Historical publication timestamps and revision histories remain unknown. Period-end ordering provides a retrospective split and embargo. It does not establish when the exact archived observations became usable. M3.1 and M4 reuse the validation releases, and cases share films and overlapping labels.
- For any separately authorized follow-up, prioritize rights-cleared, timestamped historical snapshots and a more representative cohort. If enough independent releases and version evidence become available, freeze one calibrated shrinkage candidate and its evaluation rule before seeking test authorization. A Bayesian revisit would require a separately justified parameterization and prior design. The sprint remains closed.

## Reproducibility and repository boundary

The builders, model implementations, frozen protocols and tests are preserved. Use the [locked environment and checks](../README.md#local-setup). The local manifests and scientific outputs are Git-ignored. A clean checkout contains the implementations and reports' aggregate findings. Recreating the exact scientific artifacts also requires the preserved, permitted local input files.

| Local path | Preserved evidence |
|---|---|
| `data/raw/taiwan_m12_archives/` | Archived government-derived files, correspondence to original URLs, hashes and pilot outputs |
| `data/processed/taiwan_m13/v1/` | Accepted Parquet, cohort decisions, quality report and provenance |
| `reports/taiwan_m2_m3/v1/` | Training analysis, frozen eligibility, diagnostic records and original validation predictions |
| `reports/taiwan_m3_1/v1/` | Adaptive predictions, audit and subgroup comparisons |
| `reports/taiwan_m4/v1/` | Frozen run manifest, rejected-fit diagnostics, validation comparison and shrinkage predictive ensemble |

The closed gates apply to reopening acquisition, fitting further models, scoring the locked test, and operational use. [Final gate record](MODELLING_GATES.md)
