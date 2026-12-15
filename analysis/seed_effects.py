"""Original x86 seed-name parsing and combination validation."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn.x86_const import UC_X86_REG_EAX
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_IMM, X86_OP_MEM


class SeedEffectRuntime:
    def __init__(self):
        self.runtime = FloorRuntime(NativeInput(), detailed=False)
        self._init_native_tables()

    def _init_native_tables(self):
        # The PE's own 0xA018D0 inserts these pairs through 0xA01FD0 and 0xA03F50.
        # Reproduce only its std::set storage initialization; execute all queries and
        # insertions with the original x86 routines rather than a Python conflict list.
        runtime = self.runtime
        section = next(section for section in runtime.pe.sections
                       if section.VirtualAddress + runtime.base <= 0xA01A7A < section.VirtualAddress + runtime.base + section.SizeOfRawData)
        offset = section.PointerToRawData + 0xA01A7A - runtime.base - section.VirtualAddress
        md = Cs(CS_ARCH_X86, CS_MODE_32)
        md.detail = True
        pairs, disabled, first = [], [], None
        for instruction in md.disasm(runtime.data[offset:offset + 0xA01E73 - 0xA01A7A], 0xA01A7A):
            if instruction.mnemonic == "mov" and instruction.op_str.startswith("edx,"):
                first = instruction.operands[1].imm
            elif instruction.mnemonic == "lea" and instruction.op_str.startswith("ecx, [edx"):
                pairs.append((first, first + instruction.operands[1].mem.disp))
            elif instruction.mnemonic == "mov" and instruction.op_str.startswith("dword ptr [ebp - 0x2c],"):
                disabled.append(instruction.operands[1].imm)
        begin = runtime.alloc(81 * 8)
        for index in range(81):
            runtime.write32(begin + index * 8, runtime._empty_map())
        for address in (0xC9F93C, 0xC9F940, 0xC9F944):
            runtime.write32(address, begin)
        runtime.write32(0xC9F940, begin + 81 * 8)
        runtime.write32(0xC9F944, begin + 81 * 8)
        runtime.write32(0xC9F948, runtime._empty_map())
        runtime.write32(0xC9F94C, 0)
        from unicorn.x86_const import UC_X86_REG_EDX
        for first, second in pairs:
            runtime.uc.reg_write(UC_X86_REG_EDX, second)
            runtime.call(0xA01FD0, first, [])
        for ident in disabled:
            result = runtime.alloc(8)
            runtime.call(0xA03F50, 0xC9F948, [result, ident])
        self.native_table = {"pairs": pairs, "disabled": disabled}

    def parse(self, text):
        text = text.strip().upper()
        raw = text.encode("ascii")
        if not 1 <= len(raw) <= 15:
            return 0
        import struct
        # The original passes the std::string object itself on the stack. Its
        # small-string payload is not a pointer to an out-of-line C string.
        inline = raw + b"\x00" * (16 - len(raw))
        args = list(struct.unpack("<4I", inline)) + [len(raw), 15]
        self.runtime.call(0xA02190, 0, args)
        return self.runtime.uc.reg_read(UC_X86_REG_EAX)

    def banned(self, first, second):
        self.runtime.call(0xA01EF0, 0, [first, second])
        return bool(self.runtime.uc.reg_read(UC_X86_REG_EAX) & 0xFF)

    def can_add(self, selected, candidate):
        self.runtime._init_seed_map(self.runtime._empty_map(selected))
        self.runtime.call(0xA02020, self.runtime.game + 0x1BB84, [candidate])
        return bool(self.runtime.uc.reg_read(UC_X86_REG_EAX) & 0xFF)

    def inspect(self, selected):
        return {"selected": list(selected),
                "allowed": {str(candidate): self.can_add(selected, candidate) for candidate in range(1, 81)}}


def main():
    runtime = SeedEffectRuntime()
    names = ["B911 99AC", "HARDMODE", "BRTL EYNS", "T0T0T0T0", "P1NG P0NG"]
    result = {"names": {name: runtime.parse(name) for name in names},
              "can_add": {str(candidate): runtime.can_add([], candidate) for candidate in (1, 2, 3, 4, 5, 6, 7, 8, 56, 70, 80)},
              "banned_pairs": [[first, second] for first in range(1, 81) for second in range(first + 1, 81)
                               if runtime.banned(first, second)]}
    (ROOT / "results" / "seed_effect_native_probe.json").write_text(__import__("json").dumps(result, indent=2), encoding="utf-8")
    print(__import__("json").dumps(result, indent=2))


if __name__ == "__main__":
    main()
