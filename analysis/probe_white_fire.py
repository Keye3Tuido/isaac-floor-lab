"""Identify descriptor mutation in the native alternate-path fill pass."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_ESP


def main():
    detailed = "--detailed" in sys.argv
    runtime = FloorRuntime(NativeInput(run_seed=1, stage=2, stage_type=4,
                                        all_achievements=True, planetarium_unlocked=True), detailed=detailed)
    probes = []
    for address in (0x74478C, 0x744930, 0x744A4F, 0x744A66, 0x744A77):
        def probe(uc, site, size, user, address=address):
            ebp = uc.reg_read(UC_X86_REG_EBP)
            descriptor = runtime.read32(ebp - 0xF8)
            candidate = runtime.read32(ebp - 0xE4)
            config = uc.reg_read(UC_X86_REG_ESI)
            probes.append({"site": address, "level_count": runtime.read32(runtime.level + 0x182CC),
                           "descriptor": descriptor, "descriptor_index": (descriptor - runtime.level - 0x14) // 0xB8,
                           "candidate": candidate, "candidate_grid": runtime.read32(candidate) if candidate else None,
                           "candidate_x": runtime.read32(candidate + 8) if candidate else None,
                           "candidate_y": runtime.read32(candidate + 0x0C) if candidate else None,
                           "config": runtime.config_addresses.get(config).variant if config in runtime.config_addresses else config,
                           "iteration": runtime.read32(ebp - 0xD0),
                           "level_seed": runtime.read32(runtime.level + 0x182D4)})
        runtime.uc.hook_add(UC_HOOK_CODE, probe, begin=address, end=address)
    def shuffle_roll(uc, site, size, user):
        esp = uc.reg_read(UC_X86_REG_ESP)
        if runtime.read32(esp) == 0x7447F4:
            probes.append({"site": "shuffle_roll", "bound": runtime.read32(esp + 4),
                           "level_seed": runtime.read32(runtime.level + 0x182D4)})
    runtime.uc.hook_add(UC_HOOK_CODE, shuffle_roll, begin=0x7F1480, end=0x7F1480)
    result = runtime.generate()
    report = {"room_count": result["room_count"], "probes": probes}
    name = "white_fire_mutation_detailed.json" if detailed else "white_fire_mutation.json"
    (ROOT / "results" / name).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
