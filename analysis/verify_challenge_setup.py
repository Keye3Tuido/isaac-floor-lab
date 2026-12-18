"""Assertions for automatic players.xml/challenges.xml initial-state setup."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from validation import validate
from catalog import load_catalog


def main():
    expected = {
        2: {"active_item_id": 291, "items": {209: 1, 6: 1, 236: 1, 291: 1}, "trinkets": {2: 1}},
        8: {"black_hearts": 6, "soul_hearts": 6, "items": {134: 1, 145: 1, 187: 1}},
        25: {"max_hearts": 18, "red_hearts": 14, "items": {62: 1}},
        37: {"character_id": 18, "innate_items": {584: 1}, "active_item_id": 34},
        38: {"character_id": 18, "innate_items": {584: 1}, "trinkets": {55: 1}},
        44: {"character_id": 37, "items": {175: 1}},
    }
    rows = []
    for challenge, fields in expected.items():
        request = {"seed": 1, "difficulty": "challenge", "challenge_id": challenge,
                   "all_achievements": True}
        try:
            result = validate(request)
            player = result["players"][0]
            passed = result["challenge_initial_applied"]
            for key, value in fields.items():
                if isinstance(value, dict):
                    passed = passed and all(player[key].get(ident) == count
                                            for ident, count in value.items())
                else:
                    passed = passed and player[key] == value
            # Re-validating a normalized request must not grant items/trinkets twice.
            repeated = validate(result)
            passed = passed and repeated["players"] == result["players"]
            row = {"challenge": challenge, "passed": passed}
        except Exception as error:
            row = {"challenge": challenge, "passed": False,
                   "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print("OK" if row["passed"] else "FAIL", row, flush=True)
    explicit = validate({"seed": 1, "difficulty": "challenge", "challenge_id": 37,
                         "players": [{"character_id": 0, "items": {}, "trinkets": {}}]})
    explicit_ok = (not explicit["challenge_initial_applied"]
                   and explicit["players"][0]["character_id"] == 0
                   and explicit["players"][0]["innate_items"] == {})
    secondary_ok = load_catalog()["challenges"]["40"]["starting_items2"] == [245, 76]
    rows.append({"case": "explicit-player-override", "passed": explicit_ok})
    rows.append({"case": "secondary-item-vector-preserved", "passed": secondary_ok})
    report = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    (ROOT / "results" / "challenge-setup-verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{len(rows)}")
    return int(report["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
