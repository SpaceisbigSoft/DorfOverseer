"""From ore to worn piece (0.110, 3.2): one ledger for every piece the soldiers lack, and what it waits for.

run200, 24 Dec: 17 soldiers without greaves, 59 of 69 without a waterskin; 3 bars of weapon-grade metal in store beside 27 free
weapons and 8 helms nobody lacked. Six rules each looked at one step (the uniform, the forge, the bars, the smelter, the ore,
the leather) and none said where the chain stood.

  ledger  report section `arms_ledger`, by kind: how many places are bare, for how many days, and the step it stands at:
            to hand out   a free piece lies there           forging      somebody is at the job
            hands         the job waits at the forge        order        bars enough, no order yet
            smelting      ore is being smelted              fuel / smelter / ore   what the smelting lacks
            leather       no hide to spare for a quiver or a waterskin
          `bare`: the most places bare of one of weapons, shirts and helms; `bare_days`: the soldier-days so this year.
          The kind that has waited longest is said once in SAY_DAYS.
  melt    bars short while pieces are to be made: what no uniform here takes (too big for a dwarf's hands, bows, blowguns) and
          what lies over a reserve (lua/ai-spare-melt.lua), a few at a time, and the smelter's order for it ahead of the
          clutter's. Only with a smelter and fuel (or magma); never masterworks, picks, wood axes, crossbows; never while the marked wait.
  flasks  soldiers without one and no leather to spare: metal flasks, three a bar, of metals no weapon is made of.
          Leather for the rest is asked of the caravans, and a leatherworks is built for waterskins as for quivers.
`orders_armoury_on` False: none of it.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick
from util import int_or_none as _int

BOOK = "arms_ledger"
CONFIG = {
    "orders_armoury_on": True,
    "orders_melt_bars": 10,         # weapon-grade bars under which spare arms are melted
    "orders_melt_max": 5,           # so many marked at a time
    "melt_spare_cooldown_ticks": 7 * 1200,
    "flask_metal_cooldown_ticks": 7 * 1200,
}
KEEP_SPARE = {"weapons": 6, "body": 3, "helms": 4, "shields": 4, "pants": 3, "boots": 4, "gloves": 4}    # over the bare places
CORE = ("weapons", "body", "helms")
SAY_DAYS, SAY_FROM = 14, 21
FLASK_METALS = ("LEAD", "NICKEL", "ZINC", "SILVER")       # (tin is bronze's)
FLASKS_A_BAR = 3
BIG = ("SWORD_2H", "AXE_GREAT", "HALBERD", "MAUL", "PIKE", "BLOWGUN", "ITEM_WEAPON_BOW")
KEPT = ("PICK", "CROSSBOW", "AXE_BATTLE")           # never melted (tools; as in the Lua file)
TRAINING = "_TRAINING"
WORDS = {"weapons": "weapon", "body": "body armour", "helms": "helm", "shields": "shield", "boots": "boots", "gloves": "gauntlets",
         "pants": "greaves", "quivers": "quiver", "flasks": "waterskin or flask"}
STEPS = {"to hand out": "free ones lie in the fort and aren't handed out", "forging": "being made", "hands": "the job waits for a hand",
         "order": "nothing ordered though there is what it takes", "smelting": "the ore is being smelted",
         "smelt": "ore in store and no smelting order", "fuel": "no fuel for the smelter", "smelter": "no smelter",
         "ore": "no bars and no ore in store", "leather": "no leather to spare", "shop": "no bench for it"}


def on(cfg) -> bool:
    return _d(cfg).get("orders_armoury_on", True) is not False


def _gear(s: dict) -> dict:
    g = _d(_d(s.get("military")).get("gear"))
    return {} if "error" in g or "military" in _d(s.get("_errors")) else g


def _sum(d) -> int:
    return sum(v for v in _d(d).values() if _int(v))


def _bare(g: dict, picks: int = 0) -> dict:
    """{kind: (places with no piece given, free pieces they could take)}; picks: soldiers with a pick in hand, no weapon.
    (0.117) No more places without a weapon than men without one in hand: a Merchant city's three wore copper and iron, DF had
    given none of them out (its places take any weapon), and the ledger said "3 without a weapon for 127 days"."""
    out = {}
    if _int(g.get("weapon_gaps")) is not None:
        men, armed = _int(g.get("soldiers")), _int(_d(g.get("held")).get("armed"))
        gaps = g["weapon_gaps"] if men is None or armed is None else min(g["weapon_gaps"], max(0, men - max(0, armed - picks)))
        out["weapons"] = (gaps, _int(g.get("weapon_gaps_fillable")) or 0)
    spare = _d(g.get("spare"))
    for kind in ("body", "helms", "shields", "boots", "gloves", "pants"):
        slot = _d(g.get("shields")) if kind == "shields" else _d(_d(g.get("kit")).get(kind))
        need, got = _int(slot.get("entries")), _int(slot.get("given"))
        if need is not None and got is not None:
            out[kind] = (max(0, need - got), (_int(spare.get(kind)) or 0) // (2 if kind in ("boots", "gloves") else 1))
    for kind, places, had, free in (("quivers", "ranged_places", "quivers_assigned", "quivers_free"),
                                    ("flasks", "flask_places", "flasks_assigned", "flasks_free")):
        if _int(g.get(places)) is not None and _int(g.get(had)) is not None:
            out[kind] = (max(0, g[places] - g[had]), _int(g.get(free)) or 0)
    return out


def _recipes(kind: str, s: dict) -> set:
    from planner_core import GEAR_WEAPONS
    from planner_gear_arms import CROSSBOWS, KINDS
    if kind == "weapons":
        return set(GEAR_WEAPONS.values()) | CROSSBOWS
    if kind == "quivers":
        return {"leather_quiver"}
    if kind == "flasks":
        return {"leather_waterskin", "glass_vial", "metal_flask"}
    return {KINDS[kind][1]} | {"body": {"metal_breastplate", "leather_armor"}, "helms": {"leather_cap"}, "boots": {"leather_high_boots"},
                               "gloves": {"leather_gloves"}, "pants": {"leather_leggings"}}.get(kind, set())


def _step(kind: str, spare: int, s: dict, cfg: dict) -> str:
    if spare > 0:
        return "to hand out"
    rows = [o for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("recipe") in _recipes(kind, s) and (_int(o.get("amount_left")) or 0) > 0]
    if any(_int(_d(o.get("jobs")).get("working")) for o in rows):
        return "forging"
    if rows:
        return "hands"
    from planner_core import _has_shop
    b = _d(s.get("buildings"))
    if kind in ("quivers", "flasks"):
        if not _has_shop(b, "Leatherworks"):
            return "shop"
        return "order" if leather_free(s, cfg) > 0 else "leather"
    if not _has_shop(b, "MetalsmithsForge"):
        return "shop"
    g = _gear(s)
    if _sum(g.get("bars")) >= int(_d(cfg.get("gear_bars")).get(kind, 1) or 1):
        return "order"
    if any(_d(o).get("recipe") in ("smelt_ore", "melt_metal") and _int(_d(o).get("amount_left")) for o in _l(s.get("orders"))):
        return "smelting"
    if not _int(_d(s.get("industry")).get("ore_stock")):
        return "ore"
    if not _has_shop(b, "Smelter"):
        return "smelter"
    return "smelt" if _fuelled(s) else "fuel"


def _fuelled(s: dict) -> bool:
    f = _d(_d(s.get("buildings")).get("furnaces"))
    return bool(f.get("MagmaSmelter")) or bool(f.get("Smelter")) and (_int(_d(s.get("supplies")).get("fuel")) or 0) > 0


def note(s: dict, state: dict, memory, cfg: dict) -> None:
    """Once a report: how each kind stands, and since when."""
    if memory is None:
        return
    if not on(cfg):
        memory.ext.pop(BOOK, None)
        return
    g = _gear(s)
    if not g:
        return
    now, b, rows = abs_tick(s), memory.ext.setdefault(BOOK, {}), {}
    since = b.setdefault("since", {})
    bare = _bare(g, _int(_d(s.get("labor")).get("soldier_picks")) or 0)
    for kind, (n, spare) in bare.items():
        if n <= 0:
            since.pop(kind, None)
            continue
        at = _int(since.get(kind))
        if at is None or at > now:
            at = since[kind] = now
        rows[kind] = {"bare": n, "days": (now - at) // TICKS_PER_DAY, "step": _step(kind, spare, s, cfg)}
    core = max([bare[k][0] for k in CORE if k in bare], default=0)
    year, last = now // TICKS_PER_YEAR, _int(b.get("last"))
    if b.get("year") != year:
        b["year"], b["bare"] = year, 0
    if last is not None and 0 < now - last < 28 * TICKS_PER_DAY:
        b["bare"] = round((b.get("bare") or 0) + core * (now - last) / TICKS_PER_DAY, 2)
    b["last"] = now
    # (0.112) the days a soldier waits for each piece, and for the whole of it (dress_book)
    import dress_book
    from planner_gear_arms import KINDS as SLOTS
    held, n = _d(g.get("held")), _int(g.get("soldiers"))
    if n is not None and held:
        b["dress"] = dress_book.trim(_d(b.get("dress")))
        dressed = dress_book.note(b["dress"], n, {k: held.get(SLOTS[k][0]) for k in dress_book.KINDS}, now // TICKS_PER_DAY)
    else:
        dressed = {}
    s[BOOK] = state[BOOK] = {"dress": dressed, "kinds": rows, "bare": core, "bare_days": round(b["bare"]),
                             "longest": max([r["days"] for k, r in rows.items() if k not in ("quivers", "flasks")], default=0)}


def say(s: dict, ctx, proposals: list, notes: list) -> None:
    b = _d(_d(getattr(ctx.memory, "ext", None)).get(BOOK))
    rows = _d(_d(s.get(BOOK)).get("kinds"))
    late = [(r["days"], k) for k, r in rows.items() if r["days"] >= SAY_FROM]
    if not late or not on(ctx.cfg):
        return
    now, at = abs_tick(s), _int(b.get("said"))
    if at is not None and 0 <= now - at < SAY_DAYS * TICKS_PER_DAY:
        return
    b["said"] = now
    late.sort(reverse=True)
    notes.append("arms still wanted: " + "; ".join(
        f"{rows[k]['bare']} soldier(s) without a {WORDS[k]} for {d} days ({STEPS[rows[k]['step']]})" if k not in ("boots", "gloves", "pants", "body")
        else f"{rows[k]['bare']} soldier(s) without {WORDS[k]} for {d} days ({STEPS[rows[k]['step']]})" for d, k in late[:3]))


# --- spare arms melted ------------------------------------------------------------------------

def spare_to_melt(g: dict, cfg: dict) -> tuple[dict, dict]:
    """({weapon id: n}, {armour kind: n}): what no place here takes, and what lies over the reserve."""
    bare, weapons, armour = _bare(g), {}, {}
    rows = {k: v for k, v in _d(g.get("spare_weapons")).items() if _int(v) and not any(w in k for w in KEPT)}
    use = {}
    for k, v in rows.items():
        if any(w in k for w in BIG) or k.endswith(TRAINING):
            weapons[k] = v
        else:
            use[k] = v
    if bare.get("weapons", (1, 0))[0] == 0:              # (a place without one may take any of them)
        axes = sum(v for k, v in _d(g.get("spare_weapons")).items() if _int(v) and "AXE_BATTLE" in k)
        over = axes + sum(use.values()) - KEEP_SPARE["weapons"]
        # (7.4: a squad's maces or spears are gathered whole before they are handed over)
        for k in sorted((k for k in use if not (cfg.get("gear_kinds_on") and k.endswith(("_MACE", "_SPEAR")))), key=lambda k: (-use[k], k)):
            n = min(over, use[k])
            if n > 0:
                weapons[k], over = n, over - n
    for kind, keep in KEEP_SPARE.items():
        if kind != "weapons" and kind in bare and bare[kind][0] == 0:
            n = (_int(_d(g.get("spare")).get(kind)) or 0) - keep
            if n > 0:
                armour[kind] = n
    return weapons, armour


def _bars_wanted(s: dict, cfg: dict) -> str:
    """The kind that waits for bars, or ''."""
    g = _gear(s)
    if not g or _sum(g.get("bars")) >= int(cfg.get("orders_melt_bars", 10)):
        return ""
    return next((k for k, (n, spare) in _bare(g).items() if n > spare and k not in ("quivers", "flasks")), "")


def melt_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal, _has_shop, player_rules
    cfg = ctx.cfg
    if not on(cfg) or ctx.memory is None or s.get("civ_alert") is True or not player_rules(s)["make_gear"]:
        return
    kind = _bars_wanted(s, cfg)
    dis = _d(s.get("disposal"))
    if (not kind or not _fuelled(s) or not _has_shop(_d(s.get("buildings")), "MetalsmithsForge") or not dis or "error" in dis
            or dis.get("siege")):
        return
    g, marked = _gear(s), _int(dis.get("marked_melt")) or 0
    why = f"soldiers lack {WORDS[kind]} and the fort has {_sum(g.get('bars'))} bars of weapon-grade metal"
    if marked:
        order = next((p for p in proposals if p.action.get("recipe") == "melt_metal"), None)
        if order is not None:
            order.priority = min(order.priority, 4)
        elif dis.get("melt_order") is None and not any(_d(o).get("recipe") == "melt_metal" and _int(_d(o).get("amount_left"))
                                                       for o in _l(s.get("orders"))):
            proposals.append(Proposal("melt_now", {"type": "work_order", "recipe": "melt_metal", "amount": min(marked, 20)},
                                      f"{why}: melt the {marked} pieces marked for it", 4, True))
        return
    weapons, armour = spare_to_melt(g, cfg)
    if not (weapons or armour):
        return
    a = {"type": "melt_spare", "max": int(cfg.get("orders_melt_max", 5))}
    if weapons:
        a["weapons"] = weapons
    if armour:
        a["armour"] = armour
    from planner_counter_kit import keep_stock
    held = keep_stock(s, ctx)
    if held:
        a["keep_subtypes"] = held
    if player_rules(s).get("keep_enemy_gear"):
        a["keep_enemy_gear"] = True
    n = sum(weapons.values()) + sum(armour.values())
    proposals.append(Proposal("melt_spare", a, f"{why}; {n} spare piece(s) no soldier here takes lie in store: "
                              f"{min(n, a['max'])} of them melted down", 4))


# --- flasks and leather ------------------------------------------------------------------------

def _flasks_short(s: dict) -> int:
    from planner_core import queued
    n, free = _bare(_gear(s)).get("flasks", (0, 0))
    return max(0, n - free - queued(s, {"leather_waterskin", "glass_vial"}) - FLASKS_A_BAR * queued(s, {"metal_flask"}))


def leather_free(s: dict, cfg: dict) -> int:
    """Hides over what the strange moods keep."""
    from planner_mood_kit import kit_want
    n = _int(_d(s.get("stocks")).get("leather"))
    return 0 if n is None else n - kit_want(s, cfg, "leather", int(cfg.get("reserve_leather") or 0))


def leather_wanted(s: dict, cfg: dict) -> int:
    """More leather to ask of a caravan than the fort's ordinary line: a hide a quiver, a hide a waterskin."""
    if not on(cfg):
        return 0
    from planner_clothes import quivers_short
    s = s if isinstance(s.get("orders"), list) else dict(s, orders=[])
    return min(20, quivers_short(s) + _flasks_short(s))


