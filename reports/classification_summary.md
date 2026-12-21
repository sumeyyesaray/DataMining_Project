# Classification summary — Phase 5 (`notebooks/05_classification.ipynb`)

**Task:** predict star_band (low 10–49 / medium 50–499 / high 500+) from repo properties. Train = 32 days (19,937 repos), test = 8 days (5,001 repos), split by day.
No outcome variables (stars, forks, log_stars, log_forks) or cluster labels are used as features (asserted).

## Setup
- **Features:** 6 numeric (log1p for size_kb, open_issues, topics_count, description_len; repo_age_days and days_since_push raw) + 7 categorical
  (raw language and license, owner_type, has_wiki, has_pages, has_discussions, archived).
- **Pipeline (fit on training folds only):** SimpleImputer(median) → log1p → StandardScaler; OneHotEncoder(min_frequency = 0.01, handle_unknown = "infrequent_if_exist").
- **Imbalance:** class_weight = "balanced" (no SMOTE, so no synthetic repos and no extra randomness).
- **Validation:** StratifiedGroupKFold(5, shuffle, random_state = 42), groups = sample_day, for both CV and RandomizedSearchCV. Main metric: macro F1.
- SVM was not used (too slow at this size).

## Best hyper-parameters (RandomizedSearchCV, scoring = f1_macro)
| model | best CV macro F1 | best parameters |
|---|---|---|
| LogisticRegression | 0.468 | C=0.42052 |
| RandomForest | 0.523 | n_estimators=500, min_samples_leaf=2, max_features=sqrt, max_depth=None |
| HistGradientBoosting | 0.508 | l2_regularization=0.72648, learning_rate=0.01966, max_depth=8, max_iter=400, max_leaf_nodes=63 |

## Model comparison (5-fold grouped CV on the training days)
| model | macro F1 (mean ± std) | min–max | weighted F1 | recall low | recall medium | recall high | fit time (s) |
|---|---|---|---|---|---|---|---|
| Dummy (most_frequent) | 0.281 ± 0.001 | 0.280–0.283 | 0.615 | 1.000 | 0.000 | 0.000 | 0.1 |
| Dummy (stratified) | 0.333 ± 0.006 | 0.325–0.342 | 0.593 | 0.737 | 0.235 | 0.029 | 0.1 |
| LogisticRegression | 0.468 ± 0.007 | 0.459–0.477 | 0.657 | 0.705 | 0.375 | 0.710 | 0.2 |
| RandomForest | 0.523 ± 0.009 | 0.514–0.534 | 0.697 | 0.761 | 0.495 | 0.360 | 6.0 |
| HistGradientBoosting | 0.508 ± 0.003 | 0.503–0.511 | 0.681 | 0.730 | 0.491 | 0.418 | 6.8 |

**Selected: RandomForest.** It beats HistGradientBoosting in every fold. Fold std ≤ 0.009. Accuracy is misleading: the "always low" baseline has the highest accuracy (0.729).
CV scores of tuned models are slightly optimistic (tuned on the same folds, no nested CV).

## Reverse-causality check (CV, same tuned RandomForest)
| metric (CV mean) | (a) all | (b) without RC | b − a |
|---|---|---|---|
| f1_macro | 0.523 | 0.417 | -0.106 |
| f1_weighted | 0.697 | 0.634 | -0.063 |
| accuracy | 0.684 | 0.620 | -0.065 |
| recall_low | 0.761 | 0.718 | -0.042 |
| recall_medium | 0.495 | 0.377 | -0.118 |
| recall_high | 0.360 | 0.191 | -0.169 |

Removing open_issues and days_since_push costs about 0.11 macro F1 in **every** fold, mostly through "high" and "medium" recall. A conservative estimate of what
*prior* repo properties can predict is ≈ 0.42 macro F1. That is still above the baselines (0.28 / 0.33).

## Test set (evaluated once)
| metric | (a) all features | (b) without RC | CV (a) mean [min–max] |
|---|---|---|---|
| f1_macro | 0.503 | 0.416 | 0.523 [0.514–0.534] |
| f1_weighted | 0.689 | 0.631 | 0.697 [0.693–0.701] |
| accuracy | 0.675 | 0.615 | 0.684 [0.679–0.691] |
| recall_low | 0.751 | 0.717 | 0.761 [0.750–0.768] |
| recall_medium | 0.492 | 0.355 | 0.495 [0.485–0.506] |
| recall_high | 0.306 | 0.219 | 0.360 [0.331–0.417] |
| roc_auc_ovr_macro | 0.760 | 0.655 | – |
| AP_low | 0.871 | 0.814 | – |
| AP_medium | 0.371 | 0.266 | – |
| AP_high | 0.286 | 0.126 | – |

