"""(0.109.1) Tree felling and the anger of the wild (with lua/ai-feat-tree.lua, section `wild`).

DF counts what the fort does to the surface (plotinfo.outdoor_irritation). By DFHack's
agitation-rebalance: +100 a tree, less wild_irritate_decay (500) each new year; over
wild_irritate_min (2,000) every new group of wildlife may come "agitated" and go for the
dwarves, a chance that is 100% at min + wild_sens (12,000). Savage land only.

Read in four forts on 24 Dec 2026 against 100 x trees - 500 x new years begun:

    A  207 trees, 7 years  17,200   the game: 17,224
    B  128        7         9,300              9,345
    C  115        7         8,000              8,025
    F  144        6 (inferred) 11,400         11,448

so the formula holds to 24-48 points in seven years (inferred: the fish; DFHack's text names
trees and fish, no plants). The chance itself is DFHack's reading and not yet proven here: B's
first agitated birds came at about 3,900, but C saw none on record up to about 6,000.

What wood a fort uses (the seasonal states and the orders of those four forts):

    a season without felling at about 100 dwarves: B 25-51 logs, C 48-96, A 81-104, F 25-153,
    so about 180 (B) to 340 (A) logs a year; at 7-16 dwarves 45-60 a season
    ordered over seven years: 190-320 pieces a year; wooden bolts were 16% (B), 35% (C),
    44% (F) and 52% (A) of it, furniture stone does as well about a quarter in B;
    what only wood does (beds, barrels, bins, buckets, splints) and charcoal: about 80 a year
    a tree gave 25-35 logs in the first year, 10-12 near the fort by the seventh

The budget that keeps the wild calm is 20 trees at first and 5 more each new year: 50 trees in
seven years where these forts felled 115-207. Five trees are 50-60 logs a year late on (at
most 175): enough for most of what only wood does, 120-280 short of what was used. The rest has
to come from caravans or go without (the bolts first).

(0.110, package 1.11, with arrivals_birds_on: the owner, 24 Dec: less felling, wood by trade, no reset of
the counter and no change of the game's setting) A yearly budget from the first year on, on top of the
room under the minimum:

    the first year        tree_first_year (14: some 350 logs, 25-35 a tree then)
    each year after       what the new year takes off (5) and half of the room left at its start
    at the minimum, over  tree_least_year (3): the anger falls by 200 a year
    past saving           tree_lost_year (5): the anger rises no more (19,626 in run200's fort)
    nearly no logs left   tree_crisis_marks trees more, at most tree_crisis_year of them a year

and marks more than FAR tiles out (autochop's: it picks over the whole map) are lifted (`tree_far`),
for each costs 100 and a long walk under the birds. The first year needs no age known: the budget
goes by the calendar year.

While the budget is kept autochop is off (it can't be given a number), fell_near marks no more than
is left, and every caravan is asked for the logs that are short. Never held: a mood's trees
(mood_fell), the tree under a dwarf who is stuck in it (gates_fell_tree), a building's ground, and
the caverns' trees (they count in the caverns). `tree_irritation_on` or arrivals_birds_on off:
felled as before 0.109.1.
"""

from __future__ import annotations

from digest import _d, _l
from util import num_or_none as _num

PER_TREE = 100                       # DFHack's docs; the four forts above
DAY = 1200

