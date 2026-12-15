"""Boss-pool and boss-room selection from bosspools.xml and 0x004235d0/0x00740a00."""
from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET

try:
    from .room_config import RoomLibrary, F32
    from .topology import XorShift
except ImportError:
    from room_config import RoomLibrary, F32
    from topology import XorShift


class BossPools:
    def __init__(self, path: Path):
        text = path.read_text(encoding="utf-8")
        if text.rstrip().endswith("</pool>"):
            text = text.rstrip()[:-len("</pool>")] + "</bosspools>"
        root = ET.fromstring(text)
        self.pools = {}
        self.double_trouble = {}
        for pool in root.findall("pool"):
            name = pool.attrib["name"]
            self.pools[name] = [(int(b.attrib["id"]), float(b.attrib.get("weight", "1"))) for b in pool.findall("boss")]
            if "doubletrouble" in pool.attrib:
                self.double_trouble[name] = int(pool.attrib["doubletrouble"])

    @staticmethod
    def _record(boss_id, temporary):
        if temporary is not None and boss_id >= 0:
            temporary.add(boss_id)
        return boss_id

    @staticmethod
    def _weighted(entries, rng, seen=(), temporary=()):
        # 0x004233c0: target remapping on unavailable entries, not simple skipping.
        total = F32(sum(weight for _id, weight in entries))
        target = F32(F32(F32(rng.next()) * 2.3283061589829401e-10) * total)
        for _retry in range(10):
            current = F32(0.0)
            remapped = False
            for boss_id, weight in entries:
                current = F32(current + weight)
                if not target < current:
                    continue
                if boss_id not in seen and boss_id not in temporary:
                    return boss_id
                # The native routine remaps even when the original target was
                # above this entry; all three operations are float32.
                current = F32(current - target)
                current = F32(current / weight)
                target = F32(current * total)
                remapped = True
                break
            if not remapped:
                # Reaching the end of the list also consumes one retry.
                continue
        for boss_id, _weight in entries:
            if boss_id not in seen and boss_id not in temporary:
                return boss_id
        return None

    def select(self, stage, stage_type, rcs, rng: XorShift, everything_unlocked=None,
               matriarch_seed_effect=False, difficulty=None, seen=None, temporary=None,
               persistent_mode=0, local_coop_players=0, unlock_overrides_blocked=False,
               boss_gate_51=False, boss_gate_6e=False, boss_gate_8e=False,
               challenge_id=0, daily_challenge_id=0, has_achievement=None):
        """Translate 0x004235d0, including its non-obvious early-return order.

        difficulty/everything_unlocked are retained for old low-level callers;
        new floor callers must provide the actual persistent state explicitly.
        """
        seen = set() if seen is None else seen
        temporary = set() if temporary is None else temporary
        persistent_mode = difficulty if persistent_mode is None else persistent_mode
        persistent_mode = (2 if everything_unlocked else 0) if difficulty is not None else persistent_mode
        if challenge_id == 32:
            return 30
        # Game+0x26adc is the daily-run ruleset, distinct from the ordinary
        # challenge at Game+0x26594. Daily ruleset 13 uses this fixed table;
        # stage 6 deliberately falls through to the ordinary Mom branch.
        if daily_challenge_id == 13:
            fixed_daily = {1: 60, 2: 43, 3: 50, 4: 23, 5: 51, 7: 15}
            if stage in fixed_daily:
                return fixed_daily[stage]
        alt = stage_type in (4, 5)
        # The alternate-path jump table is reached before the normal fixed bosses.
        if alt:
            fixed_alt = {6: 89, 8: 88, 10: 40, 11: 40, 12: 70}
            if stage in fixed_alt:
                return fixed_alt[stage]
        if stage == 6:
            return 6
        if stage == 8:
            overrides = (boss_gate_6e or persistent_mode == 2 or local_coop_players > 0
                         or unlock_overrides_blocked)
            return 25 if overrides else 8
        if stage == 9:
            return 63
        if stage == 10:
            return 24 if stage_type != 1 else 39
        if stage == 11:
            return 54 if stage_type != 1 else 40
        if stage == 12:
            return 70

        stage_names = {
            1: "basement", 2: "cellar", 3: "burning basement", 4: "caves", 5: "catacombs",
            6: "flooded caves", 7: "depths", 8: "necropolis", 9: "dank depths", 10: "womb",
            11: "utero", 12: "scarred womb", 27: "downpour", 28: "dross", 29: "mines",
            30: "ashpit", 31: "mausoleum", 32: "gehenna", 33: "corpse",
        }
        pool_name = stage_names.get(rcs, "")

        # Seven consecutive pool-local calls precede all generic special encounters.
        rolls = [rng.next() for _ in range(7)]
        # 0x004237f3..0x00423823: mode 2 alone is not an override.
        overrides = (not (rolls[0] & 1) and (boss_gate_8e or (persistent_mode == 2
                     and (local_coop_players > 0 or unlock_overrides_blocked))))
        # 0x00423842..0x00423872: achievement gate 51 enables this branch
        # directly. The alternative is the isolated mode-2 online state. Roll 0
        # only computes the later override; it is not a special-boss gate.
        special_unlock = (boss_gate_51 or (persistent_mode == 2
                          and not local_coop_players and not unlock_overrides_blocked))
        if (rolls[1] % 10 == 0 and special_unlock
                and stage in (1, 3, 5, 7) and not alt):
            candidate = 22 if rolls[2] % 10 == 0 else {1: 9, 3: 10, 5: 11, 7: 12}[stage]
            # 0x00422440 checks both permanent and temporary history.
            if candidate not in seen and candidate not in temporary:
                if stage == 7 and overrides:
                    # 0x0042398f..0x004239ba records both ids and returns 38.
                    temporary.add(12)
                    return self._record(38, temporary)
                return self._record(candidate, temporary)

        # 0x004239ea..0x00423a20: no denominator exists for stage 1 or 2,
        # even when that room-config stage has a Double Trouble pool.
        denominator = 1 if challenge_id == 34 else 50 if stage in (3, 4) else 25 if stage == 5 else 40 if stage == 7 else None
        if pool_name in self.double_trouble and denominator is not None and rolls[3] % denominator == 0:
            return -self.double_trouble[pool_name]
        if (rolls[5] % 10 == 0 and not alt and matriarch_seed_effect
                and 23 not in seen and 23 not in temporary):
            return self._record(23, temporary)

        # 0x00423a82..0x00423b9d: retries advance only the saved local RNG.
        # An empty native pool is not replaced with Basement: after ten empty
        # weighted passes the original returns its literal fallback boss 1.
        entries = self.pools.get(pool_name, [])
        working = rng.clone()
        working.stream = rng.stream + ":snapshot"
        for _ in range(10):
            boss_id = self._weighted(entries, working, seen, temporary)
            if boss_id is None:
                # Native failure clears both histories for the entire pool.
                for other_id, _weight in entries:
                    seen.discard(other_id)
                    temporary.discard(other_id)
                continue
            if boss_id == 74 and challenge_id == 36:
                continue
            return self._record(boss_id, temporary)
        return 1


