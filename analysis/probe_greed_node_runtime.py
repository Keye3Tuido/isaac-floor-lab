"""Read-only native probes for Greed's special dead-end placement."""
from pathlib import Path
import json
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_ECX, UC_X86_REG_EAX
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE


class ProbeRuntime(FloorRuntime):
    def _init_trace(self):
        super()._init_trace()
        self.topology_rng_events = []
        self.topology_this = None
        for address, name in ((0x9C56E0, "ProbeSpecialNode"), (0x9C8D20, "ProbeResizeNode")):
            def probe(uc, current, _size, _user, name=name):
                esp = uc.reg_read(UC_X86_REG_ESP)
                self.events.append({"sequence": 100000 + len(self.events), "phase": "probe",
                                    "name": name, "site": current,
                                    "args": [self.read32(esp + offset) for offset in range(4, 32, 4)]})
            self.uc.hook_add(UC_HOOK_CODE, probe, begin=address, end=address)

        def watch_init(uc, address, _size, _user):
            pointer = uc.reg_read(UC_X86_REG_ECX)
            self.topology_this = pointer
            def write(uc_inner, _access, target, size, value, _data):
                self.topology_rng_events.append({"site": uc_inner.reg_read(UC_X86_REG_EIP),
                                                 "target": target, "before": self.read32(target), "after": value})
            uc.hook_add(UC_HOOK_MEM_WRITE, write, begin=pointer, end=pointer + 0xF)
        self.uc.hook_add(UC_HOOK_CODE, watch_init, begin=0x9C5360, end=0x9C5360)

        def after_special(uc, _address, _size, _user):
            pointer = uc.reg_read(UC_X86_REG_EAX)
            fields = struct.unpack("<18i", self.uc.mem_read(pointer, 0x48)) if pointer else []
            begin, end = self.read32(self.topology_this + 0x364), self.read32(self.topology_this + 0x368)
            rooms = []
            for node in range(begin, end, 0x48):
                values = struct.unpack("<18i", self.uc.mem_read(node, 0x48))
                rooms.append({"pointer": node, "x": values[2], "y": values[3], "shape": values[6],
                              "direction": values[8], "px": values[10], "py": values[11],
                              "distance": values[16], "dead_end": values[15]})
            self.events.append({"sequence": 100000 + len(self.events), "phase": "probe",
                                "name": "AfterSpecialNode", "return": pointer, "fields": fields,
                                "rooms": rooms})
        self.uc.hook_add(UC_HOOK_CODE, after_special, begin=0x74B1C6, end=0x74B1C6)


def main():
    for seed in (1, 2):
        runtime = ProbeRuntime(NativeInput(run_seed=seed, stage=1, stage_type=0, mode=2,
                                           all_achievements=True), detailed=True)
        result = runtime.generate()
        output = {"seed": seed, "rooms": result["rooms"],
                  "probes": [event for event in result["events"] if event.get("phase") == "probe"],
                  "topology_rng": runtime.topology_rng_events}
        (ROOT / "results" / f"greed-node-probe-{seed}.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
        print("seed", seed, json.dumps(output["probes"]), flush=True)


if __name__ == "__main__":
    main()
