"""Compare Level RNG writes within one special-room attempt."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from verify_floor_diff import first_difference
from generation_service import generate_independent


def main():
    seed = int(sys.argv[1], 0) if len(sys.argv) > 1 else 3
    attempt = int(sys.argv[2], 0) if len(sys.argv) > 2 else 20
    data = json.loads((ROOT / "results" / f"quest-acceptance-{seed}.json").read_text(encoding="utf-8"))
    native = data["native_all_events"]
    native_returns = [event["sequence"] for event in native
                      if event["name"] == "PlaceSpecialRooms" and event["phase"] == "return"]
    native_begin = native_returns[attempt - 2] if attempt > 1 else -1
    native_end = native_returns[attempt - 1]
    native_rng = [event for event in data["native_rng_events"]
                  if native_begin < event["event_index"] <= native_end and event["stream"] == "level"
                  and event["before"] != event["after"]]
    current = generate_independent({"seed": seed, "stage": 2, "stage_type": 4,
                                    "quest_path": True, "all_achievements": True,
                                    "curse_mode": "auto"}, seed)
    independent = current["history_events"]
    independent_returns = [event["sequence"] for event in independent if event["name"] == "post_topology_result"]
    independent_begin = independent_returns[attempt - 2] if attempt > 1 else -1
    independent_end = independent_returns[attempt - 1]
    independent_rng = [event for event in current["history_rng_events"]
                       if independent_begin < event["event_index"] <= independent_end and event["stream"] == "level"]
    native_values = [event["after"] for event in native_rng]
    independent_values = [event["after"] for event in independent_rng]
    difference = first_difference(native_values, independent_values)
    index = difference["index"] if difference else None
    output = {"seed": seed, "attempt": attempt, "difference": difference,
              "native_count": len(native_rng), "independent_count": len(independent_rng),
              "native_rng": native_rng, "independent_rng": independent_rng,
              "native_context": native_rng[max(0, (index or 0) - 3):(index or 0) + 4] if index is not None else [],
              "independent_context": independent_rng[max(0, (index or 0) - 3):(index or 0) + 4] if index is not None else []}
    (ROOT / "results" / f"quest-rng-{seed}-attempt-{attempt}.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({key: output[key] for key in
                      ("seed", "attempt", "difference", "native_count", "independent_count",
                       "native_context", "independent_context")}, indent=2))


if __name__ == "__main__":
    main()
