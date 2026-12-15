"""Generation-facing persistent unlock state recovered from the native shop branch.

The resource catalog identifies achievements 151–154 as Store Upgrade lv.1–4.
The native branch at 0x00741657..0x0074170c reads the corresponding four live
bytes at PersistentGameData+0xe3..0xe6. In mode 2, an extra local co-op player
or the override flag at Game+0x26599 takes the upgrade-present branch even when
the live byte is zero. This is not a blanket "all achievements" shortcut.
"""

SHOP_ACHIEVEMENTS = {151: 0, 152: 1, 153: 2, 154: 3}


def achievement_enabled(request, ident):
    return bool(request.get("all_achievements", False)) or ident in request.get("achievements", ())


def effective_shop_upgrade_mask(request):
    mask = (request.get("shop_upgrade_mask", 0) if request.get("shop_mode", "auto") == "override"
            else sum((1 << bit) for ident, bit in SHOP_ACHIEVEMENTS.items()
                     if achievement_enabled(request, ident)))
    if (request.get("persistent_mode", 0) == 2
            and (request.get("local_coop_players", 0) > 0 or request.get("unlock_overrides_blocked", False))):
        mask |= 0xF
    return mask
