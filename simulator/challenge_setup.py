"""Default challenge player state reconstructed from native XML initialization.

0x007c6f23..0x007c7057 applies the signed starting-item vectors and the
separate trinket vector. Negative item ids take the innate-collectible path at
0x00798460 after negation; positive ids use the ordinary collectible path at
0x00767330. Resource overrides use half-heart units from challenges.xml.
"""


def add_ids(target, values, signed=False):
    for raw in values:
        ident = abs(raw) if signed else raw
        if ident > 0:
            target[ident] = target.get(ident, 0) + 1


def challenge_player(catalog, challenge_id):
    challenge = catalog["challenges"][str(challenge_id)]
    character_id = challenge.get("player_type", 0)
    character = catalog["players"][str(character_id)]
    base = character.get("initial") or {
        "max_hearts": 6, "red_hearts": 6, "black_hearts": 0,
        "soul_hearts": 0, "coins": 5, "keys": 0, "bombs": 0,
        "active_item_id": 0,
    }
    def override(key, fallback):
        value = challenge.get(key)
        return fallback if value is None else value

    max_hearts = override("max_hearts_override", base["max_hearts"])
    red_override = challenge.get("red_hearts_override")
    if red_override is None:
        red_hearts = min(base["red_hearts"], max_hearts)
    else:
        # A negative redhp subtracts from the overridden maximum; a positive
        # value is explicit. This covers Challenge 25's maxhp=18, redhp=-4.
        red_hearts = max_hearts + red_override if red_override < 0 else red_override
    red_hearts = max(0, min(max_hearts, red_hearts))
    resources = {
        "max_hearts": max_hearts,
        "red_hearts": red_hearts,
        "black_hearts": override("black_hearts_override", base["black_hearts"]),
        "soul_hearts": override("soul_hearts_override", base["soul_hearts"]),
        "coins": override("coins_override", base["coins"]),
        "keys": base["keys"],
        "bombs": base["bombs"],
    }
    items, innate_items = {}, {}
    for source in (character.get("starting_items", []), challenge.get("starting_items", [])):
        for raw in source:
            add_ids(innate_items if raw < 0 else items, [raw], signed=True)
    trinket_ids = [*character.get("starting_trinkets", []),
                   *challenge.get("starting_trinkets", [])]
    active = base.get("active_item_id", 0)
    for ident in [*character.get("starting_items", []), *challenge.get("starting_items", [])]:
        if catalog["collectibles"].get(str(abs(ident)), {}).get("kind") == "active":
            active = abs(ident)
    return {
        "character_id": character_id,
        **resources,
        "items": items,
        "innate_items": innate_items,
        "trinkets": {},
        "golden_trinket_counts": {},
        "held_golden_trinket_counts": {},
        "swallowed_trinkets": {},
        "trinket_history": {},
        "golden_trinket_history": {},
        "trinket_entries": [{"id": ident, "normal": 1, "golden": 0, "swallowed": False}
                            for ident in trinket_ids],
        "active_item_id": active,
    }
