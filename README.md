# GitHub repository popularity — CENG 3521 Data Mining term project

**Question.** Can the observable characteristics of a GitHub repository predict its popularity band, and do repositories fall into meaningful groups?
- *Characteristics:* size, open issues, topics, description, age, recency of the last push, language, license, owner type and repository settings.
- *Popularity band:* low 10–49 stars, medium 50–499, high 500+.

We collected our own data from the GitHub REST Search API. It covers 24,938 public, non-fork repositories with ≥ 10 stars, created in 2019–2024, drawn from 40 randomly sampled creation days.
The analysis runs end to end: cleaning, EDA and statistical tests, clustering, classification, and a text-mining extension on descriptions and topics.
All results are correlational: no causal claims are made.

## Repository layout

```
collect.py              Phase 1: collect raw Search API pages (needs GITHUB_TOKEN)
build_dataset.py        Phase 1: flatten raw pages -> data/interim/repos_flat.csv, add star_band
src/utils.py            shared loaders (NA-safe CSV reading, feature spec, split), RANDOM_STATE = 42
notebooks/
  02_cleaning.ipynb       cleaning, feature engineering, cleaning log
  03_eda.ipynb            descriptive statistics, distributions, correlations, tests, CIs, train/test split
  04_clustering.ipynb     k-means (k = 2..10) + Ward, PCA, cluster profiles
  05_classification.ipynb dummy baselines + LR / RF / HistGradientBoosting, grouped CV, test evaluation
  06_text_mining.ipynb    extension: TF-IDF + NMF topics on descriptions/topics, topic x band, text-only model
data/
  raw/        untouched API responses + collection_log.csv      (git-ignored)
  interim/    repos_flat.csv                                    (git-ignored)
  processed/  repos_clean.csv, feature_spec.json, split.csv     (CSVs git-ignored)
  sample/     repos_clean_sample.csv: public 200-row sample     (committed)
webapp/       local web interface: server.py, build_data.py, static/ (page and its aggregated data)
models/       fitted Phase 5 pipelines                          (git-ignored)
reports/
  figures/    all figures (NN_*.png, NN = notebook number)
  tables/     all result tables (NN_*.csv)
  cleaning_log.md, eda_summary.md, clustering_summary.md,
  classification_summary.md, text_mining_summary.md
  final_report.md / .pdf  final report (body 15 pages + appendices)
  presentation.pptx       12-slide presentation with speaker notes
  submission_checklist.md handout section 6 checklist with evidence
docs/
  data_dictionary.md      every column: type, unit, source/formula, role
  collection_summary.md   endpoint, sampling, pagination, rate limits, errors, versions
  ethics_note.md          source, terms, pacing, personal data, limitations
```

## Setup

- **Python 3.11** (developed with 3.11.1 on Windows 11).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`requirements.txt` lists minimum versions. The exact versions used are in `docs/collection_summary.md`. Run notebooks from the project folder or from `notebooks/`: `src/utils.py` finds the project root by itself.

### GitHub token (only needed for `collect.py`)

Create a token on GitHub (Settings → Developer settings → Personal access tokens). A token without extra scopes is enough for public search.
Put it in a local `.env` file in the project root. `.env` is git-ignored: **never commit it and never paste the token into code or notebooks.**

```
GITHUB_TOKEN=<your token>
```

`collect.py` reads only the environment variable, so load the file into your shell before running it:

```bash
# bash / Git Bash
set -a; source .env; set +a
```
```powershell
# PowerShell
Get-Content .env | ForEach-Object { $k, $v = $_ -split '=', 2; Set-Item "env:$k" $v }
```

## How to run (in this order)

| Step | Command | Produces | Approx. time |
|---|---|---|---|
| 1 | `python collect.py --days 40 --seed 42` | `data/raw/*.json` (271 pages), `data/raw/collection_log.csv` | ~35 min (rate-limited by design) |
| 2 | `python build_dataset.py` | `data/interim/repos_flat.csv` (24,938 rows, with `star_band`, `fetched_at`) | < 1 min |
| 3 | `notebooks/02_cleaning.ipynb` | `data/processed/repos_clean.csv`, `feature_spec.json`, `data/sample/repos_clean_sample.csv`, `reports/cleaning_log.md` | < 1 min |
| 4 | `notebooks/03_eda.ipynb` | `data/processed/split.csv` (day-grouped train/test split), `reports/figures/03_*`, `reports/tables/03_*`, `reports/eda_summary.md` | < 1 min |
| 5 | `notebooks/04_clustering.ipynb` | `reports/figures/04_*`, `reports/tables/04_*`, `reports/clustering_summary.md` | < 1 min |
| 6 | `notebooks/05_classification.ipynb` | `models/*`, `reports/figures/05_*`, `reports/tables/05_*`, `reports/classification_summary.md` | ~8–9 min (hyper-parameter search) |
| 7 | `notebooks/06_text_mining.ipynb` | `reports/figures/06_*`, `reports/tables/06_*`, `reports/text_mining_summary.md` | ~1 min (reads `data/raw/` read-only) |

