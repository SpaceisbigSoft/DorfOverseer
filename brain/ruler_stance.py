"""Three stances with weight (0.110, package 7.4): build, craft, arm. Each has orders of its own, small ones, one after
another, and the bench such an order lies on is manned first (lua/ai-feat-ruler-stance.lua).

    names(cfg)                      the stances on offer: three, or 0.109's five with the switch off
    of(name, cfg)                   an older choice under its new name (comfort is building, growing is crafts for the store)
    steps(s, memory, name, cfg, proposals, now)   its own order, or the word to the bench; [] when one is under way
    sent(action, reply, memory, now)              an answered step: the order is counted as his
    look(s, memory, now)            orders the game said are filled: the season's count. Gone without its word: told as not known
    counts(memory)                  {season number: {stance: orders finished}}

Why: 56 reports of 24 Dec (rep4/stances): a stance could only repeat steps the fort's rules had waiting, so build had
nothing, and arm, comfort and grow only what the fort sends later anyway; craft was held 19 times in 200 days for
orders that lay at a bench nobody came to.
A stance never takes what the fort needs: no order while the fort itself has or plans one of its kind, stone and logs
kept back, metal only where every soldier is known to be clad, at most OPEN at a time, only in the ruler's own action
slot. One that lies a month is taken back before the next is given. The bench's place is lent for days and asked for
again while his season is calm: with the ruler off, or in danger, it ends by itself.
"""

from __future__ import annotations

from digest import _d, _l
from ruler_place import side

__all__ = ["CONFIG", "NAMES", "names", "of", "steps", "sent", "look", "counts"]

DAY = 1200
SEASON = 84 * DAY
CONFIG = {
    "ruler_stances_on": True,       # 7.4, the master: off, 0.109's five stances, which only repeat the fort's own steps
    "ruler_stance_gap_days": 5,     # between two of his own orders
    "ruler_stance_open": 2,         # so many of them under way at most
    "ruler_stance_poor_on": True,   # (0.118) orders for a fort short of stone or iron: wooden pieces, copper bolts, mechanisms
}
NAMES = ("build", "craft", "arm")
FIVE = ("build", "arm", "craft", "comfort", "grow")
WAS = {"comfort": "build", "grow": "craft"}
STONE_KEPT, WOOD_KEPT = 15, 40      # usable stones and logs his orders leave lying
WAITS_DAYS = 28                     # an order lying longer than this is taken back
OFFERED = 2                         # ways a plan is shown, best first
BACK_DAYS = 5                       # ...asked again so much later when the game would not
BENCH_DAYS = 3                      # the bench's lease is asked for again (lua LEASE_DAYS: 8)
FAILED_DAYS, NEVER_DAYS = 3, 28     # after an error, and after a plain no


def _told(v) -> bool:
    return type(v) in (int, float) and v == v and abs(v) < 1e12


def _snum(v):
    return v if _told(v) else 0


def on(cfg) -> bool:
    return _d(cfg).get("ruler_stances_on") is True


def names(cfg) -> tuple:
    return NAMES if on(cfg) else FIVE


def of(name, cfg):
    return WAS.get(name, name) if on(cfg) else name


# --- what each stance makes -----------------------------------------------------------------

def _shops(s, *kinds) -> bool:
    from planner_core import _has_shop
    return all(_has_shop(_d(s.get("buildings")), k) for k in kinds)


def _stone(s, n) -> bool:
    use, stock = _d(s.get("stone_use")).get("usable"), _snum(_d(s.get("stocks")).get("boulders"))
    return (use if type(use) is int else stock) >= STONE_KEPT + n


PIECES = (("cabinet", "cabinets"), ("chest", "chests"), ("door", "doors"), ("table", "tables"), ("chair", "chairs"))


def _on2(cfg) -> bool:
    return _d(cfg).get("ruler_stance_poor_on") is True


