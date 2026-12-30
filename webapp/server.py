"""Local web interface for the project. No extra packages: Python's own http.server plus the fitted pipelines.

    python webapp/server.py            opens http://127.0.0.1:8000 in the default browser

Endpoints
    GET  /                      the page (static/index.html)
    GET  /api/status            are the fitted models available? if not: "missing" or "broken"
    GET  /api/repo?name=a/b     one repository from the GitHub REST API, converted to our features
    POST /api/predict           {"features": {...}, "sweep": "<numeric feature>"} -> scores of both models

Predictions use the fitted Phase 5 pipelines unchanged. stars / forks are never passed to a model.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

try:
    import joblib
    import numpy as np
    import pandas as pd
    import requests
    import sklearn  # noqa: F401  (needed to load the models)
except ModuleNotFoundError as e:
    # started with another Python (e.g. the editor's Run button): switch to the project's Python 3.11 if it is installed
    py311 = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Python" / "Python311" / "python.exe"
    if __name__ == "__main__" and sys.version_info[:2] != (3, 11) and py311.exists():
        print("Switching to Python 3.11, which has the project packages ...", flush=True)
        try:
            sys.exit(subprocess.call([str(py311), *sys.argv]))
        except KeyboardInterrupt:
            sys.exit(0)
    sys.exit(f"The package '{e.name}' is not installed for {sys.executable}\n"
             "Use the Python 3.11 of this project (double-click start_website.bat), or run: pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import load_csv, load_spec  # noqa: E402

STATIC = ROOT / "webapp" / "static"
FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
         "/app.js": ("app.js", "text/javascript"), "/data.json": ("data.json", "application/json")}
BANDS = ["low", "medium", "high"]
SPEC = load_spec(ROOT)
NUMERIC, CATEGORICAL = SPEC["numeric"], SPEC["categorical_model"]
BOOLS = ["has_wiki", "has_pages", "has_discussions", "archived"]
RC = SPEC["reverse_causality_check"]
RAW_SCALE = ["repo_age_days", "days_since_push"]       # the other numeric features are swept on a log1p grid
REPO_NAME = re.compile(r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$")
SWEEP_STEPS = 31


class BadRequest(Exception):
    pass


def load_models():
    """Return (models, problem); problem is None, "missing" or "broken"."""
    paths = {"all": ROOT / "models" / "final_model.joblib", "without_rc": ROOT / "models" / "final_model_without_rc.joblib"}
    if not all(p.exists() for p in paths.values()):
        return None, "missing"
    try:
        return {k: joblib.load(p) for k, p in paths.items()}, None
    except Exception as e:              # damaged file or another scikit-learn version
        print(f"The fitted models could not be loaded: {e!r}")
        return None, "broken"


def load_split():
    """repo_id -> train/test, if the (git-ignored) split file is present; used only to warn about seen repos."""
    path = ROOT / "data" / "processed" / "split.csv"
    if not path.exists():
        return {}
    split = load_csv(path)
    return dict(zip(split["repo_id"], split["split"]))


def clean_features(raw):
    """Validate user input and return it with the types the pipelines were trained on."""
    if not isinstance(raw, dict):
        raise BadRequest("features must be an object")
    out = {}
    for c in NUMERIC:
        try:
            out[c] = float(raw[c])
        except (KeyError, TypeError, ValueError):
            raise BadRequest(f"{c} must be a number") from None
        if not np.isfinite(out[c]) or out[c] < 0:
            raise BadRequest(f"{c} must be zero or more")
    for c in CATEGORICAL:
        value = raw.get(c)
        if not isinstance(value, bool if c in BOOLS else str):
            raise BadRequest(f"{c} is missing or has the wrong type")
        out[c] = str(value)      # notebook 05 trains on text levels, so True becomes "True"
    if out["owner_type"] not in ("User", "Organization"):
        raise BadRequest("owner_type must be User or Organization")
    return out


def scores(model, frame):
    """Class scores in the order low, medium, high."""
    p = model.predict_proba(frame[list(model.feature_names_in_)])
    return p[:, [list(model.classes_).index(b) for b in BANDS]]


def predict(models, features, sweep=None):
    row = pd.DataFrame([features])[NUMERIC + CATEGORICAL]
    result = {name: scores(m, row)[0].tolist() for name, m in models.items()}
    if sweep is not None:
        if sweep not in NUMERIC:
            raise BadRequest("sweep must be a numeric feature")
        lo, hi, _ = RANGES[sweep]
        hi = max(hi, features[sweep])
        lo = min(lo, features[sweep])
        if sweep in RAW_SCALE:
            grid = np.linspace(lo, hi, SWEEP_STEPS)
        else:
            grid = np.unique(np.round(np.expm1(np.linspace(np.log1p(lo), np.log1p(hi), SWEEP_STEPS))))
        grid = np.unique(np.append(grid, features[sweep]))
        frame = pd.concat([row] * len(grid), ignore_index=True)
        frame[sweep] = grid
        result["sweep"] = {"feature": sweep, "x": grid.tolist(), "y": scores(models["all"], frame).tolist()}
    return result


def fetch_repo(name, split):
    """Same field mapping as build_dataset.py + notebook 02, with 'now' as the reference date."""
    if not REPO_NAME.match(name):
        raise BadRequest("Write the repository as owner/name, for example pandas-dev/pandas.")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "repo-popularity-coursework"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    try:
        r = requests.get(f"https://api.github.com/repos/{name}", headers=headers, timeout=10)
    except requests.RequestException:
        raise BadRequest("GitHub could not be reached. Check the internet connection, or fill in the form by hand.") from None
    if r.status_code == 404:
        raise BadRequest("GitHub has no public repository with this name.")
    if r.status_code in (403, 429):
        raise BadRequest("GitHub's hourly request limit is used up. Try again later, or fill in the form by hand.")
    if r.status_code != 200:
        raise BadRequest(f"GitHub answered with status {r.status_code}. Fill in the form by hand.")
    it = r.json()
    now = dt.datetime.now(dt.timezone.utc)

    def days_since(stamp):
        return max(0.0, (now - dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))).total_seconds() / 86400)

    stars = it["stargazers_count"]
    outside = []
    if not 2019 <= int(it["created_at"][:4]) <= 2024:
        outside.append(f"it was created in {it['created_at'][:4]}, not in 2019–2024")
    if stars < 10:
        outside.append("it has fewer than 10 stars")
    if it.get("fork"):
        outside.append("it is a fork")
    return {
        "name": it["full_name"], "stars": stars,
        "band": None if stars < 10 else "low" if stars < 50 else "medium" if stars < 500 else "high",
        "outside": outside, "split": split.get(it["id"]),
        "features": {
            "size_kb": it["size"], "open_issues": it["open_issues_count"], "topics_count": len(it.get("topics") or []),
            "description_len": len(it.get("description") or ""),
            "repo_age_days": days_since(it["created_at"]), "days_since_push": days_since(it["pushed_at"] or it["created_at"]),
            "language": it.get("language") or "Unknown", "license": (it.get("license") or {}).get("spdx_id") or "NoLicense",
            "owner_type": "Organization" if it["owner"]["type"] == "Organization" else "User",
            **{b: bool(it.get(b)) for b in BOOLS}}}


class Handler(BaseHTTPRequestHandler):
    models, problem, split = None, "missing", {}

    def send(self, body, status=200, ctype="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in FILES:
            name, ctype = FILES[url.path]
            self.send((STATIC / name).read_bytes(), ctype=ctype)
        elif url.path == "/api/status":
            self.send({"model": self.models is not None, "problem": self.problem})
        elif url.path == "/api/repo":
            try:
                self.send(fetch_repo(parse_qs(url.query).get("name", [""])[0].strip(), self.split))
            except BadRequest as e:
                self.send({"error": str(e)}, 400)
        else:
            self.send({"error": "not found"}, 404)

    def do_POST(self):
        if self.path != "/api/predict":
            return self.send({"error": "not found"}, 404)
        if self.models is None:
            return self.send({"error": "The fitted models are not available. Run notebooks/05_classification.ipynb, then restart the server."}, 503)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 < length <= 10_000:
                raise BadRequest("request body is empty or too large")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise BadRequest("request must be an object")
            self.send(predict(self.models, clean_features(body.get("features")), body.get("sweep")))
        except BadRequest as e:
            self.send({"error": str(e)}, 400)
        except ValueError:
            self.send({"error": "request is not valid JSON"}, 400)

    def log_message(self, *args):       # looked-up repository names are not logged
        pass


RANGES = json.loads((STATIC / "data.json").read_text(encoding="utf-8"))["ranges"] if (STATIC / "data.json").exists() else {}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true", help="do not open the page in the default browser")
    args = ap.parse_args()
    url = f"http://127.0.0.1:{args.port}"
    try:                                 # started twice: show the page that is already running
        if "model" in requests.get(f"{url}/api/status", timeout=1).json():
            print(f"The site is already running at {url}")
            if not args.no_browser:
                webbrowser.open(url)
            return
    except (requests.RequestException, ValueError):
        pass
    if not RANGES:
        sys.exit("webapp/static/data.json is missing: run `python webapp/build_data.py` first.")
    print("Loading the fitted models ...", flush=True)
    (Handler.models, Handler.problem), Handler.split = load_models(), load_split()
    if Handler.models is None:
        print("Prediction is off until notebooks/05_classification.ipynb has been run. The Analysis tab still works.")
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)      # local only
    print(f"Open {url}  (Ctrl+C stops the server)", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
