"""Differentially verify the independent five-partition Challenge 44 driver."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--detailed-rng", action="store_true")
    args = parser.parse_args()
    rows = []
    for seed in range(args.start, args.start + args.count):
        request = {"seed": seed, "stage": 1, "stage_type": 0, "challenge_id": 44,
                   "all_achievements": True, "curse_mode": "auto"}
        try:
            result = generate_pipeline(request, native_detailed=args.detailed_rng)
            native = result["native"]
            independent = result["independent"]
            row = {"seed": seed,
                   "native_rooms": native["room_count"] if native else None,
                   "independent_rooms": independent["room_count"],
                   "native_rng": native.get("level_rng") if native else None,
                   "independent_rng": independent["topology"]["rng_after"],
                   "verification": result["verification"],
                   "curses": result["derived"].get("curses"),
                   "shop": result["derived"].get("shop_comparison")}
            row["passed"] = (row["verification"]["status"] == "matched"
                             and row["native_rng"] == row["independent_rng"]
                             and bool(row["curses"] and row["curses"]["matched"])
                             and bool(row["shop"] and row["shop"]["matched"]))
            if args.detailed_rng and native:
                native_rng = [(event["stream"], event["site"], event["before"], event["after"])
                              for event in native["rng_events"] if event["stream"] == "level"]
                independent_rng = [(event["stream"], event["site"], event["before"], event["after"])
                                   for event in independent["rng_events"] if event["stream"] == "level"]
                row["rng_event_counts"] = [len(native_rng), len(independent_rng)]
                row["rng_match"] = native_rng == independent_rng
                row["passed"] = row["passed"] and row["rng_match"]
                if not row["rng_match"]:
                    row["native_rng_events"] = native_rng
                    row["independent_rng_events"] = independent_rng
            if not row["passed"]:
                (ROOT / "results" / f"challenge44-mismatch-s{seed}.json").write_text(
                    json.dumps(result, indent=2), encoding="utf-8")
        except Exception as error:
            row = {"seed": seed, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print("OK" if row["passed"] else "FAIL", seed,
              {key: value for key, value in row.items()
               if key not in ("native_rng_events", "independent_rng_events")}, flush=True)
    report = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    path = ROOT / "results" / "challenge44-independent-verification.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{report['total']}")
    return int(report["passed"] != report["total"])


if __name__ == "__main__":
    raise SystemExit(main())
