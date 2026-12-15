"""Compare simulator raw Door/Dir counts with the user's raw BDS workbooks."""
from pathlib import Path
import argparse
import json
import math

ROOT = Path(__file__).resolve().parents[1]
DOORS = ("Left", "Up", "Right", "Down")
DIRS = ("Left", "Up-Left", "Up", "Up-Right", "Right", "Down-Right", "Down", "Down-Left")
SUFFIX = {0: "", 1: "a", 3: "b", 4: "c", 5: "d"}


def links():
    from bs4 import BeautifulSoup
    soup = BeautifulSoup((ROOT / "reference" / "bds_current.html").read_text(encoding="utf-8"), "html.parser")
    output = {}
    for a in soup.select("a[href]"):
        href = a["href"]
        if href.startswith(("BDI/", "BDIXL/")) and "/rep_" in href:
            output[(href.startswith("BDIXL/"), int(href.split("/")[1]))] = href
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("simulation")
    parser.add_argument("--row", help="only this layer id, e.g. 1 or 6c")
    parser.add_argument("--repplus", action="store_true", help="compare against Repentance+ workbooks")
    args = parser.parse_args()
    filename = "bds_repplus_counts.json" if args.repplus else "bds_counts.json"
    reference = json.loads((ROOT / "reference" / filename).read_text(encoding="utf-8"))
    hrefs = links()
    simulation = json.loads((ROOT / args.simulation).read_text(encoding="utf-8"))
    for result in simulation["results"]:
        row_id = f"{result['stage']}{SUFFIX[result['stage_type']]}"
        if args.row and row_id != args.row:
            continue
        href = hrefs[(result["xl"], result["combo"])]
        if args.repplus:
            prefix = "/".join(href.split("/")[:2])
            candidates = [key for key in reference if "/".join(key.split("/")[:2]) == prefix]
            if not candidates:
                continue
            href = candidates[0]
        rows = reference.get(href, [])
        if not any(row[0] == row_id for row in rows):
            continue
        # The sheet is one table with a single header row.
        observed = next(row for row in rows if row[0] == row_id)
        observed = list(map(int, observed[1:]))
        expected_doors = observed[:4]
        expected_dirs = observed[5:13]
        n = observed[4]
        simulated_n = result["generated"]
        label = f"{'XL' if result['xl'] else 'N'}{result['combo']} {row_id}"
        print(f"\n{label}: reference={n}, simulated={simulated_n}")
        for group, labels, expected, key in (("Door", DOORS, expected_doors, "doors"),
                                              ("Dir", DIRS, expected_dirs, "directions")):
            simulated = [result[key].get(label, 0) for label in labels]
            chi_square = 0.0
            for name, obs, sim in zip(labels, expected, simulated):
                reference_p = obs / n
                simulated_p = sim / simulated_n if simulated_n else 0
                if obs:
                    chi_square += (sim - simulated_n * reference_p) ** 2 / (simulated_n * reference_p)
                print(f"{group}_{name}: ref={obs} ({reference_p:.5f}), sim={sim} ({simulated_p:.5f}), diff={(simulated_p-reference_p)*100:+.3f}pp")
            print(f"{group} Pearson chi-square (frequency comparison, not seed pairing): {chi_square:.2f}")


if __name__ == "__main__":
    main()
