"""Instrument the original ordinary-floor generator with native STB/BossPool data.

The generator, topology, room filtering/weighting and layout writes execute x86
from the copied PE. Only explicitly recorded external player/achievement queries
are substituted. This is a reverse-engineering harness, not the web simulator.
"""
from dataclasses import dataclass, field
from pathlib import Path
import argparse
import json
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_rooms import RoomRuntime
from boss import BossPools
from floor import room_config_stage
from seeds import boss_pool_seed, stage_seed, stage_seeds
from topology import XorShift
from config import resources_dir
from catalog import load_catalog
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UcError
from unicorn.x86_const import *

TRACE_NAMES = {
    0x007487D0: "GenerateOrdinaryLayout",
    0x00740CF0: "PlaceSpecialRooms",
    0x00749890: "PlaceSpecialRooms",
    0x009C5360: "InitTopologyRng",
    0x009C5420: "GenerateTopology",
    0x00835240: "SelectRoomConfig",
    0x00835840: "SelectRoomConfigFallback",
    0x004235D0: "SelectBoss",
    0x00740A00: "SelectBossConfig",
    0x009C68E0: "TakeBossDeadEnd",
    0x009C59D0: "TakeSpecialDeadEnd",
    0x009C5A60: "PlaceSecret",
    0x009C5F70: "PlaceUltraSecret",
    0x009C7360: "UpdateRoomState",
    0x00740430: "WriteLayoutRoom",
    0x009D6060: "HasCollectible",
    0x009D6690: "PlayerWithTrinket",
    0x007D42C0: "GetTrinketCount",
    0x004501C0: "AnyPlayerHasTrinket",
    0x0074DA50: "PopulateRoomPickups",
    0x0070F000: "InitLevelHistory",
    0x006F6800: "ConstructLevelHistory",
    0x006FF700: "CopyRoomDescriptor",
    0x0074F240: "CloneDoorLink",
    0x00418D70: "GetPlayerAt",
    0x007406F0: "BuildSecretBlacklist",
    0x009C8D20: "TryResizeRoom",
    0x007570F0: "GenerateDownpourQuest",
    0x00757390: "GenerateMinesQuest",
    0x009C55A0: "PlaceQuestNode",
    0x0042CAB0: "InitializeDescriptorRng",
}


@dataclass
class NativeInput:
    run_seed: int = 1
    stage: int = 1
    stage_type: int = 0
    mode: int = 0
    challenge_id: int = 0
    curse_mode: str = "override"
    curse_gate_50: bool = False
    curse_gate_6d: bool = False
    curse_gate_2fc: int = 0
    curse_roll_block: int = 0
    level_curses: int = 0
    game_curses: int = 0
    game_flags: int = 0
    book_picked_up: bool = False
    local_coop_players: int = 0
    character_id: int = 0
    persistent_mode: int = 0
    unlock_overrides_blocked: bool = False
    boss_gate_51: bool = False
    boss_gate_6e: bool = False
    boss_gate_8e: bool = False
    shop_upgrade_mask: int = 0
    victory_laps: int = 0
    treasure_rooms_skipped: int = 0
    treasure_rooms_visited: int = 0
    planetarium_history_blocked: bool = False
    golden_trinkets: set[int] = field(default_factory=set)
    max_hearts: int = 6
    red_hearts: int = 6
    black_hearts: int = 0
    soul_hearts: int = 0
    coins: int = 5
    keys: int = 0
    bombs: int = 0
    active_item_id: int = 0
    seed_effects: set[int] = field(default_factory=set)
    seen_bosses: set[int] = field(default_factory=set)
    temporary_bosses: set[int] = field(default_factory=set)
    miniboss_history: int = 0
    pool_seeds: dict[int, int] = field(default_factory=dict)
    all_achievements: bool = False
    planetarium_unlocked: bool = False
    strange_door_unlocked: bool = False
    forgotten_unlocked: bool = False
    native_descriptor_cleanup: bool = True
    achievements: set[int] = field(default_factory=set)
    items: dict[int, int] = field(default_factory=dict)
    trinkets: dict[int, int] = field(default_factory=dict)
    players: list[dict] = field(default_factory=list)


