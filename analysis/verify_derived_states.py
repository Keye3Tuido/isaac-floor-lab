"""Differential checks for shop derivation and explicit trinket ownership states."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline


def player(**values):
    return {"character_id": 0, "items": {}, "trinket_entries": [], **values}


CASES = [
    ("shop-none", {}, 0),
    ("shop-level-achievement-1", {"achievements": [151]}, 1),
    ("shop-level-achievements-1-2", {"achievements": [151, 152]}, 3),
    ("shop-all-achievements", {"all_achievements": True}, 15),
    ("shop-persistent-single", {"persistent_mode": 2}, 0),
    ("shop-persistent-coop", {"persistent_mode": 2, "players": [player(), player()]}, 15),
    ("shop-normal-coop-no-upgrades", {"players": [player(), player()]}, 0),
    ("shop-persistent-blocked", {"persistent_mode": 2, "unlock_overrides_blocked": True}, 15),
    ("shop-manual-override", {"all_achievements": True, "shop_mode": "override", "shop_upgrade_mask": 0}, 0),
    ("trinket-two-with-second-slot", {"players": [player(items={139: 1}, trinket_entries=[{"id": 152, "normal": 1, "golden": 1, "swallowed": False}])]}, 0, True),
    ("trinket-two-without-second-slot", {"players": [player(trinket_entries=[{"id": 152, "normal": 1, "golden": 1, "swallowed": False}])]}, 0, False),
    ("trinket-golden-origin-swallowed", {"players": [player(trinket_entries=[{"id": 152, "normal": 0, "golden": 1, "swallowed": True}])]}, 0, False),
    ("trinket-golden-history", {"players": [player(trinket_history={152: 1}, golden_trinket_history={152: 1})]}, 0, True),
    ("trinket-fragmented-swallowed", {"players": [player(trinket_entries=[{"id": 102, "normal": 1, "golden": 0, "swallowed": True}])]}, 0, None),
]


def main():
    rows = []
    for case in CASES:
        name, patch, mask, *golden = case
        request = {"seed": 1, "stage": 3, "stage_type": 0, "difficulty": "normal",
                   "curse_mode": "auto", "all_achievements": False, "players": [player()], **patch}
        try:
            result = generate_pipeline(request)
            derived = result["derived"]
            shop = derived["shop_comparison"]
            curses = derived["curses"]
            golden_queries = [entry["result"] for entry in (result.get("native") or {}).get("substitutions", [])
                              if entry["name"] == "PlayerHasGoldenTrinket" and entry["query"] == 152]
            golden_ok = not golden or not golden_queries or all(bool(value) == golden[0] for value in golden_queries)
            passed = (derived["shop"]["mask"] == mask and result["verification"]["status"] == "matched"
                      and shop["matched"] and shop["mask_matched"] and curses["matched"] and golden_ok)
            row = {"name": name, "passed": passed, "expected_mask": mask,
                   "independent_mask": derived["shop"]["mask"], "native_mask": shop["native_upgrade_mask"],
                   "native_shop_subtypes": shop["native_subtypes"], "verification": result["verification"]["status"],
                   "golden_queries": golden_queries, "expected_golden": golden[0] if golden else None}
            if not golden_queries and golden:
                row["golden_note"] = "No golden query was reached on this map path; not treated as a direct query check"
            if not passed:
                row["derived"] = derived
                row["comparison"] = result["verification"].get("comparison")
        except Exception as error:
            row = {"name": name, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print(("OK" if row["passed"] else "FAIL"), name, row.get("native_shop_subtypes"), flush=True)
    output = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    (ROOT / "results" / "derived-state-verification.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"passed={output['passed']}/{len(rows)}")
    return int(output["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