Confusion matrix (row % = recall per true class, counts in brackets):

| true \ predicted | low | medium | high |
|---|---|---|---|
| low | 75.1% (2,752) | 23.3% (853) | 1.6% (58) |
| medium | 43.3% (500) | 49.2% (568) | 7.5% (87) |
| high | 15.3% (28) | 54.1% (99) | 30.6% (56) |

- Test macro F1 **0.503** is slightly below the CV range. With only 8 test days, it should be read together with the CV range.
- Errors are almost all one band away. Only 1.7 % of test repos are off by two bands (low↔high). More than half of the true "high" repos are predicted "medium".
- AP for "high" is 0.286 vs 0.037 for a random model: useful ranking, but low precision.
- Version (b) without RC features: test macro F1 **0.416**, matching its CV value.

## Post-hoc (exploratory) — also removing has_discussions
**This analysis is post-hoc.** The idea came up while interpreting the Logistic Regression coefficients, i.e. **after the test set had been evaluated**.
It is therefore reported as exploratory, run on **cross-validation only (training days, test set not used)**, and the **final model is unchanged** (RandomForest, all features).

| variant (CV, training days only) | macro F1 | Δ vs (a) | Δ vs (b) | recall medium | recall high |
|---|---|---|---|---|---|
| (a) all features | 0.523 ± 0.009 | +0.000 | +0.106 | 0.495 | 0.360 |
| (b) − open_issues, days_since_push | 0.417 ± 0.007 | -0.106 | +0.000 | 0.377 | 0.191 |
| (c) − open_issues, days_since_push, has_discussions | 0.408 ± 0.004 | -0.115 | -0.009 | 0.392 | 0.158 |
| (d) − has_discussions only | 0.518 ± 0.006 | -0.005 | +0.101 | 0.491 | 0.342 |

Per-fold Δ macro F1, (c) − (b): -0.021, -0.012, -0.004, -0.006, +0.000. Per-fold Δ, (d) − (a): -0.007, -0.018, -0.010, +0.010, -0.000.
has_discussions adds little once the other features are present (−0.005 alone, within fold noise). Removing it together with the two pre-registered features moves the
conservative estimate from ≈ 0.42 to ≈ 0.41 macro F1.

## What the model relies on (association, not cause)
| feature | permutation importance (test, Δ macro F1) | RF impurity importance |
|---|---|---|
| open_issues | 0.1285 ± 0.0077 | 0.220 |
| days_since_push | 0.0108 ± 0.0048 | 0.156 |
| topics_count | 0.0061 ± 0.0042 | 0.064 |
| language | 0.0045 ± 0.0045 | 0.097 |
| has_discussions | 0.0020 ± 0.0031 | 0.036 |
| owner_type | 0.0010 ± 0.0040 | 0.021 |
| size_kb | -0.0005 ± 0.0020 | 0.116 |
| archived | -0.0008 ± 0.0014 | 0.010 |
| has_pages | -0.0014 ± 0.0012 | 0.014 |
| has_wiki | -0.0031 ± 0.0024 | 0.016 |
| repo_age_days | -0.0076 ± 0.0033 | 0.103 |
| license | -0.0085 ± 0.0062 | 0.056 |
| description_len | -0.0095 ± 0.0058 | 0.092 |

- open_issues dominates permutation importance. days_since_push, topics_count and language add a little, and the rest is ≈ 0 or slightly negative on the test days.
- RF impurity importance over-rates continuous features (size_kb, repo_age_days, description_len). Permutation importance on held-out data does not confirm them.
- Logistic Regression: open_issues (+), days_since_push (−), topics_count (+) for "high". language = Unknown (content repos such as lists and guides) is positive conditional on low activity.
  has_discussions is another reverse-causality candidate.

## Limitations
- **Reverse causality:** the strongest predictors (open_issues, days_since_push, has_discussions) can be *effects* of popularity. The model describes association in a single
  snapshot and supports no causal claims.
- **Small test set:** 8 days and 183 "high" repos, so per-class test metrics for "high" are uncertain.
- **Selection bias:** hyper-parameters were tuned on the same CV folds used for the comparison (no nested CV).
- **Fixed band thresholds** turn a continuous count into classes. Many errors are near-boundary repos. A regression on log(stars) would use this information.
- **Population:** ≥ 10-star, non-fork repos from 40 sampled days (2019–2024), collected on 2026-12-07. Results may not transfer to other periods or to low-star repos.
- Default decision rule (argmax). The threshold for "high" could be tuned for a specific use, but only on training/validation data.
