"""Independently reconstructed ordinary-floor driver from local binary analysis."""
from __future__ import annotations

import copy
from dataclasses import dataclass

try:
    from .boss import BossPools, select_boss_config
    from .room_config import RoomLibrary, F32
    from .seeds import BOSS_POOL_SHIFTS, boss_pool_seed, stage_seed as derive_stage_seed
    from .topology import Candidate, DIRECTIONS, Layout, TopologyGenerator, XorShift
except ImportError:
    from boss import BossPools, select_boss_config
    from room_config import RoomLibrary, F32
    from seeds import BOSS_POOL_SHIFTS, boss_pool_seed, stage_seed as derive_stage_seed
    from topology import Candidate, DIRECTIONS, Layout, TopologyGenerator, XorShift

RT = {
    1: "normal", 2: "shop", 3: "error", 4: "treasure", 5: "boss", 6: "miniboss",
    7: "secret", 8: "super_secret", 9: "arcade", 10: "curse", 11: "challenge",
    12: "library", 13: "sacrifice", 14: "devil", 15: "angel", 16: "dungeon",
    17: "bossrush", 18: "isaacs", 19: "barren", 20: "chest", 21: "dice",
    22: "black_market", 24: "planetarium", 29: "ultra_secret",
}
CURSE = {"DARKNESS": 1, "LABYRINTH": 2, "LOST": 4, "UNKNOWN": 8, "CURSED": 16, "MAZE": 32, "BLIND": 64, "GIANT": 128}
VOID_STAGES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 17)
SIN_SUBTYPES = ((2, 9), (3, 10), (1, 8), (0, 7), (5, 12), (6, 13))
# 0x00742f4b..0x00743520: history bits are not the raw subtype. Sloth and
# Lust use bits 12 and 11 respectively; Ultra Pride uses bit 32.
MINIBOSS_HISTORY_BITS = {0: 12, 1: 11, 2: 9, 3: 10, 5: 13, 6: 14,
                         7: 12, 8: 11, 9: 9, 10: 10, 12: 13, 13: 14, 14: 32}


@dataclass
class FloorOptions:
    stage_seed: int
    stage: int = 1
    stage_type: int = 0
    mode: int = 0
    hard: bool = False
    curse: int = 0
    curse_gate_50: bool = False
    curse_gate_6d: bool = False
    game_flags: int = 0
    keys: int = 0
    coins: int = 5
    full_health: bool = True
    low_health: bool = False
    book_picked_up: bool = False
    devil_visited: bool = False
    voodoo_head: bool = False
    luna: bool = False
    fragmented_card: bool = False
    knife_piece_1: bool = False
    planetarium_unlocked: bool = True
    strange_door_unlocked: bool = False  # PersistentGameData+0x4c + achievement 635
    forgotten_unlocked: bool = False  # PersistentGameData+0x4c + achievement 390
    treasure_rooms_visited: int = 0
    treasure_rooms_skipped: int = 0  # Separate Game+0x2657c state, not 0x755c00's counter.
    planetarium_history_blocked: bool = False
    collectibles: set[int] | None = None
    trinkets: set[int] | None = None
    trinket_counts: dict[int, int] | None = None
    golden_trinkets: set[int] | None = None
    all_achievements: bool = False
    achievements: set[int] | None = None
    boss_seed: int | None = None
    seen_bosses: set[int] | None = None
    temporary_bosses: set[int] | None = None
    miniboss_history: int = 0  # Game+0x26558 64-bit state bitmap, merged not replaced
    pool_seeds: dict[int, int] | None = None
    victory_laps: int = 0
    shop_upgrade_mask: int = 0
    shop_trinket_83: int = 0
    shop_trinket_161: int = 0
    shop_trinket_155: int = 0
    shop_active_33: bool = False
    local_coop_players: int = 0
    persistent_mode: int = 0
    unlock_overrides_blocked: bool = False
    boss_gate_51: bool = False
    boss_gate_6e: bool = False
    boss_gate_8e: bool = False
    matriarch_seed_effect: bool = False
    xl_seed_effect: bool = False
    challenge_id: int = 0
    challenge_player_type: int = 0  # Challenge record +0x80, not an external player override
    daily_challenge_id: int = 0
    room_filter: set[int] | None = None
    # If supplied, derive both independent streams as a fresh run (0x00a03cb0/0x00422600).
    run_seed: int | None = None
    # 0x0074c6cb and 0x0074c757 advance the stage stream before topology sizing.
    apply_level_preamble: bool = True


@dataclass
class FloorResult:
    layout: object
    options: FloorOptions
    target_rooms: int
    min_dead_ends: int
    generator_seed: int
    attempts: int
    final_stage_seed: int
    fail_step: int
    miniboss_history: int = 0


def room_config_stage(stage, stage_type, mode=0):
    # 0x00835aa0: Greed has one floor per chapter and its own stage table.
    if mode in (2, 3):
        if stage in (6, 7):
            return stage + 18
        if stage == 5:
            return 14
        if stage_type == 4:
            return stage * 2 + 25
        if stage_type == 5:
            return stage * 2 + 26
        return stage_type + stage * 3 - 2
    if stage == 13:
        return 35
    if stage > 8:
        if stage == 9:
            return 36 if stage_type == 4 else 13
        if stage == 12:
            return 26
        return stage_type + (stage - 3) * 2
    if stage_type == 4:
        return ((stage - 1) & ~1) + 27
    half = (stage - 1) >> 1
    if stage_type == 5:
        return half * 2 + 28
    return stage_type + 1 + half * 3


def is_alt(stage_type):
    return stage_type in (4, 5)


