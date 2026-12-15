"""Execute the original descriptor reset instead of the topology-only substitute."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESP


class OriginalResetRuntime(FloorRuntime):
    def __init__(self, *args, **kwargs):
        self.tree_calls = []
        super().__init__(*args, **kwargs)
        def tree(uc, address, size, user):
            esp = self.uc.reg_read(UC_X86_REG_ESP)
            head, node = self.read32(esp + 4), self.read32(esp + 8)
            if node == 0 or (self.uc.mem_read(node + 0xD, 1)[0] == 0 and self.read32(node) == 0):
                self.tree_calls.append({"head": head, "node": node, "return": self.read32(esp),
                                        "fields": [self.read32(node + offset) if node else None for offset in (0, 4, 8, 0xC)],
                                        "head_fields": [self.read32(head + offset) for offset in (0, 4, 8)]})
                (ROOT / "results/native_cleanup_tree.json").write_text(json.dumps(self.tree_calls, indent=2), encoding="utf-8")
                raise RuntimeError("invalid tree node diagnostic")
        self.uc.hook_add(UC_HOOK_CODE, tree, begin=0x4253E0, end=0x4253E0)

    def _init_substitutions(self):
        super()._init_substitutions()
        if self.reset_hook is not None:
            self.uc.hook_del(self.reset_hook)


def main():
    runtime = OriginalResetRuntime(NativeInput(run_seed=1, stage=2, stage_type=4,
                                                all_achievements=True), detailed=False)
    runtime.instruction_limit = 250000000
    result = runtime.generate()
    output = {"room_count": result["room_count"], "level_rng": result["level_rng"],
              "substitutions": result["substitutions"],
              "special_returns": [{key: event.get(key) for key in ("sequence", "phase", "result")}
                                  for event in result["events"] if event["name"] == "PlaceSpecialRooms"],
              "rooms": result["rooms"], "events": result["events"]}
    (ROOT / "results/native_cleanup_probe.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in output.items() if key not in ("rooms", "events")}, indent=2))


if __name__ == "__main__":
    main()
