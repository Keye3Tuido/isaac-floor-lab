"""Derived conditions, with independent and native values kept separate."""
from validation import validate as validate_request
from curses import infer_curses


def derive_conditions(request):
    request = validate_request(request)
    result = {"seed_text": request["seed_text"], "stage_seed": request["stage_seed"],
              "floor_name": request["floor_name"], "curse_mode": request.get("curse_mode", "auto"),
              "curse_mask": request.get("level_curses", 0),
              "devil_deal_count": request.get("curse_gate_2fc", 0),
              "networked_run": request.get("persistent_mode") == 2 and bool(request.get("unlock_overrides_blocked")),
              "daily_challenge_id": request.get("curse_roll_block", 0),
              "curse_trace": request.get("curse_trace", [])}
    mask = request.get("shop_upgrade_mask", 0)
    base = 1
    result["shop"] = {"mask": mask, "coop": len(request["players"]) - 1,
                      "a": base + bool(mask & 1) + bool(mask & 4),
                      "b": base + bool(mask & 2) + bool(mask & 8)}
    result["miniboss_input"] = request.get("miniboss_history", 0)
    if request.get("miniboss_history_replay"):
        result["miniboss_replay"] = request["miniboss_history_replay"]
    return result


def derived_comparison(independent, native):
    output = {}
    if native is None:
        return output
    if "level_curses" in native:
        output["curses"] = {"independent": independent["curse_mask"],
                            "native": native["level_curses"],
                            "matched": independent["curse_mask"] == native["level_curses"]}
    native_input = native.get("input", {}).get("miniboss_history")
    independent_input = independent.get("input", {}).get("miniboss_history")
    if native_input is not None and independent_input is not None:
        output["miniboss_history_input"] = {
            "independent": independent_input, "native": native_input,
            "matched": independent_input == native_input,
        }
    if "miniboss_history" in native and "miniboss_history" in independent:
        output["miniboss_history"] = {
            "independent": independent["miniboss_history"],
            "native": native["miniboss_history"],
            "matched": independent["miniboss_history"] == native["miniboss_history"],
        }
    expected = independent.get("shop_trace")
    actual = [room["config"]["subtype"] for room in native["rooms"] if (room.get("config") or {}).get("type") == 2]
    if expected:
        mask_matched = native.get("shop_upgrade_mask") == expected["mask"]
        output["shop_comparison"] = {"independent": expected, "native_subtypes": actual,
                          "native_upgrade_mask": native.get("shop_upgrade_mask"),
                          "mask_matched": mask_matched,
                          "matched": mask_matched and len(actual) == 1 and actual[0] == expected["selected_level"]}
    else:
        output["shop_comparison"] = {"independent": None, "native_subtypes": actual,
                          "matched": not actual}
    return output
