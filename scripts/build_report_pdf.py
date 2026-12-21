"""Build reports/final_report.pdf from reports/final_report.md.

Pipeline: Markdown -> HTML (python-markdown, print CSS below) -> PDF (headless Google Chrome / Microsoft Edge).

Usage (from the project root):
    python scripts/build_report_pdf.py
    python scripts/build_report_pdf.py --browser "C:/path/to/chrome.exe"

Optional dependencies (not in requirements.txt): the `markdown` package (pip install markdown) and a
Chromium-based browser (Chrome or Edge). The browser path can also be set with the CHROME_PATH environment variable.
Page layout: A4, 2.54 cm margins, 11 pt body text, page numbers at the bottom (none on the cover).
"""
import argparse
import os
import shutil
import subprocess
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
SOURCE = REPORTS / "final_report.md"
PDF = REPORTS / "final_report.pdf"

CSS = """
@page { size: A4; margin: 2.54cm; @bottom-center { content: counter(page); font: 9pt 'Segoe UI', Arial, sans-serif; color: #555; } }
@page :first { @bottom-center { content: none; } }
html { font-family: 'Cambria', 'Georgia', serif; font-size: 11pt; line-height: 1.38; color: #111; }
body { margin: 0; }
h1 { font-size: 20pt; margin: 0 0 6pt; } h2 { font-size: 14pt; margin: 16pt 0 6pt; break-after: avoid; }
h3 { font-size: 12pt; break-after: avoid; }
p, li { text-align: justify; margin: 4pt 0; } ul, ol { margin: 4pt 0; padding-left: 18pt; }
.cover { height: 24cm; display: flex; flex-direction: column; justify-content: center; break-after: page; }
.cover h1 { font-size: 24pt; } .cover h2 { font-weight: normal; font-size: 14pt; margin-bottom: 40pt; }
.cover p { font-size: 12pt; margin: 10pt 0; text-align: left; }
table { border-collapse: collapse; width: 100%; font-size: 8.6pt; line-height: 1.25; margin: 2pt 0 10pt; break-inside: avoid; }
th, td { border-bottom: 0.5pt solid #bbb; padding: 2.5pt 4pt; text-align: left; vertical-align: top; }
th { border-bottom: 1pt solid #333; border-top: 1pt solid #333; background: #f3f3f3; }
p.caption { font-size: 9.5pt; font-weight: 600; margin: 10pt 0 3pt; break-after: avoid; text-align: left; }
figure { margin: 8pt 0 10pt; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; height: auto; }
figcaption { font-size: 9.5pt; text-align: left; margin-top: 3pt; }
code { font-family: Consolas, monospace; font-size: 9.2pt; }
.appendix-start { break-before: page; }
.refs p { font-size: 9.5pt; margin: 2pt 0; text-align: left; line-height: 1.3; }
"""

BROWSER_CANDIDATES = [
    r"C:/Program Files/Google/Chrome/Application/chrome.exe",
    r"C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_browser(explicit=None):
    for cand in [explicit, os.environ.get("CHROME_PATH")]:
        if cand and Path(cand).exists():
            return cand
    for name in ["chrome", "google-chrome", "chromium", "chromium-browser", "msedge"]:
        found = shutil.which(name)
        if found:
            return found
    for cand in BROWSER_CANDIDATES:
        if Path(cand).exists():
            return cand
    raise FileNotFoundError("No Chrome/Edge found; pass --browser or set CHROME_PATH.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--browser", help="path to chrome.exe / msedge.exe")
    args = parser.parse_args()

    body = markdown.markdown(SOURCE.read_text(encoding="utf-8"), extensions=["tables", "md_in_html", "sane_lists"])
    html = ("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>Final report</title>"
            f"<style>{CSS}</style></head><body>{body}</body></html>")
    # temporary HTML next to the Markdown, so the relative figure paths (figures/...) resolve
    tmp = REPORTS / "_final_report_print.html"
    tmp.write_text(html, encoding="utf-8")
    try:
        subprocess.run([find_browser(args.browser), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--allow-file-access-from-files", f"--print-to-pdf={PDF}", tmp.resolve().as_uri()],
                       check=True, capture_output=True, timeout=180)
    finally:
        tmp.unlink(missing_ok=True)
    print(f"wrote {PDF.relative_to(ROOT)} ({PDF.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
