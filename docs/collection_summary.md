# Data collection summary (Phase 1)

All numbers below were checked against `collect.py`, the raw files in `data/raw/` and `data/raw/collection_log.csv`.
Anything that could not be verified from those files is marked **unknown**.

## Source and endpoint

| Item | Value |
|---|---|
| API | GitHub REST API, **Search repositories** |
| Endpoint | `GET https://api.github.com/search/repositories` |
| Headers | `Authorization: Bearer <GITHUB_TOKEN>`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`, and a descriptive `User-Agent` that names the course project |
| Authentication | **Fine-grained** personal access token (read-only access to public repositories is sufficient), read from the environment variable `GITHUB_TOKEN`. It never appears in code, notebooks or Git. |
| Script | `collect.py` (run as `python collect.py --days 40 --seed 42`, which are the defaults) |

## Query parameters

```
q        = created:<t0>..<t1> stars:>=10 fork:false is:public
per_page = 100
page     = 1, 2, …
```

- `created:<t0>..<t1>` is one sampled calendar day (`T00:00:00Z..T23:59:59Z`, UTC). The script would use smaller windows if a day had to be split (see below).
- `stars:>=10`, `fork:false` and `is:public` define the population. Together with the date range 2019-01-01 to 2024-12-31, they give: public, non-fork repos with at least 10 stars, created in 2019–2024.
- No `sort` parameter was sent, so the API used its default ordering ("best match"). Because **every** matching repo of a day is fetched, this ordering does not affect which repos end up in the sample.

## Sampling of the 40 days

- `sample_days(n=40, seed=42)` builds `random.Random(42)` and draws 40 distinct day offsets **without replacement** from the 2,192 days between 2019-01-01 and 2024-12-31 (`rng.sample`).
  The offsets are then sorted. Re-running the function reproduces exactly the 40 days found in `data/raw/` (verified).
- Sampled days per year: 2019: 7, 2020: 10, 2021: 8, 2022: 6, 2023: 6, 2024: 3.
- Days: 2019-01-27, 2019-04-13, 2019-04-19, 2019-05-03, 2019-05-11, 2019-06-27, 2019-12-23, 2020-01-15, 2020-01-19, 2020-02-01, 2020-02-23, 2020-02-24,
  2020-04-01, 2020-05-26, 2020-07-25, 2020-09-28, 2020-10-15, 2021-03-25, 2021-05-31, 2021-06-14, 2021-06-21, 2021-07-03, 2021-08-10, 2021-09-30,
  2021-12-19, 2022-01-31, 2022-02-12, 2022-02-13, 2022-10-10, 2022-10-25, 2022-11-09, 2023-01-10, 2023-03-31, 2023-04-06, 2023-09-15, 2023-09-25,
  2023-09-28, 2024-01-14, 2024-02-25, 2024-08-31.
- **Why whole days:** the Search API returns results ranked by relevance. Taking the first N results of a broad query would favour whatever the ranking prefers.
  Fetching *all* repos of randomly chosen days gives a complete census of each sampled day.

## Pagination

- Each window is fetched page by page with 100 items per page. The script stops when a page has fewer than 100 items, or after page 10 (the 1,000-result cap).
- 271 pages were requested: every day needed 5–9 pages (40 days had page 5, 35 had page 6, 24 had page 7, 10 had page 8, 2 had page 9).
- Every page is cached as `data/raw/<day>_<HHMMSS-HHMMSS>_p<page>.json`, and a cached page is never downloaded again.

## The 1,000-results-per-query limit

- The Search API returns at most 1,000 results per query. `collect.py` checks `total_count` on page 1. If it is above 1,000, the window is split in half recursively
  (minimum window 1 minute) until each window fits. `build_dataset.py` then keeps only windows that were not split further, so no repo is counted twice.
- **The limit did not affect this sample.** The largest day had `total_count = 890` (smallest 407, median 623, mean 623). No day was split: every raw file name has the full-day window `000000-235959`.
  The truncation warning never fired.
- `incomplete_results` was `False` on all 271 responses. That means the search did not time out on GitHub's side.
- The sum of `total_count` over the 40 days is **24,938**, exactly the number of items downloaded. Every matching repo was retrieved.

## Rate limit and waiting strategy

- An authenticated Search API client may make **30 requests per minute**. `collect.py` waits **2.5 s after every downloaded page**. Together with the response time,
  the observed interval between requests was a median of **8 s** and a maximum of 11 s (about 7–8 requests per minute, well below the limit). Requests are strictly sequential, never in parallel.
- `X-RateLimit-Remaining` is logged for every request. Its minimum was **21** (out of 30), so the limit was never approached.
- What the script does on other responses:
  - **403 or 429 with a rate-limit signal** (`Retry-After`, or `X-RateLimit-Remaining = 0`): it waits for `Retry-After` seconds, or until `X-RateLimit-Reset` plus 2 s, or 60 s by default.
  - **5xx:** it waits 5 s × attempt.
  - **Timeout or connection error:** it waits 10 s × attempt.
  - It gives up after at most 5 attempts per page.
  - **403 without a rate-limit signal** (an explicit block) or any other 4xx: it **stops immediately** and does not retry.

## Errors and retries

| Status | Count |
|---|---|
| HTTP 200 | 271 |
| Rate limited (403/429) | 0 |
| Server error (5xx) | 0 |
| Timeout / connection error | 0 |
| Retries | 0 |

Every request is logged, including failed ones. The log has 271 rows, all with status 200, and no file appears twice. **The collection ran without a single error or retry.**
Whether earlier, aborted test runs happened before this log was started is **unknown**. If they did, they left no files in `data/raw/`.

## Records collected

| Stage | Rows |
|---|---|
| Items in raw pages | 24,938 |
| `data/interim/repos_flat.csv` | 24,938 |
| Duplicate `repo_id` | 0 |
| `data/processed/repos_clean.csv` (after Phase 2) | 24,938 (no rows removed) |

Records per day: 407 – 890 (median 623). Target distribution: low 18,201, medium 5,887, high 850.

## Collection date

- **2026-12-07, 14:58:57 – 15:32:16 UTC** (first to last request, about 33 minutes).
- Star counts and other fields are a snapshot of that moment. The last request time is used as `REFERENCE_DATE` for the derived day counts.

## Software environment

Versions were **measured at documentation time (2026-12-21) and are assumed unchanged since collection (2026-12-07)**. The collector did not log versions itself,
so this assumption cannot be verified from the raw files. Collection only uses `requests` and the standard library.

| Package | Version |
|---|---|
| Python | 3.11.1 |
| requests | 2.32.3 |
| pandas | 2.3.2 |
| numpy | 2.3.2 |
| scipy | 1.17.1 |
| statsmodels | 0.15.0 |
| scikit-learn | 1.9.0 |
| matplotlib | 3.10.6 |
| seaborn | 0.13.2 |
| nbformat / nbconvert / jupyterlab | 5.10.4 / 7.17.1 / 4.6.7 |

OS: Windows 11. `requirements.txt` lists minimum versions.

## Unknown or not recorded

- The exact `requests` / Python versions at collection time: assumed equal to the documented versions (see above).
- The token's exact permission settings and expiry. The token type (fine-grained) is known, but the token itself is not stored.
- Whether GitHub's search index was complete for the sampled days. The API reported `incomplete_results = False`, but GitHub does not document how complete the index is.
