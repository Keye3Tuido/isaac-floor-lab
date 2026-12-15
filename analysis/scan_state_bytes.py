"""Locate initialization reads/writes of shop-state bytes in the current PE."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_MEM, X86_REG_EBP, X86_REG_ESP

path = ROOT / "binary" / "isaac-ng.exe"
pe = pefile.PE(data=path.read_bytes(), fast_load=True)
md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True
for section in pe.sections:
    start = pe.OPTIONAL_HEADER.ImageBase + section.VirtualAddress
    for insn in md.disasm(section.get_data(), start):
        for operand in insn.operands:
            if operand.type == X86_OP_MEM and operand.mem.base not in (X86_REG_EBP, X86_REG_ESP) and operand.mem.disp in (0xE3, 0xE4, 0xE5, 0xE6):
                print(f"{insn.address:08x} {insn.mnemonic} {insn.op_str}")
