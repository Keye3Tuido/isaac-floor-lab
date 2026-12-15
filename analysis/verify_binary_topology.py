"""Differential verification of the clean-room topology against the actual PE."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_topology import Runtime
from topology import TopologyGenerator


def python_result(seed, target, min_dead_ends, shapes, xl, void):
    generator = TopologyGenerator(seed, range(1, 13) if shapes == 0x1FFF else [i for i in range(1, 13) if shapes & (1 << i)], xl=xl, void=void)
    layout = generator.create(target, min_dead_ends)
    return {
        "rng_after": generator.rng.seed,
        "rooms": [{"index": room.index, "x": room.x, "y": room.y, "shape": room.shape,
                   "direction": room.direction, "px": room.px, "py": room.py,
                   "dead_end": room in layout.dead_ends, "distance": room.distance,
                   "required_doors": room.required_doors, "invisible": room.invisible} for room in layout.rooms],
        "dead_ends": [room.index for room in layout.dead_ends],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--target", type=int, default=7)
    parser.add_argument("--min-dead-ends", type=int, default=5)
    parser.add_argument("--xl", action="store_true")
    parser.add_argument("--void", action="store_true")
    parser.add_argument("--output", default="results/binary_topology_diff.json")
    args = parser.parse_args()
    mismatches = []
    for seed in range(args.start, args.start + args.count):
        native = Runtime().generate(seed, args.target, args.min_dead_ends, 0x1FFF, args.xl, args.void)
        python = python_result(seed, args.target, args.min_dead_ends, 0x1FFF, args.xl, args.void)
        if native["rng_after"] != python["rng_after"] or native["rooms"] != python["rooms"] or native["dead_ends"] != python["dead_ends"]:
            mismatches.append({"seed": seed, "native": native, "python": python})
            print("MISMATCH", seed, len(native["rooms"]), len(python["rooms"]), flush=True)
        elif seed % 10 == 0:
            print("match", seed, len(native["rooms"]), flush=True)
    report = {"args": vars(args), "matched": args.count - len(mismatches), "mismatches": mismatches}
    path = ROOT / args.output
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"matched={report['matched']}/{args.count}")


if __name__ == "__main__":
    main()
