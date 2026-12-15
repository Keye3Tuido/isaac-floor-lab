"""Minimal STB1 reader and RoomConfig weighted selection.

Only generation-facing fields are decoded; entity/spawn payloads are skipped.
Selection behavior is reconstructed from 0x00835240 and the STB layout in the
local v1.9.7.20.J514 installation.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import struct

try:
    from .topology import XorShift
except ImportError:
    from topology import XorShift

F32 = lambda value: struct.unpack("<f", struct.pack("<f", value))[0]


# Door positions for slots L, U, R, D, then the second slot on each side.
def door_locations(shape, width, height):
    w, h = width, height
    locs = [(-1, 3), (6, -1), (w, 3), (6, h), (-1, 10), (19, -1), (w, 10), (19, h)]
    if shape == 9:       # top-left cell absent
        locs[0], locs[1] = (12, 3), (6, 6)
    elif shape == 10:    # top-right cell absent
        locs[2], locs[5] = (13, 3), (19, 6)
    elif shape == 11:    # bottom-left cell absent
        locs[3], locs[4] = (6, 7), (12, 10)
    elif shape == 12:    # bottom-right cell absent
        locs[6], locs[7] = (13, 10), (19, 7)
    if shape in (2, 7):
        for slot in (1, 3, 4, 5, 6, 7):
            locs[slot] = None
    elif shape in (3, 5):
        for slot in (0, 2, 4, 5, 6, 7):
            locs[slot] = None
    elif shape == 1:
        for slot in (4, 5, 6, 7):
            locs[slot] = None
    elif shape == 4:
        locs[5] = locs[7] = None
    elif shape == 6:
        locs[4] = locs[6] = None
    return locs


@dataclass
class RoomConfig:
    stage: int
    index: int
    type: int
    variant: int
    subtype: int
    difficulty: int
    name: str
    original_weight: float
    width: int
    height: int
    shape: int
    doors: int
    weight: float

    @property
    def cells(self):
        return self.width // 13, self.height // 7


def parse_stb(path: Path, stage: int):
    data = path.read_bytes()
    if data[:4] != b"STB1":
        raise ValueError(f"{path}: not STB1")
    count, = struct.unpack_from("<I", data, 4)
    offset = 8
    rooms = []
    for index in range(count):
        room_type, variant, subtype, difficulty, name_len = struct.unpack_from("<IIIBH", data, offset)
        offset += 15
        name = data[offset:offset + name_len].decode("utf-8", errors="replace")
        offset += name_len
        weight, width, height, shape, door_count, spawn_count = struct.unpack_from("<fBBBBH", data, offset)
        offset += 10
        doors = []
        for _ in range(door_count):
            x, y, exists = struct.unpack_from("<hhB", data, offset)
            offset += 5
            if exists:
                doors.append((x, y))
        locations = door_locations(shape, width, height)
        door_mask = 0
        for slot, location in enumerate(locations):
            if location is not None and location in doors:
                door_mask |= 1 << slot
        rooms.append(RoomConfig(stage, index, room_type, variant, subtype, difficulty, name,
                                weight, width, height, shape, door_mask, weight))
        for _ in range(spawn_count):
            _x, _y, entries = struct.unpack_from("<HHB", data, offset)
            offset += 5 + entries * 10
    if offset != len(data):
        raise ValueError(f"{path}: trailing/misaligned data ({offset:#x} != {len(data):#x})")
    return rooms


class RoomLibrary:
    def __init__(self, root: Path):
        self.root = root
        self.stages: dict[int, list[RoomConfig]] = {}
        self.greed_stages: dict[int, list[RoomConfig]] = {}
        self.names: dict[int, str] = {}
        for path in sorted(root.glob("*.stb")):
            stage = int(path.name[:2])
            self.stages[stage] = parse_stb(path, stage)
            self.names[stage] = path.name[3:-4]
            # 0x008358b0 has a second 0x2c-byte library per stage. Greed and
            # Greedier use these separate STB records, not the ordinary rooms.
            greed_path = root / "greed" / path.name
            self.greed_stages[stage] = parse_stb(greed_path, stage) if greed_path.exists() else self.stages[stage]

    @staticmethod
    def _matches(rooms, room_type=1, shape=13, min_variant=0, max_variant=0xFFFFFFFF,
                 min_difficulty=0, max_difficulty=0xFF, required_doors=0, subtype=-1):
        result = []
        for room in rooms:
            if room.type != room_type:
                continue
            if shape != 13 and room.shape != shape:
                continue
            if not (min_variant <= room.variant <= max_variant):
                continue
            if not (min_difficulty <= room.difficulty <= max_difficulty):
                continue
            if room.doors & required_doors != required_doors:
                continue
            if subtype != -1 and room.subtype != subtype:
                continue
            result.append(room)
        return result

    def candidates(self, stage, mode=-1, **query):
        if "type" in query:
            query["room_type"] = query.pop("type")
        # 0x00835377..0x008353f3: Void merges the per-chapter query results
        # before doing one weighted pick, rather than falling back in sequence.
        stages = self.greed_stages if mode in (2, 3) else self.stages
        if isinstance(stage, (tuple, list)):
            rooms = [room for stage_id in stage for room in stages[stage_id]]
        else:
            rooms = stages[stage]
        return self._matches(rooms, **query)

    def enabled_shapes(self, stage_ids, min_difficulty, max_difficulty):
        candidates = []
        for stage in stage_ids:
            candidates.extend(self.candidates(stage, room_type=1, min_difficulty=min_difficulty,
                                              max_difficulty=max_difficulty))
        return {room.shape for room in candidates if 1 <= room.shape <= 12}, len(candidates)

    @staticmethod
    def unit_float(rng: XorShift):
        # Same unsigned conversion and 0x2f7ffffe multiplier as the binary.
        return F32(F32(rng.next()) * 2.3283061589829401e-10)

    def select(self, stage, seed, reduce_weight=True, shifts=(1, 21, 20), **query):
        candidates = self.candidates(stage, **query)
        if not candidates:
            return None
        rng = XorShift(seed, shifts)
        required_doors = query.get("required_doors", 0)
        exact = []
        total_weight = F32(0.0)
        exact_weight = F32(0.0)
        for room in candidates:
            total_weight = F32(total_weight + room.weight)
            if room.doors == required_doors:
                exact.append(room)
                exact_weight = F32(exact_weight + room.weight)
        if total_weight <= 0:
            return None
        pick_float = self.unit_float(rng)
        ratio = self.unit_float(rng)
        use_exact = bool(exact) and F32(F32(exact_weight / total_weight) * F32(9.99)) > ratio
        pool, weight = (exact, exact_weight) if use_exact else (candidates, total_weight)
        target = F32(pick_float * weight)
        current = F32(0.0)
        selected = None
        for room in pool:
            current = F32(current + room.weight)
            if current > target:
                selected = room
                break
        if selected is not None and reduce_weight:
            selected.weight = max(F32(selected.weight * F32(0.1)), F32(1e-7))
        return selected
