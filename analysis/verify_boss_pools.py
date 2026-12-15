"""Verify ordinary and Double Trouble boss-pool calls against 0x004235d0."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_topology import Runtime
from seeds import BOSS_POOL_SHIFTS, boss_pool_seed
from boss import BossPools
from floor import room_config_stage
from topology import XorShift


def main():
    from config import resources_dir
    pools = BossPools(resources_dir() / "bosspools.xml")
    names = {1: "basement", 4: "caves", 7: "depths", 10: "womb"}
    mismatches = []
    cases = 0
    for stage in (1, 3, 4, 5, 7):
        rcs = room_config_stage(stage, 0)
        name = names[rcs]
        for seed_number in range(1, 101):
            cases += 1
            seed = boss_pool_seed(seed_number, rcs)
            native = Runtime().select_boss_pool(stage, 0, rcs, seed, pools.pools[name],
                                                pools.double_trouble.get(name, 0))
            rng = XorShift(seed, BOSS_POOL_SHIFTS)
            boss_id = pools.select(stage, 0, rcs, rng, True)
            if boss_id != native["boss_id"] or rng.seed != native["rng_after"]:
                mismatches.append({"stage": stage, "seed_number": seed_number,
                                   "python_id": boss_id, "native": native})
    report = {"cases": cases, "matched": cases - len(mismatches), "mismatches": mismatches}
    output = ROOT / "results" / "binary_boss_pool_diff.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"matched={report['matched']}/{cases}")


if __name__ == "__main__":
    main()
