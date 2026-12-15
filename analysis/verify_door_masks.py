"""Measure the recovered boss connection mask, never substitute its growth direction.

This is a separately named metric. Equality with BDS Door_* is not presumed;
GetDoor itself reads a runtime door-entity pointer at Room+0x724+slot*4.
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import json
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from direction_stats import COMBOS, direction
from floor import FloorGenerator, FloorOptions
from boss import BossPools
from room_config import RoomLibrary


def run(task):
    combo, count = task
    luna, voodoo, fragmented = COMBOS[combo - 1]
    from config import resources_dir
    generator = FloorGenerator(RoomLibrary(resources_dir() / "rooms"),
                               BossPools(resources_dir() / "bosspools.xml"))
    connections, available, angles, directions, shapes = Counter(), Counter(), Counter(), Counter(), Counter()
    multi = 0
    for seed in range(1, count + 1):
        result = generator.generate(FloorOptions(0, stage=1, stage_type=0, run_seed=seed,
                                                 luna=luna, voodoo_head=voodoo,
                                                 fragmented_card=fragmented))
        boss = next(room for room in result.layout.rooms if room.kind == "boss")
        for slot in range(4):
            if boss.required_doors & (1 << slot):
                connections[("Left", "Up", "Right", "Down")[slot]] += 1
            if boss.doors & (1 << slot):
                available[("Left", "Up", "Right", "Down")[slot]] += 1
        multi += (boss.required_doors & 0xF).bit_count() > 1
        angles[direction(boss)] += 1
        directions[("Left", "Up", "Right", "Down")[boss.direction]] += 1
        shapes[boss.shape] += 1
    return {"combo": combo, "count": count, "connected_slots": dict(connections),
            "available_config_slots": dict(available), "multi_connection_bosses": multi,
            "boss_angle": dict(angles), "growth_direction": dict(directions),
            "boss_shapes": dict(shapes)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=5000)
    parser.add_argument("--combo", type=int, default=1, choices=range(1, 8))
    parser.add_argument("--output", default="results/door_connection_masks.json")
    args = parser.parse_args()
    result = run((args.combo, args.count))
    reference = json.loads((ROOT / "reference/bds_repplus_counts.json").read_text(encoding="utf-8"))
    rows = next(rows for key, rows in reference.items() if key.startswith(f"BDI/{args.combo}/r+_"))
    row = next(row for row in rows if row[0] == "1")
    total = row[5]
    expected = dict(zip(("Left", "Up", "Right", "Down"), row[1:5]))
    expected_angles = dict(zip(("Left", "Up-Left", "Up", "Up-Right", "Right", "Down-Right", "Down", "Down-Left"), row[6:14]))
    result["reference_scaled"] = {key: value / total * args.count for key, value in expected.items()}
    result["reference_angles_scaled"] = {key: value / total * args.count for key, value in expected_angles.items()}
    result["door_definition_status"] = "BDS field definition not established; connected_slots and growth_direction are distinct"
    (ROOT / args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
