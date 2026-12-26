"""(0.110, 4.1) A noble's mandate followed to its end: met, lapsed, or a crime.

The night of 23-24 Dec and run200: every mandate order was answered "ok" and forgotten.
Fort A ordered low boots 13 times and noted 13 times that there was not enough leather for
them (one hide short of three boots, so none was sewn); run200 shows one case whole: 3 boots,
98 days left, 82 days later still 3. All 14 crimes on record were "ProductionOrderViolation".

  * recipes_for: every way the fort can make the thing, the best first. A material the noble
    names is kept to; a pair of hides for three boots makes two;
  * rule: the first way whose material, workshop and forge are there; the next one when the
    first got stuck or made nothing for `mandates_stall_days`; near its end it goes first;
  * keep: while leather, cloth or a metal's bars are wanted for a mandate, no other order of
    the AI's takes the last of them;
  * wants: what the caravans are asked for (planner_trade_wide);
  * note_mandates: each mandate looked at every cycle; its end is judged by the report (gone
    before its time: met; gone at its end with pieces left: a crime when DF counts one more
    "ProductionOrderViolation", else lapsed) and written in the journal.

`mandates_on` off: planner.py's old rule, and no journal. The same switch lets the bridge
answer a barony (lua/ai-diplomacy.lua, answer_meeting `barony`).
State: memory.ext["mandates"] = {"open": {key: {...}}, "log": [...], "ended": {...}}.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import (GEAR_METALS, MANDATE_RECIPES, Proposal, TICKS_PER_DAY, _has_shop, abs_tick, justice_held,
                          queued, recipe_shop, stuck_hold_days)

CONFIG = {
    "mandates_on": True,
    "mandates_stall_days": 14,        # an order of a mandate that made nothing this long: another way beside it
    "mandates_urgent_days": 56,       # days left under which it goes before other work
    "mandates_wood_keep": 5,          # logs left over by a second material
    "mandates_halls_on": True,          # (1.13) a noble gets a dining hall only while the others seat half the fort
}

CRIME = "ProductionOrderViolation"
# the metals to spend on what isn't arms, the least missed first (the arms' own only when nothing else is there)
PLAIN_METALS = ("LEAD", "NICKEL", "ZINC", "BRASS", "TIN", "BISMUTH", "BILLON", "NICKEL_SILVER", "PEWTER_LAY",
                "PEWTER_TRIFLE", "PEWTER_FINE", "BLACK_BRONZE", "SILVER", "STERLING_SILVER", "ELECTRUM", "ROSE_GOLD",
                "GOLD", "ALUMINUM", "PLATINUM", "COPPER", "BISMUTH_BRONZE", "BRONZE", "IRON", "STEEL")
ANVIL_METALS = ("IRON", "STEEL")

_CRAFT = lambda w: (f"stone_{w}", f"wooden_{w}", f"metal_{w}")          # noqa: E731
_CLOTHES = {k: (f"cloth_{v}",) for k, v in {
    "ITEM_HELM_HOOD": "hood", "ITEM_GLOVES_MITTENS": "mittens", "ITEM_ARMOR_CLOAK": "cloak", "ITEM_ARMOR_TUNIC": "tunic",
    "ITEM_ARMOR_ROBE": "robe", "ITEM_ARMOR_VEST": "vest", "ITEM_ARMOR_COAT": "coat", "ITEM_ARMOR_DRESS": "dress"}.items()}

# item -> its recipes, the first the usual one
ITEMS = {
    "TABLE": ("stone_table", "wooden_table", "metal_table"), "CHAIR": ("stone_chair", "wooden_chair", "metal_chair"),
    "DOOR": ("stone_door", "wooden_door", "metal_door"), "CABINET": ("stone_cabinet", "wooden_cabinet", "metal_cabinet"),
    "BOX": ("stone_chest", "wooden_chest", "metal_chest", "cloth_bag"), "COFFIN": ("stone_coffin", "wooden_coffin", "metal_coffin"),
    "STATUE": ("stone_statue", "metal_statue"), "SLAB": ("stone_slab",),
    "ARMORSTAND": ("stone_armor_stand", "wooden_armor_stand", "metal_armor_stand"),
    "WEAPONRACK": ("stone_weapon_rack", "wooden_weapon_rack", "metal_weapon_rack"), "BED": ("wooden_bed",),
    "BIN": ("wooden_bin", "metal_bin"), "BUCKET": ("wooden_bucket", "metal_bucket"),
    "CAGE": ("wooden_cage", "metal_cage"), "BARREL": ("wooden_barrel", "metal_barrel"),
    "FLOODGATE": ("stone_floodgate", "wooden_floodgate", "metal_floodgate"),
    "HATCH_COVER": ("stone_hatch_cover", "wooden_hatch_cover", "metal_hatch_cover"),
    "GRATE": ("stone_grate", "wooden_grate", "metal_grate"), "BLOCKS": ("stone_blocks", "wooden_blocks"),
    "TRAPPARTS": ("mechanisms",), "QUERN": ("stone_quern",), "MILLSTONE": ("stone_millstone",),
    "AMULET": _CRAFT("amulet"), "BRACELET": _CRAFT("bracelet"), "RING": _CRAFT("ring"), "EARRING": _CRAFT("earring"),
    "FIGURINE": _CRAFT("figurine"), "SCEPTER": _CRAFT("scepter"), "CROWN": _CRAFT("crown"), "TOY": _CRAFT("toy"),
    "GOBLET": ("stone_mugs", "wooden_cups", "metal_goblet"), "COIN": ("metal_coins",), "ANVIL": ("metal_anvil",),
    "QUIVER": ("leather_quiver",), "BACKPACK": ("leather_backpack",),
    "FLASK": ("leather_waterskin", "metal_flask", "glass_vial"), "CHAIN": ("cloth_rope", "yarn_rope", "silk_rope", "metal_chain"),
    "CRUTCH": ("wooden_crutch", "metal_crutch"), "SPLINT": ("wooden_splint", "metal_splint"),
    "CATAPULTPARTS": ("catapult_parts",), "BALLISTAPARTS": ("ballista_parts",),
    "BALLISTAARROWHEAD": ("ballista_arrowheads",), "SIEGEAMMO": ("ballista_arrows",), "WINDOW": ("glass_window",),
    "ANIMALTRAP": ("wooden_animal_trap",), "PIPE_SECTION": ("wooden_pipe",), "TRACTION_BENCH": ("traction_bench",),
    "AMMO": ("wooden_bolts", "bone_bolts", "metal_bolts"), "TRAPCOMP": ("wooden_trap_balls", "metal_trap_blades"),
    "SHIELD": ("wooden_shield", "leather_shield", "metal_shield"), "SHOES": ("leather_shoes", "cloth_shoes", "yarn_shoes", "silk_shoes"),
    "GLOVES": ("cloth_gloves", "leather_gloves"), "PANTS": ("cloth_trousers", "yarn_trousers", "silk_trousers"),
    "ARMOR": ("cloth_shirt", "yarn_shirt", "silk_shirt"), "HELM": ("leather_cap", "cloth_cap"),
    "WEAPON": ("wooden_crossbow", "metal_short_sword"),
}
SUBTYPES = {
    "ITEM_SHIELD_BUCKLER": ("wooden_buckler", "leather_buckler", "metal_buckler"),
    "ITEM_SHOES_SOCKS": ("cloth_socks",), "ITEM_SHOES_BOOTS_LOW": ("leather_low_boots", "metal_low_boots"),
    "ITEM_SHOES_BOOTS": ("metal_high_boots", "leather_high_boots"),
    "ITEM_WEAPON_AXE_BATTLE": ("metal_battle_axe",), "ITEM_WEAPON_SPEAR": ("metal_spear",),
    "ITEM_WEAPON_MACE": ("metal_mace",), "ITEM_WEAPON_PICK": ("metal_pick",),
    "ITEM_WEAPON_CROSSBOW": ("wooden_crossbow", "metal_crossbow"), "ITEM_WEAPON_SWORD_SHORT": ("metal_short_sword",),
    "ITEM_WEAPON_HAMMER_WAR": ("metal_war_hammer",),
    "ITEM_ARMOR_MAIL_SHIRT": ("metal_mail_shirt",), "ITEM_ARMOR_BREASTPLATE": ("metal_breastplate",),
    "ITEM_ARMOR_LEATHER": ("leather_armor",), "ITEM_HELM_HELM": ("metal_helm", "leather_helm"),
    "ITEM_HELM_CAP": ("leather_cap", "cloth_cap", "metal_cap"), "ITEM_PANTS_GREAVES": ("metal_greaves",),
    "ITEM_PANTS_LEGGINGS": ("leather_leggings", "metal_leggings"), "ITEM_GLOVES_GAUNTLETS": ("metal_gauntlets",),
    "ITEM_GLOVES_GLOVES": ("cloth_gloves", "leather_gloves"),
    "ITEM_TRAPCOMP_GIANTAXEBLADE": ("metal_trap_blades",), "ITEM_TRAPCOMP_SPIKEDBALL": ("wooden_trap_balls",),
    "ITEM_TRAPCOMP_LARGESERRATEDDISC": ("metal_serrated_discs",),
    "ITEM_TRAPCOMP_ENORMOUSCORKSCREW": ("wooden_corkscrews",), "ITEM_TRAPCOMP_MENACINGSPIKE": ("wooden_menacing_spikes",),
    "ITEM_TOOL_NEST_BOX": ("stone_nest_box",), "ITEM_TOOL_JUG": ("wooden_jug",), "ITEM_TOOL_WHEELBARROW": ("wheelbarrow",),
    "ITEM_TOOL_LARGE_POT": ("stone_large_pot",), "ITEM_TOOL_ALTAR": ("stone_altar",),
    "ITEM_TOOL_BOOKCASE": ("stone_bookcase", "wooden_bookcase"), "ITEM_TOOL_PEDESTAL": ("stone_pedestal",),
    "ITEM_TOOL_SCROLL_ROLLERS": ("wooden_scroll_rollers",), "ITEM_TOOL_BOOK_BINDING": ("wooden_book_binding",),
    **_CLOTHES}
# a kind with a subtype of its own whose plain recipe would make another thing: no recipe rather than a wrong one
STRICT = {"WEAPON", "ARMOR", "HELM", "PANTS", "GLOVES", "SHOES", "TRAPCOMP", "TOOL", "SHIELD", "AMMO", "SIEGEAMMO"}
PLAIN_SUBTYPES = {"ITEM_SHOES_SHOES", "ITEM_PANTS_PANTS", "ITEM_ARMOR_SHIRT", "ITEM_SHIELD_SHIELD", "ITEM_AMMO_BOLTS",
                  "ITEM_SIEGEAMMO_BALLISTA"}
# bars a piece of the arms takes at most (the rest: one)
TWO_BARS = {"metal_breastplate": 3, "metal_mail_shirt": 2, "metal_greaves": 2, "metal_battle_axe": 1, "metal_statue": 3}
ARMS = {"metal_battle_axe", "metal_spear", "metal_mace", "metal_pick", "metal_crossbow", "metal_short_sword",
        "metal_war_hammer", "metal_mail_shirt", "metal_breastplate", "metal_helm", "metal_greaves", "metal_gauntlets",
        "metal_high_boots", "metal_low_boots", "metal_cap", "metal_leggings", "metal_shield", "metal_buckler",
        "metal_bolts", "ballista_arrowheads", "metal_trap_blades", "metal_serrated_discs"}
FIBRES = {"cloth": "plant", "yarn": "yarn", "silk": "silk"}
LEATHER_USES = {"leather_shoes", "leather_low_boots", "leather_quiver", "leather_waterskin", "leather_armor", "leather_cap",
                "leather_leggings", "leather_gloves", "leather_high_boots", "leather_backpack", "leather_shield",
                "leather_buckler", "leather_helm"}
WOOD_CRAFTS = {f"wooden_{w}" for w in ("figurine", "scepter", "crown", "toy", "amulet", "bracelet", "ring", "earring")}


def on(cfg) -> bool:
    return bool(_d(cfg).get("mandates_on"))


def _n(v, default=0) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _ext(memory) -> dict:
    if memory is None:
        return {}
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    e = memory.ext.get("mandates")
    if not isinstance(e, dict):
        e = memory.ext["mandates"] = {}
    for k in ("open", "ended", "refused"):
        if not isinstance(e.get(k), dict):
            e[k] = {}
    if not isinstance(e.get("log"), list):
        e["log"] = []
    return e


def obeyed(s: dict, cfg: dict, traits: dict) -> bool:
    """Are the nobles' orders carried out in this fort (`rule`), and so its material kept for them (`keep`)?"""
    return (_d(traits).get("deference", 0) or 0) >= -50 or bool(cfg.get("mandates_low_deference", True) and justice_held(s))


