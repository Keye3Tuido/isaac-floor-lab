"""Differential-test complete native floors against the independent implementation.

Comparison is by native room descriptors and generation decisions, never by
frequency distributions from the BDS test mod.
"""
from pathlib import Path
import argparse
from collections import Counter
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_native, generate_independent
from seeds import seed_to_string

# The temporary native topology does not use its invisible bit consistently for
# special rooms assigned from dead ends. Hidden identity is checked by RoomType.
TOPOLOGY_FIELDS = ("index", "x", "y", "shape", "direction", "parent_x", "parent_y",
                   "distance", "required_doors", "dead_end")
CONFIG_FIELDS = ("stage", "index", "type", "variant", "subtype", "shape", "doors")


def descriptors(result):
    # Devil's Crown 0x800 is modeled. Other native flags (including the
    # devil/angel 0x10 state machine) are reported separately by compare().
    return sorted((room["grid_index"],) + tuple(room["config"][key] for key in CONFIG_FIELDS) + (room.get("flags", 0) & 0x800,)
                  for room in result["rooms"] if room.get("config"))


def topology(rooms):
    return [tuple(room.get(key) for key in TOPOLOGY_FIELDS) for room in rooms]


def attempts(result, native):
    source = result.get("attempts", [])
    rows = []
    for index, attempt in enumerate(source):
        rooms = attempt["rooms"] if native else attempt
        rows.extend((index,) + row for row in topology(rooms))
    return rows


def first_difference(left, right):
    for index, (a, b) in enumerate(zip(left, right)):
        if a != b:
            return {"index": index, "native": a, "independent": b}
    if len(left) != len(right):
        return {"index": min(len(left), len(right)), "native_count": len(left), "independent_count": len(right)}
    return None


def compare(native, independent, detailed=True):
    descriptor_diff = first_difference(descriptors(native), descriptors(independent))
    topology_diff = first_difference(topology(native["topology"]["rooms"]),
                                     topology(independent["topology"]["rooms"])) if detailed else None
    attempt_diff = first_difference(attempts(native, True), attempts(independent, False)) if detailed else None
    def untracked(result):
        return sorted((room["grid_index"], room["config"]["type"], room.get("flags", 0) & ~0x800)
                      for room in result["rooms"] if room.get("config") and room.get("flags", 0) & ~0x800)
    untracked_flag_diff = first_difference(untracked(native), untracked(independent))
    return {"match": not any((descriptor_diff, topology_diff, attempt_diff)),
            "descriptor_diff": descriptor_diff, "topology_diff": topology_diff,
            "attempt_diff": attempt_diff, "untracked_flag_diff": untracked_flag_diff,
            "native_rooms": native["room_count"], "independent_rooms": independent["room_count"],
            "native_attempts": len(native.get("attempts", [])),
            "independent_attempts": len(independent.get("attempts", []))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", default="reference/request_seed1.json")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--save-traces", type=int, default=3)
    parser.add_argument("--detailed", action="store_true", help="save full per-function diagnostic events on mismatch; every attempt is always compared")
    parser.add_argument("--output", default="results/floor_diff.json")
    args = parser.parse_args()
    base = json.loads((ROOT / args.request).read_text(encoding="utf-8"))
    started = time.perf_counter()
    mismatches, errors, cases = [], [], []
    failure_kinds = Counter()
    for run_seed in range(args.start, args.start + args.count):
        request = dict(base)
        request["seed"] = run_seed
        case = {"run_seed": run_seed, "seed_text": seed_to_string(run_seed),
                "stage": request.get("stage", 1), "stage_type": request.get("stage_type", 0),
                "mode": request.get("mode", 0)}
        try:
            # Keep all topology attempts even when omitting expensive diagnostics.
            native = generate_native(request, run_seed, detailed=False, record_attempts=True)
            independent = generate_independent(request, run_seed)
            comparison = compare(native, independent)
            case.update(comparison)
            cases.append(case)
            if not comparison["match"]:
                index = len(mismatches)
                kinds = [name[:-5] for name in ("descriptor_diff", "topology_diff", "attempt_diff") if comparison[name]]
                failure_kinds.update(kinds)
                mismatch = dict(case)
                mismatch["native_descriptors"] = descriptors(native)
                mismatch["independent_descriptors"] = descriptors(independent)
                if index < args.save_traces:
                    if not args.detailed:
                        native = generate_native(request, run_seed, detailed=True)
                    trace_path = ROOT / "results" / f"floor_diff_seed{run_seed}_s{case['stage']}t{case['stage_type']}.json"
                    trace_path.write_text(json.dumps({"native": native, "independent": independent}, indent=2), encoding="utf-8")
                    mismatch["trace"] = str(trace_path.relative_to(ROOT))
                mismatches.append(mismatch)
                print(f"MISMATCH seed={run_seed} kinds={','.join(kinds)} "
                      f"rooms={comparison['native_rooms']}/{comparison['independent_rooms']}", flush=True)
            elif run_seed % 10 == 0 or run_seed == args.start:
                print(f"match seed={run_seed} rooms={native['room_count']}", flush=True)
        except Exception as error:
            case["error"] = f"{type(error).__name__}: {error}"
            errors.append(case)
            print(f"ERROR seed={run_seed}: {case['error']}", flush=True)
    matched = sum(case.get("match", False) for case in cases)
    report = {"request": base, "start": args.start, "count": args.count,
              "comparison_mode": "descriptors+topology+every_attempt",
              "completed": len(cases), "matched": matched, "mismatch_count": len(mismatches),
              "error_count": len(errors), "failure_kinds": dict(failure_kinds),
              "cases": cases, "mismatches": mismatches, "errors": errors,
              "seconds": time.perf_counter() - started}
    path = ROOT / args.output
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"matched={matched}/{args.count}; mismatches={len(mismatches)}; errors={len(errors)}; "
          f"seconds={report['seconds']:.3f}", flush=True)
    return int(bool(mismatches or errors))


if __name__ == "__main__":
    raise SystemExit(main())
