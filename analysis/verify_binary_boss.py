"""Differential tests for boss dead-end selection and reshaping (0x009c68e0)."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_topology import Runtime
from topology import TopologyGenerator


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--target", type=int, default=7)
    parser.add_argument("--min-dead-ends", type=int, default=5)
    parser.add_argument("--xl", action="store_true")
    parser.add_argument("--output", default="results/binary_boss_diff.json")
    args = parser.parse_args()
    shapes = [(1, 0xF), (4, 0xF), (6, 0xF), (4, 0x55), (6, 0x55)]
    mismatches = []
    for seed in range(1, args.count + 1):
        runtime = Runtime()
        native = runtime.generate(seed, args.target, args.min_dead_ends, 0x1FFF, args.xl, False)
        generator = TopologyGenerator(seed, xl=args.xl)
        layout = generator.create(args.target, args.min_dead_ends)
        for shape, doors in shapes:
            native_boss = runtime.select_boss(shape, doors)
            # The native call mutates the same layout, so use a fresh Python layout per case.
            generator = TopologyGenerator(seed, xl=args.xl)
            layout = generator.create(args.target, args.min_dead_ends)
            boss = layout.take_dead_end(shape, doors, boss=True)
            python = None if boss is None else {"index": boss.index, "x": boss.x, "y": boss.y,
                    "shape": boss.shape, "direction": boss.direction, "px": boss.px,
                    "py": boss.py, "distance": boss.distance}
            if native_boss != python:
                mismatches.append({"seed": seed, "shape": shape, "doors": doors,
                                   "native": native_boss, "python": python})
                print("MISMATCH", seed, shape, hex(doors), native_boss, python, flush=True)
            # Native cases also need an untouched topology for the next door query.
            native = runtime.generate(seed, args.target, args.min_dead_ends, 0x1FFF, args.xl, False)
        # Advance to the next seed with a fresh runtime.
        runtime = Runtime()
        native = runtime.generate(seed, args.target, args.min_dead_ends, 0x1FFF, args.xl, False)
    report = {"args": vars(args), "cases": args.count * len(shapes), "mismatches": mismatches}
    path = ROOT / args.output
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"matched={report['cases'] - len(mismatches)}/{report['cases']}")


if __name__ == "__main__":
    main()