def makes(s: dict) -> list:
    return [m for m in _l(s.get("mandates")) if isinstance(m, dict) and m.get("kind") == "Make" and _n(m.get("remaining")) > 0]


def key(m: dict) -> str:
    return "|".join(str(m.get(k) or "") for k in ("by", "item", "subtype", "material_token"))


def words(m: dict) -> str:
    sub = str(m.get("subtype") or "")
    for p in ("ITEM_", "WEAPON_", "ARMOR_", "SHOES_", "HELM_", "PANTS_", "GLOVES_", "SHIELD_", "TOOL_", "TRAPCOMP_", "TOY_"):
        sub = sub[len(p):] if sub.startswith(p) else sub
    what = {"BOOTS_LOW": "low boots", "BOOTS": "high boots"}.get(sub, (sub or str(m.get("item") or "?")).lower().replace("_", " "))
    return (f"{m['material']} " if m.get("material") else "") + what


def barony(cfg=None, meeting=None) -> dict:
    """{"barony": True} for answer_meeting: the liaison's barony is taken. Without a meeting (the main loop
    answers between cycles, not knowing the topics) by the switch alone."""
    if cfg is None:
        from planner_core import PLANNER_CONFIG
        cfg = PLANNER_CONFIG
    if not on(cfg):
        return {}
    m = _d(meeting)
    if meeting is not None and not m.get("land_holder") and not {"BecomeLandHolder", "PromoteLandHolder"} & set(
            str(t) for t in _l(m.get("topics"))):
        return {}
    return {"barony": True}


