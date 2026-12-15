"""Identify which existing Greed nodes parent the special secret node."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from config import resources_dir
from room_config import RoomLibrary
from topology import Candidate, Layout, TopologyGenerator


def make_layout(library, rooms):
    layout = Layout()
    parents = [(6, 6, -1, -1, -1), (5, 5, 6, 5, 1), (7, 7, 7, 7, 2),
               (7, 6, 7, 6, 2), (5, 6, 5, 6, 0), (6, 8, 6, 8, 3)]
    for (x, y, px, py, direction), item in zip(parents, rooms):
        config = next(room for room in library.stages[item["config"]["stage"]] if room.index == item["config"]["index"])
        room = layout.place(Candidate(config.shape, x, y, px, py, direction, 0))
        room.extra["config"] = config
    return layout


def main():
    data = json.loads((ROOT / "results" / "special-family-descriptors.json").read_text())
    rng = json.loads((ROOT / "results" / "greed-detailed-rng.json").read_text())
    library = RoomLibrary(resources_dir() / "rooms")
    for row in [entry for entry in data if entry["name"] == "greed"]:
        print("seed", row["seed"])
        for index in range(6):
            layout = make_layout(library, row["rooms"][:6])
            layout.rooms = [layout.rooms[index]]
            generator = TopologyGenerator(rng[str(row["seed"])]["rng_events"][0]["after"])
            generator.add_dead_end(layout)
            room = layout.rooms[-1]
            print(index, (room.x, room.y, room.shape), "native", (row["rooms"][-1]["grid"] % 13, row["rooms"][-1]["grid"] // 13))


if __name__ == "__main__":
    main()
