"""Clean-room floor topology model from isaac-ng.exe v1.9.7.20.J514.

Primary code references (virtual addresses in the analyzed binary):
  0x009c5360 RNG/state initialization, 0x009c5420 candidate orchestration,
  0x009c7e90 growth loop, 0x009c84c0 candidate construction,
  0x009c9620 Fisher-Yates shuffle, 0x009c74f0/0x009c7650 dead ends.
No third-party floor-generator code is used here.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

MASK32 = 0xFFFFFFFF
N = 13
START = (6, 6)
INVALID = (-1, -1)


class XorShift:
    __slots__ = ("seed", "shifts", "calls", "stream")
    listeners = []

    def __init__(self, seed: int, shifts=(5, 9, 7)):
        self.seed = seed & MASK32
        self.shifts = tuple(shifts)
        self.calls = 0
        self.stream = "private"

    def clone(self):
        other = XorShift(self.seed, self.shifts)
        other.calls = self.calls
        other.stream = self.stream
        return other

    def next(self) -> int:
        s1, s2, s3 = self.shifts
        x = self.seed
        before = x
        x ^= x >> s1
        x &= MASK32
        x ^= (x << s2) & MASK32
        x &= MASK32
        x ^= x >> s3
        self.seed = x & MASK32
        self.calls += 1
        for listener in tuple(type(self).listeners):
            listener(self, before, self.seed, self.calls)
        return self.seed

    def restore(self, seed):
        before, self.seed = self.seed, seed & MASK32
        for listener in tuple(type(self).listeners):
            listener(self, before, self.seed, self.calls)

    def randint(self, n: int) -> int:
        if n == 0:
            self.next()
            return 0
        return self.next() % n

    def shuffle(self, values: list) -> None:
        # 0x009c9620: back-to-front Fisher-Yates, unsigned modulo.
        for i in range(len(values) - 1, 0, -1):
            j = self.next() % (i + 1)
            values[i], values[j] = values[j], values[i]


# Shape ids and occupied cells. I/J shapes are geometrically narrow, not wider.
SHAPES = {
    1: ((0, 0),),
    2: ((0, 0),),
    3: ((0, 0),),
    4: ((0, 0), (0, 1)),
    5: ((0, 0), (0, 1)),
    6: ((0, 0), (1, 0)),
    7: ((0, 0), (1, 0)),
    8: ((0, 0), (1, 0), (0, 1), (1, 1)),
    9: ((1, 0), (0, 1), (1, 1)),   # missing top-left
    10: ((0, 0), (0, 1), (1, 1)),  # missing top-right
    11: ((0, 0), (1, 0), (1, 1)),  # missing bottom-left
    12: ((0, 0), (1, 0), (0, 1)),  # missing bottom-right
}
DIMENSIONS = {
    1: (1, 1), 2: (1, 1), 3: (1, 1), 4: (1, 2), 5: (1, 2),
    6: (2, 1), 7: (2, 1), 8: (2, 2), 9: (2, 2), 10: (2, 2),
    11: (2, 2), 12: (2, 2),
}
DIRECTIONS = ((-1, 0), (0, -1), (1, 0), (0, 1))

# Door-slot destinations, checked against 0x009c7000 and the shape tables.
DOOR_OFFSETS = {
    1: ((-1, 0), (0, -1), (1, 0), (0, 1), None, None, None, None),
    2: ((-1, 0), None, (1, 0), None, None, None, None, None),
    3: (None, (0, -1), None, (0, 1), None, None, None, None),
    4: ((-1, 0), (0, -1), (1, 0), (0, 2), (-1, 1), None, (1, 1), None),
    5: (None, (0, -1), None, (0, 2), None, None, None, None),
    6: ((-1, 0), (0, -1), (2, 0), (0, 1), None, (1, -1), None, (1, 1)),
    7: ((-1, 0), None, (2, 0), None, None, None, None, None),
    8: ((-1, 0), (0, -1), (2, 0), (0, 2), (-1, 1), (1, -1), (2, 1), (1, 2)),
    9: ((0, 0), (0, 0), (2, 0), (0, 2), (-1, 1), (1, -1), (2, 1), (1, 2)),
    10: ((-1, 0), (0, -1), (1, 0), (0, 2), (-1, 1), (1, 0), (2, 1), (1, 2)),
    11: ((-1, 0), (0, -1), (2, 0), (0, 1), (0, 1), (1, -1), (2, 1), (1, 2)),
    12: ((-1, 0), (0, -1), (2, 0), (0, 2), (-1, 1), (1, -1), (1, 1), (1, 1)),
}

# Origin adjustments for each direction and each entry in SHAPE_WEIGHTS.
DIRECTION_SHAPES = (
    (6, 4, 4, 8, 8, 12, 10, 11, 11, 9, 9, 2, 7),
    (4, 6, 6, 8, 8, 12, 11, 10, 10, 9, 9, 3, 5),
    (6, 4, 4, 8, 8, 11, 9, 10, 10, 12, 12, 2, 7),
    (4, 6, 6, 8, 8, 10, 9, 11, 11, 12, 12, 3, 5),
)
DIRECTION_OFFSETS = (
    ((-1, 0), (0, 0), (0, -1), (-1, 0), (-1, -1), (-1, 0), (-1, -1), (-1, 0), (-1, -1), (-1, 0), (-1, -1), (0, 0), (-1, 0)),
    ((0, -1), (0, 0), (-1, 0), (0, -1), (-1, -1), (0, -1), (-1, -1), (0, -1), (-1, -1), (0, -1), (-1, -1), (0, 0), (0, -1)),
    ((0, 0), (0, 0), (0, -1), (0, 0), (0, -1), (0, 0), (0, -1), (0, 0), (0, -1), (0, 0), (0, -1), (0, 0), (0, 0)),
    ((0, 0), (0, 0), (-1, 0), (0, 0), (-1, 0), (0, 0), (-1, 0), (0, 0), (-1, 0), (0, 0), (-1, 0), (0, 0), (0, 0)),
)
SHAPE_WEIGHTS = (48, 24, 24, 24, 24, 72, 72, 36, 36, 36, 36, 24, 24)


@dataclass
class Candidate:
    shape: int
    x: int
    y: int
    px: int
    py: int
    direction: int
    distance: int


@dataclass
class Room(Candidate):
    index: int = -1
    dead_end: bool = False
    kind: str = "normal"
    invisible: bool = False
    doors: int = 0
    required_doors: int = 0
    extra: dict = field(default_factory=dict)

    @property
    def pos(self):
        return self.x, self.y

    @property
    def placed(self):
        return self.px, self.py


class Layout:
    def __init__(self, blocked=()):
        self.rooms: list[Room] = []
        self.grid: list[list[Room | None]] = [[None] * N for _ in range(N)]
        self.dead_ends: list[Room] = []
        self.non_dead_ends: list[Room] = []
        # Native topology+0x2b8 is a byte grid independent of the room-index
        # grid. Challenge 44 carries it across partitions (0x009c9450).
        self.blocked = set(blocked)

    @staticmethod
    def in_bounds(x, y):
        return 0 <= x < N and 0 <= y < N

    def at(self, x, y):
        return self.grid[y][x] if self.in_bounds(x, y) else None

    def fits(self, x, y, shape, mega_satan_door=False):
        if shape not in SHAPES:
            return False
        for dx, dy in SHAPES[shape]:
            tx, ty = x + dx, y + dy
            if not self.in_bounds(tx, ty) or self.grid[ty][tx] is not None:
                return False
            if (tx, ty) in self.blocked:
                return False
            if mega_satan_door and (tx, ty) == (6, 5):
                return False
        return True

    def place(self, c: Candidate, kind="normal"):
        room = Room(**c.__dict__, index=len(self.rooms), kind=kind)
        for dx, dy in SHAPES[room.shape]:
            self.grid[room.y + dy][room.x + dx] = room
        self.rooms.append(room)
        return room

    def neighbor_count(self, x, y):
        center = self.at(x, y)
        count = 0
        for dx, dy in DIRECTIONS:
            other = self.at(x + dx, y + dy)
            if other is not None and other is not center:
                count += 1
        return count

    @staticmethod
    def door_target(x, y, shape, slot):
        offset = DOOR_OFFSETS[shape][slot]
        if offset is None:
            return INVALID
        return x + offset[0], y + offset[1]

    def doors_match(self, c: Candidate):
        # Narrow I shapes use their rectangular counterparts for neighbor tests.
        test_shape = {2: 1, 7: 6, 3: 1, 5: 4}.get(c.shape, c.shape)
        for slot in range(8):
            tx, ty = self.door_target(c.x, c.y, test_shape, slot)
            if (tx, ty) == INVALID or not self.in_bounds(tx, ty):
                continue
            other = self.at(tx, ty)
            if other is None:
                continue
            src_offset = DOOR_OFFSETS[c.shape][slot]
            if src_offset is None:
                return False
            dst = (c.x + src_offset[0], c.y + src_offset[1])
            if slot % 4 == 0:
                src = (dst[0] + 1, dst[1])
            elif slot % 4 == 1:
                src = (dst[0], dst[1] + 1)
            elif slot % 4 == 2:
                src = (dst[0] - 1, dst[1])
            else:
                src = (dst[0], dst[1] - 1)
            if not any(self.door_target(other.x, other.y, other.shape, j) == src for j in range(8)):
                return False
        return True

    def update_room_state(self, room: Room):
        """0x009c7360: refresh one node's required-door mask and old-link set."""
        required = 0
        links = set()
        for slot in range(8):
            target = self.door_target(room.x, room.y, room.shape, slot)
            if target == INVALID or not self.in_bounds(*target):
                continue
            other = self.at(*target)
            if other is None or other is room:
                continue
            required |= 1 << slot
            links.add(other.index)
        room.required_doors = required
        room.extra["old_links"] = links

    def calculate_dead_ends(self):
        # 0x009c74f0: the start room is excluded; then every room's parent is excluded.
        for room in self.rooms[1:]:
            if self.neighbor_count(*room.placed) < 2:
                room.dead_end = True
        for room in self.rooms[1:]:
            dx, dy = DIRECTIONS[(room.direction + 2) & 3]
            parent = self.at(room.px + dx, room.py + dy)
            if parent is not None:
                parent.dead_end = False
        self.dead_ends = [r for r in self.rooms if r.dead_end]
        self.non_dead_ends = [r for r in self.rooms if not r.dead_end]
        # 0x009c7650 refreshes every node only at these topology-wide boundaries.
        for room in self.rooms:
            self.update_room_state(room)

    def reshape(self, room: Room, new_shape: int, new_x: int, new_y: int):
        for dx, dy in SHAPES[room.shape]:
            self.grid[room.y + dy][room.x + dx] = None
        room.shape, room.x, room.y = new_shape, new_x, new_y
        for dx, dy in SHAPES[room.shape]:
            self.grid[room.y + dy][room.x + dx] = room

    def try_resize(self, room: Room, new_shape: int, doors: int):
        # 0x009c8d20. The parent direction is retained even when the origin moves.
        trace = {"room": room.index, "x": room.x, "y": room.y, "shape": room.shape,
                 "direction": room.direction, "parent_x": room.px, "parent_y": room.py,
                 "required_doors": room.required_doors, "target_shape": new_shape, "doors": doors}
        if hasattr(self, "resize_trace"):
            self.resize_trace.append(trace)
        direction = room.direction
        opposite = (direction + 2) & 3
        shapes = (1,) + DIRECTION_SHAPES[direction]
        offsets = ((0, 0),) + DIRECTION_OFFSETS[direction]
        door_pattern = (0, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0)
        for i, (shape, (ox, oy)) in enumerate(zip(shapes, offsets)):
            if i >= len(door_pattern):
                trace["accepted"] = False
                return False  # the original loop's final out-of-range guard
            if shape != new_shape or not (doors & (1 << (opposite + door_pattern[i] * 4))):
                continue
            x, y = room.px + ox, room.py + oy
            fits = True
            for dx, dy in SHAPES[shape]:
                tx, ty = x + dx, y + dy
                other = self.at(tx, ty)
                if not self.in_bounds(tx, ty) or (other is not None and other is not room):
                    fits = False
                    break
            if not fits:
                continue
            visible = 0
            for slot in range(8):
                tx, ty = self.door_target(x, y, shape, slot)
                if (tx, ty) == INVALID:
                    continue
                other = self.at(tx, ty)
                if other is None or other is room:
                    continue
                visible += 0 if other.invisible else 1
                if not (doors & (1 << slot)):
                    fits = False
            if fits and visible <= 1:
                old_links = room.extra.get("old_links", set()).copy()
                self.reshape(room, shape, x, y)
                room.doors = doors
                # 0x009c92bb..0x009c9331 refreshes only the old linked set and
                # this room. Vacated cells in unrelated nodes can remain set.
                for index in sorted(old_links):
                    if index != room.index:
                        self.update_room_state(self.rooms[index])
                self.update_room_state(room)
                trace["accepted"] = True
                return True
        trace["accepted"] = False
        return False

    def take_dead_end(self, shape: int, doors: int, boss=False):
        # 0x009c59d0; the boss variant at 0x009c6720 adds depth/XL checks.
        for i, room in enumerate(self.dead_ends):
            if boss and room.distance <= 1:
                continue
            if boss and self._xl_for_boss:
                x, y, valid = room.px, room.py, True
                for _ in range(3):
                    dx, dy = DIRECTIONS[room.direction]
                    x, y = x + dx, y + dy
                    if not self.in_bounds(x, y):
                        valid = False
                        break
                    other = self.at(x, y)
                    if other is not None and other is not room:
                        valid = False
                        break
                    center = self.at(x, y)
                    for ddx, ddy in DIRECTIONS:
                        neighbor = self.at(x + ddx, y + ddy)
                        if neighbor is not None and neighbor is not center and neighbor is not room:
                            valid = False
                            break
                    if not valid:
                        break
                if not valid:
                    continue
            if self.try_resize(room, shape, doors):
                del self.dead_ends[i]
                return room
        return None

    def place_secret(self, blacklist: set[tuple[int, int]]):
        # 0x009c5a60. RNG is consumed for every empty, non-blacklisted grid cell.
        max_weight = 0
        candidates = []
        for y in range(N):
            for x in range(N):
                if self.at(x, y) is not None or (x, y) in blacklist or (x, y) in self.blocked:
                    continue
                weight = 10 + self._secret_rng.randint(5)
                neighbors = 0
                for direction, (dx, dy) in enumerate(DIRECTIONS):
                    other = self.at(x + dx, y + dy)
                    if other is None:
                        continue
                    opposite = (direction + 2) & 3
                    if self.door_target(other.x, other.y, other.shape, opposite) == INVALID:
                        weight -= 100
                    else:
                        neighbors += 1
                if neighbors == 0 or weight < 0:
                    continue
                if neighbors < 3:
                    weight -= 3
                if neighbors < 2:
                    weight -= 3
                if hasattr(self, "secret_candidate_trace"):
                    self.secret_candidate_trace.append({"x": x, "y": y, "weight": weight, "neighbors": neighbors})
                if weight > max_weight:
                    max_weight = weight
                    candidates = [(x, y)]
                elif weight == max_weight:
                    candidates.append((x, y))
        if not candidates:
            return None
        x, y = candidates[self._secret_rng.randint(len(candidates))]
        room = self.place(Candidate(1, x, y, -1, -1, -1, 0), "secret")
        room.invisible = True
        # 0x009c5e9b..0x009c5ee3 refreshes the new secret and all four neighbors.
        self.update_room_state(room)
        for dx, dy in DIRECTIONS:
            other = self.at(x + dx, y + dy)
            if other is not None and other is not room:
                self.update_room_state(other)
        return room


