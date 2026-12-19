"""ID/name catalogs and original icon lookup using only local game resources."""
from pathlib import Path
import json
import subprocess
import xml.etree.ElementTree as ET

from config import local_config

ROOT = Path(__file__).resolve().parents[1]
_CACHE = None


def pretty(value):
    value = value.removeprefix("#").removesuffix("_NAME").removesuffix("_DESCRIPTION")
    return value.replace("_", " ").title()


def load_catalog():
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    folder = ROOT / ".local" / "catalog"
    result = {"collectibles": {}, "trinkets": {}, "players": {}, "achievements": {}, "challenges": {}}
    if (folder / "items.xml").exists():
        for node in ET.parse(folder / "items.xml").getroot():
            if node.tag not in ("passive", "active", "familiar", "trinket") or "id" not in node.attrib:
                continue
            group = "trinkets" if node.tag == "trinket" else "collectibles"
            result[group][node.attrib["id"]] = {
                "id": int(node.attrib["id"]), "name": pretty(node.attrib.get("name", node.attrib["id"])),
                "kind": node.tag, "gfx": node.attrib.get("gfx", ""),
                "icon": f"/api/icon/{group}/{node.attrib['id']}"}
    player_file = folder / "players.xml"
    if not player_file.exists():
        configured = local_config().get("resources")
        if configured:
            player_file = Path(configured) / "players.xml"
    if player_file.exists():
        for node in ET.parse(player_file).getroot().findall("player"):
            ident = int(node.attrib["id"])
            name = pretty(node.attrib.get("name", f"PLAYER_{ident}"))
            if 21 <= ident <= 37:
                name = "Tainted " + name
            if ident in (11, 38):
                name += " Risen"
            starting_items = [int(value) for value in node.attrib.get("items", "").split(",") if value.strip()]
            starting_trinkets = [int(value) for value in node.attrib.get("trinket", "").split(",") if value.strip()]
            pocket_active = node.attrib.get("pocketActive")
            active_item = int(pocket_active) if pocket_active else next(
                (item for item in starting_items if result["collectibles"].get(str(item), {}).get("kind") == "active"), 0)
            hp = int(node.attrib.get("hp", "0"))
            result["players"][str(ident)] = {"id": ident, "name": name,
                                             "portrait": node.attrib.get("portrait", ""),
                                             "icon": f"/api/icon/players/{ident}",
                                             "standard": ident <= 16 or 21 <= ident <= 37,
                                             "starting_items": starting_items,
                                             "starting_trinkets": starting_trinkets,
                                             "initial": {
                                                 "max_hearts": hp, "red_hearts": hp,
                                                 "soul_hearts": int(node.attrib.get("armor", "0")),
                                                 "black_hearts": int(node.attrib.get("black", "0")),
                                                 "coins": int(node.attrib.get("coins", "5")),
                                                 "keys": int(node.attrib.get("keys", "0")),
                                                 "bombs": int(node.attrib.get("bombs", "0")),
                                                 "active_item_id": active_item,
                                             }}
    if (folder / "achievements.xml").exists():
        for node in ET.parse(folder / "achievements.xml").getroot():
            if "id" in node.attrib:
                result["achievements"][node.attrib["id"]] = {"id": int(node.attrib["id"]),
                    "name": node.attrib.get("text", f"Achievement {node.attrib['id']}"),
                    "gfx": node.attrib.get("gfx", ""), "icon": f"/api/icon/achievements/{node.attrib['id']}"}
    if (folder / "challenges.xml").exists():
        for node in ET.parse(folder / "challenges.xml").getroot():
            if "id" in node.attrib:
                result["challenges"][node.attrib["id"]] = {
                    "id": int(node.attrib["id"]), "name": node.attrib.get("name", f"Challenge {node.attrib['id']}"),
                    "get_curse": int(node.attrib.get("getcurse", "0")),
                    "curse_filter": int(node.attrib.get("cursefilter", "0")),
                    "room_filter": [int(value) for value in node.attrib.get("roomfilter", "").split(",") if value],
                    "difficulty": int(node.attrib.get("difficulty", "0")),
                    "alt_path": node.attrib.get("altpath", "").lower() == "true",
                    "secret_path": node.attrib.get("secretpath", "").lower() == "true",
                    "required_achievements": [int(value) for value in node.attrib.get("achievements", "").replace(",", " ").split() if value],
                    "player_type": int(node.attrib.get("playertype", "0")),
                    "starting_items": [int(value) for value in node.attrib.get("startingitems", "").split(",") if value],
                    "starting_items2": [int(value) for value in node.attrib.get("startingitems2", "").split(",") if value],
                    "starting_trinkets": [int(value) for value in node.attrib.get("startingtrinkets", "").split(",") if value],
                    "max_hearts_override": int(node.attrib["maxhp"]) if "maxhp" in node.attrib else None,
                    "red_hearts_override": int(node.attrib["redhp"]) if "redhp" in node.attrib else None,
                    "black_hearts_override": int(node.attrib["blackhp"]) if "blackhp" in node.attrib else None,
                    "soul_hearts_override": int(node.attrib["soulhp"]) if "soulhp" in node.attrib else None,
                    "coins_override": int(node.attrib["coins"]) if "coins" in node.attrib else None,
                    "icon": f"/api/icon/players/{int(node.attrib.get('playertype', '0'))}"}
    configured = local_config().get("resources")
    seed_file = Path(configured) / "seedmenu.xml" if configured else ROOT / "binary" / "resources" / "resources" / "seedmenu.xml"
    if seed_file.exists():
        result["seed_effects"] = {node.attrib["id"]: {"id": int(node.attrib["id"]),
            "implemented": node.attrib.get("implemented", "1") != "0"}
            for node in ET.fromstring("<root>" + seed_file.read_text(encoding="utf-8") + "</root>").findall(".//seed")}
    from generation_effects import ACTIVE_ONLY, effect_for
    for kind in ("collectibles", "trinkets", "achievements"):
        for ident, entry in result[kind].items():
            effect = effect_for(kind, int(ident))
            entry["affects_generation"] = effect is not None
            entry["generation_effect"] = effect or ""
            entry["relevance_message"] = effect or "不影响楼层生成"
            if kind == "collectibles":
                entry["affects_active_generation"] = int(ident) in ACTIVE_ONLY
                entry["selection"] = "active" if int(ident) in ACTIVE_ONLY else "inventory"
    from challenge_setup import challenge_player
    for challenge_id, challenge in result["challenges"].items():
        challenge["initial_player"] = challenge_player(result, int(challenge_id))
    _CACHE = result
    return result


