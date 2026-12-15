"""Inspect the native secondary room-fill pass at its actual branch sites."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EBP


def main():
    report = []
    for stage, stage_type in ((1, 4), (2, 4), (3, 4), (4, 4), (2, 5), (5, 4), (6, 4)):
        runtime = FloorRuntime(NativeInput(run_seed=1, stage=stage, stage_type=stage_type,
                                            all_achievements=True), detailed=False)
        probes = []
        for address in (0x74478C, 0x7448FB, 0x744930):
            def probe(uc, site, size, user, address=address):
                ebp = uc.reg_read(UC_X86_REG_EBP)
                probes.append({"site": address,
                               "count": runtime.read32(ebp - 0xD8),
                               "stage": runtime.read32(ebp - 0x128),
                               "secondary_stage": runtime.read32(ebp - 0xEC),
                               "iteration": runtime.read32(ebp - 0xD0),
                               "level_seed": runtime.read32(runtime.level + 0x182D4)})
            runtime.uc.hook_add(UC_HOOK_CODE, probe, begin=address, end=address)
        result = runtime.generate()
        report.append({"stage": stage, "stage_type": stage_type,
                       "room_count": result["room_count"], "probes": probes})
        print(stage, stage_type, result["room_count"], probes, flush=True)
    (ROOT / "results/secondary_fill_probe.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
