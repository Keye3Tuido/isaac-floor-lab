"""Locate candidate indexed unlock-state writes with a bounded filtered decode.

Only investigation candidates are produced; callers and object provenance must
be established before treating an address as an achievement-state write.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_EBP, X86_REG_ESP
from config import native_exe

pe = pefile.PE(str(native_exe()), fast_load=True)
md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True
md.skipdata = True
for section in pe.sections:
    if not section.Name.startswith(b".text"):
        continue
    for instruction in md.disasm(section.get_data(), pe.OPTIONAL_HEADER.ImageBase + section.VirtualAddress):
        if instruction.id == 0:
            continue
        operands = instruction.operands
        if instruction.mnemonic not in ("mov", "movzx") or len(operands) != 2:
            continue
        destination, source = operands
        if destination.type != X86_OP_MEM or destination.size != 1:
            continue
        memory = destination.mem
        if memory.index == 0 or memory.base in (X86_REG_EBP, X86_REG_ESP):
            continue
        if source.type == X86_OP_IMM or instruction.mnemonic == "mov":
            print(f"{instruction.address:08x}  {instruction.mnemonic:6s} {instruction.op_str}")
