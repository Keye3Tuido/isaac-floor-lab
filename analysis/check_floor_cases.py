"""Run selected exact-seed native/independent floor comparisons."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_native, generate_independent
from verify_floor_diff import compare, descriptors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", required=True, help="comma-separated stage:type[:seed]")
    parser.add_argument("--detailed", action="store_true")
    parser.add_argument("--output", default="results/floor_cases.json")
    args = parser.parse_args()
    report = []
    for text in args.cases.split(","):
        stage, stage_type, *seed = (int(value, 0) for value in text.split(":"))
        run_seed = seed[0] if seed else 1
        request = {"seed": run_seed, "stage": stage, "stage_type": stage_type,
                   "mode": 0, "all_achievements": True}
        case = {"stage": stage, "stage_type": stage_type, "seed": run_seed}
        try:
            native = generate_native(request, run_seed, detailed=args.detailed)
            independent = generate_independent(request, run_seed)
            case.update(compare(native, independent))
            if not case["match"]:
                case["native_descriptors"] = descriptors(native)
                case["independent_descriptors"] = descriptors(independent)
                if not args.detailed:
                    native = generate_native(request, run_seed, detailed=True)
                trace = ROOT / "results" / f"floor_case_s{stage}t{stage_type}_seed{run_seed}.json"
                trace.write_text(json.dumps({"native": native, "independent": independent}, indent=2), encoding="utf-8")
                case["trace"] = str(trace.relative_to(ROOT))
            print(json.dumps(case), flush=True)
        except Exception as error:
            case["error"] = f"{type(error).__name__}: {error}"
            print(json.dumps(case), flush=True)
        report.append(case)
    (ROOT / args.output).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return int(any(not case.get("match") for case in report))


if __name__ == "__main__":
    raise SystemExit(main())
