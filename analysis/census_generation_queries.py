"""Census item, trinket and achievement queries made by native floor generation."""
from pathlib import Path
import argparse
import collections
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from generation_service import generate_native
from catalog import load_catalog

CASES = [
    ("Basement I", {"floor_code": "1"}),
    ("Downpour II", {"floor_code": "2c"}),
    ("Mines II", {"floor_code": "4c"}),
    ("Depths II", {"floor_code": "6"}),
    ("Womb I", {"floor_code": "7"}),
    ("Womb II", {"floor_code": "8"}),
    ("Sheol", {"floor_code": "10"}),
    ("Cathedral", {"floor_code": "10a"}),
    ("Dark Room", {"floor_code": "11"}),
    ("The Void", {"floor_code": "12"}),
    ("Greed Basement", {"floor_code": "1", "difficulty": "greed"}),
    ("Ultra Greed", {"floor_code": "7", "difficulty": "greedier"}),
    ("Home", {"floor_code": "13"}),
    ("Quest Downpour II", {"floor_code": "2c", "quest_path": True}),
    ("Challenge 44", {"floor_code": "1", "difficulty": "challenge", "challenge_id": 44}),
]
LOADED_ITEMS = {ident: 1 for ident in (33, 76, 91, 139, 158, 194, 238, 239, 260, 414, 439, 458,
                                        550, 552, 589, 599, 626, 669)}
LOADED_TRINKETS = {ident: 1 for ident in (82, 83, 84, 102, 110, 111, 112, 137, 146, 152, 155, 161, 174, 187)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--loaded", action="store_true")
    parser.add_argument("--output", default="results/generation_query_census.json")
    args = parser.parse_args()
    catalog = load_catalog()
    aggregate = {}
    rows = []
    for name, patch in CASES:
        request = {"seed": 1, "all_achievements": True, "curse_mode": "override",
                   "miniboss_history_mode": "override", **patch}
        if args.loaded:
            request.update(items=LOADED_ITEMS, trinkets=LOADED_TRINKETS,
                           golden_trinkets=[152], active_item_id=33)
        try:
            result = generate_native(request, 1, detailed=False, record_attempts=False)
            entries = [(entry["name"], entry["query"], entry.get("site"), entry["result"])
                       for entry in result.get("substitutions", []) if isinstance(entry.get("query"), int)]
            entries.extend(("AchievementRead", entry["query"], entry.get("site"), entry["result"])
                           for entry in result.get("achievement_queries", []))
            for kind, ident, site, value in entries:
                key = (kind, int(ident))
                record = aggregate.setdefault(key, {"kind": kind, "id": int(ident), "sites": set(),
                                                    "cases": set(), "results": set()})
                if site is not None:
                    record["sites"].add(site)
                record["cases"].add(name)
                record["results"].add(int(value))
            rows.append({"case": name, "passed": True, "queries": len(entries),
                         "generator_entry": result["generator_entry"]})
            print("OK", name, "queries", len(entries), flush=True)
        except Exception as error:
            rows.append({"case": name, "passed": False, "error": f"{type(error).__name__}: {error}"})
            print("FAIL", name, rows[-1]["error"], flush=True)
    output = []
    for (kind, ident), record in sorted(aggregate.items()):
        group = "achievements" if kind == "AchievementRead" else "trinkets" if "Trinket" in kind else "collectibles"
        entry = catalog.get(group, {}).get(str(ident), {})
        output.append({"kind": kind, "id": ident, "name": entry.get("name", "未收录"),
                       "sites": [f"0x{site:08X}" for site in sorted(record["sites"])],
                       "cases": sorted(record["cases"]), "results": sorted(record["results"])})
    report = {"loaded": args.loaded, "cases": rows, "queries": output}
    path = ROOT / args.output
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"cases={sum(row['passed'] for row in rows)}/{len(rows)}; unique_queries={len(output)}")
    for entry in output:
        print(entry["kind"], entry["id"], entry["name"], ",".join(entry["sites"]))


if __name__ == "__main__":
    main()
