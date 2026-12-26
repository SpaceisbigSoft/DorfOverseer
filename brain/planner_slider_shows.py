"""Sliders that showed little or nothing in a grown fort (0.110, 7.2): Craft, Piety, Justice; Outsiders and Noble deference at +.

Replayed over 38 reports, Craft at +100 changed no action in any of them, Piety and Justice only which great hall
comes next; Outsiders and Noble deference withheld much at -100 and added nothing at +100. Each meaning stays what the window says; each now has something it adds and something it withholds, in a
fort that is fed, calm and past its first dwarves (`saga_sliders_citizens`):

  Craft    "quantity over quality" - "fine work"     statues kept ready for the halls: none - 1 - 4
  Piety    "ignores religion" - "devout: temples"    a temple is dressed with statues until it is worth
                                                     nothing - 400 - 1,600 (DF's own first tier is 2,000)
  Justice  "lenient" - "harsh"                       a cell has a bed and a chair - a bed - its chain alone
  Outsiders "a bigger tavern"                       + the poorest tavern is dressed: from +50 up to 800, +100 1,600
  Deference "indulge them: every room"              + a noble's room is made worth more than the office asks:
                                                      half as much again from +50, twice at +100

One small thing at a time, days apart; nothing is ever taken away. Off (`saga_sliders_on`): as before.
ext["saga"]["cells"]: {zone id of a cell: what was put into it}; ["dressed"]: {zone id of a hall: statues put in}.
(0.111) What more the upper ends of five sliders do: planner_slider_deeds.py (`saga_deeds_on`).
(0.118) The ends that were silent: planner_slider_ends.py (`saga_ends_on`).
"""

from __future__ import annotations

from digest import _d, _l
import planner_slider_deeds as DEEDS
import planner_slider_ends as ENDS
from planner_core import Proposal, abs_tick, food_per_dwarf, queued, stone_short, young_fort, zone_full_days
from util import int_or_none as _int

RULES = ("saga_statues", "saga_shrine", "saga_tavern", "saga_court", "saga_cell", *DEEDS.RULES, *ENDS.RULES)
CONFIG = {**DEEDS.CONFIG, **ENDS.CONFIG, "saga_sliders_on": True, "saga_sliders_citizens": 40, "saga_shrine_value": 400,
          "saga_hall_statues": 6,          # put into one hall by these rules: they stand in the way too
          "saga_statues_cooldown_ticks": 14 * 1200, "saga_shrine_cooldown_ticks": 7 * 1200, "saga_cell_cooldown_ticks": 7 * 1200,
          "saga_tavern_cooldown_ticks": 7 * 1200, "saga_court_cooldown_ticks": 7 * 1200}


def _n(v) -> int:
    return _int(v) or 0


def statues_ready(craft: float) -> int:
    """Craft: how many statues stand ready for the halls."""
    return 0 if craft <= -50 else 1 if craft < 50 else 4 if craft >= 100 else 2


def temple_worth(piety: float, base: int = 400) -> int:
    """Piety: what a temple is dressed up to; 0: it isn't."""
    return 0 if piety <= -50 else int(min(4.0, 2 ** (piety / 50)) * base)


def cell_wants(justice: float) -> tuple:
    """Justice: what a cell has beside its chain."""
    return () if justice >= 50 else ("bed", "chair") if justice <= -50 else ("bed",)


def no_temples(s: dict) -> bool:
    """A fort that ignores religion: no hall of the gods is dressed (asked by f_showhalls too)."""
    from planner_core import PLANNER_CONFIG
    piety = _d(_d(s.get("settings")).get("traits")).get("piety", 0)
    return PLANNER_CONFIG.get("saga_sliders_on") is True and isinstance(piety, (int, float)) and temple_worth(piety) == 0


