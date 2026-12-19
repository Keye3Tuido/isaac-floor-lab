"""Replay generated mini-boss history along an explicit run-floor route.

The native Game+0x26558 bitmap changes when a mini-boss descriptor is placed,
including placements in topology attempts that are later rejected. Replay thus
uses the independent generator's assignment events, not only its final map.
"""
from __future__ import annotations

import copy

from boss_history import build_boss_history, previous_floors
from console_stage import console_stage, parse_console_stage


MINIBOSS_NAMES = {
    0: "Sloth", 1: "Lust", 2: "Wrath", 3: "Gluttony", 5: "Envy", 6: "Pride",
    7: "Super Sloth", 8: "Super Lust", 9: "Super Wrath", 10: "Super Gluttony",
    12: "Super Envy", 13: "Super Pride", 14: "Ultra Pride",
}
# Canonical manual selectors for the seven writable history bits.
BIT_SELECTORS = {9: 9, 10: 10, 11: 8, 12: 7, 13: 12, 14: 13, 32: 14}
HISTORY_MASK = 0x100007E00


def history_route(request):
    """Return validated (stage, stage_type) pairs in actual visit order."""
    raw = request.get("history_route", None)
    if raw is None:
        return previous_floors(request["stage"], request["stage_type"])
    if not isinstance(raw, list) or len(raw) > 12:
        raise ValueError("历史路线必须是最多 12 个控制台楼层编号组成的列表")
    route = []
    previous_stage = 0
    for code in raw:
        stage, stage_type = parse_console_stage(code)
        if stage >= request["stage"]:
            raise ValueError(f"历史楼层 {code} 必须早于当前楼层 {console_stage(request['stage'], request['stage_type'])}")
        if stage <= previous_stage:
            raise ValueError("历史路线必须按楼层递增，且同一层不能重复出现；改道请直接输入实际访问顺序")
        previous_stage = stage
        route.append((stage, stage_type))
    return route


def normalized_route(request):
    return [console_stage(stage, stage_type) for stage, stage_type in history_route(request)]


def canonical_selectors(mask):
    return [selector for bit, selector in sorted(BIT_SELECTORS.items()) if mask & (1 << bit)]


def replay_miniboss_history(request):
    """Generate prior floors independently and return their accumulated state."""
    # Imported lazily: generation_service imports validation, which invokes this
    # replay only after both modules have finished loading.
    from generation_service import generate_independent

    route = history_route(request)
    boss_history = build_boss_history(request)
    mask = 0
    seen_bosses = set()
    floors = []
    for stage, stage_type in route:
        code = console_stage(stage, stage_type)
        prior = copy.deepcopy(request)
        prior.update({
            "stage": stage, "stage_type": stage_type, "floor_code": code,
            "history_route": [], "miniboss_history_mode": "override",
            "seen_minibosses": [], "_miniboss_history_mask": mask,
            "_miniboss_history_replayed": False,
            "seen_bosses": sorted(seen_bosses), "temporary_bosses": [],
        })
        # Boss history belongs to the target floor's reconstruction. Supplying
        # it again while generating a predecessor would recurse into replay.
        prior.pop("boss_history", None)
        prior.pop("miniboss_history_replay", None)
        prior.pop("miniboss_history", None)
        # The current floor's quest flag is not evidence that every predecessor
        # used the same quest state. Keep the ordinary predecessor path here.
        prior["quest_path"] = False
        prior["game_flags"] = prior.get("game_flags", 0) & ~0x10000
        generated = generate_independent(prior, request["seed"])
        input_mask = mask
        mask = generated.get("miniboss_history", mask)
        subtypes = sorted({
            event["config"]["subtype"]
            for event in generated.get("events", [])
            if event.get("name") == "assign_room" and event.get("why") == "miniboss"
            and event.get("config")
        })
        floors.append({
            "stage": stage, "stage_type": stage_type, "code": code,
            "input_mask": input_mask, "output_mask": mask,
            "added_mask": mask & ~input_mask,
            "subtypes": subtypes,
            "names": [MINIBOSS_NAMES.get(subtype, f"subtype {subtype}") for subtype in subtypes],
        })
        seen_bosses.update(boss_history["history"].get(str(stage), []))
    return {
        "mode": "auto", "route": [console_stage(stage, stage_type) for stage, stage_type in route],
        "input_mask": mask, "seen_minibosses": canonical_selectors(mask), "floors": floors,
        "assumption": "按实际路线逐层独立重放，并累计所有成功放置事件（含后来失败的拓扑尝试）；先前楼层暂用当前道具、解锁、资源与诅咒模式，整局临时拾取和逐层状态变化仍需手动覆盖。",
    }
