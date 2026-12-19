"""Locate native writes of selected RoomDescriptor+0x44 flag bits."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_MEM

data = (ROOT / "binary" / "isaac-ng.exe").read_bytes()
pe = pefile.PE(data=data, fast_load=True)
md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True
md.skipdata = True
for section in pe.sections:
    if not section.Name.startswith(b".text"):
        continue
    start = pe.OPTIONAL_HEADER.ImageBase + section.VirtualAddress
    for insn in md.disasm(section.get_data(), start):
        if insn.id == 0 or insn.mnemonic not in ("or", "and", "mov", "or"):
            continue
        if "0x10" not in insn.op_str and "0x800" not in insn.op_str and "0xffffffef" not in insn.op_str:
            continue
        if any(operand.type == X86_OP_MEM and operand.mem.disp == 0x44 for operand in insn.operands):
            print(f"0x{insn.address:08X} {insn.mnemonic} {insn.op_str}")
