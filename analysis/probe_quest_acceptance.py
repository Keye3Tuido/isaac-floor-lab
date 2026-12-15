"""Capture native predecessor acceptance without running the subsequent quest floor."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from generation_service import generate_independent


def main():
    seed = int(sys.argv[1], 0) if len(sys.argv) > 1 else 3
    options = NativeInput(run_seed=seed, stage=2, stage_type=4, game_flags=0x10000,
                          all_achievements=True, planetarium_unlocked=True, curse_mode="auto")
    runtime = FloorRuntime(options, detailed=False, record_attempts=True)
    runtime.layout_rng = runtime.alloc(0x10)
    for offset in (0, 4, 8, 0x0C):
        runtime.write32(runtime.layout_rng + offset, runtime.read32(runtime.level + 0x182D4 + offset))
    runtime.call(0x74C3F0, runtime.level, [0], stop_at=0x74CBBB)
    for offset in (0, 4, 8, 0x0C):
        runtime.write32(runtime.layout_rng + offset, runtime.read32(runtime.level + 0x182D4 + offset))
    runtime._prepare_quest_history()
    native_special = [{"accepted": bool(event["result"]), "level_seed": event["level_rng"]}
                      for event in runtime.events
                      if event["name"] == "PlaceSpecialRooms" and event["phase"] == "return"]
    independent = generate_independent({"seed": seed, "stage": 2, "stage_type": 4,
                                        "quest_path": True, "all_achievements": True,
                                        "curse_mode": "auto"}, seed)
    independent_special = [{"accepted": event["accepted"], "level_seed": event["level_seed"],
                            "fail_step": event["fail_step"]}
                           for event in independent["history_events"] if event["name"] == "post_topology_result"]
    differences = []
    for index, (native, independent_row) in enumerate(zip(native_special, independent_special), 1):
        if native["level_seed"] != independent_row["level_seed"] or native["accepted"] != independent_row["accepted"]:
            differences.append({"attempt": index, "native": native, "independent": independent_row})
    output = {"seed": seed, "native_special": native_special, "independent_special": independent_special,
              "differences": differences,
              "native_events": [event for event in runtime.events
                                if event["name"] in ("SelectBoss", "SelectBossConfig", "SelectRoomConfig",
                                                     "TakeSpecialDeadEnd", "TakeBossDeadEnd", "WriteLayoutRoom")],
              "independent_events": independent["history_events"],
              "native_all_events": runtime.events,
              "native_rng_events": runtime.rng_events,
              "independent_rng_events": independent["history_rng_events"]}
    (ROOT / "results" / f"quest-acceptance-{seed}.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({"seed": seed, "native_special": native_special,
                      "independent_special": independent_special, "differences": differences}, indent=2))


if __name__ == "__main__":
    main()
