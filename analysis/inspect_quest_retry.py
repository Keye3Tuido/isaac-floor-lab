"""Compare a failed native quest-predecessor retry sequence with independent attempts."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_independent
from verify_floor_diff import first_difference, topology


def main():
    seed = int(sys.argv[1], 0) if len(sys.argv) > 1 else 3
    failure = json.loads((ROOT / "results" / "native_floor_failure.json").read_text(encoding="utf-8"))
    native_attempts = [event["topology"] for event in failure["events"]
                       if event["name"] == "GenerateTopology" and event["phase"] == "return"]
    independent = generate_independent({"seed": seed, "stage": 2, "stage_type": 4,
                                        "all_achievements": True, "curse_mode": "auto"}, seed)
    rows = []
    for index, attempt in enumerate(native_attempts):
        native_rows = topology(attempt["rooms"])
        independent_rows = topology(independent["attempts"][index]) if index < len(independent["attempts"]) else []
        rows.append({"attempt": index + 1, "rooms": len(native_rows),
                     "difference": first_difference(native_rows, independent_rows)})
    native_results = [{"attempt": index + 1, "accepted": bool(event["result"])}
                      for index, event in enumerate(event for event in failure["events"]
                                                    if event["name"] == "PlaceSpecialRooms" and event["phase"] == "return")]
    independent_results = [{"attempt": index + 1, "accepted": event["accepted"], "fail_step": event["fail_step"],
                            "level_seed": event["level_seed"]}
                           for index, event in enumerate(event for event in independent["events"]
                                                         if event["name"] == "post_topology_result")]
    output = {"seed": seed, "native_attempt_count": len(native_attempts),
              "independent_attempt_count": len(independent["attempts"]),
              "attempt_differences": rows, "native_results": native_results,
              "independent_results": independent_results}
    (ROOT / "results" / f"quest-retry-inspect-{seed}.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