def _build(s, people, cfg=CONFIG) -> list:
    sup, stock, out = _d(s.get("supplies")), _d(s.get("stocks")), []
    if not _shops(s, "Masons") or not _stone(s, 4):
        # (0.118: 3 of 26 grown reports had no stone to spare and 127 to 275 logs: a season of building asked nothing)
        if not _on2(cfg) or not _shops(s, "Carpenters") or _snum(stock.get("wood")) < WOOD_KEPT + 60:
            return []
        return [(f"wooden_{one}", 2, "spare pieces for the next rooms, of wood while stone is short") for one, have in PIECES
                if type(sup.get(have)) is int and sup[have] < 3]
    import customs
    if _told(sup.get("statues")) and sup["statues"] < 6 and customs.TABOO != customs.TABOO_STATUES:
        out.append(("stone_statue", 2, "statues for the halls"))
    blocks = stock.get("blocks_free", stock.get("blocks"))
    if _told(blocks) and blocks < 4 * people:
        out.append(("stone_blocks", 4, "blocks for walls and floors"))
    # (spare pieces for the next rooms: they wait in no store longer than the fort digs them)
    for one, have in PIECES:
        if type(sup.get(have)) is int and sup[have] < 3:
            out.append((f"stone_{one}", 2, "spare pieces for the next rooms"))
    return out


JEWELS = ("stone_amulet", "stone_ring", "stone_bracelet", "stone_earring")


def _craft(s, people, cfg=CONFIG) -> list:
    stock, out = _d(s.get("stocks")), []
    if not _shops(s, "Craftsdwarfs"):
        return []
    if _stone(s, 3):
        out += [(r, 3, "jewellery for the dwarves to wear and to sell") for r in JEWELS] + [("stone_mugs", 3, "mugs for the tables")]
    if _snum(stock.get("wood")) >= WOOD_KEPT + 60:
        out.append(("wood_crafts", 3, "trinkets of wood"))
    if _snum(_d(s.get("needs")).get("bones")) >= 30:
        out.append(("bone_crafts", 3, "trinkets of bone"))
    if _snum(stock.get("cut_gems")) >= 5 and _shops(s, "Jewelers"):
        out.append(("encrust_goods", 2, "gems set into the crafts"))
    return out


SUIT = ("metal_helm", "metal_shield", "metal_gauntlets", "metal_high_boots", "metal_mail_shirt")
FUEL_KEPT = 12


def _arm(s, people, cfg=CONFIG) -> list:
    from planner_core import GEAR_METALS, is_ranged
    m = _d(s.get("military"))
    g, stock, sup, out = _d(m.get("gear")), _d(s.get("stocks")), _d(s.get("supplies")), []
    archers = sum(int(_snum(q.get("members"))) for q in _l(m.get("squads")) if isinstance(q, dict) and is_ranged(q))
    kit = [_d(_d(g.get("kit")).get(k)) for k in ("body", "helms")]         # (what is not told is no soldier clad)
    clad = g.get("weapon_gaps") == 0 and _told(g["weapon_gaps"]) and all(
        _told(k.get("given")) and _told(k.get("entries")) and k["given"] >= k["entries"] for k in kit)
    bars = _d(g.get("bars"))
    metal = next((x for x in GEAR_METALS if _snum(bars.get(x)) >= 10), None)
    fuel = _snum(sup.get("fuel"))
    if metal and clad and _snum(g.get("forges")) and fuel >= FUEL_KEPT:
        out += [(r, 2, "spare armour for the next recruits", f"INORGANIC:{metal}") for r in SUIT]
    if archers and _told(g.get("bolts")) and g["bolts"] < 60 * archers:
        if _snum(_d(s.get("needs")).get("bones")) >= 30 and _shops(s, "Craftsdwarfs"):
            out.append(("bone_bolts", 3, "bolts for the crossbows"))
        if _snum(stock.get("wood")) >= WOOD_KEPT + 20 and _shops(s, "Bowyers"):
            out.append(("wooden_bolts", 3, "bolts for the crossbows"))
    ores = _d(_d(s.get("industry")).get("ore_stock_by"))
    best = max((k for k, v in ores.items() if "IRON" in _l(_d(v).get("metals")) and _snum(_d(v).get("n")) >= 8),
               key=lambda k: _snum(ores[k]["n"]), default=None)
    if best and fuel >= FUEL_KEPT + 4 and _snum(_d(_d(s.get("buildings")).get("furnaces")).get("Smelter")):
        out.append(("smelt_ore", 4, "iron for the armoury", f"INORGANIC:{best}"))
    if _on2(cfg):
        out += _arm_poor(s, g, bars, ores, archers, fuel, clad)
    if _snum(stock.get("leather_free", stock.get("leather"))) >= 8 and _shops(s, "Leatherworks"):
        out += [("leather_quiver", 2, "quivers"), ("leather_waterskin", 2, "flasks for the march")]
    return out


