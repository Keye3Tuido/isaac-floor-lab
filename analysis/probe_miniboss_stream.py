"""Observe native miniboss probability and placement RNG ownership."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime
from generation_service import native_input
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EBP, UC_X86_REG_ECX


def main():
    challenge = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    request = {"seed": 1, "stage": 1, "stage_type": 0, "challenge_id": challenge,
               "all_achievements": True, "curse_mode": "auto"}
    runtime = FloorRuntime(native_input(request, 1), detailed=False)
    rows = []

    def observe(uc, address, _size, _user):
        edi = uc.reg_read(UC_X86_REG_EDI)
        rows.append({"address": address, "edi": edi, "esi": uc.reg_read(UC_X86_REG_ESI),
                     "eax": uc.reg_read(UC_X86_REG_EAX), "ebx": uc.reg_read(UC_X86_REG_EBX),
                     "edi_seed": runtime.read32(edi),
                     "level_address": runtime.level + 0x182D4,
                     "level_seed": runtime.read32(runtime.level + 0x182D4),
                     "history": runtime.read32(runtime.game + 0x26558),
                     "vector": ([runtime.read32(uc.reg_read(UC_X86_REG_ECX) + index * 4)
                                 for index in range(6)] if address == 0x74317D else None)})

    for address in (0x742EF8, 0x743172, 0x74317D, 0x7431C3, 0x743229, 0x743343, 0x7433A3):
        runtime.uc.hook_add(UC_HOOK_CODE, observe, begin=address, end=address)
    result = runtime.generate()
    output = {"observations": rows,
              "minibosses": [room for room in result["rooms"] if room.get("config", {}).get("type") == 6]}
    (ROOT / "results" / "miniboss-stream-probe.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
