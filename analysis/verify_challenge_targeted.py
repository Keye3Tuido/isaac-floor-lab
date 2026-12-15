"""Small incremental native differentials for challenge-specific map rules."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline


def main():
    challenges = [int(value) for value in sys.argv[1:]] or [1, 2, 21, 26, 32, 34, 36]
    rows = []
    for challenge in challenges:
        request = {"seed": 1, "stage": 1, "stage_type": 0, "challenge_id": challenge,
                   "all_achievements": True, "curse_mode": "auto"}
        try:
            result = generate_pipeline(request)
            native = result["native"]
            row = {"challenge": challenge,
                   "passed": result["verification"]["status"] == "matched"
                   and result["derived"].get("curses", {}).get("matched", False)
                   and result["derived"].get("shop_comparison", {}).get("matched", False),
                   "verification": result["verification"],
                   "curses": result["derived"].get("curses"),
                   "shop": result["derived"].get("shop_comparison"),
                   "native_rooms": native["room_count"] if native else None,
                   "independent_rooms": result["independent"]["room_count"]}
            if not row["passed"]:
                row["native_descriptors"] = native["rooms"] if native else None
                row["independent_descriptors"] = result["independent"]["rooms"]
        except Exception as error:
            row = {"challenge": challenge, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print("OK" if row["passed"] else "FAIL", challenge,
              row.get("verification", row.get("error")), flush=True)
    path = ROOT / "results" / "challenge-targeted-verification.json"
    path.write_text(json.dumps({"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}, indent=2), encoding="utf-8")
    print(f"passed={sum(row['passed'] for row in rows)}/{len(rows)}")
    return int(any(not row["passed"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
