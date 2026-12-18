"""Locate challenge-record consumers that access initial-resource fields."""
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_MEM

sys.path.insert(0, str(ROOT / "simulator"))
from config import native_exe

data = native_exe().read_bytes()
pe = pefile.PE(data=data, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
text = next(section for section in pe.sections if section.Name.startswith(b".text"))
raw = text.PointerToRawData
va = base + text.VirtualAddress
body = text.get_data()
md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True
md.skipdata = True
calls = []
for offset in range(len(body) - 5):
    if body[offset] != 0xE8:
        continue
    rel = struct.unpack_from("<i", body, offset + 1)[0]
    if (va + offset + 5 + rel) & 0xFFFFFFFF == 0x70D970:
        calls.append(offset)

wanted = {0x20, 0x2C, 0x38, 0x3C, 0x40, 0x44, 0x54, 0x58, 0x5C, 0x60, 0x64, 0x68}
for call in calls:
    start = max(0, call - 0x40)
    end = min(len(body), call + 0x900)
    matches = []
    for insn in md.disasm(body[start:end], va + start):
        if insn.id == 0:
            continue
        if any(op.type == X86_OP_MEM and op.mem.disp in wanted for op in insn.operands):
            matches.append(f"  {insn.address:08x} {insn.mnemonic} {insn.op_str}")
    if matches:
        print(f"CALL {va + call:08x}")
        print("\n".join(matches[:45]))
