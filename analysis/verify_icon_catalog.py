"""Verify every catalog icon against local files with one batched archive listing."""
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from catalog import load_catalog
from config import local_config


def main():
    catalog = load_catalog()
    config = local_config()
    tree = set()
    archive = config.get("reference_resources")
    if archive:
        listing = subprocess.check_output([
            "git", "-C", archive, "ls-tree", "-r", "--name-only", "HEAD", "--",
            "1.7.9b.J835/resources", "1.7.9b.J835/resources-dlc3",
        ], text=True, timeout=60)
        tree = {line.strip().lower() for line in listing.splitlines() if line.strip()}
    configured = config.get("resources")
    resource_roots = []
    if configured:
        root = Path(configured)
        resource_roots.append(root)
        if root.name.lower() == "resources":
            resource_roots.append(root.parent / "resources-dlc3")
    rows = []
    for kind in ("players", "achievements", "collectibles", "trinkets"):
        for ident, entry in catalog[kind].items():
            filename = entry.get("portrait") if kind == "players" else entry.get("gfx")
            if not filename:
                rows.append({"kind": kind, "id": int(ident), "found": False, "reason": "metadata has no graphics filename"})
                continue
            cached = ROOT / ".local" / "catalog" / f"{kind.removesuffix('s')}-{ident}.png"
            local = [cached]
            if kind == "players":
                relative = f"gfx/ui/stage/{filename}"
                archive_paths = [f"1.7.9b.j835/resources-dlc3/{relative}".lower(),
                                 f"1.7.9b.j835/resources/{relative}".lower()]
            elif kind == "achievements":
                relative = f"gfx/ui/achievement/{filename}"
                archive_paths = [f"1.7.9b.j835/resources-dlc3/{relative}".lower(),
                                 f"1.7.9b.j835/resources/{relative}".lower()]
            else:
                subfolder = "collectibles" if kind == "collectibles" else "trinkets"
                relative = f"gfx/items/{subfolder}/{filename}"
                archive_paths = [f"1.7.9b.j835/resources-dlc3/{relative}".lower(),
                                 f"1.7.9b.j835/resources/{relative}".lower()]
            for root in resource_roots:
                local.extend((root / relative, root / relative.lower()))
            for parent in (ROOT / ".local" / "icons", ROOT / "app" / "public" / "icons"):
                local.extend((parent / filename, parent / filename.lower()))
            found = any(path.is_file() for path in local) or any(path in tree for path in archive_paths)
            rows.append({"kind": kind, "id": int(ident), "found": found})
    missing = [row for row in rows if not row["found"]]
    counts = {kind: sum(row["kind"] == kind for row in rows) for kind in ("players", "achievements", "collectibles", "trinkets")}
    report = {"passed": not missing, "total": len(rows), "matched": len(rows) - len(missing),
              "counts": counts, "archive_entries": len(tree), "missing": missing}
    (ROOT / "results" / "icon-catalog-verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "missing"}, ensure_ascii=False))
    if missing:
        print(json.dumps(missing, ensure_ascii=False))
    return int(bool(missing))


if __name__ == "__main__":
    raise SystemExit(main())
