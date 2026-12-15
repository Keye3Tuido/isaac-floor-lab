"""Execute the original trinket-count and golden-query routines on raw player state.

The normal floor verifier substitutes entity queries because it has no live
entities. This probe instead constructs the actual slots/history/swallowed
vectors and removes only those three query hooks before calling the original PE.
"""
from pathlib import Path
import json
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn.x86_const import UC_X86_REG_EAX

CASES = [
    ("held-normal", {"trinkets": {152: 1}}, 1, True, False),
    ("held-two-normal-with-second-slot", {"trinkets": {152: 2}, "items": {139: 1}}, 2, True, False),
    ("second-slot-without-unlock-is-ignored", {"trinkets": {152: 2}}, 1, True, False),
    ("held-golden", {"trinkets": {152: 1}, "golden": {152: 1}}, 2, True, True),
    ("held-normal-and-golden-with-second-slot", {"trinkets": {152: 2}, "golden": {152: 1}, "items": {139: 1}}, 3, True, True),
    ("swallowed-only", {"swallowed": {152: 1}}, 1, True, False),
    ("golden-history-only", {"history": {152: 1}, "history_golden": {152: 1}}, 3, True, True),
    ("swallowed-with-golden-history", {"swallowed": {152: 1}, "history": {152: 1}, "history_golden": {152: 1}}, 4, True, True),
    ("moms-box-held-golden", {"trinkets": {152: 1}, "golden": {152: 1}, "items": {439: 1}}, 3, True, True),
]


class RawTrinketRuntime(FloorRuntime):
    def _init_substitutions(self):
        super()._init_substitutions()
        for handle in (self.trinket_direct_hook, self.golden_trinket_hook, self.trinket_count_hook):
            self.uc.hook_del(handle)


def probe(case):
    state = {"character_id": 0, "items": case.get("items", {}), "trinkets": {},
             "golden_trinket_counts": {}, "active_item_id": 0,
             "max_hearts": 6, "red_hearts": 6, "black_hearts": 0,
             "soul_hearts": 0, "coins": 5, "keys": 0, "bombs": 0}
    runtime = RawTrinketRuntime(NativeInput(players=[state]), detailed=False)
    runtime.player_options[0]["items"] = case.get("items", {})
    player = runtime.fake_player
    ident = 152
    held = case.get("trinkets", {}).get(ident, 0)
    golden = case.get("golden", {}).get(ident, 0)
    # EntityPlayer+0x16c0: two held slots; bit 0x8000 is the golden marker.
    slots = []
    for index in range(held):
        is_golden = index >= held - golden
        slots.append(ident | (0x8000 if is_golden else 0))
    for index, value in enumerate(slots):
        runtime.write32(player + 0x16C0 + index * 4, value)
    history = runtime.alloc(256 * 4)
    runtime.write32(history + ident * 4, case.get("history", {}).get(ident, 0))
    runtime.uc.mem_write(history + ident * 4 + 2, struct.pack("<H", case.get("history_golden", {}).get(ident, 0)))
    runtime.write32(player + 0x1748, history)
    runtime.write32(player + 0x174C, history + 256 * 4)
    swallowed = runtime.alloc(256)
    runtime.uc.mem_write(swallowed + ident, bytes([case.get("swallowed", {}).get(ident, 0)]))
    runtime.write32(player + 0x1FE0, swallowed)
    runtime.write32(player + 0x1FE4, swallowed + 256)
    result = {}
    for name, address, args in (("count", 0x7D42C0, [ident]),
                                ("has", 0x7798E0, [ident, 0]),
                                ("golden", 0x7799B0, [ident])):
        runtime.call(address, player, args)
        result[name] = runtime.uc.reg_read(UC_X86_REG_EAX) & (0xFF if name != "count" else 0xFFFFFFFF)
    result["state"] = case
    return result


def main():
    report = []
    for name, case, count, has, golden in CASES:
        row = {"name": name, **probe(case)}
        row["passed"] = (row["count"], bool(row["has"]), bool(row["golden"])) == (count, has, golden)
        report.append(row)
        print(("OK" if row["passed"] else "FAIL"), name, row["count"], row["has"], row["golden"], flush=True)
    output = {"scope": "Original x86 functions, with explicit held/history/swallowed vectors",
              "functions": {"count": "0x7D42C0", "has": "0x7798E0", "golden": "0x7799B0"},
              "passed": sum(row["passed"] for row in report), "total": len(report), "cases": report}
    (ROOT / "results" / "trinket-native-functions.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"passed={output['passed']}/{len(report)}")
    return int(output["passed"] != len(report))


if __name__ == "__main__":
    raise SystemExit(main())
