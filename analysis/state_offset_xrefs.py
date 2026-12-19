"""Find code references to selected 32-bit state displacements in the current PE."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_MEM, X86_REG_EBP, X86_REG_ESP

wanted = {int(value, 0) for value in sys.argv[1:]}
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
        if insn.id == 0:
            continue
        for operand in insn.operands:
            if (operand.type == X86_OP_MEM and operand.mem.base not in (X86_REG_EBP, X86_REG_ESP)
                    and operand.mem.disp in wanted):
                print(f"0x{operand.mem.disp:x} 0x{insn.address:08x} {insn.mnemonic} {insn.op_str}")
