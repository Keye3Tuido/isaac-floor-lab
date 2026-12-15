from pathlib import Path
import importlib.util
import sys

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("kage_archive", ROOT / "reference" / "the-browsing-of-isaac" / "scripts" / "recomp" / "assets" / "archive.py")
kage = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = kage
spec.loader.exec_module(kage)

names = []
with (ROOT / "reference" / "TBoIR-resources" / "filelist.txt").open(encoding="utf-8", errors="replace") as f:
    for line in f:
        name = line.strip().replace("\\", "/")
        lower = name.lower()
        basename = lower.rsplit("/", 1)[-1]
        if "/rooms/" in lower or basename in {"bosspools.xml", "itempools.xml", "config.xml", "players.xml", "seedmenu.xml"}:
            names.append(name)
print(f"Candidate generation resources: {len(names)}")

wanted = {kage.key_of(kage.resource_key(name)): name for name in names}
out_root = ROOT / "binary" / "resources"
archives = ["resources_packed_config.a", "resources_packed_afterbirth.a", "resources_packed_afterbirthp.a", "resources_packed_repentance.a"]
for filename in archives:
    path = ROOT / "binary" / "archives" / filename
    if not path.exists():
        continue
    count = 0
    with kage.Archive(str(path)) as archive:
        for entry in archive.entries:
            name = wanted.get(entry.key)
            if name is None:
                continue
            data = archive.decode(entry)
            checksum = kage.mount_checksum(data)
            if checksum != entry.x:
                raise ValueError(f"Checksum mismatch: {filename}: {name}")
            destination = out_root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            count += 1
    print(f"{filename}: extracted {count} generation resources")
