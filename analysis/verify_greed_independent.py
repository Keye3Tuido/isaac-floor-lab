"""Differential checks for the independently reconstructed Greed layout driver."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from boss import BossPools
from config import resources_dir
from floor import FloorOptions
from generation_service import generate_native
from room_config import RoomLibrary
from special_floor import SpecialFloorGenerator
from verify_floor_diff import compare, first_difference


def independent(seed, stage=1, stage_type=0, mode=2):
    resources = resources_dir()
    generator = SpecialFloorGenerator(RoomLibrary(resources / "rooms"), BossPools(resources / "bosspools.xml"))
    options = FloorOptions(0, run_seed=seed, stage=stage, stage_type=stage_type,
                           mode=mode, all_achievements=True)
    return generator.greed(options)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--mode", type=int, choices=(2, 3), default=2)
    parser.add_argument("--stage", type=int, default=1)
    parser.add_argument("--stage-type", type=int, default=0)
    args = parser.parse_args()
    rows = []
    for seed in range(args.start, args.start + args.count):
        request = {"seed": seed, "stage": args.stage, "stage_type": args.stage_type,
                   "mode": args.mode, "all_achievements": True}
        try:
            native = generate_native(request, seed, detailed=True, record_attempts=True)
            result = independent(seed, args.stage, args.stage_type, args.mode)
            comparison = compare(native, result)
            native_rng = [event["after"] for event in native["rng_events"]]
            independent_rng = [event["after"] for event in result["rng_events"]]
            rng_diff = first_difference(native_rng, independent_rng)
            passed = comparison["match"] and rng_diff is None and native["level_rng"] == result["topology"]["rng_after"]
            row = {"seed": seed, "passed": passed, "comparison": comparison,
                   "rng_diff": rng_diff, "native_rng_count": len(native_rng),
                   "independent_rng_count": len(independent_rng),
                   "native_final_rng": native["level_rng"],
                   "independent_final_rng": result["topology"]["rng_after"]}
            if not passed:
                row["native_rooms"] = native["rooms"]
                row["independent_rooms"] = result["rooms"]
                row["native_selects"] = [{key: event.get(key) for key in
                                          ("sequence", "args", "required_doors", "subtype")}
                                         for event in native["events"]
                                         if event["name"] == "SelectRoomConfig" and event["phase"] == "enter"]
                row["independent_selects"] = [event for event in result["events"]
                                               if event["name"] == "SelectRoomConfig"]
        except Exception as error:
            row = {"seed": seed, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print("OK" if row["passed"] else "FAIL", seed,
              row.get("comparison", row.get("error")), row.get("rng_diff", ""), flush=True)
    report = {"mode": args.mode, "stage": args.stage, "stage_type": args.stage_type,
              "passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    path = ROOT / "results" / f"greed-independent-m{args.mode}-s{args.stage}t{args.stage_type}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{len(rows)}")
    return int(report["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
