"""Summarize independent simulation frequencies against raw Repentance+ BDS counts.

Pearson values compare normalized eight-sector frequencies. They are not a
seed-paired map validation and must not be interpreted as a fitted model score.
"""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from compare_bds import DIRS, SUFFIX, links


def summarize(path):
    simulation = json.loads(path.read_text(encoding="utf-8"))
    reference = json.loads((ROOT / "reference" / "bds_repplus_counts.json").read_text(encoding="utf-8"))
    hrefs = links()
    rows = []
    for result in simulation["results"]:
        row_id = f"{result['stage']}{SUFFIX[result['stage_type']]}"
        prefix = "/".join(hrefs[(result["xl"], result["combo"])].split("/")[:2])
        href = next((key for key in reference if "/".join(key.split("/")[:2]) == prefix), None)
        observed = next((row for row in reference.get(href, []) if row[0] == row_id), None)
        if observed is None:
            continue
        observed = list(map(int, observed[1:]))
        n, simulated_n = observed[4], result["generated"]
        reference_dirs = observed[5:13]
        differences = []
        chi_square = 0.0
        for label, count in zip(DIRS, reference_dirs):
            reference_p = count / n
            simulated_p = result["directions"].get(label, 0) / simulated_n if simulated_n else 0
            difference = simulated_p - reference_p
            if count:
                chi_square += (simulated_n * difference) ** 2 / (simulated_n * reference_p)
            differences.append({"direction": label, "reference": reference_p, "simulated": simulated_p,
                                "difference_pp": difference * 100})
        label = f"{'XL' if result['xl'] else 'N'}{result['combo']} {row_id}"
        rows.append({"label": label, "reference_n": n, "simulated_n": simulated_n,
                     "reference_seed_sum": sum(reference_dirs), "simulated_seed_sum": sum(result["directions"].values()),
                     "pearson_dir": chi_square, "max_abs_difference_pp": max(abs(row["difference_pp"]) for row in differences),
                     "attempts_mean": sum(int(k) * v for k, v in result["attempts"].items()) / simulated_n,
                     "rooms_mean": result["rooms_total"] / simulated_n,
                     "directions": differences, "failures": result["failures"]})
    return {"source": str(path.relative_to(ROOT)), "comparison": "Repentance+ Dir_* normalized frequency; not seed-paired",
            "rows": rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    for filename in args.files:
        path = ROOT / filename
        report = summarize(path)
        output = path.with_suffix(".summary.json")
        output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        text_path = path.with_suffix(".summary.txt")
        with text_path.open("w", encoding="utf-8") as stream:
            stream.write("Repentance+ Dir_* comparison; Pearson values are not seed-paired validation.\n")
            for row in report["rows"]:
                stream.write(f"{row['label']}: ref={row['reference_n']}, sim={row['simulated_n']}, "
                             f"Pearson={row['pearson_dir']:.2f}, max|diff|={row['max_abs_difference_pp']:.3f}pp, "
                             f"attempts={row['attempts_mean']:.4f}, rooms={row['rooms_mean']:.3f}\n")
        print(f"{path.name}: {len(report['rows'])} compared rows -> {output.name}, {text_path.name}")


if __name__ == "__main__":
    main()
