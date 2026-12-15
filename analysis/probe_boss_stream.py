"""Capture independent and native boss-pool RNG for one Challenge 44 seed."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from generation_service import generate_independent, generate_native
from topology import XorShift


def main():
    seed = int(sys.argv[1], 0) if len(sys.argv) > 1 else 11
    request = {"seed": seed, "stage": 1, "stage_type": 0, "challenge_id": 44,
               "all_achievements": True, "curse_mode": "auto"}
    records = []

    def listener(rng, before, after, call):
        if rng.stream.startswith("boss_pool"):
            records.append({"stream": rng.stream, "before": before, "after": after, "call": call})

    XorShift.listeners.append(listener)
    try:
        independent = generate_independent(request, seed)
    finally:
        XorShift.listeners.remove(listener)
    native = generate_native(request, seed, detailed=True)
    output = {"seed": seed, "independent_boss_rooms": [room for room in independent["rooms"]
              if room["config"] and room["config"]["type"] == 5],
              "independent_boss_rng": records,
              "native_boss_rng": [event for event in native["rng_events"]
                                  if event["stream"].startswith("boss_pool")],
              "native_boss_events": [event for event in native["events"]
                                     if event["name"] in ("SelectBoss", "SelectBossConfig")],
              "native_boss_rooms": [room for room in native["rooms"]
                                    if room.get("config") and room["config"]["type"] == 5]}
    path = ROOT / "results" / f"challenge44-boss-stream-s{seed}.json"
    path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
