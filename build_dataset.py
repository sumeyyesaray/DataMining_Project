"""
Flatten raw Search API pages into one table (no cleaning decisions here - that is Phase 2).

Output: data/interim/repos_flat.csv
"""
import datetime as dt
import json
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw")
LOG_FILE = RAW_DIR / "collection_log.csv"
OUT = Path("data/interim/repos_flat.csv")
MAX_RESULTS = 1000
MIN_WINDOW_SEC = 60

# star bands fixed BEFORE looking at the data (disclose in the proposal)
BANDS = [(10, 49, "low"), (50, 499, "medium"), (500, float("inf"), "high")]


def star_band(stars):
    for lo, hi, name in BANDS:
        if lo <= stars <= hi:
            return name
    return None


def window_seconds(tag):
    a, b = tag.split("-")
    t0 = dt.datetime.strptime(a, "%H%M%S")
    t1 = dt.datetime.strptime(b, "%H%M%S")
    return (t1 - t0).total_seconds()


def leaf_files():
    """Keep only pages of windows that were NOT split further (avoids double counting)."""
    files = sorted(RAW_DIR.glob("*_*_p*.json"))
    keep = []
    for f in files:
        day, tag, _ = f.stem.split("_")
        p1 = RAW_DIR / f"{day}_{tag}_p01.json"
        total = json.loads(p1.read_text(encoding="utf-8")).get("total_count", 0)
        was_split = total > MAX_RESULTS and window_seconds(tag) > MIN_WINDOW_SEC
        if not was_split:
            keep.append(f)
    return keep


def fetch_times():
    if not LOG_FILE.exists():
        return {}
    log = pd.read_csv(LOG_FILE)
    log = log[log["status"].astype(str) == "200"]   # status may also hold "Timeout" etc.
    return dict(zip(log["file"], log["utc_time"]))


def main():
    times = fetch_times()
    rows = []
    for f in leaf_files():
        sample_day = f.name.split("_")[0]
        for it in json.loads(f.read_text(encoding="utf-8")).get("items", []):
            lic = it.get("license") or {}
            rows.append({
                # identifiers / metadata (NOT predictors)
                "repo_id": it["id"],
                "full_name": it["full_name"],
                "sample_day": sample_day,
                "raw_file": f.name,
                "fetched_at": times.get(f.name),
                # numeric predictors (raw; age/push features are derived in Phase 2)
                "size_kb": it.get("size"),
                "open_issues": it.get("open_issues_count"),   # includes open PRs
                "topics_count": len(it.get("topics") or []),
                "description_len": len(it.get("description") or ""),
                "created_at": it.get("created_at"),
                "pushed_at": it.get("pushed_at"),
                # categorical predictors
                "language": it.get("language"),
                "license": lic.get("spdx_id"),
                "owner_type": it["owner"]["type"],
                "has_wiki": it.get("has_wiki"),
                "has_pages": it.get("has_pages"),
                "has_discussions": it.get("has_discussions"),
                "archived": it.get("archived"),
                # text (kept for a possible text-mining extension)
                "description": it.get("description"),
                # outcome (target source) - forks kept only for EDA, NOT a predictor
                "stars": it["stargazers_count"],
                "forks": it.get("forks_count"),
            })
    df = pd.DataFrame(rows)
    df["star_band"] = df["stars"].map(star_band)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"{len(df)} rows, {df['repo_id'].duplicated().sum()} duplicate ids -> {OUT}")
    print(df["star_band"].value_counts(dropna=False))


if __name__ == "__main__":
    main()