def select_boss_config(library: RoomLibrary, boss_id, seed, persistent_mode=0,
                       local_coop_players=0, unlock_overrides_blocked=False,
                       all_achievements=False, achievements=None):
    private = XorShift(seed, (5, 15, 17))
    if boss_id < 0:
        base = -boss_id
        achievements = set(achievements or ())
        override = persistent_mode == 2 and (local_coop_players > 0 or unlock_overrides_blocked)
        rules = ((16, (20,)), (17, (21,)), (18, (19,)), (68, (42,)),
                 (346, tuple(range(57, 67))), (347, tuple(range(67, 73))))
        for _ in range(50):
            config = library.select(0, private.next(), type=5, min_variant=base,
                                    max_variant=base + 49, min_difficulty=1, max_difficulty=10)
            if config is None:
                continue
            # 0x00740a5e..0x00740b83: locked boss variants are retried with a
            # fresh private value. Online override mode bypasses these checks.
            blocked = False
            for achievement, subtypes in rules:
                if not override and not all_achievements and achievement not in achievements and config.subtype in subtypes:
                    blocked = True
                    break
            if not blocked:
                return config
        return None
    for _ in range(50):
        config = library.select(0, private.next(), type=5, subtype=boss_id,
                                min_difficulty=1, max_difficulty=10)
        if config is None:
            return None
        if not (3700 <= config.variant < 3850):
            return config
    return None
