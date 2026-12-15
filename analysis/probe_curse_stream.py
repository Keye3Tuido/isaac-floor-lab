"""Record native curse-room private RNG initialization for Challenge 21."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime
from generation_service import native_input
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBX, UC_X86_REG_EBP


def main():
    request = {"seed": 1, "stage": 1, "stage_type": 0, "challenge_id": 21,
               "all_achievements": True, "curse_mode": "auto"}
    runtime = FloorRuntime(native_input(request, 1), detailed=False)
    observations = []

    def read_safe(address):
        try:
            return runtime.read32(address)
        except Exception:
            return None

    def observe(uc, address, _size, _user):
        ebp = uc.reg_read(UC_X86_REG_EBP)
        edi = uc.reg_read(UC_X86_REG_EDI)
        esi = uc.reg_read(UC_X86_REG_ESI)
        observations.append({"address": address, "edi": edi, "esi": esi, "ebx": uc.reg_read(UC_X86_REG_EBX),
                             "edi_value": read_safe(edi), "esi_value": read_safe(esi),
                             "edi_shifts": [read_safe(edi + offset) for offset in (4, 8, 12)],
                             "local_114": runtime.read32(ebp - 0x114), "local_110": runtime.read32(ebp - 0x110),
                             "level_rng": runtime.read32(runtime.level + 0x182D4)})
        if address == 0x741CFD:
            node = runtime.read32(ebp - 0xFC)
            map_pointer = ebp - 0x11C
            observations[-1].update(map_pointer=map_pointer, map_head=read_safe(map_pointer),
                                    node=node, node_key=read_safe(node + 0x10),
                                    node_nil=read_safe(node + 0x0D),
                                    game_seed_map=runtime.read32(runtime.game + 0x1BBD8))

    for address in (0x741CB8, 0x741CFD, 0x741D03, 0x741DA4, 0x74226F,
                    0x742A8D, 0x742B20, 0x742B91, 0x742BAF, 0x742BF2):
        runtime.uc.hook_add(UC_HOOK_CODE, observe, begin=address, end=address)
    result = runtime.generate()
    output = {"observations": observations,
              "curse_rooms": [room for room in result["rooms"] if room.get("config", {}).get("type") == 10]}
    (ROOT / "results" / "curse-stream-probe.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