def calm(s: dict, ctx) -> bool:
    cfg, bad = ctx.cfg, set(_d(s.get("_errors")))
    if bad & {"dwarves", "stocks", "supplies", "orders", "others_on_map"} or s.get("civ_alert") is True or young_fort(s, cfg):
        return False
    if ctx.citizens < cfg["saga_sliders_citizens"] or _d(getattr(ctx.memory, "crisis", None)).get("since"):
        return False
    if not isinstance(s.get("others_on_map"), dict) or s["others_on_map"].get("threats_that_can_reach_dwarves"):
        return False
    return (_n(_d(s.get("stocks")).get("drink")) >= ctx.citizens * cfg["good_times_drink_per_dwarf"]
            and food_per_dwarf(s) >= cfg["good_times_food_per_dwarf"])


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg = ctx.cfg
    if cfg.get("saga_sliders_on") is not True or not calm(s, ctx):
        return
    t, sup, now = ctx.traits, _d(s.get("supplies")), abs_tick(s)
    craft, piety, justice, guests, court = (t.get(k, 0) or 0 for k in ("craftsmanship", "piety", "justice", "outsiders", "deference"))

    def place(rule_, zone, what, why):
        cell = {rule_[5:]: True}                     # "cell" or "shrine": for record() and the effects; the bridge doesn't read it
        proposals.append(Proposal(rule_, {"type": "place_in_zone", "zone_id": zone, "what": what, **cell}, why, 7))

    want = statues_ready(craft)
    want += DEEDS.more_statues(s, t, cfg)                # (0.111) for a slider that asks for one, whatever Craft says
    want += ENDS.temple_statues(s, t, cfg, temple_worth(piety, cfg["saga_shrine_value"]))      # (0.118)
    stone = DEEDS.finest(s, t, cfg)
    have = _int(sup.get("statues"))
    if want and have is not None and have < want and not queued(s, {"stone_statue", "metal_statue"}) and not stone_short(s, 20):
        proposals.append(Proposal("saga_statues", {"type": "work_order", "recipe": "stone_statue", "amount": min(2, want - have),
                                                   **({"material": stone} if stone else {})},
                                  f"Craft {int(craft):+d}: {have} statue(s) ready for the halls, {want} kept", 7, True))
    spare, mine = _n(have) - DEEDS.on_the_way(s, ctx.memory, now, cfg), _d(_d(getattr(ctx.memory, "ext", None)).get("saga"))

    def due(rule_):
        """Not in its days of rest: one that waits doesn't hold the only free statue from the next."""
        t = _int(_d(getattr(ctx.memory, "last_fired", None)).get(rule_))
        return t is None or not 0 <= now - t < cfg[f"{rule_}_cooldown_ticks"]

    def dress(rule_, kind, word, top, why):
        """A free statue into the poorest hall of this kind worth less than `top`."""
        poor = [e for e in _l(_d(s.get("locations")).get("list")) if isinstance(e, dict) and e.get("type") == kind and _l(e.get("zones"))
                and not e.get("inactive") and _int(e.get("value")) is not None and e["value"] < top
                and zone_full_days(ctx.memory, _l(e["zones"])[0], now) is None
                and _n(_d(mine.get("dressed")).get(str(_l(e["zones"])[0]))) < cfg["saga_hall_statues"]]
        if not poor or "locations" in _d(s.get("_errors")):
            return 0
        e = min(poor, key=lambda e: e["value"])
        place(rule_, e["zones"][0], "statue", f"{why}: a {word} worth {e['value']} of the {top} it should be: a statue in it")
        return 1
    top = temple_worth(piety, cfg["saga_shrine_value"])

    def shrine():
        return dress("saga_shrine", "TEMPLE", "temple", top, f"Piety {int(piety):+d}") if top and spare > 0 and due("saga_shrine") else 0
    last = DEEDS.deeds_on(cfg) and piety < 50 <= max(guests, court)    # (0.111) a slider moved goes before one left at 0
    if not last:
        spare -= shrine()
    if guests >= 50 and spare > 0 and due("saga_tavern"):
        spare -= dress("saga_tavern", "INN_TAVERN", "tavern", temple_worth(guests, cfg["saga_shrine_value"]), f"Outsiders {int(guests):+d}")
    if court >= 50 and spare > 0 and due("saga_court") and "noble_demands" not in _d(s.get("_errors")):
        times = 1.5 if court < 100 else 2
        rooms = [r for n in _l(_d(s.get("noble_demands")).get("nobles")) for r in _l(_d(n).get("rooms")) if isinstance(r, dict)
                 and _int(r.get("zone_id")) is not None and _n(r.get("need")) > 0 and _n(r.get("need")) <= _n(r.get("value")) < times * r["need"]
                 and not _n(r.get("statues_pending")) and _n(r.get("statues")) < cfg["noble_room_statues_max"]
                 and zone_full_days(ctx.memory, r["zone_id"], now) is None]
        if rooms:
            r = min(rooms, key=lambda r: r["value"] / r["need"])
            spare -= 1
            place("saga_court", r["zone_id"], "statue", f"Noble deference {int(court):+d}: a noble's {r.get('kind')} worth {r['value']}, "
                  f"up to {int(times * r['need'])} though the office asks {r['need']}: a statue in it")
    if last:
        spare -= shrine()
    DEEDS.rule(s, ctx, proposals, dress, place, due, spare, mine)
    ENDS.adds(s, ctx, proposals)
    things = cell_wants(justice)
    if things and "justice" not in _d(s.get("_errors")):
        cells = mine.get("cells")
        # (a chain still finds its floor: three free places at the least; nobody chained there now)
        for j in sorted((j for j in _l(_d(s.get("justice")).get("jails")) if isinstance(j, dict) and _int(j.get("id")) is not None),
                        key=lambda j: j["id"]):
            got = _l(_d(cells).get(str(j["id"])))
            what = next((w for w in things if w not in got), None)
            if what and _n(j.get("free")) >= 3 and not _n(j.get("used")) and _n(sup.get(what + "s")) > 0 \
                    and zone_full_days(ctx.memory, j["id"], now) is None:
                place("saga_cell", j["id"], what, f"Justice {int(justice):+d}: a cell has a {what} beside its chain")
                break


def record(action: dict, reply: dict, memory, now: int) -> None:
    """What was put into a cell or a hall is remembered: the report doesn't say what stands there."""
    hall = action.get("shrine") is True or action.get("tavern") is True or action.get("hall") is True
    piece = action.get("seat") is True or action.get("coffer") is True
    if action.get("type") != "place_in_zone" or not (hall or piece or action.get("cell") is True) or _d(reply).get("ok") is not True or _d(reply).get("dry_run"):
        return
    mine = memory.ext.get("saga")
    if not isinstance(mine, dict):                # (a save turns an empty {} into [])
        mine = memory.ext["saga"] = {}
    name, k = "dressed" if hall else "set" if piece else "cells", str(action.get("zone_id"))
    if not isinstance(mine.get(name), dict):
        mine[name] = {}
    cells = mine[name]
    if piece:
        was, what = _d(cells.get(k)), str(action.get("what"))
        cells[k] = {**was, what: _n(was.get(what)) + 1}
    else:
        cells[k] = _n(cells.get(k)) + 1 if hall else sorted({*_l(cells.get(k)), str(action.get("what"))})
    while len(cells) > 60:
        del cells[next(iter(cells))]
