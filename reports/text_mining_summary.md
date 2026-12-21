# Text mining summary — Phase 6 extension (`notebooks/06_text_mining.ipynb`)

**Question:** into which themes do repository descriptions and topics fall, and are these themes associated with the popularity band?
Figures: `reports/figures/06_*.png`, tables: `reports/tables/06_*.csv`. No new packages were needed (coherence = NPMI computed directly, since gensim is not installed).

## Corpus
- Document = cleaned description + topics (topics joined from the raw JSON by repo_id; hyphenated tags kept whole). Lowercased, URLs/emoji/digits removed, English stop words removed.
  Bigrams are formed only inside the description.
- 15 descriptions truncated at 1,000 characters. **3,381 repos** have no description and no topics, and 54 more have no usable token. Both groups are excluded from topic analysis.
- **21,503 repos** in the corpus, 21,464 distinct documents. 18 groups of identical (template) documents cover 57 repos; 39 copies were removed for fitting, but all repos get topic weights.
- Median document length 8 tokens (90th percentile 19). TF-IDF vocabulary: 6,706 terms (1,153 bigrams).
- About **8.8 %** of descriptions are likely non-English (heuristic: > 30 % non-ASCII letters). This is a limitation.

## TF-IDF
(1, 2)-grams, min_df = 5 (drops typos and one-off names), max_df = 0.5 (safeguard against ubiquitous terms), sublinear_tf. Fit on distinct documents.
Most distinctive terms (χ², band vs rest): **high:** llm, prompt, prompt-engineering, mcp, agents, ai, webassembly, infosec, list, awesome-list, roadmap. **medium:** cvpr, pytorch, diffusion,
deep-learning, robotics. **low:** generic words (using, website, site, workshop, materials), with much weaker χ².

## Choice of k (NMF on TF-IDF, k = 5…15)
| k | reconstruction error | diversity | NPMI (mean) |
|---|---|---|---|
| 5 | 140.66 | 0.900 | 0.126 |
| 6 | 140.47 | 0.883 | 0.134 |
| 7 | 140.28 | 0.900 | 0.122 |
| 8 | 140.09 | 0.925 | 0.107 |
| 9 | 139.92 | 0.911 | 0.092 |
| 10 | 139.76 | 0.890 | 0.118 |
| 11 | 139.59 | 0.873 | 0.099 |
| 12 | 139.43 | 0.850 | 0.088 |
| 13 | 139.27 | 0.854 | 0.085 |
| 14 | 139.10 | 0.843 | 0.071 |
| 15 | 138.95 | 0.827 | 0.055 |

Reconstruction error has no elbow (almost linear). NPMI is highest at k = 6 and has a local peak at k = 10, and diversity stays ≥ 0.89 up to k = 10. **Chosen k = 10**: close to the best
coherence and diversity, and much more interpretable than k = 6, which merges web/React/JS and mixes PyTorch with Rust. This is a judgement call.

## Topics (k = 10)
| # | name | top terms | repos (%) | high % | NPMI | stability (Jaccard) |
|---|---|---|---|---|---|---|
| 0 | Web front-end (HTML/CSS/JS) | javascript, html, css, js, web, vue, website, html css | 1,013 (4.7%) | 3.8 | 0.21 | 0.46 |
| 1 | Python packages & tools | python, package, django, python package, python library, bot, machine-learning, python implementation | 1,195 (5.6%) | 3.8 | -0.34 | 0.93 |
| 2 | Research code releases | code, source, source code, paper, open, open source, code paper, repository | 1,093 (5.1%) | 3.8 | 0.25 | 0.90 |
| 3 | Paper implementations (PyTorch) | implementation, pytorch, pytorch implementation, official, paper, official implementation, network, protocol | 894 (4.2%) | 4.0 | 0.05 | 0.96 |
| 4 | Mobile apps (Android/iOS/Flutter) | android, app, flutter, ios, kotlin, dart, java, android app | 1,473 (6.9%) | 4.0 | 0.17 | 0.78 |
| 5 | API clients & wrappers | api, client, rest, wrapper, rest api, golang, api client, nodejs | 876 (4.1%) | 3.3 | 0.14 | 0.93 |
| 6 | Machine & deep learning | learning, data, machine, deep, machine learning, using, deep learning, machine-learning | 2,772 (12.9%) | 3.9 | 0.30 | 0.71 |
| 7 | Generic tools & libraries (catch-all) | library, rust, simple, tool, plugin, game, using, based | 7,525 (35.0%) | 4.1 | 0.02 | 0.85 |
| 8 | React / TypeScript ecosystem | react, typescript, native, nextjs, reactjs, react native, component, template | 1,123 (5.2%) | 3.9 | 0.24 | 0.53 |
| 9 | Open-source & Hacktoberfest projects | project, hacktoberfest, repository, github, website, open, hacktoberfest-accepted, documentation | 2,251 (10.5%) | 3.1 | 0.15 | 0.61 |

