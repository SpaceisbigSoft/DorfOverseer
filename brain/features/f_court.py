"""(0.110 6.5) A royal court: the rooms of the monarch, the duke, the count and the baron brought to the worth
their office asks, one room after the other, with the finest statues the fort can make (lua/ai-feat-court.lua).

Fort A's queen, y252 to y256: 24 stone statues, one to a room in turn, and four rooms worth 18 to 1,272 of the
10,000 asked. A statue is worth 25 times its metal (rock 1, silver 10, gold 30) times the maker's skill (to 12).

  one room       the one nearest its worth first, and that one until it is there (or nothing moved it for
                 `court_room_days`): one worthy room pleases, four poor ones don't.
  the finest     a statue of `court_fine` or more is built there by itself, in a full room in place of the poorest.
  the metal      a precious metal's bars over what the fort keeps become statues, not trinkets, while a room is
                 short; with none, the caravans are asked for gold and silver (planner_trade_wide).

The smoothing and engraving stay planner_nobles'; its stone statues too, as long as there is no metal for better.
ext: {"no": [zone, best, tick], "zone", "worth", "at", "rest": {zone: tick}, "want": bars}
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _has_shop, abs_tick, queued
from util import int_or_none as _int

CONFIG = {
    "court_on": True,
    "court_polish_on": True,        # (0.111) a few tiles nobody came to polish don't hold back the rest of the room
    "court_need": 1000,             # a titled noble's room that asks for so much is the court's
    "court_fine": 200,              # a free statue worth this is put in by itself
    "court_statues_max": 10,        # statues in one room
    "court_room_days": 112,         # a room no richer for so long gives way to the next (for as long)
    "court_bars": 9,                # precious bars asked of a caravan while a room is short
    "court_no_days": 28,            # a room that would not take the best statue is left alone until there is a better one
    "court_place_cooldown_ticks": 1200,
    "court_statue_cooldown_ticks": 7 * TICKS_PER_DAY,
}
# the dearest first; none of them makes arms
METALS = ("PLATINUM", "ALUMINUM", "GOLD", "ROSE_GOLD", "ELECTRUM", "SILVER", "STERLING_SILVER")
BARS = 3                            # a statue takes


def opt(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def rooms(s: dict, cfg: dict, memory) -> list:
    """The court's rooms still short of their worth (planner_nobles' rows), the nearest to it first."""
    from planner_nobles import noble_room_plan
    if not _l(_d(s.get("noble_demands")).get("nobles")) or "noble_demands" in _d(s.get("_errors")):
        return []
    out = [e for e in noble_room_plan(s, cfg, memory)
           if e.get("title") and e["given"] and e["status"] == "under" and e["need"] >= opt(cfg, "court_need")]
    return sorted(out, key=lambda e: -(e["value"] or 0) / e["need"])


def bars(s: dict) -> dict:
    gear = _d(_d(s.get("military")).get("gear"))
    return {k: v for k, v in _d(gear.get("all_bars")).items() if _int(v) is not None}


def metal(s: dict, cfg: dict):
    """(metal, statues it makes) over what the fort keeps (precious_crafts_bars), or None."""
    b, keep = bars(s), int(_d(cfg).get("precious_crafts_bars") or 0)
    return next(((m, (b[m] - keep) // BARS) for m in METALS if b.get(m, 0) - keep >= BARS), None)


def forge(s: dict) -> bool:
    fuel = _d(s.get("supplies")).get("fuel")
    b = _d(s.get("buildings"))
    return _has_shop(b, "MetalsmithsForge") and ((_int(fuel) or 0) >= 3 or bool(_d(b.get("workshops")).get("MagmaForge")))


def note(s: dict, memory, cfg: dict) -> None:
    """The room in hand: kept until it is worthy, lost or stands still too long."""
    e, now = memory.ext["court"], abs_tick(s)
    if "noble_demands" in _d(s.get("_errors")) or not isinstance(s.get("noble_demands"), dict):
        return
    left = rooms(s, cfg, memory)
    span = opt(cfg, "court_room_days") * TICKS_PER_DAY
    rest = e["rest"] = {z: t for z, t in _d(e.get("rest")).items() if _int(t) is not None and 0 <= now - t < span}
    mine = next((r for r in left if r["zone_id"] == e.get("zone")), None)
    if mine:
        if (mine["value"] or 0) > (_int(e.get("worth")) or 0):
            e["worth"], e["at"] = mine["value"], now
        if now - (_int(e.get("at")) or now) < span:
            e["want"] = _want(s, cfg)
            return
        rest[str(e["zone"])] = now
    r = next((r for r in left if str(r["zone_id"]) not in rest), None)
    if r is None:
        for k in ("zone", "worth", "at", "want"):
            e.pop(k, None)
        return
    e.update(zone=r["zone_id"], worth=r["value"] or 0, at=now, want=_want(s, cfg))


def _want(s: dict, cfg: dict) -> int:
    """Precious bars to buy: none while there is metal to work or no forge."""
    gear = _d(_d(s.get("military")).get("gear"))
    if "error" in gear or not isinstance(gear.get("all_bars"), dict):
        return 0                                        # not counted
    return 0 if metal(s, cfg) or not forge(s) else int(opt(cfg, "court_bars"))


def wants(cfg: dict, memory) -> list:
    """What a caravan is asked for (planner_trade_wide): gold, then silver, for the court."""
    n = _int(_d(_d(getattr(memory, "ext", None)).get("court")).get("want")) or 0
    if not _d(cfg).get("court_on") or n <= 0:
        return []
    return [{"key": "BAR:GOLD", "count": n}, {"key": "BAR:SILVER", "count": n}]


def _read(s: dict) -> bool:
    return "court" not in _d(s.get("_errors")) and _int(_d(s.get("court")).get("best")) is not None


def _refused(e: dict, s: dict, cfg: dict) -> bool:
    """The room turned down a statue as good as the best there is now."""
    no = _l(e.get("no"))
    return len(no) == 3 and no[0] == e.get("zone") and _int(_d(s.get("court")).get("best")) is not None \
        and s["court"]["best"] <= no[1] and 0 <= abs_tick(s) - no[2] < opt(cfg, "court_no_days") * TICKS_PER_DAY


def record(action, reply, memory, now) -> None:
    a, r, e = _d(action), _d(reply), memory.ext["court"]
    if a.get("type") == "court_place" and not a.get("dry_run") and r.get("ok") is False and not r.get("waiting"):
        e["no"] = [a.get("zone_id"), _int(a.get("best")) or 0, now]


def court_rule(s, ctx, proposals, notes) -> None:
    from planner_traffic import _danger_near
    cfg, e = ctx.cfg, _d(ctx.memory.ext.get("court"))
    if e.get("zone") is None or s.get("civ_alert") or _danger_near(s) or not _read(s):
        return
    r = next((r for r in rooms(s, cfg, ctx.memory) if r["zone_id"] == e["zone"]), None)
    if r is None:
        return
    row = next((x for n in _l(_d(s.get("noble_demands")).get("nobles")) for x in _l(_d(n).get("rooms"))
                if _d(x).get("zone_id") == e["zone"]), {})
    who = f"{r['name'] or 'a noble'}'s {r['kind']} is worth {r['value'] or 0} of the {r['need']} asked"
    x = _d(s.get("court"))
    if (_int(x.get("best")) or 0) >= opt(cfg, "court_fine") and not _refused(e, s, cfg):
        if not _int(row.get("statues_pending")):
            proposals.append(Proposal("court_place", {"type": "court_place", "zone_id": e["zone"], "most": int(opt(cfg, "court_statues_max")),
                                                       "best": x["best"]},
                                      f"{who}: the finest free statue (worth {x['best']}) goes in", 5))
        if (_int(x.get("fine")) or 0) > 1:
            return
    m = metal(s, cfg)
    if m and forge(s) and isinstance(s.get("orders"), list) and queued(s, {"metal_statue"}) == 0:
        proposals.append(Proposal("court_statue", {"type": "work_order", "recipe": "metal_statue", "amount": min(3, m[1]),
                                                   "material": f"INORGANIC:{m[0]}"},
                                  f"{who}: {min(3, m[1])} of {m[0].lower().replace('_', ' ')} made for it", 5, True))


def court_filter(s, ctx, proposals, notes) -> None:
    """While the court has metal or a fine statue for a room, no stone one goes in there and no trinket takes the bars."""
    e = _d(ctx.memory.ext.get("court"))
    if e.get("zone") is None or not _read(s):
        return
    fine = (_int(_d(s.get("court")).get("best")) or 0) >= opt(ctx.cfg, "court_fine") and not _refused(e, s, ctx.cfg)
    m = forge(s) and metal(s, ctx.cfg)

    def drop(p) -> bool:
        a = p.action
        if p.rule == "noble_value":
            return bool(fine or m) and (a.get("recipe") == "stone_statue" or
                                        a.get("what") == "statue" and a.get("zone_id") == e["zone"])
        return bool(m) and p.rule in ("crafts", "idle") and a.get("recipe") == "metal_crafts" \
            and str(a.get("material")).split(":")[-1] in METALS
    proposals[:] = [p for p in proposals if not drop(p)]


FEATURE = {
    "name": "court",
    "config": CONFIG,
    "rules": [("late", court_rule), ("filter", court_filter)],
    "classes": {"court_place": "expansion", "court_statue": "expansion"},
    "sections": {"court": {}},
    "words": {"court_place": "a fine statue for the court"},
    "themes": {"court_place": "rooms worthy of the nobles", "court_statue": "rooms worthy of the nobles"},
    "note_cycle": note,
    "record": record,
}
