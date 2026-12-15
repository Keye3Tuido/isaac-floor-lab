"""Validate console stage identifiers against actual native room-config stages."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from console_stage import console_stage, parse_console_stage
from generation_service import generate_native
from validation import floor_name


def main():
    cases = []
    for code, stage_type, config_stage, name in (("1", 0, 1, "Basement I"),
                                                ("1a", 1, 2, "Cellar I"),
                                                ("1b", 2, 3, "Burning Basement I"),
                                                ("1c", 4, 27, "Downpour I"),
                                                ("1d", 5, 28, "Dross I")):
        stage, parsed_type = parse_console_stage(code)
        result = generate_native({"seed": 1, "stage": stage, "stage_type": parsed_type,
                                  "floor_code": code, "all_achievements": True}, 1, detailed=False)
        ordinary = next(room["config"] for room in result["rooms"] if room["config"]["type"] == 1 and room["config"]["stage"] != 0)
        passed = (parsed_type == stage_type and ordinary["stage"] == config_stage
                  and floor_name(stage, parsed_type).lower() == name.lower()
                  and console_stage(stage, parsed_type) == code)
        cases.append({"code": code, "type": parsed_type, "native_config_stage": ordinary["stage"],
                      "floor_name": floor_name(stage, parsed_type), "passed": passed})
        print(("OK" if passed else "FAIL"), code, floor_name(stage, parsed_type), ordinary["stage"], flush=True)
    invalid = []
    for code in ("1e", "14", "1:0", "basement", "7d", "10b", "13a"):
        try:
            parse_console_stage(code)
            invalid.append({"code": code, "passed": False})
        except ValueError:
            invalid.append({"code": code, "passed": True})
    output = {"passed": sum(case["passed"] for case in cases) + sum(case["passed"] for case in invalid),
              "total": len(cases) + len(invalid), "valid": cases, "invalid": invalid,
              "native_parser": "0x00694c0b..0x00694d96", "type_suffixes": {"": 0, "a": 1, "b": 2, "c": 4, "d": 5}}
    (ROOT / "results" / "console-stage-mapping.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"passed={output['passed']}/{output['total']}")
    return int(output["passed"] != output["total"])


if __name__ == "__main__":
    raise SystemExit(main())
