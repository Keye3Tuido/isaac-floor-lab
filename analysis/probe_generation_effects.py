"""Probe one generation-affecting candidate at a time against native x86."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline, generate_independent
from verify_floor_diff import compare

CASES = [
    ("book-history-bit", "1", {"book_picked_up": True}, 8),
    ("treasure-rooms-skipped", "3", {"treasure_rooms_skipped": 1}, 0),
    ("game-curses-maze", "3", {"game_curses": 32}, 0),
    ("knife-piece-1", "4c", {"items": {626: 1}}, 626),
    ("black-candle", "1", {"items": {260: 1}}, 260),
    ("black-candle-cursed", "1", {"items": {260: 1}, "curse_mode": "override", "level_curses": 2}, 260),
    ("bible-active", "1", {"active_item_id": 33}, 33),
    ("bible-blue-womb", "9", {"active_item_id": 33}, 33),
    ("more-options", "1", {"items": {414: 1}}, 414),
    ("moms-shovel", "9", {"items": {552: 1}}, 552),
    ("xray-vision", "1", {"items": {76: 1}}, 76),
    ("spelunker-hat", "1", {"items": {91: 1}}, 91),
    ("key-piece-1", "10", {"items": {238: 1}}, 238),
    ("key-piece-2", "10", {"items": {239: 1}}, 239),
    ("devils-crown", "1", {"trinkets": {146: 1}}, 146),
    ("golden-horse-shoe", "2", {"trinkets": {82: 1}}, 82),
    ("pay-to-win", "2", {"trinkets": {112: 1}}, 112),
    ("rib-of-greed", "1", {"difficulty": "greed", "trinkets": {84: 1}}, 84),
    ("myosotis", "1", {"trinkets": {137: 1}}, 137),
    ("number-magnet", "1", {"trinkets": {174: 1}}, 174),
    ("broken-glasses", "1", {"trinkets": {187: 1}}, 187),
]


def main():
    rows = []
    selected = CASES if len(sys.argv) == 1 else [case for case in CASES if sys.argv[1] in case[0]]
    for name, floor, patch, ident in selected:
        base = {"seed": 1, "floor_code": floor, "all_achievements": True,
                "miniboss_history_mode": "override"}
        try:
            baseline = generate_independent(base, 1)
            result = generate_pipeline({**base, **patch})
            native = result["native"]
            native_effect = not compare(native, baseline)["match"] if native else None
            queries = [{"name": entry["name"], "site": entry.get("site"), "result": entry["result"]}
                       for entry in (native or {}).get("substitutions", [])
                       if entry.get("query") == ident]
            row = {"name": name, "floor": floor, "verification": result["verification"]["status"],
                   "native_map_changed": native_effect, "queries": queries}
            if result["verification"]["status"] != "matched":
                row["comparison"] = result["verification"].get("comparison")
        except Exception as error:
            row = {"name": name, "floor": floor, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    (ROOT / "results" / "generation_effect_probe.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
