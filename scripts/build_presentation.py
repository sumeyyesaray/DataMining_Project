"""Build reports/presentation.pptx (16:9, 12 slides) and its slide figures.

Usage (from the project root):
    python scripts/build_presentation.py               # slide figures + presentation
    python scripts/build_presentation.py --skip-figures  # presentation only, reuse reports/figures/slides_*.png

Optional dependency: python-pptx (pip install python-pptx); not in requirements.txt.
Slide figures written to reports/figures/:
    slides_03_predictors_by_band.png  three panels cropped from 03_predictors_by_band.png
    slides_05_confusion_normalized.png  row-normalised panel cropped from 05_confusion_matrix.png
    slides_04_pca.png  PCA view of the k = 4 clusters, re-drawn at slide size with >= 18 pt text;
                       needs data/processed/repos_clean.csv (git-ignored, rebuilt by notebook 02)
All numbers come from reports/tables/*.csv; report figures are never modified.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt, Emu

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FIG = ROOT / "reports" / "figures"
TAB = ROOT / "reports" / "tables"

ACCENT = RGBColor(0x1F, 0x5F, 0x8B)
TEXT = RGBColor(0x22, 0x22, 0x22)
MUTED = RGBColor(0x6B, 0x6B, 0x6B)
LIGHT = RGBColor(0xEE, 0xF3, 0xF7)
GREY_BAR = RGBColor(0xA6, 0xA6, 0xA6)
FONT = "Calibri"
N_SLIDES = 12

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# ---------- helpers ----------
def style_run(run, size, bold=False, color=TEXT):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color


def textbox(slide, x, y, w, h, text, size=22, bold=False, color=TEXT,
            align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    lines = text if isinstance(text, list) else [text]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        style_run(p.add_run(), size, bold, color)
        p.runs[0].text = line
    return tb


def bullets(slide, x, y, w, h, items, size=22, space_after=14):
    """items: str or (str, level). Supports '**bold**' prefix segment."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        text, level = (item, 0) if isinstance(item, str) else item
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        pPr = p._p.get_or_add_pPr()
        indent = 0.32 if level == 0 else 0.3
        marl = indent + (0.35 * level)
        pPr.set("marL", str(Emu(Inches(marl))))
        pPr.set("indent", str(-Emu(Inches(indent))))
        bu_clr = pPr.makeelement(qn("a:buClr"), {})
        srgb = bu_clr.makeelement(qn("a:srgbClr"), {"val": "1F5F8B"})
        bu_clr.append(srgb)
        pPr.append(bu_clr)
        pPr.append(pPr.makeelement(qn("a:buChar"), {"char": "•" if level == 0 else "–"}))
        sz = size if level == 0 else size - 2
        # split on ** for bold segments
        parts = text.split("**")
        for j, part in enumerate(parts):
            if not part:
                continue
            r = p.add_run()
            r.text = part
            style_run(r, sz, bold=(j % 2 == 1), color=TEXT if level == 0 else MUTED)
    return tb


def new_slide(title, n):
    s = prs.slides.add_slide(BLANK)
    textbox(s, 0.6, 0.35, 12.1, 0.9, title, size=34, bold=True, anchor=MSO_ANCHOR.BOTTOM)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(1.3), Inches(1.1), Inches(0.07))
    bar.fill.solid(); bar.fill.fore_color.rgb = ACCENT; bar.line.fill.background()
    textbox(s, 0.6, 7.0, 8, 0.35, "GitHub repository popularity · CENG 3521 Data Mining",
            size=12, color=MUTED)
    textbox(s, 11.2, 7.0, 1.55, 0.35, f"{n} / {N_SLIDES}", size=12, color=MUTED, align=PP_ALIGN.RIGHT)
    return s


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = " ".join(text.split())