CONFIG = {
    "tree_on": True,                 # the counter read, logged and told
    "tree_irritation_on": True,      # felling kept under the wild's minimum (with arrivals_birds_on)
    "tree_first_year": 14,           # (0.110) trees in the fort's first year
    "tree_least_year": 3,            # ...a year at the minimum or a little over it: the anger still falls
    "tree_lost_year": 5,             # ...a year once the anger is past saving
    "tree_crisis_logs": 5,           # ...logs in reach at which a few more fall all the same
    "tree_crisis_marks": 2,
    "tree_crisis_year": 4,           # ...this many a year at most
    "tree_far_on": True,             # ...marks far from the ways in lifted
    "tree_far_cooldown_ticks": 7 * DAY,
    "tree_irritation_resume": 4,     # felling again once this many trees fit under the minimum
    "tree_irritation_hold_days": 7,  # ...and never sooner than this after a change
    "tree_irritation_lost": 5000,    # this far over the minimum it is past saving: the year's few trees whatever the room
    "tree_irritation_buy": 100,      # logs asked of a caravan at most
    "tree_warn_chance": 50,          # said from this chance (%) on...
    "tree_warn_chance_off": 40,      # ...until it is under this
    "tree_autochop_cooldown_ticks": DAY,
}


def section(s: dict) -> dict:
    w = s.get("wild")
    return w if isinstance(w, dict) and "error" not in w else {}


def day_numbers(s: dict) -> dict:
    """The timeline's and the metrics' three columns (None: not read)."""
    w = section(s)
    trees = _num(w.get("trees"))
    return {"irritation": _num(w.get("counter")), "irritation_chance": _num(w.get("chance")),
            "trees_removed": trees if trees is not None else _num(_d(s.get("diplomacy")).get("trees_removed"))}


def answered(cfg: dict) -> bool:
    v = cfg.get("arrivals_birds_on")
    return True if v is None else bool(v)


def allowance(s: dict, memory, cfg: dict) -> int | None:
    """(0.110) Trees that may still be marked now (None: the counters were not read): the year's, within the
    room under the minimum (a fort past saving: the year's alone), and what is left of a shortage's few."""
    w, e = section(s), _ext(memory)
    y, trees, free = _d(e.get("year")), _num(w.get("trees")), room(w, 0)
    if free is None or trees is None or not y:
        return None
    felled = max(0, trees - y["trees"])
    base = y["may"] - felled
    if not e.get("lost"):                    # (a few each year whatever the anger: fewer than a new year takes off)
        base = max(min(base, free), cfg["tree_least_year"] - felled)
    return max(0, base) + _extra(y, trees) - _marked(s)


def _extra(y: dict, trees) -> int:
    more = _d(y.get("more"))
    return max(0, int(more["n"]) - max(0, int(trees - more["trees"]))) if more else 0


