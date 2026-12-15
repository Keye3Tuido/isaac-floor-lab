from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "pylibs"))
import pefile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from config import native_exe
data = native_exe().read_bytes()
pe = pefile.PE(data=data, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
text = next(s for s in pe.sections if s.Name.startswith(b".text"))
start = text.PointerToRawData
end = start + text.SizeOfRawData
va0 = base + text.VirtualAddress
wanted = {int(arg, 0) for arg in sys.argv[1:]}
for off in range(start, end - 5):
    op = data[off]
    if op != 0xE8 and op != 0xE9:
        continue
    va = va0 + off - start
    rel = struct.unpack_from("<i", data, off + 1)[0]
    target = (va + 5 + rel) & 0xFFFFFFFF
    if target in wanted:
        print(f"0x{va:08x} {'call' if op == 0xE8 else 'jmp'} 0x{target:08x}")
