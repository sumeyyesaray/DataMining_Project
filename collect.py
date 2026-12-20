"""
Phase 1 - GitHub repository collector (Search API).

Population : public, non-fork GitHub repos with >= 10 stars, created 2019-01-01 .. 2024-12-31
Sampling   : N random creation days (fixed seed); for each day, ALL matching repos are fetched
             (paginated). Sampling whole days avoids "best match" ranking bias inside a day.
             The Search API returns at most 1000 results per query, so a day whose total_count
             exceeds 1000 is split recursively into smaller time windows until each fits.
Output     : data/raw/<day>_<window>_p<page>.json  (untouched API responses, cached)
             data/raw/collection_log.csv          (timestamp, query, status, items, rate-limit info)

Usage:
    export GITHUB_TOKEN=ghp_xxx      # never commit the token
    python collect.py --days 40 --seed 42
"""
import argparse
import csv
import datetime as dt
import json
import os
import random
import sys
import time
from pathlib import Path

import requests

API = "https://api.github.com/search/repositories"
RAW_DIR = Path("data/raw")
LOG_FILE = RAW_DIR / "collection_log.csv"
USER_AGENT = "MSKU-DataMining-CourseProject (educational, contact via GitHub: sumeyyesaray)"
PER_PAGE = 100
MAX_RESULTS = 1000      # Search API hard cap per query
MAX_PAGES = MAX_RESULTS // PER_PAGE
PAUSE_SEC = 2.5         # authenticated search limit = 30 req/min -> stay well below
START, END = dt.date(2019, 1, 1), dt.date(2024, 12, 31)
MIN_STARS = 10
MIN_WINDOW = dt.timedelta(minutes=1)


def session():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN environment variable is not set.")
    s = requests.Session()
    s.headers.update({
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    })
    return s


def sample_days(n, seed):
    rng = random.Random(seed)
    span = (END - START).days
    days = sorted(rng.sample(range(span + 1), n))
    return [START + dt.timedelta(d) for d in days]


def log(row):
    new = not LOG_FILE.exists()
    with LOG_FILE.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["utc_time", "file", "query", "page", "status", "items", "total_count",
                        "incomplete_results", "rate_remaining", "url"])
        w.writerow(row)


def fmt(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def query_for(t0, t1):
    # t1 is inclusive (end of window minus one second)
    return f"created:{fmt(t0)}..{fmt(t1)} stars:>={MIN_STARS} fork:false is:public"


def now_utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def rate_limit_wait(r):
    """Return (seconds, header_used) for a rate-limited response."""
    retry_after = r.headers.get("Retry-After")
    if retry_after:
        return int(retry_after), "Retry-After"
    reset = r.headers.get("X-RateLimit-Reset")
    if reset:
        return max(int(reset) - int(time.time()), 0) + 2, "X-RateLimit-Reset"
    return 60, "no header, default 60s"


def fetch(s, q, page, fname, retries=5):
    params = {"q": q, "per_page": PER_PAGE, "page": page}
    for attempt in range(1, retries + 1):
        try:
            r = s.get(API, params=params, timeout=30)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            err = type(e).__name__
            log([now_utc(), fname, q, page, err, 0, "", "", "", ""])
            wait = 10 * attempt
            print(f"    {err} (attempt {attempt}/{retries}); retrying in {wait}s")
            time.sleep(wait)
            continue

        remaining = r.headers.get("X-RateLimit-Remaining")
        if r.status_code == 200:
            data = r.json()
            log([now_utc(), fname, q, page, 200, len(data.get("items", [])),
                 data.get("total_count"), data.get("incomplete_results"), remaining, r.url])
            return data
        log([now_utc(), fname, q, page, r.status_code, 0, "", "", remaining, r.url])
        rate_limited = (r.status_code == 429 or "Retry-After" in r.headers
                        or remaining == "0")
        if r.status_code in (403, 429) and rate_limited:
            wait, source = rate_limit_wait(r)
            print(f"    rate limited (HTTP {r.status_code}, attempt {attempt}/{retries}); "
                  f"waiting {wait}s based on {source}")
            time.sleep(wait)
        elif r.status_code >= 500:
            wait = 5 * attempt
            print(f"    server error HTTP {r.status_code} (attempt {attempt}/{retries}); "
                  f"retrying in {wait}s")
            time.sleep(wait)
        else:
            # 403 without rate-limit signal = explicit block -> stop, do not retry
            sys.exit(f"Stopping: HTTP {r.status_code} for {r.url}\n{r.text[:300]}")
    sys.exit(f"Giving up on {q} page {page} after {retries} attempts.")


def get_page(s, day, t0, t1, page):
    """Return (data, from_cache): a page from cache, or fetch and cache it."""
    tag = f"{t0:%H%M%S}-{t1:%H%M%S}"
    out = RAW_DIR / f"{day.isoformat()}_{tag}_p{page:02d}.json"
    if out.exists():                               # cache: never re-download
        return json.loads(out.read_text(encoding="utf-8")), True
    data = fetch(s, query_for(t0, t1), page, out.name)
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    time.sleep(PAUSE_SEC)
    return data, False


def report(label, page, n_pages, data, from_cache):
    src = " (cache)" if from_cache else ""
    print(f"  {label} sayfa {page}/{n_pages} – {len(data.get('items', []))} kayıt{src}",
          flush=True)


def collect_window(s, day, t0, t1):
    """Fetch all repos created in [t0, t1]; split the window if it exceeds the 1000 cap."""
    full_day = t0.time() == dt.time(0, 0, 0) and t1.time() == dt.time(23, 59, 59)
    label = day.isoformat() if full_day else f"{day} [{t0:%H:%M:%S}-{t1:%H:%M:%S}]"

    first, cached = get_page(s, day, t0, t1, 1)
    total = first.get("total_count", 0)
    if total > MAX_RESULTS and (t1 - t0) > MIN_WINDOW:
        mid = t0 + (t1 - t0) / 2
        mid = mid.replace(microsecond=0)
        print(f"  {label}: total_count={total} > {MAX_RESULTS}, splitting window"
              f"{' (cache)' if cached else ''}", flush=True)
        return (collect_window(s, day, t0, mid)
                + collect_window(s, day, mid + dt.timedelta(seconds=1), t1))
    if total > MAX_RESULTS:
        print(f"  WARNING: {label} still has {total} results; truncated at 1000")

    n_pages = max(1, -(-min(total, MAX_RESULTS) // PER_PAGE))   # ceil division
    report(label, 1, n_pages, first, cached)
    n = len(first.get("items", []))
    got = n
    page = 2
    while n == PER_PAGE and page <= MAX_PAGES:
        data, cached = get_page(s, day, t0, t1, page)
        report(label, page, n_pages, data, cached)
        n = len(data.get("items", []))
        got += n
        page += 1
    return got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=40)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    # avoid UnicodeEncodeError for Turkish progress text on Windows consoles / redirects
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    s = session()
    days = sample_days(args.days, args.seed)
    total = 0
    for i, day in enumerate(days, 1):
        print(f"[{i}/{len(days)}] {day}", flush=True)
        t0 = dt.datetime.combine(day, dt.time(0, 0, 0))
        t1 = dt.datetime.combine(day, dt.time(23, 59, 59))
        n = collect_window(s, day, t0, t1)
        print(f"  {day}: {n} records", flush=True)
        total += n
    print(f"Done. {len(days)} days processed, {total} raw records in {RAW_DIR}/")


if __name__ == "__main__":
    main()
