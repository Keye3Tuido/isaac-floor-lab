"""Execute Repentance v1.7.9b topology with its own relocated native addresses."""
from pathlib import Path
import argparse
import json
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_topology import Runtime, STACK, STOP
from config import binary_version
from unicorn import UC_HOOK_CODE, UcError
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EIP


ADDRESSES = {
    "initialize_topology": 0x0090E6A0,
    "generate_topology": 0x0090E760,
    "generate_ordinary": 0x0070E330,
    "place_room": 0x00706680,
    "select_room_config": 0x007E7180,
    "select_boss": 0x0041D6C0,
    "get_room_config_stage": 0x007E79C0,
    "reset_room_weights": 0x007E5370,
    "get_new_end_room": 0x0090EC90,
    "determine_boss_room": 0x0090F900,
    "descriptor_init_seeds": 0x00705D10,
}
RUNTIME_HOOKS = {
    "malloc": (0x009EC17C,),
    "free": (0x009DDD15, 0x009EC176),
    "memset": (0x009EC152,),
    "memcpy": (0x009EC14C,),
    "memmove": (0x009EC358,),
    "logger": (0x0095E330,),
    "thread_guards": ((0x009EB26F, -1), (0x009EB225, 1)),
}


class RepentanceTopologyRuntime(Runtime):
    def __init__(self):
        self.exe = ROOT / "binary" / "repentance" / "isaac-ng.exe"
        super().__init__(exe=self.exe)

    def call(self, address, ecx, args, stop_at=None):
        try:
            return super().call(address, ecx, args, stop_at)
        except UcError as error:
            eip = self.uc.reg_read(UC_X86_REG_EIP)
            esp = self.uc.reg_read(UC_X86_REG_ESP)
            stack = [f"0x{self.read32(esp + offset):08X}" for offset in range(0, 24, 4)]
            recent = [f"0x{value:08X}" for value in getattr(self, "recent_addresses", [])]
            raise RuntimeError(f"native call 0x{address:08X} failed at EIP=0x{eip:08X}, "
                               f"ESP=0x{esp:08X}, stack={stack}, recent={recent}: {error}") from error

    def _hooks(self):
        self.recent_addresses = []
        def allocate(uc, _address, _size, _user):
            self.ret(self.alloc(self.read32(uc.reg_read(UC_X86_REG_ESP) + 4)))
        for address in RUNTIME_HOOKS["malloc"]:
            self.uc.hook_add(UC_HOOK_CODE, allocate, begin=address, end=address)

        def deallocate(uc, _address, _size, _user):
            self.free(self.read32(uc.reg_read(UC_X86_REG_ESP) + 4))
            self.ret(0)
        for address in RUNTIME_HOOKS["free"]:
            self.uc.hook_add(UC_HOOK_CODE, deallocate, begin=address, end=address)

        def memory_function(uc, address, _size, _user):
            esp = uc.reg_read(UC_X86_REG_ESP)
            dest, source, count = (self.read32(esp + offset) for offset in (4, 8, 12))
            if address == RUNTIME_HOOKS["memset"][0]:
                uc.mem_write(dest, bytes([source & 0xFF]) * count)
            else:
                uc.mem_write(dest, bytes(uc.mem_read(source, count)))
            self.ret(dest)
        for name in ("memset", "memcpy", "memmove"):
            for address in RUNTIME_HOOKS[name]:
                self.uc.hook_add(UC_HOOK_CODE, memory_function, begin=address, end=address)

        def noop(uc, _address, _size, _user):
            self.ret(0)
        for address in RUNTIME_HOOKS["logger"]:
            self.uc.hook_add(UC_HOOK_CODE, noop, begin=address, end=address)

        def thread_guard(uc, _address, _size, _user, guard_value):
            guard = self.read32(uc.reg_read(UC_X86_REG_ESP) + 4)
            self.write32(guard, guard_value)
            self.ret(0)
        for address, guard_value in RUNTIME_HOOKS["thread_guards"]:
            def guard_hook(uc, address, size, user, guard_value=guard_value):
                thread_guard(uc, address, size, user, guard_value)
            self.uc.hook_add(UC_HOOK_CODE, guard_hook, begin=address, end=address)

        def stop(uc, _address, _size, _user):
            uc.emu_stop()
        self.uc.hook_add(UC_HOOK_CODE, stop, begin=STOP, end=STOP)

        def count(uc, _address, size, _user):
            self.recent_addresses.append(_address)
            if len(self.recent_addresses) > 24:
                del self.recent_addresses[0]
            self.instructions += size
            if self.instructions > 30000000:
                raise RuntimeError("instruction limit exceeded")
        self.uc.hook_add(UC_HOOK_CODE, count)

    def generate(self, seed, target=7, min_dead_ends=5, shapes=0x1FFF, xl=False, void=False,
                 start=(6, 6, 1)):
        this = self.alloc(0x400)
        self.last_this = this
        self.call(ADDRESSES["initialize_topology"], this, [seed])
        descriptor = self.alloc(0x60)
        start_x, start_y, start_shape = start
        for offset, value in ((0x08, start_x), (0x0C, start_y), (0x18, start_shape), (0x20, -1),
                              (0x28, -1), (0x2C, -1), (0x40, 0), (0x44, 0)):
            self.write32(descriptor + offset, value)
        sentinel = self.alloc(0x14)
        for offset, value in ((0, sentinel), (4, sentinel), (8, sentinel)):
            self.write32(sentinel + offset, value)
        self.uc.mem_write(sentinel + 0xC, b"\x01\x01")
        self.write32(descriptor + 0x30, sentinel)
        shape_mask = self.alloc(4)
        self.write32(shape_mask, shapes)
        self.call(ADDRESSES["generate_topology"], this,
                  [target, 0, int(xl), int(void), shape_mask, min_dead_ends, descriptor])
        begin, end = self.read32(this + 0x364), self.read32(this + 0x368)
        rooms = []
        for index, pointer in enumerate(range(begin, end, 0x48)):
            fields = struct.unpack("<18i", self.uc.mem_read(pointer, 0x48))
            rooms.append({
                "index": index, "x": fields[2], "y": fields[3], "shape": fields[6],
                "direction": fields[8], "px": fields[10], "py": fields[11],
                "required_doors": fields[7], "dead_end": bool(fields[15]),
                "distance": fields[16], "invisible": bool(fields[17]),
            })
        dead_begin, dead_end = self.read32(this + 0x370), self.read32(this + 0x374)
        dead_indices = [self.read32(pointer) for pointer in range(dead_begin, dead_end, 4)]
        for room in rooms:
            room["dead_end"] = room["index"] in dead_indices
        return {
            "version": binary_version(self.exe), "seed": seed, "target": target,
            "min_dead_ends": min_dead_ends, "rng_after": self.read32(this),
            "rooms": rooms, "dead_ends": dead_indices,
            "addresses": {name: f"0x{value:08X}" for name, value in ADDRESSES.items()},
        }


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
    result = RepentanceTopologyRuntime().generate(
        args.seed, args.target, args.min_dead_ends, args.shapes, args.xl, args.void)
    text = json.dumps(result, indent=2)
    if args.output:
        (ROOT / args.output).write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