Stability across 5 random initializations: mean matched Jaccard of top-10 terms = **0.76**. Paper implementations, Python, API clients and research code are stable. Web front-end and React
are not (their boundary moves). "Generic tools & libraries" is a catch-all background topic. 1,288 corpus repos contain no vocabulary term and get no topic.

## Association with popularity
- Share of "high" by dominant topic: **3.1 % – 4.1 %** (corpus average 3.9 %).
- χ² = 28.7, df = 18, p = 0.052, so H0 is **not rejected** at α = 0.05. **Cramér's V = 0.027** (negligible). Repos are clustered in 40 days, so the p-value is optimistic, which strengthens the "no association" reading.
- **Broad themes are not associated with the popularity band.** What is associated: having text at all (repos without text: 1.2 % high), and specific niche/trend terms
  (LLM/AI wave, curated lists, roadmaps). These are finer than a topic.

## Supervised check (text only, CV on training days, test set not used)
| model (CV, training days) | macro F1 | weighted F1 | recall low | recall medium | recall high |
|---|---|---|---|---|---|
| Dummy (most_frequent) | 0.281 ± 0.001 | 0.615 | 1.000 | 0.000 | 0.000 |
| Dummy (stratified) | 0.333 ± 0.006 | 0.593 | 0.737 | 0.235 | 0.029 |
| Text only: TF-IDF + LR (C = 0.3) | 0.377 ± 0.009 | 0.588 | 0.640 | 0.325 | 0.300 |
| Phase 5 tabular LogisticRegression | 0.468 ± 0.007 | 0.657 | 0.705 | 0.375 | 0.710 |
| Phase 5 tabular RandomForest | 0.523 ± 0.009 | 0.697 | 0.761 | 0.495 | 0.360 |
| Phase 5 RF without open_issues, days_since_push | 0.417 ± 0.007 | 0.634 | 0.718 | 0.377 | 0.191 |

- TF-IDF + LogisticRegression(class_weight = "balanced", C = 0.3, chosen by GridSearchCV on the same grouped folds): **macro F1 = 0.377**. That is above the dummies, but below all Phase 5 tabular models,
  including RF without the reverse-causality features.
- Terms pushing towards **high**: adding, bert, chatgpt, city, components, install, interview, jellyfin, linux, list. Away from high: api, app, building, example, game, image, module, mysql, project, script.
- Terms pushing towards **low**: api, application, files, game, image, mod, project, provider, robot, script. Away from low: awesome, chatgpt, components, cvpr, deep-learning, exploit, gpt, hyprland, jellyfin, linux.
- **Why no test set:** the test set was used once for the pre-declared Phase 5 model. Scoring more models on it would turn it into a selection set. This extension is exploratory, and
  grouped CV on the training days is directly comparable with the Phase 5 CV numbers.

## Limitations
- Owner-written, optional, very short text. 13.6 % of repos have none, and about 9 %+ are non-English (crude heuristic; English stop words; min_df favours English tags).
- Templates (profile READMEs, Hacktoberfest) were de-duplicated for fitting. Spam was truncated. The hacktoberfest tag remains an event artefact inside one topic.
- k = 10 is a judgement call (k = 6 is numerically best). There is one catch-all topic, and two topics are unstable.
- Trend terms (LLM, MCP) are time-specific: their link to "high" may reflect a hype period.
- **Correlational only:** no claim that a theme or word causes popularity. Popular repos may also add more and better tags (reverse direction).
