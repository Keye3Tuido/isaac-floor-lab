"""Curse initialization recovered from Level::Init at 0x0074c87a..0x0074cbb7.

Raw gates whose game-facing names are not yet established remain explicit inputs.
Mod callbacks are outside this baseline; no fake callback result is inferred.
"""
from topology import XorShift
from seeds import stage_seed

# Jump table 0x0074d96c: Labyrinth, Lost, Darkness, Unknown, Maze, Blind.
CURSE_BITS = (2, 4, 1, 8, 32, 64)


def infer_curses(request):
    stage = request["stage"]
    mode = request["mode"]
    challenge = request.get("challenge_id", 0)
    extra_players = len(request.get("players", [{}])) - 1
    rng = XorShift(stage_seed(request["seed"], stage, request["stage_type"]), (5, 9, 7))
    preamble = [rng.next(), rng.next()]
    denominator = 80 if mode != 1 else 40
    if request.get("curse_gate_50", False):
        denominator = 30 if mode != 1 else 20
    gate_6d = bool(request.get("curse_gate_6d", False))
    if gate_6d:
        denominator = 10 if mode != 1 else 6
    if request.get("curse_gate_2fc", 0) > 0 or extra_players > 0:
        denominator = 5 if mode != 1 else 3
    if stage == 1 and not gate_6d and not (request.get("persistent_mode", 0) == 2
                                          and extra_players == 0 and not request.get("unlock_overrides_blocked", False)):
        denominator = 0
    if stage == 13 or (stage <= 6 and request.get("game_flags", 0) & 0x10000):
        denominator = 0
    trace = [{"step": "level_preamble", "values": preamble}, {"step": "chance_denominator", "value": denominator}]
    mask = 0
    if denominator > 0 and 260 not in request.get("items", {}) and request.get("curse_roll_block", 0) != 18:
        chance = rng.next()
        trace.append({"step": "curse_chance", "value": chance, "remainder": chance % denominator})
        if chance % denominator == 0:
            selector = rng.next()
            slot = selector % 6
            mask = CURSE_BITS[slot]
            trace.append({"step": "curse_slot", "value": selector, "slot": slot})
    if mask & 2 and not (stage % 2 == 1 and stage < 8 and mode < 2 and challenge != 44):
        mask &= ~2
    if mode >= 2 or challenge == 44:
        mask &= ~(4 | 32)
    if request.get("curse_roll_block", 0) == 37:
        mask |= 0x4C
    if challenge:
        from catalog import load_catalog
        data = load_catalog()["challenges"][str(challenge)]
        mask |= data["get_curse"]
        mask &= ~data["curse_filter"]
    # Challenge 21 enables XL through seed effect 57 in the generation query;
    # it is not a Level+0x0c Labyrinth curse bit. Forced challenge curses are
    # merged before the same floor-parity filter: odd chapters below Womb can
    # retain Labyrinth, but even floors remove it (Challenge 44 is separate).
    if challenge == 44 or not (stage % 2 == 1 and stage < 8 and mode < 2):
        mask &= ~2
    if stage == 9 or request.get("victory_laps", 0) >= 3:
        mask &= ~1
    trace.append({"step": "final_level_curses", "value": mask})
    return mask, trace
