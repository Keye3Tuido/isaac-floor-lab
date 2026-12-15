"""Observe the native shop's private RNG and final subtype, without fitting.

The raw upgrade bytes deliberately stay zero. This exercises the mode-2 co-op
fallback instead of merely verifying a mask supplied by our own derivation.
"""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from generation_service import generate_independent
from verify_floor_diff import compare
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EBP, UC_X86_REG_EBX, UC_X86_REG_ESI


def main():
    player = {"character_id": 0, "items": {}, "trinket_entries": []}
    request = {"seed": 1, "stage": 3, "stage_type": 0, "difficulty": "normal",
               "persistent_mode": 2, "players": [player, dict(player)], "curse_mode": "auto"}
    options = NativeInput(run_seed=1, stage=3, persistent_mode=2, local_coop_players=1,
                          players=[dict(player), dict(player)], curse_mode="override",
                          shop_upgrade_mask=0)
    runtime = FloorRuntime(options, detailed=False)
    observations = []
    for address, label in ((0x7418F0, "rare-byte"), (0x741911, "rare-one-check"), (0x741B5E, "select-shop")):
        def hook(uc, site, _size, _user, label=label):
            ebp = uc.reg_read(UC_X86_REG_EBP)
            observations.append({"label": label, "site": hex(site),
                                 "a": runtime.read32(ebp - 0xD8), "b": runtime.read32(ebp - 0xE4),
                                 "level": uc.reg_read(UC_X86_REG_ESI), "rare": uc.reg_read(UC_X86_REG_EBX) & 0xFF})
        runtime.uc.hook_add(UC_HOOK_CODE, hook, begin=address, end=address)
    result = runtime.generate()
    result["attempts"] = [event["topology"] for event in result["events"]
                          if event["name"] == "GenerateTopology" and event["phase"] == "return"]
    shops = [{"config": room["config"], "grid": room["grid_index"]}
             for room in result["rooms"] if room.get("config", {}).get("type") == 2]
    independent = generate_independent(request, 1)
    comparison = compare(result, independent)
    output = {"observations": observations, "shops": shops,
              "shop_upgrade_mask": result["shop_upgrade_mask"], "raw_shop_upgrade_mask": result["raw_shop_upgrade_mask"],
              "independent_match": comparison["match"], "comparison": comparison}
    (ROOT / "results" / "shop-native-branch.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))
    assert result["raw_shop_upgrade_mask"] == 0
    assert result["shop_upgrade_mask"] == 15
    assert comparison["match"]


if __name__ == "__main__":
    main()
