from collections import Counter
from pathlib import Path

from room_config import RoomLibrary
from boss import BossPools
from floor import FloorGenerator, FloorOptions, CURSE
from topology import SHAPES
from config import resources_dir

ROOT = Path(__file__).resolve().parents[1]


def signature(result):
    return sorted((r.shape, r.x, r.y, r.px, r.py, r.direction, r.kind,
                   r.extra.get("config").variant if r.extra.get("config") else -1)
                  for r in result.layout.rooms)


def validate(result):
    layout = result.layout
    assert layout.rooms[0].distance == 0
    kinds = {r.kind for r in layout.rooms}
    assert "boss" in kinds
    assert "super_secret" in kinds
    assert "secret" in kinds
    if result.options.stage < 7:
        assert "shop" in kinds
        assert "treasure" in kinds
    for room in layout.rooms:
        for dx, dy in SHAPES[room.shape]:
            assert layout.grid[room.y + dy][room.x + dx] is room
        if room.kind not in ("normal", "start"):
            assert room.extra.get("config") is not None


def run_case(gen, name, count, **kwargs):
    attempts = Counter()
    totals = Counter()
    for seed in range(1, count + 1):
        options = FloorOptions(stage_seed=seed, **kwargs)
        result = gen.generate(options)
        validate(result)
        attempts[result.attempts] += 1
        totals["rooms"] += len(result.layout.rooms)
        totals["large"] += sum(r.shape != 1 for r in result.layout.rooms)
        totals["secret_neighbors"] += sum(1 for r in result.layout.rooms if r.kind == "secret" for _ in [0])
    print(f"{name}: floors={count}, attempts_mean={sum(k*v for k,v in attempts.items())/count:.4f}, "
          f"attempts_max={max(attempts)}, rooms_mean={totals['rooms']/count:.3f}, "
          f"large_mean={totals['large']/count:.3f}, retries={sum(v for k,v in attempts.items() if k>1)}")


def main():
    lib = RoomLibrary(resources_dir() / "rooms")
    bp = BossPools(resources_dir() / "bosspools.xml")
    gen = FloorGenerator(lib, bp)
    for seed in range(1, 21):
        a = gen.generate(FloorOptions(seed))
        b = gen.generate(FloorOptions(seed))
        assert signature(a) == signature(b), f"non-deterministic seed {seed}"
    run_case(gen, "Basement I normal", 1000, stage=1)
    run_case(gen, "Basement I hard", 1000, stage=1, hard=True)
    run_case(gen, "Basement I XL", 1000, stage=1, curse=CURSE["LABYRINTH"])
    run_case(gen, "Depths II hard", 1000, stage=6, hard=True)
    run_case(gen, "Womb I hard", 1000, stage=7, hard=True)
    run_case(gen, "The Void hard", 100, stage=12, hard=True)
    print("full-floor invariants and 20 deterministic repeats: PASS")


if __name__ == "__main__":
    main()
