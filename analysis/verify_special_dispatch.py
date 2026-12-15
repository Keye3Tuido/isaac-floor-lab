"""Native-only evidence for separate dispatch families; no false Python parity claim."""
from pathlib import Path
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_native

CASES = [
    ("Blue Womb", {"stage": 9, "stage_type": 0}, 0x7523E0, None),
    ("Home", {"stage": 13, "stage_type": 0}, 0x755E60, 6),
    ("Greed", {"stage": 1, "stage_type": 0, "mode": 2}, 0x74B010, 7),
    ("Greedier", {"stage": 1, "stage_type": 0, "mode": 3}, 0x74B010, 7),
    ("Greed trinket 82 x2", {"stage": 1, "stage_type": 0, "mode": 2, "trinkets": {"82": 2}}, 0x74B010, 7),
    ("Challenge 44", {"stage": 1, "stage_type": 0, "challenge_id": 44}, 0x758890, None),
    ("Downpour quest copy", {"stage": 2, "stage_type": 4}, 0x7487D0, 32),
    ("Mines quest path", {"stage": 4, "stage_type": 4}, 0x7487D0, 27),
    ("Ashpit quest path fallback", {"stage": 4, "stage_type": 5}, 0x7487D0, 27),
    ("Native quest entry", {"stage": 2, "stage_type": 4, "game_flags": 0x10000}, 0x74A920, None),
]


def main():
    started = time.perf_counter()
    report = []
    for name, patch, expected_entry, expected_count in CASES:
        request = {"seed": 1, "stage": 1, "stage_type": 0, "all_achievements": True, **patch}
        try:
            result = generate_native(request, 1, detailed=False)
            assert result["generator_entry"] == expected_entry, hex(result["generator_entry"])
            assert result["room_count"] > 0
            if expected_count is not None:
                assert result["room_count"] == expected_count, result["room_count"]
            assert all(room["config"] is not None for room in result["rooms"] if 0 <= room["grid_index"] < 169)
            row = {"name": name, "passed": True, "entry": hex(result["generator_entry"]),
                   "rooms": result["room_count"],
                   "quest_path": sum(room.get("why") == "quest_path" for room in result["descriptor_rooms"]),
                   "note": "Original x86 dispatch only; independent parity is not implied"}
            print("OK", name, row["rooms"], flush=True)
        except Exception as error:
            row = {"name": name, "passed": False, "error": f"{type(error).__name__}: {error}"}
            print("FAIL", name, error, flush=True)
        report.append(row)
    output = {"scope": "Additional native dispatch families beyond the 43-case ordinary-path matrix",
              "passed": sum(row["passed"] for row in report), "total": len(report),
              "seconds": time.perf_counter() - started, "cases": report}
    (ROOT / "results/special_dispatch_verification.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"passed={output['passed']}/{len(report)}")
    return int(output["passed"] != len(report))


if __name__ == "__main__":
    raise SystemExit(main())
