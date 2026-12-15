"""Inspect native descriptor placement, including auxiliary and negative indices."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_native

result = generate_native({"seed": 1, "stage": 1, "stage_type": 0, "mode": 2,
                          "all_achievements": True}, 1, detailed=False)
summary = {"entry": hex(result["generator_entry"]), "count": result["room_count"],
           "rooms": [{key: room[key] for key in ("index", "grid_index", "safe_grid_index", "config")}
                     for room in result["rooms"]]}
print(json.dumps(summary, indent=2))
(ROOT / "results/greed_descriptor_probe.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