# --- the ways to make it ------------------------------------------------------------

def recipes_for(m: dict) -> list:
    """[(recipe, material or None)], the usual one first; [] when nothing the AI knows makes it."""
    item, sub, token = str(m.get("item") or ""), str(m.get("subtype") or ""), str(m.get("material_token") or "")
    ways = SUBTYPES.get(sub)
    if ways is None:
        if sub and item in STRICT and sub not in PLAIN_SUBTYPES:
            return []
        ways = ITEMS.get(item) or ((MANDATE_RECIPES[item],) if item in MANDATE_RECIPES else ())
    if not (token or m.get("material")):
        return [(r, None) for r in ways]
    if token.startswith("INORGANIC:"):
        if m.get("material_is_stone"):
            return [(r, token) for r in ways if material_of(r) == "stone"]     # (0.118: mechanisms too)
        return [(r, token) for r in ways if r.startswith(("metal_", "ballista_arrowheads"))]
    if token == "GLASS_GREEN":
        return [(r, None) for r in ways if r.startswith("glass_")]
    return []                      # this tree, that beast's leather: no order can name it


def _bars(s: dict) -> dict:
    gear = _d(_d(s.get("military")).get("gear"))
    return {str(k): _n(v) for k, v in {**_d(gear.get("bars")), **_d(gear.get("all_bars"))}.items()}


