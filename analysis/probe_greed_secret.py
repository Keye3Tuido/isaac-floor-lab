"""Check Greed secret-room placement timing against native descriptors."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from config import resources_dir
from floor import FloorGenerator
from room_config import RoomLibrary
from topology import Candidate, Layout, TopologyGenerator, XorShift


def main():
    data = json.loads((ROOT / "results" / "special-family-descriptors.json").read_text())
    detailed = json.loads((ROOT / "results" / "greed-detailed-rng.json").read_text())
    library = RoomLibrary(resources_dir() / "rooms")
    for row in [entry for entry in data if entry["name"] == "greed"]:
        configs = [next(room for room in library.stages[item["config"]["stage"]] if room.index == item["config"]["index"])
                   for item in row["rooms"][:6]]
        rng_events = detailed[str(row["seed"])]["rng_events"]
        for seed, label in ((rng_events[9]["after"], "after-secret-config"),
                            (rng_events[15]["after"], "after-six-writes")):
            layout = Layout()
            parents = [(6, 6, -1, -1, -1), (5, 5, 6, 5, 1), (7, 7, 7, 7, 2),
                       (7, 6, 7, 6, 2), (5, 6, 5, 6, 0), (6, 8, 6, 8, 3)]
            for (x, y, px, py, direction), config in zip(parents, configs):
                room = layout.place(Candidate(config.shape, x, y, px, py, direction, 0))
                room.extra["config"] = config
            generator = TopologyGenerator(rng_events[0]["after"])
            generator.add_dead_end(layout)
            secret = layout.rooms[-1]
            print(row["seed"], label, None if secret is None else (secret.x, secret.y, secret.shape, secret.doors),
                  "native", (row["rooms"][-1]["grid"] % 13, row["rooms"][-1]["grid"] // 13))


if __name__ == "__main__":
    main()
