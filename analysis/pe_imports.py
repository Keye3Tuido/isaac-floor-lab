"""List PE imports for runtime-hook identification in either local game copy."""
from pathlib import Path
import argparse
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
sys.path.insert(0, str(ROOT / "simulator"))
import pefile
from config import native_exe


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repentance", action="store_true")
    parser.add_argument("--find", default="")
    args = parser.parse_args()
    path = ROOT / "binary" / "repentance" / "isaac-ng.exe" if args.repentance else native_exe()
    pe = pefile.PE(str(path), fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    rows = []
    for descriptor in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        dll = descriptor.dll.decode("ascii", "replace")
        for item in descriptor.imports:
            name = item.name.decode("ascii", "replace") if item.name else f"ordinal:{item.ordinal}"
            rows.append({"address": f"0x{item.address:08X}", "dll": dll, "name": name})
    output = ROOT / "results" / ("repentance_imports.json" if args.repentance else "repentance_plus_imports.json")
    output.write_text(json.dumps({"binary": path.name, "imports": rows}, indent=2), encoding="utf-8")
    pattern = re.compile(args.find, re.I) if args.find else None
    for row in rows:
        if pattern is None or pattern.search(f"{row['dll']}!{row['name']}"):
            print(f"{row['address']} {row['dll']}!{row['name']}")
    print(f"total={len(rows)}; output={output.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
