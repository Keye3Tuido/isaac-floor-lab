"""Disassemble the copied Repentance binary and find direct-call candidates."""
from pathlib import Path
import argparse
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("address", type=lambda value: int(value, 0))
    parser.add_argument("size", type=lambda value: int(value, 0), nargs="?", default=0x180)
    parser.add_argument("--xrefs", action="store_true", help="Scan raw E8/E9 candidates; verify them in disassembly")
    parser.add_argument("--output", help="Optional output path below results/")
    args = parser.parse_args()
    path = ROOT / "binary" / "repentance" / "isaac-ng.exe"
    data = path.read_bytes()
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    text = next(section for section in pe.sections if section.Name.startswith(b".text"))
    text_offset = text.PointerToRawData
    text_va = base + text.VirtualAddress
    lines = []
    if args.xrefs:
        for offset in range(text_offset, text_offset + text.SizeOfRawData - 5):
            if data[offset] not in (0xE8, 0xE9):
                continue
            va = text_va + offset - text_offset
            relative = struct.unpack_from("<i", data, offset + 1)[0]
            target = (va + 5 + relative) & 0xFFFFFFFF
            if target == args.address:
                lines.append(f"XREF-CANDIDATE 0x{va:08X} {'call' if data[offset] == 0xE8 else 'jmp'} 0x{target:08X}")
    section = next((section for section in pe.sections
                    if base + section.VirtualAddress <= args.address
                    < base + section.VirtualAddress + section.SizeOfRawData), None)
    if section is None:
        raise SystemExit(f"Address is not file-backed: {args.address:#x}")
    offset = section.PointerToRawData + args.address - base - section.VirtualAddress
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    for insn in md.disasm(data[offset:offset + args.size], args.address):
        lines.append(f"{insn.address:08X}  {insn.bytes.hex():24s} {insn.mnemonic:8s} {insn.op_str}")
    text_output = "\n".join(lines) + "\n"
    if args.output:
        output = ROOT / "results" / args.output
        output.write_text(text_output, encoding="utf-8")
    print(text_output, end="")


if __name__ == "__main__":
    main()
