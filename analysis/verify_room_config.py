"""Differential tests for native 0x00835240 over reconstructed STB records."""
from pathlib import Path
import argparse
import json
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_rooms import RoomRuntime


def identity(room):
    return None if room is None else (room.stage, room.index)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=500)
    parser.add_argument("--output", default="results/binary_room_config_diff.json")
    args = parser.parse_args()
    runtime = RoomRuntime()
    randomizer = random.Random(0xB05)
    special_types = [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 18, 19, 20, 21, 24, 29]
    mismatches = []
    for case in range(args.count):
        stage = 0 if case % 3 else randomizer.choice([1, 4, 7, 10, 13, 16, 19, 22, 27, 30, 33])
        room_type = randomizer.choice(special_types) if stage == 0 else 1
        shape = 13
        required_doors = 0
        subtype = -1
        if case % 4 == 0:
            available = runtime.library.candidates(stage, type=room_type, min_difficulty=1, max_difficulty=15)
            if available:
                exemplar = randomizer.choice(available)
                shape = exemplar.shape
                required_doors = exemplar.doors
                subtype = exemplar.subtype if case % 8 == 0 else -1
        min_difficulty, max_difficulty = randomizer.choice([(1, 5), (1, 10), (1, 15), (5, 10), (10, 15)])
        reduce_weight = case % 2 == 0
        seed = randomizer.getrandbits(32)
        native = runtime.select(seed, stage, room_type=room_type, shape=shape,
                                min_difficulty=min_difficulty, max_difficulty=max_difficulty,
                                required_doors=required_doors, subtype=subtype,
                                reduce_weight=reduce_weight)
        python = runtime.library.select(stage, seed, type=room_type, shape=shape,
                                        min_difficulty=min_difficulty, max_difficulty=max_difficulty,
                                        required_doors=required_doors, subtype=subtype,
                                        reduce_weight=reduce_weight)
        native_id = None if native is None else (native["stage"], native["index"])
        weight_ok = native is None or native["weight"] == python.weight
        if native_id != identity(python) or not weight_ok:
            mismatches.append({"case": case, "seed": seed, "stage": stage, "type": room_type,
                               "shape": shape, "doors": required_doors, "subtype": subtype,
                               "difficulty": [min_difficulty, max_difficulty],
                               "native": native, "python": identity(python),
                               "python_weight": None if python is None else python.weight})
            print("MISMATCH", mismatches[-1], flush=True)
        elif (case + 1) % 100 == 0:
            print(f"matched {case + 1}/{args.count}", flush=True)
    report = {"cases": args.count, "matched": args.count - len(mismatches), "mismatches": mismatches}
    output = ROOT / args.output
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"matched={report['matched']}/{args.count}")


if __name__ == "__main__":
    main()
