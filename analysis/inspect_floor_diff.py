"""Print native/independent floor evidence without relying on layout statistics."""
from pathlib import Path
import argparse
import json

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", nargs="?", default="results/service_both_seed1.json")
    parser.add_argument("--rng", action="store_true")
    args = parser.parse_args()
    data = json.loads((ROOT / args.file).read_text(encoding="utf-8"))
    for engine in ("native", "independent"):
        result = data.get(engine, data)
        print(f"\n===== {engine}: {result.get('room_count')} rooms =====")
        for event in result.get("events", []):
            if engine == "native":
                if event["name"] in ("SelectRoomConfig", "SelectRoomConfigFallback", "PlaceSecret", "BuildSecretBlacklist") and event["phase"] == "enter":
                    print(event["sequence"], event["name"], "seed=", hex(event["args"][0]),
                          "stage/type/shape=", event["args"][2:5], "difficulty=", event["args"][7:9],
                          "variants=", event["args"][5:7], "required=", event.get("required_doors"),
                          "subtype=", event.get("subtype"))
                elif event["name"] in ("SelectRoomConfig", "SelectRoomConfigFallback", "WriteLayoutRoom") and event["phase"] == "return":
                    print(event["sequence"], event["name"], "return=", event.get("room"))
                elif event["name"] == "UpdateRoomState" and event["phase"] == "return":
                    print(event["sequence"], event["name"], "room=", (event["room_index"], event["x"], event["y"]),
                          "required=", (event["required_before"], event["required_after"]), "shape=", event["shape"])
                elif event["name"] == "WriteRequiredDoors":
                    print(event["sequence"], event["name"], f"site={event['site']:#x}",
                          "room=", (event["room_index"], event["x"], event["y"]),
                          "required=", (event["before"], event["after"]))
            elif event["name"] in ("select_room_config", "assign_room", "post_topology_result", "place_ultra"):
                print(event)
        if result.get("secret_candidates"):
            print("secret candidates:", result["secret_candidates"])
        if result.get("blacklist_slots"):
            print("blacklist insertions:", result["blacklist_slots"])
        if args.rng:
            print("RNG writes:")
            for event in result.get("rng_events", []):
                print(event)
        print("final descriptors:")
        for room in result.get("rooms", []):
            config = room.get("config")
            print(room.get("grid_index"), None if config is None else (config["type"], config["variant"], config["stage"], config["index"]))


if __name__ == "__main__":
    main()
