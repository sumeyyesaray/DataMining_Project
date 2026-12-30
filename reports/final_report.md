<div class="cover" markdown="1">

# Can Repository Characteristics Predict GitHub Popularity?
## An end-to-end data mining study on 24,938 repositories collected from the GitHub Search API

**Course / Instructor:** CENG 3521 Data Mining – Prof. Bekir Taner Dinçer

**Team members:** Sinan Kaçar (220709053), Sümeyye Saray (220709070)

**Section:** ____

Data access date: 2026-12-07 (14:58–15:32 UTC) · Code and documentation: <https://github.com/sumeyyesaray/DataMining_Project>

</div>

## Abstract

We ask whether observable properties of a public GitHub repository are associated with its popularity band, and whether repositories form meaningful groups. We collected the data ourselves from the official GitHub REST Search API: for 40 randomly drawn creation days, every public, non-fork repository with at least 10 stars created in 2019–2024 (24,938 repositories, 271 requests, no errors). The target is a three-level star band (low 10–49, medium 50–499, high ≥ 500), fixed before collection. We used descriptive statistics and hypothesis tests with day-cluster bootstrap intervals; k-means and Ward clustering with PCA; dummy baselines, Logistic Regression, Random Forest and Histogram Gradient Boosting under day-grouped cross-validation; and, as an extension, NMF topic modelling of descriptions and topics. Three findings stand out:

