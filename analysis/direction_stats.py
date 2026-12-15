"""Run independent fresh-run seeds and report the BDS Door/Dir raw-count schema."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import json
import math
import os
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from room_config import RoomLibrary
from boss import BossPools
from floor import FloorGenerator, FloorOptions, CURSE
from topology import DIMENSIONS
from config import resources_dir

DOORS = ("Left", "Up", "Right", "Down")
DIRS = ("Left", "Up-Left", "Up", "Up-Right", "Right", "Down-Right", "Down", "Down-Left")
COMBOS = (
    (False, False, True),
    (False, True, False),
    (False, True, True),
    (True, False, False),
    (True, False, True),
    (True, True, False),
    (True, True, True),
)


def direction(boss, center=False):
    if center:
        width, height = DIMENSIONS[boss.shape]
        dx, dy = boss.x + (width - 1) / 2 - 6, boss.y + (height - 1) / 2 - 6
    else:
        dx, dy = boss.x - 6, boss.y - 6
    if dx == 0 and dy == 0:
        return None
    sector = int((math.degrees(math.atan2(-dy, dx)) + 22.5) // 45) % 8
    return ("Right", "Up-Right", "Up", "Up-Left", "Left", "Down-Left", "Down", "Down-Right")[sector]


def run_task(task):
    stage, stage_type, combo_index, count, start, xl, hard, center = task
    luna, voodoo, fragmented = COMBOS[combo_index - 1]
    gen = FloorGenerator(RoomLibrary(resources_dir() / "rooms"),
                         BossPools(resources_dir() / "bosspools.xml"))
    doors, directions, attempts, boss_dist, failures = Counter(), Counter(), Counter(), Counter(), Counter()
    directions_by_attempt = {}
    rooms = 0
    started = time.time()
    for run_seed in range(start, start + count):
        curse = CURSE["LABYRINTH"] if xl else 0
        try:
            result = gen.generate(FloorOptions(0, stage=stage, stage_type=stage_type, run_seed=run_seed,
                                               hard=hard, curse=curse, luna=luna, voodoo_head=voodoo,
                                               fragmented_card=fragmented))
        except Exception as error:
            failures[str(error)] += 1
            continue
        boss = next(room for room in result.layout.rooms if room.kind == "boss")
        doors[DOORS[boss.direction]] += 1
        directions[direction(boss, center)] += 1
        attempts[result.attempts] += 1
        bucket = directions_by_attempt.setdefault(result.attempts, Counter())
        bucket[direction(boss, center)] += 1
        boss_dist[boss.distance] += 1
        rooms += len(result.layout.rooms)
    generated = count - sum(failures.values())
    return {
        "stage": stage, "stage_type": stage_type, "combo": combo_index, "xl": xl, "hard": hard,
        "start": start, "count": count, "generated": generated,
        "doors": dict(doors), "directions": dict(directions), "attempts": dict(attempts),
        "boss_distance": dict(boss_dist), "rooms_total": rooms,
        "directions_by_attempt": {str(k): dict(v) for k, v in directions_by_attempt.items()},
        "failures": dict(failures), "seconds": time.time() - started,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("count", type=int, nargs="?", default=1000)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--layers", default="1")
    parser.add_argument("--combos", default="1,2,3,4,5,6,7")
    parser.add_argument("--xl", action="store_true")
    parser.add_argument("--hard", action="store_true")
    parser.add_argument("--center", action="store_true", help="measure from the large-room center rather than its top-left cell")
    parser.add_argument("--workers", type=int, default=max(1, min(4, os.cpu_count() or 1)))
    parser.add_argument("--output", default="results/direction_stats.json")
    args = parser.parse_args()
    layer_specs = []
    for token in args.layers.split(","):
        fields = token.split(":")
        layer_specs.append((int(fields[0]), int(fields[1]) if len(fields) > 1 else 0))
    combos = [int(x) for x in args.combos.split(",")]
    tasks = [(stage, stage_type, combo, args.count, args.start, args.xl, args.hard, args.center)
             for stage, stage_type in layer_specs for combo in combos]
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for result in executor.map(run_task, tasks):
            results.append(result)
            n = result["generated"]
            label = f"{'XL' if args.xl else 'N'}{result['combo']} stage={result['stage']} type={result['stage_type']}"
            if n:
                attempts_mean = sum(int(k) * v for k, v in result["attempts"].items()) / n
                depth_mean = sum(int(k) * v for k, v in result["boss_distance"].items()) / n
                doors = " ".join(f"{d}={result['doors'].get(d, 0) / n:.5f}" for d in DOORS)
                directions = " ".join(f"{d}={result['directions'].get(d, 0) / n:.5f}" for d in DIRS)
                print(f"\n{label}: attempts={attempts_mean:.4f}, boss_distance={depth_mean:.4f}, rooms={result['rooms_total']/n:.3f}", flush=True)
                print("doors", doors, flush=True)
                print("dirs ", directions, flush=True)
            if result["failures"]:
                print("failures", result["failures"], flush=True)
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"args": vars(args), "results": results}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
