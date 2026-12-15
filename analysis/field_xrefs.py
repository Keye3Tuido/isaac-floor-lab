"""Find exact native instructions referencing a structure displacement."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_MEM

wanted = {int(value, 0) for value in sys.argv[1:]}
if not wanted:
    raise SystemExit("usage: python analysis/field_xrefs.py 0x314 [other offsets]")
sys.path.insert(0, str(ROOT / "simulator"))
from config import native_exe
pe = pefile.PE(str(native_exe()), fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True
md.skipdata = True
for section in pe.sections:
    if not section.Name.startswith(b".text"):
        continue
    for insn in md.disasm(section.get_data(), base + section.VirtualAddress):
        if insn.id == 0:
            continue
        if any(operand.type == X86_OP_MEM and operand.mem.disp in wanted for operand in insn.operands):
            print(f"{insn.address:08x}  {insn.mnemonic:8s} {insn.op_str}")
