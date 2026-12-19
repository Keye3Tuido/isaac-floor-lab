"""Identify the separately copied Repentance PE without reusing Repentance+ addresses."""
from pathlib import Path
import datetime
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
sys.path.insert(0, str(ROOT / "simulator"))
import pefile
from config import binary_version


def main():
    path = ROOT / "binary" / "repentance" / "isaac-ng.exe"
    data = path.read_bytes()
    pe = pefile.PE(data=data, fast_load=True)
    result = {
        "path": str(path.relative_to(ROOT)),
        "version": binary_version(path),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest().upper(),
        "machine": f"0x{pe.FILE_HEADER.Machine:04X}",
        "image_base": f"0x{pe.OPTIONAL_HEADER.ImageBase:08X}",
        "entry_rva": f"0x{pe.OPTIONAL_HEADER.AddressOfEntryPoint:08X}",
        "pe_timestamp_utc": datetime.datetime.fromtimestamp(
            pe.FILE_HEADER.TimeDateStamp, datetime.timezone.utc).isoformat(),
        "sections": [{
            "name": section.Name.rstrip(b"\0").decode("ascii", "replace"),
            "virtual_address": f"0x{pe.OPTIONAL_HEADER.ImageBase + section.VirtualAddress:08X}",
            "raw_offset": f"0x{section.PointerToRawData:08X}",
            "raw_size": section.SizeOfRawData,
            "virtual_size": section.Misc_VirtualSize,
        } for section in pe.sections],
        "address_policy": "No Repentance+ address is valid for this binary until independently relocated and verified.",
    }
    output = ROOT / "results" / "repentance_baseline.json"
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