class FloorGenerator:
    def __init__(self, library: RoomLibrary, boss_pools: BossPools):
        self.library = library
        self.boss_pools = boss_pools
        self.fail_step = 0
        # Game+0x26558 is a 64-bit miniboss history bitmap. It persists
        # across failed topology attempts, just like the native generator.
        self.miniboss_flags = 0

    @staticmethod
    def _unit(rng):
        return F32(F32(rng.next()) * 2.3283061589829401e-10)

    def _select(self, stage, seed, room_type, subtype=-1, shape=13, min_variant=0,
                max_variant=0xFFFFFFFF, min_difficulty=1, max_difficulty=10,
                required_doors=0, reduce_weight=True, shifts=(1, 21, 20), fallback=False, mode=-1,
                fallback_stage=0):
        query = dict(type=room_type, subtype=subtype, shape=shape, min_variant=min_variant,
                     max_variant=max_variant, min_difficulty=min_difficulty, max_difficulty=max_difficulty,
                     required_doors=required_doors)
        config = self.library.select(stage, seed, reduce_weight=reduce_weight, shifts=shifts, mode=mode, **query)
        # 0x00835840 carries both the original and fallback library indices;
        # it does not universally substitute stage zero.
        if config is None and fallback and stage != fallback_stage:
            config = self.library.select(fallback_stage, seed, reduce_weight=reduce_weight,
                                         shifts=shifts, mode=mode, **query)
        return config

    @staticmethod
    def _assign(layout, room, config, seed, why=None):
        room.kind = RT.get(config.type, str(config.type))
        room.doors = config.doors
        room.extra["config"] = config
        room.extra["seed"] = seed & 0xFFFFFFFF
        if why:
            room.extra["why"] = why
        if config.type in (7, 8, 29):
            room.invisible = True

    def generate(self, options: FloorOptions):
        # Game+0x26558 persists across floors; failed attempts within this
        # floor still share mutations, while a new floor starts from input.
        self.miniboss_flags = options.miniboss_history
        # Each floor starts from the original RoomConfig weights; attempts within a floor share mutations.
        for rooms in self.library.stages.values():
            for room in rooms:
                room.weight = room.original_weight
        stage, stage_type = options.stage, options.stage_type
        stage_seed = derive_stage_seed(options.run_seed, stage, stage_type) if options.run_seed is not None else options.stage_seed
        L = XorShift(stage_seed, (5, 9, 7))
        L.stream = "level"
        if options.apply_level_preamble:
            L.next()
            L.next()
        hard_rng = L.clone()
        hard_rng.stream = "level_clone"
        # Seed effect 57 (including Challenge 21) selects the XL generator
        # without setting Level+0x0c's Labyrinth curse bit.
        xl = bool(options.curse & CURSE["LABYRINTH"]) or options.xl_seed_effect
        lost = bool(options.curse & CURSE["LOST"])
        alt = is_alt(stage_type)
        first_half = alt and (stage == 2 or (stage == 1 and xl))
        second_half = alt and (stage == 4 or (stage == 3 and xl))
        base = min(20, 5 + (stage * 10 // 3) + (L.next() & 1))
        if first_half or second_half:
            base -= 3
        target = min(45, int(base * 1.8)) if xl else base + (4 if lost else 0)
        if options.challenge_id == 21:
            # 0x0074895f..0x007489ca: XXXXXXXXL has its own sizing roll.
            target = 40 + L.next() % 5
        elif stage == 12:
            target = 50 + L.next() % 5
        parity = hard_rng.next()
        if options.hard:
            target += 2 + (parity & 1)
        min_dead_ends = 5 + (stage != 1) + xl + (2 if stage == 12 else 0) + options.voodoo_head + (first_half or second_half)
        generator_seed = L.next()
        if stage == 12:
            min_difficulty, max_difficulty = 5, 15
        elif xl or stage >= 9:
            min_difficulty, max_difficulty = (5, 15) if options.hard else (1, 10)
        elif options.hard:
            min_difficulty, max_difficulty = (10, 15) if stage % 2 == 0 else (5, 10)
        else:
            min_difficulty, max_difficulty = (5, 10) if stage % 2 == 0 else (1, 5)
        rcs = room_config_stage(stage, stage_type)
        stage_ids = VOID_STAGES if stage == 12 else (rcs,)
        shapes, count = self.library.enabled_shapes(stage_ids, min_difficulty, max_difficulty)
        if count < 20:
            min_difficulty, max_difficulty = 1, 15
            shapes, count = self.library.enabled_shapes(stage_ids, min_difficulty, max_difficulty)
        # 0x007492c2..0x0074934c: achievement 635 (A Strange Door) reserves
        # Cell 71 is blocked on Depths II. The preceding challenge gate uses
        # the challenge record's character, so an external player card cannot
        # incorrectly enable the branch. Online unlock overrides share it.
        unlock_override = (options.persistent_mode == 2
                           and (options.local_coop_players > 0 or options.unlock_overrides_blocked))
        challenge_path_gate = options.challenge_id == 0 or options.challenge_player_type == 3
        strange_door = ((options.strange_door_unlocked or unlock_override) and challenge_path_gate)
        reserve_path_door = (not alt and stage == 6 and strange_door
                             and not (options.game_flags & 0x10000))
        topology = TopologyGenerator(generator_seed, shapes, xl=xl, void=stage == 12,
                                     mega_satan_door=reserve_path_door or stage == 11)
        topology.rng.stream = "topology"
        boss_seed = options.boss_seed
        if boss_seed is None:
            boss_seed = boss_pool_seed(options.run_seed, rcs) if options.run_seed is not None else stage_seed
        if options.pool_seeds and rcs in options.pool_seeds:
            boss_seed = options.pool_seeds[rcs]
        boss_shifts = BOSS_POOL_SHIFTS if options.run_seed is not None or options.boss_seed is not None else (5, 9, 7)
        boss_rng = XorShift(boss_seed, boss_shifts)
        boss_rng.stream = f"boss_pool:{rcs}"
        boss_state = dict(
            seen=set(options.seen_bosses or ()), temporary=set(options.temporary_bosses or ()),
            persistent_mode=options.persistent_mode, local_coop_players=options.local_coop_players,
            unlock_overrides_blocked=options.unlock_overrides_blocked,
            boss_gate_51=options.boss_gate_51, boss_gate_6e=options.boss_gate_6e,
            boss_gate_8e=options.boss_gate_8e, matriarch_seed_effect=options.matriarch_seed_effect,
            challenge_id=options.challenge_id, daily_challenge_id=options.daily_challenge_id)
        init = dict(options=options, stage=stage, type=stage_type, rcs=rcs, xl=xl,
                    first_half=first_half, second_half=second_half,
                    min_difficulty=min_difficulty, max_difficulty=max_difficulty,
                    boss_state=boss_state, boss_shifts=boss_shifts,
                    boss_config_state=dict(
                        persistent_mode=options.persistent_mode,
                        local_coop_players=options.local_coop_players,
                        unlock_overrides_blocked=options.unlock_overrides_blocked,
                        all_achievements=options.all_achievements,
                        achievements=set(options.achievements or ())))
        retry_target = target
        for attempt in range(1, 1001):
            layout = self._create_topology(topology, retry_target, min_dead_ends)
            if len(layout.dead_ends) < min_dead_ends:
                # 0x00749491..0x007494ef: this branch is reached only when the
                # topology has too few dead ends. Special-room placement failures
                # do not grow the next attempt. The counter increments every five
                # failed topologies starting at attempt ten, capped at 64.
                if attempt >= 10 and attempt % 5 == 0:
                    retry_target = min(64, retry_target + 1)
                continue
            if self._post_topology(layout, topology, L, boss_rng, init):
                return FloorResult(layout, options, target, min_dead_ends,
                                   generator_seed, attempt, L.seed, self.fail_step,
                                   self.miniboss_flags)
        raise RuntimeError("floor generation did not converge in 1000 attempts")

    def _create_topology(self, topology, target, min_dead_ends):
        return topology.create(target, min_dead_ends)

    @staticmethod
    def _shop_allowed(options, stage, stage_type):
        # 0x0074158a..0x007415fb: this is a player-trinket query, not an
        # achievement query. Silver Dollar (110) is not achievement 110.
        if 2 in (options.room_filter or ()):
            return False
        if stage < 7:
            return True
        trinkets = options.trinkets or set()
        if stage in (7, 8):
            return 110 in trinkets
        if stage == 10 and stage_type == 0:
            return 161 in trinkets  # Wicked Crown
        if stage == 10 and stage_type == 1:
            return 155 in trinkets  # Holy Crown
        return False

    @staticmethod
    def _treasure_allowed(options, stage, stage_type):
        # 0x00741c43..0x00741cac uses a separate trinket query for treasures.
        if 4 in (options.room_filter or ()):
            return False
        if stage < 7:
            return True
        trinkets = options.trinkets or set()
        if stage in (7, 8):
            return 111 in trinkets  # Bloody Crown
        if stage == 10 and stage_type == 0:
            return 161 in trinkets
        if stage == 10 and stage_type == 1:
            return 155 in trinkets
        return False

    @staticmethod
    def _planetarium_chance(options, stage):
        # 0x0074238d..0x007423c2: the treasure-room filter also suppresses
        # the planetarium roll. The candidate is requeued without an RNG call.
        if 4 in (options.room_filter or ()):
            return 0.0
        # 0x00755c00: history, not an unlock check; placement gates it later.
        history_stage = stage + is_alt(options.stage_type)
        items = options.collectibles or set()
        trinkets = options.trinkets or set()
        golden = options.golden_trinkets or set()
        lens, golden_lens, special = 152 in trinkets, 152 in golden, 439 in items
        if stage > 10 or (stage > 6 and not lens) or (stage > 8 and not golden_lens and not special):
            return 0.0
        chance = F32(0.009999999776482582)
        if not options.planetarium_history_blocked:
            missed = history_stage - 1 - options.treasure_rooms_visited
            if missed > 0:
                chance = F32(chance + F32(F32(float(missed)) * 0.20000000298023224))
                if 158 in items:
                    chance = F32(chance + 1.0)
            if 194 in items:
                chance = F32(chance + 0.15000000596046448)
            if 669 in items:
                chance = F32(chance + 0.0689999982714653)
        if lens:
            chance = F32(chance + 0.15000000596046448)
            if golden_lens != special:
                chance = F32(chance + 0.18000000715255737)
            elif golden_lens:
                chance = F32(chance + 0.33000001311302185)
            else:
                chance = F32(chance + 0.09000000357627869)
        return F32(min(1.0, max(0.009999999776482582, chance)))

    @staticmethod
    def _planetarium_roll(chance, roll):
        return chance > 0 and roll < chance

    def _post_topology(self, layout, topology, L, boss_rng, init):
        p = init["options"]
        stage, stage_type, rcs, xl = init["stage"], init["type"], init["rcs"], init["xl"]
        abs_stage = stage + is_alt(stage_type)
        layout._xl_for_boss = xl
        assigned = []

        # § Boss and any chapter-specific extra bosses.
        boss_id = self.boss_pools.select(stage, stage_type, rcs, boss_rng,
                                        **init["boss_state"])
        boss_seed = L.next()
        boss_config = select_boss_config(self.library, boss_id, boss_seed,
                                         **init["boss_config_state"])
        if boss_config is None:
            self.fail_step = 1
            return False
        boss = layout.take_dead_end(boss_config.shape, boss_config.doors, boss=True)
        if boss is None:
            self.fail_step = 2
            return False
        self._assign(layout, boss, boss_config, boss_seed, "boss")
        assigned.append(boss)
        if stage == 12:
            # The Void's additional bosses use independent config seeds and the same end-room selector.
            extra_count = 5 + L.next() % 4
            boss_ids = [0, 5, 7, 8, 11, 12, 15, 16, 19, 22, 24, 25, 30, 31, 33, 35,
                        38, 39, 40, 41, 42, 46, 48, 49, 51, 53, 54, 58, 59, 66, 68]
            for i in range(len(boss_ids) - 1, 0, -1):
                j = L.next() % (i + 1)
                boss_ids[i], boss_ids[j] = boss_ids[j], boss_ids[i]
            for k in range(extra_count):
                seed = L.next()
                config = select_boss_config(self.library, boss_ids[k], seed,
                                            **init["boss_config_state"]) if boss_ids[k] else None
                if config is None:
                    self.fail_step = 3
                    return False
                room = layout.take_dead_end(config.shape, config.doors)
                if room is None:
                    if k < 5:
                        self.fail_step = 4
                        return False
                    break
                self._assign(layout, room, config, seed, "void_boss")
                assigned.append(room)
        elif xl:
            saved = L.seed
            second_rcs = room_config_stage(stage + 1, stage_type)
            # XL uses the next chapter's independent boss-pool stream, not the
            # already-advanced stream of the first boss's chapter.
            if p.run_seed is not None and second_rcs != rcs:
                second_boss_rng = XorShift(boss_pool_seed(p.run_seed, second_rcs), BOSS_POOL_SHIFTS)
            else:
                second_boss_rng = boss_rng
            if p.pool_seeds and second_rcs in p.pool_seeds and second_rcs != rcs:
                second_boss_rng = XorShift(p.pool_seeds[second_rcs], init["boss_shifts"])
            second_id = self.boss_pools.select(stage + 1, stage_type, second_rcs, second_boss_rng,
                                               **init["boss_state"])
            seed2 = L.next()
            config2 = select_boss_config(self.library, second_id, seed2,
                                         **init["boss_config_state"])
            if config2 is None:
                self.fail_step = 5
                return False
            candidates = topology.candidates(layout, boss)
            topology.rng.shuffle(candidates)
            second = None
            for c in candidates:
                if not (boss.doors & (1 << c.direction)):
                    continue
                if layout.fits(c.x, c.y, c.shape) and layout.neighbor_count(c.px, c.py) < 2:
                    second = layout.place(c, "boss")
                    break
            if second is None or not layout.try_resize(second, config2.shape, config2.doors):
                self.fail_step = 6
                return False
            # The new XL boss introduces links that were absent from its old-link
            # set. Refresh the affected existing neighbors as the native code does.
            for slot in range(8):
                target = layout.door_target(second.x, second.y, second.shape, slot)
                if target == (-1, -1) or not layout.in_bounds(*target):
                    continue
                other = layout.at(*target)
                if other is not None and other is not second:
                    layout.update_room_state(other)
            self._assign(layout, second, config2, seed2, "xl_boss")
            assigned.append(second)
            L.restore(saved)

        # § Super secret; its private stream is also independent of ordinary special rooms.
        private = XorShift(L.next(), (2, 5, 15))
        for i in range(2 if p.luna else 1):
            config = self._select(0, private.next(), 8)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            if room is None:
                if i == 0:
                    self.fail_step = 7
                    return False
                break
            self._assign(layout, room, config, private.seed, "super_secret")
            assigned.append(room)
        secret_seed = L.next()

        # § Shop: achievement-gated after chapter 3, with the separate seed-effect gate.
        if self._shop_allowed(p, stage, stage_type) and p.victory_laps < 3:
            private = XorShift(L.next(), (3, 3, 26))
            # 0x00741657..0x0074170c: each upgrade contributes one to its sum.
            # Co-op only changes the effective bits in the mode-2 special branch;
            # it is not a universal base of two for every game mode.
            a = 1 + bool(p.shop_upgrade_mask & 1) + bool(p.shop_upgrade_mask & 4)
            b = 1 + bool(p.shop_upgrade_mask & 2) + bool(p.shop_upgrade_mask & 8)
            level = private.next() % a + private.next() % b
            if not (private.next() & 1) or not p.hard:
                level = a + b - 2
            rare = private.next() & 0xFF
            b = p.shop_trinket_83  # 0x00741880..0x007418a0 replaces this value.
            layout.shop_trace = {"mask": p.shop_upgrade_mask, "a": a, "b": b,
                                 "coop": p.local_coop_players, "hard": p.hard,
                                 "base_level": level, "rare_roll": rare}
            if rare == 0 and b < 2:
                level = 11
            elif rare == 1 and level >= 2:
                level = 10
            # 0x0074197a..0x00741b18: subtype ten and the normal stage path
            # bypass the promotion roll. Only the trinket-83 / stage-specific
            # branches reach 0x00741ab9 and its private roll.
            stage_promotion = (stage == 10 and
                               ((stage_type == 0 and p.shop_trinket_161 > 1)
                                or (stage_type == 1 and p.shop_trinket_155 > 1)))
            promotion_path = level != 10 and (b > 2 or stage_promotion)
            promotion = None
            if promotion_path:
                if level == 4:
                    level = 10
                else:
                    promotion = private.next() & 3
                    if promotion == 0:
                        level = 10
                    elif level == 11:
                        level = 0
                    elif level < 4:
                        level += 1
            if p.shop_active_33:
                level += 100
            layout.shop_trace["promotion_path"] = promotion_path
            layout.shop_trace["promotion_roll"] = promotion
            layout.shop_trace["selected_level"] = level
            seed = L.next()
            config = self._select(0, seed, 2, subtype=level)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            if room is None:
                self.fail_step = 8
                return False
            self._assign(layout, room, config, seed, "shop")
            assigned.append(room)

        # § Treasure room(s).
        if self._treasure_allowed(p, stage, stage_type):
            saved = 0
            for i in range(2 if xl else 1):
                counts = p.trinket_counts or {}
                has_82, has_112 = counts.get(82, 0) > 0, counts.get(112, 0) > 0
                if L.next() % 100 == 0:
                    subtype = 3 if has_112 else 1
                else:
                    modulus = 100 // max(1, counts.get(82, 0))
                    roll = L.next()
                    horse_shoe = modulus != 0 and roll % modulus < 15 and has_82
                    if horse_shoe or p.daily_challenge_id == 19:
                        subtype = 3 if has_112 else 1
                    else:
                        subtype = 2 if has_112 else 0
                seed = L.next()
                config = self._select(rcs, seed, 4, subtype=subtype, fallback=True)
                room = layout.take_dead_end(config.shape, config.doors) if config else None
                if room is None:
                    self.fail_step = 9
                    return False
                self._assign(layout, room, config, seed, "treasure")
                assigned.append(room)
                if i == 0:
                    saved = L.seed
            if xl:
                # 0x00741345..0x00741360 restores the state saved after the
                # first treasure, then continues through the remaining specials.
                L.restore(saved)

        # § Planetarium: pop first, then roll; a failed roll requeues the reshaped end.
        chance = self._planetarium_chance(p, stage)
        seed = L.next()
        config = self._select(0, seed, 24)
        room = layout.take_dead_end(config.shape, config.doors) if config else None
        if room is not None:
            # Only the treasure-room filter suppresses the roll itself. Ordinary
            # zero-chance histories still consume it and then reject placement.
            roll = 0.0 if 4 in (p.room_filter or ()) else self._unit(L)
            # 0x0074244a..0x00742478: persistent mode alone is not an unlock.
            unlocked = (p.planetarium_unlocked or (p.persistent_mode == 2
                        and (p.local_coop_players > 0 or p.unlock_overrides_blocked)))
            if unlocked and self._planetarium_roll(chance, roll):
                self._assign(layout, room, config, L.seed, "planetarium")
                assigned.append(room)
            else:
                layout.dead_ends.append(room)

        if stage < 11:
            # § Dice / sacrifice.
            room_type = 21 if L.next() % 50 == 0 or (L.next() % 5 == 0 and p.keys > 1) else 13
            seed = L.next()
            config = self._select(0, seed, room_type)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            place = L.next() % 7 == 0
            if not place:
                place = (L.next() & 3) == 0 and p.full_health
            if room is not None:
                if place:
                    self._assign(layout, room, config, L.seed, "dice" if room_type == 21 else "sacrifice")
                    assigned.append(room)
                else:
                    layout.dead_ends.append(room)

            # § Library: 0x00742814..0x00742913 uses the highest effective
            # shop-upgrade bit, then consumes one RNG value modulo level + 1.
            # Selection does not reduce the room config's weight.
            highest_upgrade = max((bit + 1 for bit in range(4) if p.shop_upgrade_mask & (1 << bit)), default=0)
            subtype = L.next() % (highest_upgrade + 1)
            seed = L.next()
            config = self._select(0, seed, 12, subtype=subtype, reduce_weight=False)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            place = L.next() % 20 == 0
            if not place:
                place = (L.next() & 3) == 0 and p.book_picked_up
            if room is not None:
                if place:
                    self._assign(layout, room, config, L.seed, "library")
                    assigned.append(room)
                else:
                    layout.dead_ends.append(room)

            # § Curse room. The extra odd-bit call is intentional, not a placement gate.
            private = XorShift(L.next(), (11, 7, 12))
            last_curse_room = None
            for _ in range(2 if p.voodoo_head else 1):
                config = None
                if p.voodoo_head:
                    config = self._select(0, private.next(), 10, subtype=1)
                if config is None:
                    config = self._select(0, private.next(), 10, subtype=0)
                room = layout.take_dead_end(config.shape, config.doors) if config else None
                if private.next() & 1:
                    private.next()
                if room is not None:
                    self._assign(layout, room, config, private.seed, "curse")
                    assigned.append(room)
                    last_curse_room = room

            # § Mini-boss. Game+0x26558 records which variants have already
            # been placed, including attempts that later fail. Special Sin 14
            # uses bit 32; normal/super variants use bits 9 through 14.
            subtype = -1
            special_sin_seen = bool(self.miniboss_flags & (1 << 32))
            special_roll = abs_stage >= 3 and L.next() % 10 == 0
            if special_roll and not special_sin_seen:
                L.next()
                subtype = 14
            else:
                networked_unlock = (p.persistent_mode == 2 and p.local_coop_players == 0
                                    and not p.unlock_overrides_blocked)
                denominator = 30 if (p.curse_gate_50 or networked_unlock) else 80
                if p.curse_gate_6d or networked_unlock:
                    denominator = 10
                # The super roll is reached only from absolute stage 3 onward;
                # its super variant is selected when the remainder is zero.
                super_sin = abs_stage >= 3 and L.next() % denominator == 0
                candidates = [(normal, super_value) for normal, super_value in SIN_SUBTYPES
                              if not self.miniboss_flags & (1 << MINIBOSS_HISTORY_BITS[super_value])]
                if candidates:
                    # 0x0074316b: an empty candidate vector consumes no
                    # selection RNG and retains subtype=-1.
                    normal, super_value = candidates[L.next() % len(candidates)]
                    subtype = super_value if super_sin else normal
            difficulty = 1 if stage < 7 else 10
            config = None
            if subtype >= 0:
                config = self._select(0, L.next(), 6, subtype=subtype,
                                      min_difficulty=difficulty, max_difficulty=difficulty)
                if config is None:
                    config = self._select(0, L.next(), 6, subtype=subtype)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            place = (L.next() & 3) == 0
            if not place:
                place = L.next() % 3 == 0 and abs_stage == 1
            if room is not None:
                if place:
                    self._assign(layout, room, config, L.seed, "miniboss")
                    assigned.append(room)
                    self.miniboss_flags |= 1 << MINIBOSS_HISTORY_BITS[subtype]
                else:
                    layout.dead_ends.append(room)
            elif subtype < 0 and place and last_curse_room is not None:
                # 0x007431bb..0x007433d6: with no eligible mini-boss subtype,
                # native retains the preceding curse-room locals. A successful
                # placement roll writes that same descriptor again without
                # adding a topology node or consuming another RNG value.
                self._assign(layout, last_curse_room, last_curse_room.extra["config"],
                             last_curse_room.extra["seed"], "curse")
                extra = getattr(layout, "extra_descriptors", None)
                if extra is None:
                    extra = []
                    layout.extra_descriptors = extra
                extra.append(last_curse_room)

            # § Challenge.
            seed = L.next()
            config = self._select(0, seed, 11, subtype=1 if stage % 2 == 0 and stage <= 8 else 0)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            roll = L.next()
            rejected = ((roll & 1) and abs_stage < 3) or not p.full_health or abs_stage < 2
            if room is not None:
                if rejected:
                    layout.dead_ends.append(room)
                else:
                    self._assign(layout, room, config, L.seed, "challenge")
                    assigned.append(room)

            # § Vault / arcade. Rejected rooms are popped, reshaped and requeued.
            room_type = 20 if L.next() % 10 == 0 or (L.next() % 3 == 0 and p.keys > 1) else 9
            config = self._select(0, L.next(), room_type, subtype=0)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            if room is not None:
                blocked = (room_type != 9 or p.coins < 5) and (room_type != 20 or p.keys < 2)
                floor_ok = abs_stage in (2, 4, 6, 8)
                if not blocked and floor_ok:
                    self._assign(layout, room, config, L.seed, "arcade" if room_type == 9 else "vault")
                    assigned.append(room)
                else:
                    layout.dead_ends.append(room)

        # § Bedroom uses the same reject-and-requeue behavior.
        if stage < 7:
            room_type = 18 if (L.next() & 1) == 0 else 19
            seed = L.next()
            config = self._select(0, seed, room_type)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            place = L.next() % 50 == 0
            if not place:
                place = L.next() % 5 == 0 and p.low_health
            if room is not None:
                if place:
                    self._assign(layout, room, config, L.seed, "bedroom")
                    assigned.append(room)
                else:
                    layout.dead_ends.append(room)

        # § Alternate-path required rooms.
        if init["first_half"]:
            seed = L.next()
            config = self._select(rcs, seed, 1, subtype=34, min_difficulty=0, max_difficulty=0)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            if room is None:
                self.fail_step = 10
                return False
            self._assign(layout, room, config, seed, "mirror")
            assigned.append(room)
        elif init["second_half"] and p.knife_piece_1:
            seed = XorShift(L.seed, (5, 7, 22)).next()
            config = self._select(rcs, seed, 1, subtype=10, min_difficulty=0, max_difficulty=0,
                                  fallback=True, fallback_stage=rcs)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            if room is None:
                self.fail_step = 11
                return False
            self._assign(layout, room, config, seed, "knife")
            assigned.append(room)

        # § Secret room(s). Keep the saved base for the independent ultra-secret stream.
        base_secret_seed = secret_seed
        for _ in range((2 if p.fragmented_card else 1) + (1 if p.luna else 0)):
            config = self._select(rcs, secret_seed, 7, fallback=True)
            room = self._place_secret(layout, self._secret_blacklist(layout, assigned, stage == 11))
            if room is not None and config is not None:
                self._assign(layout, room, config, secret_seed, "secret")
                assigned.append(room)
            secret_seed = XorShift(secret_seed, (1, 5, 16)).next()

        # § Dark Room's additional grave room.
        if stage == 11 and stage_type == 0:
            seed = L.next()
            # 0x007441e3..0x0074424e: achievement 390 or the online
            # unlock override enables the weighted variant 3..9 pool.
            bonus_grave = (p.forgotten_unlocked or (p.persistent_mode == 2
                           and (p.local_coop_players > 0 or p.unlock_overrides_blocked)))
            if bonus_grave:
                config = self._select(0, seed, 1, min_variant=3, max_variant=9)
            else:
                config = next((r for r in self.library.stages[0] if r.type == 1 and r.variant == 3), None)
            room = layout.take_dead_end(config.shape, config.doors) if config else None
            if room is None:
                self.fail_step = 12
                return False
            self._assign(layout, room, config, seed, "grave")
            assigned.append(room)

        # § Ultra secret: 0x007442c1..0x0074434d derives its seed from the saved
        # secret seed with the literal shift triple at 0x00b401e4: (13, 3, 17).
        ultra_seed = XorShift(base_secret_seed, (13, 3, 17)).next()
        config = self._select(rcs, ultra_seed, 29, fallback=True)
        if config is not None:
            room = self._place_ultra(layout, topology, assigned)
            if room is not None:
                self._assign(layout, room, config, ultra_seed, "ultra_secret")
                assigned.append(room)

        # § Ordinary rooms, in the same non-dead-end + remaining-dead-end order.
        order = layout.non_dead_ends + layout.dead_ends
        for room in order:
            if room.kind not in ("normal", "start"):
                continue
            min_difficulty = init["min_difficulty"]
            if min_difficulty > 1 and (L.seed & 7) == 0:
                min_difficulty = 1
            if room.kind == "start" and room.distance == 0:
                # 0x007445f8..0x00744639: chapter-specific fixed entrance.
                start_stage = 16 if stage == 11 and stage_type == 0 else 17 if stage == 11 and stage_type == 1 else 0
                start_variant = 0 if stage == 11 else 2
                config = next((r for r in self.library.stages[start_stage]
                               if r.type == 1 and r.variant == start_variant), None)
                if config is None:
                    self.fail_step = 13
                    return False
                self._assign(layout, room, config, L.seed)
                continue
            L.next()
            # The native selector receives topology+0x1c, maintained by
            # 0x009c7360; it is not a fresh scan of the post-special-room grid.
            required_doors = room.required_doors
            if stage == 12:
                config = self._select(VOID_STAGES, L.seed, 1, shape=room.shape,
                                      min_difficulty=min_difficulty, max_difficulty=20,
                                      required_doors=required_doors, subtype=0)
            else:
                config = self._select(rcs, L.seed, 1, shape=room.shape,
                                      min_variant=1 if stage == 11 else 0,
                                      min_difficulty=min_difficulty, max_difficulty=init["max_difficulty"],
                                      required_doors=required_doors, subtype=0)
            if config is None:
                self.fail_step = 14
                return False
            self._assign(layout, room, config, L.seed)
        for _ in range(len(order), len(layout.rooms)):
            L.next()
        # 0x00743fc5..0x0074401e: the ordinary second half replaces one
        # subtype-0 room only after achievement 635, or the online unlock
        # override. Alternate first halves use the same replacement tail.
        unlock_override = (p.persistent_mode == 2
                           and (p.local_coop_players > 0 or p.unlock_overrides_blocked))
        path_replacement = (not is_alt(stage_type) and (stage == 6 or (stage == 5 and xl))
                            and (p.strange_door_unlocked or unlock_override))
        knife_fill = init["second_half"] and p.knife_piece_1
        if (init["first_half"] or path_replacement or knife_fill) and not self._apply_downpour_fill(
                layout, L, rcs, init, remaining=2 if knife_fill else 1,
                why="button" if knife_fill else "white_fire"):
            return False
        self._generate_static_specials(p, L, rcs, stage, stage_type)
        if (init["first_half"] and is_alt(stage_type)
                and not (getattr(p, "game_flags", 0) & 0x10000)):
            self._append_downpour_quest(layout, rcs)
        if (init["second_half"] and is_alt(stage_type)
                and not (getattr(p, "game_flags", 0) & 0x10000)):
            self._append_mines_quest(layout, L, rcs)
        if 146 in (p.trinkets or ()):
            for room in layout.rooms:
                config = room.extra.get("config")
                if config and config.type == 4 and config.variant != 34 and not room.extra.get("quest_copy"):
                    room.extra["flags"] = room.extra.get("flags", 0) | 0x800
        return True

    def _apply_downpour_fill(self, layout, L, rcs, init, remaining=1, why="white_fire"):
        """0x0074478c..0x00744b34: alternate/path subtype-1 replacement."""
        fallback_stage = {28: 27, 30: 29, 8: 7, 9: 7}.get(rcs, rcs)
        rng = XorShift(L.seed, (5, 21, 12))
        rng.stream = "alternate_fill"
        # 0x007446bc..0x0074472b appends candidates while writing ordinary
        # descriptors in non-dead-end then dead-end order, not topology order.
        candidates = [room for room in layout.non_dead_ends + layout.dead_ends
                      if room.extra.get("config") and room.extra["config"].type == 1
                      and room.extra["config"].subtype == 0 and room.extra.get("why") is None]
        rng.shuffle(candidates)
        for room in candidates:
            if not remaining:
                break
            if room.distance == 0 and room.y * 13 + room.x == 84:
                continue
            min_difficulty = init["min_difficulty"]
            if min_difficulty > 1 and (rng.seed & 7) == 0:
                min_difficulty = 1
            for fallback_attempt in range(2):
                seed = rng.next()
                # 0x00744a08..0x00744a49: after the first subtype-1
                # failure, the retry widens difficulty to 1..10. It does not
                # repeat the caller's original difficulty interval.
                query_min = min_difficulty if fallback_attempt == 0 else 1
                query_max = init["max_difficulty"] if fallback_attempt == 0 else 10
                config = self._select(rcs, seed, 1, shape=room.shape, subtype=1,
                                      min_difficulty=query_min, max_difficulty=query_max,
                                      required_doors=room.required_doors, fallback=True,
                                      fallback_stage=fallback_stage)
                if config is not None:
                    # Successful replacement does not consume an additional
                    # alternate-fill value for the descriptor; the next
                    # replacement uses the next xorshift output directly.
                    self._assign(layout, room, config, seed, why)
                    remaining -= 1
                    break
        # The alternate-fill stream is local to this replacement. It must not
        # overwrite Level's RNG used by the following off-grid descriptors.
        if hasattr(layout, "quest_trace"):
            layout.quest_trace.append({"kind": "downpour_fill", "remaining": remaining, "why": why,
                                       "candidates": [room.y * 13 + room.x for room in candidates]})
        if remaining:
            self.fail_step = 16
            return False
        return True

    def _generate_static_specials(self, options, L, rcs, stage, stage_type):
        """0x00744b80..0x007452d5: off-grid descriptors and their RNG costs."""
        # Two independent chance rolls precede all off-grid descriptors.
        self._unit(L)
        self._unit(L)
        items = options.collectibles or set()

        def descriptor(select):
            # Only three of the four derived values are written back to Level's
            # RNG. The fourth is local to the descriptor and advances no Level state.
            for _ in range(3):
                L.next()
            return select()

        descriptor(lambda: self._select(0, L.next(), 3))
        descriptor(lambda: self._select(0, L.next(), 22))
        descriptor(lambda: self._select(0, L.next(), 16))
        if 550 in items:
            descriptor(lambda: next((room for room in self.library.stages[0]
                                     if room.type == 17 and room.variant == 0), None))
            L.next()
        else:
            descriptor(lambda: self._select(0, L.next(), 17))
        descriptor(lambda: self._select(0, L.next(), 5, subtype=55))
        descriptor(lambda: self._select(13, L.next(), 1, subtype=1, min_difficulty=0, max_difficulty=0))

        private = XorShift(L.seed, (3, 3, 26))
        private.stream = "shop_private"
        a = 1 + bool(options.shop_upgrade_mask & 1) + bool(options.shop_upgrade_mask & 4)
        b = 1 + bool(options.shop_upgrade_mask & 2) + bool(options.shop_upgrade_mask & 8)
        level = private.next() % a + private.next() % b
        self._select(0, L.next(), 2, subtype=level)
        self._select(0, L.next(), 15, subtype=1)
        if is_alt(stage_type) and stage in (7, 8) and options.curse & CURSE["LABYRINTH"]:
            self._select(rcs, L.next(), 5, subtype=88)

    def _append_downpour_quest(self, layout, rcs):
        """0x007570f0: copy descriptors, replacing only the first type-4 room."""
        layout.quest_rooms = []
        replaced = False
        for source in list(layout.rooms):
            original = source.extra.get("config")
            if original is None:
                continue
            config = original
            seed = source.extra.get("seed", 0)
            if original.type == 4 and not replaced:
                seed = XorShift(seed, (2, 7, 7)).next()
                query = dict(type=4, subtype=34, shape=original.shape,
                             required_doors=original.doors)
                config = self.library.select(0, seed, **query)
                if config is None:
                    config = self.library.select(rcs, seed, **query)
                replaced = True
            room = copy.copy(source)
            room.index = len(layout.rooms) + len(layout.quest_rooms)
            room.extra = dict(source.extra)
            room.extra.update(config=config, seed=seed, quest_copy=True,
                              source_index=source.index)
            layout.quest_rooms.append(room)
        if hasattr(layout, "quest_trace"):
            layout.quest_trace.append({"kind": "downpour_copy", "count": len(layout.quest_rooms),
                                       "knife_replaced": replaced})

    def _append_mines_quest(self, layout, L, rcs):
        """0x00757390 and 0x009c55a0: eight explicit quest-path nodes."""
        initial_seed = L.next()
        path = ((6, 12, 1), (6, 10, 5), (5, 8, 8), (5, 7, 1),
                (5, 5, 8), (7, 5, 7), (9, 5, 1), (9, 4, 1))
        quest = Layout()
        layout.quest_rooms = getattr(layout, "quest_rooms", [])
        trace = []
        for x, y, shape in path:
            quest.place(Candidate(shape, x, y, -1, -1, -1, 0), "quest_path")
        quest.calculate_dead_ends()
        for index, room in enumerate(quest.rooms):
            x, y, shape = room.x, room.y, room.shape
            subtype = 11 if index == 0 else 20 if index == 7 else 30
            config_seed = L.next()
            query = dict(shape=shape, subtype=subtype, min_difficulty=0, max_difficulty=0,
                         required_doors=room.required_doors)
            config = self.library.select(rcs, config_seed, type=1, **query)
            if config is None:
                # 0x007575f7 supplies an explicit fallback stage. Ashpit uses
                # Mines for these quest records, not the generic stage-zero pool.
                config = self.library.select(min(rcs, 29), config_seed, type=1, **query)
            if config is None:
                self.fail_step = 15
                raise RuntimeError(f"quest room config unavailable: stage={rcs}, index={index}")
            self._assign(quest, room, config, config_seed, "quest_path")
            room.extra["seed"] = L.next()
            room.index = len(layout.rooms) + len(layout.quest_rooms)
            layout.quest_rooms.append(room)
            trace.append({"index": index, "grid": y * 13 + x, "shape": shape,
                          "subtype": subtype, "required_doors": room.required_doors,
                          "config_seed": config_seed, "descriptor_seed": room.extra["seed"]})
        if hasattr(layout, "quest_trace"):
            layout.quest_trace.append({"kind": "mines_path", "initial_seed": initial_seed, "rooms": trace})

    @staticmethod
    def _place_secret(layout, blacklist):
        return layout.place_secret(blacklist)

    @staticmethod
    def _secret_blacklist(layout, assigned, dark_room_start):
        out = set()
        if dark_room_start:
            for dx, dy in DIRECTIONS:
                out.add((6 + dx, 6 + dy))
        for room in assigned:
            config = room.extra["config"]
            width, height = config.cells
            targets = ((room.x - 1, room.y), (room.x, room.y - 1),
                       (room.x + width, room.y), (room.x, room.y + height),
                       (room.x - 1, room.y + 1), (room.x + 1, room.y - 1),
                       (room.x + width, room.y + 1), (room.x + 1, room.y + height))
            if room.shape == 1:
                slots = (0, 1, 2, 3)
            elif room.shape == 4:
                slots = (0, 1, 2, 3, 4, 6)
            elif room.shape == 6:
                slots = (0, 1, 2, 3, 5, 7)
            else:
                slots = range(8)
            force = config.type in (5, 7, 8)
            for slot in slots:
                if 0 <= targets[slot][0] < 13 and 0 <= targets[slot][1] < 13 and (force or not (config.doors & (1 << slot))):
                    out.add(targets[slot])
        return out

    @staticmethod
    def _ultra_blacklist(layout, assigned):
        out = set()
        for room in assigned:
            config = room.extra["config"]
            force = config.type in (5, 7, 8, 10)
            for slot in range(8):
                # Narrow shapes expose only their four primary neighbor slots;
                # their secondary slots are not inserted into this blacklist.
                if room.shape in (2, 3, 5, 7) and slot >= 4:
                    continue
                if not force and config.doors & (1 << slot):
                    continue
                # 0x00744414 passes mode 1 to 0x009c7000: narrow rooms use
                # their full rectangular neighbor geometry in this blacklist.
                neighbor_shape = {2: 1, 3: 1, 5: 4, 7: 6}.get(room.shape, room.shape)
                target = layout.door_target(room.x, room.y, neighbor_shape, slot)
                if target != (-1, -1) and layout.in_bounds(*target):
                    out.add(target)
                    if hasattr(layout, "ultra_blacklist_entries"):
                        layout.ultra_blacklist_entries.append({"source_grid": room.y * 13 + room.x,
                                                               "source_type": config.type, "shape": room.shape,
                                                               "doors": config.doors, "slot": slot,
                                                               "grid": target[1] * 13 + target[0]})
        return out

    def _place_ultra(self, layout, topology, assigned):
        blacklist = self._ultra_blacklist(layout, assigned)
        outer_offsets = ((-2, 0), (-1, -1), (0, -2), (1, -1), (2, 0), (1, 1), (0, 2), (-1, 1))
        max_weight = 0
        candidates = []
        for y in range(13):
            for x in range(13):
                if layout.at(x, y) is not None or (x, y) in blacklist or (x, y) in layout.blocked:
                    continue
                weight = 10 + topology.rng.randint(5)
                if hasattr(layout, "ultra_roll_trace"):
                    layout.ultra_roll_trace.append({"grid": y * 13 + x, "base_weight": weight})
                for dx, dy in DIRECTIONS:
                    if layout.at(x + dx, y + dy) is not None or (x + dx, y + dy) in blacklist:
                        weight -= 100
                if weight < 0:
                    continue
                base_weight = weight
                count = 0
                for ox, oy in outer_offsets:
                    other = layout.at(x + ox, y + oy)
                    if other is None:
                        continue
                    for direction, (dx, dy) in enumerate(DIRECTIONS):
                        if dx * ox + dy * oy <= 0:
                            continue
                        target = layout.door_target(other.x, other.y, other.shape, (direction + 2) & 3)
                        if target == (-1, -1) or target in blacklist:
                            weight -= 100
                            break
                    count += 1
                if count == 0 or weight < 0:
                    continue
                if count < 3:
                    weight -= 3
                if count < 2:
                    weight -= 3
                if hasattr(layout, "ultra_candidate_trace"):
                    layout.ultra_candidate_trace.append({"grid": y * 13 + x, "weight": weight,
                                                         "neighbors": count, "base_weight": base_weight})
                if weight > max_weight:
                    max_weight = weight
                    candidates = [(x, y)]
                elif weight == max_weight:
                    candidates.append((x, y))
        if not candidates:
            return None
        x, y = candidates[topology.rng.randint(len(candidates))]
        room = layout.place(Candidate(1, x, y, -1, -1, -1, 0), "ultra_secret")
        room.invisible = True
        layout.update_room_state(room)
        # 0x009c6566..0x009c6678: preserve potential red-room links. For each
        # occupied distance-two/diagonal neighbor, add its door slots targeting
        # a currently empty cell orthogonally adjacent to the ultra-secret room.
        for ox, oy in outer_offsets:
            other = layout.at(x + ox, y + oy)
            if other is None:
                continue
            for slot in range(8):
                tx, ty = layout.door_target(other.x, other.y, other.shape, slot)
                if not layout.in_bounds(tx, ty) or layout.at(tx, ty) is not None:
                    continue
                if abs(tx - x) + abs(ty - y) == 1:
                    other.required_doors |= 1 << slot
        return room