def _arm_poor(s, g, bars, ores, archers, fuel, clad) -> list:
    """(0.118) Where the iron goes to the soldiers and the fort's own bolts are on order, a season of arms asked nothing in 12 of
    26 grown reports. There lie: copper ore nobody smelts (54 to 86), and one or two free mechanisms for traps and levers."""
    out, stock = [], _d(s.get("stocks"))
    low = archers and _told(g.get("bolts")) and g["bolts"] < 60 * archers
    copper = bars.get("COPPER", 0)                                  # (the bridge lists only the metals there are)
    if low and _told(copper) and fuel >= FUEL_KEPT and "bars" in g:
        if clad and copper >= 4 and _snum(g.get("forges")):         # (bars are the soldiers' own arms first)
            out.append(("metal_bolts", 2, "copper bolts for the crossbows", "INORGANIC:COPPER"))
        ore = max((k for k, v in ores.items() if "COPPER" in _l(_d(v).get("metals")) and _snum(_d(v).get("n")) >= 12),
                  key=lambda k: _snum(ores[k]["n"]), default=None)
        if ore and copper < 10 and fuel >= FUEL_KEPT + 4 and _snum(_d(_d(s.get("buildings")).get("furnaces")).get("Smelter")):
            out.append(("smelt_ore", 4, "copper for bolts", f"INORGANIC:{ore}"))
    free = stock.get("mechanisms_free")
    if _told(free) and free < 6 and _stone(s, 3) and _shops(s, "Mechanics"):
        out.append(("mechanisms", 3, "mechanisms for traps and levers"))
    return out


def _queued(s, row) -> bool:
    """Has the fort one of these open? Ore of another kind is another order; one whose ore is not told counts."""
    from planner_core import queued
    if row[0] != "smelt_ore" or len(row) < 4:
        return bool(queued(s, {row[0]}))
    return any(isinstance(o, dict) and o.get("recipe") == row[0] and o.get("material") in (None, row[3]) for o in _l(s.get("orders")))


MAKERS = {"build": _build, "craft": _craft, "arm": _arm}
BENCH = {"build": "mason", "craft": "craftsdwarf", "arm": "smith"}


# --- the orders ----------------------------------------------------------------------------

def _work(memory) -> dict:
    own = side(memory)
    w = own.get("stance")
    if not isinstance(w, dict):
        w = own["stance"] = {}
    return w


def _ids(s) -> set | None:
    """The manager's orders now, None when they were not read."""
    rows = _d(s).get("orders")
    if not isinstance(rows, list) or "orders" in _d(_d(s).get("_errors")):
        return None
    return {o.get("id") for o in rows if isinstance(o, dict)}


# the game's own words for a piece, where the recipe's last word is not among them
WORDS = {"stone_chest": ("chest", "coffer", "box"), "stone_chair": ("chair", "throne"), "leather_waterskin": ("waterskin", "flask"),
         "wooden_chest": ("chest", "coffer", "box"), "wooden_chair": ("chair", "throne"),
         "metal_mail_shirt": ("mail",), "smelt_ore": ("smelt", "ore"), "encrust_goods": ("encrust",)}


