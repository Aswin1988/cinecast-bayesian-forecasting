# Architecture

The src layout reserves stages for ingestion, schemas, preprocessing, features, models, forecasting, evaluation and visualization. Loading the research TOML with explicit validation is the implemented package behavior at M0.

Approved source snapshots will enter data/raw or data/external. Validated intermediates and analysis-ready data will live in data/interim and data/processed. Preserve the snapshot IDs, schema version and transformation code revision in each derived dataset manifest. Forecast artifacts should identify configuration, model version, cutoff, release and data snapshot. Use notebooks for exploration and package code for repeatable transformations and evaluation.
