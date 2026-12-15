"""Derived conditions, with independent and native values kept separate."""
from validation import validate as validate_request
from curses import infer_curses


def derive_conditions(request):
    request = validate_request(request)
    result = {"seed_text": request["seed_text"], "stage_seed": request["stage_seed"],
              "floor_name": request["floor_name"], "curse_mode": request.get("curse_mode", "auto"),
              "curse_mask": request.get("level_curses", 0),
              "curse_trace": request.get("curse_trace", [])}
    mask = request.get("shop_upgrade_mask", 0)
    base = 2 if len(request["players"]) > 1 else 1
    result["shop"] = {"mask": mask, "coop": len(request["players"]) - 1,
                      "a": base + bool(mask & 1) + bool(mask & 4),
                      "b": base + bool(mask & 2) + bool(mask & 8)}
    return result


def derived_comparison(independent, native):
    output = {}
    if native is None:
        return output
    if "level_curses" in native:
        output["curses"] = {"independent": independent["curse_mask"],
                            "native": native["level_curses"],
                            "matched": independent["curse_mask"] == native["level_curses"]}
    expected = independent.get("shop_trace")
    actual = [room["config"]["subtype"] for room in native["rooms"] if (room.get("config") or {}).get("type") == 2]
    if expected:
        output["shop_comparison"] = {"independent": expected, "native_subtypes": actual,
                          "native_upgrade_mask": native.get("shop_upgrade_mask"),
                          "matched": len(actual) == 1 and actual[0] == expected["selected_level"]}
    else:
        output["shop_comparison"] = {"independent": None, "native_subtypes": actual,
                          "matched": not actual}
    return output
