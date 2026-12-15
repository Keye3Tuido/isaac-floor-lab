"""Native differential checks for formal Chinese state inputs and boss history."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline

CASES = [
    ("all-unlocks-derived", {"floor_code": "8", "all_achievements": True}, 25),
    ("networked-unlock-override", {"floor_code": "8", "all_achievements": False, "networked_run": True}, 25),
    ("daily-13-fixed", {"floor_code": "5", "all_achievements": True, "daily_challenge_id": 13}, 51),
    ("manual-boss-history", {"floor_code": "3", "all_achievements": True,
                              "boss_history": {"1": [1], "2": [84]}}, None),
    ("quest-path-toggle", {"floor_code": "2c", "all_achievements": True, "quest_path": True}, None),
]


def main():
    rows = []
    for name, patch, expected_boss in CASES:
        request = {"seed": 1, "curse_mode": "auto", **patch}
        try:
            result = generate_pipeline(request)
            bosses = [room["config"]["subtype"] for room in result["native"]["rooms"]
                      if (room.get("config") or {}).get("type") == 5]
            passed = result["verification"]["status"] == "matched"
            if expected_boss is not None:
                passed = passed and expected_boss in bosses
            if name == "networked-unlock-override":
                passed = passed and result["derived"]["shop"]["mask"] == 15 and result["native"]["shop_upgrade_mask"] == 15
            if name == "manual-boss-history":
                passed = passed and result["conditions"]["seen_bosses"] == [1, 84]
            if name == "quest-path-toggle":
                passed = bool(passed and result["native"]["generator_entry"] == 0x74A920
                              and result["conditions"]["game_flags"] & 0x10000)
            row = {"name": name, "passed": passed, "boss_subtypes": bosses,
                   "verification": result["verification"]["status"],
                   "seen_bosses": result["conditions"].get("seen_bosses")}
            if not passed:
                row["comparison"] = result["verification"].get("comparison")
        except Exception as error:
            row = {"name": name, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print(("OK" if row["passed"] else "FAIL"), name, row.get("boss_subtypes", row.get("error")), flush=True)
    output = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    (ROOT / "results" / "new-state-verification.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"passed={output['passed']}/{len(rows)}")
    return int(output["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
