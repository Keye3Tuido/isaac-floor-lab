"""Floor-by-floor boss candidates, portraits and deterministic history inference."""
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from boss import BossPools
from config import local_config, resources_dir
from console_stage import console_stage
from floor import room_config_stage
from seeds import BOSS_POOL_SHIFTS, boss_pool_seed
from topology import XorShift

ROOT = Path(__file__).resolve().parents[1]
POOL_NAMES = {
    1: "basement", 2: "cellar", 3: "burning basement", 4: "caves", 5: "catacombs",
    6: "flooded caves", 7: "depths", 8: "necropolis", 9: "dank depths", 10: "womb",
    11: "utero", 12: "scarred womb", 27: "downpour", 28: "dross", 29: "mines",
    30: "ashpit", 31: "mausoleum", 32: "gehenna", 33: "corpse",
}
_CACHE = None


def pretty(value):
    return value.lstrip("#").replace("_", " ").title()


def slug(value):
    return re.sub(r"[^a-z0-9]", "", pretty(value).lower())


def resource_tree():
    """Return actual boss portrait paths from installed files or the local archive."""
    paths = set()
    configured = local_config().get("resources")
    if configured:
        root = Path(configured)
        roots = [root]
        if root.name.lower() == "resources":
            roots.append(root.parent / "resources-dlc3")
        for base in roots:
            folder = base / "gfx" / "ui" / "boss"
            if folder.is_dir():
                for path in folder.glob("portrait_*.png"):
                    paths.add(str(path))
    archive = local_config().get("reference_resources")
    if archive:
        listing = subprocess.check_output([
            "git", "-C", archive, "ls-tree", "-r", "--name-only", "HEAD", "--",
            "1.7.9b.J835/resources/gfx/ui/boss", "1.7.9b.J835/resources-dlc3/gfx/ui/boss",
        ], text=True, timeout=30)
        paths.update(line.strip() for line in listing.splitlines()
                     if line.strip() and Path(line.strip()).name.startswith("portrait_"))
    return sorted(paths)


def entities_document():
    local = ROOT / ".local" / "catalog" / "entities2.xml"
    if local.exists():
        return ET.parse(local).getroot()
    configured = local_config().get("resources")
    if configured and (Path(configured) / "entities2.xml").exists():
        return ET.parse(Path(configured) / "entities2.xml").getroot()
    archive = local_config().get("reference_resources")
    if not archive:
        raise FileNotFoundError("需要本机 entities2.xml 来解析 Boss 名称与肖像")
    data = subprocess.check_output([
        "git", "-C", archive, "show", "HEAD:1.7.9b.J835/resources-dlc3/entities2.xml",
    ], timeout=30)
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_bytes(data)
    return ET.fromstring(data)


