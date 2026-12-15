"""Full-trace differential test of the 43-case ordinary-path matrix (not exhaustive floors)."""
from pathlib import Path
import argparse
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_native, generate_independent
from verify_floor_diff import compare, descriptors
from verify_native_layers import LAYERS
from seeds import seed_to_string
from console_stage import console_stage


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=lambda value: int(value, 0), default=1)
    parser.add_argument("--output", default="results/floor_matrix.json")
    parser.add_argument("--save-traces", type=int, default=5)
    parser.add_argument("--layers", help="Optional comma-separated stage:type cases for focused rechecks")
    args = parser.parse_args()
    layers = LAYERS if not args.layers else [tuple(map(int, token.split(":")))
                                             for token in args.layers.split(",")]
    started = time.perf_counter()
    cases, failures, errors = [], [], []
    for stage, stage_type in layers:
        request = {"seed": args.seed, "stage": stage, "stage_type": stage_type,
                   "floor_code": console_stage(stage, stage_type), "mode": 0, "all_achievements": True}
        case = {"stage": stage, "stage_type": stage_type}
        try:
            native = generate_native(request, args.seed, detailed=False, record_attempts=True)
            independent = generate_independent(request, args.seed)
            comparison = compare(native, independent)
            case.update(comparison)
            if not comparison["match"]:
                failure = dict(case)
                failure["native_descriptors"] = descriptors(native)
                failure["independent_descriptors"] = descriptors(independent)
                if len(failures) < args.save_traces:
                    native = generate_native(request, args.seed, detailed=True)
                    path = ROOT / "results" / f"floor_matrix_s{stage}t{stage_type}.json"
                    path.write_text(json.dumps({"native": native, "independent": independent}, indent=2), encoding="utf-8")
                    failure["trace"] = str(path.relative_to(ROOT))
                failures.append(failure)
            print(f"{'OK' if comparison['match'] else 'MISMATCH'} stage={stage} type={stage_type} "
                  f"rooms={comparison['native_rooms']}/{comparison['independent_rooms']}", flush=True)
        except Exception as error:
            case["error"] = f"{type(error).__name__}: {error}"
            errors.append(case)
            print(f"ERROR stage={stage} type={stage_type}: {case['error']}", flush=True)
        cases.append(case)
        # Preserve completed checks if a later seed exceeds the execution budget.
        partial = {"seed": args.seed, "seed_text": seed_to_string(args.seed),
                   "scope": "43-case ordinary-path matrix, not all floors or item combinations",
                   "comparison_mode": "descriptors+topology+every_attempt",
                   "completed": len(cases), "layers": len(layers),
                   "matched": sum(row.get("match", False) for row in cases),
                   "mismatch_count": len(failures), "error_count": len(errors),
                   "cases": cases, "failures": failures, "errors": errors,
                   "seconds": time.perf_counter() - started}
        (ROOT / args.output).write_text(json.dumps(partial, indent=2), encoding="utf-8")
    matched = sum(case.get("match", False) for case in cases)
    report = {"seed": args.seed, "seed_text": seed_to_string(args.seed),
              "scope": "43-case ordinary-path matrix, not all floors or item combinations",
              "comparison_mode": "descriptors+topology+every_attempt",
              "completed": len(cases), "layers": len(layers),
              "matched": matched, "mismatch_count": len(failures), "error_count": len(errors),
              "cases": cases, "failures": failures, "errors": errors,
              "seconds": time.perf_counter() - started}
    (ROOT / args.output).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"matched={matched}/{len(layers)}; mismatches={len(failures)}; errors={len(errors)}", flush=True)
    return int(bool(failures or errors))


if __name__ == "__main__":
    raise SystemExit(main())
