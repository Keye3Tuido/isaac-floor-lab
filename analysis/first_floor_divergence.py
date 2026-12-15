"""Report the first differing native/independent room assignment."""
from pathlib import Path
import argparse
import json

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("file")
args = parser.parse_args()
data = json.loads((ROOT / args.file).read_text(encoding="utf-8"))
native, independent = data["native"], data["independent"]
enters = {event["sequence"]: event for event in native["events"] if event["phase"] == "enter"}
left = []
for event in native["events"]:
    if event["name"] != "WriteLayoutRoom" or event["phase"] != "return":
        continue
    room = event["room"]
    config = room["config"]
    left.append({"grid": room["grid_index"], "type": config["type"], "variant": config["variant"],
                 "seed": enters[event["parent_sequence"]]["args"][2]})
right = [{"grid": event["y"] * 13 + event["x"], "type": event["config"]["type"],
          "variant": event["config"]["variant"], "seed": event["seed"]}
         for event in independent["events"] if event["name"] == "assign_room"]
for index in range(max(len(left), len(right))):
    a = left[index] if index < len(left) else None
    b = right[index] if index < len(right) else None
    if a != b:
        print("first assignment difference", index, "native=", a, "independent=", b)
        print("native neighborhood:", left[max(0, index - 3):index + 4])
        print("independent neighborhood:", right[max(0, index - 3):index + 4])
        break
else:
    print("all room assignments match")
print("native assignments:", left)
print("independent assignments:", right)
print("native final level RNG:", native.get("level_rng"))
for event in reversed(independent["events"]):
    if event["name"] == "post_topology_result":
        print("independent post-topology state:", event)
        break
