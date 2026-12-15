"""Prepare searchable metadata from configured local game/resource files."""
from pathlib import Path
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from config import local_config, resources_dir


def main():
    output = ROOT / ".local" / "catalog"
    output.mkdir(parents=True, exist_ok=True)
    resources = resources_dir()
    metadata = local_config().get("metadata")
    if metadata:
        for name in ("items.xml", "players.xml", "achievements.xml", "challenges.xml", "seedmenu.xml", "entities2.xml"):
            if (Path(metadata) / name).is_file():
                shutil.copyfile(Path(metadata) / name, output / name)
    else:
        for name in ("players.xml", "items.xml", "achievements.xml", "challenges.xml", "seedmenu.xml", "entities2.xml"):
            if (resources / name).is_file():
                shutil.copyfile(resources / name, output / name)
    archive = local_config().get("reference_resources")
    if archive:
        for name, relative in (("items.xml", "resources-dlc3/items.xml"),
                               ("achievements.xml", "resources-dlc3/achievements.xml")):
            if not (output / name).exists():
                data = subprocess.check_output(["git", "-C", archive, "show", f"HEAD:1.7.9b.J835/{relative}"], timeout=30)
                (output / name).write_bytes(data)
    missing = [name for name in ("items.xml", "players.xml", "achievements.xml") if not (output / name).exists()]
    if missing:
        raise SystemExit(f"Missing metadata: {', '.join(missing)}. Supply local resource files; do not invent ID ranges.")
    print(f"Catalog ready in {output}; source graphics remain local and are not uploaded.")


if __name__ == "__main__":
    main()
