"""Construct native RoomConfig records from STB and execute the original selector.

No room is returned by a Python hook: 0x00835240 and 0x008358b0 execute their
original machine code over the reconstructed 0x5c-byte native records.
"""
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_topology import Runtime
from room_config import RoomLibrary, parse_stb
from config import resources_dir
from unicorn.x86_const import UC_X86_REG_EAX


class RoomRuntime(Runtime):
    def __init__(self):
        super().__init__()
        self.library = RoomLibrary(resources_dir() / "rooms")
        # Includes the eight 0x320-byte entrance-history records ending at
        # 0x6a1bc; room allocations must not alias those persistent fields.
        self.game = self.alloc(0x70000)
        self.write32(0xC9A5F8, self.game)
        self.write32(0xC9B194, self.alloc(0x30000))
        self.room_manager = self.game + 0x18910
        self.config_addresses = {}
        self._init_empty_seed_map()
        self._init_room_records()

    def _init_empty_seed_map(self):
        # 0x0042ab70 expects an MSVC std::map sentinel with is-nil at +0x0d.
        head = self.alloc(0x20)
        for offset in (0, 4, 8):
            self.write32(head + offset, head)
        self.uc.mem_write(head + 0x0D, b"\x01")
        self.write32(self.game + 0x1BBD8, head)

    def _init_room_records(self):
        for stage, normal_rooms in self.library.stages.items():
            record = self.room_manager + stage * 0xC4
            greed_file = self.library.root / "greed" / f"{stage:02d}.{self.library.names[stage]}.stb"
            # 0x008358b0 selects the second 0x2c-byte library for game mode 2/3.
            # It is not the ordinary STB reused under a different stage number.
            variants = [normal_rooms]
            variants.append(parse_stb(greed_file, stage) if greed_file.exists() else normal_rooms)
            for mode, rooms in enumerate(variants):
                address = self.alloc(len(rooms) * 0x5C)
                for index, room in enumerate(rooms):
                    pointer = address + index * 0x5C
                    self.config_addresses[pointer] = room
                    # 0x0083385e and 0x008336ec: the loader preserves the
                    # source stage and the normal/Greed library selector here.
                    # Quest history serializes these fields into its door links.
                    self.write32(pointer + 0x00, stage)
                    self.write32(pointer + 0x04, mode)
                    self.write32(pointer + 0x08, room.type)
                    self.write32(pointer + 0x0C, room.variant)
                    self.write32(pointer + 0x10, room.subtype)
                    self.write32(pointer + 0x2C, room.difficulty)
                    self.uc.mem_write(pointer + 0x34, struct.pack("<f", room.weight))
                    self.write32(pointer + 0x38, room.doors)
                    # 0x007407f3/0x00740808 consume STB pixel dimensions.
                    self.uc.mem_write(pointer + 0x46, bytes([room.width, room.height]))
                    self.write32(pointer + 0x48, room.shape)
                variant = record + 0x64 + mode * 0x2C
                self.write32(variant + 0x10, 1)  # loader says data present
                self.write32(variant + 0x18, address)
                self.write32(variant + 0x1C, len(rooms))
                self.uc.mem_write(variant + 0x28, b"\x01")

    def filter(self, stage, room_type=1, shape=13, min_variant=0,
               max_variant=0xFFFFFFFF, min_difficulty=1, max_difficulty=10,
               required_doors=0, subtype=-1, mode=-1):
        output = self.alloc(0x0C)
        mask = self.alloc(0x20)
        self.write32(mask, required_doors)
        self.call(0x8358B0, self.room_manager,
                  [output, stage, room_type, shape, min_variant, max_variant,
                   min_difficulty, max_difficulty, mask, subtype, mode])
        begin, end = self.read32(output), self.read32(output + 4)
        return [self.read32(pointer) for pointer in range(begin, end, 4)]

    def select(self, seed, stage, room_type=1, shape=13, min_variant=0,
               max_variant=0xFFFFFFFF, min_difficulty=1, max_difficulty=10,
               required_doors=0, subtype=-1, reduce_weight=True, mode=-1):
        mask = self.alloc(0x20)
        self.write32(mask, required_doors)
        args = [seed, int(reduce_weight), stage, room_type, shape, min_variant, max_variant,
                min_difficulty, max_difficulty, mask, subtype, mode]
        self.call(0x835240, self.room_manager, args)
        pointer = self.uc.reg_read(UC_X86_REG_EAX)
        room = self.config_addresses.get(pointer)
        if room is None:
            return None
        return {"pointer": pointer, "stage": room.stage, "index": room.index,
                "type": room.type, "variant": room.variant, "subtype": room.subtype,
                "weight": struct.unpack("<f", self.uc.mem_read(pointer + 0x34, 4))[0]}


if __name__ == "__main__":
    runtime = RoomRuntime()
    result = runtime.select(1, 1, room_type=4, min_difficulty=1, max_difficulty=5)
    print(result)