def load_boss_metadata():
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    pool_path = resources_dir() / "bosspools.xml"
    text = pool_path.read_text(encoding="utf-8")
    comments = {int(ident): name for ident, name in re.findall(
        r'<boss\s+id="(\d+)"[^>]*>\s*<!--\s*(.*?)\s*-->', text)}
    entities = {}
    for node in entities_document().findall("entity"):
        if "bossID" not in node.attrib:
            continue
        boss_id = int(node.attrib["bossID"])
        variant = int(node.attrib.get("variant", "0"))
        current = entities.get(boss_id)
        # Prefer the principal entity record. Secondary attacks and body parts
        # must not replace Mom, Headless Horseman, Mother, etc. with a body part.
        if current is None or (variant == 0 and current["variant"] != 0) or variant < current["variant"]:
            entities[boss_id] = {"entity": int(node.attrib["id"]), "variant": variant,
                                 "name": pretty(node.attrib.get("name", f"Boss {boss_id}"))}
    # Boss room configs subtype 89 are named "Mom (mausoleum)" and reuse
    # entity 45 / portrait_45.0_mom.png rather than having a separate bossID.
    entities[89] = {"entity": 45, "variant": 0, "name": "Mom (mausoleum)"}
    comments.setdefault(89, "Mom (mausoleum)")
    portraits = resource_tree()
    result = {}
    for boss_id in sorted(set(comments) | set(entities)):
        entity = entities.get(boss_id, {"entity": -1, "variant": 0, "name": f"Boss {boss_id}"})
        name = comments.get(boss_id, entity["name"])
        prefix = f"portrait_{entity['entity']}.{entity['variant']}_"
        matches = [path for path in portraits if Path(path).name.startswith(prefix)]
        if not matches:
            slugs = {slug(name), slug(entity["name"]),
                     slug(re.sub(r"^the\s+", "", name, flags=re.I)),
                     slug(re.sub(r"^the\s+", "", entity["name"], flags=re.I))}
            matches = [path for path in portraits if Path(path).name.removeprefix("portrait_").removesuffix(".png") in slugs
                       or any(Path(path).name.endswith(f"_{value}.png") for value in slugs)]
        preferred = sorted(matches, key=lambda path: ("resources-dlc3" not in path, path))
        archive_path = preferred[0] if preferred else ""
        entry = {"id": boss_id, "name": name, "entity": entity["entity"], "variant": entity["variant"],
                 "icon": f"/api/icon/bosses/{boss_id}" if archive_path else "",
                 "archive_path": archive_path,
                 "local_path": archive_path if archive_path and not archive_path.startswith("1.7.9b.J835/") else ""}
        result[boss_id] = entry
    _CACHE = result
    return result


def boss_icon_path(boss_id):
    entry = load_boss_metadata().get(int(boss_id))
    if not entry:
        return None
    cached = ROOT / ".local" / "catalog" / f"boss-{int(boss_id)}.png"
    if cached.exists():
        return cached
    if entry["local_path"] and Path(entry["local_path"]).is_file():
        return Path(entry["local_path"])
    relative = entry["archive_path"].removeprefix("1.7.9b.J835/")
    if relative:
        configured = local_config().get("resources")
        if configured:
            root = Path(configured)
            roots = [root]
            if root.name.lower() == "resources" and relative.startswith("resources-dlc3/"):
                relative = relative.removeprefix("resources-dlc3/")
                roots.append(root.parent / "resources-dlc3")
            elif relative.startswith("resources/"):
                relative = relative.removeprefix("resources/")
            for base in roots:
                candidate = base / relative
                if candidate.is_file():
                    return candidate
        archive = local_config().get("reference_resources")
        if archive:
            source = entry["archive_path"]
            data = subprocess.check_output(["git", "-C", archive, "show", f"HEAD:{source}"], timeout=30)
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(data)
            return cached
    return None


def previous_floors(stage, stage_type):
    """Conservative same-branch inference; actual visits remain user-editable."""
    if stage <= 8:
        branch = stage_type if all(console_stage(index, stage_type) for index in range(1, stage)) else 0
        return [(index, branch) for index in range(1, stage)]
    return [(index, 0) for index in range(1, min(stage, 9))]


