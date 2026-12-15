"""Trace accepted candidates inside 0x009c56e0 during alternate filling."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_ESP


def main():
    runtime = FloorRuntime(NativeInput(run_seed=1, stage=2, stage_type=4,
                                        all_achievements=True, planetarium_unlocked=True), detailed=False)
    events = []
    active = False
    for address, kind in ((0x9C56E0, "enter"), (0x9C5807, "parent"), (0x9C5833, "candidate"),
                          (0x9C598A, "accept"), (0x9C59B1, "return")):
        def hook(uc, site, size, user, address=address, kind=kind):
            nonlocal active
            esp = uc.reg_read(UC_X86_REG_ESP)
            if kind == "enter":
                active = True
                events.append({"kind": kind, "return": runtime.read32(esp),
                               "args": [runtime.read32(esp + 4), runtime.read32(esp + 8)]})
                return
            if not active:
                return
            if kind == "parent":
                index = uc.reg_read(UC_X86_REG_ECX)
                this = uc.reg_read(UC_X86_REG_EDI)
                room = runtime.read32(this + 0x364) + index * 0x48
                events.append({"kind": kind, "index": index,
                               "x": runtime.read32(room + 8), "y": runtime.read32(room + 0x0C)})
            elif kind == "candidate":
                room = uc.reg_read(UC_X86_REG_ESI)
                events.append({"kind": kind, "shape": runtime.read32(room + 0x18),
                               "x": runtime.read32(room + 8), "y": runtime.read32(room + 0x0C),
                               "px": runtime.read32(room + 0x28), "py": runtime.read32(room + 0x2C)})
            elif kind == "accept":
                room = uc.reg_read(UC_X86_REG_ESI)
                events.append({"kind": kind, "x": runtime.read32(room + 8), "y": runtime.read32(room + 0x0C)})
            else:
                room = uc.reg_read(UC_X86_REG_ESI)
                events.append({"kind": kind, "pointer": room,
                               "x": runtime.read32(room + 8) if room else None,
                               "y": runtime.read32(room + 0x0C) if room else None})
                active = False
        runtime.uc.hook_add(UC_HOOK_CODE, hook, begin=address, end=address)
    result = runtime.generate()
    (ROOT / "results/secondary_native_candidates.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
    print(json.dumps({"room_count": result["room_count"], "events": events}, indent=2))


if __name__ == "__main__":
    main()