1. A tuned Random Forest reaches a macro F1 of 0.523 in cross-validation and 0.503 on 8 held-out days, against 0.333 for a stratified baseline (in CV). But about half of that gain comes from two features that may be *consequences* of popularity (open issues, days since last push). Without them, macro F1 is 0.417.
2. Repositories do not form sharply separated groups (silhouette 0.21). A four-cluster solution is a useful *description* of a continuum, not a set of natural types.
3. Broad text themes are not associated with the band (Cramér's V = 0.027). Specific trend terms such as "llm" and "awesome-list" are.

All results are associations in a single snapshot and support no causal claims.

## 1. Introduction and research question

Stars are GitHub's most visible popularity signal. Developers, maintainers and researchers often wonder which repository properties "go with" popular projects. We study two questions:

- **RQ1 (supervised):** can a repository's observable characteristics predict its popularity band? The characteristics are size, open issues, topics, description length, age, recency of the last push, language, license, owner type and repository settings.
- **RQ2 (unsupervised):** do repositories fall into meaningful groups based on these characteristics?

**Unit of analysis and target.** One row is one repository. `star_band` has three levels: **low** (10–49 stars), **medium** (50–499) and **high** (≥ 500). The thresholds were set at the proposal stage, before any data were collected, and were never changed: 10 is the population floor, and 50 and 500 are round numbers about one order of magnitude apart on the heavily skewed star scale. They were not chosen for class balance; the resulting distribution is 73.0 % low, 23.6 % medium and 3.4 % high.

**Population and scope.** Public, non-fork repositories with at least 10 stars, created 2019-01-01 to 2024-12-31, observed on 2026-12-07. Repositories with fewer than 10 stars, which are the vast majority on GitHub, are excluded by design. "Low" therefore means 10–49 stars, not unpopular in general, and all conclusions apply only to this population.

## 2. Data source, collection and ethics

**Source.** We used the GitHub REST API endpoint `GET /search/repositories` [1] with a fine-grained personal access token held in an environment variable. The query was `created:<day> stars:>=10 fork:false is:public`, with 100 results per page. The full protocol is documented in `docs/collection_summary.md` and summarised in Table 1.

**Sampling.** A seeded generator (`random.Random(42)`) drew 40 distinct creation days without replacement from the 2,192 days of 2019–2024. For each day, *all* matching repositories were fetched. Taking whole days avoids the bias of the API's relevance ranking ("best match") inside a day. The cost is that rows are clustered by day: repositories from the same day are not independent. That clustering is why every split, cross-validation and confidence interval in this report is grouped by day.

**The 1,000-result cap.** The Search API returns at most 1,000 results per query [1]. The collector splits any time window whose `total_count` exceeds 1,000. In our sample the cap was never reached. The largest day had 890 results, no day was split, and the sum of `total_count` over the 40 days equals the 24,938 items downloaded. Every matching repository was therefore retrieved.

**Rate limits.** Authenticated search allows 30 requests per minute [1]. The collector made strictly sequential requests with a 2.5 s pause after each page. It honours `Retry-After` and `X-RateLimit-Reset` [2], retries on server errors, and stops on a 403 without a rate-limit signal. It also caches every page, so nothing is downloaded twice.

<p class="caption">Table 1. Collection summary (source: <code>data/raw/collection_log.csv</code>, <code>docs/collection_summary.md</code>).</p>

| Item | Value |
|---|---|
| Collection window | 2026-12-07, 14:58:57 – 15:32:16 UTC (≈ 33 min) |
| Requests / pages | 271, all HTTP 200; 0 rate-limit responses, 0 server errors, 0 timeouts, 0 retries |
| Request pacing | median 8 s between requests (max 11 s); lowest remaining quota 21 of 30 |
| Records per day | 407 – 890 (median 623); 5 – 9 pages per day |
| Records collected / after cleaning | 24,938 / 24,938 (0 duplicate `repo_id`) |
| `incomplete_results` flag | `False` for all 271 responses |

**Ethics** (full note: `docs/ethics_note.md`, following handout section 2.3). We used the official API, not scraping; GitHub's Acceptable Use Policies state that API collection is not scraping, allow public, non-personal information to be used for open-access research, and forbid spam and the misuse of personal information [3]. No e-mail addresses, names, locations or profile data were collected; the owner object and all URL fields were dropped when flattening. `full_name` contains the owner login, so it stays in local, git-ignored files; outputs identify repositories by numeric `repo_id`, only a 200-row sample without `full_name` is published, and the token is never written to code or Git. No re-identification is attempted, and no individual repository is ranked or named.

**Variables.** The predictors are six numeric features (`size_kb`, `open_issues`, `topics_count`, `description_len`, `repo_age_days`, `days_since_push`) and seven categorical ones (`language`, `license`, `owner_type`, `has_wiki`, `has_pages`, `has_discussions`, `archived`); `description` and `topics` are used only in the text extension. The full data dictionary (types, units, formulas, roles) is Appendix A and `docs/data_dictionary.md`.

## 3. Cleaning and preprocessing

All steps are in `notebooks/02_cleaning.ipynb` and logged in `reports/cleaning_log.md`; package versions are in Appendix D.

**Checks.** We found no exact duplicates, no duplicate `repo_id`, no negative values and no dates in the future. Every `created_at` matches its sampled day and every repository has at least 10 stars. Cleaning removed **no rows**. Two anomalies were kept and flagged: `push_before_create` (94 repos whose last push predates creation, typical for imported history) and `size_zero` (74 repos).

**Missing values.** Missing `license` (41.6 %) became the explicit level **`NoLicense`**, distinct from `NOASSERTION` (a license file that was found but not recognised); missing `language` (9.5 %) became **`Unknown`**; missing `description` (14.2 %) was kept empty, with length 0. No numeric value was missing. A median imputer sits inside the modelling pipeline as a safeguard only. A shared NA-safe loader stops pandas from turning levels such as "None" into missing values.

**Derived features.** `REFERENCE_DATE` is the time of the last successful request (2026-12-07 15:32:16 UTC). From it we derived `repo_age_days = (REFERENCE_DATE − created_at)` and `days_since_push = (REFERENCE_DATE − pushed_at)`, both in days (a fixed constant, for reproducibility). We also added `description_len`, `topics_count`, `log1p` versions of skewed counts, and rare-level groupings (`language_grp`, `license_grp`, under 1 % mapped to Other). The groupings are for EDA only; the models group rare levels inside the pipeline.

**Leakage decisions.** `watchers_count` equals `stargazers_count` in 100 % of items (a copy of the target); `subscribers_count` is an outcome of popularity; `updated_at` changes when a repository is starred; `score` is a query-dependent relevance value; and `forks` accumulates together with stars (Spearman ρ = 0.64), so it is used for EDA only. None of these is ever a predictor, and neither are the identifiers (`repo_id`, `full_name`, `sample_day`, `raw_file`, `fetched_at`). Two predictors are flagged as **reverse-causality suspects**, because they are measured at the same moment as stars and may partly be *caused* by popularity: `open_issues` (popular projects receive more issues) and `days_since_push` (popular projects are maintained more). Section 6 reports models with and without them.

**Train/test split.** Because rows are clustered by day, a random row split would put repositories from the same day on both sides. Their shared day-level properties, such as age, would then make test scores optimistic. We therefore used `StratifiedGroupKFold(5, shuffle=True, random_state=42)` with `groups = sample_day`, and the first fold became the test set: **8 days, 5,001 repositories**. The other **32 days (19,937 repositories)** are used for training and cross-validation. Class shares are almost identical in both parts (high: 3.35 % train, 3.66 % test). The test set was used exactly once, for the final model.

## 4. Exploratory data analysis and statistical inference

**Descriptive statistics.** Table 2 summarises the numeric variables (all rows; `notebooks/03_eda.ipynb`). Standard deviations are sample statistics (n − 1), and kurtosis is *excess* kurtosis.

**Skew.** All counts are extremely right-skewed. Stars have a mean of 141 but a median of 23. `size_kb` has a mean of 49,625 KB but a median of 1,268 KB. Medians and IQRs are therefore the meaningful summaries, and `log1p` makes `size_kb` and `forks` roughly symmetric (Appendix Figure C13; histograms, box plots and Q-Q plots of every numeric variable: `reports/figures/03_dist_*.png`). **Age and push recency** are nearly symmetric (skew −0.25 and 0.12). Their spread is fixed largely by the 2019–2024 sampling window, so their CV is not very informative. **Normality.** D'Agostino and Shapiro–Wilk tests reject normality for every variable, raw or logged. With n ≈ 25,000 they reject even negligible deviations, so we rely on Q-Q plots and rank-based methods instead.

<p class="caption">Table 2. Descriptive statistics of numeric variables (n = 24,938; source: <code>03_descriptive_numeric.csv</code>, <code>03_outliers_iqr.csv</code>). The last column gives the share flagged by the 1.5×IQR rule on the raw / log1p scale. Modes: size_kb 6, open_issues 0, topics 0, description_len 0, stars 10, forks 1. Variance = std² (n − 1); values in the source table.</p>

| variable | mean | median | std | Q1 | Q3 | IQR | min | max | skew | excess kurt. | CV | outliers raw / log1p (%) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| size_kb | 49,625 | 1,268 | 655,320 | 144 | 10,703 | 10,559 | 0 | 75,688,910 | 74.78 | 7,618.3 | 13.21 | 16.2 / 0.1 |
| open_issues | 7.1 | 1 | 44.4 | 0 | 4 | 4 | 0 | 3,467 | 36.72 | 2,100.6 | 6.27 | 12.7 / 1.9 |
| topics_count | 2.5 | 0 | 4.0 | 0 | 4 | 4 | 0 | 20 | 1.92 | 3.9 | 1.58 | 5.2 / 0.0 |
| description_len | 67.8 | 50 | 526 | 27 | 81 | 54 | 0 | 65,536 | 101.12 | 11,218.7 | 7.77 | 5.1 / 14.6 |
| repo_age_days | 1,998 | 2,002 | 555 | 1,504 | 2,479 | 975 | 828 | 2,872 | −0.25 | −1.1 | 0.28 | 0.0 / 0.0 |
| days_since_push | 1,184 | 1,179 | 807 | 461 | 1,802 | 1,341 | 0 | 3,360 | 0.12 | −1.0 | 0.68 | 0.0 / 11.7 |
| stars (EDA only) | 141 | 23 | 1,523 | 14 | 55 | 41 | 10 | 133,768 | 49.92 | 3,392.8 | 10.79 | 13.3 / 4.2 |
| forks (EDA only) | 29.2 | 5 | 302 | 2 | 14 | 12 | 0 | 25,080 | 53.92 | 3,720.3 | 10.35 | 12.0 / 2.3 |

<figure><img src="figures/03_predictors_by_band.png" style="width:90%"><figcaption>Figure 1. Numeric predictors by star band (box = IQR, line = median, whiskers = 1.5×IQR, outliers hidden). Open issues and push recency separate the bands most clearly. Age does not separate them at all.</figcaption></figure>

**Outliers.** The 1.5×IQR rule flags 12–16 % of the raw counts. These are popular or large repositories, so they are genuine values, not errors, and **all were kept**. Removing them would remove most "high" repositories. The models use `log1p` and tree methods, which are robust to such values. One description is a 65,536-character random string: it is a real API value and was kept, and the text analysis truncates it.

**Categorical variables** (`03_categorical_frequencies.csv`, Appendix Figure C2). The most common languages are Python (20.8 %), JavaScript (9.8 %) and Unknown (9.5 %); 12.3 % fall into Other (levels under 1 %). Licenses: NoLicense 41.6 %, MIT 30.5 %, Apache-2.0 8.8 %. 74.7 % of owners are users and 25.3 % organisations. Among the flags, 86.0 % have a wiki enabled, 9.9 % Pages, 7.1 % Discussions, and 6.8 % are archived.

**Differences between bands.** Figure 1 shows the numeric predictors by band. Medians rise from low to medium to high for open issues (0 → 3 → 17), size (940 → 2,069 → 7,276 KB) and topics (0 → 1 → 4). Days since the last push fall (1,321 → 958 → 273). Repository age is flat (about 2,000 days in every band).

**Correlations.** Figure 2 shows both coefficients in one matrix. Spearman is the relevant one, because the variables are skewed and the relationships are monotone rather than linear. No predictor reaches |ρ| > 0.36 with stars. The strongest are open issues (ρ = 0.36), days since push (−0.21), topics (0.17) and size (0.15). Age is practically uncorrelated with stars (0.04). Among the predictors, age and push recency correlate at 0.40, and topics and description length at 0.32. There is no severe multicollinearity. Pearson values on raw counts are distorted by extreme values; for example, size vs stars is 0.01 for Pearson but 0.15 for Spearman. Scatter plots of stars against age and against forks are in Appendix Figure C8.

<figure><img src="figures/03_correlation_heatmaps.png" style="width:6.14in"><figcaption>Figure 2. Correlations among the numeric predictors and the two outcome variables, stars and forks (EDA only): Spearman ρ (ranks) below the diagonal, Pearson r (raw values) above it.</figcaption></figure>

**Hypothesis tests.** Table 3 reports two pre-specified tests at α = 0.05.

*Test 1 (Kruskal–Wallis) [4].* H0: the distribution of `repo_age_days` is the same in all three bands. H1: at least one band differs. Assumptions: independent observations and an ordinal response. A rank test was chosen because the variable is non-normal.

*Test 2 (χ² test of independence).* H0: `license_grp` and `star_band` are independent. H1: they are associated. Assumptions: independent observations and expected counts ≥ 5. The minimum expected count is 10.0.

<p class="caption">Table 3. Hypothesis tests (source: <code>03_test1_kruskal.csv</code>, <code>03_test1_posthoc_mannwhitney.csv</code>, <code>03_test2_*.csv</code>).</p>

| Test | Statistic | p | Effect size | Decision and interpretation |
|---|---|---|---|---|
| Kruskal–Wallis: age by band | H = 23.7, df = 2 | 7.1 × 10⁻⁶ | ε² = 0.001 (negligible) | Reject H0, but the effect is practically irrelevant. In Bonferroni Mann–Whitney post-hoc tests (SciPy [12]) only low vs medium is significant (r = 0.04). |
| χ²: license group × band | χ² = 580.3, df = 14 | 8.4 × 10⁻¹¹⁵ | Cramér's V = 0.108 (small) | Reject H0. The association comes mainly from unlicensed repositories: 1.6 % high vs 3.5–7.2 % for licensed groups (Figure 3). |

Both tests assume independent observations, but repositories are clustered in 40 days. **The p-values are therefore optimistic.** This matters most for age, which is almost constant within a day, so the effective sample size is closer to 40 days than to 24,938 rows. We base the practical conclusions on the effect sizes: age has no relevant association with the band, and license has a small one.

<figure><img src="figures/03_license_by_band.png" style="width:70%"><figcaption>Figure 3. Star-band mix by license group. Unlicensed repositories ("NoLicense") have the largest low share (80 %) and the smallest high share (1.6 %).</figcaption></figure>

**Confidence intervals.** Table 4 gives two 95 % intervals. The resampling unit of the **day-cluster bootstrap** (10,000 resamples of the 40 days) matches the sampling design, so it is our main method. The contrast with row-level methods shows why it matters: For the license effect, a repository-level variable, the cluster interval is almost as narrow as the i.i.d. intervals. For the median age, a day-level variable, the row bootstrap gives an interval about 0.4 days wide, while the cluster bootstrap gives one about 615 days wide (Appendix Figure C1). The row bootstrap would grossly overstate precision. The estimand of the first interval is the population difference P(high | licensed) − P(high | unlicensed); the bootstrap assumes that the 40 days are independent draws from the 2019–2024 days. Interpretation: intervals built this way contain the true difference in 95 % of repeated samples; this is not a 95 % probability that the true value lies in [2.68, 3.49].

<p class="caption">Table 4. 95 % confidence intervals (source: <code>03_ci1_high_rate_license.csv</code>, <code>03_ci2_median_age_bootstrap.csv</code>).</p>

| Quantity | Estimate | Day-cluster bootstrap (main) | Row-level check |
|---|---|---|---|
| P(high \| license) − P(high \| no license) | 3.08 pp (4.69 % vs 1.61 %) | [2.68, 3.49] pp | Newcombe [2.66, 3.50] pp [5] |
| Median `repo_age_days` | 2,002 days | [1,771, 2,386] days | row bootstrap [2,002.0, 2,002.4] days |

## 5. Clustering (RQ2)

**Features.** We clustered on the six numeric predictors (`notebooks/04_clustering.ipynb`). Size, issues, topics and description length were `log1p`-transformed; age and push recency were used raw, since they are symmetric. Everything was standardised and Euclidean distance was used. Neither the target nor stars or forks were used. **Booleans excluded.** In a first run with the boolean flags included, rare standardised 0/1 flags dominated the distance (an archived repository gets z ≈ 3.7). Four of the seven clusters were then simply "archived", "has Discussions", "has Pages" and "no wiki". We therefore chose numeric-only features. Booleans and categorical variables are used only to *profile* the clusters.

**Choosing k.** Figure 4 shows inertia and the mean silhouette [8] for k = 2–10 (k-means, n_init = 10). The elbow is not clear. The silhouette peaks at **k = 4 (0.213)**, with k = 5 practically tied (0.212), and every value is below 0.25, which indicates weak structure (per-repository silhouettes: Appendix Figure C5).

We chose k = 4 because it has the highest silhouette, is parsimonious, and gives interpretable clusters of at least 14 % each. Table 6 notes one caveat: **k = 5 is more reproducible** across methods (k-means vs Ward adjusted Rand index, ARI [9], 0.52 against 0.29). The choice is a judgement call.

<figure><img src="figures/04_k_selection.png" style="width:100%"><figcaption>Figure 4. Choosing k for k-means: inertia (left, no clear elbow) and mean silhouette on a 5,000-repo sample (right, maximum at k = 4, all values below the 0.25 "weak structure" line).</figcaption></figure>

**Cluster profiles.** Table 5 gives the medians on the original scale (heatmap version: Appendix Figure C12). The clusters differ mainly in **maintenance and documentation**, not technology: Python accounts for 18–22 % of every cluster (categorical shares per cluster: Appendix Figure C6).

<p class="caption">Table 5. K-means cluster profiles, k = 4 (medians on the original scale; source: <code>04_cluster_profiles.csv</code>).</p>

| Cluster | n (%) | size_kb | open issues | topics | descr. len | age (days) | days since push | org-owned | no license |
|---|---|---|---|---|---|---|---|---|---|
| Active, maintained projects | 5,329 (21.4 %) | 5,654 | 11 | 3 | 59 | 2,386 | 447 | 43 % | 23 % |
| Younger, quiet repos | 7,876 (31.6 %) | 1,161 | 0 | 0 | 61 | 1,489 | 778 | 23 % | 37 % |
| Old, dormant small repos | 8,147 (32.7 %) | 412 | 0 | 0 | 54 | 2,478 | 1,972 | 16 % | 49 % |
| Undocumented repos | 3,586 (14.4 %) | 880 | 0 | 0 | 0 | 1,894 | 1,334 | 25 % | 62 % |

**Second method and projection.** Ward hierarchical clustering [10] was run on a 5,000-repository subsample because of memory limits; its dendrogram is Appendix Figure C3. It agrees only moderately with k-means (ARI = 0.29). The "undocumented" and "active" segments are recovered, but the split between young and old quiet repositories is not.

In PCA, PC1 explains 28.5 % of the variance (activity and richness) and PC2 21.9 % (age and documentation). Half of the variance is therefore not visible in two dimensions. Figure 5 shows that the clusters touch without gaps.

<figure><img src="figures/04_pca_clusters.png" style="width:74%"><figcaption>Figure 5. K-means clusters (k = 4) projected on the first two principal components (50.4 % of the variance). Each panel highlights one cluster against all others (grey). There is no visible gap between clusters.</figcaption></figure>

<p class="caption">Table 6. Stability of the k = 4 partition (adjusted Rand index; source: <code>04_stability_ari.csv</code>, <code>04_k_sensitivity.csv</code>).</p>

| Comparison | ARI |
|---|---|
| 5 random seeds, pairwise (min / mean) | 0.997 / 0.999 |
| StandardScaler vs RobustScaler | 0.756 |
| numeric only vs numeric + booleans | 0.501 |
| k-means vs Ward (5,000 subsample) | 0.289 (k = 5: 0.518) |

**Conclusion for RQ2.** Repositories do **not** form sharply separated natural groups. The k = 4 partition is reproducible across seeds but sensitive to the feature set, the scaler and the algorithm. It is a useful *description* of a continuum. Two segments are robust: undocumented repositories and active projects. A clustering algorithm always returns a partition, so stability alone does not prove that groups exist.

*Diagnostic only, since the target was not used for clustering.* The clusters are associated with the band (Cramér's V = 0.234). The "active" cluster holds 11.5 % high repositories, against 0.7–1.8 % in the others (Appendix Figure C4). However, that cluster is defined largely by the two reverse-causality suspects.

## 6. Classification (RQ1)

**Setup** (`notebooks/05_classification.ipynb`). **Features.** 6 numeric and 7 categorical (raw `language` and `license`). **Pipeline.** Everything that learns from data is fit inside training folds only: median imputer → `log1p` → `StandardScaler` for the numeric features, and `OneHotEncoder(min_frequency = 0.01)` for the categorical features (no reference level is dropped; unseen levels go to the infrequent bucket). **Imbalance.** High is only 3.4 % of the data. We handle it with `class_weight = "balanced"` rather than oversampling, so that no synthetic repositories are created and no resampling happens before the split. **Metric.** Macro F1 is the main metric, because accuracy rewards ignoring the minority classes: always predicting "low" gives the highest accuracy of all models (0.729). **Validation.** Model selection used 5-fold `StratifiedGroupKFold` on the 32 training days, grouped by day. **Models.** Two dummy baselines (most frequent and stratified) and three models: Logistic Regression, Random Forest and Histogram Gradient Boosting. SVM was left out because it was too slow at this size. **Tuning.** Each model was tuned with `RandomizedSearchCV` on the same grouped folds (20–25 candidates, scoring macro F1). The full search spaces are in Appendix B.

<p class="caption">Table 7. Cross-validated performance on the training days (5 day-grouped folds; mean ± std) and best hyper-parameters (source: <code>05_cv_comparison.csv</code>, <code>05_best_params.csv</code>).</p>

| Model | Macro F1 | Weighted F1 | Recall low | Recall medium | Recall high | Best parameters |
|---|---|---|---|---|---|---|
| Dummy (most frequent) | 0.281 ± 0.001 | 0.615 | 1.000 | 0.000 | 0.000 | – |
| Dummy (stratified) | 0.333 ± 0.006 | 0.593 | 0.737 | 0.235 | 0.029 | – |
| Logistic Regression | 0.468 ± 0.007 | 0.657 | 0.705 | 0.375 | 0.710 | C = 0.42 |
| **Random Forest** | **0.523 ± 0.009** | **0.697** | 0.761 | 0.495 | 0.360 | 500 trees, max_depth None, min_samples_leaf 2, max_features sqrt |
| Hist. Gradient Boosting | 0.508 ± 0.003 | 0.681 | 0.730 | 0.491 | 0.418 | learning rate 0.020, max_depth 8, 400 iterations, 63 leaves, L2 0.73 |

All three models clearly beat both baselines (Table 7). **Random Forest was selected**: it has the highest macro F1 and beats gradient boosting in every fold. Logistic Regression has the best "high" recall (0.71), but it pays for it with lower "medium" recall (0.38) and the lowest macro F1 of the three models. The CV scores of tuned models are slightly optimistic, because tuning and comparison used the same folds. We did not run nested CV. Cost and interpretability also differ. One fit per fold takes about 0.2 s for Logistic Regression and about 6–7 s for the two tree ensembles (`05_cv_comparison.csv`). Logistic Regression is the easiest to read through its coefficients (Figure C7); for the forest we rely on permutation importance.

**Final test evaluation** (8 unseen days, evaluated once). The test macro F1 is **0.503**, slightly below the CV range (0.514–0.534). With only 8 test days, the test score depends on which days were drawn and should be read together with the CV range. Table 8 gives per-class metrics and Figure 6 the confusion matrix. **Errors are almost always one band away.** Only 1.7 % of test repositories are off by two bands (low ↔ high). **The dominant error for the minority class is high → medium:** 54 % of true "high" repositories are predicted "medium". Low ↔ medium confusions are 83 % of all errors, and many of these are probably repositories near the 50-star boundary. For "high", a false negative is a popular repository the model misses (69 % of true high repositories), and a false positive is a repository flagged as high that is not (72 % of high predictions, precision 0.28). The model is therefore a weak screen for popular projects, not a detector.

<p class="caption">Table 8. Test-set metrics of the final Random Forest (n = 5,001; source: <code>05_test_classification_report.csv</code>, <code>05_test_metrics.csv</code>). AP = average precision. A random model's AP equals the class base rate.</p>

| Class | Precision | Recall | F1 | Support | AP | AP of random model |
|---|---|---|---|---|---|---|
| low | 0.839 | 0.751 | 0.793 | 3,663 | 0.871 | 0.732 |
| medium | 0.374 | 0.492 | 0.425 | 1,155 | 0.371 | 0.231 |
| high | 0.279 | 0.306 | 0.292 | 183 | 0.286 | 0.037 |
| **macro avg** | 0.497 | 0.516 | **0.503** | 5,001 | ROC-AUC (OvR macro) 0.760 | |

<figure><img src="figures/05_confusion_matrix.png" style="width:84%"><figcaption>Figure 6. Test-set confusion matrix of the final Random Forest: counts (left) and row-normalised (right, equal to recall per true class). Most errors are between adjacent bands.</figcaption></figure>

Appendix Figure C14 shows the precision–recall curves. For "high", the AP is 0.286, about 8× the base rate of 0.037: the ranking is useful, but precision stays low. Removing the reverse-causality features (dashed curves) lowers AP for every class.

**What the model relies on.** Permutation importance on the test set (Figure 7, left) is dominated by **open_issues**: shuffling it drops macro F1 by 0.128. `days_since_push`, `topics_count` and `language` add a little, and all other features are about zero or slightly negative.

Impurity importance (right) ranks size, age and description length highly, but held-out permutation does not confirm them; impurity favours continuous features with many split points. Both measures describe what the model uses, not what causes popularity.

<figure><img src="figures/05_feature_importance.png" style="width:100%"><figcaption>Figure 7. Feature importance of the final Random Forest. Left: permutation importance on the test set (drop in macro F1, mean ± std over repeats). Right: impurity importance on the training data. Orange marks reverse-causality suspects.</figcaption></figure>

**Reverse-causality analysis (pre-specified).** We retrained the same tuned Random Forest without `open_issues` and `days_since_push` (Table 9, variant b). **Macro F1 falls from 0.523 to 0.417 in CV, and from 0.503 to 0.416 on the test set.** The drop happens in every fold, and mostly through high recall (0.360 → 0.191) and medium recall (0.495 → 0.377). It is still above both baselines, so about 0.42 is a conservative estimate of what properties less likely to be consequences of popularity can predict.

**Post-hoc observation, with has_discussions.** While interpreting the Logistic Regression coefficients (Appendix Figure C7), *after* the test set had been evaluated, we noticed that `has_discussions` is another plausible reverse-causality candidate: projects often enable Discussions once they have a community. This analysis is therefore **not pre-specified**; it uses CV only, and the final model is unchanged. Removing `has_discussions` alone changes macro F1 by −0.005 (variant d), which is within fold noise. Removing it together with the two pre-specified features gives 0.408 (variant c).

<p class="caption">Table 9. Reverse-causality analysis (source: <code>05_reverse_causality_cv.csv</code>, <code>05_test_metrics.csv</code>, <code>05_posthoc_has_discussions_cv.csv</code>). Variants c and d are post-hoc and CV only.</p>

| Variant | CV macro F1 | Test macro F1 | CV recall medium | CV recall high |
|---|---|---|---|---|
| (a) all features (final model) | 0.523 ± 0.009 | 0.503 | 0.495 | 0.360 |
| (b) without open_issues, days_since_push | 0.417 ± 0.007 | 0.416 | 0.377 | 0.191 |
| (c) post-hoc: (b) and without has_discussions | 0.408 ± 0.004 | – | 0.392 | 0.158 |
| (d) post-hoc: without has_discussions only | 0.518 ± 0.006 | – | 0.491 | 0.342 |

## 7. Extension: text mining of descriptions and topics

**Question.** Into which themes do repository descriptions and topics fall, and are those themes associated with the popularity band? The analysis is in `notebooks/06_text_mining.ipynb`.

**Corpus.** Each document is the cleaned description plus the repository's topics, which were read from the raw JSON by `repo_id`; hyphenated tags are kept whole. Cleaning lowercased the text, removed URLs, emoji, digits and English stop words, and truncated the 15 longest descriptions at 1,000 characters; bigrams stay inside the description. 3,381 repositories have no text at all and 54 more have no usable token. That leaves **21,503 documents** (21,464 distinct), with a median length of only 8 tokens (Appendix Figure C10). 18 groups of identical template documents (57 repositories), such as profile-README templates, were fitted once. About 8.8 % of descriptions are probably not in English.

**Representation.** We used TF-IDF on (1, 2)-grams with `min_df = 5` (drops typos and one-off names), `max_df = 0.5` and sublinear term frequency, which gives 6,706 terms.

**Distinctive terms per band (χ²)** point to two kinds of popular repositories: the **LLM wave of 2023–24** ("llm", "prompt", "prompt-engineering", "mcp", "agents") and **curated content** ("awesome-list", "list", "roadmap"). Medium repositories are associated with research code ("cvpr", "pytorch", "diffusion", "deep-learning"); low repositories only with weak generic terms ("using", "website", "workshop"). The "high" terms rest on only 5–21 repositories each and are time-specific.

**Topic model.** We fitted NMF [6] on TF-IDF for k = 5–15 (Appendix Figure C9). Reconstruction error decreases almost linearly, with no elbow. NPMI coherence [7] peaks at k = 6 (0.134), with a local peak at k = 10 (0.118). Topic diversity stays at 0.88 or above up to k = 10.

**We chose k = 10 for interpretability**, while acknowledging that k = 6 is numerically better. At k = 6, web, React and JavaScript are merged, and PyTorch is mixed with Rust. Figure 8 shows the ten topics. One topic, "Generic tools & libraries" (35 % of documents), is a catch-all background topic. Across 5 random initialisations, the mean Jaccard overlap of the top-10 terms is about 0.75. Paper implementations, Python and API clients are stable (≥ 0.93); web front-end and React are not (about 0.5). These stability values vary slightly between re-runs because NMF with random starts is not bit-for-bit deterministic.

<figure><img src="figures/06_topic_terms.png" style="width:6.14in"><figcaption>Figure 8. NMF topics (k = 10): top-10 terms per topic; bar length is the term weight in the topic (H), on a common scale across panels. The names were assigned by the authors after inspecting terms and example documents.</figcaption></figure>

**Themes and popularity.** The share of "high" repositories is almost flat across dominant topics: 3.1 % to 4.1 %, against a corpus average of 3.9 % (Appendix Figure C15). The χ² test gives χ² = 28.7, df = 18, **p = 0.052**, Cramér's V = **0.027**, so H0 of independence is not rejected. The p-value is moreover optimistic because of day clustering. **Broad themes are not associated with the band.** What is associated is, first, *having text at all*: only 1.2 % of repositories without any text are high. Second, specific trend and niche terms, which are much finer than a topic.

**Text-only classifier** (CV on training days only). TF-IDF + Logistic Regression (balanced, C = 0.3 chosen by grid search on the same grouped folds) reaches a macro F1 of **0.377 ± 0.009** (most influential terms: Appendix Figure C11). That is above both dummies (0.281 and 0.333), but below every tabular model, including Random Forest without the reverse-causality features (0.417). The test set was not used: it had already served the pre-declared Phase 5 model, and scoring more models on it would make it a selection set.

**Limitations.** Owner-written text is optional, very short and sometimes promotional. The non-English share is only roughly estimated. One topic is a catch-all and two are unstable. Trend vocabulary such as LLM only exists in recent repositories. Popular repositories may also add more and better tags *because* they are popular.

## 8. Discussion and limitations

**Main messages.** (1) **Predictability is moderate, and about half of it is suspect.** Of the 0.19 macro-F1 gain over the stratified baseline (0.333 → 0.523 in CV), 0.106 disappears without the two reverse-causality suspects, which are more plausibly *signs* of an active, popular project than causes of popularity. (2) **Clusters are descriptive, not natural types:** they summarise maintenance and documentation patterns, the silhouette is low and the partition depends on the method. (3) **Themes are not associated with popularity;** only specific, time-bound terms and the presence of any text are. (4) Across all phases, documentation and maintenance signals go together with higher bands, while technology choice and age do not; licensing has a small association.

**Limitations.** **Sampling scope.** Only public, non-fork repositories with at least 10 stars, created 2019–2024 and drawn from 40 days. Repositories deleted or made private before collection are missing, which is survivorship bias. **Clustered design.** With 40 day clusters, p-values and row-level intervals are optimistic. We mitigated this with day-cluster bootstrap intervals and day-grouped splits. **Small test set.** 8 days and 183 "high" repositories. Test metrics for "high" are therefore uncertain. **Single snapshot.** Stars and predictors were measured at the same moment (2026-12-07), so temporal order cannot be established and no causal claim is made. **No nested CV.** Hyper-parameters were tuned on the same folds used for comparison, so CV scores are slightly optimistic. **Fixed thresholds.** Discretising stars loses information. Many errors are near the boundaries. **Multilingual text.** About 9 % or more of descriptions are not in English, and English stop words and `min_df` favour English.

## 9. Conclusion and future work

Within this population, observable characteristics predict the popularity band moderately well (test macro F1 0.50; stratified baseline 0.33 in CV), but mostly through activity indicators that may be consequences of popularity; the remaining properties reach about 0.42. Repositories form a continuum rather than distinct groups, and broad description themes are not associated with popularity.

Future work: (1) A **longitudinal design**: measure the predictors at time t and the stars at t + Δ, to separate prior properties from consequences. (2) **Regression on log(stars)**, to use the full information instead of three bands. (3) **More sampled days**, for a larger test set and more precise estimates for "high". (4) **README text and multilingual embeddings**, instead of short descriptions. (5) **Nested cross-validation**, for unbiased model comparison.

## References

<div class="refs" markdown="1">

[1] GitHub Docs. *REST API endpoints for search.* https://docs.github.com/en/rest/search/search (accessed 2026-12-21).

[2] GitHub Docs. *Rate limits for the REST API.* https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api (accessed 2026-12-21).

[3] GitHub. *GitHub Acceptable Use Policies*, sections 7 and 8. https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies (accessed 2026-12-21).

[4] Kruskal, W. H., & Wallis, W. A. (1952). Use of ranks in one-criterion variance analysis. *Journal of the American Statistical Association*, 47(260), 583–621.

[5] Newcombe, R. G. (1998). Interval estimation for the difference between independent proportions: comparison of eleven methods. *Statistics in Medicine*, 17(8), 873–890.

[6] Lee, D. D., & Seung, H. S. (1999). Learning the parts of objects by non-negative matrix factorization. *Nature*, 401, 788–791.

[7] Bouma, G. (2009). Normalized (pointwise) mutual information in collocation extraction. *Proceedings of GSCL*, 31–40.

[8] Rousseeuw, P. J. (1987). Silhouettes: a graphical aid to the interpretation and validation of cluster analysis. *Journal of Computational and Applied Mathematics*, 20, 53–65.

[9] Hubert, L., & Arabie, P. (1985). Comparing partitions. *Journal of Classification*, 2, 193–218.

[10] Ward, J. H. (1963). Hierarchical grouping to optimize an objective function. *Journal of the American Statistical Association*, 58(301), 236–244.

[11] Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research*, 12, 2825–2830.

[12] Virtanen, P., et al. (2020). SciPy 1.0: fundamental algorithms for scientific computing in Python. *Nature Methods*, 17, 261–272.

[13] Harris, C. R., et al. (2020). Array programming with NumPy. *Nature*, 585, 357–362.

[14] McKinney, W. (2010). Data structures for statistical computing in Python. *Proceedings of the 9th Python in Science Conference*, 56–61.

[15] Seabold, S., & Perktold, J. (2010). Statsmodels: econometric and statistical modeling with Python. *Proceedings of the 9th Python in Science Conference*, 92–96.

[16] Hunter, J. D. (2007). Matplotlib: a 2D graphics environment. *Computing in Science & Engineering*, 9(3), 90–95.

[17] Waskom, M. L. (2021). seaborn: statistical data visualization. *Journal of Open Source Software*, 6(60), 3021.

</div>

<div class="appendix-start"></div>

## Appendix A. Data dictionary

The full version, with sources, formulas and explanations of the flags and missing-value categories, is `docs/data_dictionary.md`. `REFERENCE_DATE` = 2026-12-07T15:32:16Z.

<p class="caption">Table A1. Columns of <code>data/processed/repos_clean.csv</code> (24,938 rows × 35 columns).</p>

| Column | Type | Unit | Source / formula | Role |
|---|---|---|---|---|
| repo_id | int | – | API `id` | identifier |
| full_name | string | – | API `full_name` (contains owner login; never published) | identifier (private) |
| sample_day | date | – | sampled creation day (from raw file name) | metadata / CV group |
| raw_file, fetched_at | string, datetime | UTC | raw file name; request time from collection log | metadata |
| created_at, pushed_at | datetime | UTC | API `created_at`, `pushed_at` | metadata (replaced by day counts) |
| size_kb | int | KB | API `size` | predictor |
| open_issues | int | count | API `open_issues_count` (issues + open PRs) | predictor (reverse-causality check) |
| topics_count | int | count | `len(topics)` | predictor |
| description_len | int | characters | `len(description or "")` | predictor |
| repo_age_days | float | days | (REFERENCE_DATE − created_at) / 1 day | predictor |
| days_since_push | float | days | (REFERENCE_DATE − pushed_at) / 1 day | predictor (reverse-causality check) |
| log_size_kb, log_open_issues | float | log | `log1p(x)` | optional predictor alternatives |
| language | string | – | API `language`; missing → `Unknown` (237 levels) | predictor (model) |
| license | string | – | API `license.spdx_id`; missing → `NoLicense`; `NOASSERTION` kept (37 levels) | predictor (model) |
| language_grp, license_grp | string | – | levels < 1 % → `Other` (19 / 8 levels) | EDA / clustering view |
| owner_type | string | – | API `owner.type` (User / Organization) | predictor |
| has_wiki, has_pages, has_discussions, archived | bool | – | API fields of the same name | predictor |
| has_license, has_description, has_topics | bool | – | license ≠ NoLicense; description_len > 0; topics_count > 0 | derived / redundant (EDA) |
| push_before_create, size_zero | bool | – | pushed_at < created_at (94); size_kb = 0 (74) | quality flag |
| stars | int | count | API `stargazers_count` | target source, never a predictor |
| forks, log_stars, log_forks | int, float | count, log | API `forks_count`; `log1p` | EDA only, never a predictor |
| description | string | text | API `description` | text (extension only) |
| star_band | category | – | low 10–49, medium 50–499, high ≥ 500 | **target** |

Fields used only in the extension: `description` and `topics` (list of tags), read from the raw JSON by `repo_id`. Fields never kept: `watchers_count` and `watchers` (a copy of stars), `subscribers_count`, `updated_at`, `score`, the owner object, `name`, `homepage`, URL fields and `node_id`.

## Appendix B. Hyper-parameter search spaces

<p class="caption">Table B1. RandomizedSearchCV search spaces (scoring = macro F1, 5 day-grouped folds; source: <code>05_search_spaces.csv</code>). The selected values are in Table 7.</p>

| Model | Parameter | Search space | Candidates |
|---|---|---|---|
| Logistic Regression | C | log-uniform [0.001, 100] | 20 |
| Random Forest | n_estimators | {200, 300, 500} | 25 |
| | max_depth | {None, 8, 12, 16, 24} | |
| | min_samples_leaf | {1, 2, 5, 10, 20} | |
| | max_features | {sqrt, log2, 0.3, 0.5} | |
| Hist. Gradient Boosting | learning_rate | log-uniform [0.01, 0.3] | 25 |
| | max_depth | {None, 3, 5, 8} | |
| | max_leaf_nodes | {15, 31, 63, 127} | |
| | l2_regularization | log-uniform [0.0001, 10] | |
| | max_iter | {100, 200, 400} | |
| Text-only TF-IDF + LR (extension) | C | {0.1, 0.3, 1, 3, 10} (grid) | 5 |

All models use `class_weight = "balanced"` and `random_state = 42`.

## Appendix C. Additional figures

<figure><img src="figures/03_bootstrap_median_age.png" style="width:70%"><figcaption>Figure C1. Bootstrap distributions of the median repository age. Day-cluster bootstrap (orange) vs row bootstrap (blue, a spike of width ≈ 0.4 days hidden under the sample-median line). The cluster bootstrap reflects the 40-day sampling design.</figcaption></figure>

<figure><img src="figures/03_categorical_language_license.png" style="width:85%"><figcaption>Figure C2. Frequencies of grouped languages and licenses. Python is the most common language (20.8 %); 41.6 % of repositories have no detected license.</figcaption></figure>

<figure><img src="figures/04_dendrogram.png" style="width:85%"><figcaption>Figure C3. Ward dendrogram on a 5,000-repository subsample (standardised numeric features).</figcaption></figure>

<figure><img src="figures/04_diagnostic_cluster_x_band.png" style="width:85%"><figcaption>Figure C4. Diagnostic only: star-band mix by k-means cluster (Cramér's V = 0.234). The target was not used for clustering.</figcaption></figure>

<figure><img src="figures/04_silhouette_diagram.png" style="width:60%"><figcaption>Figure C5. Silhouette diagram for k-means, k = 4 (the same 5,000-repository subsample).</figcaption></figure>

<figure><img src="figures/04_cluster_profile_shares.png" style="width:85%"><figcaption>Figure C6. Cluster profiles for binary and categorical attributes (shares within cluster), used for profiling only.</figcaption></figure>

<figure><img src="figures/05_lr_coefficients.png" style="width:85%"><figcaption>Figure C7. Logistic Regression coefficients per class: the 6 numeric features plus the 5 most negative and 5 most positive one-hot levels (high vs low). Signs describe conditional associations, not effects.</figcaption></figure>

<figure><img src="figures/03_scatter_age_forks_stars.png" style="width:85%"><figcaption>Figure C8. Stars against repository age (left, Spearman ρ = 0.04) and against forks (right, ρ = 0.64), log scales, with the 50 / 500 band thresholds dashed. Forks grow together with stars and are therefore never used as a predictor.</figcaption></figure>

<figure><img src="figures/06_k_selection.png" style="width:90%"><figcaption>Figure C9. Choosing k for NMF: reconstruction error, topic diversity and NPMI coherence for k = 5–15.</figcaption></figure>

<figure><img src="figures/06_corpus.png" style="width:85%"><figcaption>Figure C10. Text corpus (21,503 repositories, 21,464 distinct documents): document length in tokens (left, clipped at 60) and the 25 most frequent tokens (right).</figcaption></figure>

<figure><img src="figures/06_text_lr_coefficients.png" style="width:90%"><figcaption>Figure C11. Text-only Logistic Regression: terms with the largest positive and negative coefficients for the "high" and "low" classes (associations in this sample).</figcaption></figure>

<figure><img src="figures/04_cluster_profiles.png" style="width:95%"><figcaption>Figure C12. Cluster profiles (k-means, k = 4): cell text is the cluster median on the original scale, and colour is the standardised median relative to all repositories.</figcaption></figure>

<figure><img src="figures/03_dist_stars.png" style="width:6.06in"><figcaption>Figure C13. Distribution of stars on the raw scale (top) and the log1p scale (bottom): histogram, box plot and normal Q-Q plot (black line = normal reference). Even after the log transform the distribution is right-skewed and truncated at 10 stars by the population definition.</figcaption></figure>

<figure><img src="figures/05_pr_curves.png" style="width:6.08in"><figcaption>Figure C14. One-vs-rest precision–recall curves on the test set for the Random Forest with all features (a, solid) and without open_issues and days_since_push (b, dashed). The dotted line is a random model, whose AP equals the class base rate; the lower-right panel lists the AP values.</figcaption></figure>

<figure><img src="figures/06_topic_high_share.png" style="width:80%"><figcaption>Figure C15. Share of "high" repositories by dominant topic (χ² = 28.7, df = 18, p = 0.052, Cramér's V = 0.027). Dashed line: all corpus repositories (3.9 %). Dotted line: repositories without any text, excluded from the corpus (1.2 %).</figcaption></figure>

## Appendix D. Environment and package versions

Versions were measured at documentation time (2026-12-21) and are assumed unchanged since collection (2026-12-07). `RANDOM_STATE = 42` everywhere.

<p class="caption">Table D1. Software environment (source: <code>docs/collection_summary.md</code>).</p>

| Package | Version | Package | Version |
|---|---|---|---|
| Python | 3.11.1 | scikit-learn [11] | 1.9.0 |
| pandas [14] | 2.3.2 | statsmodels [15] | 0.15.0 |
| numpy [13] | 2.3.2 | matplotlib [16] | 3.10.6 |
| scipy [12] | 1.17.1 | seaborn [17] | 0.13.2 |
| requests | 2.32.3 | nbformat / nbconvert | 5.10.4 / 7.17.1 |

OS: Windows 11. Run order and approximate run times: `README.md`.
