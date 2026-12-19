"""JSON stdin/stdout bridge for the local floor-generation workbench.

The native engine executes the copied PE's original ordinary-floor call chain.
The independent engine runs the clean-room implementation for differential work.
No persistent server or external network access is required.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_floor import FloorRuntime, NativeInput
from seeds import string_to_seed, seed_to_string, stage_seed
from floor import FloorOptions, RT
from topology import SHAPES
from config import resources_dir, native_exe, binary_version
from traced_floor import generate as generate_python
from validation import validate as validate_request
from derived import derive_conditions, derived_comparison
from catalog import load_catalog


def integer(value, default=0):
    if value is None:
        return default
    if isinstance(value, str):
        return int(value, 0)
    return int(value)


def parse_seed(value):
    return validate_request({"seed": value, "curse_mode": "override"})["seed"]


def int_map(value):
    return {integer(key): integer(count) for key, count in (value or {}).items()}


def validate(request):
    return validate_request(request)


def inventory(request, key):
    def add_player(player, result):
        sources = [player.get(key)]
        if key == "items":
            # Negative startingitems use the innate-collectible path at
            # 0x007c6fad/0x00798460 but still satisfy possession queries.
            sources.append(player.get("innate_items"))
        for source in sources:
            for ident, count in int_map(source).items():
                result[ident] = result.get(ident, 0) + count
        return result

    if request.get("players"):
        result = {}
        for player in request["players"]:
            add_player(player, result)
        return result
    result = int_map(request.get(key))
    if key == "items":
        for ident, count in int_map(request.get("innate_items")).items():
            result[ident] = result.get(ident, 0) + count
    return result


def golden_ids(request):
    result = {integer(item) for item in request.get("golden_trinkets", [])}
    for player in request.get("players", []):
        second_slot = int_map(player.get("items")).get(139, 0) > 0 or int_map(player.get("items")).get(458, 0) > 0
        if player.get("trinket_slots"):
            result.update(slot & 0x7FFF for slot in player["trinket_slots"][:2 if second_slot else 1]
                          if slot & 0x8000)
        else:
            for ident, count in int_map(player.get("held_golden_trinket_counts", player.get("golden_trinket_counts"))).items():
                held = min(int_map(player.get("trinkets")).get(ident, 0), 2 if second_slot else 1)
                if min(count, held) > 0:
                    result.add(ident)
        result.update(ident for ident, count in int_map(player.get("golden_trinket_counts")).items() if count > 0)
        result.update(ident for ident, count in int_map(player.get("golden_trinket_history")).items() if count > 0)
    return result


def trinket_presence(request):
    result = {}
    for key in ("trinkets", "swallowed_trinkets", "trinket_history"):
        for ident, count in inventory(request, key).items():
            result[ident] = result.get(ident, 0) + count
    return result


def native_input(request, run_seed):
    request = validate_request(request)
    first = request["players"][0]
    return NativeInput(
        run_seed=run_seed, stage=request["stage"], stage_type=request["stage_type"],
        mode=request["mode"], challenge_id=request["challenge_id"],
        curse_mode=request.get("curse_mode", "auto"),
        curse_gate_50=bool(request.get("curse_gate_50", False)),
        curse_gate_6d=bool(request.get("curse_gate_6d", False)),
        curse_gate_2fc=integer(request.get("curse_gate_2fc", 0)),
        curse_roll_block=integer(request.get("curse_roll_block", 0)),
        level_curses=integer(request.get("level_curses", 0)),
        game_curses=integer(request.get("game_curses", 0)),
        game_flags=integer(request.get("game_flags", 0)),
        book_picked_up=bool(request.get("book_picked_up", False)),
        local_coop_players=len(request["players"]) - 1,
        character_id=first["character_id"],
        persistent_mode=integer(request.get("persistent_mode", 0)),
        unlock_overrides_blocked=bool(request.get("unlock_overrides_blocked", False)),
        boss_gate_51=bool(request.get("boss_gate_51", False)),
        boss_gate_6e=bool(request.get("boss_gate_6e", False)),
        boss_gate_8e=bool(request.get("boss_gate_8e", False)),
        shop_upgrade_mask=integer(request.get("shop_upgrade_mask", 0)),
        victory_laps=integer(request.get("victory_laps", 0)),
        treasure_rooms_skipped=integer(request.get("treasure_rooms_skipped", 0)),
        treasure_rooms_visited=integer(request.get("treasure_rooms_visited", 0)),
        planetarium_history_blocked=bool(request.get("planetarium_history_blocked", False)),
        golden_trinkets=golden_ids(request),
        max_hearts=first["max_hearts"], red_hearts=first["red_hearts"],
        black_hearts=first["black_hearts"], soul_hearts=first["soul_hearts"],
        coins=first["coins"], keys=first["keys"], bombs=first["bombs"],
        active_item_id=first["active_item_id"],
        seed_effects={integer(item) for item in request.get("seed_effects", [])} | ({6} if request.get("matriarch_seed_effect") else set()),
        seen_bosses={integer(item) for item in request.get("seen_bosses", [])},
        temporary_bosses={integer(item) for item in request.get("temporary_bosses", [])},
        miniboss_history=integer(request.get("miniboss_history", 0)),
        pool_seeds=int_map(request.get("pool_seeds")),
        all_achievements=bool(request.get("all_achievements", False)),
        planetarium_unlocked=bool(request.get("planetarium_unlocked", request.get("all_achievements", False))),
        strange_door_unlocked=bool(request.get("strange_door_unlocked", request.get("all_achievements", False))),
        forgotten_unlocked=bool(request.get("forgotten_unlocked", request.get("all_achievements", False))),
        achievements={integer(item) for item in request.get("achievements", [])},
        items=inventory(request, "items"), trinkets=inventory(request, "trinkets"),
        players=request["players"],
    )


def with_cells(rooms):
    cells = []
    for room in rooms:
        for dx, dy in SHAPES.get(room["shape"], SHAPES[1]):
            cells.append({"x": room["x"] + dx, "y": room["y"] + dy, "room": room["index"]})
    return cells


def descriptor_view(result, names):
    topology = {room["grid_index"]: room for room in result["topology"]["rooms"]}
    output = []
    seen = set()
    for descriptor in result["rooms"]:
        grid = descriptor["grid_index"]
        config = descriptor["config"]
        base = topology.get(grid)
        room = dict(base) if base else {}
        room.update(index=descriptor["index"], x=grid % 13, y=grid // 13,
                    grid_index=grid, config=config,
                    shape=config["shape"] if config else 1,
                    kind=RT.get(config["type"], str(config["type"])) if config else "normal",
                    name=config.get("name") or names.get((config["stage"], config["index"]), "") if config else "",
                    flags=descriptor["flags"],
                    invisible=bool(config and config["type"] in (7, 8, 29)))
        room.setdefault("direction", -1)
        room.setdefault("parent_x", -1)
        room.setdefault("parent_y", -1)
        room.setdefault("distance", 0)
        room.setdefault("dead_end", False)
        room.setdefault("required_doors", config["doors"] if config else 0)
        if (descriptor["index"] >= len(result["topology"]["rooms"])
                and result["input"]["stage"] == 4 and result["input"]["stage_type"] in (4, 5)
                and grid in (162, 136, 109, 96, 70, 72, 74, 61)):
            room["why"] = "quest_path"
        if grid in seen:
            room["quest_copy"] = True
        seen.add(grid)
        output.append(room)
    return output


def generate_native(request, run_seed, detailed=True, record_attempts=True):
    version = binary_version(native_exe())
    if not version.startswith("Repentance+"):
        raise ValueError(f"{version} 的原生地址表尚未实现；不会套用 Repentance+ 的地址。")
    runtime = FloorRuntime(native_input(request, run_seed), detailed=detailed, record_attempts=record_attempts)
    result = runtime.generate()
    names = {(room.stage, room.index): room.name for rooms in runtime.library.stages.values() for room in rooms}
    descriptors = {room["grid_index"]: room for room in result["rooms"]}
    for room in result["topology"]["rooms"]:
        descriptor = descriptors.get(room["grid_index"])
        config = descriptor and descriptor["config"]
        room["config"] = config
        room["kind"] = RT.get(config["type"], str(config["type"])) if config else "normal"
        room["name"] = config.get("name") or names.get((config["stage"], config["index"]), "") if config else ""
        room["flags"] = descriptor and descriptor["flags"]
    result["topology"]["cells"] = with_cells(result["topology"]["rooms"])
    result["descriptor_rooms"] = descriptor_view(result, names)
    result["attempts"] = [event["topology"] for event in result["events"]
                          if event["name"] == "GenerateTopology" and event["phase"] == "return"]
    result["engine"] = "native"
    result["coverage"] = (f"原生 x86 入口 0x{result['generator_entry']:08X}；实体／掉落物为边界替代，"
                          "专用分派不代表独立 Python 已覆盖")
    result["binary"] = {
        "version": version,
        "sha256": hashlib.sha256(native_exe().read_bytes()).hexdigest().upper(),
    }
    return result


def generate_independent(request, run_seed):
    request = validate_request(request)
    stage, stage_type = request["stage"], request["stage_type"]
    first = request["players"][0]
    options = FloorOptions(0, stage=stage, stage_type=stage_type, run_seed=run_seed,
                           mode=request["mode"], hard=request["mode"] == 1,
                           curse=integer(request.get("level_curses", 0)),
                           curse_gate_50=bool(request.get("curse_gate_50", False)),
                           curse_gate_6d=bool(request.get("curse_gate_6d", False)),
                           game_flags=integer(request.get("game_flags", 0)),
                           book_picked_up=bool(request.get("book_picked_up", False)),
                           matriarch_seed_effect=bool(request.get("matriarch_seed_effect", 6 in {
                               integer(item) for item in request.get("seed_effects", [])})),
                           xl_seed_effect=(request["challenge_id"] == 21 or 57 in {
                               integer(item) for item in request.get("seed_effects", [])}),
                           daily_challenge_id=integer(request.get("curse_roll_block", 0)),
                           challenge_id=integer(request.get("challenge_id", 0)),
                           challenge_player_type=load_catalog()["challenges"][str(request["challenge_id"])].get("player_type", 0)
                           if request["challenge_id"] else 0,
                           room_filter=set(load_catalog()["challenges"][str(request["challenge_id"])].get("room_filter", []))
                           if request["challenge_id"] else set(),
                           luna=inventory(request, "items").get(589, 0) > 0,
                           knife_piece_1=inventory(request, "items").get(626, 0) > 0,
                           voodoo_head=inventory(request, "items").get(599, 0) > 0,
                           fragmented_card=trinket_presence(request).get(102, 0) > 0,
                           coins=first["coins"], keys=first["keys"],
                           full_health=first["red_hearts"] >= first["max_hearts"],
                           low_health=first["red_hearts"] < first["max_hearts"],
                           victory_laps=integer(request.get("victory_laps", 0)),
                           planetarium_unlocked=bool(request.get("planetarium_unlocked", request.get("all_achievements", False))),
                           strange_door_unlocked=bool(request.get("strange_door_unlocked", request.get("all_achievements", False))),
                           forgotten_unlocked=bool(request.get("forgotten_unlocked", request.get("all_achievements", False))),
                           treasure_rooms_skipped=integer(request.get("treasure_rooms_skipped", 0)),
                           treasure_rooms_visited=integer(request.get("treasure_rooms_visited", 0)),
                           planetarium_history_blocked=bool(request.get("planetarium_history_blocked", False)),
                           collectibles={ident for ident, count in inventory(request, "items").items() if count > 0},
                           trinkets={ident for ident, count in trinket_presence(request).items() if count > 0},
                           trinket_counts={ident: sum(FloorRuntime._trinket_count(player, ident)
                                                      for player in request["players"])
                                           for ident in (82, 112)},
                           golden_trinkets=golden_ids(request),
                           all_achievements=bool(request.get("all_achievements", False)),
                           achievements={integer(item) for item in request.get("achievements", [])},
                           shop_upgrade_mask=integer(request.get("shop_upgrade_mask", 0)),
                           shop_trinket_83=sum(FloorRuntime._trinket_count(player, 83) for player in request["players"]),
                           shop_trinket_161=sum(FloorRuntime._trinket_count(player, 161) for player in request["players"]),
                           shop_trinket_155=sum(FloorRuntime._trinket_count(player, 155) for player in request["players"]),
                           shop_active_33=any(player["active_item_id"] == 33 for player in request["players"]),
                           local_coop_players=len(request["players"]) - 1,
                           persistent_mode=integer(request.get("persistent_mode", 0)),
                           unlock_overrides_blocked=bool(request.get("unlock_overrides_blocked", False)),
                           boss_gate_51=bool(request.get("boss_gate_51", False)),
                           boss_gate_6e=bool(request.get("boss_gate_6e", False)),
                           boss_gate_8e=bool(request.get("boss_gate_8e", False)),
                           seen_bosses={integer(item) for item in request.get("seen_bosses", [])},
                           temporary_bosses={integer(item) for item in request.get("temporary_bosses", [])},
                           miniboss_history=integer(request.get("miniboss_history", 0)),
                           pool_seeds=int_map(request.get("pool_seeds")))
    if (options.challenge_id == 44 or stage in (9, 13) or request["mode"] in (2, 3)
            or (options.game_flags & 0x10000 and stage <= 6)):
        from special_floor import generate_special
        return generate_special(options, resources_dir())
    result = generate_python(options, resources_dir())
    rooms = []
    for room in [*result.layout.rooms, *getattr(result.layout, "extra_descriptors", []),
                 *getattr(result.layout, "quest_rooms", [])]:
        config = room.extra.get("config")
        rooms.append({"index": room.index, "x": room.x, "y": room.y,
                      "grid_index": room.y * 13 + room.x, "shape": room.shape,
                      "direction": room.direction, "parent_x": room.px, "parent_y": room.py,
                      "distance": room.distance, "dead_end": room in result.layout.dead_ends,
                      "required_doors": room.required_doors,
                      "invisible": room.invisible, "kind": room.kind,
                      "flags": room.extra.get("flags", 0),
                      "quest_copy": bool(room.extra.get("quest_copy")),
                      "why": room.extra.get("why"),
                      "name": config.name if config else "",
                      "config": None if config is None else {
                          "stage": config.stage, "index": config.index, "type": config.type,
                          "variant": config.variant, "subtype": config.subtype,
                          "shape": config.shape, "doors": config.doors}})
    attempts = [event["rooms"] for event in result.events if event["name"] == "topology_attempt"]
    for attempt in attempts:
        for room in attempt:
            room["grid_index"] = room["y"] * 13 + room["x"]
    base_rooms = rooms[:len(result.layout.rooms)]
    return {"engine": "independent", "coverage": "独立 Python 生成；专用分派与非地图玩法效果以验证范围为准",
            "topology": {"rooms": base_rooms, "cells": with_cells(base_rooms), "rng_after": result.final_stage_seed},
            "rooms": rooms, "descriptor_rooms": rooms, "attempts": attempts,
            "events": result.events, "rng_events": result.rng_events,
            "shop_trace": getattr(result.layout, "shop_trace", None),
            "miniboss_history": result.miniboss_history,
            "input": {"mode": integer(request.get("mode", 0)), "stage": stage, "stage_type": stage_type,
                      "miniboss_history": options.miniboss_history},
            "substitutions": [], "room_count": len(rooms)}


def generate_pipeline(request, native_detailed=False):
    """Independent generation first; native execution is verification, never a mode selector."""
    request = validate_request(request)
    if request.get("seed_effects"):
        from seed_catalog import seed_catalog
        if not seed_catalog(request["seed_effects"])["selected_valid"]:
            raise ValueError("彩蛋组合未通过原生禁用／加入检查；请移除冲突项")
    run_seed = request["seed"]
    independent = generate_independent(request, run_seed)
    independent["curse_mask"] = request.get("level_curses", 0)
    native, verification = None, {"generation": "independent", "native_role": "verification"}
    try:
        native = generate_native(request, run_seed, detailed=native_detailed, record_attempts=True)
        from verify_floor_diff import compare
        comparison = compare(native, independent)
        verification.update(status="matched" if comparison["match"] else "mismatch", comparison=comparison)
    except FileNotFoundError as error:
        verification.update(status="unavailable", reason=str(error))
    except Exception as error:
        verification.update(status="error", reason=f"{type(error).__name__}: {error}")
    derived = derive_conditions(request)
    derived.update(derived_comparison(independent, native))
    return {"independent": independent, "native": native, "verification": verification, "derived": derived,
            "run_seed": run_seed, "seed_text": request["seed_text"], "stage_seed": request["stage_seed"],
            "floor_name": request["floor_name"], "conditions": request}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=("native", "independent", "both"), default="both",
                        help="Internal differential testing; the web application always uses both.")
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args()
    request = json.load(sys.stdin)
    try:
        if args.engine == "both":
            result = generate_pipeline(request)
        else:
            request = validate_request(request)
            run_seed = request["seed"]
            result = generate_independent(request, run_seed) if args.engine == "independent" else generate_native(request, run_seed)
            result.update(run_seed=run_seed, seed_text=request["seed_text"], stage_seed=request["stage_seed"])
        json.dump(result, sys.stdout, indent=2 if args.pretty else None)
    except Exception as error:
        json.dump({"error": str(error), "type": type(error).__name__}, sys.stdout)
        sys.exit(2)


if __name__ == "__main__":
    main()