def picture(slide, path, x, y, w=None, h=None):
    """Place an image fitting inside w x h (inches), keeping aspect, centred in the box."""
    im = Image.open(path)
    ar = im.width / im.height
    if w is not None and h is not None:
        if w / h > ar:
            pw, ph = h * ar, h
        else:
            pw, ph = w, w / ar
        x += (w - pw) / 2
        y += (h - ph) / 2
    elif w is not None:
        pw, ph = w, w / ar
    else:
        pw, ph = h * ar, h
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(pw), Inches(ph))


def tile(slide, x, y, w, h, big, small, fill=LIGHT, big_size=36, small_size=20):
    r = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    r.adjustments[0] = 0.08
    r.fill.solid(); r.fill.fore_color.rgb = fill; r.line.fill.background()
    tf = r.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    run = p.add_run(); run.text = big; style_run(run, big_size, True, ACCENT)
    for line in small if isinstance(small, list) else [small]:
        p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.CENTER
        run = p2.add_run(); run.text = line; style_run(run, small_size, False, TEXT)
    return r


def table(slide, x, y, w, rows, col_w, row_h=0.52, size=20, bold_rows=()):
    nr, nc = len(rows), len(rows[0])
    gt = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
    tbl = gt.table
    # drop the built-in banded style look
    tblPr = tbl._tbl.tblPr
    tblPr.set("bandRow", "0"); tblPr.set("firstRow", "0")
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            c = tbl.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = ACCENT if i == 0 else (LIGHT if i in bold_rows else RGBColor(0xFF, 0xFF, 0xFF))
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.margin_left = c.margin_right = Inches(0.1)
            tf = c.text_frame
            tf.paragraphs[0].text = ""
            run = tf.paragraphs[0].add_run(); run.text = str(val)
            style_run(run, size, bold=(i == 0 or i in bold_rows),
                      color=RGBColor(0xFF, 0xFF, 0xFF) if i == 0 else TEXT)
            tf.paragraphs[0].alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
    return gt


def style_chart_common(chart, size=16):
    chart.has_legend = False
    chart.font.name = FONT
    chart.font.size = Pt(size)
    chart.font.color.rgb = TEXT


# ---------- slide figures (report figures are only read, never modified) ----------
SLIDE_EDA = FIG / "slides_03_predictors_by_band.png"
SLIDE_CM = FIG / "slides_05_confusion_normalized.png"
SLIDE_PCA = FIG / "slides_04_pca.png"
PCA_W, PCA_H = 7.3, 5.4      # inches = size on the slide, so the text prints at its nominal size


def make_crops():
    box = Image.open(FIG / "03_predictors_by_band.png")
    # panels: open_issues (top-middle), days_since_push (bottom-right), repo_age_days (bottom-middle)
    panels = [box.crop((690, 55, 1385, 600)), box.crop((1385, 620, 2084, 1170)), box.crop((690, 620, 1385, 1170))]
    combo = Image.new("RGB", (sum(p.width for p in panels), max(p.height for p in panels)), "white")
    xo = 0
    for p in panels:
        combo.paste(p, (xo, 0)); xo += p.width
    combo.save(SLIDE_EDA, dpi=(150, 150))
    cm = Image.open(FIG / "05_confusion_matrix.png")
    cm.crop((690, 65, cm.width, cm.height)).save(SLIDE_CM, dpi=(150, 150))