Times were measured on a 16-thread laptop. To execute a notebook headless:

```bash
cd notebooks
jupyter nbconvert --to notebook --execute --inplace 02_cleaning.ipynb
```

`collect.py` caches every page, so re-running it never downloads a page twice. Note that the API returns **current** data: a new collection gives different star counts
and a different `REFERENCE_DATE` from ours, so numbers will not match exactly. To reproduce our exact numbers, you need the original `data/raw/`.

## Web interface

```bash
python webapp/server.py        # opens http://127.0.0.1:8000 in the default browser
```

On Windows, double-clicking `start_website.bat` does the same. Closing its window stops the site.

The page has two tabs. **Predict** estimates the popularity band of a repository with the fitted Phase 5 models. **Analysis** shows the main results and limits of every phase.
A repository can be loaded by `owner/name` from the GitHub API (needs internet; `GITHUB_TOKEN` is optional) or drawn at random from the test days. Its values can then be edited under "Advanced settings".

- It needs no packages beyond `requirements.txt` and runs only on your own computer.
- Prediction needs `models/`, so run notebook 05 first. Without the models, the Predict tab explains what to do and the Analysis tab still works.
- `stars` and `forks` are never sent to a model. They are only used to show the actual band next to the prediction.
- The page reads `webapp/static/data.json`: aggregates, anonymous PCA points and feature rows from the public sample. After re-running the notebooks, rebuild it with `python webapp/build_data.py`.

## Reproducibility

- `RANDOM_STATE = 42` everywhere: day sampling, split, CV, models, clustering and NMF.
- **Data access date:** 2026-12-07, 14:58:57–15:32:16 UTC. `REFERENCE_DATE = 2026-12-07T15:32:16Z` is used for `repo_age_days` and `days_since_push`.
- **Split:** `StratifiedGroupKFold(5, shuffle=True, random_state=42)` grouped by `sample_day`. The first fold is the test set (8 days, 5,001 repos); the other 32 days (19,937 repos) are used for training and CV.
  The test set was used once, for the final Phase 5 model.
- Every preprocessing step that learns from data (imputer, scaler, encoder) is inside an sklearn `Pipeline`, fit on training folds only. `stars`, `forks` and `watchers` are never predictors (see `docs/data_dictionary.md`).
- Load CSVs with `src.utils.load_clean()` / `load_csv()`, not plain `pd.read_csv`. Plain `read_csv` turns some category strings into NaN.

## Why the data is not in this repository

- `data/raw/`, `data/interim/` and `data/processed/*.csv` are git-ignored, for three reasons:
  - The raw responses and `full_name` contain **owner logins**, which are personal identifiers (see `docs/ethics_note.md`).
  - Republishing bulk data about GitHub users is not needed for the analysis, and we avoid it.
  - The full data can be re-collected with `collect.py`.
- `data/sample/repos_clean_sample.csv` is a **200-row stratified sample** (by `star_band`, `random_state=42`) of the cleaned table, **without `full_name`**. It shows the exact schema
  and can be used to try the code. Results in `reports/` come from the full 24,938 rows.
- Fitted models (`models/`) are also not committed. They are rebuilt by notebook 05.
- For grading, the full data (`data/raw/`, `data/interim/repos_flat.csv`, `data/processed/*.csv`) is submitted separately through the course system as `data_submission.zip`. It is not published here (git-ignored).
  To reproduce our exact numbers with it: unpack the archive into the project root (it contains the `data/` paths), skip steps 1–2, and start at step 3.

## Documentation

- `docs/data_dictionary.md`: columns, units, formulas, roles, `star_band` thresholds, missing-value categories, flags
- `docs/collection_summary.md`: how the data was collected and verified
- `docs/ethics_note.md`: terms, pacing, personal data, limitations
- `reports/*.md`: per-phase summaries with results and interpretation
