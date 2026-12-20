"""Shared helpers for all notebooks: project paths and NA-safe CSV loading.

Why a safe loader: pandas' default `read_csv` turns strings such as "None", "NA", "null" or "nan"
into NaN. That silently destroys real category levels (e.g. a license level called "None") and real
descriptions (a repo described as "NA"). Here only truly empty cells become missing.
"""
import json
from pathlib import Path

import pandas as pd

RANDOM_STATE = 42


def project_root(start=None):
    """Folder that contains data/ (works from the project root or from notebooks/)."""
    p = Path(start or Path.cwd()).resolve()
    for cand in [p, *p.parents]:
        if (cand / "data").is_dir() and (cand / "src").is_dir():
            return cand
    raise FileNotFoundError("project root (with data/ and src/) not found")


def load_csv(path, **kwargs):
    """read_csv where only empty cells are NaN; strings like 'None'/'NA' stay text."""
    return pd.read_csv(path, keep_default_na=False, na_values=[""], **kwargs)


def load_spec(root=None):
    root = root or project_root()
    return json.loads((root / "data" / "processed" / "feature_spec.json").read_text(encoding="utf-8"))


def load_clean(root=None, with_split=False):
    """Processed data set with checked categorical levels; optionally joined with split.csv."""
    root = root or project_root()
    spec = load_spec(root)
    df = load_csv(root / "data" / "processed" / "repos_clean.csv")
    cats = spec["categorical"] + spec["raw_category"]
    assert df[cats].isna().sum().sum() == 0, "missing values in categorical columns after loading"
    assert (df["license"] == "NoLicense").sum() == (~df["has_license"]).sum(), "license level lost on load"
    if with_split:
        split = load_csv(root / "data" / "processed" / "split.csv")
        df = df.merge(split, on="repo_id", how="left", validate="one_to_one")
        assert df["split"].notna().all()
    return df
