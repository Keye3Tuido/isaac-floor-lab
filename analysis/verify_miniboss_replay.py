"""Verify automatic route replay against explicit native history inputs."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from generation_service import generate_pipeline
from validation import validate


def request(seed=1, **patch):
    return {"seed": seed, "stage": 4, "stage_type": 0, "all_achievements": True,
            "miniboss_history_mode": "auto", **patch}


def main():
    rows = []
    masks = {}
    for seed in range(1, 17):
        normalized = validate(request(seed))
        masks[seed] = normalized["miniboss_history"]
    selected = [seed for seed, mask in masks.items() if mask][:2]
    empty = next((seed for seed, mask in masks.items() if not mask), None)
    seeds = ([empty] if empty is not None else []) + selected
    for seed in seeds:
        name = f"auto-seed-{seed}-mask-{masks[seed]:#x}"
        try:
            auto = generate_pipeline(request(seed))
            replay = auto["derived"]["miniboss_replay"]
            manual_request = request(seed, miniboss_history_mode="override",
                                     seen_minibosses=replay["seen_minibosses"])
            manual = generate_pipeline(manual_request)
            passed = (auto["verification"]["status"] == "matched"
                      and manual["verification"]["status"] == "matched"
                      and auto["derived"]["miniboss_history_input"]["matched"]
                      and auto["derived"]["miniboss_history"]["matched"]
                      and auto["independent"]["topology"] == manual["independent"]["topology"]
                      and auto["independent"]["rooms"] == manual["independent"]["rooms"]
                      and auto["independent"]["attempts"] == manual["independent"]["attempts"])
            rows.append({"name": name, "passed": passed, "mask": masks[seed],
                         "floors": replay["floors"], "verification": auto["verification"]["status"]})
        except Exception as error:
            rows.append({"name": name, "passed": False, "error": f"{type(error).__name__}: {error}"})
        print("OK" if rows[-1]["passed"] else "FAIL", rows[-1]["name"], flush=True)

    try:
        custom = generate_pipeline(request(3, history_route=["1", "2b", "3b"]))
        route = custom["derived"]["miniboss_replay"]["route"]
        passed = route == ["1", "2b", "3b"] and custom["verification"]["status"] == "matched"
        rows.append({"name": "custom-console-route", "passed": passed, "route": route,
                     "verification": custom["verification"]["status"]})
    except Exception as error:
        rows.append({"name": "custom-console-route", "passed": False,
                     "error": f"{type(error).__name__}: {error}"})
    print("OK" if rows[-1]["passed"] else "FAIL", rows[-1]["name"], flush=True)

    for index, route in enumerate((["4"], ["2", "1"], ["2", "2b"], ["7d"]), 1):
        try:
            validate(request(1, history_route=list(route)))
            passed = False
            error = "invalid route accepted"
        except ValueError as exc:
            passed = True
            error = str(exc)
        rows.append({"name": f"invalid-route-{index}", "passed": passed, "error": error})
        print("OK" if passed else "FAIL", rows[-1]["name"], flush=True)

    report = {"seed_masks": masks, "passed": sum(row["passed"] for row in rows),
              "total": len(rows), "cases": rows}
    (ROOT / "results" / "miniboss-replay-verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{report['total']}")
    return int(report["passed"] != report["total"])


if __name__ == "__main__":
    raise SystemExit(main())
