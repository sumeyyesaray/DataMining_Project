# EDA summary — Phase 3 (`notebooks/03_eda.ipynb`)

Data: `data/processed/repos_clean.csv` (24,938 repos, 40 random creation days 2019–2024, ≥ 10 stars, non-fork).
Train/test split fixed in `data/processed/split.csv`: **group split by collection day**, StratifiedGroupKFold(n_splits = 5, shuffle = True, random_state = 42),
groups = sample_day, first fold = test. Train 19,937 repos / 32 days, test 5,001 repos / 8 days. No day is on both sides (asserted).
Test days: 2020-01-15, 2020-02-01, 2020-05-26, 2022-10-10, 2023-03-31, 2023-09-25, 2024-01-14, 2024-08-31.

| star_band | train n | test n | train % | test % | all % |
|---|---|---|---|---|---|
| low | 14,538 | 3,663 | 72.92 | 73.25 | 72.99 |
| medium | 4,732 | 1,155 | 23.73 | 23.10 | 23.61 |
| high | 667 | 183 | 3.35 | 3.66 | 3.41 |

Descriptive statistics use all rows. No modelling decision is based on test rows.
Figures: `reports/figures/03_*.png`, tables: `reports/tables/03_*.csv`.

## Key findings
1. **Heavy right skew everywhere in the counts.** Mean ≫ median for size_kb (49,625 vs 1,268 KB), open_issues (7.1 vs 1), stars (141 vs 23) and forks (29 vs 5).
   Medians and IQRs describe the typical repo. log1p makes size_kb and forks roughly symmetric.
2. **Outliers are real and kept.** The 1.5×IQR rule flags 12–16 % of the raw counts. These are the popular or large repos, not errors. log1p is applied to right-skewed
   counts only (it creates artificial outliers for description_len and days_since_push).
3. **Bands are distinguishable, but by weak signals.** Medians low → medium → high: open_issues 0 → 3 → 17, days_since_push 1,321 → 958 → 273, size_kb 940 → 2,069 → 7,276,
   topics_count 0 → 1 → 4. Spearman with stars is at most 0.36 for any predictor.
4. **The strongest predictors are reverse-causality suspects.** open_issues and days_since_push may be consequences of popularity. Phase 5 compares models with and without them.
5. **Repository age is practically unrelated to the band** within this ≥ 10-star population (medians about 2,000 days in every band, Spearman with stars 0.04).
6. **Having a license matters more than which one.** Unlicensed repos are high in 1.6 % of cases vs 4.7 % for licensed repos.
7. **forks–stars Spearman ρ = 0.64**, which confirms forks as an outcome (EDA only, never a predictor).
8. **The clustered design matters.** Repos come in 40 day clusters. For a day-level variable (age) the i.i.d. bootstrap CI is over 1,000× too narrow compared with the
   day-cluster bootstrap. For a repo-level variable (license) the cluster CI is almost the same as the i.i.d. one. This is why the split and Phase 5 CV are grouped by day.

## Hypothesis tests (α = 0.05)
| Test | Result | Effect size | Conclusion |
|---|---|---|---|
| Kruskal–Wallis: repo_age_days by star_band | H = 23.7, df = 2, p = 7.1e-06 | ε² = 0.001 (negligible) | Reject H0, but practically irrelevant. Post-hoc (Bonferroni Mann–Whitney): only low vs medium significant (r = 0.042); low vs high r = 0.022, medium vs high r = -0.019 (n.s.) |
| χ²: license_grp × star_band | χ² = 580.3, df = 14, p = 8.4e-115 (min expected = 10.0) | Cramér's V = 0.108 (small) | Reject H0. Driven by unlicensed repos (fewer high, more low) |

**Independence caveat:** both tests assume independent observations, but repos are clustered in 40 collection days and are not independent within a day.
The p-values are therefore **optimistic** (too small). This matters most for Kruskal–Wallis, because age is almost constant within a day, so the effective n is close to 40
days rather than 24,938 repos. Both conclusions are read through the effect sizes (ε², Cramér's V), which do not rely on this assumption: age has no practical effect,
and license has a small one.

p-values are not probabilities that H0 is true. With n ≈ 25,000, effect sizes decide practical relevance.

## Confidence intervals (95 %)
| Quantity | Estimate | CI | Method |
|---|---|---|---|
| P(high \| license) − P(high \| no license) | 3.08 pp (4.69 % vs 1.61 %) | **[2.68, 3.49] pp** | **Main:** day-cluster bootstrap, 10,000 resamples of the 40 days. Row-level checks: Newcombe [2.66, 3.50], Wald [2.66, 3.50] |
| Median repo_age_days | 2,002 days | **[1,771, 2,386] days** | **Main:** day-cluster bootstrap, 10,000 resamples of the 40 days. Row bootstrap [2,002, 2,002] ignores the design and is far too narrow |

The day-cluster bootstrap is the main result for both intervals, because the sampling unit was the day, not the repo.

A 95 % CI describes the long-run coverage of the procedure. Once computed, it either contains the fixed parameter or not.

## Limitations
- **Clustered sampling (40 days):** rows are not independent within a day. p-values and row-level CIs are optimistic, especially for day-level variables. Mitigation: day-cluster
  bootstrap CIs, a day-grouped train/test split, and StratifiedGroupKFold CV in Phase 5. With only 8 test days, the test score also depends on which days were drawn.
- **Population restriction:** only repos with ≥ 10 stars at collection time (survivorship). Results do not generalise to all GitHub repos.
- **Single snapshot:** predictors and stars are measured at the same moment. Associations are not causal, and reverse causality is plausible for open_issues and days_since_push.
- **Normality tests at large n** reject even negligible deviations. Conclusions rely on Q-Q plots and rank-based methods.
- **Small "high" class** (850 repos, 183 in test): per-class estimates for "high" are uncertain.
- **Data quality:** 92 descriptions exceed 350 characters. One is a 65,536-character random string (junk, kept as a real API value).
