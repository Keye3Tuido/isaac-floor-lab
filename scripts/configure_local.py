"""Configure local proprietary game files without committing them."""
from pathlib import Path
import argparse
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]


def main():
    (ROOT / "results").mkdir(exist_ok=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, help="Your isaac-ng.exe; never uploaded")
    parser.add_argument("--resources", type=Path, help="Directory containing rooms/ and bosspools.xml")
    parser.add_argument("--icons", type=Path, help="Original minimap_icons.png from your installation")
    parser.add_argument("--curse-icons", type=Path, help="Original gfx/ui/hudstats2.png from your installation")
    parser.add_argument("--reference-resources", type=Path, help="Optional local resource archive checkout")
    parser.add_argument("--metadata", type=Path, help="Directory containing items.xml, achievements.xml and challenges.xml")
    args = parser.parse_args()
    output = {}
    if args.metadata:
        if not args.metadata.is_dir():
            parser.error(f"Metadata directory not found: {args.metadata}")
        target = ROOT / ".local" / "catalog"
        target.mkdir(parents=True, exist_ok=True)
        for name in ("items.xml", "players.xml", "achievements.xml", "challenges.xml", "seedmenu.xml", "entities2.xml"):
            if (args.metadata / name).is_file():
                shutil.copyfile(args.metadata / name, target / name)
        output["metadata"] = str(args.metadata.resolve())
    if args.exe:
        if not args.exe.is_file():
            parser.error(f"EXE not found: {args.exe}")
        output["exe"] = str(args.exe.resolve())
    if args.resources:
        if not (args.resources / "rooms").is_dir() or not (args.resources / "bosspools.xml").is_file():
            parser.error("resources must contain rooms/ and bosspools.xml")
        output["resources"] = str(args.resources.resolve())
    if args.icons:
        if not args.icons.is_file():
            parser.error(f"Icon atlas not found: {args.icons}")
        target = ROOT / "app" / "public" / "minimap_icons.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(args.icons, target)
        output["minimap_icons"] = str(args.icons.resolve())
    if args.curse_icons:
        if not args.curse_icons.is_file():
            parser.error(f"Curse icon atlas not found: {args.curse_icons}")
        target = ROOT / "app" / "public" / "hudstats2.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(args.curse_icons, target)
        output["curse_icons"] = str(args.curse_icons.resolve())
    if args.reference_resources:
        output["reference_resources"] = str(args.reference_resources.resolve())
    path = ROOT / ".local" / "config.json"
    path.parent.mkdir(exist_ok=True)
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    previous.update(output)
    path.write_text(json.dumps(previous, indent=2), encoding="utf-8")
    print("Local paths saved to .local/config.json (ignored by git).")


if __name__ == "__main__":
    main()
