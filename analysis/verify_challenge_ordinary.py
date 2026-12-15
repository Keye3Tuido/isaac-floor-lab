"""Verify ordinary-floor generation for every non-44 challenge id."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("challenges", nargs="*", type=int)
    parser.add_argument("--seeds", default="1,2")
    parser.add_argument("--output", default="results/ordinary-challenge-verification.json")
    args = parser.parse_args()
    challenges = args.challenges or [*range(1, 44), 45]
    seeds = [int(value, 0) for value in args.seeds.split(",")]
    cases = [(challenge, 1, seed) for challenge in challenges for seed in seeds]
    cases += [(challenge, stage, seed) for challenge in (32, 34, 36) if challenge in challenges
              for stage in (3, 5, 7) for seed in (1, 2, 3)]
    rows = []
    for challenge, stage, seed in cases:
        name = f"challenge-{challenge}/stage-{stage}/seed-{seed}"
        try:
            result = generate_pipeline({"seed": seed, "stage": stage, "stage_type": 0,
                                        "challenge_id": challenge, "all_achievements": True,
                                        "curse_mode": "auto"})
            row = {"name": name,
                   "passed": result["verification"]["status"] == "matched"
                   and result["derived"].get("curses", {}).get("matched", False)
                   and result["derived"].get("shop_comparison", {}).get("matched", False),
                   "verification": result["verification"]}
            if not row["passed"]:
                row["native_rooms"] = result["native"]["rooms"] if result["native"] else None
                row["independent_rooms"] = result["independent"]["rooms"]
        except Exception as error:
            row = {"name": name, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        if not row["passed"]:
            print("FAIL", name, row.get("verification", row.get("error")), flush=True)
        elif len(rows) % 10 == 0:
            print("OK", len(rows), name, flush=True)
    report = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    path = ROOT / args.output
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{len(rows)}")
    return int(report["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
