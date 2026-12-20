# Cleaning log — Phase 2 (`notebooks/02_cleaning.ipynb`)

- Input: `data/interim/repos_flat.csv` (24938 rows)
- Output: `data/processed/repos_clean.csv` (24938 rows, 35 columns) + `data/processed/feature_spec.json`
- Public sample (committed): `data/sample/repos_clean_sample.csv` (200 rows, stratified by star_band, random_state=42, without full_name)
- **REFERENCE_DATE = 2026-12-07T15:32:16+00:00** (last successful API request in `data/raw/collection_log.csv`;
  collection window 2026-12-07T14:58:57+00:00 → 2026-12-07T15:32:16+00:00)
- RANDOM_STATE = 42; python 3.11.1, pandas 2.3.2, numpy 2.3.2,
  scipy 1.17.1, scikit-learn 1.9.0

## Row counts per step
| step | rows_before | rows_after | note |
|---|---|---|---|
| load interim | 24938 | 24938 | data/interim/repos_flat.csv |
| drop exact duplicate rows | 24938 | 24938 | 0 found |
| drop duplicate repo_id (keep first) | 24938 | 24938 | 0 found |
| validity checks (no rows removed) | 24938 | 24938 | only flags added |
| save processed | 24938 | 24938 | data\processed\repos_clean.csv |

## Columns excluded / restricted and why
| Column | Status | Reason |
|---|---|---|
| watchers_count, watchers | excluded (not in interim) | verified 100% equal to stargazers_count → target copy |
| subscribers_count | excluded | outcome of popularity; not in search results |
| score | excluded (not in interim) | search relevance score, query dependent |
| *_url fields, owner object, node_id, homepage, name | excluded (not in interim) | identifiers / personal data |
| repo_id, full_name | identifier only | traceability; full_name contains owner login |
| sample_day, raw_file, fetched_at, created_at, pushed_at | metadata only | dates replaced by repo_age_days / days_since_push |
| stars | target source only | defines star_band |
| forks, log_forks | EDA only | Spearman with stars = 0.642 → potential leakage risk |
| has_license, has_description, has_topics | kept, not in default model list | redundant with license / description_len / topics_count |
| updated_at | excluded (not in interim) | updated when a repo is starred / changed → tied to star activity, leakage risk |
| has_homepage, has_issues, is_template | not added | feature list fixed by project decision |
| language_grp, license_grp | EDA only | Phase 5 uses raw language/license + OneHotEncoder(min_frequency=0.01) inside the pipeline |

## Possible reverse causality
`open_issues` and `days_since_push` are measured at collection time, together with stars. They may be partly a
*consequence* of popularity (popular repos receive more issues and more maintenance pushes) rather than a cause.
Phase 5 will compare models **with and without** these two features; no causal claims are made.

## Missing values (before filling)
Per column:

| index | n_missing | pct_missing |
|---|---|---|
| license | 10378 | 41.62 |
| description | 3541 | 14.2 |
| language | 2369 | 9.5 |

Per record (missing among language, license, description):

| n_missing_fields_per_row | n_rows | pct |
|---|---|---|
| 0 | 12453 | 49.94 |
| 1 | 9012 | 36.14 |
| 2 | 3143 | 12.6 |
| 3 | 330 | 1.32 |

## Validity checks
| index | n_rows |
|---|---|
| negative numeric value | 0 |
| created_at after REFERENCE_DATE | 0 |
| pushed_at after REFERENCE_DATE | 0 |
| created_at outside 2019-2024 | 0 |
| created date != sample_day | 0 |
| stars < 10 | 0 |
| pushed_at < created_at | 94 |
| size_kb == 0 | 74 |
| description missing but description_len > 0 | 0 |

## Derived features
`repo_age_days`, `days_since_push`, `has_license`, `has_description`, `has_topics`, `log_size_kb`, `log_open_issues`, `log_forks (EDA)`, `log_stars (EDA)`, `language_grp`, `license_grp`, `push_before_create`, `size_zero`

## Decisions
- `forks` kept for EDA only. Spearman(forks, stars) = 0.642, Pearson on log1p = 0.725: potential leakage risk, forks is an outcome that grows with stars → never a predictor.
- `watchers_count`/`watchers` verified equal to `stargazers_count` in 100% of raw items → excluded (not present in interim). `score`, URL fields, owner object excluded at flattening.
- 94 repos have pushed_at < created_at (import/transfer history) → kept, flagged `push_before_create`.
- 74 repos have size_kb == 0 → kept, flagged `size_zero`.
- language NaN → 'Unknown'; license NaN → 'NoLicense' (no license detected); NOASSERTION kept as own category. No numeric values missing; numeric imputation left to the Phase 5 pipeline.
- Rare categories: languages/licenses with < 1% share → 'Other' (237 → 19 language levels, 37 → 8 license levels). Uses counts only, no target.

## Target
star_band thresholds (fixed before seeing data): low 10–49, medium 50–499, high 500+.

| star_band | n | pct |
|---|---|---|
| low | 18201 | 72.99 |
| medium | 5887 | 23.61 |
| high | 850 | 3.41 |

## Final modelling feature lists
- Numeric (6): size_kb, open_issues, topics_count, description_len, repo_age_days, days_since_push  (optional log alternatives: log_size_kb, log_open_issues)
- Categorical (7): language_grp, license_grp, owner_type, has_wiki, has_pages, has_discussions, archived  (EDA / clustering view)
- Categorical for Phase 5 models: language, license, owner_type, has_wiki, has_pages, has_discussions, archived  (rare levels grouped in-pipeline, min_frequency=0.01)
- Sensitivity check (with vs. without): open_issues, days_since_push
- Target: star_band
- Identifiers: repo_id, full_name
- Never predictors: stars, forks, log_stars, log_forks

Not done here on purpose (Phase 5 pipeline, fit on training folds only): scaling, one-hot encoding, numeric imputation, resampling.
