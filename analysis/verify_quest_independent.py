"""Full native differentials for the alternate-route backwards floor driver."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline
from verify_floor_diff import first_difference


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--stage", type=int, default=2)
    parser.add_argument("--stage-type", type=int, default=4)
    parser.add_argument("--hard", action="store_true")
    parser.add_argument("--detailed-rng", action="store_true")
    args = parser.parse_args()
    rows = []
    for seed in range(args.start, args.start + args.count):
        request = {"seed": seed, "stage": args.stage, "stage_type": args.stage_type,
                   "mode": int(args.hard), "quest_path": True, "all_achievements": True,
                   "curse_mode": "auto"}
        try:
            result = generate_pipeline(request, native_detailed=args.detailed_rng)
            native, independent = result["native"], result["independent"]
            if native is None:
                raise RuntimeError(result["verification"].get("reason", "原生验证不可用"))
            boundary = next((event["sequence"] for event in native["events"]
                             if event["name"] == "QuestHistoryInitialized"), -1)
            native_rng = [event["after"] for event in native["rng_events"]
                          if event["stream"] == "level" and event["event_index"] > boundary]
            independent_rng = [event["after"] for event in independent["rng_events"]]
            rng_diff = first_difference(native_rng, independent_rng) if args.detailed_rng else None
            passed = (result["verification"]["status"] == "matched" and rng_diff is None
                      and native["level_rng"] == independent["level_rng"]
                      and native["generator_entry"] == 0x74A920)
            row = {"seed": seed, "passed": passed, "rng_checked": args.detailed_rng,
                   "comparison": result["verification"]["comparison"], "rng_diff": rng_diff,
                   "native_rng_count": len(native_rng), "independent_rng_count": len(independent_rng),
                   "native_final_rng": native["level_rng"], "independent_final_rng": independent["level_rng"],
                   "attempts": [len(native["attempts"]), len(independent["attempts"])],
                   "native_special_results": [bool(event["result"]) for event in native["events"]
                                               if event["name"] == "PlaceSpecialRooms" and event["phase"] == "return"],
                   "independent_special_results": [{"accepted": event["accepted"], "fail_step": event["fail_step"],
                                                     "level_seed": event["level_seed"]}
                                                    for event in independent.get("history_events", [])
                                                    if event["name"] == "post_topology_result"],
                   "native_targets": [event["args"][0] for event in native["events"]
                                      if event["name"] == "GenerateTopology" and event["phase"] == "enter"],
                   "independent_targets": [event["target"] for event in independent.get("history_events", [])
                                            if event["name"] == "topology_attempt"]}
            if not passed:
                row["native_rooms"] = native["rooms"]
                row["independent_rooms"] = independent["rooms"]
        except Exception as error:
            row = {"seed": seed, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print("OK" if row["passed"] else "FAIL", seed,
              row.get("comparison", row.get("error")), row.get("rng_diff", ""), flush=True)
    report = {"stage": args.stage, "stage_type": args.stage_type, "hard": args.hard,
              "passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    path = ROOT / "results" / f"quest-independent-s{args.stage}t{args.stage_type}-m{int(args.hard)}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{len(rows)}")
    return int(report["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
