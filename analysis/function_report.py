"""Disassemble a known native function and inventory direct calls and state reads.

This is an evidence index, not a guessed decompilation. Function boundaries are
supplied from prologue/return/xref analysis in the local v1.9.7.20.J514 binary.
"""
from pathlib import Path
import argparse
import collections
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_EIP

NAMES = {
    0x00740cf0: "PlaceSpecialRooms",
    0x007487d0: "GenerateOrdinaryLayout",
    0x0074a920: "GenerateQuestFloor",
    0x0074b010: "GenerateGreedLayout",
    0x007523e0: "GenerateBlueWomb",
    0x00755e60: "GenerateHome",
    0x00758890: "GenerateChallengeFloor",
    0x0074da50: "PopulateOrdinaryRooms",
    0x00422870: "BossPoolFloorCommit",
    0x004235d0: "SelectBoss",
    0x00835240: "SelectRoomConfig",
    0x009c5420: "GenerateTopology",
    0x009c68e0: "TakeBossDeadEnd",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("address", type=lambda value: int(value, 0))
    parser.add_argument("size", type=lambda value: int(value, 0))
    parser.add_argument("--name")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "simulator"))
    from config import native_exe
    data = native_exe().read_bytes()
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    start = args.address
    section = next(s for s in pe.sections if base + s.VirtualAddress <= start < base + s.VirtualAddress + s.SizeOfRawData)
    offset = section.PointerToRawData + start - base - section.VirtualAddress
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = True
    calls, offsets, instructions = [], collections.Counter(), []
    for insn in md.disasm(data[offset:offset + args.size], start):
        instructions.append(f"{insn.address:08x}  {insn.bytes.hex():24s} {insn.mnemonic:8s} {insn.op_str}")
        if insn.mnemonic == "call" and insn.operands and insn.operands[0].type == X86_OP_IMM:
            calls.append({"site": insn.address, "target": insn.operands[0].imm,
                          "name": NAMES.get(insn.operands[0].imm, f"sub_{insn.operands[0].imm:08x}")})
        for operand in insn.operands:
            if operand.type == X86_OP_MEM and operand.mem.base not in (0, X86_REG_EIP) and operand.mem.disp:
                # Preserve the displacement as a search hint, not a type claim.
                if operand.mem.disp >= 0x18000:
                    offsets[hex(operand.mem.disp)] += 1
    name = args.name or NAMES.get(start, f"function_{start:08x}")
    (ROOT / "analysis" / f"{name}.disasm.txt").write_text("\n".join(instructions) + "\n", encoding="utf-8")
    report = {"binary": "isaac-ng.exe v1.9.7.20.J514", "entry": start, "size": args.size,
              "name": name, "instructions": len(instructions), "direct_calls": calls,
              "large_offsets": dict(offsets)}
    (ROOT / "analysis" / f"{name}.calls.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    unique = {call["target"]: call["name"] for call in calls}
    print(f"{name} {start:#x}: {len(instructions)} instructions, {len(calls)} direct calls, {len(unique)} targets")
    for target, target_name in sorted(unique.items()):
        sites = [f"{call['site']:08x}" for call in calls if call["target"] == target]
        print(f"0x{target:08x} {target_name}: {', '.join(sites)}")


if __name__ == "__main__":
    main()
