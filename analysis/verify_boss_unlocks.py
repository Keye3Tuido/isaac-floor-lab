"""Differentially verify Double Trouble achievement gates and online overrides."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline


def main():
    cases = [
        ("all-unlocked", {"all_achievements": True}),
        ("none-unlocked", {"all_achievements": False, "achievements": []}),
        ("partial-boss-unlocks", {"all_achievements": False,
                                  "achievements": [16, 17, 18, 68, 346, 347]}),
        ("online-override", {"all_achievements": False, "achievements": [],
                             "networked_run": True}),
    ]
    rows = []
    for name, patch in cases:
        request = {"seed": 1, "stage": 3, "stage_type": 0, "challenge_id": 34,
                   "curse_mode": "auto", **patch}
        try:
            result = generate_pipeline(request)
            native_bosses = [{"subtype": room["config"]["subtype"], "variant": room["config"]["variant"]}
                             for room in (result["native"] or {}).get("rooms", [])
                             if (room.get("config") or {}).get("type") == 5]
            independent_bosses = [{"subtype": room["config"]["subtype"], "variant": room["config"]["variant"]}
                                  for room in result["independent"]["rooms"]
                                  if (room.get("config") or {}).get("type") == 5]
            row = {"case": name, "passed": result["verification"]["status"] == "matched",
                   "verification": result["verification"],
                   "native_bosses": native_bosses, "independent_bosses": independent_bosses}
        except Exception as error:
            row = {"case": name, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print("OK" if row["passed"] else "FAIL", name,
              row.get("verification", row.get("error")), flush=True)
    report = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    (ROOT / "results" / "boss-unlocks-verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{len(rows)}")
    return int(report["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