class FloorRuntime(RoomRuntime):
    def __init__(self, options: NativeInput, detailed=True, record_attempts=True, instruction_limit=250000000):
        self.options = options
        self.instruction_limit = instruction_limit
        self.detailed = detailed
        self.record_attempts = record_attempts
        self.events = []
        self.rng_events = []
        self.secret_candidates = []
        self.blacklist_slots = []
        self.substitutions = []
        self.achievement_queries = []
        self.pending_returns = {}
        self.recent_addresses = []
        self.call_sequence = 0
        # Quest and Knife Piece 1 verification can execute many predecessors or
        # retries. Give these paths a larger temporary native arena.
        if ((options.game_flags & 0x10000 and options.stage <= 6) or options.items.get(626, 0) > 0):
            self.heap_size = 0x10000000
            self.instruction_limit = max(self.instruction_limit, 1000000000)
        super().__init__()
        seed_effects = set(options.seed_effects)
        if options.challenge_id == 21:
            seed_effects.add(57)
        self._init_seed_map(self._empty_map(seed_effects))
        # 0x006f67d0 inserts challenge room filters into Game+0x54's map.
        # It must have a real sentinel before the first insertion or lookup.
        self.write32(self.game + 0x54, self._empty_map())
        self._init_boss_pools()
        self._init_player_state()
        self._init_trace()
        if not self.detailed and self.record_attempts:
            self._init_attempt_trace()
        self._init_substitutions()
        self.level = self.alloc(0x18400)
        self._init_level()
        self._watch_rng(self.level + 0x182D4, "level")
        if self.detailed:
            for rcs in range(37):
                self._watch_rng(self.boss_manager + rcs * 0x3C + 0x28, f"boss_pool:{rcs}")

    def _watch_rng(self, address, stream):
        def write(uc, access, target, size, value, _user):
            self.rng_events.append({"stream": stream, "address": target, "site": self.uc.reg_read(UC_X86_REG_EIP),
                                    "before": self.read32(target), "after": value,
                                    "event_index": len(self.events)})
        self.uc.hook_add(UC_HOOK_MEM_WRITE, write, begin=address, end=address + 3)

    def _empty_map(self, values=()):
        values = sorted(values)
        head = self.alloc(0x20)
        for offset in (0, 4, 8):
            self.write32(head + offset, head)
        self.uc.mem_write(head + 0x0D, b"\x01")
        if not values:
            return head
        nodes = {key: self.alloc(0x20) for key in values}
        for key, node in nodes.items():
            for offset in (0, 4, 8):
                self.write32(node + offset, head)
            self.uc.mem_write(node + 0x0D, b"\x00")
            self.write32(node + 0x10, key)

        def build(lo, hi, parent):
            if lo >= hi:
                return head
            mid = (lo + hi) // 2
            node = nodes[values[mid]]
            self.write32(node + 8, parent)
            self.write32(node + 0, build(lo, mid, node))
            self.write32(node + 4, build(mid + 1, hi, node))
            return node

        root = build(0, len(values), head)
        self.write32(head + 0, root)
        self.write32(head + 4, nodes[values[0]])
        self.write32(head + 8, nodes[values[-1]])
        return head

    def _init_seed_map(self, head):
        # Replace the default empty map with an explicit sentinel (currently no
        # active special-seed effects; active effects become state nodes next).
        self.write32(self.game + 0x1BBD8, head)

    def _init_boss_pools(self):
        pools = BossPools(resources_dir() / "bosspools.xml")
        stage_names = {
            1: "basement", 2: "cellar", 3: "burning basement", 4: "caves", 5: "catacombs",
            6: "flooded caves", 7: "depths", 8: "necropolis", 9: "dank depths", 10: "womb",
            11: "utero", 12: "scarred womb", 27: "downpour", 28: "dross", 29: "mines",
            30: "ashpit", 31: "mausoleum", 32: "gehenna", 33: "corpse",
        }
        self.boss_manager = self.game + 0x1AF70
        for rcs in range(37):
            record = self.boss_manager + rcs * 0x3C
            entries = pools.pools.get(stage_names.get(rcs, ""), [])
            address = self.alloc(max(1, len(entries)) * 0x14)
            total = 0.0
            for index, (boss_id, weight) in enumerate(entries):
                entry = address + index * 0x14
                self.write32(entry, boss_id)
                self.uc.mem_write(entry + 4, struct.pack("<f", weight))
                self.uc.mem_write(entry + 8, struct.pack("<f", weight))
                self.write32(entry + 0x0C, -1)
                total += weight
            self.write32(record + 0x18, address)
            self.write32(record + 0x1C, address + len(entries) * 0x14)
            self.write32(record + 0x20, address + len(entries) * 0x14)
            self.uc.mem_write(record + 0x24, struct.pack("<f", total))
            self.write32(record + 0x28, self.options.pool_seeds.get(rcs, boss_pool_seed(self.options.run_seed, rcs)))
            for offset, value in ((0x2C, 2), (0x30, 21), (0x34, 9),
                                  (0x38, pools.double_trouble.get(stage_names.get(rcs, ""), 0))):
                self.write32(record + offset, value)
        seen = self.alloc(0x40)
        temporary = self.alloc(0x40)
        for boss_id in self.options.seen_bosses:
            self.write32(seen + (boss_id // 32) * 4, self.read32(seen + (boss_id // 32) * 4) | (1 << (boss_id % 32)))
        for boss_id in self.options.temporary_bosses:
            self.write32(temporary + (boss_id // 32) * 4, self.read32(temporary + (boss_id // 32) * 4) | (1 << (boss_id % 32)))
        self.write32(self.boss_manager + 0x8AC, seen)
        self.write32(self.boss_manager + 0x8BC, temporary)
        self.write32(self.boss_manager + 0x8B8, 128)

    def _init_player_state(self):
        options = self.options
        players = options.players or [{
            "character_id": options.character_id, "items": options.items,
            "trinkets": options.trinkets, "golden_trinket_counts": {key: 1 for key in options.golden_trinkets},
            "active_item_id": options.active_item_id, "max_hearts": options.max_hearts,
            "red_hearts": options.red_hearts, "black_hearts": options.black_hearts,
            "soul_hearts": options.soul_hearts, "coins": options.coins,
            "keys": options.keys, "bombs": options.bombs,
        }]
        self.player_options = players
        self.write32(self.game + 0x26AD0, options.local_coop_players)
        manager = self.read32(0xC9B194)
        # 0x0070d970 reads the 0xa4-byte challenge records. Keep these
        # separate from the actual player collection at Game+0x1baa8.
        challenge_catalog = load_catalog()["challenges"]
        challenge_records = self.alloc(0xA4 * 46)
        for ident in range(46):
            data = challenge_catalog.get(str(ident), {})
            record = challenge_records + ident * 0xA4
            # 0x00740d94 keeps record+0x18 as the room-type filter map.
            # Required challenge achievements are a different vector at +0x98.
            self.write32(record + 0x18, self._empty_map(data.get("room_filter", [])))
            self.uc.mem_write(record + 0x74, bytes([data.get("alt_path", False)]))
            self.write32(record + 0x80, data.get("player_type", 0))
            self.write32(record + 0x84, data.get("get_curse", 0))
            self.write32(record + 0x88, data.get("curse_filter", 0))
            required_achievements = data.get("required_achievements", [])
            if required_achievements:
                values = self.alloc(len(required_achievements) * 4)
                for index, achievement in enumerate(required_achievements):
                    self.write32(values + index * 4, achievement)
                self.write32(record + 0x98, values)
                self.write32(record + 0x9C, values + len(required_achievements) * 4)
        # 0x0070d970 reads 0xa4-byte manager records, not the entity-pointer
        # vector at Game+0x1baa8. Keep these two different player collections separate.
        manager_players = self.alloc(0xA4 * len(players))
        for index, state in enumerate(players):
            record = manager_players + index * 0xA4
            self.write32(record + 0x18, self._empty_map())
            self.write32(record + 0x80, state["character_id"])
            self.write32(record + 0x84, state.get("get_curse", 0))
            self.write32(record + 0x88, state.get("curse_filter", 0))
        self.player = self.game + 0x26AE0 if options.local_coop_players else manager_players
        self.write32(self.player + 0x18, self._empty_map())
        self.write32(self.player + 0x80, players[0]["character_id"])
        self.fake_players = []
        self.player_pointers = {}
        vector = self.alloc(4 * len(players))
        for index, state in enumerate(players):
            pointer = self.alloc(0x4000)
            self.fake_players.append(pointer)
            self.player_pointers[pointer] = state
            self.write32(pointer + 0x18, self._empty_map())
            self.write32(pointer + 0x80, state["character_id"])
            self.write32(vector + index * 4, pointer)
            for offset, key in ((0x1340, "max_hearts"), (0x1344, "red_hearts"),
                                (0x1348, "soul_hearts"), (0x134C, "black_hearts"),
                                (0x135C, "keys"), (0x1364, "bombs"),
                                (0x1368, "coins"), (0x13C4, "active_item_id")):
                self.write32(pointer + offset, state.get(key, 0))
        self.fake_player = self.fake_players[0]
        self.player_pointers[self.player] = players[0]
        self.write32(self.game + 0x1BAA8, vector)
        self.write32(self.game + 0x1BAAC, vector + 4 * len(players))
        self.write32(manager + 0x2A934, challenge_records)
        self.write32(manager + 0x2A938, challenge_records + 0xA4 * 46)
        # PersistentGameData+0x4c is a byte-per-achievement array. Populate the
        # actual unlock state used by boss and room filters, not only derived gates.
        for achievement in range(1, 638):
            if options.all_achievements or achievement in options.achievements:
                self.uc.mem_write(manager + 0x4C + achievement, b"\x01")
        for index in range(4):
            value = (options.shop_upgrade_mask >> index) & 1
            self.uc.mem_write(manager + 0xE3 + index, bytes([value]))
        self.write32(self.game + 0x26E68, options.mode)
        self.write32(self.game + 0x26560, options.game_curses)
        self.write32(self.game + 0x26594, options.challenge_id)
        self.write32(self.game + 0x2655C, options.game_flags)
        # Mini-boss history shares the 64-bit Game state bitmap. Merge both
        # halves so quest/path and unrelated high-state bits remain intact.
        self.write32(self.game + 0x26558, self.read32(self.game + 0x26558)
                     | (options.miniboss_history & 0xFFFFFFFF)
                     | (0x100 if options.book_picked_up else 0))
        self.write32(self.game + 0x2655C, self.read32(self.game + 0x2655C)
                     | ((options.miniboss_history >> 32) & 0xFFFFFFFF))
        self.uc.mem_write(manager + 0x50, bytes([options.curse_gate_50]))
        self.uc.mem_write(manager + 0x6D, bytes([options.curse_gate_6d]))
        self.write32(manager + 0x2FC, options.curse_gate_2fc)
        self.write32(self.game + 0x26ADC, options.curse_roll_block)
        self.write32(manager + 0x08, options.persistent_mode)
        for offset, value in ((0x51, options.boss_gate_51), (0x6E, options.boss_gate_6e),
                              (0x8E, options.boss_gate_8e)):
            self.uc.mem_write(manager + offset, bytes([value]))
        self.uc.mem_write(self.game + 0x26599, bytes([options.unlock_overrides_blocked]))
        self.uc.mem_write(manager + 0x1E2, bytes([options.planetarium_unlocked]))
        # 0x00743fdd: PersistentGameData+0x4c + achievement 635 = +0x2c7.
        # Explicit partial-unlock fixtures must not inherit all_achievements.
        self.uc.mem_write(manager + 0x2C7, bytes([options.strange_door_unlocked]))
        # 0x007441e3: achievement 390 unlocks the variable Grave Room pool.
        self.uc.mem_write(manager + 0x1D2, bytes([options.forgotten_unlocked]))
        self.write32(self.game + 0x2657C, options.treasure_rooms_skipped)
        self.write32(self.game + 0x26568, options.treasure_rooms_visited)
        self.write32(self.game + 0x2656C, int(options.planetarium_history_blocked))
        self.write32(self.game + 0x26C14, options.victory_laps)
        self.write32(self.game + 0x00, options.stage)
        self.write32(self.game + 0x04, options.stage_type)
        if options.challenge_id:
            for room_type in challenge_catalog.get(str(options.challenge_id), {}).get("room_filter", []):
                self.call(0x6F67D0, self.game, [room_type])

    def _player(self, pointer):
        return self.player_pointers.get(pointer, self.player_options[0])

    @staticmethod
    def _collectible_count(state, ident):
        return (state.get("items", {}).get(ident, 0)
                + state.get("innate_items", {}).get(ident, 0))

    @staticmethod
    def _has_golden_trinket(state, ident):
        # 0x007799e8..0x00779a1f: held golden bit OR acquisition-history gold.
        # The swallowed vector at +0x1fe0 has no golden flag and is not consulted.
        second_slot = (FloorRuntime._collectible_count(state, 139) > 0
                       or FloorRuntime._collectible_count(state, 458) > 0)
        if state.get("trinket_slots"):
            slots = state["trinket_slots"][:2 if second_slot else 1]
            held_golden = any((slot & 0x7FFF) == ident and slot & 0x8000 for slot in slots)
        else:
            held = min(state.get("trinkets", {}).get(ident, 0), 2 if second_slot else 1)
            held_golden = min(state.get("held_golden_trinket_counts", state.get("golden_trinket_counts", {})).get(ident, 0), held) > 0
        return (held_golden or state.get("golden_trinket_counts", {}).get(ident, 0) > 0
                or state.get("golden_trinket_history", {}).get(ident, 0) > 0)

    @staticmethod
    def _trinket_count(state, ident):
        # 0x007d44b8..0x007d45ec: held, history, swallowed and Mom's Box are
        # separate terms. Per-trinket cross-effects outside this general path
        # are not silently extrapolated to all 188 catalog records.
        second_slot = (FloorRuntime._collectible_count(state, 139) > 0
                       or FloorRuntime._collectible_count(state, 458) > 0)
        if state.get("trinket_slots"):
            slots = state["trinket_slots"][:2 if second_slot else 1]
            held = sum((slot & 0x7FFF) == ident for slot in slots)
            golden = sum((slot & 0x7FFF) == ident and bool(slot & 0x8000) for slot in slots)
        else:
            held = min(state.get("trinkets", {}).get(ident, 0), 2 if second_slot else 1)
            golden = min(state.get("held_golden_trinket_counts", state.get("golden_trinket_counts", {})).get(ident, 0), held)
        history = state.get("trinket_history", {}).get(ident, 0)
        history_golden = state.get("golden_trinket_history", {}).get(ident, 0)
        swallowed = state.get("swallowed_trinkets", {}).get(ident, 0)
        result = held + golden + history + 2 * history_golden + swallowed
        if result > 0 and FloorRuntime._collectible_count(state, 439) > 0:
            result += 1
        return result

    def _init_level(self):
        seed = stage_seed(self.options.run_seed, self.options.stage, self.options.stage_type)
        for index, value in enumerate(stage_seeds(self.options.run_seed)):
            self.write32(self.game + 0x1BB84 + 0x18 + index * 4, value)
        preamble = XorShift(seed, (5, 9, 7))
        preamble.next()
        preamble.next()
        self.write32(self.level + 0x00, self.options.stage)
        self.write32(self.level + 0x04, self.options.stage_type)
        self.write32(self.level + 0x0C, self.options.level_curses)
        # 0x0074c781..0x0074c79d: challenge-room subtype flag.
        self.uc.mem_write(self.level + 0x08, bytes([self.options.stage in (2, 4, 6, 8)]))
        self.write32(self.level + 0x182D4, preamble.seed)
        self.write32(self.level + 0x182E4, seed)
        # Level::Init sets the entrance at grid 84 (x=6,y=6) before layout
        # generation. Ordinary-room population relies on this to select the
        # fixed spawn config instead of treating the entrance as a random room.
        for offset, value in ((0x182D8, 5), (0x182DC, 9), (0x182E0, 7),
                              (0x182E8, 5), (0x182EC, 15), (0x182F0, 17),
                              (0x182CC, 0), (0x182D0, 84), (0x18328, 84), (0x1830C, 0)):
            self.write32(self.level + offset, value)
        # Empty entity-grid storage allocated by Level's constructor. Generation
        # does not instantiate entities here, but 0x007400c0 still walks it.
        self.write32(self.level + 0x17A8C, self.alloc(0x3800))
        # The native reset loop visits 0x20f descriptors (507 grid slots plus
        # twenty auxiliary descriptors), not merely the 507 visible grid slots.
        for index in range(527):
            sentinel = self.alloc(0x14)
            for offset in (0, 4, 8):
                self.write32(sentinel + offset, sentinel)
            self.uc.mem_write(sentinel + 0x0C, struct.pack("<H", 0x0101))
            self.write32(self.level + 0x14 + index * 0xB8 + 0x80, sentinel)

    def snapshot_topology(self, pointer):
        begin, end = self.read32(pointer + 0x364), self.read32(pointer + 0x368)
        dead_begin, dead_end = self.read32(pointer + 0x370), self.read32(pointer + 0x374)
        dead = {self.read32(item) for item in range(dead_begin, dead_end, 4)}
        rooms = []
        for address in range(begin, end, 0x48):
            fields = struct.unpack("<18i", self.uc.mem_read(address, 0x48))
            index = (address - begin) // 0x48
            rooms.append({"index": index, "x": fields[2], "y": fields[3],
                          "grid_index": fields[3] * 13 + fields[2], "shape": fields[6],
                          "direction": fields[8], "parent_x": fields[10], "parent_y": fields[11],
                          "required_doors": fields[7],
                          "dead_end": index in dead, "distance": fields[16], "invisible": bool(fields[17])})
        return {"rng_after": self.read32(pointer), "rooms": rooms,
                "dead_ends": [room["index"] for room in rooms if room["dead_end"]]}

    def map_values(self, head):
        values = []
        node = self.read32(head + 4)
        for _ in range(1000):
            if node == head or not node or self.uc.mem_read(node + 0x0D, 1)[0]:
                break
            values.append(self.read32(node + 0x10))
            node = self.read32(node + 4)
        return values

    def _watch_required_doors(self, pointer):
        # Adding secret/ultra-secret rooms can reallocate and move the vector.
        # Resolve its current extent on every write instead of watching stale addresses.
        self.active_topology = pointer
        if getattr(self, "required_watch_installed", False):
            return
        self.required_watch_installed = True
        def write(uc, access, target, size, value, _user):
            active = self.active_topology
            begin, end = self.read32(active + 0x364), self.read32(active + 0x368)
            if not begin <= target < end or not 0x1C <= (target - begin) % 0x48 <= 0x1F:
                return
            room = target - (target - begin) % 0x48
            self.events.append({"sequence": self.call_sequence, "phase": "probe",
                                "name": "WriteRequiredDoors", "site": self.uc.reg_read(UC_X86_REG_EIP),
                                "room_index": (room - begin) // 0x48,
                                "x": self.read32(room + 8), "y": self.read32(room + 0x0C),
                                "before": self.read32(target), "after": value, "size": size})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_MEM_WRITE, write)

    def _watch_blocked_cells(self, pointer):
        self.active_topology = pointer
        if getattr(self, "blocked_watch_installed", False):
            return
        self.blocked_watch_installed = True
        def write(uc, access, target, size, value, _user):
            active = self.active_topology
            if not active + 0x2B8 <= target < active + 0x2B8 + 169:
                return
            grid = target - active - 0x2B8
            self.events.append({"sequence": self.call_sequence, "phase": "probe",
                                "name": "WriteBlockedCell", "site": self.uc.reg_read(UC_X86_REG_EIP),
                                "grid": grid, "before": self.uc.mem_read(target, 1)[0],
                                "after": value & 0xFF})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_MEM_WRITE, write)

    def _init_trace(self):
        if not self.detailed:
            return
        for address, name in TRACE_NAMES.items():
            def enter(uc, site, _size, _user, address=address, name=name):
                esp = self.uc.reg_read(UC_X86_REG_ESP)
                args = [self.read32(esp + offset) for offset in range(4, 52, 4)]
                frame = {"sequence": self.call_sequence, "phase": "enter", "name": name,
                         "address": address, "site": site, "ecx": self.uc.reg_read(UC_X86_REG_ECX),
                         "return_address": self.read32(esp), "esp": esp, "args": args}
                if name == "InitTopologyRng":
                    watched = getattr(self, "topology_rng_watches", set())
                    if frame["ecx"] not in watched:
                        self._watch_rng(frame["ecx"], "topology")
                        watched.add(frame["ecx"])
                        self.topology_rng_watches = watched
                if name == "SelectBoss":
                    frame["seen_bosses"] = [self.read32(self.read32(frame["ecx"] + 0x8AC) + offset)
                                             for offset in (0, 4, 8, 12)]
                    frame["temporary_bosses"] = [self.read32(self.read32(frame["ecx"] + 0x8BC) + offset)
                                                  for offset in (0, 4, 8, 12)]
                    rcs = room_config_stage(self.options.stage, self.options.stage_type)
                    record = frame["ecx"] + rcs * 0x3C
                    begin, end = self.read32(record + 0x18), self.read32(record + 0x1C)
                    frame["room_config_stage"] = rcs
                    frame["double_trouble"] = self.read32(record + 0x38)
                    frame["pool_total"] = struct.unpack("<f", self.uc.mem_read(record + 0x24, 4))[0]
                    frame["pool_entries"] = [[self.read32(pointer),
                                               struct.unpack("<f", self.uc.mem_read(pointer + 8, 4))[0]]
                                              for pointer in range(begin, end, 0x14)]
                if name == "SelectRoomConfig":
                    # 0x008358b0 reads only the first dword of this mask.
                    # For ordinary rooms it points directly to topology+0x1c.
                    frame["required_doors"] = self.read32(args[9])
                    frame["subtype"] = struct.unpack("<i", struct.pack("<I", args[10]))[0]
                if name == "TryResizeRoom":
                    room = args[0]
                    begin = self.read32(frame["ecx"] + 0x364)
                    frame.update(room_index=(room - begin) // 0x48,
                                 x=self.read32(room + 8), y=self.read32(room + 0x0C),
                                 shape=self.read32(room + 0x18), required_doors=self.read32(room + 0x1C),
                                 direction=self.read32(room + 0x20), parent_x=self.read32(room + 0x28),
                                 parent_y=self.read32(room + 0x2C), target_shape=args[1])
                if name == "PlaceSpecialRooms":
                    frame["blocked_cells"] = [index for index in range(169)
                                               if self.uc.mem_read(args[0] + 0x2B8 + index, 1)[0]]
                    self._watch_required_doors(args[0])
                    self._watch_blocked_cells(args[0])
                if name == "UpdateRoomState":
                    room = args[0]
                    begin = self.read32(frame["ecx"] + 0x364)
                    frame["room_index"] = (room - begin) // 0x48
                    frame["x"], frame["y"] = struct.unpack("<ii", self.uc.mem_read(room + 8, 8))
                    frame["shape"] = self.read32(room + 0x18)
                    frame["required_before"] = self.read32(room + 0x1C)
                if name == "BuildSecretBlacklist":
                    frame["room_count"] = self.read32(frame["ecx"] + 0x182CC)
                if name in ("PlaceSecret", "PlaceUltraSecret"):
                    frame["topology_seed"] = self.read32(frame["ecx"])
                if name == "PlaceSecret":
                    frame["blacklist"] = self.map_values(args[0])
                    if not frame["blacklist"]:
                        frame["blacklist_header"] = [self.read32(args[0] + offset) for offset in (0, 4, 8, 0x0C)]
                self.call_sequence += 1
                self.events.append(frame)
                self.pending_returns.setdefault(self.read32(esp), []).append(frame)
            self.uc.hook_add(UC_HOOK_CODE, enter, begin=address, end=address)
        def topology_candidates(uc, address, _size, _user):
            ebp = uc.reg_read(UC_X86_REG_EBP)
            topology = uc.reg_read(UC_X86_REG_EDI)
            begin, end = self.read32(ebp - 0x30), self.read32(ebp - 0x2C)
            # The native grow loop divides this vector by 0x48, not by the
            # embedded candidate prefix's size (see 0x009c7f7e..0x009c7f8d).
            candidates = [list(struct.unpack("<18i", self.uc.mem_read(pointer, 72)))
                          for pointer in range(begin, end, 72)]
            self.events.append({"sequence": self.call_sequence, "phase": "probe",
                                "name": "TopologyCandidates", "shape_mask": self.read32(topology + 0x10),
                                "flags": list(self.uc.mem_read(topology + 0x390, 3)),
                                "rng": self.read32(topology), "candidates": candidates})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, topology_candidates, begin=0x9C7F57, end=0x9C7F57)
        def shape_eligibility(uc, address, _size, _user):
            ebp = uc.reg_read(UC_X86_REG_EBP)
            topology = uc.reg_read(UC_X86_REG_EDI)
            self.events.append({"sequence": self.call_sequence, "phase": "probe",
                                "name": "ShapeEligibility", "slot": self.read32(ebp - 0x148),
                                "shape": uc.reg_read(UC_X86_REG_ESI),
                                "enabled": self.uc.mem_read(ebp - 0x131, 1)[0],
                                "mask": self.read32(topology + 0x10), "rng": self.read32(topology)})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, shape_eligibility, begin=0x9C8B0B, end=0x9C8B0B)
        def candidate_weight(uc, address, _size, _user):
            ebp = self.uc.reg_read(UC_X86_REG_EBP)
            grid = self.read32(ebp - 0xB0)
            self.secret_candidates.append({"grid": grid, "x": grid % 13, "y": grid // 13,
                                           "weight": self.uc.reg_read(UC_X86_REG_EDX),
                                           "neighbors": self.read32(ebp - 0x94)})
        self.uc.hook_add(UC_HOOK_CODE, candidate_weight, begin=0x9C5C8B, end=0x9C5C8B)
        def ultra_candidate(uc, address, _size, _user):
            ebp = self.uc.reg_read(UC_X86_REG_EBP)
            self.events.append({"sequence": self.call_sequence, "phase": "probe", "name": "UltraCandidate",
                                "grid": self.read32(ebp - 0xC0), "weight": self.uc.reg_read(UC_X86_REG_ECX),
                                "neighbors": self.read32(ebp - 0xD8), "base_weight": self.read32(ebp - 0xEC)})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, ultra_candidate, begin=0x9C62D0, end=0x9C62D0)
        def ultra_roll(uc, address, _size, _user):
            ebp = self.uc.reg_read(UC_X86_REG_EBP)
            self.events.append({"sequence": self.call_sequence, "phase": "probe", "name": "UltraCandidateRoll",
                                "grid": self.read32(ebp - 0xC0), "base_weight": self.uc.reg_read(UC_X86_REG_ESI)})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, ultra_roll, begin=0x9C60E3, end=0x9C60E3)
        def ultra_blacklist(uc, address, _size, _user):
            descriptor = self.uc.reg_read(UC_X86_REG_EDI)
            config = self.read32(descriptor)
            self.events.append({"sequence": self.call_sequence, "phase": "probe", "name": "UltraBlacklistInsert",
                                "source_grid": self.read32(descriptor - 0x10),
                                "source_type": self.read32(config + 8), "shape": self.read32(config + 0x48),
                                "doors": self.read32(config + 0x38),
                                "slot": self.uc.reg_read(UC_X86_REG_ESI),
                                "grid": self.read32(self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4))})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, ultra_blacklist, begin=0x74445F, end=0x74445F)
        def blacklist_slot(uc, address, _size, _user):
            # This call inserts a key only when the native exclusion condition
            # succeeds, so no pointer-type guessing is needed here.
            self.blacklist_slots.append({"slot": self.uc.reg_read(UC_X86_REG_ESI),
                                         "grid": self.read32(self.uc.reg_read(UC_X86_REG_EBX))})
        self.uc.hook_add(UC_HOOK_CODE, blacklist_slot, begin=0x74099D, end=0x74099D)
        def ultra_seed(uc, address, _size, _user):
            ebp = self.uc.reg_read(UC_X86_REG_EBP)
            self.events.append({"sequence": self.call_sequence, "phase": "probe",
                                "name": "DeriveUltraSecretSeed", "address": address,
                                "source_seed": self.read32(ebp - 0xF8),
                                "shifts": [self.read32(0xB401E4 + offset) for offset in (0, 4, 8)]})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, ultra_seed, begin=0x7442C1, end=0x7442C1)
        def path_door_branch(uc, address, _size, _user):
            ebp = uc.reg_read(UC_X86_REG_EBP)
            manager = self.read32(0xC9B194)
            self.events.append({"sequence": self.call_sequence, "phase": "probe",
                                "name": "PathDoorBranch", "site": address,
                                "stage": self.read32(self.level), "type": self.read32(self.level + 4),
                                "level_curses": self.read32(self.level + 0x0C),
                                "game_curses": self.read32(self.game + 0x26560),
                                "character_gate": self.uc.mem_read(ebp - 0x409, 1)[0],
                                "achievement635": self.uc.mem_read(manager + 0x2C7, 1)[0]})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, path_door_branch, begin=0x7492C2, end=0x7492C2)
        self.uc.hook_add(UC_HOOK_CODE, path_door_branch, begin=0x7492FB, end=0x7492FB)
        self.uc.hook_add(UC_HOOK_CODE, path_door_branch, begin=0x74932A, end=0x74932A)
        def ordinary_shape_candidates(uc, address, _size, _user):
            # 0x007490eb: the completed native candidate vector, before it is
            # collapsed into the topology shape bitset. Captures actual pointers.
            ebp = uc.reg_read(UC_X86_REG_EBP)
            begin, end = self.read32(ebp - 0x430), self.read32(ebp - 0x42C)
            candidates = []
            for pointer in range(begin, end, 4):
                config = self.read32(pointer)
                room = self.config_addresses.get(config)
                if room:
                    candidates.append({"stage": room.stage, "index": room.index,
                                       "difficulty": room.difficulty, "shape": room.shape})
            self.events.append({"sequence": self.call_sequence, "phase": "probe",
                                "name": "OrdinaryShapeCandidates", "count": len(candidates),
                                "shapes": sorted({room["shape"] for room in candidates}),
                                "candidates": candidates})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, ordinary_shape_candidates, begin=0x7490EB, end=0x7490EB)
        def library_roll(uc, address, _size, _user):
            rng = self.uc.reg_read(UC_X86_REG_ECX)
            self.events.append({"sequence": self.call_sequence, "phase": "probe",
                                "name": "LibrarySubtypeRoll", "address": address,
                                "rng": rng, "before": self.read32(rng),
                                "modulus": self.read32(self.uc.reg_read(UC_X86_REG_ESP))})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, library_roll, begin=0x74290E, end=0x74290E)
        def library_result(uc, address, _size, _user):
            if self.events and self.events[-1]["name"] == "LibrarySubtypeRoll":
                self.events[-1]["result"] = self.uc.reg_read(UC_X86_REG_EAX)
        self.uc.hook_add(UC_HOOK_CODE, library_result, begin=0x742913, end=0x742913)
        def planetarium_roll(uc, address, _size, _user):
            ebp = self.uc.reg_read(UC_X86_REG_EBP)
            chance = struct.unpack("<f", self.uc.mem_read(ebp - 0xEC, 4))[0]
            raw = self.uc.reg_read(UC_X86_REG_XMM1) & 0xFFFFFFFF
            roll = struct.unpack("<f", struct.pack("<I", raw))[0]
            self.events.append({"sequence": self.call_sequence, "phase": "probe",
                                "name": "PlanetariumRoll", "address": address,
                                "chance": chance, "roll": roll})
            self.call_sequence += 1
        self.uc.hook_add(UC_HOOK_CODE, planetarium_roll, begin=0x742445, end=0x742445)
        def instruction(uc, address, _size, _user):
            self.recent_addresses.append(address)
            if len(self.recent_addresses) > 160:
                del self.recent_addresses[0]
            frames = self.pending_returns.get(address)
            if frames:
                esp = self.uc.reg_read(UC_X86_REG_ESP)
                eligible = [frame for frame in frames if frame["esp"] < esp]
                if eligible:
                    frame = eligible[-1]
                    frames.remove(frame)
                    result = self.uc.reg_read(UC_X86_REG_EAX)
                    returned = {"sequence": self.call_sequence, "phase": "return",
                                "name": frame["name"], "address": address, "result": result,
                                "parent_sequence": frame["sequence"]}
                    self.call_sequence += 1
                    if frame["name"] in ("SelectRoomConfig", "SelectRoomConfigFallback") and result in self.config_addresses:
                        room = self.config_addresses[result]
                        returned["room"] = {"stage": room.stage, "index": room.index,
                                            "type": room.type, "variant": room.variant, "subtype": room.subtype}
                    if frame["name"] in ("GenerateTopology", "PlaceSpecialRooms"):
                        returned["topology"] = self.snapshot_topology(frame["ecx"] if frame["name"] == "GenerateTopology" else frame["args"][0])
                    if frame["name"] in ("PlaceSecret", "PlaceUltraSecret"):
                        returned["rng_after"] = self.read32(frame["ecx"])
                    if frame["name"] == "TryResizeRoom":
                        returned.update({key: frame[key] for key in
                                         ("room_index", "x", "y", "shape", "direction", "required_doors", "target_shape")})
                    if frame["name"] == "UpdateRoomState":
                        returned.update(room_index=frame["room_index"], x=frame["x"], y=frame["y"],
                                        required_before=frame["required_before"],
                                        required_after=self.read32(frame["args"][0] + 0x1C),
                                        shape=self.read32(frame["args"][0] + 0x18))
                    if frame["name"] == "WriteLayoutRoom":
                        candidate, config = frame["args"][:2]
                        room = self.config_addresses.get(config)
                        x, y = struct.unpack("<ii", self.uc.mem_read(candidate + 8, 8))
                        returned["room"] = {"x": x, "y": y, "grid_index": y * 13 + x,
                                            "config": None if room is None else {
                                                "stage": room.stage, "index": room.index,
                                                "type": room.type, "variant": room.variant,
                                                "subtype": room.subtype}}
                    self.events.append(returned)
        self.uc.hook_add(UC_HOOK_CODE, instruction)

    def _init_attempt_trace(self):
        """Record complete attempts and generation calls without per-instruction diagnostics."""
        targets = ((0x009C5420, "GenerateTopology"), (0x00740CF0, "PlaceSpecialRooms"),
                   (0x00749890, "PlaceSpecialRooms"), (0x004235D0, "SelectBoss"),
                   (0x00740A00, "SelectBossConfig"), (0x00835240, "SelectRoomConfig"),
                   (0x00835840, "SelectRoomConfigFallback"), (0x009C59D0, "TakeSpecialDeadEnd"),
                   (0x009C68E0, "TakeBossDeadEnd"), (0x00740430, "WriteLayoutRoom"),
                   (0x00423FF0, "CheckBitset"))
        for address, name in targets:
            def enter(uc, site, _size, _user, name=name):
                esp = self.uc.reg_read(UC_X86_REG_ESP)
                args = [self.read32(esp + offset) for offset in range(4, 52, 4)]
                frame = {"sequence": self.call_sequence, "phase": "enter", "name": name,
                         "address": site, "ecx": self.uc.reg_read(UC_X86_REG_ECX),
                         "esp": esp, "args": args}
                if name == "SelectRoomConfig":
                    frame["required_doors"] = self.read32(args[9])
                    frame["subtype"] = struct.unpack("<i", struct.pack("<I", args[10]))[0]
                if name == "CheckBitset":
                    frame["bitset"] = [self.read32(frame["ecx"]), self.read32(frame["ecx"] + 4)]
                self.call_sequence += 1
                self.events.append(frame)
                self.pending_returns.setdefault(self.read32(esp), []).append(frame)
            self.uc.hook_add(UC_HOOK_CODE, enter, begin=address, end=address)

        def returned(uc, address, _size, _user):
            frames = self.pending_returns.get(address)
            if not frames:
                return
            esp = self.uc.reg_read(UC_X86_REG_ESP)
            eligible = [frame for frame in frames if frame["esp"] < esp]
            if not eligible:
                return
            frame = eligible[-1]
            frames.remove(frame)
            name = frame["name"]
            result = self.uc.reg_read(UC_X86_REG_EAX)
            event = {"sequence": self.call_sequence, "phase": "return", "name": name,
                     "address": address, "result": result, "parent_sequence": frame["sequence"]}
            if name in ("GenerateTopology", "PlaceSpecialRooms"):
                event["topology"] = self.snapshot_topology(frame["ecx"] if name == "GenerateTopology" else frame["args"][0])
            if name == "PlaceSpecialRooms":
                event["level_rng"] = self.read32(self.level + 0x182D4)
            if name in ("SelectRoomConfig", "SelectRoomConfigFallback") and result in self.config_addresses:
                room = self.config_addresses[result]
                event["room"] = {"stage": room.stage, "index": room.index, "type": room.type,
                                 "variant": room.variant, "subtype": room.subtype}
            if name == "WriteLayoutRoom":
                candidate, config = frame["args"][:2]
                room = self.config_addresses.get(config)
                x, y = struct.unpack("<ii", self.uc.mem_read(candidate + 8, 8))
                event["room"] = {"x": x, "y": y, "grid_index": y * 13 + x,
                                 "config": None if room is None else {"stage": room.stage, "index": room.index,
                                     "type": room.type, "variant": room.variant, "subtype": room.subtype}}
            self.call_sequence += 1
            self.events.append(event)
        self.uc.hook_add(UC_HOOK_CODE, returned)

    def _record_substitution(self, name, address, query, result, pop):
        site = self.read32(self.uc.reg_read(UC_X86_REG_ESP))
        self.substitutions.append({"name": name, "address": address, "site": site,
                                   "query": query, "result": result})
        self.ret(result, pop)

    def _init_substitutions(self):
        achievement_base = self.read32(0xC9B194) + 0x4C
        def achievement_read(uc, access, target, size, value, _user):
            ident = target - achievement_base
            if 1 <= ident <= 637:
                self.achievement_queries.append({
                    "query": ident, "site": uc.reg_read(UC_X86_REG_EIP), "size": size,
                    "result": int.from_bytes(uc.mem_read(target, size), "little")})
        self.uc.hook_add(UC_HOOK_MEM_READ, achievement_read,
                         begin=achievement_base + 1, end=achievement_base + 637)

        def any_player_trinket(uc, address, _size, _user):
            ident = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            result = int(any(self._trinket_count(state, ident) > 0 for state in self.player_options))
            self._record_substitution("AnyPlayerHasTrinket", address, ident, result, 4)
        self.any_trinket_hook = self.uc.hook_add(UC_HOOK_CODE, any_player_trinket, begin=0x4501C0, end=0x4501C0)
        def collectible(uc, address, _size, _user):
            ident = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            result = int(self.options.items.get(ident, 0) > 0)
            self._record_substitution("HasCollectible", address, ident, result, 0x0C)
        self.uc.hook_add(UC_HOOK_CODE, collectible, begin=0x9D6060, end=0x9D6060)
        def collectible_direct(uc, address, _size, _user):
            ident = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            result = int(self._collectible_count(self._player(self.uc.reg_read(UC_X86_REG_ECX)), ident) > 0)
            self._record_substitution("PlayerHasCollectible", address, ident, result, 8)
        self.uc.hook_add(UC_HOOK_CODE, collectible_direct, begin=0x778AD0, end=0x778AD0)
        def trinket_direct(uc, address, _size, _user):
            ident = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            result = int(self._trinket_count(self._player(self.uc.reg_read(UC_X86_REG_ECX)), ident) > 0)
            self._record_substitution("PlayerHasTrinket", address, ident, result, 8)
        self.trinket_direct_hook = self.uc.hook_add(UC_HOOK_CODE, trinket_direct, begin=0x7798E0, end=0x7798E0)
        def golden_trinket(uc, address, _size, _user):
            ident = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            result = int(self._has_golden_trinket(self._player(self.uc.reg_read(UC_X86_REG_ECX)), ident))
            self._record_substitution("PlayerHasGoldenTrinket", address, ident, result, 4)
        self.golden_trinket_hook = self.uc.hook_add(UC_HOOK_CODE, golden_trinket, begin=0x7799B0, end=0x7799B0)
        def trinket_count_any(uc, address, _size, _user):
            ident = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            result = sum(self._trinket_count(state, ident) for state in self.player_options)
            self._record_substitution("GetAnyTrinketCount", address, ident, result, 4)
        self.uc.hook_add(UC_HOOK_CODE, trinket_count_any, begin=0x9D6A60, end=0x9D6A60)
        def active_item(uc, address, _size, _user):
            ident = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            result = next((pointer for pointer, state in self.player_pointers.items()
                           if state.get("active_item_id") == ident), 0)
            self._record_substitution("PlayerWithActiveItem", address, ident, result, 4)
        self.uc.hook_add(UC_HOOK_CODE, active_item, begin=0x9D6610, end=0x9D6610)
        def trinket_player(uc, address, _size, _user):
            ident = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            result = next((pointer for pointer, state in self.player_pointers.items()
                           if self._trinket_count(state, ident) > 0), 0)
            self._record_substitution("PlayerWithTrinket", address, ident, result, 4)
        self.uc.hook_add(UC_HOOK_CODE, trinket_player, begin=0x9D6690, end=0x9D6690)
        def trinket_count(uc, address, _size, _user):
            ident = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            result = self._trinket_count(self._player(self.uc.reg_read(UC_X86_REG_ECX)), ident)
            self._record_substitution("GetTrinketCount", address, ident, result, 4)
        self.trinket_count_hook = self.uc.hook_add(UC_HOOK_CODE, trinket_count, begin=0x7D42C0, end=0x7D42C0)
        def pickups(uc, address, _size, _user):
            self._record_substitution("PopulateRoomPickups", address,
                                      "entity/pickup placement outside map topology", 0, 0)
        self.uc.hook_add(UC_HOOK_CODE, pickups, begin=0x74DA50, end=0x74DA50)
        def mod_curses(uc, address, _size, _user):
            # No mod manager exists in this research runtime. Preserve the input
            # mask instead of dereferencing the absent external manager.
            mask = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            self._record_substitution("ModManagerGetCurses", address,
                                      "no mod manager; preserve mask", mask, 4)
        self.uc.hook_add(UC_HOOK_CODE, mod_curses, begin=0x86E400, end=0x86E400)
        def reset_failed_floor(uc, address, _size, _user):
            # No entity instances exist in this topology-only runtime. Discard
            # only generated descriptors; stage state and both RNGs are untouched.
            self.write32(self.level + 0x182CC, 0)
            self.uc.mem_write(self.level + 0x17ADC, b"\xff" * (0x1FB * 4))
            self._record_substitution("ResetGeneratedRoomDescriptors", address,
                                      "failed-layout cleanup; no entity instances", 0, 4)
        self.reset_hook = None if self.options.native_descriptor_cleanup else self.uc.hook_add(
            UC_HOOK_CODE, reset_failed_floor, begin=0x73FFD0, end=0x73FFD0)
        def register_onexit(uc, address, _size, _user):
            # PE import: _register_onexit_function. Generation has already
            # completed by real process teardown; registration has no map effect.
            self._record_substitution("RegisterOnExitFunction", address,
                                      "C runtime teardown registration", 0, 0)
        self.uc.hook_add(UC_HOOK_CODE, register_onexit, begin=0xB1151D, end=0xB1151D)

    def _prepare_quest_history(self):
        """Build the previous-floor boss/treasure records used by 0x0074a920.

        A fresh harness has no earlier Level::Init history. Generate the ordinary
        predecessor once, snapshot its native descriptors with the game's own
        routine, then restore all generation state before the quest-floor call.
        """
        options = self.options
        index = min(13, options.stage + (1 if options.stage_type in (4, 5) else 0))
        level_state = [self.read32(self.level + 0x182D4 + offset) for offset in (0, 4, 8, 0x0C)]
        boss_state = [self.read32(self.boss_manager + rcs * 0x3C + 0x28) for rcs in range(37)]
        seen = bytes(self.uc.mem_read(self.boss_manager + 0x8AC, 0x40))
        temporary = bytes(self.uc.mem_read(self.boss_manager + 0x8BC, 0x40))
        weights = {pointer: bytes(self.uc.mem_read(pointer + 0x34, 4)) for pointer in self.config_addresses}
        self.write32(self.game + 0x2655C, options.game_flags & ~0x10000)
        self.call(0x7487D0, self.level, [self.layout_rng])
        # Construct the 0x320-byte history record before invoking the game's
        # own deep-copy routine; its room links are not trivially copyable POD.
        history = self.level + 0x67B5C + index * 0x320
        self.call(0x6F6800, history, [])
        self.write32(0xC9A5F8, self.level)
        self.call(0x70F000, self.level, [index])
        self.uc.mem_write(self.game + 0x67B5C + index * 0x320,
                          bytes(self.uc.mem_read(history, 0x320)))
        self.write32(0xC9A5F8, self.game)
        self.write32(self.game + 0x2655C, options.game_flags)
        for offset, value in zip((0, 4, 8, 0x0C), level_state):
            self.write32(self.level + 0x182D4 + offset, value)
            self.write32(self.layout_rng + offset, value)
        for rcs, value in enumerate(boss_state):
            self.write32(self.boss_manager + rcs * 0x3C + 0x28, value)
        self.uc.mem_write(self.boss_manager + 0x8AC, seen)
        self.uc.mem_write(self.boss_manager + 0x8BC, temporary)
        for pointer, value in weights.items():
            self.uc.mem_write(pointer + 0x34, value)
        self.write32(self.level + 0x182CC, 0)
        self.events.append({"sequence": self.call_sequence, "phase": "boundary",
                            "name": "QuestHistoryInitialized", "history_index": index,
                            "address": 0x70F000})
        self.call_sequence += 1

    def generate(self):
        try:
            # Bounded generation and real 527-descriptor cleanup can exceed the
            # small single-function test budget on valid retry-heavy seeds.
            # The limit is an explicit constructor argument; bounded diagnostics
            # are never silently replaced by the production-sized budget.
            # 0x0074c96a copies the Level RNG into a stack-local object and
            # 0x0074ceb2 passes that independent copy. Consuming its hard-mode
            # parity roll must not advance the actual Level RNG.
            self.layout_rng = self.alloc(0x10)
            self._watch_rng(self.layout_rng, "layout_copy")
            for offset in (0, 4, 8, 0x0C):
                self.write32(self.layout_rng + offset, self.read32(self.level + 0x182D4 + offset))
            options = self.options
            if options.curse_mode == "auto" and options.mode < 2 and options.stage not in (9, 13) and options.challenge_id != 44:
                # Execute only through the original curse filters, before the
                # ordinary generator. This verifies the derivation without a second floor.
                self.call(0x74C3F0, self.level, [0], stop_at=0x74CBBB)
                for offset in (0, 4, 8, 0x0C):
                    self.write32(self.layout_rng + offset, self.read32(self.level + 0x182D4 + offset))
                self.substitutions.append({"name": "NativeCurseInitBoundary", "address": 0x74CBBB,
                                           "query": "original Level::Init through curse filters", "result": self.read32(self.level + 0x0C)})
                if options.game_flags & 0x10000 and options.stage <= 6:
                    self._prepare_quest_history()
                    entry, args = 0x74A920, []
                else:
                    entry, args = 0x7487D0, [self.layout_rng]
            elif options.mode in (2, 3):
                entry, args = 0x74B010, []  # Greed / Greedier
            elif options.challenge_id == 44:
                entry, args = 0x758890, []
            elif options.stage == 13:
                entry, args = 0x755E60, []  # Home
            elif options.stage == 9:
                entry, args = 0x7523E0, []  # Blue Womb
            elif options.game_flags & 0x10000 and options.stage <= 6:
                self._prepare_quest_history()
                entry, args = 0x74A920, []  # alternate quest floor has no RNG argument
            else:
                entry, args = 0x7487D0, [self.layout_rng]
            self.generator_entry = entry
            self.call(entry, self.level, args)
        except Exception as error:
            eip = self.uc.reg_read(UC_X86_REG_EIP)
            registers = {name: self.uc.reg_read(register) for name, register in
                         (("eax", UC_X86_REG_EAX), ("ebx", UC_X86_REG_EBX), ("ecx", UC_X86_REG_ECX),
                          ("edx", UC_X86_REG_EDX), ("esi", UC_X86_REG_ESI), ("edi", UC_X86_REG_EDI),
                          ("ebp", UC_X86_REG_EBP), ("esp", UC_X86_REG_ESP))}
            ebp = registers["ebp"]
            failure = {"error": str(error), "eip": eip, "instruction_bytes": self.instructions,
                       "registers": registers, "frame": [self.read32(ebp + offset) for offset in range(0, 56, 4)],
                       "room_count_so_far": self.read32(self.level + 0x182CC),
                       "recent_addresses": self.recent_addresses,
                       "event_count": len(self.events), "events": self.events,
                       "substitutions": self.substitutions}
            (ROOT / "results" / "native_floor_failure.json").write_text(json.dumps(failure, indent=2), encoding="utf-8")
            raise RuntimeError(f"native generation stopped at 0x{eip:08x}: {error}; "
                               f"last events={self.events[-4:]}") from error
        rooms = []
        count = self.read32(self.level + 0x182CC)
        for index in range(count):
            pointer = self.level + 0x14 + index * 0xB8
            config = self.read32(pointer + 0x10)
            descriptor = self.config_addresses.get(config)
            rooms.append({"index": index, "grid_index": self.read32(pointer),
                          "safe_grid_index": self.read32(pointer + 4),
                          "config": None if descriptor is None else {
                              "stage": descriptor.stage, "index": descriptor.index,
                              "type": descriptor.type, "variant": descriptor.variant,
                              "subtype": descriptor.subtype, "shape": descriptor.shape,
                              "doors": descriptor.doors, "name": descriptor.name},
                          "flags": self.read32(pointer + 0x44)})
        serialized_input = dict(self.options.__dict__)
        for key in ("achievements", "seed_effects", "seen_bosses", "temporary_bosses", "golden_trinkets"):
            serialized_input[key] = sorted(getattr(self.options, key))
        final_topology = next((event["topology"] for event in reversed(self.events)
                               if event["name"] == "PlaceSpecialRooms" and event["phase"] == "return" and event["result"]), None)
        if final_topology is None:
            # Specialized generators can place descriptors without creating the
            # ordinary generator's temporary topology object.
            final_topology = {"rng_after": self.read32(self.level + 0x182D4), "rooms": [
                {"index": room["index"], "x": room["grid_index"] % 13, "y": room["grid_index"] // 13,
                 "grid_index": room["grid_index"], "shape": room["config"]["shape"] if room["config"] else 1,
                 "direction": -1, "parent_x": -1, "parent_y": -1, "distance": 0,
                 "dead_end": False, "invisible": bool(room["config"] and room["config"]["type"] in (7, 8, 29)),
                 "kind": room["config"]["type"] if room["config"] else 1} for room in rooms]}
        raw_shop_mask = sum(self.uc.mem_read(self.read32(0xC9B194) + 0xE3 + index, 1)[0] << index for index in range(4))
        effective_shop_mask = raw_shop_mask | (0xF if self.options.persistent_mode == 2
                                               and (self.options.local_coop_players > 0 or self.options.unlock_overrides_blocked) else 0)
        return {"input": serialized_input, "rooms": rooms, "topology": final_topology, "generator_entry": self.generator_entry,
                "level_curses": self.read32(self.level + 0x0C),
                "shop_upgrade_mask": effective_shop_mask, "raw_shop_upgrade_mask": raw_shop_mask,
                "room_count": count, "level_rng": self.read32(self.level + 0x182D4),
                "current_room_grid": self.read32(self.level + 0x18370),
                "miniboss_history": ((self.read32(self.game + 0x26558)
                                      | (self.read32(self.game + 0x2655C) << 32)) & 0x100007E00),
                "events": self.events, "rng_events": self.rng_events,
                "secret_candidates": self.secret_candidates, "blacklist_slots": self.blacklist_slots,
                "substitutions": self.substitutions, "achievement_queries": self.achievement_queries}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-seed", type=lambda value: int(value, 0), default=1)
    parser.add_argument("--stage", type=int, default=1)
    parser.add_argument("--type", type=int, default=0, dest="stage_type")
    parser.add_argument("--hard", action="store_true")
    parser.add_argument("--all-achievements", action="store_true")
    parser.add_argument("--output", default="results/native_floor_trace.json")
    args = parser.parse_args()
    options = NativeInput(run_seed=args.run_seed, stage=args.stage, stage_type=args.stage_type,
                          mode=int(args.hard), all_achievements=args.all_achievements)
    result = FloorRuntime(options).generate()
    (ROOT / args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"rooms={result['room_count']}, events={len(result['events'])}, substitutions={len(result['substitutions'])}")


if __name__ == "__main__":
    main()
