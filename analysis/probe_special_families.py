"""Collect native descriptor evidence for specialized floor implementations."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_native

CASES = [
    ("blue-womb", {"stage": 9, "stage_type": 0}),
    ("home", {"stage": 13, "stage_type": 0}),
    ("greed", {"stage": 1, "stage_type": 0, "mode": 2}),
    ("greedier", {"stage": 1, "stage_type": 0, "mode": 3}),
    ("challenge-44", {"stage": 1, "stage_type": 0, "challenge_id": 44}),
]


def main():
    output = []
    for name, patch in CASES:
        for seed in (1, 2):
            result = generate_native({"seed": seed, "all_achievements": True, **patch}, seed, detailed=False)
            row = {"name": name, "seed": seed, "entry": hex(result["generator_entry"]),
                   "room_count": result["room_count"], "level_rng": result["level_rng"],
                   "rooms": [{"index": room["index"], "grid": room["grid_index"], "safe": room["safe_grid_index"],
                              "flags": room["flags"], "config": room["config"]} for room in result["rooms"]],
                   "rng_events": result["rng_events"]}
            output.append(row)
            print(name, seed, result["room_count"], [(r["grid"], (r["config"] or {}).get("type"),
                  (r["config"] or {}).get("subtype"), (r["config"] or {}).get("shape")) for r in row["rooms"]], flush=True)
    (ROOT / "results" / "special-family-descriptors.json").write_text(json.dumps(output, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
