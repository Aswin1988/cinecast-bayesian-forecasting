# Data governance

Before acquisition, record the permitted access method, storage, retention, redistribution, attribution and rate limits for each provider and dataset. Require an explicit decision for each intended use. Keep source approvals and provenance attached to the corresponding snapshots.

Record provider and source reference, retrieval timestamp, observation availability timestamp with timezone, reporting period, release identifier and source identifier, geographic scope, currency, units, gross basis and quality flags. Flag missingness, estimated or revised values, inconsistent units, duplicate observations and ambiguous release matches. Preserve conflicting sources and the reconciliation decision. A later revision must carry its own availability timestamp.

Keep raw third-party data, credentials, caches and virtual environments out of Git. Limit access to approved storage and keep secrets in local environment variables or a secret store. The MIT license applies only to original project code.
