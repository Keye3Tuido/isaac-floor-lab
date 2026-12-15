"""Observe the native Challenge 44 descriptor tail without changing its results."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime
from generation_service import native_input
from unicorn import Uc, UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP


def main():
    request = {"seed": 1, "stage": 1, "stage_type": 0, "challenge_id": 44,
               "all_achievements": True, "curse_mode": "auto"}
    runtime = FloorRuntime(native_input(request, 1), detailed=False)
    observations = []
    addresses = (0x758ECF, 0x758EE3, 0x758F5D, 0x758F94, 0x758FDD,
                 0x75901B, 0x759027, 0x759090, 0x759096, 0x7590C8, 0x7591D6)

    def observe(uc, address, _size, _user):
        ebp = uc.reg_read(UC_X86_REG_EBP)
        esi = uc.reg_read(UC_X86_REG_ESI)
        if address == 0x758F94:
            runtime._watch_rng(ebp - 0x3CC, "angel_local")
        observations.append({"address": address, "esi": esi, "edi": uc.reg_read(UC_X86_REG_EDI),
                             "level_rng_address": runtime.level + 0x182D4,
                             "level_rng": runtime.read32(runtime.level + 0x182D4),
                             "esi_value": runtime.read32(esi),
                             "esi_shifts": [runtime.read32(esi + offset) for offset in (4, 8, 12)],
                             "local_3cc": runtime.read32(ebp - 0x3CC),
                             "local_3c8": runtime.read32(ebp - 0x3C8),
                             "local_3c4": runtime.read32(ebp - 0x3C4),
                             "local_3c0": runtime.read32(ebp - 0x3C0)})

    for address in addresses:
        runtime.uc.hook_add(UC_HOOK_CODE, observe, begin=address, end=address)
    result = runtime.generate()
    output = {"observations": observations, "level_rng": result["level_rng"],
              "angel_rng": [event for event in result["rng_events"] if event["stream"] == "angel_local"],
              "selections": [event for event in result["events"]
                             if event["name"] == "SelectRoomConfig" and event["phase"] == "enter"][-3:]}
    (ROOT / "results" / "challenge44-tail-probe.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