class TopologyGenerator:
    def __init__(self, seed, enabled_shapes=None, xl=False, void=False, mega_satan_door=False):
        self.rng = XorShift(seed, (5, 9, 7))
        self.enabled_shapes = set(enabled_shapes or range(1, 13))
        self.xl = xl
        self.void = void
        self.mega_satan_door = mega_satan_door

    def candidates(self, layout: Layout, room: Room, enable_all=False):
        result = []
        for slot in range(8):
            px, py = layout.door_target(room.x, room.y, room.shape, slot)
            if (px, py) == INVALID or not layout.in_bounds(px, py):
                continue
            if not layout.fits(px, py, 1, self.mega_satan_door):
                continue
            direction = slot & 3
            if 1 in self.enabled_shapes:
                result.append(Candidate(1, px, py, px, py, direction, room.distance + 1))
            for shape, (ox, oy), weight in zip(DIRECTION_SHAPES[direction], DIRECTION_OFFSETS[direction], SHAPE_WEIGHTS):
                selected = weight != 0 and self.rng.next() % weight == 0
                if 1 not in self.enabled_shapes or enable_all:
                    selected = True
                x, y = px + ox, py + oy
                if selected and shape in self.enabled_shapes and layout.fits(x, y, shape, self.mega_satan_door):
                    result.append(Candidate(shape, x, y, px, py, direction, room.distance + 1))
        return result

    def grow(self, target: int, start=(6, 6, 1), blocked=()):
        # 0x009c9410 writes a persistent byte grid, separate from room
        # occupancy. Secret/ultra-secret placement reads this same grid.
        layout = Layout(set(blocked) | ({(6, 5)} if self.mega_satan_door else set()))
        start_x, start_y, start_shape = start
        start = layout.place(Candidate(start_shape, start_x, start_y, -1, -1, -1, 0), "start")
        queue = deque([start])
        placed = 0
        while queue and placed < target:
            parent = queue.popleft()
            candidates = self.candidates(layout, parent)
            self.rng.shuffle(candidates)
            if parent is start:
                budget = len(candidates) if target > 15 else 2 + (self.rng.next() & 1)
            else:
                budget = min(len(candidates), sum(self.rng.next() & 1 for _ in range(4)))
            accepted = 0
            for c in candidates:
                if not layout.fits(c.x, c.y, c.shape, self.mega_satan_door):
                    continue
                if layout.neighbor_count(c.px, c.py) >= 2:
                    if not (self.xl or self.void) or self.rng.randint(10) != 0:
                        continue
                if not layout.doors_match(c):
                    continue
                room = layout.place(c)
                placed += 1
                accepted += 1
                if self.rng.randint(3) == 0:
                    queue.append(room)
                else:
                    queue.appendleft(room)
                if accepted >= budget or placed >= target:
                    break
        return layout

    def add_dead_end(self, layout: Layout):
        for parent in layout.rooms:
            for c in self.candidates(layout, parent, True):
                if layout.fits(c.x, c.y, c.shape, self.mega_satan_door) and layout.neighbor_count(c.px, c.py) < 2:
                    layout.place(c)
                    return True
        return False

    def create(self, target: int, min_dead_ends=5, start=(6, 6, 1), blocked=()):
        layout = self.grow(target, start, blocked)
        layout._xl_for_boss = self.xl
        layout._secret_rng = self.rng
        layout.calculate_dead_ends()
        if len(layout.dead_ends) < min_dead_ends:
            for _ in range(5):
                if not self.add_dead_end(layout):
                    # A failed completion pass does not break the native
                    # five-attempt loop or suppress its later candidate rolls.
                    continue
                layout.calculate_dead_ends()
                if len(layout.dead_ends) >= min_dead_ends:
                    break
        # 0x009c555b..0x009c5565: signed descending distance. cmovge selects
        # the incumbent on equality; a strictly greater candidate replaces it.
        dead = layout.dead_ends
        for i in range(len(dead)):
            best = i
            for j in range(i + 1, len(dead)):
                if dead[best].distance < dead[j].distance:
                    best = j
            dead[i], dead[best] = dead[best], dead[i]
        return layout
