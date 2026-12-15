"""End-to-end Greed/Greedier differentials, including trinket and co-op inputs."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline
from verify_floor_diff import first_difference


def check(name, request):
    seed = request["seed"]
    try:
        result = generate_pipeline(request, native_detailed=True)
        native, independent = result["native"], result["independent"]
        if native is None:
            raise RuntimeError(result["verification"].get("reason", "原生验证不可用"))
        native_rng = [event["after"] for event in native["rng_events"] if event["stream"] == "level"]
        independent_rng = [event["after"] for event in independent["rng_events"]]
        rng_diff = first_difference(native_rng, independent_rng)
        select_entries = {event["sequence"]: event for event in native["events"]
                          if event["name"] == "SelectRoomConfig" and event["phase"] == "enter"}
        native_subtypes = [select_entries[event["parent_sequence"]]["subtype"] for event in native["events"]
                           if event["name"] == "SelectRoomConfig" and event["phase"] == "return"
                           and event.get("result") and (event.get("room") or {}).get("type") == 4]
        independent_subtypes = [event["subtype"] for event in independent["events"]
                                if event["name"] == "GreedTreasureVariant"]
        passed = (result["verification"]["status"] == "matched" and rng_diff is None
                  and native["level_rng"] == independent["topology"]["rng_after"]
                  and result["derived"]["curses"]["matched"]
                  and result["derived"]["shop_comparison"]["matched"]
                  and native_subtypes == independent_subtypes)
        row = {"name": name, "passed": passed, "verification": result["verification"],
               "rng_diff": rng_diff, "native_subtypes": native_subtypes,
               "independent_subtypes": independent_subtypes,
               "native_final_rng": native["level_rng"],
               "independent_final_rng": independent["topology"]["rng_after"]}
        if not passed:
            row["native_rooms"] = native["rooms"]
            row["independent_rooms"] = independent["rooms"]
    except Exception as error:
        row = {"name": name, "passed": False, "error": f"{type(error).__name__}: {error}"}
    print("OK" if row["passed"] else "FAIL", name,
          row.get("native_subtypes", row.get("error")), row.get("rng_diff", ""), flush=True)
    return row


def main():
    rows = []
    for mode in (2, 3):
        for stage in range(1, 8):
            for seed in (1, 2):
                rows.append(check(f"mode-{mode}/stage-{stage}/seed-{seed}", {
                    "seed": seed, "stage": stage, "stage_type": 0, "mode": mode,
                    "all_achievements": True, "curse_mode": "auto"}))
    conditions = [
        ("trinket-112", {"trinkets": {"112": 1}}),
        ("trinket-82", {"trinkets": {"82": 1}}),
        ("trinket-82-two-normal", {"trinkets": {"82": 2}}),
        ("trinket-82-golden", {"trinkets": {"82": 1}, "golden_trinket_counts": {"82": 1}}),
        ("trinket-82-swallowed", {"swallowed_trinkets": {"82": 1}}),
        ("trinket-82-and-112", {"trinkets": {"82": 1, "112": 1}}),
        ("trinket-112-golden", {"trinkets": {"112": 1}, "golden_trinket_counts": {"112": 1}}),
        ("coop-split-trinkets", {"players": [{"character_id": 0, "trinkets": {"82": 1}},
                                               {"character_id": 1, "trinkets": {"112": 1}}]}),
    ]
    for name, patch in conditions:
        for seed in range(1, 6):
            rows.append(check(f"{name}/seed-{seed}", {"seed": seed, "stage": 1, "stage_type": 0,
                                                       "mode": 2, "all_achievements": True,
                                                       "curse_mode": "auto", **patch}))
    report = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    (ROOT / "results" / "greed-condition-verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{len(rows)}")
    return int(report["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
