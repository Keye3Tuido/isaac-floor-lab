"""Fetch the Repentance+ raw workbooks using the same XLSX reader."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import re

from bs4 import BeautifulSoup
from fetch_bds_counts import fetch

ROOT = Path(__file__).resolve().parents[1]


def main():
    soup = BeautifulSoup((ROOT / "reference" / "bds_current.html").read_text(encoding="utf-8"), "html.parser")
    links = sorted({a["href"] for a in soup.select("a[href]")
                    if re.match(r"BDI(XL)?/\d/r\+_", a["href"])})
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
    (ROOT / "reference" / "bds_repplus_counts.json").write_text(json.dumps(output, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
