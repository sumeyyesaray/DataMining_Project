# Data dictionary — `data/processed/repos_clean.csv`

- **Unit of analysis:** 1 row = 1 GitHub repository. There are **24,938 rows** and **35 columns**. No duplicate `repo_id`.
- **Source:** GitHub REST API, `GET /search/repositories` (see `docs/collection_summary.md`). The raw responses in `data/raw/` are flattened by `build_dataset.py`
  into `data/interim/repos_flat.csv`. `notebooks/02_cleaning.ipynb` then cleans them and adds features.
- **Population:** public, non-fork repositories with ≥ 10 stars, created between 2019-01-01 and 2024-12-31. The sample consists of 40 random creation days, with all matching repos fetched for each day.
- **Loading:** always use `src.utils.load_clean()` or `load_csv()`, which pass `keep_default_na=False, na_values=[""]`. With plain `pd.read_csv`,
  some category strings would turn into NaN.
- A public 200-row sample with the same columns, minus `full_name`, is in `data/sample/repos_clean_sample.csv`.

## Roles

| Role | Meaning |
|---|---|
| **target** | the variable to predict (`star_band`) |
| **target source** | used only to build the target. It is never a predictor. |
| **predictor** | allowed as a model input. In Phase 5 it goes through a `Pipeline` that is fit on training folds only. |
| **predictor (EDA / clustering view)** | grouped version of a predictor, used for EDA and clustering. Phase 5 models use the raw version instead. |
| **predictor (reverse-causality check)** | predictor that may partly be a *consequence* of popularity. Phase 5 compares models with and without it. |
| **derived / redundant** | kept for EDA. It is not in the default model feature list, because it repeats information that another column already carries. |
| **quality flag** | data-quality indicator. It is not a predictor. |
| **identifier / metadata** | used for traceability or grouping only. It is never a predictor. |
| **EDA-only / never-predictor** | outcome that grows together with stars. It is never a predictor, because that would be leakage. |
| **text** | input to the Phase 6 text-mining extension only |

## Columns

Raw API field names refer to an item of the Search API response (`items[*]`). Dates are ISO 8601, UTC.
`REFERENCE_DATE` = **2026-12-07T15:32:16Z** (see below).

