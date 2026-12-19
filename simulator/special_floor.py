"""Independent specialized floor drivers recovered from native call sequences."""
from __future__ import annotations

from boss import BossPools
from floor import FloorGenerator, RT
from room_config import RoomLibrary
from seeds import stage_seed
from topology import SHAPES, Candidate, Layout, TopologyGenerator, XorShift


class SpecialFloorGenerator(FloorGenerator):
    def __init__(self, library: RoomLibrary, boss_pools: BossPools):
        super().__init__(library, boss_pools)
        self.events = []
        self.rng_events = []
        self.rooms = []
        self.room_mode = -1

    @staticmethod
    def config_data(config):
        return None if config is None else {
            "stage": config.stage, "index": config.index, "type": config.type,
            "variant": config.variant, "subtype": config.subtype,
            "shape": config.shape, "doors": config.doors, "name": config.name,
        }

    def next(self, site):
        # Some callers pass the surrounding native call address. Record the
        # actual RNG write instruction so detailed differential traces line up.
        site = {
            0x757EF0: 0x757EEA, 0x758477: 0x7584D4, 0x7584CC: 0x7584D4,
            0x7581A7: 0x758198, 0x758247: 0x758238, 0x7589D9: 0x7589D7,
            0x758B3D: 0x758B3B, 0x758C0C: 0x758C0A, 0x758CE2: 0x758CE0,
        }.get(site, site)
        before = self.rng.seed
        value = self.rng.next()
        self.rng_events.append({"stream": "level", "site": site, "before": before, "after": value,
                                "event_index": len(self.events)})
        return value

    def select(self, stage, seed, room_type, site, **query):
        query.setdefault("mode", getattr(self, "room_mode", -1))
        config = self._select(stage, seed, room_type, **query)
        self.events.append({"sequence": len(self.events), "phase": "return", "name": "SelectRoomConfig",
                            "site": site, "args": [seed, 1, stage, room_type, *query.values()],
                            "query": query, "room": self.config_data(config), "result": bool(config)})
        return config

    def descriptor(self, select):
        # 0x0042cab0 advances the descriptor-local copy three times before the
        # caller's actual selection. These writes share Level's RNG in this path.
        for site in (0x42CAF5, 0x42CB31, 0x42CB7A):
            self.next(site)
        return select()

    def direct(self, stage, index):
        return next(room for room in self.library.stages[stage] if room.index == index)

    def write(self, x, y, config, site, advance=True):
        if advance:
            self.next(site)
        room = {"index": len(self.rooms), "x": x, "y": y, "grid_index": y * 13 + x,
                "shape": config.shape, "direction": -1, "parent_x": -1, "parent_y": -1,
                "distance": 0, "dead_end": False, "invisible": config.type in (7, 8, 29),
                "required_doors": None, "kind": RT.get(config.type, str(config.type)),
                "quest_copy": False, "why": None, "name": config.name,
                "flags": 0, "config": self.config_data(config)}
        self.rooms.append(room)
        self.events.append({"sequence": len(self.events), "phase": "return", "name": "WriteLayoutRoom",
                            "site": site, "room": self.config_data(config), "result": 1})

    def initialize(self, run_seed, stage, stage_type):
        self.rng = XorShift(stage_seed(run_seed, stage, stage_type), (5, 9, 7))
        self.rng.stream = "level"
        # Level::Init consumes two values before the specialized generator entry.
        # Native tracing starts after that boundary, so advance without adding
        # generator-local trace events.
        self.rng.next()
        self.rng.next()
        self.rooms = []
        self.events = []
        self.rng_events = []

    def result(self, stage, stage_type, mode=0):
        cells = [{"x": room["x"] + dx, "y": room["y"] + dy, "room": room["index"]}
                 for room in self.rooms for dx, dy in SHAPES.get(room["shape"], SHAPES[1])]
        return {"engine": "independent", "coverage": "独立专用分派：固定连接、原生配置选择与离屏 RNG 均已实现",
                "topology": {"rooms": self.rooms, "cells": cells, "rng_after": self.rng.seed},
                "rooms": self.rooms, "descriptor_rooms": self.rooms, "attempts": [],
                "events": self.events, "rng_events": self.rng_events,
                "input": {"mode": mode, "stage": stage, "stage_type": stage_type},
                "substitutions": [], "room_count": len(self.rooms)}

    def blue_womb(self, options):
        self.initialize(options.run_seed, 9, 0)
        self.next(0x75245E)
        start = self.direct(13, 0)
        shop = self.select(13, self.next(0x7525C8), 2, 0x7525C8, shape=1,
                           subtype=100 if options.shop_active_33 else 0, required_doors=2)
        first = self.select(13, self.next(0x75262D), 4, 0x75262D, shape=1, required_doors=1)
        second = self.select(13, self.next(0x752692), 4, 0x752692, shape=1, required_doors=4)
        boss = self.select(13, self.next(0x7526F7), 5, 0x7526F7, shape=8, subtype=63, required_doors=8)
        self.write(6, 6, start, 0x752767)
        self.write(6, 8, shop, 0x7527B7)
        self.write(7, 7, first, 0x752807)
        self.write(5, 7, second, 0x752857)
        self.write(6, 4, boss, 0x7528AD)

        self.descriptor(lambda: self.select(0, self.next(0x752955), 3, 0x752955))
        self.descriptor(lambda: self.select(0, self.next(0x752A24), 22, 0x752A24))
        self.descriptor(lambda: self.select(0, self.next(0x752AFA), 16, 0x752AFA))
        self.descriptor(lambda: self.select(0, self.next(0x752BCF), 5, 0x752BCF, subtype=55))
        self.descriptor(lambda: self.select(13, self.next(0x752CA4), 1, 0x752CA4, subtype=1,
                                            min_difficulty=0, max_difficulty=0))
        self.next(0x752DD8)
        private = XorShift(self.rng.seed, (3, 3, 26))
        private.stream = "shop_private"
        a = 1 + bool(options.shop_upgrade_mask & 1) + bool(options.shop_upgrade_mask & 4)
        b = 1 + bool(options.shop_upgrade_mask & 2) + bool(options.shop_upgrade_mask & 8)
        level = private.next() % a + private.next() % b
        self.descriptor(lambda: self.select(0, self.next(0x752EFD), 2, 0x752EFD, subtype=level))
        self.next(0x752F6D)
        self.descriptor(lambda: self.select(0, self.next(0x753005), 15, 0x753005, subtype=1))
        result = self.result(9, 0)
        result["shop_trace"] = {"mask": options.shop_upgrade_mask, "a": a, "b": b,
                                "coop": options.local_coop_players, "hard": False,
                                "base_level": 1, "rare_roll": 0, "selected_level": 0,
                                "query_level": level, "specialized": True}
        return result

    def greed_secret(self, layout, topology_seed):
        # 0x009c56e0 shuffles every existing node, then builds each node's
        # complete candidate list with shape filtering enabled. Only 1x1
        # candidates with fewer than two neighbours at their door cell qualify.
        # This is not the ordinary dead-end resize path (0x009c59d0).
        topology = TopologyGenerator(topology_seed)
        parents = list(range(len(layout.rooms)))
        topology.rng.shuffle(parents)
        for parent_index in parents:
            parent = layout.rooms[parent_index]
            for candidate in topology.candidates(layout, parent, True):
                if candidate.shape != 1 or not layout.fits(candidate.x, candidate.y, candidate.shape):
                    continue
                if layout.neighbor_count(candidate.px, candidate.py) >= 2:
                    continue
                room = layout.place(candidate)
                layout.calculate_dead_ends()
                return room
        raise RuntimeError("Greed special-room candidate list is empty")

    def greed(self, options):
        self.room_mode = options.mode
        self.initialize(options.run_seed, options.stage, options.stage_type)
        topology_seed = self.next(0x74B0B4)
        # All fixed nodes and the extra node exist before any RoomConfig query.
        # Their required-door masks therefore include the final neighbourhood.
        layout = Layout()
        fixed = [(4, 6, 6, -1, -1, -1), (6, 5, 5, 6, 5, 1)]
        if options.stage != 6:
            fixed.extend(((1, 7, 7, 7, 7, 2), (1, 7, 6, 7, 6, 2)))
        fixed.extend(((1, 5, 6, 5, 6, 0), (1, 6, 8, 6, 8, 3)))
        for shape, x, y, px, py, direction in fixed:
            layout.place(Candidate(shape, x, y, px, py, direction, 0))
        layout.calculate_dead_ends()
        secret_room = self.greed_secret(layout, topology_seed)
        first_index = 2 if options.stage != 6 else None
        second_index = 3 if options.stage != 6 else None
        curse_index, miniboss_index = len(layout.rooms) - 3, len(layout.rooms) - 2

        from floor import room_config_stage
        rcs = room_config_stage(options.stage, options.stage_type, options.mode)
        start = self.select(rcs, self.next(0x74B229), 1, 0x74B229, shape=4,
                            required_doors=layout.rooms[0].required_doors)
        shop = self.select(0, self.next(0x74B295), 2, 0x74B295, shape=6,
                           required_doors=layout.rooms[1].required_doors)
        counts = options.trinket_counts or {}

        def treasure_subtype():
            # 0x0074b2bf..0x0074b346 and 0x0074b37d..0x0074b40b.
            has_82 = counts.get(82, 0) > 0
            has_112 = counts.get(112, 0) > 0
            modulus = 100 // max(1, counts.get(82, 0))
            roll = self.next(0x7F14C0) % modulus
            subtype = 2 if has_112 else 0
            if roll < 15 and has_82:
                subtype = 3 if has_112 else 1
            self.events.append({"sequence": len(self.events), "phase": "return",
                                "name": "GreedTreasureVariant", "site": 0x74B30B,
                                "trinket_82_count": counts.get(82, 0), "has_trinket_112": has_112,
                                "modulus": modulus, "roll": roll, "subtype": subtype})
            return subtype

        first = second = None
        if first_index is not None:
            first_subtype = treasure_subtype()
            first = self.select(rcs, self.next(0x7F158A), 4, 0x7F158A, shape=1, subtype=first_subtype,
                                required_doors=layout.rooms[first_index].required_doors, fallback=True)
            second_subtype = treasure_subtype()
            second = self.select(rcs, self.next(0x7F158A), 4, 0x7F158A, shape=1, subtype=second_subtype,
                                 required_doors=layout.rooms[second_index].required_doors, fallback=True)
        curse = self.select(0, self.next(0x74B4A4), 10, 0x74B4A4, shape=1,
                            required_doors=layout.rooms[curse_index].required_doors)
        miniboss = self.select(0, self.next(0x74B50D), 23, 0x74B50D, shape=1,
                               required_doors=layout.rooms[miniboss_index].required_doors)
        secret = self.select(0, self.next(0x74B576), 8, 0x74B576, shape=1,
                             required_doors=secret_room.required_doors)
        self.write(6, 6, start, 0x74B5EA)
        self.write(5, 5, shop, 0x74B63A)
        if first is not None:
            self.write(7, 7, first, 0x74B694)
            self.write(7, 6, second, 0x74B6E9)
        self.write(5, 6, curse, 0x74B734)
        self.write(6, 8, miniboss, 0x74B784)
        self.write(secret_room.x, secret_room.y, secret, 0x74B7DE)
        for _ in range(12):
            self.next(0x74B82D)

        self.descriptor(lambda: self.select(0, self.next(0x74BB72), 3, 0x74BB72))
        self.descriptor(lambda: self.select(0, self.next(0x74BC41), 22, 0x74BC41))
        self.descriptor(lambda: self.select(0, self.next(0x74BD10), 16, 0x74BD10))
        self.next(0x74BE48)
        private = XorShift(self.rng.seed, (3, 3, 26))
        private.stream = "shop_private"
        a = 1 + bool(options.shop_upgrade_mask & 1) + bool(options.shop_upgrade_mask & 4)
        b = 1 + bool(options.shop_upgrade_mask & 2) + bool(options.shop_upgrade_mask & 8)
        level = private.next() % a + private.next() % b
        self.descriptor(lambda: self.select(0, self.next(0x74BF71), 2, 0x74BF71, subtype=level))
        self.next(0x74BFE7)
        self.descriptor(lambda: self.select(0, self.next(0x74C077), 15, 0x74C077, subtype=1))
        result = self.result(options.stage, options.stage_type, options.mode)
        result["shop_trace"] = {"mask": options.shop_upgrade_mask, "a": a, "b": b,
                                "coop": options.local_coop_players, "hard": False,
                                "base_level": 1, "rare_roll": 0, "selected_level": 0,
                                "query_level": level, "specialized": True}
        return result

    def ultra_greed(self, options):
        self.room_mode = options.mode
        self.initialize(options.run_seed, 7, 0)
        self.next(0x74B880)
        layout = Layout()
        for shape, x, y, px, py, direction in ((1, 6, 6, -1, -1, -1),
                                               (1, 6, 5, 6, 5, 1),
                                               (4, 6, 3, 6, 4, 1)):
            layout.place(Candidate(shape, x, y, px, py, direction, 0))
        layout.calculate_dead_ends()
        configs = self.library.greed_stages[25]
        start = next(room for room in configs if room.type == 1 and room.variant == 0)
        boss = self.select(25, self.next(0x74B97F), 5, 0x74B97F, shape=1,
                           min_variant=0, max_variant=999,
                           required_doors=layout.rooms[1].required_doors)
        ultra = next(room for room in configs if room.type == 5 and room.variant == 1000)
        self.write(6, 6, start, 0x74BA14)
        self.write(6, 5, boss, 0x74BA64)
        self.write(6, 3, ultra, 0x74BAB4)
        self.descriptor(lambda: self.select(0, self.next(0x74BB72), 3, 0x74BB72))
        self.descriptor(lambda: self.select(0, self.next(0x74BC41), 22, 0x74BC41))
        self.descriptor(lambda: self.select(0, self.next(0x74BD10), 16, 0x74BD10))
        self.next(0x74BE48)
        private = XorShift(self.rng.seed, (3, 3, 26))
        private.stream = "shop_private"
        a = 1 + bool(options.shop_upgrade_mask & 1) + bool(options.shop_upgrade_mask & 4)
        b = 1 + bool(options.shop_upgrade_mask & 2) + bool(options.shop_upgrade_mask & 8)
        level = private.next() % a + private.next() % b
        self.descriptor(lambda: self.select(0, self.next(0x74BF71), 2, 0x74BF71, subtype=level))
        self.next(0x74BFE7)
        self.descriptor(lambda: self.select(0, self.next(0x74C077), 15, 0x74C077, subtype=1))
        return self.result(7, 0, options.mode)

    @staticmethod
    def layout_room_data(room, layout):
        config = room.extra.get("config")
        return {"index": room.index, "x": room.x, "y": room.y, "grid_index": room.y * 13 + room.x,
                "shape": room.shape, "direction": room.direction, "parent_x": room.px, "parent_y": room.py,
                "distance": room.distance, "dead_end": room in layout.dead_ends,
                "required_doors": room.required_doors, "invisible": room.invisible, "kind": room.kind,
                "quest_copy": bool(room.extra.get("quest_copy")), "why": room.extra.get("why"),
                "name": config.name if config else "", "flags": 0,
                "config": SpecialFloorGenerator.config_data(config)}

    def quest(self, options, resources):
        """0x0074a920/0x00749890: backwards path rebuilt from a native history record."""
        from dataclasses import replace
        from traced_floor import generate as generate_history

        # The native verification harness creates the predecessor with the quest
        # flag cleared, snapshots its boss/treasure descriptors, then restores RNG.
        history = generate_history(replace(options, game_flags=0), resources)
        previous_attempts = []
        for event in history.events:
            if event["name"] != "topology_attempt":
                continue
            previous_attempts.append([dict(room, grid_index=room["y"] * 13 + room["x"])
                                      for room in event["rooms"]])
        boss_history = [room for room in history.layout.rooms
                        if room.extra.get("why") in ("boss", "xl_boss")]
        treasure_history = [room for room in history.layout.rooms if room.extra.get("why") == "treasure"]

        self.initialize(options.run_seed, options.stage, options.stage_type)
        topology_seed = self.next(0x74AA4E)
        alternate = options.stage_type in (4, 5)
        absolute_stage = options.stage + int(alternate)
        target = 12 - absolute_stage + (2 if options.mode == 1 else 0)
        if len(boss_history) > 1:
            target += 6
        quest_subtype = (27, 29, 31)[(options.stage - 1) // 2] if alternate else (1, 4, 7)[(options.stage - 1) // 2]
        max_difficulty = 15 if options.mode == 1 else 10
        configs = self.library.candidates(36, type=1, min_difficulty=1, max_difficulty=max_difficulty)
        if len(configs) < 20:
            max_difficulty = 15
            configs = self.library.candidates(36, type=1, min_difficulty=1, max_difficulty=15)
        enabled_shapes = {config.shape for config in configs if config.subtype == quest_subtype}
        topology = TopologyGenerator(topology_seed, enabled_shapes)
        attempts = list(previous_attempts)

        for _ in range(100):
            layout = topology.create(target, 2)
            attempts.append([self.layout_room_data(room, layout) for room in layout.rooms])
            descriptors = []

            def append(room):
                data = self.layout_room_data(room, layout)
                data["index"] = len(descriptors)
                descriptors.append(data)

            success = True
            for source in reversed(boss_history):
                config = source.extra["config"]
                room = layout.take_dead_end(config.shape, config.doors, boss=True)
                if room is None:
                    success = False
                    break
                seed = self.next(0x749B4D)
                self._assign(layout, room, config, seed, "boss")
                append(room)
            if not success:
                continue
            for source in reversed(treasure_history):
                config = source.extra["config"]
                room = layout.take_dead_end(config.shape, config.doors)
                if room is None:
                    success = False
                    break
                seed = self.next(0x749D60)
                self._assign(layout, room, config, seed, "treasure")
                append(room)
            if not success:
                continue

            order = layout.non_dead_ends + layout.dead_ends
            for room in order:
                if room.kind not in ("normal", "start"):
                    continue
                is_start = room.distance == 0 and (room.x, room.y) == (6, 6)
                seed = self.next(0x749F45)
                config = self.select(36, seed, 1, 0x749F45, shape=room.shape,
                                     subtype=0 if is_start else quest_subtype,
                                     min_difficulty=0 if is_start else 1,
                                     max_difficulty=0 if is_start else max_difficulty,
                                     required_doors=room.required_doors)
                if config is None:
                    success = False
                    break
                self._assign(layout, room, config, seed, "backwards_start" if is_start else "backwards")
                append(room)
            if not success:
                continue

            self.descriptor(lambda: self.select(0, self.next(0x74A0AC), 3, 0x74A0AC))
            self.descriptor(lambda: self.select(0, self.next(0x74A16C), 22, 0x74A16C))
            self.descriptor(lambda: self.select(0, self.next(0x74A22C), 16, 0x74A22C))
            self.next(0x74A3DF)
            private = XorShift(self.rng.seed, (3, 3, 26))
            private.stream = "shop_private"
            a = 1 + bool(options.shop_upgrade_mask & 1) + bool(options.shop_upgrade_mask & 4)
            b = 1 + bool(options.shop_upgrade_mask & 2) + bool(options.shop_upgrade_mask & 8)
            level = private.next() % a + private.next() % b
            self.descriptor(lambda: self.select(0, self.next(0x74A4DD), 2, 0x74A4DD, subtype=level))
            self.next(0x74A54E)
            self.descriptor(lambda: self.select(0, self.next(0x74A5D4), 15, 0x74A5D4, subtype=1))

            topology_rooms = [self.layout_room_data(room, layout) for room in layout.rooms]
            cells = [{"x": room["x"] + dx, "y": room["y"] + dy, "room": room["index"]}
                     for room in topology_rooms for dx, dy in SHAPES.get(room["shape"], SHAPES[1])]
            return {"engine": "independent", "coverage": "独立任务支路：历史配置、1×1 拓扑与离屏 RNG",
                    "topology": {"rooms": topology_rooms, "cells": cells, "rng_after": topology.rng.seed},
                    "rooms": descriptors, "descriptor_rooms": descriptors, "attempts": attempts,
                    "events": self.events, "rng_events": self.rng_events,
                    "input": {"mode": options.mode, "stage": options.stage, "stage_type": options.stage_type},
                    "substitutions": [], "room_count": len(descriptors), "level_rng": self.rng.seed,
                    "history": {"bosses": len(boss_history), "treasures": len(treasure_history),
                                "attempt_count": len(previous_attempts)},
                    "history_events": history.events, "history_rng_events": history.rng_events}
        raise RuntimeError("quest floor generation did not converge in 100 attempts")

    def home(self, options):
        self.initialize(options.run_seed, 13, 0)
        self.next(0x755ED8)
        bedroom = self.select(35, self.next(0x75602B), 1, 0x75602B, shape=1, subtype=0)
        first_hall = self.select(35, self.next(0x756097), 1, 0x756097, shape=5, subtype=1)
        living = self.select(35, self.next(0x756103), 1, 0x756103, shape=4, subtype=3)
        second_hall = self.select(35, self.next(0x75616F), 1, 0x75616F, shape=5, subtype=1)
        mom = self.select(35, self.next(0x7561DB), 1, 0x7561DB, shape=1, subtype=2)
        closet = self.select(35, self.next(0x756247), 1, 0x756247, shape=2, subtype=10)
        self.write(6, 6, bedroom, 0x7562B1)
        self.write(6, 7, first_hall, 0x756301)
        self.write(5, 8, living, 0x756351)
        self.write(4, 7, second_hall, 0x7563AE)
        self.write(4, 6, mom, 0x7563FE)
        self.write(7, 7, closet, 0x75644E)
        self.descriptor(lambda: self.select(0, self.next(0x7564F2), 3, 0x7564F2))
        self.descriptor(lambda: self.select(0, self.next(0x7565C1), 22, 0x7565C1))
        self.descriptor(lambda: self.select(0, self.next(0x756697), 16, 0x756697))
        # The native tail performs one final descriptor RNG initialization after
        # the last off-grid selection; entity population is outside this map model.
        for site in (0x42CAF5, 0x42CB31, 0x42CB7A):
            self.next(site)
        return self.result(13, 0)

    def challenge44(self, options):
        """0x00758890 and 0x00757c10: five independently seeded partitions."""
        from boss import select_boss_config
        from floor import room_config_stage
        from seeds import BOSS_POOL_SHIFTS, boss_pool_seed

        self.initialize(options.run_seed, options.stage, options.stage_type)
        self.next(0x758908)
        rcs = room_config_stage(options.stage, options.stage_type)
        boss_seed = (options.pool_seeds or {}).get(
            rcs, boss_pool_seed(options.run_seed, rcs))
        boss_rng = XorShift(boss_seed, BOSS_POOL_SHIFTS)
        boss_rng.stream = f"boss_pool:{rcs}"
        boss_state = dict(
            seen=set(options.seen_bosses or ()),
            temporary=set(options.temporary_bosses or ()),
            persistent_mode=options.persistent_mode,
            local_coop_players=options.local_coop_players,
            unlock_overrides_blocked=options.unlock_overrides_blocked,
            boss_gate_51=options.boss_gate_51,
            boss_gate_6e=options.boss_gate_6e,
            boss_gate_8e=options.boss_gate_8e,
            matriarch_seed_effect=options.matriarch_seed_effect,
            challenge_id=options.challenge_id,
            daily_challenge_id=options.daily_challenge_id)
        attempts = []
        enabled_shapes = set(range(1, 13)) - {2, 3, 5, 7}
        shop_config = None

        for _outer_attempt in range(100):
            self.rooms = []
            shop_config = None
            blocked = set()
            succeeded = True
            for partition in range(5):
                topology_seed = self.next(0x757EF0)
                topology = TopologyGenerator(topology_seed, enabled_shapes)
                center = None
                for _center_attempt in range(80):
                    y = self.next(0x757F63) % 11 + 1
                    x = self.next(0x757FBD) % 11 + 1
                    probe = Layout(blocked)
                    if probe.fits(x, y, 1):
                        center = (x, y)
                        break
                if center is None:
                    succeeded = False
                    break
                x, y = center
                if partition < 2:
                    boss_id = self.boss_pools.select(
                        options.stage, options.stage_type, rcs, boss_rng, **boss_state)
                    config = select_boss_config(
                        self.library, boss_id, self.next(0x7580D9),
                        persistent_mode=options.persistent_mode,
                        local_coop_players=options.local_coop_players,
                        unlock_overrides_blocked=options.unlock_overrides_blocked,
                        all_achievements=options.all_achievements,
                        achievements=options.achievements)
                elif partition in (2, 3):
                    # 0x00835840 invokes 0x00835240 with subtype=-1. The
                    # wrapper's displayed subtype is not a filter in this path.
                    config = self.select(
                        rcs, self.next(0x7581A7), 4, 0x7581A7, fallback=True)
                else:
                    config = self.select(
                        rcs, self.next(0x758247), 2, 0x758247, fallback=True)
                if config is None:
                    succeeded = False
                    break
                self.write(x, y, config, 0x7582C8)
                if partition == 4:
                    shop_config = config
                # 0x00758300..0x0075834c calls 0x009c9410 for every absent
                # door on the fixed room before growing this partition.
                local_blocked = set(blocked)
                for slot in range(8):
                    if config.doors & (1 << slot):
                        continue
                    door = Layout.door_target(x, y, config.shape, slot)
                    if Layout.in_bounds(*door):
                        local_blocked.add(door)
                target = ((self.next(0x758477) & 3) + 3 if partition < 2
                          else self.next(0x7584CC) % 3 + 1)
                layout = topology.create(target, 0, start=(x, y, config.shape),
                                         blocked=local_blocked)
                attempts.append([self.layout_room_data(room, layout)
                                 for room in layout.rooms])
                # 0x009c9450 marks every cell containing or orthogonally
                # adjacent to this partition in the persistent outer grid.
                for room in layout.rooms:
                    for dx, dy in SHAPES[room.shape]:
                        rx, ry = room.x + dx, room.y + dy
                        for ox, oy in ((0, 0), (-1, 0), (0, -1), (1, 0), (0, 1)):
                            cell = (rx + ox, ry + oy)
                            if Layout.in_bounds(*cell):
                                blocked.add(cell)
                # 0x009c6ab0 returns non-dead-ends followed by dead-ends. The
                # fixed partition anchor is the first entry and is not selected
                # again; ordinary descriptors do not advance Level RNG on write.
                order = layout.non_dead_ends[1:] + layout.dead_ends
                for room in order:
                    seed = self.next(0x758604)
                    # 0x00758532..0x00758577 supplies the shape's complete
                    # native door mask, not the node's current neighbour mask.
                    shape_doors = 15 if room.shape in (1, 2, 3, 5, 7) else 95 if room.shape == 4 else 175 if room.shape == 6 else 255
                    ordinary = self.select(
                        rcs, seed, 1, 0x758604, shape=room.shape, subtype=0,
                        min_difficulty=1, max_difficulty=15,
                        required_doors=shape_doors)
                    if ordinary is None:
                        succeeded = False
                        break
                    self.write(room.x, room.y, ordinary, 0x758620, advance=False)
                if not succeeded:
                    break
            if succeeded:
                break
        else:
            raise RuntimeError("Challenge 44 partition generation did not converge")

        # 0x00758945..0x00758a06 retries the entrance until the same outer
        # occupancy query used by partition centres accepts the coordinate.
        while True:
            y = self.next(0x758985) % 11 + 1
            x = self.next(0x7589D9) % 11 + 1
            if Layout(blocked).fits(x, y, 1):
                break
        self.write(x, y, self.direct(0, 2), 0x758A88)
        self.descriptor(lambda: self.select(0, self.next(0x758B3D), 3, 0x758B3D))
        self.descriptor(lambda: self.select(0, self.next(0x758C0C), 22, 0x758C0C))
        self.descriptor(lambda: self.select(0, self.next(0x758CE2), 16, 0x758CE2))
        self.next(0x758E14)
        private = XorShift(self.rng.seed, (3, 3, 26))
        private.stream = "shop_private"
        a = 1 + bool(options.shop_upgrade_mask & 1) + bool(options.shop_upgrade_mask & 4)
        b = 1 + bool(options.shop_upgrade_mask & 2) + bool(options.shop_upgrade_mask & 8)
        def local_next(rng, site):
            before = rng.seed
            after = rng.next()
            self.rng_events.append({"stream": rng.stream, "site": site,
                                    "before": before, "after": after,
                                    "event_index": len(self.events)})
            return after

        query_level = (local_next(private, 0x758E54) % a
                       + local_next(private, 0x758EA2) % b)
        for site in (0x42CAF5, 0x42CB31, 0x42CB7A, 0x758F5C):
            local_next(private, site)
        self.select(0, private.seed, 2, 0x758F5C, subtype=query_level)
        # 0x00758fdb is the last Level write. Angel then uses a separate
        # descriptor-local (3,3,28) stream for three initializations and select.
        self.next(0x758FDB)
        angel = XorShift(self.rng.seed, (3, 3, 28))
        angel.stream = "angel_local"
        for site in (0x42CAF5, 0x42CB31, 0x42CB7A, 0x759090):
            before = angel.seed
            after = angel.next()
            self.rng_events.append({"stream": "angel_local", "site": site,
                                    "before": before, "after": after,
                                    "event_index": len(self.events)})
        self.select(0, angel.seed, 15, 0x759090, subtype=1)
        result = self.result(options.stage, options.stage_type, options.mode)
        result["attempts"] = attempts
        result["level_rng"] = self.rng.seed
        result["coverage"] = "独立 Challenge 44：五分区拓扑、Boss／宝箱／商店配置、出口与离屏 RNG"
        result["shop_trace"] = {
            "mask": options.shop_upgrade_mask, "a": a, "b": b,
            "coop": options.local_coop_players, "hard": options.hard,
            "base_level": shop_config.subtype, "rare_roll": 0,
            "selected_level": shop_config.subtype, "query_level": query_level,
            "specialized": True, "visible_shop_fixed": True}
        return result


def generate_special(options, resources):
    library = RoomLibrary(resources / "rooms")
    pools = BossPools(resources / "bosspools.xml")
    generator = SpecialFloorGenerator(library, pools)
    if options.challenge_id == 44:
        result = generator.challenge44(options)
    elif options.game_flags & 0x10000 and options.stage <= 6:
        result = generator.quest(options, resources)
    elif options.mode in (2, 3):
        if options.stage == 7:
            result = generator.ultra_greed(options)
        elif 1 <= options.stage <= 6:
            result = generator.greed(options)
        else:
            raise ValueError(f"Greed 的内部楼层 {options.stage} 不在 1–7 范围内")
    elif options.stage == 9:
        result = generator.blue_womb(options)
    elif options.stage == 13:
        result = generator.home(options)
    else:
        raise ValueError(f"尚未实现专用楼层 {options.stage}")
    current_room_grid = 85 if options.mode in (2, 3) and 1 <= options.stage <= 5 else None
    result["current_room_grid"] = current_room_grid
    if 146 in (options.trinkets or ()):
        for room in result["rooms"]:
            config = room.get("config")
            if (config and config["type"] == 4 and config["variant"] != 34 and not room.get("quest_copy")
                    and (current_room_grid is None or room["grid_index"] == current_room_grid)):
                room["flags"] = room.get("flags", 0) | 0x800
    return result