def make_pca_figure():
    """Same pipeline as notebooks/04_clustering.ipynb (log1p of 4 counts, StandardScaler, KMeans k=4, PCA)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from sklearn.cluster import KMeans
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler
    from src.utils import RANDOM_STATE, load_clean, load_spec

    spec = load_spec(ROOT)
    df = load_clean(ROOT)
    log_cols = ["size_kb", "open_issues", "topics_count", "description_len"]
    X = pd.DataFrame({c: (np.log1p(df[c]) if c in log_cols else df[c]) for c in spec["numeric"]})
    Z = StandardScaler().fit_transform(X)
    labels = KMeans(n_clusters=4, n_init=10, random_state=RANDOM_STATE).fit_predict(Z)
    pca = PCA(random_state=RANDOM_STATE).fit(Z)
    P, evr = pca.transform(Z), pca.explained_variance_ratio_

    # cluster ids must match the report (sizes from reports/tables/04_cluster_profiles / Table 5)
    expected = {0: 7876, 1: 8147, 2: 5329, 3: 3586}
    assert {c: int((labels == c).sum()) for c in range(4)} == expected, "cluster ids differ from notebook 04"
    names = {2: "Active", 0: "Young, quiet", 1: "Old, dormant", 3: "Undocumented"}
    slots = ["#257de0", "#f47230", "#00b894", "#f2a600"]   # same colours as notebook 04

    plt.rcParams.update({"font.size": 18, "axes.titlesize": 18, "axes.titleweight": "bold",
                         "xtick.labelsize": 18, "ytick.labelsize": 18, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": "#666666",
                         "xtick.color": "#444444", "ytick.color": "#444444", "text.color": "#191919"})
    fig, axes = plt.subplots(2, 2, figsize=(PCA_W, PCA_H), sharex=True, sharey=True, layout="constrained")
    for ax, c in zip(axes.ravel(), [2, 0, 1, 3]):
        ax.scatter(P[:, 0], P[:, 1], s=1, color="#c8c8c8", alpha=0.25, linewidths=0, rasterized=True)
        m = labels == c
        ax.scatter(P[m, 0], P[m, 1], s=1.5, color=slots[c], alpha=0.4, linewidths=0, rasterized=True)
        ax.plot(P[m, 0].mean(), P[m, 1].mean(), "X", color="#191919", markersize=11, markeredgecolor="white")
        ax.set_title(names[c], pad=4)
        ax.set_xticks([-4, 0, 4]); ax.set_yticks([-3, 0, 3])
    fig.supxlabel(f"PC1 ({evr[0] * 100:.1f} % of variance)", fontsize=18)
    fig.supylabel(f"PC2 ({evr[1] * 100:.1f} % of variance)", fontsize=18)
    fig.savefig(SLIDE_PCA, dpi=200)
    plt.close(fig)
    print(f"PCA: PC1 {evr[0]:.3f}, PC2 {evr[1]:.3f}")


parser = argparse.ArgumentParser()
parser.add_argument("--skip-figures", action="store_true", help="reuse existing reports/figures/slides_*.png")
args = parser.parse_args()
if not args.skip_figures:
    make_crops()
    make_pca_figure()

# ---------- data ----------
cv = pd.read_csv(TAB / "05_cv_comparison.csv").set_index("model")
test = pd.read_csv(TAB / "05_test_metrics.csv", index_col=0)
rc = pd.read_csv(TAB / "05_reverse_causality_cv.csv", index_col=0)
topics = pd.read_csv(TAB / "06_topic_x_band_rowpct.csv")
split = pd.read_csv(TAB / "03_split_class_distribution.csv").set_index("star_band")

f1 = lambda m: cv.loc[m, "f1_macro_mean"]
rf_cv = f1("RandomForest")
rf_test = test.loc["f1_macro", "RandomForest (a) all features"]
rc_cv = rc.loc["f1_macro", "(b) without open_issues, days_since_push"]
rc_test = test.loc["f1_macro", "RandomForest (b) without RC features"]
strat = f1("Dummy (stratified)")
assert round(rf_cv, 3) == 0.523 and round(rc_cv, 3) == 0.417 and round(rf_test, 3) == 0.503
assert round(rc_test, 3) == 0.416 and round(strat, 3) == 0.333

# ================= slides =================
# 1 Title
s = prs.slides.add_slide(BLANK)
bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.35), prs.slide_height)
bar.fill.solid(); bar.fill.fore_color.rgb = ACCENT; bar.line.fill.background()
textbox(s, 1.0, 1.6, 11.3, 1.8, "Can Repository Characteristics Predict GitHub Popularity?",
        size=44, bold=True, anchor=MSO_ANCHOR.BOTTOM)
textbox(s, 1.0, 3.5, 11.3, 0.8, "An end-to-end data mining study of 24,938 GitHub repositories",
        size=24, color=MUTED)
textbox(s, 1.0, 4.8, 11.3, 1.6, ["Sinan Kaçar (220709053) · Sümeyye Saray (220709070)", "CENG 3521 Data Mining – Prof. Bekir Taner Dinçer"],
        size=22)
notes(s, """
Hello everyone. Our project asks a simple question: can the visible properties of a GitHub repository
tell us how popular it is? We collected our own data from the official GitHub Search API, about twenty-five
thousand repositories, and took it through the full pipeline: cleaning, exploratory analysis, statistical
tests, clustering, classification, and a text mining extension. In the next nine minutes I will show what
we found, and also where our results should not be trusted too much.
""")

# 2 Question
s = new_slide("Research question and target", 2)
bullets(s, 0.6, 1.7, 12.1, 2.2, [
    "**RQ1:** Can repository characteristics predict the popularity band?",
    "**RQ2:** Do repositories form meaningful groups?",
    "**Population:** public, non-fork repos, ≥ 10 stars, created 2019–2024",
], size=24)
for i, (name, rng, key) in enumerate([("low", "10–49 stars", "low"), ("medium", "50–499 stars", "medium"),
                                       ("high", "≥ 500 stars", "high")]):
    share = split.loc[key, "pct_all"]
    tile(s, 0.9 + i * 3.95, 4.3, 3.6, 2.3, name, [rng, f"{share:.1f} % of repos"], big_size=34, small_size=22)
notes(s, f"""
We have two research questions. The first is supervised: can a repository's characteristics, like size,
open issues, topics, license or language, predict its popularity band? The second is unsupervised: do
repositories fall into natural groups? The target is a star band with three levels: low is 10 to 49 stars,
medium is 50 to 499, and high is 500 or more. We fixed these thresholds before collecting any data, and we
never changed them. They are not balanced: 73 percent of repositories are low, about 24 percent medium,
and only 3.4 percent high. Note the scope: only repositories with at least 10 stars, created 2019 to 2024, so "low" does not mean unpopular in general.
""")

# 3 Data and collection
s = new_slide("Data and collection", 3)
tile(s, 0.6, 1.75, 3.0, 1.55, "40", "random creation days", big_size=40, small_size=20)
tile(s, 0.6, 3.5, 3.0, 1.55, "24,938", "repositories", big_size=40, small_size=20)
tile(s, 0.6, 5.25, 3.0, 1.55, "271", "requests, 0 errors", big_size=40, small_size=20)
bullets(s, 4.1, 1.8, 8.6, 5.0, [
    "**GitHub REST Search API**, own collection, Dec 7, 2026 (≈ 33 min)",
    "**All** repos of each sampled day → no “best match” ranking bias",
    "1,000-result cap never reached (largest day: 890)",
    "**Ethics:** official API, rate limits respected, no personal data, repos shown only by numeric ID",
], size=22)
notes(s, """
We collected the data ourselves using the official GitHub REST Search API. A seeded random generator drew
40 creation days from 2019 to 2024, and for each day we downloaded every matching repository, not only the
top search results. This avoids the bias of GitHub's relevance ranking. Our largest day had 890 results, below the API cap of a thousand, so we retrieved everything.  In total that was
24,938 repositories from 271 requests, with zero errors, in about 33 minutes. On ethics: we used the
official API instead of scraping, we stayed within the rate limit of 30 requests per minute, we stored no
names, emails or profile data, and repositories appear in our outputs only by numeric ID.
""")

# 4 Cleaning and leakage
s = new_slide("Cleaning and leakage decisions", 4)
bullets(s, 0.6, 1.75, 12.1, 5.2, [
    "**No rows removed:** 0 duplicates; missing license → “NoLicense” (41.6 %), language → “Unknown” (9.5 %)",
    "**Never predictors:** stars, forks, subscribers, watchers (= stars in 100 % of rows), updated_at (changes when starred)",
    "**Flagged:** open_issues and days_since_push may be consequences of popularity",
    "**Day-grouped split:** test = 8 days (5,001 repos), train + CV = 32 days (19,937 repos)",
], size=24, space_after=22)
notes(s, """
Cleaning removed no rows: there were no duplicates or impossible values. Missing licenses, 42 percent, became an explicit level called NoLicense.
Leakage was the main concern. The watchers count is identical to the star count in every row, so it is a
copy of the target. The updated_at timestamp changes when someone stars a repository. Forks and subscribers
grow together with stars. None of these are ever used as predictors. We also flagged two features, open
issues and days since the last push, as possible consequences of popularity; we come back to them later.
Finally, the split: repositories from the same day share properties, so a random row split would be too
optimistic. We split by day instead: 8 whole days for the test set, 32 days for training and cross-validation.
""")

# 5 EDA
s = new_slide("EDA: skewed counts, two strong separators", 5)
bullets(s, 0.6, 1.65, 12.1, 1.6, [
    "Counts are extremely right-skewed (stars: mean 141, median 23) → **log1p**, medians",
    "Bands separate on **open issues** (median 0 → 3 → 17) and **push recency**; **age** does not",
], size=22, space_after=8)
picture(s, SLIDE_EDA, 0.6, 3.15, w=12.1, h=3.8)
notes(s, """
All the count variables are extremely right-skewed. For stars, the mean is 141 but the median is only 23.
Size has a mean around 50 megabytes but a median around 1.3 megabytes. So we used medians, interquartile
ranges and log1p transforms. We also relied on rank-based methods, because normality is rejected everywhere. These box plots show the three most
telling predictors by band. Open issues rise clearly: the median goes from 0 for low, to 3 for medium, to
17 for high. Days since the last push fall from about 1,300 to about 270. But repository age is flat: about
2,000 days in every band.
""")

# 6 Inference
s = new_slide("Statistical inference: significant ≠ important", 6)
table(s, 0.6, 1.75, 12.1, [
    ["Question", "Test result", "Effect size", "Reading"],
    ["Age differs by band?", "Kruskal–Wallis H = 23.7, p < 0.001", "ε² = 0.001", "negligible"],
    ["License related to band?", "χ² = 580, df = 14, p < 0.001", "Cramér's V = 0.11", "small"],
    ["High share: licensed − unlicensed", "3.1 pp, 95 % CI [2.7, 3.5]", "day-cluster bootstrap", "robust"],
], col_w=[3.4, 4.8, 2.4, 1.5], row_h=0.62, size=20)
bullets(s, 0.6, 4.9, 12.1, 2.0, [
    "With n ≈ 25,000, tiny effects become “significant” → we judge by **effect size**",
    "Rows cluster in 40 days → row-level p-values and CIs are **too optimistic**",
], size=22, space_after=10)
notes(s, """
We ran two pre-specified tests. First, a Kruskal-Wallis test of repository age across the bands. It is
highly significant, p below 0.001, but the effect size epsilon squared is 0.001, which is negligible. This
is our key message here: with 25 thousand rows, almost anything is significant, so we judge by effect size.
Second, a chi-square test of license group against band: chi-square 580, Cramer's V 0.11, a small effect.
Unlicensed repositories have only 1.6 percent high, against 4.7 percent for licensed ones. The difference
is 3.1 percentage points, with a 95 percent confidence interval of 2.7 to 3.5 from a bootstrap that
resamples whole days. Resampling days matters: for median age, a row bootstrap interval is under a day wide, the day bootstrap about 615 days.
""")

# 7 Clustering
s = new_slide("Clustering: a continuum, not natural types", 7)
bullets(s, 0.6, 1.75, 4.8, 5.1, [
    "K-means on 6 numeric features; best **k = 4**, silhouette **0.21** (weak)",
    "Clusters differ by **maintenance and documentation**, not technology",
    "k-means vs Ward agree only moderately (ARI **0.29**)",
], size=22, space_after=18)
picture(s, SLIDE_PCA, 5.5, 1.55, w=PCA_W, h=PCA_H)
notes(s, """
For the second question we clustered the six numeric features after log transforms and standardisation;
the target was not used. The silhouette score peaked at k equals 4, but only at 0.21, and every value was
below 0.25, which signals weak structure. The four clusters differ mainly in maintenance and
documentation, not in technology: active, maintained projects; younger quiet repositories; old dormant
ones; and undocumented repositories. In the PCA plot, covering half of the variance, the clusters touch without gaps. Ward hierarchical
clustering agrees only moderately with k-means, an adjusted Rand index of 0.29. So our answer to RQ2: the
four clusters are a useful description of a continuum, not natural groups.
""")

# 8 Classification
s = new_slide("Classification: all models beat the baselines", 8)
rows = [["Model (5-fold day-grouped CV)", "Macro F1", "Recall high"]]
for label, key in [("Dummy: most frequent", "Dummy (most_frequent)"), ("Dummy: stratified", "Dummy (stratified)"),
                   ("Logistic Regression", "LogisticRegression"), ("Random Forest", "RandomForest"),
                   ("Hist. Gradient Boosting", "HistGradientBoosting")]:
    rows.append([label, f"{cv.loc[key, 'f1_macro_mean']:.3f}", f"{cv.loc[key, 'recall_high']:.2f}"])
table(s, 0.6, 1.75, 7.4, rows, col_w=[4.2, 1.6, 1.6], row_h=0.62, size=20, bold_rows=(4,))
bullets(s, 8.4, 1.75, 4.4, 5.1, [
    "Metric: **macro F1** (always “low” → highest accuracy, 0.73)",
    "Imbalance: class_weight = balanced, no oversampling",
    f"**Final test** (8 unseen days): Random Forest macro F1 **{rf_test:.3f}**",
], size=22, space_after=18)
notes(s, f"""
For the first question we compared two dummy baselines with three models: logistic regression, random
forest and histogram gradient boosting. Preprocessing sits inside a pipeline fitted on training folds only, folds are grouped by day, and each model was tuned. Our main
metric is macro F1, because accuracy rewards ignoring the rare classes: always predicting low gives the
best accuracy of all, 0.73. All three models clearly beat the stratified baseline of 0.333. Random forest
was best with {rf_cv:.3f} in cross-validation and won in every fold. Logistic regression finds more high
repositories, recall 0.71, but loses on the medium class. We used the test set exactly once: the random
forest reached {rf_test:.3f}, slightly below the cross-validation range of 0.514 to 0.534.
""")

# 9 Error analysis
s = new_slide("Error analysis: mistakes are one band away", 9)
bullets(s, 0.6, 1.75, 5.4, 5.1, [
    "Only **1.7 %** of test repos are off by two bands",
    "**54 %** of true “high” repos are predicted “medium”",
    "Low ↔ medium = **83 %** of all errors, many near the 50-star line",
], size=22, space_after=18)
picture(s, SLIDE_CM, 6.2, 1.55, w=6.6, h=5.4)
notes(s, """
This is the row-normalised confusion matrix on the test set, so each row shows the recall for one true
band. The good news is that errors are almost always one band away: only 1.7 percent of test repositories
are confused between low and high. The main weakness is the high class. More than half of the truly
popular repositories, 54 percent, are predicted as medium, and recall for high is only 31 percent.
Most errors
overall, 83 percent, are between low and medium. Many of these are probably repositories close to the
50-star boundary, which is a cost of turning a continuous count into bands.
""")

# 10 Reverse causality
s = new_slide("Reverse causality: half of the gain is suspect", 10)
bullets(s, 0.6, 1.75, 5.0, 5.1, [
    "**open_issues** dominates permutation importance (−0.13 macro F1 when shuffled)",
    "Without open_issues and days_since_push: CV **0.523 → 0.417**, test **0.503 → 0.416**",
    "Popular projects get more issues and pushes → no causal claim",
], size=22, space_after=18)
cd = CategoryChartData()
cd.categories = ["Stratified baseline", "RF without suspects", "RF all features"]
cd.add_series("CV macro F1", (round(strat, 3), round(rc_cv, 3), round(rf_cv, 3)))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(5.9), Inches(1.7), Inches(6.9), Inches(5.2), cd)
ch = gf.chart
style_chart_common(ch, 18)
ch.has_title = True
ch.chart_title.text_frame.text = "Cross-validated macro F1"
style_run(ch.chart_title.text_frame.paragraphs[0].runs[0], 20, True)
plot = ch.plots[0]
plot.gap_width = 70
plot.has_data_labels = True
dl = plot.data_labels
dl.position = XL_LABEL_POSITION.OUTSIDE_END
for idx, v in enumerate((strat, rc_cv, rf_cv)):
    tfl = plot.series[0].points[idx].data_label.text_frame
    tfl.text = f"{v:.3f}"
    style_run(tfl.paragraphs[0].runs[0], 20, True)
    plot.series[0].points[idx].data_label.position = XL_LABEL_POSITION.OUTSIDE_END
for idx, col in enumerate([GREY_BAR, RGBColor(0x8F, 0xB3, 0xCE), ACCENT]):
    pt = plot.series[0].points[idx]
    pt.format.fill.solid(); pt.format.fill.fore_color.rgb = col
va = ch.value_axis
va.minimum_scale = 0; va.maximum_scale = 0.6
va.has_major_gridlines = False
va.visible = False
ca = ch.category_axis
ca.tick_labels.font.size = Pt(18)
ca.format.line.color.rgb = MUTED
notes(s, f"""
Here is the most important caveat. Permutation importance shows the model relies mostly on open issues:
shuffling it drops macro F1 by 0.13. But open issues, and days since the last push, are measured at the
same time as stars, and popular projects naturally receive more issues and more maintenance. So these
features may be consequences of popularity, not causes. We planned this check in advance: we retrained the
same random forest without the two features. Macro F1 falls from {rf_cv:.3f} to {rc_cv:.3f} in
cross-validation, and from {rf_test:.3f} to {rc_test:.3f} on the test set. Compared with the baseline of
0.333, about half of the gain disappears. Still, 0.42 is above chance: a conservative estimate of what less suspicious properties can predict.
""")

# 11 Text mining
s = new_slide("Text mining: themes barely relate to popularity", 11)
bullets(s, 0.6, 1.75, 4.8, 5.1, [
    "NMF topic model (k = 10) on 21,503 descriptions + topics",
    "High share is flat across topics: χ² p = 0.052, **V = 0.027**",
    "Signal is in **specific terms** (“llm”, “awesome-list”) and in **having text at all**",
], size=22, space_after=18)
t = topics.sort_values("high", ascending=True)
names = [n.replace("Generic tools & libraries (catch-all)", "Generic tools (catch-all)").replace("Open-source & Hacktoberfest projects", "Open-source & Hacktoberfest")
         for n in t["topic_name"]]
cd = CategoryChartData()
cd.categories = ["No text at all (excluded)"] + names
cd.add_series("High share", [1.2] + [round(v, 1) for v in t["high"]])
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(5.6), Inches(1.55), Inches(7.3), Inches(5.4), cd)
ch = gf.chart
style_chart_common(ch, 16)
ch.has_title = True
ch.chart_title.text_frame.text = "Share of “high” repos by dominant topic (%)"
style_run(ch.chart_title.text_frame.paragraphs[0].runs[0], 18, True)
plot = ch.plots[0]
plot.gap_width = 45
plot.has_data_labels = True
dl = plot.data_labels
dl.position = XL_LABEL_POSITION.OUTSIDE_END
for idx, v in enumerate([1.2] + list(t["high"])):
    tfl = plot.series[0].points[idx].data_label.text_frame
    tfl.text = f"{v:.1f}"
    style_run(tfl.paragraphs[0].runs[0], 16)
    plot.series[0].points[idx].data_label.position = XL_LABEL_POSITION.OUTSIDE_END
plot.series[0].format.fill.solid(); plot.series[0].format.fill.fore_color.rgb = ACCENT
pt = plot.series[0].points[0]
pt.format.fill.solid(); pt.format.fill.fore_color.rgb = GREY_BAR
va = ch.value_axis
va.minimum_scale = 0; va.maximum_scale = 5
va.has_major_gridlines = False; va.visible = False
ch.category_axis.tick_labels.font.size = Pt(16)
ch.category_axis.format.line.color.rgb = MUTED
notes(s, """
As our extension, we did text mining on repository descriptions and topics: 21,503 documents, which are
very short, with a median of only 8 tokens. We built TF-IDF features and an NMF topic model with ten topics,
such as web front-end, mobile apps, paper implementations and machine learning. Then we asked whether the
themes relate to popularity. The share of high repositories is almost flat, between 3.1 and 4.1 percent
in every topic. The chi-square test is not significant, p equals 0.052, and Cramer's V is 0.027. What does
matter is, first, having any text at all: only 1.2 percent of repositories without text are high. And
second, specific trend terms like llm or awesome-list. A text-only classifier reached only 0.377 macro F1.
""")

# 12 Conclusions
s = new_slide("Conclusions and limitations", 12)
textbox(s, 0.6, 1.65, 6.0, 0.6, "Three messages", size=24, bold=True, color=ACCENT)
bullets(s, 0.6, 2.3, 6.1, 4.6, [
    "Popularity band is **moderately predictable** (test 0.50 vs 0.33 baseline in CV), but half the gain is suspect",
    "Repos form a **continuum**, not natural groups",
    "**Documentation and activity** go with popularity; age and topic do not",
], size=22, space_after=16)
textbox(s, 7.1, 1.65, 5.7, 0.6, "Limitations", size=24, bold=True, color=ACCENT)
bullets(s, 7.1, 2.3, 5.7, 4.6, [
    "One snapshot → associations only, **no causal claims**",
    "40 day clusters; small test set (183 “high” repos)",
    "Scope: ≥ 10 stars, created 2019–2024",
], size=22, space_after=16)
notes(s, """
To conclude, three messages. First, the popularity band is moderately predictable: a test macro F1 of 0.50
against 0.33 for a stratified baseline in cross-validation. But about half of that gain comes from features that may be consequences of
popularity; without them we reach about 0.42. Second, repositories do not form natural groups; our four
clusters describe a continuum. Third, across all phases, documentation and activity go together with higher
bands, while age and broad topic do not. The main limitations: we have a single snapshot, so we can only
report associations, never causes. Our data come from 40 days, which makes p-values optimistic and the test
set small, with only 183 high repositories. And the results apply only to repositories with at least 10
stars created between 2019 and 2024. A natural next step is a longitudinal design. Thank you.
""")

out = ROOT / "reports" / "presentation.pptx"
prs.save(out)
print("saved", out.relative_to(ROOT), len(prs.slides), "slides")
words = sum(len(sl.notes_slide.notes_text_frame.text.split()) for sl in prs.slides)
print("note words", words, "-> minutes @140 wpm", round(words / 140, 1), "@150", round(words / 150, 1))
for i, sl in enumerate(prs.slides, 1):
    print(i, len(sl.notes_slide.notes_text_frame.text.split()))
