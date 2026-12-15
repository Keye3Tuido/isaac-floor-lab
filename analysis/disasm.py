from pathlib import Path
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
md = Cs(CS_ARCH_X86, CS_MODE_32)

start = int(sys.argv[1], 0)
size = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x400
for section in pe.sections:
    va = base + section.VirtualAddress
    if va <= start < va + section.SizeOfRawData:
        offset = section.PointerToRawData + start - va
        chunk = data[offset:offset + size]
        for insn in md.disasm(chunk, start):
            print(f"{insn.address:08x}  {insn.bytes.hex():24s} {insn.mnemonic:8s} {insn.op_str}")
        break
else:
    raise SystemExit(f"Address not in a file-backed section: {start:#x}")
