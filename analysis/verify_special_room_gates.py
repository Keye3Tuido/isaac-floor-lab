"""Verify trinket-based shop/treasure gates against the original x86 routine.

The previous achievement substitution was invalid. These cases deliberately set
all achievements to prove it cannot substitute for Silver/Bloody/Holy/Wicked
Crowns, then compare both final room kinds and the full generation trace.
"""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from generation_service import generate_native, generate_independent
from verify_floor_diff import compare
from unicorn.x86_const import UC_X86_REG_EAX


class RawTeamQueryRuntime(FloorRuntime):
    def _init_substitutions(self):
        super()._init_substitutions()
        for handle in (self.any_trinket_hook, self.trinket_direct_hook, self.trinket_count_hook):
            self.uc.hook_del(handle)


def raw_query_evidence():
    runtime = RawTeamQueryRuntime(NativeInput(all_achievements=True, achievements={110, 111}), detailed=False)
    runtime.call(0x4501C0, runtime.game + 0x1BAA8, [110])
    without_trinket = runtime.uc.reg_read(UC_X86_REG_EAX) & 0xFF
    runtime.write32(runtime.fake_player + 0x16C0, 110)
    runtime.call(0x4501C0, runtime.game + 0x1BAA8, [110])
    silver = runtime.uc.reg_read(UC_X86_REG_EAX) & 0xFF
    runtime.call(0x4501C0, runtime.game + 0x1BAA8, [111])
    bloody = runtime.uc.reg_read(UC_X86_REG_EAX) & 0xFF
    return {"all_achievements_without_trinket": without_trinket == 0,
            "silver_dollar_present": silver != 0, "bloody_crown_absent": bloody == 0,
            "values": {"without": hex(without_trinket), "silver": hex(silver), "bloody": hex(bloody),
                       "global_vector": [hex(runtime.read32(runtime.read32(0xC9B194) + 0x2A6E0)),
                                         hex(runtime.read32(runtime.read32(0xC9B194) + 0x2A6E4))],
                       "player": hex(runtime.fake_player), "slot": hex(runtime.read32(runtime.fake_player + 0x16C0)),
                       "substitutions": [entry["name"] for entry in runtime.substitutions]}}


CASES = [
    ("womb-no-trinkets", 8, 0, [], False, False),
    ("womb-silver-dollar", 8, 0, [110], True, False),
    ("womb-bloody-crown", 8, 0, [111], False, True),
    ("womb-both-crowns", 8, 0, [110, 111], True, True),
    ("sheol-no-crown", 10, 0, [], False, False),
    ("sheol-wicked-crown", 10, 0, [161], True, True),
    ("cathedral-no-crown", 10, 1, [], False, False),
    ("cathedral-holy-crown", 10, 1, [155], True, True),
    ("basement-default", 1, 0, [], True, True),
]


def room_kinds(result):
    return {"shop": any(room.get("config", {}).get("type") == 2 for room in result["rooms"]),
            "treasure": any(room.get("config", {}).get("type") == 4 for room in result["rooms"])}


def main():
    raw = raw_query_evidence()
    print("RAW", raw, flush=True)
    assert all(value for key, value in raw.items() if key != "values"), raw
    rows = []
    for name, stage, stage_type, trinkets, shop, treasure in CASES:
        request = {"seed": 1, "stage": stage, "stage_type": stage_type, "all_achievements": True,
                   "trinkets": {str(ident): 1 for ident in trinkets}}
        try:
            native = generate_native(request, 1, detailed=False, record_attempts=True)
            independent = generate_independent(request, 1)
            native_kinds, independent_kinds = room_kinds(native), room_kinds(independent)
            comparison = compare(native, independent)
            passed = (native_kinds == independent_kinds == {"shop": shop, "treasure": treasure}
                      and comparison["match"])
            row = {"name": name, "passed": passed, "expected": {"shop": shop, "treasure": treasure},
                   "native": native_kinds, "independent": independent_kinds, "full_match": comparison["match"]}
            if not comparison["match"]:
                row["difference"] = comparison
        except Exception as error:
            row = {"name": name, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print(("OK" if row["passed"] else "FAIL"), name, row.get("native", row.get("error")), flush=True)
    output = {"raw_query": raw, "passed": sum(row["passed"] for row in rows),
              "total": len(rows), "cases": rows}
    (ROOT / "results" / "special-room-gates.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"passed={output['passed']}/{len(rows)}")
    return int(output["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
