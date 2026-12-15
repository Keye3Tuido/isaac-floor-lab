"""Generate one floor from an actual eight-character game seed or a numeric run seed."""
from pathlib import Path
import argparse
import json
import sys

from boss import BossPools
from floor import FloorGenerator, FloorOptions, CURSE
from room_config import RoomLibrary
from seeds import stage_seed as derive_stage_seed, string_to_seed

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("seed", help="game seed, e.g. B911 99AC, or a 32-bit integer")
    parser.add_argument("--stage", type=int, default=1)
    parser.add_argument("--type", type=int, default=0, dest="stage_type")
    parser.add_argument("--hard", action="store_true")
    parser.add_argument("--xl", action="store_true")
    parser.add_argument("--luna", action="store_true")
    parser.add_argument("--voodoo", action="store_true")
    parser.add_argument("--fragmented", action="store_true")
    parser.add_argument("--output")
    args = parser.parse_args()
    try:
        run_seed = string_to_seed(args.seed)
    except ValueError:
        run_seed = int(args.seed, 0)
    from config import resources_dir
    generator = FloorGenerator(RoomLibrary(resources_dir() / "rooms"),
                               BossPools(resources_dir() / "bosspools.xml"))
    options = FloorOptions(0, stage=args.stage, stage_type=args.stage_type,
                           run_seed=run_seed, hard=args.hard,
                           curse=CURSE["LABYRINTH"] if args.xl else 0,
                           luna=args.luna, voodoo_head=args.voodoo,
                           fragmented_card=args.fragmented)
    result = generator.generate(options)
    rooms = []
    for room in result.layout.rooms:
        config = room.extra.get("config")
        rooms.append({
            "index": room.index, "x": room.x, "y": room.y, "shape": room.shape,
            "parent_x": room.px, "parent_y": room.py, "direction": room.direction,
            "distance": room.distance, "kind": room.kind,
            "config_stage": config.stage if config else None,
            "config_variant": config.variant if config else None,
            "config_subtype": config.subtype if config else None,
            "config_seed": room.extra.get("seed"),
        })
    output = {
        "run_seed": run_seed,
        "stage_seed": derive_stage_seed(run_seed, args.stage, args.stage_type),
        "generator_seed": result.generator_seed,
        "target_rooms": result.target_rooms,
        "min_dead_ends": result.min_dead_ends,
        "attempts": result.attempts,
        "rooms": rooms,
    }
    text = json.dumps(output, indent=2)
    if args.output:
        (ROOT / args.output).write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