def flask_shop(s: dict, cfg: dict) -> int:
    """Soldiers without a waterskin when that is worth a leatherworks (5 and more), else 0."""
    if not on(cfg) or not (cfg.get("gear_on") and cfg.get("gear_leather_shop")):
        return 0
    n = _bare(_gear(s)).get("flasks", (0, 0))[0]
    return n if n >= 5 else 0


def flask_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal, _has_shop, player_rules
    cfg = ctx.cfg
    if not on(cfg) or not player_rules(s)["make_gear"] or not _has_shop(_d(s.get("buildings")), "MetalsmithsForge"):
        return
    n = _flasks_short(s)
    if any(p.rule == "flasks_order" for p in proposals):
        if cfg.get("gear_flasks_on") is not True:
            return                                      # leather or glass does it
        # (0.111) ...for as many as it makes (25 Dec: one hide to spare, 28 soldiers; every such order kept the metal waiting)
        n -= sum(int(p.action.get("amount") or 0) for p in proposals if p.rule == "flasks_order")
    if n <= 0 or not _fuelled(s) and not _d(_d(s.get("buildings")).get("workshops")).get("MagmaForge"):
        return
    from order_check import _claimed
    from planner_stock_word import left_of
    bars = _d(_gear(s).get("all_bars"))

    def have(m):                                        # (less what the dwarves turned down)
        left = left_of(f"bars:{m}", s)
        return (_int(bars.get(m)) or 0) if left is None else left
    metal, free = max(((m, have(m) - _claimed(f"bars:{m}", s, cfg)) for m in FLASK_METALS),
                      key=lambda t: (t[1] > 0, -FLASK_METALS.index(t[0])))
    if free <= 0:
        return
    amount = min(free, -(-n // FLASKS_A_BAR), 4)
    if cfg.get("gear_flasks_on") is True:               # (0.111) not "nothing to make one of" beside the order that makes them
        notes[:] = [x for x in notes if "without a waterskin or flask: no leather and leather works" not in x]
    proposals.append(Proposal("flask_metal", {"type": "work_order", "recipe": "metal_flask", "amount": amount, "material": f"INORGANIC:{metal}"},
                              f"{n} soldier(s) without a waterskin or flask and no leather to spare: {amount} bar(s) of "
                              f"{metal.lower()} make {FLASKS_A_BAR} flasks each", 5, True))
