"""Validate user-facing conditions before either generation engine is invoked."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
sys.path.insert(0, str(ROOT / "analysis"))
from seeds import string_to_seed, seed_to_string, stage_seed
from catalog import load_catalog
from console_stage import console_stage, parse_console_stage

FLOOR_NAMES = {
    (9, 0): "Blue Womb", (10, 0): "Sheol", (10, 1): "Cathedral",
    (11, 0): "Dark Room", (11, 1): "Chest", (12, 0): "The Void", (13, 0): "Home",
}
CHAPTERS = {
    1: ("Basement", "Cellar", "Burning Basement", "Downpour", "Dross"),
    3: ("Caves", "Catacombs", "Flooded Caves", "Mines", "Ashpit"),
    5: ("Depths", "Necropolis", "Dank Depths", "Mausoleum", "Gehenna"),
    7: ("Womb", "Utero", "Scarred Womb", "Corpse", "Corpse"),
}


def floor_name(stage, stage_type):
    if stage in range(1, 9) and console_stage(stage, stage_type) is not None:
        return f"{CHAPTERS[stage - (stage % 2 == 0)][(0, 1, 2, 4, 5).index(stage_type)]} {'I' * (1 if stage % 2 else 2)}"
    return FLOOR_NAMES.get((stage, stage_type), f"内部楼层 {stage} / 类型 {stage_type}")


def floors():
    output = []
    for stage in range(1, 14):
        for stage_type in (0, 1, 2, 3, 4, 5):
            if stage_type and stage not in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11):
                continue
            name = floor_name(stage, stage_type)
            if "内部楼层" in name:
                name = f"内部实验 {stage}:{stage_type}"
            code = console_stage(stage, stage_type)
            output.append({"key": f"{stage}:{stage_type}", "stage": stage, "stage_type": stage_type,
                           "name": name, "code": code, "console": code is not None})
    return output


def seed(value):
    if isinstance(value, bool):
        raise ValueError("种子必须是游戏种子文本或 32 位整数")
    if isinstance(value, int):
        number = value
        if not 0 <= number <= 0xFFFFFFFF:
            raise ValueError("数值种子必须在 0–4294967295 之间，不支持负数溢出")
        return number, seed_to_string(number)
    text = str(value).strip().upper()
    if not text:
        raise ValueError("种子不能为空")
    try:
        if text.startswith("0X") or text.isdecimal():
            return seed(int(text, 0))
        number = string_to_seed(text)
        return number, seed_to_string(number)
    except ValueError as error:
        raise ValueError(f"无效游戏种子：{error}。请输入带校验位的 8 位游戏种子，或 32 位数值。") from error


def counts(value, catalog, kind, player_index):
    if not isinstance(value, dict):
        raise ValueError(f"玩家 {player_index} 的 {kind} 必须是 ID:数量 对象")
    result = {}
    for ident, count in value.items():
        if str(ident) not in catalog.get(kind, {}):
            raise ValueError(f"玩家 {player_index}：{kind} ID {ident} 不存在于当前版本目录")
        if isinstance(count, bool) or not isinstance(count, int) or not 0 <= count <= 99:
            raise ValueError(f"玩家 {player_index}：{kind} ID {ident} 数量必须是 0–99 的整数")
        if count:
            result[int(ident)] = count
    return result


def validate(request):
    if not isinstance(request, dict):
        raise ValueError("条件必须是 JSON 对象")
    if request.get("version", "repentance-plus") != "repentance-plus":
        raise ValueError("Repentance 原生地址表仍在逆向中；当前只能生成已支持的 Repentance+，不会混用版本")
    number, normalized = seed(request.get("seed", "B911 99AC"))
    code = request.get("floor_code", request.get("stage_code"))
    if code is not None:
        stage, stage_type = parse_console_stage(code)
    else:
        stage, stage_type = request.get("stage", 1), request.get("stage_type", 0)
    if isinstance(stage, bool) or not isinstance(stage, int) or not 1 <= stage <= 13:
        raise ValueError("内部楼层必须位于 1–13")
    if stage_type not in (0, 1, 2, 3, 4, 5):
        raise ValueError("内部层类型必须为 0–5；控制台名称请使用 1、1a、1b、1c 或 1d")
    difficulty = request.get("difficulty")
    if difficulty is None:
        challenge = request.get("challenge_id", 0)
        difficulty = "challenge" if challenge else ("normal", "hard", "greed", "greedier")[request.get("mode", 0)]
    if difficulty not in ("normal", "hard", "greed", "greedier", "challenge"):
        raise ValueError("难度必须是 Normal、Hard、Greed、Greedier 或 Challenge")
    challenge = request.get("challenge_id", 0)
    if difficulty == "challenge":
        if isinstance(challenge, bool) or not isinstance(challenge, int) or not 1 <= challenge <= 45:
            raise ValueError("Challenge 编号必须为 1–45；无挑战请选 Normal 或 Hard")
        if str(challenge) not in load_catalog()["challenges"]:
            raise ValueError(f"Challenge {challenge} 不在当前版本挑战目录中")
    else:
        challenge = 0
    mode = (("normal", "hard", "greed", "greedier").index(difficulty) if difficulty != "challenge"
            else int(load_catalog()["challenges"][str(challenge)].get("difficulty", 0)))
    if mode >= 2 and stage > 7:
        raise ValueError("Greed／Greedier 的内部楼层范围为 1–7")
    catalog = load_catalog()
    auto_challenge_player = bool(challenge and not request.get("players"))
    raw_players = request.get("players") or ([catalog["challenges"][str(challenge)]["initial_player"]]
        if auto_challenge_player else [{
        "character_id": request.get("character_id", 0), "items": request.get("items", {}),
        "innate_items": request.get("innate_items", {}),
        "trinkets": request.get("trinkets", {}), "golden_trinket_counts": {key: 1 for key in request.get("golden_trinkets", [])},
        "active_item_id": request.get("active_item_id", 0),
        "max_hearts": request.get("max_hearts", 6), "red_hearts": request.get("red_hearts", 6),
        "black_hearts": request.get("black_hearts", 0), "soul_hearts": request.get("soul_hearts", 0),
        "coins": request.get("coins", 5), "keys": request.get("keys", 0), "bombs": request.get("bombs", 0),
    }])
    if not isinstance(raw_players, list) or not 1 <= len(raw_players) <= 4:
        raise ValueError("玩家数量必须为 1–4，玩家 1 不可删除")
    players = []
    for index, player in enumerate(raw_players, 1):
        character = player.get("character_id", 0)
        if str(character) not in catalog["players"]:
            raise ValueError(f"玩家 {index} 的角色 ID {character} 不存在；可检索 0–40 的原生角色记录")
        if not 0 <= request.get("local_coop_players", len(raw_players) - 1) <= 3:
            raise ValueError("额外地玩家数必须为 0–3")
        resources = {}
        for key, maximum in (("max_hearts", 24), ("red_hearts", 24), ("black_hearts", 24), ("soul_hearts", 24),
                             ("coins", 99), ("keys", 99), ("bombs", 99)):
            value = player.get(key, 6 if key in ("max_hearts", "red_hearts") else 5 if key == "coins" else 0)
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= maximum:
                raise ValueError(f"玩家 {index} 的 {key} 必须为 0–{maximum} 的整数")
            resources[key] = value
        if resources["max_hearts"] % 2:
            raise ValueError(f"玩家 {index} 的最大红心必须以半心为单位且为偶数")
        if resources["red_hearts"] > resources["max_hearts"]:
            raise ValueError(f"玩家 {index} 的当前红心不能超过最大红心容器；黑心与魂心是独立资源")
        items = counts(player.get("items", {}), catalog, "collectibles", index)
        innate_items = counts(player.get("innate_items", {}), catalog, "collectibles", index)
        trinkets = counts(player.get("trinkets", {}), catalog, "trinkets", index)
        golden = counts(player.get("golden_trinket_counts", {}), catalog, "trinkets", index)
        held_golden = counts(player.get("held_golden_trinket_counts", player.get("golden_trinket_counts", {})), catalog, "trinkets", index)
        swallowed = counts(player.get("swallowed_trinkets", {}), catalog, "trinkets", index)
        history = counts(player.get("trinket_history", {}), catalog, "trinkets", index)
        history_golden = counts(player.get("golden_trinket_history", {}), catalog, "trinkets", index)
        already_normalized = "base_trinket_slots" in player
        entries = [dict(entry) for entry in player.get("trinket_entries", [])] if already_normalized else []
        base_trinket_slots = list(player.get("base_trinket_slots", player.get("trinket_slots", [])))
        trinket_slots = list(base_trinket_slots if not already_normalized else player.get("trinket_slots", []))
        for slot in base_trinket_slots:
            if isinstance(slot, bool) or not isinstance(slot, int) or not 0 <= slot <= 0xFFFF or not slot & 0x7FFF:
                raise ValueError(f"玩家 {index} 的手持槽必须是饰品 ID 与可选的 0x8000 金色位")
            if str(slot & 0x7FFF) not in catalog["trinkets"]:
                raise ValueError(f"玩家 {index} 的手持槽饰品 ID {slot & 0x7FFF} 不存在")
            trinket_slots.append(slot)
        held_from_entries = len(trinket_slots)
        for entry in ([] if already_normalized else player.get("trinket_entries", [])):
            ident = entry["id"]
            if str(ident) not in catalog["trinkets"]:
                raise ValueError(f"玩家 {index}：饰品 ID {ident} 不存在")
            normal, gold = entry.get("normal", 0), entry.get("golden", 0)
            is_swallowed = entry.get("swallowed", False)
            if not isinstance(is_swallowed, bool):
                raise ValueError(f"玩家 {index} 的吞下标记必须是布尔值，不能与获取历史混用")
            if any(isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 99 for value in (normal, gold)):
                raise ValueError(f"玩家 {index} 的手持／吞下饰品数量必须是 0–99 的整数")
            if normal + gold <= 0:
                raise ValueError(f"玩家 {index} 的饰品 {ident} 数量不能为零")
            if is_swallowed:
                # 0x007d4565..0x007d458d: swallowed entries add one each, with
                # no golden bit in this vector. Do not invent a gold multiplier.
                swallowed[ident] = swallowed.get(ident, 0) + normal + gold
            else:
                # 0x007d44f3..0x007d4510: held golden copies add a second layer.
                trinkets[ident] = trinkets.get(ident, 0) + normal + gold
                held_golden[ident] = held_golden.get(ident, 0) + gold
                held_from_entries += normal + gold
                trinket_slots.extend([ident] * normal + [ident | 0x8000] * gold)
            entries.append({"id": ident, "normal": normal, "golden": gold, "swallowed": is_swallowed})
        if held_from_entries > 2:
            raise ValueError(f"玩家 {index} 的手持饰品最多占用两个槽；第二个槽需要对应的原生解锁效果，吞下请单独记录")
        if any(golden[key] > trinkets.get(key, 0) for key in golden):
            raise ValueError(f"玩家 {index} 的金色标记数量不能超过该饰品的总数")
        if any(held_golden[key] > trinkets.get(key, 0) for key in held_golden):
            raise ValueError(f"玩家 {index} 的手持金色饰品数量不能超过手持总数")
        if any(history_golden[key] > history.get(key, 0) for key in history_golden):
            raise ValueError(f"玩家 {index} 的金色获取记录不能超过该饰品的获取历史")
        active = player.get("active_item_id", 0)
        if active and catalog["collectibles"].get(str(active), {}).get("kind") != "active":
            raise ValueError(f"玩家 {index} 的主动道具 ID {active} 不存在或不是主动道具")
        players.append({"character_id": character, **resources, "items": items, "innate_items": innate_items, "trinkets": trinkets,
                        "golden_trinket_counts": golden, "held_golden_trinket_counts": {key: value for key, value in held_golden.items() if value}, "swallowed_trinkets": swallowed,
                        "trinket_history": history, "golden_trinket_history": history_golden,
                        "base_trinket_slots": base_trinket_slots, "trinket_slots": trinket_slots,
                        "trinket_entries": entries, "active_item_id": active})
    for key in ("level_curses", "game_curses"):
        value = request.get(key, 0)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
            raise ValueError(f"{key} 必须只包含 8 种诅咒位，范围 0–255")
    game_flags = request.get("game_flags", 0)
    if isinstance(game_flags, bool) or not isinstance(game_flags, int) or not 0 <= game_flags <= 0xFFFFFFFF:
        raise ValueError("游戏状态位必须是 32 位无符号整数")
    if not isinstance(request.get("book_picked_up", False), bool):
        raise ValueError("本局拾取过书籍状态必须是布尔值")
    achievements = request.get("achievements", [])
    if not isinstance(achievements, list):
        raise ValueError("成就必须是唯一的整数 ID 列表")
    if any(isinstance(ident, bool) or not isinstance(ident, int) for ident in achievements):
        raise ValueError("成就 ID 必须是整数，不能混用名称或布尔值")
    if len(set(achievements)) != len(achievements):
        raise ValueError("同一个成就不能重复选择")
    for ident in achievements:
        if str(ident) not in catalog["achievements"]:
            raise ValueError(f"成就 ID {ident} 不存在于当前版本目录")
    for field in ("seed_effects", "seen_bosses", "temporary_bosses"):
        if any(isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0x7FFFFFFF
               for value in request.get(field, [])):
            raise ValueError(f"{field} 必须是非负整数 ID 列表")
    pool_seeds = request.get("pool_seeds", {})
    for key, value in pool_seeds.items():
        if not str(key).isdecimal() or not 0 <= int(key) < 37 or not isinstance(value, int) or not 0 <= value <= 0xFFFFFFFF:
            raise ValueError("Boss 池编号必须为 0–36，种子必须为 32 位无符号整数")
    if request.get("curse_mode", "auto") not in ("auto", "override"):
        raise ValueError("诅咒模式必须为 auto 或 override")
    if request.get("shop_mode", "auto") not in ("auto", "override"):
        raise ValueError("商店升级模式必须为 auto 或 override")
    if (isinstance(request.get("shop_upgrade_mask", 0), bool)
            or not isinstance(request.get("shop_upgrade_mask", 0), int)
            or not 0 <= request.get("shop_upgrade_mask", 0) <= 15):
        raise ValueError("商店升级覆盖位必须位于 0–15")
    result = dict(request, seed=number, stage=stage, stage_type=stage_type, mode=mode,
                  challenge_id=challenge, difficulty=difficulty, players=players,
                  challenge_initial_applied=auto_challenge_player,
                  local_coop_players=len(players) - 1)
    result["seed_text"] = normalized
    result["floor_code"] = console_stage(stage, stage_type)
    result["stage_seed"] = stage_seed(number, stage, stage_type)
    result["floor_name"] = floor_name(stage, stage_type)

    def enabled(ident):
        return bool(request.get("all_achievements", False)) or ident in achievements

    # PersistentGameData+0x4c is the achievement array. Only derive fields that
    # were not explicitly supplied by older research clients.
    achievement_fields = {
        "curse_gate_50": 4, "boss_gate_51": 5, "curse_gate_6d": 33,
        "boss_gate_6e": 34, "boss_gate_8e": 66, "planetarium_unlocked": 406,
        "strange_door_unlocked": 635, "forgotten_unlocked": 390,
    }
    for field, ident in achievement_fields.items():
        if field not in request:
            result[field] = enabled(ident)
    if "curse_gate_2fc" not in request:
        # PersistentGameData+0x2fc counts Devil deals. Unlocks 142/376/383
        # establish a lower bound at 20/25/50 respectively.
        result["curse_gate_2fc"] = 50 if enabled(383) else 25 if enabled(376) else 20 if enabled(142) else 0
    if "daily_challenge_id" in request:
        daily = request["daily_challenge_id"]
        if isinstance(daily, bool) or not isinstance(daily, int) or not 0 <= daily <= 0x7FFFFFFF:
            raise ValueError("每日挑战规则编号必须是非负整数；0 表示非每日挑战")
        result["curse_roll_block"] = daily
    if "networked_run" in request:
        networked = request["networked_run"]
        if not isinstance(networked, bool):
            raise ValueError("联机运行开关必须是布尔值")
        result["persistent_mode"] = 2 if networked else 0
        result["unlock_overrides_blocked"] = networked
    if "quest_path" in request:
        quest = request["quest_path"]
        if not isinstance(quest, bool):
            raise ValueError("任务路径开关必须是布尔值")
        result["game_flags"] = (game_flags | 0x10000) if quest else (game_flags & ~0x10000)
    from run_history import normalized_route
    result["history_route"] = normalized_route(result)
    if "boss_history" in request:
        if not isinstance(request["boss_history"], dict):
            raise ValueError("Boss 历史必须是按楼层组织的 Boss ID 列表")
        from boss_history import build_boss_history
        history = build_boss_history(result)
        result["boss_history"] = history["history"]
        result["seen_bosses"] = history["seen_bosses"]
        result["temporary_bosses"] = []
    seen_minibosses = request.get("seen_minibosses", [])
    from floor import MINIBOSS_HISTORY_BITS
    allowed_minibosses = set(MINIBOSS_HISTORY_BITS) & set(range(7, 15))
    if (not isinstance(seen_minibosses, list)
            or any(isinstance(ident, bool) or not isinstance(ident, int) or ident not in allowed_minibosses
                   for ident in seen_minibosses)):
        raise ValueError("已生成小 Boss 只支持原生历史映射中的 subtype 7、8、9、10、12、13、14")
    if len(set(seen_minibosses)) != len(seen_minibosses):
        raise ValueError("同一个小 Boss 历史 subtype 不能重复选择")
    # 0x00742f4b..0x00743520: use the native subtype-to-bit table;
    # special subtype 14 maps to bit 32, not bit 14.
    result["seen_minibosses"] = sorted(seen_minibosses)
    result["miniboss_history"] = sum(1 << MINIBOSS_HISTORY_BITS[ident]
                                     for ident in seen_minibosses)
    internal_mask = request.get("_miniboss_history_mask")
    if internal_mask is not None:
        from run_history import HISTORY_MASK
        if (isinstance(internal_mask, bool) or not isinstance(internal_mask, int)
                or internal_mask < 0 or internal_mask & ~HISTORY_MASK):
            raise ValueError("内部小 Boss 历史位图包含不支持的位")
        result["miniboss_history"] = internal_mask
    history_mode = request.get("miniboss_history_mode", "override" if seen_minibosses else "auto")
    if history_mode not in ("auto", "override"):
        raise ValueError("小 Boss 历史模式必须是 auto 或 override")
    result["miniboss_history_mode"] = history_mode
    if history_mode == "auto":
        from run_history import replay_miniboss_history
        if request.get("_miniboss_history_replayed") and isinstance(request.get("miniboss_history_replay"), dict):
            replay = request["miniboss_history_replay"]
        else:
            replay = replay_miniboss_history(result)
        result["seen_minibosses"] = replay["seen_minibosses"]
        result["miniboss_history"] = replay["input_mask"]
        result["miniboss_history_replay"] = replay
        result["_miniboss_history_replayed"] = True
    else:
        result.pop("miniboss_history_replay", None)
        result["_miniboss_history_replayed"] = False
    from unlocks import effective_shop_upgrade_mask
    result["shop_upgrade_mask"] = effective_shop_upgrade_mask(result)
    if result.get("curse_mode", "auto") == "auto":
        from curses import infer_curses
        combined = dict(result)
        combined["items"] = {ident: count for player in players for ident, count in player["items"].items()}
        mask, trace = infer_curses(combined)
        result["level_curses"] = mask
        result["curse_trace"] = trace
    else:
        result["curse_trace"] = []
    for ident in result.get("seed_effects", []):
        if not catalog.get("seed_effects", {}).get(str(ident), {}).get("implemented", False):
            raise ValueError(f"彩蛋效果 ID {ident} 不存在或未实现")
    if len(set(result.get("seed_effects", []))) != len(result.get("seed_effects", [])):
        raise ValueError("同一个彩蛋效果不能重复选择")
    return result
