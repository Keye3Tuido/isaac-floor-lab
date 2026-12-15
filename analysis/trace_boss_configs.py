"""Record independent boss configuration choices on every topology attempt."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
import floor
from generation_service import generate_independent


def main():
    challenge = int(sys.argv[1]) if len(sys.argv) > 1 else 34
    seed = int(sys.argv[2], 0) if len(sys.argv) > 2 else 1
    stage = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    records = []
    original = floor.select_boss_config

    def traced(library, boss_id, seed_value):
        config = original(library, boss_id, seed_value)
        records.append({"boss_id": boss_id, "level_seed": seed_value,
                        "config": None if config is None else {
                            "index": config.index, "variant": config.variant,
                            "subtype": config.subtype, "shape": config.shape, "doors": config.doors}})
        return config

    floor.select_boss_config = traced
    result = generate_independent({"seed": seed, "stage": stage, "stage_type": 0,
                                   "challenge_id": challenge, "all_achievements": True,
                                   "curse_mode": "auto"}, seed)
    output = {"records": records,
              "attempts": [event for event in result["events"] if event["name"] == "post_topology_result"]}
    (ROOT / "results" / f"challenge-{challenge}-boss-configs-s{seed}-stage{stage}.json").write_text(
        json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
