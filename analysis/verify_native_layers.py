"""Smoke-test the native generator across 43 ordinary console-floor variants."""
from pathlib import Path
import argparse
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from seeds import seed_to_string

LAYERS = [(1, 0), (1, 1), (1, 2), (1, 4), (1, 5),
          (2, 0), (2, 1), (2, 2), (2, 4), (2, 5),
          (3, 0), (3, 1), (3, 2), (3, 4), (3, 5),
          (4, 0), (4, 1), (4, 2), (4, 4), (4, 5),
          (5, 0), (5, 1), (5, 2), (5, 4), (5, 5),
          (6, 0), (6, 1), (6, 2), (6, 4), (6, 5),
          (7, 0), (7, 1), (7, 2), (7, 4),
          (8, 0), (8, 1), (8, 2), (8, 4),
          (10, 0), (10, 1), (11, 0), (11, 1), (12, 0)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--output", default="results/native_all_layers_smoke.json")
    args = parser.parse_args()
    results, failures = [], []
    started = time.perf_counter()
    for run_seed in range(args.start, args.start + args.count):
        for stage, stage_type in LAYERS:
            case = {"run_seed": run_seed, "seed_text": seed_to_string(run_seed),
                    "stage": stage, "stage_type": stage_type}
            try:
                runtime = FloorRuntime(NativeInput(run_seed=run_seed, stage=stage, stage_type=stage_type,
                                                   all_achievements=True))
                generated = runtime.generate()
                case.update(ok=True, rooms=generated["room_count"],
                            attempts=sum(event["name"] == "PlaceSpecialRooms" and event["phase"] == "enter"
                                         for event in generated["events"]),
                            entry=generated["generator_entry"], level_rng=generated["level_rng"],
                            events=len(generated["events"]), rng_writes=len(generated["rng_events"]))
                results.append(case)
                print(f"OK seed={run_seed} stage={stage} type={stage_type} rooms={case['rooms']}", flush=True)
            except Exception as error:
                case.update(ok=False, error=str(error))
                failures.append(case)
                print(f"FAIL seed={run_seed} stage={stage} type={stage_type}: {error}", flush=True)
    report = {"cases": len(LAYERS) * args.count, "matched": len(results), "failures": failures,
              "results": results, "seconds": time.perf_counter() - started}
    (ROOT / args.output).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"matched={len(results)}/{len(LAYERS) * args.count}; failures={len(failures)}", flush=True)


if __name__ == "__main__":
    main()