def candidate_ids(request, stage, stage_type):
    daily = request.get("curse_roll_block", 0)
    if daily == 13 and stage in (1, 2, 3, 4, 5, 7):
        return [{1: 60, 2: 43, 3: 50, 4: 23, 5: 51, 7: 15}[stage]]
    alt = stage_type in (4, 5)
    if alt and stage in (6, 8, 10, 11, 12):
        return [{6: 89, 8: 88, 10: 40, 11: 40, 12: 70}[stage]]
    if stage == 6:
        return [6]
    if stage == 8:
        override = (request.get("boss_gate_6e") or request.get("persistent_mode") == 2
                    or request.get("local_coop_players", len(request.get("players", [])) - 1) > 0
                    or request.get("unlock_overrides_blocked"))
        return [25 if override else 8]
    if stage == 9:
        return [63]
    if stage == 10:
        return [40 if alt or stage_type == 1 else 24]
    if stage == 11:
        return [40 if alt or stage_type == 1 else 54]
    if stage == 12:
        return [70]
    rcs = room_config_stage(stage, stage_type)
    pools = BossPools(resources_dir() / "bosspools.xml")
    ids = [boss_id for boss_id, _weight in pools.pools.get(POOL_NAMES.get(rcs, ""), [])]
    if not alt and stage in (1, 3, 5, 7):
        # Match 0x00423842..0x00423872: achievement gate 51 is itself an
        # unlock; the alternative is the isolated mode-2 online state.
        special_unlock = (request.get("boss_gate_51") or (
            request.get("persistent_mode") == 2
            and request.get("local_coop_players", len(request.get("players", [])) - 1) == 0
            and not request.get("unlock_overrides_blocked"))
        )
        if special_unlock:
            ids.extend((9, 10, 11, 12, 22))
    if not alt and 6 in request.get("seed_effects", []):
        ids.append(23)
    return list(dict.fromkeys(ids))


def build_boss_history(request):
    metadata = load_boss_metadata()
    pools = BossPools(resources_dir() / "bosspools.xml")
    manual = request.get("boss_history", {})
    floors = []
    default_seen = set()
    actual_seen = set()
    from run_history import history_route
    for stage, stage_type in history_route(request):
        rcs = room_config_stage(stage, stage_type)
        ids = candidate_ids(request, stage, stage_type)
        candidates = [dict(metadata.get(boss_id, {"id": boss_id, "name": f"Boss {boss_id}", "icon": ""})) for boss_id in ids]
        for candidate in candidates:
            candidate.pop("archive_path", None)
            candidate.pop("local_path", None)
        temporary = set()
        rng = XorShift(boss_pool_seed(request["seed"], rcs), BOSS_POOL_SHIFTS)
        selected = pools.select(
            stage, stage_type, rcs, rng,
            matriarch_seed_effect=6 in request.get("seed_effects", []),
            persistent_mode=request.get("persistent_mode", 0),
            local_coop_players=request.get("local_coop_players", len(request.get("players", [])) - 1),
            unlock_overrides_blocked=request.get("unlock_overrides_blocked", False),
            boss_gate_51=request.get("boss_gate_51", False),
            boss_gate_6e=request.get("boss_gate_6e", False),
            boss_gate_8e=request.get("boss_gate_8e", False),
            challenge_id=request.get("challenge_id", 0),
            daily_challenge_id=request.get("curse_roll_block", 0),
            seen=default_seen, temporary=temporary,
        )
        default = [selected] if selected > 0 else []
        default_seen.update(default)
        default_seen.update(temporary)
        key = str(stage)
        chosen = manual.get(key, manual.get(stage)) if isinstance(manual, dict) else None
        invalid = sorted(set(chosen or []) - set(ids)) if chosen is not None else []
        if invalid:
            raise ValueError(f"楼层 {console_stage(stage, stage_type)} 不允许这些 Boss ID：{invalid}；请按当前分支重新选择")
        actual = list(dict.fromkeys(chosen)) if chosen is not None else default
        actual_seen.update(actual)
        floors.append({"stage": stage, "stage_type": stage_type, "code": console_stage(stage, stage_type),
                       "candidates": candidates, "selected": actual, "default_selected": default,
                       "manual": chosen is not None, "double_trouble_requires_selection": selected < 0})
    default_history = {str(row["stage"]): row["default_selected"] for row in floors}
    current_history = {str(row["stage"]): row["selected"] for row in floors}
    return {"floors": floors, "seen_bosses": sorted(actual_seen),
            "default_history": default_history, "history": current_history,
            "assumption": "默认按当前分支、种子、解锁与当前彩蛋推断；不含整局临时拾取、改道或额外遭遇，逐层修改后不会被静默覆盖",
            "missing_icons": sorted({candidate["id"] for row in floors for candidate in row["candidates"]
                                     if not candidate.get("icon")})}
