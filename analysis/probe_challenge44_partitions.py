"""Isolate Challenge 44 topology calls with their exact native inputs."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_topology import Runtime
from topology import TopologyGenerator

FIELDS = ("index", "x", "y", "shape", "direction", "distance", "required_doors", "dead_end")


def main():
    trace = json.loads((ROOT / "results" / "native_challenge44.json").read_text(encoding="utf-8"))
    events = trace["events"]
    shape_mask = sum(1 << shape for shape in set(range(1, 13)) - {2, 3, 5, 7})
    rows = []
    for index, event in enumerate(events):
        if event["name"] != "GenerateTopology" or event["phase"] != "enter":
            continue
        returned = next(item for item in events if item.get("parent_sequence") == event["sequence"])
        initial = next(item for item in reversed(events[:index])
                       if item["name"] == "InitTopologyRng" and item["phase"] == "enter")
        seed, target = initial["args"][0], event["args"][0]
        native_rooms = returned["topology"]["rooms"]
        start_room = native_rooms[0]
        start = (start_room["x"], start_room["y"], start_room["shape"])
        native = Runtime().generate(seed, target, 0, shape_mask, start=start)
        generator = TopologyGenerator(seed, set(range(1, 13)) - {2, 3, 5, 7})
        layout = generator.create(target, 0, start=start)
        independent = [{"index": room.index, "x": room.x, "y": room.y, "shape": room.shape,
                        "direction": room.direction, "distance": room.distance,
                        "required_doors": room.required_doors, "dead_end": room in layout.dead_ends}
                       for room in layout.rooms]
        row = {"seed": seed, "target": target, "start": start,
               "native": native, "independent": independent,
               "independent_dead_ends": [room.index for room in layout.dead_ends],
               "independent_non_dead_ends": [room.index for room in layout.non_dead_ends]}
        rows.append(row)
        print(json.dumps(row), flush=True)
    (ROOT / "results" / "challenge44-partition-probes.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
