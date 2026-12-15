"""Bounded diagnostic for the native set/map regression."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ECX, UC_X86_REG_ESP

runtime = FloorRuntime(NativeInput(run_seed=1, all_achievements=True), detailed=False)
probes = []


def probe(uc, address, size, user):
    esp = runtime.read32(runtime.uc.reg_read(UC_X86_REG_ECX))
    head = runtime.read32(runtime.uc.reg_read(UC_X86_REG_ECX))


def lower(uc, address, size, user):
    if len(probes) >= 20000:
        return
    ecx = uc.reg_read(UC_X86_REG_ECX)
    esp = uc.reg_read(UC_X86_REG_ESP)
    head = runtime.read32(ecx)
    root = runtime.read32(head + 4)
    probes.append({"return": runtime.read32(esp), "head": head, "root": root,
                   "head_flag": runtime.uc.mem_read(head + 0xD, 1)[0],
                   "root_key": runtime.read32(root + 0x10), "root_parent": runtime.read32(root + 8)})
    if len(probes) in (5, 100, 1000, 20000):
        print(probes[-1], flush=True)
    if len(probes) >= 20000:
        raise RuntimeError("bounded tree probe")


runtime.uc.hook_add(UC_HOOK_CODE, lower, begin=0x42AB70, end=0x42AB70)
try:
    runtime.generate()
except Exception as error:
    print(type(error).__name__, error, flush=True)
(ROOT / "results" / "tree-debug.json").write_text(json.dumps(probes, indent=2), encoding="utf-8")
print("probes", len(probes), "first", probes[:4], "last", probes[-3:])
