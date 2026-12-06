# Taiwan M1.3 selection and temporal design

## Cohort rules

Use Phate334's indexed government CSV and XLSX reports as the source of weekly amounts and admissions. Use emmaliaocode's overlapping cumulative rows to check identity, period start and totals. Rows found only in the cumulative mirror cannot supply reported weekly values. Match normalized local title and exact Taiwan release date. Different dates produce different release keys, including separately dated re-releases. Keep source names and dates without merging similar titles. Use consistent US production-country tags as the available Hollywood proxy. Genre and original-vs-reissue status are unknown unless supplied by the local source. Retain period-specific release keys without inferring reissue status.

Require 12 consecutive Monday–Sunday reports with valid nonnegative measures and reconciling cumulative changes. Exclude the later row of any unresolved adjacent mismatch and all records with conflicting duplicate keys or conflicting archive totals. Select the earliest usable block per release. Do not bridge gaps. Preserve the implied balance at the first archived period when its values are valid and the balance before the selected first period. Report whether each balance was independently observed in an adjacent archived row. A block beginning after the first source row retains the original archive position and release-calendar position.

Select up to 50 eligible releases. Stratify by Taiwan release year and first selected week's reported sales band (under 1 million, 1 million to under 10 million, 10 million or more, in source currency units). Use deterministic round-robin across populated strata and release date then stable release ID within each stratum. The 30-release minimum applies to eligible 12-week releases. Use every eligible release when the eligible count is below 50. The fixed-window requirement can favor sustained theatrical runs and the sources do not provide verified genre.

## Time and feature contract

Assign approximately 60% / 20% / 20% of releases to train / validation / test by Taiwan release date. Keep tied release dates in one split. Each release stays entirely within its split. Before any future walk-forward fitting, restrict training labels to those whose availability precedes the next evaluation cutoff. Apply the same restriction when using validation labels for test-time selection.

Keep a one-based published-week index from the first archived report, a one-based selected-window index, and a separate one-based release-week index (calendar week containing the release is 1). Use the selected window's first two, three and four consecutive admitted weeks as logical cutoff scenarios. Period end is the observation boundary. Exact publication timestamps and historical revision versions are unknown. A logical scenario is not an operational as-of forecast. Leave operational cutoff timestamps null and keep modelling closed until historical availability is established.

Construct cutoff features only from the prefix through the observed week. Keep labels in a separate table and use the sum of reported ticket sales and admissions for the remaining weeks of the selected 12-week block. Never join future outcome rows or full-window cumulative totals into predictors. The post-cutoff label also requires an availability audit before temporal model evaluation.

## v1 acceptance

**GO for retrospective published-week outcomes. NO-GO for modelling.** All 34 eligible releases were selected, giving 408 observations and 374 reconciled adjacent pairs. The cohort cleared 30 releases and fell 16 short of the target of 50. Twenty-two releases are from 2018. The remaining 12 are from 2017 (4), 2019 (7) and 2020 (1). The first selected week fell below 1 million for 12 releases, between 1 million and under 10 million for 11, and at or above 10 million for 11. The archived years, sustained-run condition, US tags and delayed starts limit representativeness. The sample has no verified genres.

Across 3,805 distinct release keys in the two archives, 3,771 were excluded. Reasons can overlap. Of the 952 releases in the US production-tag scope, 380 only had cumulative mirror data, 372 had fewer than 12 reported rows and 166 had at least 12 rows without an admissible contiguous block. The local selection report records each release key and its reasons.

The weekly archive has no missing report across its 140 Monday–Sunday periods. Individual series have 10,224 internal release-period gaps between their first and last rows, including long gaps for titles that reappear. The selected blocks have no internal gaps. Eighteen start at the first archived report and 16 start later. The selected-block starting balance is derived as cumulative minus reported weekly values for each measure. No selected block had a usable adjacent preceding row to verify this balance independently. The first archived balance is preserved for 33 releases. One first archived row was quarantined, so its balance remains null in the accepted table, with the source reference preserved.

### Reconciliation

The build reproduced the 708 failed adjacent comparisons from 9,652 tested. Of those, 655 differed in both measures, 43 in ticket sales only, and 10 in admissions only. Cumulative values fell in three comparisons. In 524 failures the mirror agreed with both reported cumulative endpoints, so substituting its totals would leave the discrepancy unresolved. Failures span 557 CSV and 151 XLSX current rows. The residuals run in both directions. The snapshots provide insufficient revision evidence to assign a cause or recover corrected published weekly values.

The quality report records the 708 failed edges and source references. The later observation of each edge was quarantined. Across all checks, 712 release-period keys were quarantined, including applicable mirror conflicts and invalid values or dates. No quarantined row entered the accepted panel. The mirror matched 9,112 unique cumulative overlaps, including 260 accepted panel rows. Its remaining coverage could not be used as a weekly outcome source.

### Split and cutoff outputs

| Split | Releases | Taiwan release range |
|---|---:|---|
| Train | 20 | 2017-09-15 to 2018-10-09 |
| Validation | 7 | 2018-11-02 to 2019-01-04 |
| Test | 7 | 2019-01-11 to 2020-02-27 |

The build emits 102 prefix-only predictor rows and 102 separately keyed labels for two-, three- and four-week scenarios. The release-date split alone leaves some earlier releases' targets overlapping later evaluation periods. For each scenario, requiring target period end to precede the earliest evaluation observation period end would retain 17 of 20 train labels for validation and 19 of 27 train-plus-validation labels for test. These counts use report-period boundaries and do not establish when any label became available. The as-of gate stays closed.

### Provenance and local files

The dataset uses original government-derived reports downloaded during M1.2 under Taiwan's Open Government Data License 1.0. Attribute National box office statistics (dataset 94224), Taiwan Ministry of Culture, Taiwan Film Institute / TFAI, the archive snapshots and the license. Input SHA-256 hashes are checked against the local capture manifests. The earlier Git blob checks establish archive integrity. Original-server byte equality, tax basis and historical publication versions remain unverified. The build made no external requests. [Dataset 94224](https://data.gov.tw/en/datasets/94224) · [Government license](https://data.gov.tw/en/license)

The Git-ignored output directory is `data/processed/taiwan_m13/v1/`. It contains the weekly outcomes, cutoff predictors and cutoff labels as Parquet, plus the cohort selection, data quality and provenance JSON reports. To rerun against the same inputs, use `uv run --no-sync python -m cinecast.taiwan_history --output data/interim/taiwan_m13_recheck` with a fresh output directory.
