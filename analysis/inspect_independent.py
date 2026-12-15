"""Dump only the current independent result for a challenge case."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_independent


def main():
    challenge = int(sys.argv[1])
    seed = int(sys.argv[2], 0) if len(sys.argv) > 2 else 1
    stage = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    request = {"seed": seed, "stage": stage, "stage_type": 0, "challenge_id": challenge,
               "all_achievements": True, "curse_mode": "auto"}
    result = generate_independent(request, seed)
    path = ROOT / "results" / f"challenge-{challenge}-s{seed}-stage{stage}-independent.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(path)
    print("rooms", result["room_count"], "level_rng", result["topology"]["rng_after"])
    print("last events", result["events"][-5:])


if __name__ == "__main__":
    main()
