"""Non-invasive tracing wrappers around the independent floor implementation."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import sys

try:
    from .floor import FloorGenerator
    from .room_config import RoomLibrary
    from .boss import BossPools
    from .topology import XorShift
except ImportError:
    from floor import FloorGenerator
    from room_config import RoomLibrary
    from boss import BossPools
    from topology import XorShift


class TracedFloorGenerator(FloorGenerator):
    def __init__(self, library, boss_pools):
        super().__init__(library, boss_pools)
        self.events = []
        self.rng_events = []
        self.sequence = 0

    def emit(self, name, **fields):
        self.events.append({"sequence": self.sequence, "name": name, **fields})
        self.sequence += 1

    @staticmethod
    def config_id(config):
        if config is None:
            return None
        return {"stage": config.stage, "index": config.index, "type": config.type,
                "variant": config.variant, "subtype": config.subtype,
                "shape": config.shape, "doors": config.doors, "weight": config.weight}

    def generate(self, options):
        self.events = []
        self.rng_events = []
        self.sequence = 0
        serialized = asdict(options)
        for key, value in tuple(serialized.items()):
            if isinstance(value, (set, frozenset)):
                serialized[key] = sorted(value)
        def record(rng, before, after, call):
            self.rng_events.append({"stream": rng.stream, "before": before, "after": after,
                                    "call": call, "event_index": len(self.events)})
        XorShift.listeners.append(record)
        try:
            self.emit("input", options=serialized)
            result = super().generate(options)
            self.emit("generated", attempts=result.attempts, target_rooms=result.target_rooms,
                      min_dead_ends=result.min_dead_ends, generator_seed=result.generator_seed,
                      final_stage_seed=result.final_stage_seed)
        finally:
            XorShift.listeners.remove(record)
        result.events = self.events
        result.rng_events = self.rng_events
        return result

    def _create_topology(self, topology, target, min_dead_ends):
        level_rng = getattr(self, "_level_rng", None)
        boss_rng = getattr(self, "_boss_rng", None)
        layout = super()._create_topology(topology, target, min_dead_ends)
        self.emit("topology_attempt", target=target, min_dead_ends=min_dead_ends,
                  topology_seed=topology.rng.seed,
                  level_seed=level_rng.seed if level_rng else None,
                  boss_seed=boss_rng.seed if boss_rng else None,
                  dead_ends=[room.index for room in layout.dead_ends],
                  rooms=[{"index": room.index, "x": room.x, "y": room.y, "shape": room.shape,
                          "parent_x": room.px, "parent_y": room.py, "direction": room.direction,
                          "distance": room.distance, "required_doors": room.required_doors,
                          "dead_end": room in layout.dead_ends}
                         for room in layout.rooms])
        return layout

    def _post_topology(self, layout, topology, level_rng, boss_rng, init):
        self._level_rng, self._boss_rng = level_rng, boss_rng
        layout.secret_candidate_trace = []
        layout.resize_trace = []
        layout.quest_trace = []
        accepted = super()._post_topology(layout, topology, level_rng, boss_rng, init)
        self.emit("post_topology_result", accepted=accepted, fail_step=self.fail_step,
                  level_seed=level_rng.seed, boss_seed=boss_rng.seed,
                  resize_trace=layout.resize_trace, quest_trace=layout.quest_trace)
        return accepted

    def _select(self, stage, seed, room_type, subtype=-1, shape=13, min_variant=0,
                max_variant=0xFFFFFFFF, min_difficulty=1, max_difficulty=10,
                required_doors=0, reduce_weight=True, shifts=(1, 21, 20), fallback=False,
                fallback_stage=0):
        config = super()._select(stage, seed, room_type, subtype, shape, min_variant, max_variant,
                                 min_difficulty, max_difficulty, required_doors, reduce_weight,
                                 shifts, fallback, fallback_stage=fallback_stage)
        diagnostic = {}
        if room_type == 1 and subtype == 1:
            candidates = self.library.candidates(stage, type=room_type, shape=shape,
                min_variant=min_variant, max_variant=max_variant,
                min_difficulty=min_difficulty, max_difficulty=max_difficulty,
                required_doors=required_doors, subtype=subtype)
            diagnostic = {"candidate_count": len(candidates),
                          "candidates": [(room.index, room.difficulty, room.doors, room.weight)
                                         for room in candidates]}
        self.emit("select_room_config", stage=stage, seed=seed, type=room_type, subtype=subtype,
                  shape=shape, min_variant=min_variant, max_variant=max_variant,
                  min_difficulty=min_difficulty, max_difficulty=max_difficulty,
                  required_doors=required_doors, reduce_weight=reduce_weight, shifts=shifts,
                  config=self.config_id(config), **diagnostic)
        return config

    def _place_secret(self, layout, blacklist):
        before = layout._secret_rng.seed
        room = super()._place_secret(layout, blacklist)
        self.emit("place_secret", room=None if room is None else {"x": room.x, "y": room.y},
                  seed_before=before, seed_after=layout._secret_rng.seed,
                  candidates=layout.secret_candidate_trace)
        return room

    def _planetarium_roll(self, chance, roll):
        accepted = super()._planetarium_roll(chance, roll)
        self.emit("planetarium_roll", chance=chance, roll=roll, accepted=accepted)
        return accepted

    @staticmethod
    def _ultra_blacklist(layout, assigned):
        result = FloorGenerator._ultra_blacklist(layout, assigned)
        layout.ultra_blacklist_debug = sorted(y * 13 + x for x, y in result)
        return result

    def _place_ultra(self, layout, topology, assigned):
        before = topology.rng.seed
        layout.ultra_candidate_trace = []
        layout.ultra_roll_trace = []
        layout.ultra_blacklist_entries = []
        room = super()._place_ultra(layout, topology, assigned)
        self.emit("place_ultra", room=None if room is None else {"x": room.x, "y": room.y},
                  seed_before=before, seed_after=topology.rng.seed,
                  rolls=layout.ultra_roll_trace, candidates=layout.ultra_candidate_trace,
                  blacklist_entries=layout.ultra_blacklist_entries,
                  blacklist=getattr(layout, "ultra_blacklist_debug", []))
        return room


class LoggingFloorGenerator(TracedFloorGenerator):
    @staticmethod
    def _secret_blacklist(layout, assigned, dark_room_start):
        result = FloorGenerator._secret_blacklist(layout, assigned, dark_room_start)
        layout.secret_blacklist_debug = sorted(result)
        return result

    def _assign(self, layout, room, config, seed, why=None):
        FloorGenerator._assign(layout, room, config, seed, why)
        self.emit("assign_room", x=room.x, y=room.y, shape=room.shape, kind=room.kind,
                  seed=seed, why=why, config=self.config_id(config))


def generate(options, resource_root: Path):
    generator = LoggingFloorGenerator(RoomLibrary(resource_root / "rooms"),
                                      BossPools(resource_root / "bosspools.xml"))
    return generator.generate(options)