def _cloth(s: dict, fibre: str = "plant"):
    """(0.118) The cloth a cloth_, yarn_ or silk_ recipe takes (the bridge orders cloth_ of plant fibre), None when unread:
    ten silks made a fort short of plant cloth neither order the hood nor ask the caravans for any."""
    kinds = _d(_d(s.get("supplies")).get("cloth_kinds"))
    return _n(kinds.get(fibre)) if kinds else _d(s.get("stocks")).get("cloth") if fibre == "plant" else 0


def _metal_for(recipe: str, n: int, s: dict) -> tuple:
    """(metal, pieces it is enough for): the least missed one there is enough of, else the one that makes the most."""
    bars, per = _bars(s), TWO_BARS.get(recipe, 1)
    names = ANVIL_METALS if recipe == "metal_anvil" else GEAR_METALS if recipe in ARMS else PLAIN_METALS
    have = [(x, bars.get(x, 0) // per) for x in names if bars.get(x, 0) >= per]
    if not have:
        return None, 0
    full = next((h for h in have if h[1] >= n), None)
    return full or max(have, key=lambda h: h[1])


def material_of(recipe: str) -> str:
    """'leather', 'cloth', 'metal', 'wood', 'stone', 'glass' or 'bone': what a way takes."""
    if recipe in ("ballista_arrowheads",) or recipe.startswith("metal_"):
        return "metal"
    if recipe.startswith("leather_"):
        return "leather"
    if recipe.startswith(("cloth_", "yarn_", "silk_")):
        return "cloth"
    if recipe.startswith("glass_"):
        return "glass"
    if recipe.startswith("bone_"):
        return "bone"
    if recipe.startswith("stone_") or recipe == "mechanisms":
        return "stone"
    return "wood"


def can_make(recipe: str, token, n: int, s: dict, cfg: dict) -> tuple:
    """(pieces that can be ordered now, material for the order, why not). An unread count never holds an order."""
    st, b, need = _d(s.get("stocks")), _d(s.get("buildings")), _d(s.get("needs"))
    kind = material_of(recipe)
    shop = ("MetalsmithsForge" if kind == "metal" else "Leatherworks" if kind == "leather" else
            "Clothiers" if kind == "cloth" else "Craftsdwarfs" if recipe in WOOD_CRAFTS else recipe_shop(recipe))
    if shop and (b.get("workshops") is not None or b.get("furnaces") is not None) and not _has_shop(b, shop):
        return 0, None, f"no {shop} workshop"
    if kind == "metal":
        if "error" in _d(_d(s.get("military")).get("gear")) or not isinstance(s.get("military"), dict):
            return (n, token, "") if token else (0, None, "the bars could not be read")
        fuel = _d(s.get("supplies")).get("fuel")
        if isinstance(fuel, int) and fuel <= 0 and not _n(_d(b.get("workshops")).get("MagmaForge")):
            return 0, None, "no fuel for the forge"
        if token:
            have = _bars(s).get(token.split(":", 1)[1], 0) // TWO_BARS.get(recipe, 1)
            return min(n, have), token, "" if have else f"no {token.split(':', 1)[1].lower()} bars"
        metal, have = _metal_for(recipe, n, s)
        return min(n, have), metal and f"INORGANIC:{metal}", "" if have else "no metal bars it can be made of"
    if kind == "leather":
        have = st.get("leather")
    elif kind == "cloth":
        have = _cloth(s, FIBRES[recipe.split("_", 1)[0]])
    elif kind == "wood":
        have = st.get("wood")
    elif kind == "bone":
        have = need.get("bones")
    elif kind == "stone":
        have = _d(s.get("stone_use")).get("usable")
    else:
        have = None
    if not isinstance(have, int) or isinstance(have, bool):
        return n, token, ""
    return min(n, max(0, have)), token, "" if have > 0 else f"no {kind}"


def _stuck(recipe: str, memory, cfg: dict, now: int) -> bool:
    sc = _d(_d(getattr(memory, "stuck_cancelled", None)).get(recipe))
    t = sc.get("tick")
    return isinstance(t, int) and 0 <= now - t < stuck_hold_days(sc, cfg) * TICKS_PER_DAY


def _queued_for(s: dict, recipe: str, token) -> bool:
    """An order of this recipe stands, in the mandate's own material when it names one."""
    if not token:
        return queued(s, {recipe}) > 0
    mine = [o for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("material") == token]
    return queued(dict(s, orders=mine), {recipe}) > 0


def _ordered_in(s: dict, recipe: str) -> str | None:
    """(0.118) The metal the standing order of this recipe names: that one is kept and bought, not the one it would be
    ordered in today (a fort that got lead after ordering coins of iron kept the lead and let the iron go)."""
    return next((o["material"] for o in _l(s.get("orders")) if isinstance(o, dict) and str(o.get("material") or "").startswith("INORGANIC:")
                 and queued(dict(s, orders=[o]), {recipe}) > 0), None)


def _refusal(recipe, material) -> str:
    return f"{recipe}|{material or ''}"


def choose(m: dict, s: dict, cfg: dict, memory, now: int) -> tuple:
    """(recipe, material, amount, why not) of the next order; recipe None: nothing to order now."""
    ways = recipes_for(m)
    if not ways:
        named = str(m.get("material") or "")
        return None, None, 0, (f"no order can name that material ({named})" if named else "the AI knows no way to make one")
    e = _d(_ext(memory)["open"].get(key(m))) if memory is not None else {}
    refused = _d(_ext(memory).get("refused")) if memory is not None else {}
    stall = _n(cfg.get("mandates_stall_days"), 14) * TICKS_PER_DAY
    n = min(_n(m.get("remaining")), _n(cfg.get("mandate_max"), 10))
    why, first, tried, moved = [], None, _d(e.get("tried")), _n(e.get("moved"), now)
    shown = _n(e.get("shown"), -1)                    # when the pieces last went down
    open_ones = [r for r, token in ways if _queued_for(s, r, token)]
    # two ways at once is the most, and the second only when the first made nothing
    if len(open_ones) > 1 or (open_ones and now - moved < stall):
        return None, None, 0, ""
    for i, (r, token) in enumerate(ways):
        if r in open_ones:
            continue
        t = tried.get(r)
        if isinstance(t, int) and 0 <= now - t < stall and shown <= t:      # ordered, gone, and nothing made of it
            if now - t < 2 * TICKS_PER_DAY:
                return None, None, 0, ""                                    # (its order may not be on the list yet)
            why.append(f"the {r.replace('_', ' ')} order made nothing")
            continue
        amount, material, lack = can_make(r, token, n, s, cfg)
        t = refused.get(_refusal(r, material))
        if isinstance(t, int) and 0 <= now - t < 28 * TICKS_PER_DAY:
            why.append(f"{r.replace('_', ' ')}: the game refused the order")
            continue
        if i and material_of(r) == "wood" and isinstance(_d(s.get("stocks")).get("wood"), int):
            amount = min(amount, max(0, s["stocks"]["wood"] - _n(cfg.get("mandates_wood_keep"))))
            lack = lack or ("too little wood" if amount <= 0 else "")
        if amount <= 0:
            why.append(lack)
            continue
        if _stuck(r, memory, cfg, now):
            first = first or (r, material, amount)
            why.append(f"the {r.replace('_', ' ')} order got stuck")
            continue
        return r, material, amount, ""
    if open_ones:
        return None, None, 0, ""                       # ordered already, and no second way
    if first:
        return (*first, "stuck")                       # its only ways got stuck: tried again near the end (rule)
    return None, None, 0, "; ".join(dict.fromkeys(w for w in why if w)) or "nothing to make it of"


def rule(s: dict, cfg: dict, traits: dict, memory, proposals: list, notes: list) -> None:
    """planner.py's fourth step (the noble mandates)."""
    due = makes(s)
    if not due:
        return
    if not obeyed(s, cfg, traits):
        return
    if (traits.get("deference", 0) or 0) < -50:
        notes.append("Deference is low, but the noble's mandates are made anyway: unmet, DF jails one "
                     "of the fort's own dwarves for it")
    now = abs_tick(s)
    urgent = _n(cfg.get("mandates_urgent_days"), 56)
    for m in sorted(due, key=lambda m: _n(m.get("days_left"), 999)):
        left, n = m.get("days_left"), _n(m.get("remaining"))
        recipe, material, amount, why = choose(m, s, cfg, memory, now)
        if why == "stuck":
            again = _d(_ext(memory).get("again"))
            last = again.get(recipe)
            if isinstance(last, int) and 0 <= now - last < 28 * TICKS_PER_DAY:
                notes.append(f"mandate for {n} {words(m)}: its order got stuck a second time; nothing else makes it")
                continue
            if not (isinstance(left, int) and left <= urgent):
                notes.append(f"mandate for {n} {words(m)}: its order got stuck; tried again with {urgent} days left")
                continue
            if memory is not None:                  # the hold of the last cancel gives way once: a jail is worse
                _ext(memory)["again"] = {**again, recipe: now}
                _d(getattr(memory, "stuck_cancelled", None)).pop(recipe, None)
        elif recipe is None:
            if why:
                buys = [w["key"] for w in wants(dict(s, mandates=[m]), cfg)]
                notes.append(f"mandate for {n} {words(m)} ({left if left is not None else '?'} days left): {why}"
                             + ("; the AI asks the caravans for what it takes" if buys else ""))
            continue
        action = {"type": "work_order", "recipe": recipe, "amount": amount}
        if material:
            action["material"] = material
        proposals.append(Proposal("mandate", action,
                                  f"noble mandate: make {n} {words(m)} ({left if left is not None else '?'} days left)"
                                  + (f": {amount} now, there is no more to make them of" if amount < min(n, 10) else ""),
                                  1 if isinstance(left, int) and left <= urgent else 3, True))


# --- the material kept for it -----------------------------------------------------------

def _way(m: dict, s: dict, cfg: dict, memory) -> tuple:
    """(recipe, material or None, is there enough for all of it) the mandate is met by: the one on order, else the
    one ordered next, else the usual one."""
    ways = recipes_for(m)
    on_order = next(((r, t) for r, t in ways if _queued_for(s, r, t)), None)
    if on_order:
        r, token = on_order
        if token is None and material_of(r) == "metal":
            token = _ordered_in(s, r)
        n = min(_n(m.get("remaining")), _n(cfg.get("mandate_max"), 10))
        amount, material, _lack = can_make(r, token, n, s, cfg)
        return r, material or token, amount >= n
    recipe, material, amount, _why = choose(m, s, cfg, memory, abs_tick(s))
    if recipe:
        return recipe, material, amount >= min(_n(m.get("remaining")), _n(cfg.get("mandate_max"), 10))
    return (*ways[0], False) if ways else (None, None, False)


def needed(s: dict, cfg: dict, memory=None) -> dict:
    """{'leather': n, 'cloth': n, 'bars': {metal: n}} the open mandates still take, each by its _way."""
    out: dict = {"leather": 0, "cloth": 0, "bars": {}}
    for m in makes(s):
        recipe, token, _all = _way(m, s, cfg, memory)
        if not recipe:
            continue
        n = min(_n(m.get("remaining")), _n(cfg.get("mandate_max"), 10))
        kind = material_of(recipe)
        if kind == "leather" or kind == "cloth" and recipe.startswith("cloth_"):     # (yarn and silk, for a rope at most, are not kept)
            out[kind] += n
        elif kind == "metal":
            metal = token.split(":", 1)[1] if token else _metal_for(recipe, n, s)[0]
            if metal:
                out["bars"][metal] = out["bars"].get(metal, 0) + n * TWO_BARS.get(recipe, 1)
    return out


def wants(s: dict, cfg: dict, memory=None) -> list:
    """[{"key", "count"}] to buy for the open mandates: what their ways take and the fort lacks."""
    if not on(cfg):
        return []
    st, bars, need = _d(s.get("stocks")), _bars(s), needed(s, cfg, memory)
    out, metals = [], []
    for k, have in (("leather", st.get("leather")), ("cloth", _cloth(s))):
        short = need[k] - _n(have)
        if need[k] and short > 0 and isinstance(have, int):
            out.append({"key": "SKIN_TANNED" if k == "leather" else "CLOTH:PLANT", "count": short})
    gear = _d(s.get("military")).get("gear")
    # (0.118) a fort without a single bar: Lua's empty table reaches us as [], and that is a count too
    read = isinstance(gear, dict) and "error" not in gear and any(isinstance(gear.get(k), dict) or gear.get(k) == [] for k in ("all_bars", "bars"))
    for m in makes(s) if read else ():                  # (bars nobody counted are not bought)
        r, token, _enough = _way(m, s, cfg, memory)
        if r and material_of(r) == "metal":
            metal = token.split(":", 1)[1] if token else "IRON" if r in ARMS or r == "metal_anvil" else "METAL"
            metals.append((metal, min(_n(m.get("remaining")), 10) * TWO_BARS.get(r, 1)))
    for metal, n in sorted(metals, key=lambda x: x[0] == "METAL"):      # any metal's last: it takes what the named ones leave
        have = bars.get(metal, 0) if metal != "METAL" else sum(max(0, b) for k, b in bars.items() if k != "METAL") + bars.get("METAL", 0)
        if have < n:
            out.append({"key": f"BAR:{metal}", "count": n - max(0, have)})
        bars[metal] = bars.get(metal, 0) - n            # one purse for all of them
    return [w for w in out if w["count"] > 0]


def keep(s: dict, ctx, proposals: list, notes: list) -> None:
    """(filter) No other order of the AI's takes the last leather, cloth or bars a mandate waits for."""
    cfg = ctx.cfg
    if not on(cfg) or not makes(s) or s.get("civ_alert"):         # (under the alarm nothing waits for a noble)
        return
    from planner_core import STUCK_HOLD_EXEMPT, _traits, limit_exempt      # (a well's rope, drink, a mood: no noble's)
    if not obeyed(s, cfg, getattr(ctx, "traits", None) or (_traits(s) if isinstance(s.get("settings"), dict) else {})):
        return
    # what is left is one purse: each order let through takes its part of it
    need, st, bars = needed(s, cfg, getattr(ctx, "memory", None)), dict(_d(s.get("stocks"))), _bars(s)
    st["cloth"] = _cloth(s)
    held = set()

    def takes(p) -> bool:
        a = p.action
        if a.get("type") != "work_order" or p.rule in ("mandate", "mood", "mood_reserve") \
                or limit_exempt(p.rule) or p.rule in STUCK_HOLD_EXEMPT or a.get("recipe") == "metal_pick":
            return False
        r, n = str(a.get("recipe")), _n(a.get("amount"), 1)
        kind = material_of(r)
        if r in LEATHER_USES and need["leather"] and isinstance(st.get("leather"), int):
            if st["leather"] - n < need["leather"]:
                held.add("leather")
                return True
            st["leather"] -= n
        elif r.startswith("cloth_") and need["cloth"] and isinstance(st.get("cloth"), int):
            if st["cloth"] - n < need["cloth"]:
                held.add("cloth")
                return True
            st["cloth"] -= n
        elif kind == "metal" and need["bars"]:
            metal = str(a.get("material") or "").split(":")[-1].upper()
            n *= TWO_BARS.get(r, 1)
            if metal in need["bars"]:
                if bars.get(metal, 0) - n < need["bars"][metal]:
                    held.add(f"{metal.lower()} bars")
                    return True
                bars[metal] -= n
        return False
    proposals[:] = [p for p in proposals if not takes(p)]
    if held:
        notes.append("kept for a noble's mandate, no other order takes it: " + ", ".join(sorted(held)))


# --- followed to its end -------------------------------------------------------------------

def crimes(s: dict):
    """How many mandate crimes DF holds, or None when it can't be told."""
    c = _d(_d(s.get("justice")).get("crimes"))
    if not isinstance(c.get("kinds"), dict):
        return None
    return _n(c["kinds"].get(CRIME))


def note_mandates(s: dict, memory, cfg: dict) -> None:
    """(note_cycle) Each mandate's pieces and days; those that are gone judged, and written once."""
    if not on(cfg) or memory is None or "mandates" in _d(s.get("_errors")) or not isinstance(s.get("mandates"), list):
        return
    e, now = _ext(memory), abs_tick(s)
    n_crimes = crimes(s)
    here = {}
    for m in _l(s.get("mandates")):
        if isinstance(m, dict) and m.get("kind") == "Make":
            here.setdefault(key(m), []).append(m)
    # two of one noble for the same thing: one line, the pieces together, the nearest end
    def known(ms, f):                          # None: one of them wasn't read
        vs = [m.get(f) for m in ms]
        return vs if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vs) else None
    seen = {k: {"rem": sum(int(v) for v in known(ms, "remaining")) if known(ms, "remaining") else None,
                "days": min(int(v) for v in known(ms, "days_left")) if known(ms, "days_left") else None,
                "what": words(ms[0]), "by": ms[0].get("by"), "easy": bool(recipes_for(ms[0]))}
            for k, ms in here.items()}
    for k, old in list(e["open"].items()):
        old = _d(old)
        gone = now - _n(old.get("last"), now)
        ran_out = _n(old.get("days")) - gone / TICKS_PER_DAY <= 2
        new = seen.get(k)
        if new is not None and None in (new["rem"], new["days"]):     # half read: the last sure count stands
            ran = _n(old.get("days")) - int(gone / TICKS_PER_DAY)
            if gone >= TICKS_PER_DAY:
                old.update(last=now, days=max(0, ran) if new["days"] is None else new["days"])
            continue
        # DF gives the same noble's next wish for the same thing a new time: the old one is over
        again = new is not None and _n(new["days"]) > _n(old.get("days")) + 5
        if new is not None and new["rem"] > 0 and not again:
            if new["rem"] < _n(old.get("rem")):
                old["moved"] = old["shown"] = now
                old["made"] = _n(old.get("made")) + _n(old.get("rem")) - new["rem"]
            old.update(rem=new["rem"], days=new["days"], last=now)
            if n_crimes is not None:
                old["crimes"] = n_crimes
            e["open"][k] = old
            continue
        if new is not None and new["rem"] == 0 or not ran_out or _n(old.get("rem")) == 0:
            how = "met"
        else:
            before = old.get("crimes")
            how = "crime" if isinstance(before, int) and n_crimes is not None and n_crimes > before else "lapsed"
        e["open"].pop(k)
        e["ended"][how] = _n(e["ended"].get(how)) + 1
        if how != "met" and old.get("easy"):
            e["ended"]["missed_easy"] = _n(e["ended"].get("missed_easy")) + 1
        e["log"].append({"kind": "mandate_end", "how": how, "what": old.get("what"), "by": old.get("by"),
                         "left": 0 if how == "met" else _n(old.get("rem")), "days": round((now - _n(old.get("since"), now)) / TICKS_PER_DAY),
                         "orders": _l(old.get("orders"))[-6:],
                         "text": f"{old.get('by') or 'a noble'}'s mandate for {old.get('what')}: "
                                 + {"met": "met", "crime": f"not met ({_n(old.get('rem'))} short): a crime, and a dwarf blamed for it",
                                    "lapsed": f"lapsed with {_n(old.get('rem'))} short, no crime seen"}[how]})
    for k, v in seen.items():
        if k not in e["open"] and v["days"] is not None and (v["rem"] or 0) > 0:
            e["open"][k] = {**v, "since": now, "last": now, "moved": now, "made": 0, "orders": []}
            if n_crimes is not None:
                e["open"][k]["crimes"] = n_crimes
            e["log"].append({"kind": "mandate_new", "what": v["what"], "by": v["by"], "left": v["rem"], "days": v["days"],
                             "text": f"{v['by'] or 'a noble'} asks for {v['rem']} {v['what']} within {v['days']} days"
                                     + ("" if v["easy"] else " (the AI knows no way to make it)")})
    del e["log"][:-12]
    for r, t in list(e["refused"].items()):
        if not isinstance(t, int) or not 0 <= now - t < 28 * TICKS_PER_DAY:
            e["refused"].pop(r)


def record(action, reply, memory, now) -> None:
    a, r = _d(action), _d(reply)
    if a.get("type") != "work_order" or a.get("dry_run"):
        return
    e = _ext(memory)
    if r.get("ok") is False and r.get("rejected"):
        if e["open"] and str(a.get("recipe")) in {x for v in (*ITEMS.values(), *SUBTYPES.values()) for x in v}:
            e["refused"][_refusal(a.get("recipe"), a.get("material"))] = now
        return
    if not r.get("ok"):
        return
    for k, v in e["open"].items():
        parts = k.split("|")
        m = {"item": parts[1], "subtype": parts[2], "material_token": parts[3]} if len(parts) == 4 else {}
        ways = recipes_for(dict(m, material_is_stone=material_of(str(a.get("recipe"))) == "stone"))
        if any(r_ == str(a.get("recipe")) and t in (None, a.get("material")) for r_, t in ways):
            v["tried"] = {**_d(v.get("tried")), str(a.get("recipe")): now}
            v["orders"] = (_l(v.get("orders")) + [f"{a.get('recipe')} x{a.get('amount')}"])[-6:]
            v["moved"] = now                       # the order's own time to show something (two nobles' for the same: both)


def journal(s: dict, memory) -> list:
    e = _ext(memory)
    out, e["log"] = e["log"], []
    return out
