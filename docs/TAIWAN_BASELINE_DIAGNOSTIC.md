# Taiwan M3.1 exploratory diagnostic

This second-round experiment reuses the seven M3 validation releases after inspection of the original results. Its results are exploratory. The frozen M3 scores and selection remain unchanged. Test rows stay locked. Use the same 21 release-cutoff cases and strict period-end training eligibility. The reported dates approximate retrospective order. Publication timestamps and revisions are unknown.

## Fixed comparison

Keep the M3 pooled prefix-scaled geometric model as the reference. Add last-week persistence and two last-week anchored decay variants. Estimate the film-specific weekly decay rate as the negative log1p admissions slope over its observed prefix, constrained to be nonnegative and at most 8 as in the pooled geometric family. For shrinkage, average the film-specific rate and the eligible training geometric rate using the number of observed transitions and two prior transitions as weights. These constants are fixed for this experiment without a search.

For nearest neighbours, use the three eligible training releases closest in Euclidean distance on prefix admissions divided by prefix total. Break ties by release ID. Predict each future week's admissions using the componentwise median of the neighbours' future-week-to-prefix admissions ratios, scaled by the validation prefix total. Assign no future price inputs to any method. All methods use the same prefix ticket sales per admission to convert forecast admissions into forecast sales.

An attribution-only comparison applies the pooled rate with last-week anchoring. It separates the contribution of changing the level anchor from changing the decay rate. It is outside the advancement decision.

## Diagnostics and advancement

Compare weekly and remaining MAE, WAPE and signed bias. Stratify by film, cutoff, M1.3 first-selected-week sales band, and observed admissions decline of at least 50%, smaller decline, or flat/rising between the first and last prefix weeks. Use film as the independent unit for directional comparisons. Recompute aggregate errors after excluding the largest one and two contributors to the original geometric remaining-admissions absolute error.

Recommend advancing a candidate adaptive method only if it has complete coverage, reduces pooled remaining-admissions MAE by at least 20%, improves remaining-admissions MAE at all three cutoffs and for at least five of seven releases, retains an admissions improvement after removing the two largest original contributors, reduces pooled remaining-sales MAE, and beats last-week persistence on pooled remaining-admissions MAE. These are screening criteria on reused validation. They confer no independent accuracy claim. No Bayesian fitting occurs in this milestone.