| # | Column | Type | Unit | Description | Source | Role |
|---|---|---|---|---|---|---|
| 1 | `repo_id` | int64 | – | Numeric GitHub repository id. It is used in all public outputs instead of names. | API `id` | identifier |
| 2 | `full_name` | string | – | `owner/repo`. **Contains the owner login.** It is not in any committed file. | API `full_name` | identifier (private) |
| 3 | `sample_day` | string (date) | – | The sampled creation day the repo was collected for. It is the grouping variable for the day-grouped split and CV. | derived from the raw file name | metadata / group |
| 4 | `raw_file` | string | – | Name of the raw JSON page the row came from. | file name in `data/raw/` | metadata |
| 5 | `fetched_at` | string (datetime) | UTC | Time of the API request that returned the page (status 200). | `data/raw/collection_log.csv` (`utc_time`) | metadata |
| 6 | `created_at` | string (datetime) | UTC | Creation time of the repo. | API `created_at` | metadata (replaced by `repo_age_days`) |
| 7 | `pushed_at` | string (datetime) | UTC | Time of the last push to any branch. | API `pushed_at` | metadata (replaced by `days_since_push`) |
| 8 | `size_kb` | int64 | kilobytes | Repository size as reported by GitHub. | API `size` | predictor |
| 9 | `open_issues` | int64 | count | Open issues **plus open pull requests**, as GitHub counts them. | API `open_issues_count` | predictor (reverse-causality check) |
| 10 | `topics_count` | int64 | count | Number of topics (tags) set by the owner. | `len(topics)` | predictor |
| 11 | `description_len` | int64 | characters | Length of the description (0 if missing). | `len(description or "")` | predictor |
| 12 | `repo_age_days` | float64 | days | Age of the repo at `REFERENCE_DATE`. | `(REFERENCE_DATE − created_at) / 1 day` | predictor |
| 13 | `days_since_push` | float64 | days | Time since the last push. | `(REFERENCE_DATE − pushed_at) / 1 day` | predictor (reverse-causality check) |
| 14 | `log_size_kb` | float64 | log | Log-transformed size. | `log1p(size_kb)` | optional predictor alternative (used in clustering) |
| 15 | `log_open_issues` | float64 | log | Log-transformed open issues. | `log1p(open_issues)` | optional predictor alternative (used in clustering) |
| 16 | `language_grp` | string | – | `language` with levels under 1 % share mapped to `Other` (19 levels). | derived from `language` | predictor (EDA / clustering view) |
| 17 | `license_grp` | string | – | `license` with levels under 1 % share mapped to `Other` (8 levels). | derived from `license` | predictor (EDA / clustering view) |
| 18 | `owner_type` | string | – | `User` or `Organization`. | API `owner.type` | predictor |
| 19 | `has_wiki` | bool | – | Wiki feature enabled. This is a repository setting, on by default. | API `has_wiki` | predictor |
| 20 | `has_pages` | bool | – | GitHub Pages site enabled. | API `has_pages` | predictor |
| 21 | `has_discussions` | bool | – | Discussions enabled. Could be reverse-causal (enabled because of a community); see the post-hoc check in Phase 5. | API `has_discussions` | predictor |
| 22 | `archived` | bool | – | Repository is archived (read-only). | API `archived` | predictor |
| 23 | `has_license` | bool | – | A license was detected. | `license != "NoLicense"` | derived / redundant |
| 24 | `has_description` | bool | – | A non-empty description exists. | `description_len > 0` | derived / redundant |
| 25 | `has_topics` | bool | – | At least one topic is set. | `topics_count > 0` | derived / redundant |
| 26 | `push_before_create` | bool | – | `pushed_at < created_at` (94 repos). | derived | quality flag |
| 27 | `size_zero` | bool | – | `size_kb == 0` (74 repos). | derived | quality flag |
| 28 | `stars` | int64 | count | Stargazers at collection time. | API `stargazers_count` | **target source — never a predictor** |
| 29 | `forks` | int64 | count | Forks at collection time. | API `forks_count` | **EDA-only, never-predictor** |
| 30 | `log_stars` | float64 | log | Log-transformed stars. | `log1p(stars)` | EDA-only, never-predictor |
| 31 | `log_forks` | float64 | log | Log-transformed forks. | `log1p(forks)` | EDA-only, never-predictor |
| 32 | `description` | string | text | Owner-written short description. May be empty. | API `description` | text (Phase 6 only) |
| 33 | `language` | string | – | Primary language detected by GitHub (237 levels), or `Unknown`. | API `language` | predictor (Phase 5 model, raw) |
| 34 | `license` | string | – | SPDX id of the detected license (37 levels), `NOASSERTION`, or `NoLicense`. | API `license.spdx_id` | predictor (Phase 5 model, raw) |
| 35 | `star_band` | category | – | Popularity band: `low` / `medium` / `high`. | derived from `stars` | **target** |

### Fields used in Phase 6 that are not in the CSV

`notebooks/06_text_mining.ipynb` reads two text fields. It opens the raw JSON in `data/raw/` read-only and matches each item to a row by `repo_id`.

| Field | Type | Description | Source | Role |
|---|---|---|---|---|
| `description` | string | Same field as column 32. In Phase 6 it is truncated at 1,000 characters and cleaned: lowercased, URLs, emoji and digits removed. | API `description` | text |
| `topics` | list of strings | Owner-set tags, such as `machine-learning` or `react`. Hyphenated tags are kept as single tokens. The notebook asserts that the count equals `topics_count`. | API `topics` | text |

### API fields deliberately not kept

| Field(s) | Reason |
|---|---|
| `watchers_count`, `watchers` | Equal to `stargazers_count` in 100 % of raw items, so they are a copy of the target. |
| `subscribers_count` | An outcome of popularity. It is also not returned by the Search API. |
| `updated_at` | Changes whenever the repo is starred or changed, so it is tied to star activity (leakage risk). |
| `score` | Search relevance score. It depends on the query. |
| `owner` object (login, id, avatar_url, html_url, …), `name`, `homepage`, all `*_url` fields, `node_id` | Personal or identifying data that the research question does not need. |
| `has_homepage`, `has_issues`, `is_template` | Not added: the feature list was fixed by a project decision. |

