"""Save one complete challenge differential and print generation parameters."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline


def main():
    challenge = int(sys.argv[1])
    seed = int(sys.argv[2], 0) if len(sys.argv) > 2 else 1
    stage = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    result = generate_pipeline({"seed": seed, "stage": stage, "stage_type": 0,
                                "challenge_id": challenge, "all_achievements": True,
                                "curse_mode": "auto"}, native_detailed=True)
    path = ROOT / "results" / f"challenge-{challenge}-s{seed}-stage{stage}-inspection.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    for engine in ("native", "independent"):
        value = result[engine]
        print(engine, "rooms", value["room_count"] if value else None,
              "rng", value.get("level_rng", value.get("topology", {}).get("rng_after")) if value else None)
        if value:
            print("topology calls", [event.get("args") for event in value["events"]
                                     if event["name"] == "GenerateTopology" and event["phase"] == "enter"][:4])
            print("input event", next((event for event in value["events"] if event["name"] == "input"), None))
    print(result["verification"])
    print(result["derived"])
    print(path)


if __name__ == "__main__":
    main()
