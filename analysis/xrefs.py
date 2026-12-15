from pathlib import Path
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "pylibs"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from config import native_exe
data = native_exe().read_bytes()
pe = pefile.PE(data=data, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
text = next(s for s in pe.sections if s.Name.startswith(b".text"))
text_start = text.PointerToRawData
text_end = text_start + text.SizeOfRawData
text_va = base + text.VirtualAddress
md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = False

needles = sys.argv[1:] or [
    "Level::Init m_Stage",
    "not enough dead ends",
    "generated level is not usable",
    "Map Generated in",
    "failed to generate level too often",
    "not enough dead ends, trying",
]
strings = []
for m in re.finditer(rb"[\x20-\x7e]{4,}", data):
    for needle in needles:
        if needle.lower().encode() in m.group().lower():
            va = off = None
            for s in pe.sections:
                if s.PointerToRawData <= m.start() < s.PointerToRawData + s.SizeOfRawData:
                    va = base + s.VirtualAddress + (m.start() - s.PointerToRawData)
                    break
            strings.append((needle, m.start(), va, m.group().decode("ascii", errors="replace")))

for needle, off, va, text_value in strings:
    print(f"\n=== {text_value!r} file=0x{off:x} va=0x{va:08x} ===")
    if va is None:
        continue
    needle_bytes = struct.pack("<I", va)
    positions = [m.start() for m in re.finditer(re.escape(needle_bytes), data[text_start:text_end])]
    for pos in positions:
        file_off = text_start + pos
        insn_va = text_va + pos
        print(f"XREF file=0x{file_off:x} va=0x{insn_va:08x}")
        start = max(text_start, file_off - 96)
        end = min(text_end, file_off + 160)
        start_va = text_va + (start - text_start)
        for insn in md.disasm(data[start:end], start_va):
            marker = " <==" if insn.address == insn_va else ""
            print(f"  {insn.address:08x}  {insn.bytes.hex():24s} {insn.mnemonic:8s} {insn.op_str}{marker}")
