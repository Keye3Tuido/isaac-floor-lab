"""Native regression matrix for the user-selectable generation-effect catalog."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from generation_service import generate_pipeline
from catalog import load_catalog
from generation_effects import COLLECTIBLE_EFFECTS, TRINKET_EFFECTS, ACHIEVEMENT_EFFECTS

CASES = [
    ("book-history", "1", {"book_picked_up": True}),
    ("knife-piece-seed-1", "4c", {"items": {626: 1}}),
    ("knife-piece-seed-2", "4c", {"seed": 2, "items": {626: 1}}),
    ("bible-active-ordinary", "1", {"active_item_id": 33}),
    ("bible-active-blue-womb", "9", {"active_item_id": 33}),
    ("golden-horse-shoe", "2", {"trinkets": {82: 1}}),
    ("pay-to-win", "2", {"trinkets": {112: 1}}),
    ("horse-and-pay-to-win", "2", {"trinkets": {82: 1, 112: 1}}),
    ("horse-layered", "2", {"items": {139: 1}, "trinkets": {82: 2}, "golden_trinkets": [82]}),
    ("daily-19-treasure", "2", {"daily_challenge_id": 19}),
    ("devils-crown-flags", "1", {"trinkets": {146: 1}}),
    ("devils-crown-greed", "1", {"difficulty": "greed", "trinkets": {146: 1}}),
]


def main():
    rows = []
    catalog = load_catalog()
    expected = {"collectibles": 11, "trinkets": 10, "achievements": 21}
    definitions = {"collectibles": COLLECTIBLE_EFFECTS, "trinkets": TRINKET_EFFECTS, "achievements": ACHIEVEMENT_EFFECTS}
    for kind, count in expected.items():
        actual = sum(bool(entry.get("affects_generation")) for entry in catalog[kind].values())
        passed = actual == count == len(definitions[kind]) and all(
            catalog[kind][str(ident)].get("generation_effect") for ident in definitions[kind])
        rows.append({"name": f"catalog-{kind}", "passed": passed, "actual": actual, "expected": count})
    for kind, ident in (("collectibles", 1), ("collectibles", 260), ("trinkets", 1), ("trinkets", 137), ("achievements", 1)):
        entry = catalog[kind][str(ident)]
        rows.append({"name": f"irrelevant-{kind}-{ident}",
                     "passed": entry["affects_generation"] is False and entry["relevance_message"] == "不影响楼层生成"})
    for name, floor, patch in CASES:
        request = {"seed": 1, "floor_code": floor, "all_achievements": True,
                   "miniboss_history_mode": "override", **patch}
        try:
            result = generate_pipeline(request)
            passed = result["verification"]["status"] == "matched"
            if name.startswith("knife-piece"):
                passed = passed and sum(room.get("why") == "button" for room in result["independent"]["rooms"]) == 2
            if name.startswith("devils-crown"):
                native_flags = [room.get("flags", 0) for room in result["native"]["rooms"] if room.get("config", {}).get("type") == 4]
                independent_flags = [room.get("flags", 0) for room in result["independent"]["rooms"] if room.get("config", {}).get("type") == 4]
                passed = passed and any(flags & 0x800 for flags in native_flags) and native_flags == independent_flags
                if name == "devils-crown-greed":
                    native_flagged = [room["grid_index"] for room in result["native"]["rooms"]
                                      if room.get("config", {}).get("type") == 4 and room.get("flags", 0) & 0x800]
                    passed = passed and native_flagged == [85]
            row = {"name": name, "passed": passed, "verification": result["verification"]["status"]}
            if not passed:
                row["comparison"] = result["verification"].get("comparison")
        except Exception as error:
            row = {"name": name, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print("OK" if row["passed"] else "FAIL", name, flush=True)
    report = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    (ROOT / "results" / "generation-effect-verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{report['total']}")
    return int(report["passed"] != report["total"])


if __name__ == "__main__":
    raise SystemExit(main())
