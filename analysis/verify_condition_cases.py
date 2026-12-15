"""Differential checks for direct gameplay-state inputs, not distribution fitting."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_native, generate_independent
from verify_floor_diff import compare


def main():
    cases = []
    for combo in range(1, 8):
        flags = combo - 1
        request = {"seed": 1, "stage": 1, "stage_type": 0, "all_achievements": True,
                   "items": {str(589): int(bool(flags & 1)), str(599): int(bool(flags & 2))},
                   "trinkets": {str(102): int(bool(flags & 4))}}
        cases.append((f"item-combo-{combo}", request))
    for stage, stage_type in ((7, 0), (8, 0), (10, 0), (10, 1)):
        cases.append((f"achievements-off-s{stage}t{stage_type}",
                      {"seed": 1, "stage": stage, "stage_type": stage_type, "all_achievements": False}))
    for name, patch in (
        ("locked", {"planetarium_unlocked": False}),
        ("visited-1", {"treasure_rooms_visited": 1}),
        ("visited-2", {"treasure_rooms_visited": 2}),
        ("crystal-ball", {"items": {"158": 1}}),
        ("planetarium-items", {"items": {"194": 1, "669": 1}}),
        ("lens", {"trinkets": {"152": 1}}),
        ("golden-lens", {"trinkets": {"152": 1}, "golden_trinkets": [152]}),
        ("lens-and-439", {"trinkets": {"152": 1}, "items": {"439": 1}}),
        ("golden-lens-and-439", {"trinkets": {"152": 1}, "golden_trinkets": [152], "items": {"439": 1}}),
        ("439-without-lens", {"items": {"439": 1}}),
    ):
        cases.append((f"planetarium-{name}", {"seed": 1, "stage": 3, "stage_type": 0,
                                                "all_achievements": True, **patch}))
    cases.extend([
        ("hard-depths", {"seed": 1, "stage": 6, "stage_type": 0, "mode": 1, "all_achievements": True}),
        ("strange-door-locked", {"seed": 1, "stage": 6, "stage_type": 0,
                                  "all_achievements": True, "strange_door_unlocked": False}),
        ("strange-door-unlocked", {"seed": 1, "stage": 6, "stage_type": 0, "all_achievements": True}),
        ("challenge-character-path-gate", {"seed": 1, "stage": 6, "stage_type": 0,
                                            "challenge_id": 34, "all_achievements": True}),
        ("dark-room-forgotten", {"seed": 1, "stage": 11, "stage_type": 0, "all_achievements": True}),
        ("dark-room-forgotten-locked", {"seed": 1, "stage": 11, "stage_type": 0,
                                         "all_achievements": True, "forgotten_unlocked": False}),
        ("dark-room-network-override", {"seed": 1, "stage": 11, "stage_type": 0,
                                         "all_achievements": False, "networked_run": True}),
        ("boss-history", {"seed": 1, "stage": 2, "stage_type": 4, "all_achievements": True,
                          "seen_bosses": [75], "temporary_bosses": [76, 77]}),
        ("matriarch", {"seed": 1, "stage": 3, "stage_type": 0, "all_achievements": True,
                        "persistent_mode": 2, "matriarch_seed_effect": True}),
        ("mom-replacement", {"seed": 1, "stage": 8, "stage_type": 0, "all_achievements": True,
                              "boss_gate_6e": True}),
    ])
    report = []
    for name, request in cases:
        seed = request["seed"]
        try:
            native = generate_native(request, seed, detailed=False, record_attempts=True)
            independent = generate_independent(request, seed)
            comparison = compare(native, independent)
            row = {"case": name, **comparison}
            if not comparison["match"]:
                native = generate_native(request, seed, detailed=True)
                trace = ROOT / "results" / f"condition_{name}.json"
                trace.write_text(json.dumps({"native": native, "independent": independent}, indent=2), encoding="utf-8")
                row["trace"] = str(trace.relative_to(ROOT))
            print(f"{'OK' if comparison['match'] else 'MISMATCH'} {name}", flush=True)
        except Exception as error:
            row = {"case": name, "error": f"{type(error).__name__}: {error}"}
            print(f"ERROR {name}: {row['error']}", flush=True)
        report.append(row)
    matched = sum(row.get("match", False) for row in report)
    output = ROOT / "results" / "condition_cases.json"
    output.write_text(json.dumps({"matched": matched, "total": len(report), "cases": report}, indent=2), encoding="utf-8")
    print(f"matched={matched}/{len(report)}")
    return int(matched != len(report))


if __name__ == "__main__":
    raise SystemExit(main())
