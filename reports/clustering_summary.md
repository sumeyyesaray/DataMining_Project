# Clustering summary — Phase 4 (`notebooks/04_clustering.ipynb`)

**Question:** do repos fall into meaningful groups based on their properties? Unsupervised: star_band, stars, forks, log_stars and log_forks were **not** in the clustering matrix.
Figures: `reports/figures/04_*.png`, tables: `reports/tables/04_*.csv` (profiles: `04_cluster_profiles.csv`).

## Setup
- **Features (distance):** 6 numeric predictors. log1p for size_kb, open_issues, topics_count and description_len (right-skewed). repo_age_days and days_since_push
  are used raw (symmetric; log1p would distort them). StandardScaler, Euclidean distance. All 24,938 repos (no labels used).
- **Profiling only:** language_grp, license_grp, owner_type (one-hot would dominate the distance) and the booleans has_wiki, has_pages, has_discussions, archived.
- **Why booleans are excluded:** standardized rare 0/1 flags dominate the distance (a "1" in archived becomes z ≈ 3.7). With them included, the best k was 7
  (silhouette 0.210), and 4 of its clusters were simply "archived", "has Discussions", "has Pages" and "no wiki". This was decided together with the project owner.

## Choice of k (k-means, n_init = 10, k = 2…10)
| k | silhouette | inertia |
|---|---|---|
| 2 | 0.177 | 121,459 |
| 3 | 0.202 | 102,169 |
| 4 | 0.213 | 87,711 |
| 5 | 0.212 | 78,019 |
| 6 | 0.206 | 72,192 |
| 7 | 0.199 | 67,655 |
| 8 | 0.200 | 63,644 |
| 9 | 0.199 | 60,369 |
| 10 | 0.192 | 57,263 |

The elbow is **not clear** (a smooth decrease). The silhouette peaks at **k = 4 (0.213)**, with k = 5 practically tied. All silhouettes are < 0.25 ("no substantial structure").
**Chosen k = 4:** highest silhouette, parsimonious, every cluster ≥ 14 %, clear profiles. Caveat: k = 5 is more reproducible across methods:

| k | silhouette | ARI k-means vs Ward | ARI Standard vs Robust |
|---|---|---|---|
| 3 | 0.202 | 0.309 | 0.494 |
| 4 | 0.213 | 0.289 | 0.756 |
| 5 | 0.212 | 0.518 | 0.824 |
| 6 | 0.206 | 0.605 | 0.559 |

## Clusters (medians on original scale)
| # | name | n (%) | size_kb | open_issues | topics | descr_len | age_days | days_since_push | org | no license | archived |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | Active, maintained projects | 5,329 (21.4%) | 5,654 | 11 | 3 | 59 | 2,386 | 447 | 43% | 23% | 8% |
| 0 | Younger, quiet repos | 7,876 (31.6%) | 1,161 | 0 | 0 | 61 | 1,489 | 778 | 23% | 37% | 6% |
| 1 | Old, dormant small repos | 8,147 (32.7%) | 412 | 0 | 0 | 54 | 2,478 | 1,972 | 16% | 49% | 8% |
| 3 | Undocumented repos (no description, no topics) | 3,586 (14.4%) | 880 | 0 | 0 | 0 | 1,894 | 1,334 | 25% | 62% | 4% |

- **Active, maintained projects:** large, many issues and topics, recently pushed. More often organisation-owned and licensed.
- **Younger, quiet repos:** about 4 years old, no issues, few topics, normal description.
- **Old, dormant small repos:** oldest, not pushed for about 5 years, small. Half unlicensed.
- **Undocumented repos:** no description and no topics. Most often unlicensed and with unknown language.
- Language mixes are broadly similar (Python 18–22 % in every cluster; the active cluster has a bit more TypeScript), so the clusters are mainly about **maintenance and documentation**, not technology.

## Second method and projection
- **Ward hierarchical** (5,000-repo subsample, Euclidean): ARI with k-means = **0.289**. Agreement is good for "undocumented" and "active", poor for the young/old split.
- **PCA:** PC1 (28.5 %) ≈ activity/richness (size, issues, topics, description vs days since push). PC2 (21.9 %) ≈ age + documentation. PC1 + PC2 = 50.4 %,
  so half of the variance is not visible in the 2-D plot. The clusters touch without gaps.

## Stability
| comparison | ARI |
|---|---|
| 5 seeds, pairwise (min) | 0.997 |
| 5 seeds, pairwise (mean) | 0.999 |
| StandardScaler vs RobustScaler | 0.756 |
| numeric only vs numeric + booleans (k = 4) | 0.501 |
| k-means vs Ward (5,000 subsample, k = 4) | 0.289 |

Seeds give the same result, and the scaler choice changes about 10 % of the assignments. The algorithm choice matters most.
**A clustering algorithm always returns a partition. Reproducibility does not prove that natural groups exist.**

## Diagnostic only – target not used in clustering
Cramér's V (cluster × star_band) = **0.234**.

| cluster | low % | medium % | high % |
|---|---|---|---|
| 0: Younger, quiet repos | 76.2 | 22.0 | 1.8 |
| 1: Old, dormant small repos | 81.1 | 18.2 | 0.7 |
| 2: Active, maintained projects | 48.4 | 40.1 | 11.5 |
| 3: Undocumented repos (no description, no topics) | 83.9 | 15.0 | 1.1 |

The "active" cluster holds most "high" repos, but it is defined largely by open_issues and days_since_push (reverse-causality suspects).

## Conclusion and limitations
- **Answer to the research question:** repos do **not** form sharply separated natural groups (silhouette ≈ 0.21, k-means vs Ward ARI 0.289).
  The k = 4 partition is a reproducible and interpretable *description* of a continuum. Two segments are robust: undocumented repos and active projects.
- Results depend on feature choice (booleans in/out: ARI 0.50), scaling (ARI 0.756) and algorithm. k = 4 vs 5 is a judgement call.
- Euclidean k-means prefers convex, similar-sized clusters. Discrete features (description_len = 0, many zero counts) create artificial "islands".
- Hierarchical clustering only on a 5,000 subsample (memory). About 4.5 % of the subsample has a negative silhouette.
- Population: ≥ 10-star, non-fork repos from 40 sampled days, measured at one point in time.