def _note_year(s: dict, memory, cfg: dict) -> None:
    """The year's budget, set once a year; and a few trees more in a fort with hardly a log left."""
    from planner_core import abs_tick
    from planner_moods import reach_wood
    w, e = section(s), memory.ext["tree"]
    trees, year, free = _num(w.get("trees")), _d(s.get("date")).get("year"), room(w, 0)
    if trees is None or free is None:
        return
    y = _d(e.get("year"))
    if y.get("y") != year or trees < y["trees"]:                         # a new year, or an older save
        age = _years(s, memory)
        may = cfg["tree_lost_year"] if e.get("lost") else cfg["tree_first_year"] if age == 0 or age is None and trees < 5 \
            else int((_num(w.get("decay")) or 0) // PER_TREE) + max(0, free) // 2
        y = e["year"] = {"y": year, "trees": trees, "may": int(may)}
    now, more = abs_tick(s), _d(y.get("more"))
    if (reach_wood(s) <= cfg["tree_crisis_logs"] and allowance(s, memory, cfg) < 1 and not _marked(s)
            and y.get("crisis", 0) < cfg["tree_crisis_year"]
            and not (more and 0 <= now - more["at"] < cfg["tree_irritation_hold_days"] * DAY)):
        n = min(cfg["tree_crisis_marks"], cfg["tree_crisis_year"] - y.get("crisis", 0))
        y["more"], y["crisis"] = {"n": n, "trees": trees, "at": now}, y.get("crisis", 0) + n


def _ext(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("tree"))


def _years(s: dict, memory) -> int | None:
    from planner_gates import fort_years
    return fort_years(s, memory)


def season_line(s: dict, memory) -> str:
    """For report.md; "" when the counter was not read."""
    w = section(s)
    counter, least = _num(w.get("counter")), _num(w.get("min"))
    if counter is None:
        return ""
    out = f"its anger stands at {counter:,}"
    if least is not None:
        out += f" (attacks begin over {least:,})"
    if _num(w.get("trees")) is not None:
        out += f", {w['trees']} trees felled"
        years = _years(s, memory)
        if years is not None and _num(w.get("decay")) is not None:
            out += f" (100 a tree less {w['decay']} a year would be {max(0, w['trees'] * PER_TREE - years * w['decay']):,})"
    if _num(w.get("chance")) is not None:
        out += f"; about {w['chance']}% of the animals that come will attack"
    deep = [f"{c.get('layer')} {c['counter']:,}" for c in map(_d, _l(w.get("caverns"))) if _num(c.get("counter"))]
    return out + ("; the caverns: " + ", ".join(deep) if deep else "")


def room(w: dict, marked: int) -> int | None:
    """Trees that can still fall with the counter at the minimum or under it, the marked ones taken off."""
    counter, least = _num(w.get("counter")), _num(w.get("min"))
    if counter is None or least is None:
        return None
    return int((least - counter) // PER_TREE) - marked


def in_play(s: dict, memory, cfg: dict) -> bool:
    """The budget is kept now: switched on, read, savage land."""
    w, wood = section(s), _d(s.get("wood"))
    if not (cfg.get("tree_irritation_on") and answered(cfg)) or allowance(s, memory, cfg) is None:
        return False
    if _num(w.get("savagery")) is None or w["savagery"] <= 65:
        return False                         # (never agitated there, or not known: felled as before)
    # (fell_near is what fells now: without it nothing would)
    return bool(cfg.get("wood_on", True)) and _num(wood.get("open")) is not None and "error" not in wood


def _marked(s: dict) -> int:
    """The marks a cutter can take now (one nobody can reach would hold the room for ever)."""
    return int(_num(_d(s.get("wood")).get("near_open")) or 0)


def note(s: dict, memory, cfg: dict) -> None:
    """The evidence (a line for each tree or new year), the warning and the hold."""
    from planner_core import abs_tick
    w, e = section(s), memory.ext["tree"]
    counter, trees = _num(w.get("counter")), _num(w.get("trees"))
    year, now = _d(s.get("date")).get("year"), abs_tick(s)
    if counter is None or not isinstance(year, int) or "date" in _d(s.get("_errors")):
        return
    was = _d(e.get("seen"))
    if trees is not None:
        if not was or trees < was["trees"] or year < was["year"]:                # first look, or an older save
            e["seen"] = {"trees": trees, "counter": counter, "year": year}
        elif trees > was["trees"] or year > was["year"]:
            felled, years, decay = trees - was["trees"], year - was["year"], _num(w.get("decay")) or 0
            e["say"] = [*_l(e.get("say")), {
                "trees": trees, "counter": counter, "chance": w.get("chance"), "felled": felled, "new_years": years,
                "change": counter - was["counter"],
                # what the formula doesn't explain (fish? plants?): near 0 and the formula stands
                "other": counter - was["counter"] - PER_TREE * felled + decay * years}][-20:]
            e["seen"] = {"trees": trees, "counter": counter, "year": year}
    chance = _num(w.get("chance"))
    if chance is not None:
        if chance >= cfg["tree_warn_chance"]:
            e["warn"] = True
        elif chance < cfg["tree_warn_chance_off"]:
            e.pop("warn", None)
    least = _num(w.get("min"))
    if least is None:
        return
    over = counter - least
    if over > cfg["tree_irritation_lost"]:
        e["lost"] = True
    elif over <= cfg["tree_irritation_lost"] * 0.8:
        e.pop("lost", None)
    if not answered(cfg):
        return
    _note_year(s, memory, cfg)
    left = allowance(s, memory, cfg)
    if left is None:
        return
    extra = left > 0 and _extra(_d(e["year"]), trees) > 0
    want = True if left < 1 else False if left >= cfg["tree_irritation_resume"] or extra else None
    at = _num(e.get("held_at"))
    if want is not None and want != bool(e.get("held")):
        # (holding waits for nothing: a tree too many can't be put back)
        if want or extra or at is None or now < at or now - at >= cfg["tree_irritation_hold_days"] * DAY:
            e["held"], e["held_at"] = want, now


def journal(s: dict, memory) -> list[dict]:
    e = memory.ext["tree"]
    out = [{"kind": "wild", **x} for x in _l(e.get("say"))]
    e.pop("say", None)
    return out


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal
    w, cfg, e = section(s), ctx.cfg, _ext(ctx.memory)
    if e.get("warn") and _num(w.get("chance")) is not None:
        notes.append(f"tree felling has angered the wild: expect attacks (about {w['chance']}% of the animals that "
                     f"come; its anger {w.get('counter')}, attacks begin over {w.get('min')})")
    if not in_play(s, ctx.memory, cfg):
        return
    if e.get("lost"):
        notes.append(f"the wild's anger ({w['counter']}) is years over its minimum ({w.get('min')}): no more than "
                     f"{_d(e.get('year')).get('may')} trees this year, so it rises no more; wood by trade, work kept near")
    far = _num(_d(s.get("wood")).get("far_open")) or 0
    if far and cfg.get("tree_far_on", True) and _num(w.get("v")) and not _l(_d(s.get("moods")).get("list")):
        proposals.append(Proposal("tree_far", {"type": "tree_far"},
                                  f"{int(far)} trees marked far from the ways in: each angers the wild and sends a dwarf "
                                  "out under it, so the marks are lifted", 4))
    if _d(s.get("tools")).get("autochop") is True:
        proposals.append(Proposal("tree_autochop", {"type": "tool", "name": "autochop", "enabled": False},
                                  "autochop fells as many trees as it likes and each one angers the wild: off, the AI "
                                  "marks the few that fit", 3))
    if e.get("held"):
        y = _d(e.get("year"))
        notes.append(f"no more trees felled for now: {max(0, w['trees'] - y['trees'])} of the year's {y['may']} are down, the "
                     f"wild's anger is {w.get('counter')} (attacks begin over {w.get('min')}) and falls by {w.get('decay')} each "
                     "new year (moods and stuck climbers aside)")


def keep(s: dict, ctx, proposals: list, notes: list) -> None:
    """The filter: autochop stays off, fell_near keeps to the budget, a caravan is asked for the logs that are short."""
    if not in_play(s, ctx.memory, ctx.cfg):
        return
    held, left = bool(_ext(ctx.memory).get("held")), allowance(s, ctx.memory, ctx.cfg)
    out = []
    for p in proposals:
        a = p.action
        if a.get("type") == "tool" and a.get("name") == "autochop" and a.get("enabled"):
            continue
        if a.get("type") == "fell_near":
            if held or left < 1:
                continue
            if int(a.get("count") or 0) > left:
                p.action = {**a, "count": left}
        elif a.get("type") == "trade_deal":
            _ask_logs(s, ctx, p)
        out.append(p)
    proposals[:] = out


def _ask_logs(s: dict, ctx, p) -> None:
    from planner_labor import wood_need
    wood, floor = wood_need(s, max(1, ctx.citizens), ctx.cfg)
    n = min(int(ctx.cfg["tree_irritation_buy"]), floor - wood)
    if n <= 0:
        return
    wants = [dict(x) for x in _l(p.action.get("wants")) if isinstance(x, dict)]
    row = next((x for x in wants if x.get("key") == "WOOD"), None)
    if row is None:
        wants.append({"key": "WOOD", "count": n})
    else:
        row["count"] = max(int(row.get("count") or 0), n)
    p.action = {**p.action, "wants": wants}