def icon_path(kind, ident):
    catalog = load_catalog()
    entry = catalog.get(kind, {}).get(str(ident))
    if entry is None:
        return None
    filename = entry.get("portrait") if kind == "players" else entry.get("gfx")
    if not filename:
        return None
    candidates = [ROOT / ".local" / "catalog" / f"{kind.removesuffix('s')}-{ident}.png"]
    for parent in (ROOT / ".local" / "icons", ROOT / "app" / "public" / "icons"):
        candidates.extend((parent / filename, parent / filename.lower()))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    configured = local_config().get("resources")
    if configured:
        resource_root = Path(configured)
        roots = [resource_root]
        if resource_root.name.lower() == "resources":
            roots.append(resource_root.parent / "resources-dlc3")
        if kind == "players":
            relative = f"gfx/ui/stage/{filename}"
        elif kind == "achievements":
            relative = f"gfx/ui/achievement/{filename}"
        else:
            subfolder = "collectibles" if kind == "collectibles" else "trinkets"
            relative = f"gfx/items/{subfolder}/{filename}"
        for base in roots:
            for relative_path in (relative, relative.lower()):
                path = base / relative_path
                if path.is_file():
                    return path
    # Optional local resource archive, never a dependency committed with the app.
    archive = local_config().get("reference_resources")
    if archive:
        archive = Path(archive)
        if kind == "players":
            relative = f"resources-dlc3/gfx/ui/stage/{filename}"
        elif kind == "achievements":
            relative = f"resources-dlc3/gfx/ui/achievement/{filename}"
        else:
            subfolder = "collectibles" if kind == "collectibles" else "trinkets"
            relative = f"resources-dlc3/gfx/items/{subfolder}/{filename}"
        relative = relative.lower()
        # Older achievement icons can live in the base tree even when newer ones
        # live in resources-dlc3. Try each actual resource path independently.
        alternatives = [relative]
        if relative.startswith("resources-dlc3/"):
            alternatives.append(relative.replace("resources-dlc3/", "resources/", 1))
        for candidate in alternatives:
            try:
                data = subprocess.check_output(["git", "-C", str(archive), "show", f"HEAD:1.7.9b.J835/{candidate}"], timeout=30)
                target = candidates[0]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                return target
            except (subprocess.SubprocessError, OSError):
                continue
    return None
