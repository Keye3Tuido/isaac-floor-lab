from collections import Counter
from topology import TopologyGenerator, SHAPES


def signature(layout):
    return sorted((r.index, r.shape, r.x, r.y, r.px, r.py, r.direction, r.distance, r.dead_end) for r in layout.rooms)


def validate(layout, target):
    assert layout.rooms[0].kind == "start"
    assert (layout.rooms[0].x, layout.rooms[0].y) == (6, 6)
    assert len(layout.rooms) >= target + 1
    assert len(layout.dead_ends) >= 5
    for room in layout.rooms:
        cells = 0
        for dx, dy in SHAPES[room.shape]:
            assert layout.grid[room.y + dy][room.x + dx] is room
            cells += 1
        assert cells == len(SHAPES[room.shape])
        if room.index:
            assert room.distance > 0
            dx, dy = ((-1, 0), (0, -1), (1, 0), (0, 1))[(room.direction + 2) & 3]
            assert layout.at(room.px + dx, room.py + dy) is not None
    for y in range(13):
        for x in range(13):
            room = layout.at(x, y)
            if room is not None:
                assert (x, y) in {(room.x + dx, room.y + dy) for dx, dy in SHAPES[room.shape]}


def main():
    for target, xl in ((7, False), (19, False), (44, True), (49, True)):
        for seed in range(1, 1001):
            a = TopologyGenerator(seed, xl=xl, void=xl).create(target)
            validate(a, target)
            if seed <= 10:
                b = TopologyGenerator(seed, xl=xl, void=xl).create(target)
                assert signature(a) == signature(b)
    for target, xl in ((7, False), (19, False), (44, True), (49, True)):
        stats = Counter()
        for seed in range(1, 1001):
            layout = TopologyGenerator(seed, xl=xl, void=xl).create(target)
            stats["rooms"] += len(layout.rooms)
            stats["cells"] += sum(len(SHAPES[r.shape]) for r in layout.rooms)
            stats["dead"] += len(layout.dead_ends)
            stats["large"] += sum(r.shape != 1 for r in layout.rooms)
        print(f"target={target} xl={xl}: " + ", ".join(f"{k}={v/1000:.3f}" for k, v in stats.items()))
    print("topology invariants: PASS (4,040 floors; 40 deterministic repeats)")


if __name__ == "__main__":
    main()
