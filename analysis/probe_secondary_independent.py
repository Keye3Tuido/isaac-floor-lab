"""Exercise the disassembled secondary expansion on the independent topology."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from floor import FloorOptions
from traced_floor import generate


def expand(layout, topology):
    order = list(range(len(layout.rooms)))
    topology.rng.shuffle(order)
    for index in order:
        parent = layout.rooms[index]
        candidates = topology.candidates(layout, parent)
        for candidate in candidates:
            if candidate.shape != 1:
                continue
            if not layout.fits(candidate.x, candidate.y, 1):
                continue
            if layout.neighbor_count(candidate.px, candidate.py) >= 2:
                continue
            room = layout.place(candidate, "secondary")
            layout.calculate_dead_ends()
            return room
    return None


def main():
    result = generate(FloorOptions(0, stage=2, stage_type=4, run_seed=1,
                                   all_achievements=True, planetarium_unlocked=True), ROOT)
    layout = result.layout
    topology = type("Topology", (), {})()
    topology.rng = layout._secret_rng
    topology.mega_satan_door = False
    topology.enabled_shapes = set(range(1, 13))
    topology.candidates = lambda layout, parent: __import__("topology").TopologyGenerator.candidates(topology, layout, parent)
    ordinary = [layout.rooms[0], *[room for room in layout.rooms if room.kind == "normal" and room.distance > 0]]
    topology.rng.shuffle(ordinary)
    print("ordinary order", [(room.index, room.y * 13 + room.x) for room in ordinary])
    for room in ordinary[:3]:
        candidate = expand(layout, topology)
        print("source", room.index, room.y * 13 + room.x,
              "candidate", None if candidate is None else (candidate.x, candidate.y, candidate.y * 13 + candidate.x))


if __name__ == "__main__":
    main()
