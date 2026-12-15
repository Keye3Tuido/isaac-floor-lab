"""Execute the current binary's topology routines under a tiny controlled x86 runtime.

This is a verification harness, not a translation of the algorithm. It loads the
copied PE and replaces only allocation, memory, logging and thread-runtime services.
"""
from pathlib import Path
import argparse
import json
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "pylibs"))
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UcError
from unicorn.x86_const import *
from config import native_exe

ROOT = Path(__file__).resolve().parents[1]
U32 = lambda value: value & 0xFFFFFFFF
STOP = 0x1000
STACK = 0x20000000
HEAP = 0x2000000


class Runtime:
    def __init__(self, exe=None):
        self.data = Path(exe).read_bytes() if exe is not None else native_exe().read_bytes()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(self.base, 0x1000000 - self.base)
        for section in self.pe.sections:
            self.uc.mem_write(self.base + section.VirtualAddress, section.get_data())
        self.heap_size = getattr(self, "heap_size", 0x4000000)
        self.uc.mem_map(HEAP, self.heap_size)
        self.uc.mem_map(STACK, 0x100000)
        self.uc.mem_map(0, 0x1000)
        self.uc.mem_write(0x2C, struct.pack("<I", 0x800))
        self.uc.mem_write(0x800, struct.pack("<I", 0x800))
        self.uc.mem_write(0x80C, struct.pack("<i", -1))
        self.heap_next = HEAP + 0x10000
        self.alloc_sizes = {}
        self.free_by_size = {}
        self.instructions = 0
        self.calls = []
        self._hooks()

    def read32(self, address):
        return struct.unpack("<I", self.uc.mem_read(address, 4))[0]

    def write32(self, address, value):
        self.uc.mem_write(address, struct.pack("<I", U32(value)))

    def ret(self, value=0, pop=0):
        esp = self.uc.reg_read(UC_X86_REG_ESP)
        target = self.read32(esp)
        self.uc.reg_write(UC_X86_REG_EAX, U32(value))
        self.uc.reg_write(UC_X86_REG_ESP, esp + 4 + pop)
        self.uc.reg_write(UC_X86_REG_EIP, target)

    def alloc(self, size):
        size = max(1, size)
        # Keep deterministic zero-initialized storage for every allocation.
        # The enlarged arena covers the bounded native descriptor cleanup;
        # reusing a partially initialized block would change topology state.
        result = (self.heap_next + 15) & ~15
        self.heap_next = result + ((size + 15) & ~15)
        if self.heap_next >= HEAP + self.heap_size:
            raise MemoryError("emulation heap exhausted")
        self.alloc_sizes[result] = size
        return result

    def free(self, pointer):
        size = self.alloc_sizes.pop(pointer, None)
        if size is not None:
            self.free_by_size.setdefault(size, []).append(pointer)

    def _hooks(self):
        for address in (0xA28DD0,):
            def allocator(uc, _address, _size, _user, address=address):
                self.ret(self.alloc(self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)))
            self.uc.hook_add(UC_HOOK_CODE, allocator, begin=address, end=address)
        for address in (0x40E180,):
            def array_allocator(uc, _address, _size, _user):
                size = self.uc.reg_read(UC_X86_REG_ECX)
                if size < 0x1000:
                    self.ret(self.alloc(size))
                    return
                # 0x0040e189..0x0040e1a5: over-allocate, align, and preserve
                # the original pointer immediately before the returned block.
                raw = self.alloc(size + 0x23)
                aligned = (raw + 0x23) & ~0x1F
                self.write32(aligned - 4, raw)
                self.alloc_sizes[aligned] = size
                self.ret(aligned)
            self.uc.hook_add(UC_HOOK_CODE, array_allocator, begin=address, end=address)
        def deallocate(uc, _address, _size, _user):
            pointer = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
            self.free(pointer)
            self.ret(0)
        self.uc.hook_add(UC_HOOK_CODE, deallocate, begin=0xB1000C, end=0xB1000C)
        def noop(uc, _address, _size, _user):
            self.ret(0)
        self.uc.hook_add(UC_HOOK_CODE, noop, begin=0xA2AC20, end=0xA2AC20)
        for address, guard_value in ((0xB10170, -1), (0xB10126, 1)):
            def thread_guard(uc, _address, _size, _user, guard_value=guard_value):
                guard = self.read32(self.uc.reg_read(UC_X86_REG_ESP) + 4)
                self.write32(guard, guard_value)
                self.ret(0)
            self.uc.hook_add(UC_HOOK_CODE, thread_guard, begin=address, end=address)
        for address in (0xB114D5, 0xB1181D):
            def memory_function(uc, address, _size, _user):
                esp = self.uc.reg_read(UC_X86_REG_ESP)
                dest, source, count = (self.read32(esp + i) for i in (4, 8, 12))
                if address == 0xB114D5:
                    self.uc.mem_write(dest, bytes([source & 0xFF]) * count)
                else:
                    self.uc.mem_write(dest, bytes(self.uc.mem_read(source, count)))
                self.ret(dest)
            self.uc.hook_add(UC_HOOK_CODE, memory_function, begin=address, end=address)
        def stop(uc, _address, _size, _user):
            uc.emu_stop()
        self.uc.hook_add(UC_HOOK_CODE, stop, begin=STOP, end=STOP)
        def count(uc, _address, size, _user):
            self.instructions += size
            if self.instructions > getattr(self, "instruction_limit", 30000000):
                raise RuntimeError("instruction limit exceeded")
        self.uc.hook_add(UC_HOOK_CODE, count)

    def call(self, address, ecx, args, stop_at=None):
        # MSVC expects EBP to be 16-byte aligned after its push in functions using movaps.
        esp = STACK + 0xFFF8
        for value in reversed(args):
            esp -= 4
            self.uc.mem_write(esp, struct.pack("<I", U32(value)))
        esp -= 4
        self.uc.mem_write(esp, struct.pack("<I", STOP))
        self.uc.reg_write(UC_X86_REG_ESP, esp)
        self.uc.reg_write(UC_X86_REG_ECX, U32(ecx))
        self.uc.reg_write(UC_X86_REG_EIP, address)
        self.instructions = 0
        if stop_at is not None:
            def stop_fragment(uc, _address, _size, _user):
                uc.emu_stop()
            self.uc.hook_add(UC_HOOK_CODE, stop_fragment, begin=stop_at, end=stop_at)
        self.uc.emu_start(address, STOP)

    def select_boss(self, shape, doors, third=0):
        """Call 0x009c68e0 on the most recently generated layout."""
        mask = self.alloc(0x20)
        for slot in range(8):
            if doors & (1 << slot):
                self.write32(mask + (slot // 32) * 4, self.read32(mask + (slot // 32) * 4) | (1 << (slot % 32)))
        self.call(0x9C68E0, self.last_this, [shape, mask, third])
        pointer = self.uc.reg_read(UC_X86_REG_EAX)
        if not pointer:
            return None
        index = (pointer - self.read32(self.last_this + 0x364)) // 0x48
        fields = struct.unpack("<18i", self.uc.mem_read(pointer, 0x48))
        return {"index": index, "x": fields[2], "y": fields[3], "shape": fields[6],
                "direction": fields[8], "px": fields[10], "py": fields[11], "distance": fields[16]}

    def select_boss_pool(self, stage, stage_type, rcs, seed, entries, double_trouble=0,
                         seen=(), temporary=()):
        """Execute 0x004235d0 with explicit boss history and a minimal pool state."""
        manager = self.alloc(0x1000)
        record = manager + rcs * 0x3C
        entry_pointer = self.alloc(len(entries) * 0x14)
        for index, (boss_id, weight) in enumerate(entries):
            entry = entry_pointer + index * 0x14
            self.write32(entry, boss_id)
            self.uc.mem_write(entry + 4, struct.pack("<f", weight))
            self.uc.mem_write(entry + 8, struct.pack("<f", weight))
            self.write32(entry + 0x0C, -1)
            self.write32(entry + 0x10, 0)
        total = struct.unpack("<f", struct.pack("<f", sum(weight for _id, weight in entries)))[0]
        for offset, value in ((0x18, entry_pointer), (0x1C, entry_pointer + len(entries) * 0x14),
                              (0x24, total), (0x28, seed), (0x2C, 2), (0x30, 21), (0x34, 9),
                              (0x38, double_trouble)):
            if offset == 0x24:
                self.uc.mem_write(record + offset, struct.pack("<f", value))
            else:
                self.write32(record + offset, value)
        unlocked = self.alloc(0x40)
        temporary_flags = self.alloc(0x40)
        for boss_id in seen:
            self.write32(unlocked + (boss_id // 32) * 4,
                         self.read32(unlocked + (boss_id // 32) * 4) | (1 << (boss_id % 32)))
        for boss_id in temporary:
            self.write32(temporary_flags + (boss_id // 32) * 4,
                         self.read32(temporary_flags + (boss_id // 32) * 4) | (1 << (boss_id % 32)))
        self.write32(manager + 0x8AC, unlocked)
        self.write32(manager + 0x8BC, temporary_flags)
        self.write32(0xC9A5F8, self.alloc(0x30000))
        self.write32(0xC9B194, self.alloc(0x1000))
        self.call(0x4235D0, manager, [stage, stage_type])
        boss_id = struct.unpack("<i", struct.pack("<I", self.uc.reg_read(UC_X86_REG_EAX)))[0]
        return {"boss_id": boss_id, "rng_after": self.read32(record + 0x28)}

    def generate(self, seed, target=7, min_dead_ends=5, shapes=0x1FFF, xl=False, void=False,
                 start=(6, 6, 1)):
        this = self.alloc(0x400)
        self.last_this = this
        self.call(0x9C5360, this, [seed])
        descriptor = self.alloc(0x60)
        start_x, start_y, start_shape = start
        for offset, value in ((0x08, start_x), (0x0C, start_y), (0x18, start_shape), (0x20, -1),
                              (0x28, -1), (0x2C, -1), (0x40, 0), (0x44, 0)):
            self.write32(descriptor + offset, value)
        # 0x0074939c..0x007493ac: the start descriptor owns a self-linked
        # sentinel at +0x30. It is required by the room copy constructor.
        sentinel = self.alloc(0x14)
        for offset, value in ((0, sentinel), (4, sentinel), (8, sentinel)):
            self.write32(sentinel + offset, value)
        self.uc.mem_write(sentinel + 0xC, b"\x01\x01")
        self.write32(descriptor + 0x30, sentinel)
        shape_mask = self.alloc(4)
        self.write32(shape_mask, shapes)
        self.call(0x9C5420, this, [target, 0, int(xl), int(void), shape_mask, min_dead_ends, descriptor])
        begin, end = self.read32(this + 0x364), self.read32(this + 0x368)
        rooms = []
        for index, pointer in enumerate(range(begin, end, 0x48)):
            fields = struct.unpack("<18i", self.uc.mem_read(pointer, 0x48))
            rooms.append({
                "index": index, "x": fields[2], "y": fields[3], "shape": fields[6],
                "direction": fields[8], "px": fields[10], "py": fields[11],
                "required_doors": fields[7],
                "dead_end": bool(fields[15]), "distance": fields[16], "invisible": bool(fields[17]),
                "address": pointer,
            })
        dead_begin, dead_end = self.read32(this + 0x370), self.read32(this + 0x374)
        dead_indices = [self.read32(p) for p in range(dead_begin, dead_end, 4)]
        for room in rooms:
            room["dead_end"] = room["index"] in dead_indices
            del room["address"]
        return {"seed": seed, "target": target, "min_dead_ends": min_dead_ends,
                "rng_after": self.read32(this), "rooms": rooms, "dead_ends": dead_indices}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("seed", type=lambda value: int(value, 0))
    parser.add_argument("--target", type=int, default=7)
    parser.add_argument("--min-dead-ends", type=int, default=5)
    parser.add_argument("--shapes", type=lambda value: int(value, 0), default=0x1FFF)
    parser.add_argument("--xl", action="store_true")
    parser.add_argument("--void", action="store_true")
    parser.add_argument("--output")
    args = parser.parse_args()
    result = Runtime().generate(args.seed, args.target, args.min_dead_ends, args.shapes, args.xl, args.void)
    text = json.dumps(result, indent=2)
    if args.output:
        (ROOT / args.output).write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