def _filled(s, o, used: set) -> bool | None:
    """Did the game say this order was filled ("Make stone ring (3) has been completed.")? None: no word of it can be had."""
    rows = _d(s.get("ruler_stance")).get("filled")
    if not isinstance(rows, (list, dict)) or "ruler_stance" in _d(s.get("_errors")):
        return None
    words = WORDS.get(o["recipe"]) or (o["recipe"].rpartition("_")[2].rstrip("s"),)
    for r in _l(rows):
        if (isinstance(r, dict) and r.get("id") not in used and r.get("n") == o.get("n") and _told(r.get("at")) and r["at"] >= o["at"] - DAY
                and any(w in str(r.get("what")).lower() for w in words)):
            used.add(r.get("id"))
            return True
    return False


def _count(w: dict, book: str, o: dict, now) -> int:
    done = w.setdefault(book, {})
    season = done.setdefault(str(now // SEASON), {})
    season[o["stance"]] = season.get(o["stance"], 0) + 1
    for k in sorted(done, key=int)[:-8]:
        done.pop(k)
    return season[o["stance"]]


def _event(o, now, **more) -> dict:
    return {"event": "stance_order", "stance": o["stance"], "recipe": o["recipe"], "amount": o["n"], "days": (now - o["at"]) // DAY, **more}


def look(s, memory, now) -> list[dict]:
    """His orders the manager has struck off, unless we took them back ourselves (sent): made when the game said so, else
    not known (one whose jobs were dropped, or that you took off, leaves the list too)."""
    w, ids, out = _d(side(memory).get("stance")), _ids(s), []
    if not w.get("open") or ids is None:
        return out
    left, used = [], set(_l(w.get("used")))
    for o in _l(w.get("open")):
        if o["id"] in ids:
            left.append(dict(o, seen=True))
        elif not o.get("seen") and now - o["at"] < 3 * DAY:
            left.append(o)                       # (the report may be older than the order)
        elif o.get("seen") or _filled(s, o, set(used)):        # (small ones are made between two reports)
            made = _filled(s, o, used)
            out.append(_event(o, now, **({"season": _count(w, "done", o, now)} if made
                                         else {"unsure": "the game did not say it was filled" if made is False else "no word of it",
                                               "season": _count(w, "unsure", o, now)})))
        else:
            out.append(_event(o, now, unsure="never seen on the manager's list", season=_count(w, "unsure", o, now)))
    w["open"], w["used"] = left, sorted(x for x in used if type(x) is int)[-12:]
    return out


def counts(memory) -> dict:
    return _d(_d(side(memory).get("stance")).get("done"))


def _bench_step(w, now):
    """The bridge told which orders to have manned first; again when the set has changed, and every BENCH_DAYS."""
    ids = sorted(o["id"] for o in _l(w.get("open")))
    at, rest = w.get("bench_at"), w.get("bench_rest")
    if type(rest) is int and now < rest <= now + NEVER_DAYS * DAY:
        return None                       # (it failed, or this bridge has no such step: the orders go on without it)
    if ids == _l(w.get("bench")) and (not ids or type(at) is int and 0 <= now - at < BENCH_DAYS * DAY):
        return None
    from ruler_push import _proposal
    return _proposal({"type": "stance_bench", "orders": ids}, "the season's own orders: their benches manned first" if ids
                     else "the season's own orders are done: their benches as any other")


def _back_step(w, now):
    """One that lies a month at a bench nobody comes to is taken back: the count of those open never grows past it."""
    o = next((o for o in _l(w.get("open")) if now - o["at"] >= WAITS_DAYS * DAY
              and not (type(o.get("back")) is int and 0 <= now - o["back"] < BACK_DAYS * DAY)), None)
    if o is None:
        return None
    from ruler_push import _proposal
    return _proposal({"type": "cancel_work_order", "order_id": o["id"], "stance": o["stance"]},
                     f"the season's order of {o['recipe'].replace('_', ' ')} lies {(now - o['at']) // DAY} days unmade: taken back")


def steps(s, memory, name, cfg, proposals, now) -> list:
    if not on(cfg) or not isinstance(memory.ext, dict):
        return []
    w = _d(side(memory).get("stance"))
    first = (_back_step(w, now) or _bench_step(w, now)) if w else None
    if first is not None:
        return [first]
    maker, people = MAKERS.get(of(name, cfg)), int(_snum(_d(s.get("dwarves")).get("total")))
    errors = _d(s.get("_errors"))
    if maker is None or people < 1 or _ids(s) is None or any(k in errors for k in ("stocks", "supplies", "buildings", "military")):
        return []
    gap, most = _d(cfg).get("ruler_stance_gap_days"), _d(cfg).get("ruler_stance_open")
    gap = (gap if type(gap) in (int, float) and gap >= 0 else CONFIG["ruler_stance_gap_days"]) * DAY
    if len(_l(w.get("open"))) >= (most if type(most) is int else CONFIG["ruler_stance_open"]) or (type(w.get("at")) is int and 0 <= now - w["at"] < gap):
        return []
    from planner_core import queued
    from ruler_push import _proposal
    planned = {_d(getattr(p, "action", None)).get("recipe") for p in _l(proposals)}
    ores = {_d(p.action).get("material") for p in _l(proposals) if _d(getattr(p, "action", None)).get("recipe") == "smelt_ore"}
    if None not in ores and _on2(cfg):
        planned.discard("smelt_ore")                                              # (told by their ore, below)
    if "encrust_furniture" in planned or queued(s, {"encrust_furniture"}):       # (Craft's own: what it leaves is the moods')
        planned.add("encrust_goods")
    lying = {o["recipe"] for o in _l(w.get("open"))}
    rows = [r for r in maker(s, people, cfg) if r[0] not in planned and r[0] not in lying
            and not (_queued(s, r) if _on2(cfg) else queued(s, {r[0]})) and not (r[0] == "smelt_ore" and r[3] in ores)]
    if not rows:
        return []
    last, out = _l(w.get("last")), []
    rows.sort(key=lambda x: last.index(x[0]) if x[0] in last else -1)            # (the one longest ago)
    # one goes; the next stand behind it, for the fort's own checks may hold the first for good (logs kept for a mood)
    for r in rows[:OFFERED]:
        act = {"type": "work_order", "recipe": r[0], "amount": r[1], "stance": of(name, cfg)}
        if len(r) > 3:
            act["material"] = r[3]
        out.append(_proposal(act, f"the ruler's season ({of(name, cfg)}): {r[2]}"))
    return out


def sent(action, reply, memory, now) -> bool:
    a, r = _d(action), _d(reply)
    if a.get("type") == "cancel_work_order" and not a.get("dry_run"):       # (taken off is not done)
        w = _d(side(memory).get("stance"))
        o = next((o for o in _l(w.get("open")) if o["id"] == a.get("order_id")), None)
        if o is not None and r.get("ok") is True:
            w["open"] = [x for x in w["open"] if x is not o]
            # (gem setting: DF never ends such an order, planner_order_life takes it off when the gems are set)
            life = _d(_d(_d(_d(memory.ext).get("order_life")).get("open")).get(str(o["id"])))
            if o["recipe"] == "encrust_goods" and _snum(life.get("set")) >= _snum(o.get("n")) > 0:
                _count(w, "done", o, now)
        elif o is not None:
            o["back"] = now
        return False
    if a.get("ruler") is not True or a.get("dry_run"):
        return False
    if a.get("type") == "stance_bench":
        w = _work(memory)
        if r.get("ok") is True:
            w["bench"], w["bench_at"] = list(_l(a.get("orders"))), now
            w.pop("bench_rest", None)
        else:
            w["bench_rest"] = now + (NEVER_DAYS if r.get("rejected") else FAILED_DAYS) * DAY
        return True
    if a.get("type") != "work_order" or not a.get("stance"):
        return False
    w = _work(memory)
    w["last"] = [x for x in _l(w.get("last")) if x != a["recipe"]][-11:] + [a["recipe"]]
    w["at"] = now
    if r.get("ok") is True and type(r.get("order_id")) is int:
        w["open"] = [*_l(w.get("open")), {"id": r["order_id"], "recipe": a["recipe"], "n": a.get("amount"), "at": now, "stance": a["stance"]}][-6:]
    return True
