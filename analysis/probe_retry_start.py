"""Inspect the start descriptor supplied to each native topology attempt."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESP


def main():
    runtime = FloorRuntime(NativeInput(run_seed=1, stage=2, stage_type=4,
                                        all_achievements=True, planetarium_unlocked=True), detailed=False)
    rows = []
    def enter(uc, address, size, user):
        esp = uc.reg_read(UC_X86_REG_ESP)
        descriptor = runtime.read32(esp + 0x1C)
        rows.append({"descriptor": descriptor,
                     "grid": runtime.read32(descriptor),
                     "shape": runtime.read32(descriptor + 0x18),
                     "required": runtime.read32(descriptor + 0x1C),
                     "distance": runtime.read32(descriptor + 0x40),
                     "invisible": runtime.read32(descriptor + 0x44),
                     "sentinel": runtime.read32(descriptor + 0x30),
                     "rng": runtime.read32(descriptor + 4)})
    runtime.uc.hook_add(UC_HOOK_CODE, enter, begin=0x9C5420, end=0x9C5420)
    result = runtime.generate()
    (ROOT / "results/retry_start_descriptors.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
