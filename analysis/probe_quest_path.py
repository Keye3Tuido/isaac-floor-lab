"""Dump the exact structures returned by 0x009c55a0."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EBP, UC_X86_REG_EAX


def main():
    runtime = FloorRuntime(NativeInput(run_seed=1, stage=4, stage_type=4,
                                        all_achievements=True, planetarium_unlocked=True), detailed=False)
    nodes = []
    def returned(uc, address, size, user):
        room = uc.reg_read(UC_X86_REG_EAX)
        ebp = uc.reg_read(UC_X86_REG_EBP)
        nodes.append({"args": [runtime.read32(ebp + offset) for offset in range(8, 0x20, 4)],
                      "x": runtime.read32(room + 8), "y": runtime.read32(room + 0x0C),
                      "shape": runtime.read32(room + 0x18), "required": runtime.read32(room + 0x1C),
                      "direction": runtime.read32(room + 0x20),
                      "parent_x": runtime.read32(room + 0x28), "parent_y": runtime.read32(room + 0x2C),
                      "distance": runtime.read32(room + 0x40)})
    runtime.uc.hook_add(UC_HOOK_CODE, returned, begin=0x9C56B3, end=0x9C56B3)
    states = []
    for address in (0x744C68, 0x744D13, 0x744DBC, 0x7573E2, 0x757554, 0x75766B):
        def state(uc, site, size, user, address=address):
            states.append({"site": address, "level_seed": runtime.read32(runtime.level + 0x182D4)})
        runtime.uc.hook_add(UC_HOOK_CODE, state, begin=address, end=address)
    result = runtime.generate()
    report = {"nodes": nodes, "states": states, "room_count": result["room_count"]}
    (ROOT / "results/quest_path_structures.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
