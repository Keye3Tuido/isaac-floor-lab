"""Capture one ordinary challenge's native initialization failure cheaply."""
from pathlib import Path
import json
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime
from generation_service import native_input
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ECX, UC_X86_REG_ESP


def main():
    challenge = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    request = {"seed": 1, "stage": 1, "stage_type": 0, "challenge_id": challenge,
               "all_achievements": True, "curse_mode": "auto"}
    runtime = FloorRuntime(native_input(request, 1), detailed=False, instruction_limit=30000000)
    queries = []

    def query(uc, address, _size, _user):
        if len(queries) >= 30:
            return
        ecx = uc.reg_read(UC_X86_REG_ECX)
        esp = uc.reg_read(UC_X86_REG_ESP)
        queries.append({"address": address, "map_pointer": ecx,
                        "head": runtime.read32(ecx) if ecx else None,
                        "key": runtime.read32(esp + 8),
                        "return_address": runtime.read32(esp)})

    runtime.uc.hook_add(UC_HOOK_CODE, query, begin=0x42AB70, end=0x42AB70)
    try:
        result = runtime.generate()
        print("generated", result["room_count"])
    except Exception as error:
        failure = ROOT / "results" / "native_floor_failure.json"
        if failure.exists():
            target = ROOT / "results" / f"challenge-{challenge}-native-failure.json"
            shutil.copyfile(failure, target)
            print("saved", target)
        print(type(error).__name__, error)
    print("options", runtime.options)
    print("queries", json.dumps(queries, indent=2))


if __name__ == "__main__":
    main()
