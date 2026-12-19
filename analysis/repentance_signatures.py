"""Locate Repentance runtime hooks by instruction bytes, not Repentance+ addresses."""
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile

PATTERNS = {
    "free_thunk": "ff 25 fc 64 a0 00",
    "calloc_thunk": "ff 25 00 65 a0 00",
    "malloc_thunk": "ff 25 04 65 a0 00",
    "realloc_thunk": "ff 25 0c 65 a0 00",
    "memset_thunk": "ff 25 84 64 a0 00",
    "memcpy_thunk": "ff 25 88 64 a0 00",
    "topology_initialize": "55 8b ec f3 0f 7e 05 44 8c a0 00 83 c8 ff 56 8b f1",
}


def main():
    path = ROOT / "binary" / "repentance" / "isaac-ng.exe"
    data = path.read_bytes()
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    result = {}
    for name, pattern in PATTERNS.items():
        needle = bytes.fromhex(pattern)
        matches = []
        for match in re.finditer(re.escape(needle), data):
            offset = match.start()
            for section in pe.sections:
                if section.PointerToRawData <= offset < section.PointerToRawData + section.SizeOfRawData:
                    matches.append(base + section.VirtualAddress + offset - section.PointerToRawData)
                    break
        result[name] = [f"0x{address:08X}" for address in matches]
        print(name, ", ".join(result[name]) or "NO MATCH")
    (ROOT / "results" / "repentance_signature_matches.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
