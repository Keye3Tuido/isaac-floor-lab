"""Compare native and independent ultra-secret candidates and blacklists."""
from pathlib import Path
import argparse
import json

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("file")
args = parser.parse_args()
data = json.loads((ROOT / args.file).read_text(encoding="utf-8"))
native = data["native"]
independent = data["independent"]
native_candidates = [event for event in native["events"] if event["name"] == "UltraCandidate"]
independent_event = next(event for event in independent["events"] if event["name"] == "place_ultra")
independent_candidates = independent_event["candidates"]
print("native selection:", [event for event in native["events"] if event["name"] == "WriteLayoutRoom" and event.get("room", {}).get("config", {}).get("type") == 29])
print("independent selection:", independent_event["room"])
print("candidate counts:", len(native_candidates), len(independent_candidates))
native_rolls = [(event["grid"], event["base_weight"]) for event in native["events"] if event["name"] == "UltraCandidateRoll"]
independent_rolls = [(event["grid"], event["base_weight"]) for event in independent_event.get("rolls", [])]
print("roll counts:", len(native_rolls), len(independent_rolls))
for index, (left, right) in enumerate(zip(native_rolls, independent_rolls)):
    if left != right:
        print("first roll difference", index, "native=", left, "independent=", right)
        break
print("native rolls:", native_rolls)
print("independent rolls:", independent_rolls)
for index in range(max(len(native_candidates), len(independent_candidates))):
    left = native_candidates[index] if index < len(native_candidates) else None
    right = independent_candidates[index] if index < len(independent_candidates) else None
    if left != right:
        print("first candidate difference", index, "native=", left, "independent=", right)
        break
else:
    print("all candidates identical")
print("native candidates:", [(event["grid"], event["weight"], event["neighbors"], event["base_weight"]) for event in native_candidates])
print("independent candidates:", [(event["grid"], event["weight"], event["neighbors"], event["base_weight"]) for event in independent_candidates])
native_blacklist = sorted(event["grid"] for event in native["events"] if event["name"] == "UltraBlacklistInsert")
print("native blacklist:", native_blacklist)
print("independent blacklist:", independent_event["blacklist"])
keys = ("source_grid", "source_type", "shape", "doors", "slot", "grid")
print("native blacklist entries:", [tuple(event.get(key) for key in keys) for event in native["events"] if event["name"] == "UltraBlacklistInsert"])
print("independent blacklist entries:", [tuple(event[key] for key in keys) for event in independent_event.get("blacklist_entries", [])])
