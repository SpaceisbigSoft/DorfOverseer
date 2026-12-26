"""(0.109 clothes) What still kept the dwarves bare and the archers without quivers with 0.108's
rules (86 season reports of six forts, 5 Dec, walked through its planner):

  * sew      DFHack's tailor does sew for those who lack a piece, but only from what lies
             over TEN cloth of a kind (tailor.cpp default_reserve; no command changes it).
             The forts held 0 to 6 of each kind, for years: it never sewed. The AI made only
             shoes, only of plant cloth. So the AI sews shoes, trousers and shirts from the
             first ten of each kind, over the moods' reserve; the tailor has the rest.
  * quivers  5 leather are kept for moods and the forts had 1 or 2: 25 of the 26 quiver orders
             were held. A quiver is made once per archer: it may take that leather, unless a
             mood waits for leather now (select()'s own hold, unchanged).
  * shops    A and F had ten leather and seven archers without a quiver for two years, and no
             leatherworks: only the moods asked for one, and only beside a tanner's.
  * copper   boots and gauntlets are ordered whenever bars allow; iron ore was down to a few
             stones while 40 to 70 of copper ore lay by: it was smelted only when there was
             no iron ore at all. With shirts, helms and weapons given it is smelted beside.

Switches: homes_sew (brain/features/f_homes.py); gear_quivers_leather, gear_leather_shop and
gear_copper_limbs (f_gear.py). Off, or the key left out: as before.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _has_shop, _workshops_busy, abs_tick, is_ranged, player_rules, queued
from util import is_int as _num

__all__ = ["HOMES_CONFIG", "GEAR_CONFIG", "sew", "quivers_short", "quiver_leather", "leather_shop", "copper_limbs", "iron_view"]

HOMES_CONFIG = {
    "homes_sew": True,
    "homes_wearable_on": True,         # (0.109.1) only pieces that fit, in a stockpile, count as clothes to be had
    "homes_sew_cooldown_ticks": 1200,
    "homes_sew_batch": 10,             # pieces an order at most (the tailor's ten is the bound anyway)
}
GEAR_CONFIG = {
    "gear_quivers_leather": True,
    "gear_leather_shop": True,
    "gear_leather_shop_cooldown_ticks": 1200,         # (one of a kind waits by shop_placed; a tanner's holds no leatherworks up)
    "gear_copper_limbs": True,
    "gear_copper_limbs_cooldown_ticks": 5 * 1200,
    "gear_copper_bars": 20,            # copper bars in store: no more smelted for it
    "gear_copper_iron_left": 10,       # iron ore stones in store: more than this and the smelters have iron to do
    "gear_copper_fuel": 20,            # charcoal and coke in store, the iron's first
}

IRON_ORES = {"HEMATITE", "LIMONITE", "MAGNETITE"}
BARS_AN_ORE = 4                        # what the smelter makes of one ore stone
TAILOR_KEEPS = 10                      # DFHack 53.17-r1 plugins/tailor.cpp: default_reserve, of each kind
KINDS = {"plant": "cloth", "silk": "silk", "yarn": "yarn"}     # cloth kind -> the recipes' first word
PIECES = (("legs", "trousers"), ("body", "shirt"), ("shoes", "shoes"))
# worn as armour: civilians never put these on
ARMOUR = {"ITEM_PANTS_GREAVES", "ITEM_PANTS_LEGGINGS", "ITEM_ARMOR_BREASTPLATE", "ITEM_ARMOR_MAIL_SHIRT",
          "ITEM_ARMOR_LEATHER", "ITEM_SHOES_BOOTS", "ITEM_SHOES_SOCKS"}      # (socks: no shoes)


# --- clothes ------------------------------------------------------------------------------

def wearable(cl: dict, part: str, cfg: dict) -> int | None:
    """(0.109.1) Free pieces a citizen would put on: his size, no armour or socks, in a stockpile or at the bench that
    made them (lua/ai-society-needs.lua wearable_count); None from a bridge that doesn't say, or switched off."""
    r = _d(_d(cl.get("wearable")).get(part))
    if not cfg.get("homes_wearable_on") or not _num(r.get("stockpile")) or not _num(r.get("workshop")):
        return None
    return r["stockpile"] + r["workshop"]


