from pathlib import Path
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "pylibs"))
import pefile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from config import native_exe
path = native_exe()
data = path.read_bytes()
pe = pefile.PE(data=data, fast_load=True)
print(f"ImageBase=0x{pe.OPTIONAL_HEADER.ImageBase:08x} Entry=0x{pe.OPTIONAL_HEADER.AddressOfEntryPoint:08x}")
print(f"TimeDateStamp=0x{pe.FILE_HEADER.TimeDateStamp:08x} Machine=0x{pe.FILE_HEADER.Machine:04x}")
for s in pe.sections:
    print(f"SECTION {s.Name.rstrip(bytes([0])).decode(errors='replace'):8s} VA=0x{pe.OPTIONAL_HEADER.ImageBase+s.VirtualAddress:08x} raw=0x{s.PointerToRawData:08x} size=0x{s.Misc_VirtualSize:x}/{s.SizeOfRawData:x} flags=0x{s.Characteristics:08x}")

ranges = []
for s in pe.sections:
    start = s.PointerToRawData
    end = start + s.SizeOfRawData
    va = pe.OPTIONAL_HEADER.ImageBase + s.VirtualAddress
    ranges.append((start, end, va))

def off_to_va(off):
    for start, end, va in ranges:
        if start <= off < end:
            return va + off - start
    return None

terms = re.compile(rb"repentance|level::|generate|generation|secret|dead.?end|curse|room|stage|rng|seed", re.I)
seen = set()
for match in re.finditer(rb"[\x20-\x7e]{4,}", data):
    text = match.group()
    if not terms.search(text):
        continue
    if text in seen:
        continue
    seen.add(text)
    va = off_to_va(match.start())
    print(f"0x{match.start():08x} " + (f"0x{va:08x} " if va is not None else "---------- ") + text.decode("ascii", errors="replace"))
