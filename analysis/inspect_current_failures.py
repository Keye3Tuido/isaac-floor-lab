"""Compact generation-call diagnostics for currently failing native cases."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline


def compact(result, engine):
    value = result[engine]
    print("\nENGINE", engine, "input", {key: value["input"].get(key) for key in
        ("stage", "stage_type", "mode", "challenge_id", "seed_effects", "items", "trinkets")})
    if engine == "native":
        print("RANDOM ITEM HOOKS", [(event["name"], event.get("args", [])[:3], event.get("result"))
                                    for event in value["events"] if "Collectible" in event["name"] or "Trinket" in event["name"]][:18])
    print("EVENTS")
    for event in value["events"]:
        if event.get("phase", "enter") != "enter":
            continue
        if event["name"] in ("GenerateOrdinaryLayout", "GenerateTopology", "InitTopologyRng", "SelectBoss", "SelectBossConfig", "SelectRoomConfig", "SelectRoomConfigFallback"):
            print(event["name"], [hex(v) if isinstance(v, int) else v for v in event.get("args", [])[:11]], "ecx", hex(event.get("ecx", 0)))
    for event in value.get("events", []):
        if event["name"] == "topology_attempt":
            print("TOPOLOGY ATTEMPT", {k: v for k, v in event.items() if k != "rooms"})
    print("SPECIALS", [(r["grid_index"], r["config"]) for r in value["rooms"] if r["config"]["type"] != 1][:18])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--challenge", type=int, default=0)
    parser.add_argument("--stage", type=int, default=6)
    parser.add_argument("--mode", type=int, default=0)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    result = generate_pipeline({"seed": args.seed, "stage": args.stage, "stage_type": 0,
                                "mode": args.mode, "challenge_id": args.challenge,
                                "all_achievements": True}, native_detailed=True)
    path = ROOT / "results" / f"current-failure-c{args.challenge}-s{args.stage}-m{args.mode}.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    compact(result, "independent")
    if result["native"]:
        compact(result, "native")
    print("COMPARISON", result["verification"])
    print("SAVED", path)


if __name__ == "__main__":
    main()