def _free_pieces(cl: dict, part: str, cfg: dict) -> int:
    """Finished pieces of the kind nobody owns (0 from a bridge that doesn't say)."""
    fit = wearable(cl, part, cfg)
    if fit is not None:
        return fit // 2 if part == "shoes" else fit
    kinds = _d(cl.get("free_shoes_detail")).get("kinds") if part == "shoes" else _d(cl.get("free_clothes")).get(part)
    n = sum(v for k, v in _d(kinds).items() if _num(v) and k not in ARMOUR)
    return n // 2 if part == "shoes" else n


def _held(recipe: str, s: dict, memory, cfg: dict, now: int) -> bool:
    """select() would hold this order (a mood waits, an old stuck cancel, no input)."""
    from order_check import hold_lifted, order_gate
    from planner_core_fort import stuck_hold_days
    from planner_moods import mood_blocked
    from planner_order_life import hold_over
    p = Proposal("homes_sew", {"type": "work_order", "recipe": recipe, "amount": 1}, "", 4, True)
    sc = _d(_d(getattr(memory, "stuck_cancelled", None)).get(recipe))
    stuck = (_num(sc.get("tick")) and 0 <= now - sc["tick"] < stuck_hold_days(sc, cfg) * TICKS_PER_DAY
             and not (int(sc.get("n") or 1) < 2 and hold_lifted(p, s, memory, cfg))
             and not hold_over(p, (now - sc["tick"]) // TICKS_PER_DAY, s, cfg))
    return bool(stuck or recipe in mood_blocked(s)[0] or order_gate(p, s, memory, cfg, now))


def sew(s: dict, cfg: dict, citizens: int, proposals: list, memory=None) -> None:
    """Runs among the filters: the comfort rule's cloth shoes give way to it."""
    if not (cfg.get("homes_on") and cfg.get("homes_sew")) \
            or {"needs", "supplies", "orders", "stocks"} & set(_d(s.get("_errors"))):
        return
    cl, su = _d(_d(s.get("needs")).get("clothing")), _d(s.get("supplies"))
    without, cloth = _d(cl.get("without")), su.get("cloth_kinds")
    if not without or not isinstance(cloth, dict) or not all(_num(cloth.get(k)) for k in KINDS) \
            or not _has_shop(_d(s.get("buildings")), "Clothiers"):
        return
    proposals[:] = [p for p in proposals if not (p.rule == "comfort" and p.action.get("recipe") == "cloth_shoes")]
    from planner_stores import spare_wanted
    lack, ahead, spare = {}, {}, spare_wanted(s, cfg)
    for part, word in PIECES:
        n = without.get(part)
        if _num(n) and n >= max(3, citizens * float(cfg.get("barefoot_share", 0.05))):
            due = queued(s, {f"{k}_{word}" for k in KINDS.values()} | ({"leather_shoes"} if part == "shoes" else set()))
            due += sum(int(p.action.get("amount") or 0) for p in proposals if p.action.get("recipe") == "leather_shoes"
                       and part == "shoes")
            lack[part] = n - _free_pieces(cl, part, cfg) - due
        elif _num(n) and spare:                            # (0.110, 3.6) some ahead of the migrants
            due = queued(s, {f"{k}_{word}" for k in KINDS.values()} | ({"leather_shoes"} if part == "shoes" else set()))
            if spare - _free_pieces(cl, part, cfg) - due > 0:
                ahead[part] = spare - _free_pieces(cl, part, cfg) - due
    if not any(n > 0 for n in lack.values()):              # (never of the cloth the bare wait for)
        lack = ahead
    from order_check import _claimed
    from planner_moods import MOOD_RESERVES, mood_reserve_counts
    from planner_mood_kit import kit_want
    counts = mood_reserve_counts(s, cfg)
    tailor = _d(s.get("tools")).get("tailor") is True      # (unread: not counted on)
    room, his = {}, 0
    for kind in KINDS:
        have, key = counts.get(f"{kind}_cloth"), f"{kind}_cloth"
        if not _num(have):
            continue
        keep = kit_want(s, cfg, key, int(cfg.get(MOOD_RESERVES[key][0]) or 0))
        have -= _claimed(f"cloth:{kind}", s, cfg)
        if tailor:
            his += max(0, have - TAILOR_KEEPS)
            have = min(have, TAILOR_KEEPS)
        room[kind] = have - keep
    short, now = sum(max(0, n) for n in lack.values()) - his, abs_tick(s)
    ways = [(k, p, w) for k in room if room[k] > 0 for p, w in PIECES
            if short > 0 and lack.get(p, 0) > 0 and not _held(f"{KINDS[k]}_{w}", s, memory, cfg, now)]
    if not ways:
        return
    kind, part, word = max(ways, key=lambda x: (room[x[0]], lack[x[1]]))
    n = min(room[kind], lack[part], short, int(cfg["homes_sew_batch"]))
    proposals.append(Proposal("homes_sew", {"type": "work_order", "recipe": f"{KINDS[kind]}_{word}", "amount": n},
                              (f"a few {word} ahead of the next arrivals" if lack is ahead else
                               f"{without[part]} of {citizens} citizens have no {word}")
                              + (f" and DFHack's tailor leaves the last {TAILOR_KEEPS} cloth of a kind alone" if tailor
                                 else "")
                              + f": sew {n} of the {cloth[kind]} {kind} cloth", 4, True))


# --- quivers ------------------------------------------------------------------------------

def _gear(s: dict) -> dict:
    g = _d(_d(s.get("military")).get("gear"))
    return {} if "error" in g or "military" in _d(s.get("_errors")) else g


def quivers_short(s: dict, ordered: bool = True) -> int:
    """Archers' places with no quiver given, free or (`ordered`) on order (0: unread)."""
    g = _gear(s)
    if not _num(g.get("ranged_places")) or not _num(g.get("quivers_assigned")):
        return 0
    return max(0, g["ranged_places"] - g["quivers_assigned"] - int(g.get("quivers_free") or 0)
               - (queued(s, {"leather_quiver"}) if ordered else 0))


def quiver_leather(s: dict, cfg: dict) -> bool:
    """The moods' reserve of leather gives way to a quiver."""
    return bool(cfg.get("gear_on") and cfg.get("gear_quivers_leather") and quivers_short(s))


def leather_shop(s, ctx, proposals, notes) -> None:
    """Archers without quivers: the leatherworks (a tanner's first when there is no
    leather and none), one building on free floor, no level dug."""
    cfg, b = ctx.cfg, _d(s.get("buildings"))
    n = quivers_short(s, False) if cfg.get("gear_on") and cfg.get("gear_leather_shop") else 0
    from planner_armoury import flask_shop
    skins = 0 if n else flask_shop(s, cfg)             # (0.110 3.2) and soldiers without a waterskin
    if not (n or skins) or not player_rules(s)["make_gear"] or s.get("civ_alert") is True or not b.get("workshops") \
            or {"buildings", "stocks"} & set(_d(s.get("_errors"))) \
            or not skins and not any(is_ranged(q) for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)):
        return
    from planner_moods import _shop_coming, leather_count, shop_placed
    leather = leather_count(s) or 0
    kind = "Leatherworks" if leather or _has_shop(b, "Tanners") else "Tanners" if _has_shop(b, "Butchers") else None
    if (kind is None or _has_shop(b, kind) or _shop_coming(s, kind) or shop_placed(s, ctx.memory, kind)
            or any(kind == p.action.get("kind") or kind in _l(p.action.get("shops")) for p in proposals)):
        return
    why = ((f"{n} archers have no quiver (they can't carry bolts)" if n else
            f"{skins} soldiers have no waterskin (they carry no water out)") + f" and the fort has no {kind}"
           + (f" for its {leather} leather" if leather else ""))
    act = {"type": "place_mood_shop", "kind": kind}
    from refused_known import shop_needs_level           # (0.116c)
    if shop_needs_level(ctx.memory, act):
        pr = _d(s.get("projects"))
        open_ = [p for p in _l(pr.get("open")) if isinstance(p, dict)]
        if "projects" not in _d(s.get("_errors")) and len(open_) < (pr.get("max_open") or 2) and not _workshops_busy(open_):
            proposals.append(Proposal("gear_leather_shop", {"type": "start_project", "kind": "workshops", "shops": [kind]},
                                      why + ": no floor is free for one, so its room is dug", 4))
            return                                       # (no slot for it: the floor is asked for again, as the ledger paces it)
    proposals.append(Proposal("gear_leather_shop", act, why + ": one placed on free floor", 4))


# --- boots and gauntlets --------------------------------------------------------------------

def iron_view(s: dict, cfg: dict) -> dict:
    """The report as the ordinary smelting reads it: with iron ore in store, an order for
    another ore (gone from the store or not) doesn't count as the one smelting order open."""
    if not (cfg.get("gear_on") and cfg.get("gear_copper_limbs")):
        return s
    by = _d(_d(s.get("industry")).get("ore_stock_by"))
    iron = {k for k, v in by.items() if "IRON" in _l(_d(v).get("metals")) and _num(v.get("n")) and v["n"] > 0}
    if not iron:
        return s
    return dict(s, orders=[o for o in _l(s.get("orders")) if not (isinstance(o, dict) and o.get("recipe") == "smelt_ore"
                                                                  and str(o.get("material")).startswith("INORGANIC:")
                                                                  and str(o["material"])[10:] not in iron | IRON_ORES)])


def copper_limbs(s, ctx, proposals, notes) -> None:
    """A batch of copper ore beside the iron's, for the boots, gauntlets, greaves and shields
    still missing. Not before every soldier has a shirt and a helm (those wait for iron)."""
    cfg, g, b = ctx.cfg, _gear(s), _d(s.get("buildings"))
    rules_ = player_rules(s)
    if (not (cfg.get("gear_on") and cfg.get("gear_copper_limbs")) or not g.get("forges") or not rules_["make_gear"]
            or not rules_["import_smelting"] or {"industry", "supplies", "orders", "buildings"} & set(_d(s.get("_errors")))):
        return
    kit, bars = _d(g.get("kit")), {k: v for k, v in _d(g.get("bars")).items() if _num(v)}

    def bare(x):
        row = _d(g.get("shields")) if x == "shields" else _d(kit.get(x))
        return row["entries"] - row["given"] if _num(row.get("entries")) and _num(row.get("given")) else None
    core, limbs = [bare(x) for x in ("body", "helms")], sum(max(0, bare(x) or 0) for x in ("boots", "gloves", "pants",
                                                                                            "shields"))
    ores = {k: v for k, v in _d(_d(s.get("industry")).get("ore_stock_by")).items()
            if isinstance(v, dict) and _num(v.get("n")) and v["n"] > 0}
    iron = sum(v["n"] for v in ores.values() if "IRON" in _l(v.get("metals")))
    copper = {k: v["n"] for k, v in ores.items() if "COPPER" in _l(v.get("metals")) and "IRON" not in _l(v.get("metals"))}
    furnaces = _d(b.get("furnaces"))
    magma, fuel = bool(furnaces.get("MagmaSmelter")), int(_d(s.get("supplies")).get("fuel") or 0)
    from planner_dress import iron_gone                  # (0.112) no iron to come: the shirts and helms in copper too
    gone = iron_gone(s, cfg, iron)
    limbs += sum(x or 0 for x in core) if gone else 0
    if (any(x is None or x > 0 and not gone for x in core) or limbs < 3 or not copper or iron > int(cfg["gear_copper_iron_left"])
            or bars.get("COPPER", 0) >= int(cfg["gear_copper_bars"])
            or sum(bars.values()) >= cfg["smelt_when_bars_below"]
            or not (magma or (furnaces.get("Smelter") and fuel >= int(cfg["gear_copper_fuel"])))
            or any(p.action.get("recipe") == "smelt_ore" and str(p.action.get("material"))[10:] in copper
                   for p in proposals)
            or any(o.get("recipe") == "smelt_ore" and o.get("by_ai") and (o.get("amount_left") or _d(o.get("jobs")).get("n"))
                   and str(o.get("material"))[10:] in copper for o in _l(s.get("orders")) if isinstance(o, dict))):
        return
    ore = max(copper, key=lambda k: (copper[k], k))
    want = min(limbs * int(cfg["gear_bars"]["boots"]), int(cfg["gear_copper_bars"]) - bars.get("COPPER", 0))
    n = min(copper[ore], int(cfg["smelt_batch"]), -(-want // BARS_AN_ORE), 99 if magma else fuel - iron)
    if n <= 0:
        return                                        # the fuel is the iron's
    proposals.append(Proposal("gear_copper_limbs", {"type": "work_order", "recipe": "smelt_ore", "amount": n,
                                                    "material": f"INORGANIC:{ore}"},
                              f"{limbs} boots, gauntlets, greaves and shields are missing, {iron} iron ore is left and "
                              f"{copper[ore]} {ore.lower()} lies by: smelt {n} (copper is better than bare hands)", 4,
                              True))
