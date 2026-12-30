"""Build webapp/static/data.json: every number the web interface shows, taken from reports/tables and the clean data.

Only aggregates, anonymous PCA coordinates and feature rows of the public sample are written
(no repo_id, no full_name, no description). Run from the project root after notebooks 02-06:

    python webapp/build_data.py
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import RANDOM_STATE, load_clean, load_csv, load_spec  # noqa: E402

TAB = ROOT / "reports" / "tables"
OUT = ROOT / "webapp" / "static" / "data.json"
BANDS = ["low", "medium", "high"]
LOG_COLS = ["size_kb", "open_issues", "topics_count", "description_len"]
K = 4                  # chosen in notebook 04
N_POINTS = 1500        # PCA points sent to the browser


def table(name, **kw):
    return pd.read_csv(TAB / f"{name}.csv", **kw)


def clusters(df, numeric):
    """Refit the notebook 04 clustering (same data, seed and settings) to get centroids and PCA axes."""
    x = df[numeric].astype(float).copy()
    x[LOG_COLS] = np.log1p(x[LOG_COLS])
    scaler = StandardScaler().fit(x.to_numpy())
    z = scaler.transform(x.to_numpy())
    km = KMeans(n_clusters=K, n_init=10, random_state=RANDOM_STATE).fit(z)
    pca = PCA(n_components=2, random_state=RANDOM_STATE).fit(z)
    profile = table("04_cluster_profiles")
    # the interface must describe exactly the clusters of the report
    assert np.bincount(km.labels_).tolist() == profile["n"].tolist(), "clusters differ from reports/tables/04_cluster_profiles.csv"

    bands = table("04_diagnostic_cluster_x_band_rowpct")
    groups = []
    for i, r in profile.iterrows():
        groups.append({
            "name": r["name"], "n": int(r["n"]), "pct": r["pct"],
            "medians": {c: float(r[f"median_{c}"]) for c in numeric},
            "org": r["share_Organization"] * 100, "no_license": r["share_NoLicense"] * 100,
            "bands": [float(bands.loc[i, b]) for b in BANDS]})
    pick = np.random.default_rng(RANDOM_STATE).choice(len(z), N_POINTS, replace=False)
    xy = pca.transform(z[pick])
    return {
        "numeric": numeric, "log_cols": LOG_COLS,
        "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
        "centroids": km.cluster_centers_.tolist(),
        "pca": pca.components_.tolist(), "pca_mean": pca.mean_.tolist(),
        "explained": (pca.explained_variance_ratio_ * 100).round(1).tolist(),
        "groups": groups, "silhouette": float(table("04_kmeans_k_scan", index_col="k").loc[K, "silhouette"]),
        "points": [[round(float(a), 2), round(float(b), 2), int(c)] for (a, b), c in zip(xy, km.labels_[pick])],
    }


def main():
    spec = load_spec(ROOT)
    df = load_clean(ROOT, with_split=True)
    numeric, categorical = spec["numeric"], spec["categorical_model"]
    features = numeric + categorical

    days = df.groupby("sample_day").agg(n=("repo_id", "size"), split=("split", "first")).reset_index()

    # examples: rows of the public sample that belong to the TEST days, so the model has never seen them
    sample = load_csv(ROOT / "data" / "sample" / "repos_clean_sample.csv")
    test_ids = set(df.loc[df["split"] == "test", "repo_id"])
    sample = sample[sample["repo_id"].isin(test_ids)]
    examples = json.loads(sample[features + ["star_band", "stars"]].to_json(orient="records"))

    cv = table("05_cv_comparison")
    imp = table("05_importance_comparison", index_col=0)
    test = table("05_test_metrics", index_col=0)
    test.columns = ["all", "without_rc", "cv_mean", "cv_min", "cv_max"]
    topics = table("06_topics").merge(table("06_topic_x_band_rowpct"), left_on="name", right_on="topic_name", validate="one_to_one")
    assert len(topics) == 10 and (topics["n_repos"] == topics["n"]).all()

    # same test as notebook 06 (theme x band), recomputed from its count table
    counts = table("06_topic_x_band_counts", index_col=0).to_numpy()
    chi2, p_value, _, _ = chi2_contingency(counts)

    data = {
        "n": len(df), "n_train": int((df["split"] == "train").sum()), "n_folds": len(table("05_cv_folds")),
        "theme_test": {"p": float(p_value), "cramers_v": float(np.sqrt(chi2 / counts.sum() / (min(counts.shape) - 1)))}, "reference_date": spec["reference_date"],
        "band_counts": [int((df["star_band"] == b).sum()) for b in BANDS],
        "days": days.values.tolist(),
        "medians_by_band": {c: [float(v) for v in r] for c, r in
                            table("03_medians_by_band", index_col=0).loc[numeric, BANDS].iterrows()},
        "ranges": {c: [float(df[c].min()), float(df[c].quantile(.99)), float(df[c].max())] for c in numeric},
        "levels": {c: df[c].value_counts().index.tolist() for c in ["language", "license"]},
        "cluster": clusters(df, numeric),
        "cv": [{"model": r["model"], "mean": r["f1_macro_mean"], "min": r["f1_macro_min"], "max": r["f1_macro_max"],
                "recall": [r[f"recall_{b}"] for b in BANDS]} for _, r in cv.iterrows()],
        "confusion": table("05_test_confusion_counts", index_col=0).to_numpy().tolist(),
        "test": {m: test.loc[m, ["all", "without_rc"]].tolist() for m in ["f1_macro", "accuracy", "recall_low", "recall_medium", "recall_high"]},
        "importance": [[f, r["perm_importance_mean"], r["perm_importance_std"]] for f, r in imp.iterrows()],
        "topics": [{"name": r["name"], "terms": ", ".join(r["top15_terms"].split(", ")[:5]), "n": int(r["n_repos"]), "high": float(r["high"])}
                   for _, r in topics.iterrows()],
        "examples": examples,
    }
    OUT.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1024:.0f} KB, {len(examples)} unseen examples, {len(days)} days")


if __name__ == "__main__":
    main()