## Target `star_band`

| Band | Stars | n | % |
|---|---|---|---|
| low | 10 – 49 | 18,201 | 72.99 |
| medium | 50 – 499 | 5,887 | 23.61 |
| high | ≥ 500 | 850 | 3.41 |

- **When:** the thresholds were set at the project-proposal stage, **before the data were collected** (collection took place on 2026-12-07), and therefore before anyone looked at the data.
  They are hard-coded in `build_dataset.py`, and `02_cleaning` asserts consistency. They have not been changed since.
- **Rationale:** 10 is the population floor (the `stars:>=10` query filter). 50 and 500 are round numbers. They give bands of about one order of magnitude on the
  star scale (stars are extremely right-skewed, so a log-like split separates "small", "noticed" and "widely known" repos).
  The thresholds were **not** chosen for class balance. The resulting imbalance (3.4 % high) is handled with `class_weight="balanced"` and macro F1 in Phase 5.

> **Scope.** The population contains only repositories with **at least 10 stars**. Repos with 0–9 stars, which are the large majority of all GitHub repositories, are excluded by design.
> So "low" means 10–49 stars, not "unpopular" in general. All results (statistics, clusters, classifiers, topics) apply **only to this population**: public, non-fork repos with ≥ 10 stars,
> created 2019–2024, as observed on 2026-12-07. They should not be generalised to all GitHub repositories, to forks, or to repos created in other periods.

## REFERENCE_DATE

`REFERENCE_DATE = 2026-12-07T15:32:16Z` is the time of the **last successful API request** in `data/raw/collection_log.csv`.
All requests were made on 2026-12-07 between 14:58:57 and 15:32:16 UTC. Using one fixed constant, instead of `today()` or each row's own `fetched_at`,
makes `repo_age_days` and `days_since_push` reproducible. With this approach, ages are overstated by at most about 33 minutes, which is negligible on a scale of days.
`02_cleaning` checks the constant against the log.

## Explicit missing categories

- **`NoLicense`:** GitHub detected no license (`license` was null, 10,378 repos, 41.6 %). This level was renamed from `None`, because pandas reads
  the string "None" back as NaN. It is *not* the same as **`NOASSERTION`**, which means a license file exists but GitHub could not match it to an SPDX license (1,229 repos).
- **`Unknown`:** GitHub detected no primary language (`language` was null, 2,369 repos, 9.5 %). These are typically repos with only docs, data or config files.
- **`Other`:** only in `language_grp` / `license_grp`. It covers levels with less than 1 % share. The grouping uses counts only, never the target.
- `description` is missing for 3,541 repos (14.2 %). It is kept as an empty value, and `description_len = 0`.
- No numeric values are missing. Numeric imputation is left to the Phase 5 pipeline, as a safeguard only.

## Quality flags

- **`push_before_create`** (94 repos): the last push is *older* than the repo's creation date. This typically happens with repos that were imported or transferred with
  their history. The rows are kept, and `days_since_push` still means "time since last push".
- **`size_zero`** (74 repos): GitHub reports a size of 0 KB, meaning the repo is empty or the size was not computed yet. The rows are kept.
- Neither flag is used as a predictor. They exist so that the EDA can check whether these rows distort the results.

## Leakage and causality notes

- `stars`, `forks`, `log_stars`, `log_forks`, `watchers_count` and `subscribers_count` are never predictors.
- `repo_id`, `full_name`, `sample_day`, `raw_file`, `fetched_at`, `created_at` and `pushed_at` are identifiers or metadata, not predictors (the dates enter the models only through the derived day counts).
- `open_issues`, `days_since_push` (and post hoc `has_discussions`) are measured at the same time as stars and may be partly *consequences* of popularity.
  Phase 5 reports models with and without them. No causal claims are made.
- Every preprocessing step that learns from data (imputer, scaler, encoder) is inside an sklearn `Pipeline` and fit on training folds only.
  The train/test split (`data/processed/split.csv`) is grouped by `sample_day`.
