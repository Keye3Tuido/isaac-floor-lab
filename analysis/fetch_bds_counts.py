"""Download only the raw Door/Dir count sheets for the requested comparison."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urljoin
import json
import re
import time

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://k3t.site/bds/"


def fetch(href):
    # The original XLSX is available beside the HTML report. Read its first sheet
    # directly instead of relying on the dynamically rendered table image.
    import openpyxl
    raw_url = urljoin(BASE, href[:-len(".html")] + ".xlsx")
    target = ROOT / "reference" / "bds" / (href.replace("/", "_") + ".xlsx")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.read_bytes()[:2] != b"PK":
        with urlopen(raw_url, timeout=120) as response:
            target.write_bytes(response.read())
    workbook = openpyxl.load_workbook(target, read_only=True, data_only=True)
    rows = [list(row) for row in workbook.worksheets[0].values]
    workbook.close()
    return href, rows


def main():
    soup = BeautifulSoup((ROOT / "reference" / "bds_current.html").read_text(encoding="utf-8"), "html.parser")
    links = sorted({a["href"] for a in soup.select("a[href]") if re.match(r"BDI(XL)?/\d/rep_", a["href"])})
    output = {}
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(fetch, href): href for href in links}
        for future in futures:
            href = futures[future]
            try:
                key, rows = future.result()
                output[key] = rows
                print(key, len(rows), flush=True)
            except Exception as error:
                print("ERROR", href, repr(error), flush=True)
    (ROOT / "reference" / "bds_counts.json").write_text(json.dumps(output, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
