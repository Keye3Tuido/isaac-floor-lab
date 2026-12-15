"""Expose the two XL boss-pool selections for direct native comparison."""
from pathlib import Path
import argparse
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_topology import Runtime
from boss import BossPools
from seeds import boss_pool_seed, BOSS_POOL_SHIFTS
from topology import XorShift

parser = argparse.ArgumentParser()
parser.add_argument("run_seed", type=lambda value: int(value, 0))
parser.add_argument("--rcs", type=int, default=1)
args = parser.parse_args()
from config import resources_dir
pools = BossPools(resources_dir() / "bosspools.xml")
rng = XorShift(boss_pool_seed(args.run_seed, args.rcs), BOSS_POOL_SHIFTS)
print("initial", rng.seed)
history = set()
for index in range(2):
    before = rng.seed
    boss = pools.select(1, 0, args.rcs, rng, temporary=history)
    native = Runtime().select_boss_pool(1, 0, args.rcs, before, pools.pools["basement"],
                                        pools.double_trouble.get("basement", 0),
                                        temporary=history if index else set())
    print("selection", index + 1, "before", before, "python_id", boss, "after", rng.seed,
          "native_id", native["boss_id"], "native_after", native["rng_after"], "history", history)
print("basement entries", pools.pools["basement"])
