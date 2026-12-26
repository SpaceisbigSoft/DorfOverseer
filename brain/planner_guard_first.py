"""(0.114) What guards the fort is built first: gates, levers, traps, siege engines and their parts.

Games 3 and 4 (fort B, y257), every safety building of more than ten days, by cause:
  bolt thrower   23 and 25 days: its part asked for 1-2 days late, 5 and 12 at the siege workshop with nobody at it, 9 and 3
                 being made, 3 with everything there and nobody asked, 4-5 more once it was asked first
  weapon traps   16 of them: up to 28 days for a mechanism (0 to 2 in store, the order held 8 times because coffins and
                 statues had "claimed" the stone), and then 8 to 23 with all their parts there, asked first after ten days
                 and only when the week's one asking of furniture came round
  a gate's lever 11 days of the same, its link's two mechanisms 18 more
So, one switch (`finished_guard_on`):
  built      such a piece with its parts there and nobody at it is done first from the next day on, in a class of its own
             before the furniture (lua/ai-feat-donow.lua `guard`)
  made       its mechanism, thrower part or hatch cover waits one day at the bench, not five, in a place of its own (f_orders)
  stone      a mechanism for it waits for no stone that furniture has claimed (planner_built.link_order)
  at once    (0.115) asked for in the game a quarter of a day (0.116; half a day till then) after its last part came, not at the brain's next look at the unfinished (up
             to 2.3 days apart; in the reports of games 2 and 4, 12 of 12 ready pieces asked for had a builder, 3 of 19 not asked for)
  in store   three mechanisms are kept wherever a gate stands: a lever and its link; a thrower's part is ordered with the
             place for it, and not once more while the engine already holds it (planner_defence)
"""
from __future__ import annotations

import re

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _has_shop, free_stock, queued
from util import int_or_none as _int

CONFIG = {
    "finished_guard_on": True,
    "finished_guard_days": 1,            # ordered so long ago, its parts there, nobody at it
    "finished_guard_at_once_on": True,   # (0.115) asked for in the game itself a quarter of a day after its last part came (lua/ai-build-hours.lua)
    "finished_guard_parts_on": True,     # (0.115) ...and the jobs that make its parts, from the day they stand at a bench, after the fort's first 60 days
    "finished_guard_again_days": 7,
    "finished_guard_tries": 4,           # then it is planner_built's (placed again at 28 days)
    "guard_first_cooldown_ticks": TICKS_PER_DAY,
    "finished_guard_order_days": 1,            # a part's job waits so long at its bench
    "finished_guard_mechanisms": 3,            # kept in store where a gate stands: a lever's one, its link's two
}
KINDS = ("Bridge", "Floodgate", "Hatch", "Lever", "SiegeEngine", "WeaponTrap", "CageTrap", "StoneFallTrap")      # the most needed first
YIELD_DAYS = 3        # asked so long ago and still not begun: with more than twelve, others have its place
RULE = "guard_first"


def guards(r: dict) -> bool:
    """(0.115) An unbuilt row that guards the fort: such a kind, or a gate's own door (a room's door is on its level)."""
    return r["kind"] in KINDS or r["kind"] == "Door" and r.get("own") is True and not r["level_kind"]
ORDER_RULES = ("mechanisms", "mechanism_stock", "planned_parts", "defence_parts", "killzone_parts")


def on(cfg) -> bool:
    return _d(cfg).get("finished_guard_on", True) is not False


def _opt(cfg, key: str):
    return _d(cfg).get(key, CONFIG[key])


def rows(s: dict) -> list:
    """The unfinished buildings that guard the fort."""
    from planner_built import _read
    if not _read(s, "built_watch"):
        return []
    return [r for r in _l(s["built_watch"].get("list")) if isinstance(r, dict) and (r.get("trap") or r.get("kind")) in KINDS]


def lacks(s: dict, thing: str) -> int:
    """How many of a part they still want, in buildingplan's words ("1 Mechanism")."""
    n = 0
    for r in rows(s):
        for w in _l(r.get("wants")):
            m = re.match(r"\s*(\d+)\s+(.+)", str(w))
            if m and m.group(2).lower().startswith(thing):
                n += int(m.group(1))
    return n


def reserve(s: dict, cfg) -> int:
    """Mechanisms kept in store: none without a gate, or without a bench to make them."""
    gates = any(isinstance(e, dict) and e.get("sealed") for e in _l(_d(s.get("entrances")).get("entrances")))
    return int(_opt(cfg, "finished_guard_mechanisms")) if on(cfg) and gates and _has_shop(_d(s.get("buildings")), "Mechanics") else 0


def order_short(p, s: dict, cfg) -> int:
    """Mechanisms the guarding pieces and their reserve still want beyond what lies free or is on order; 0 for any other order."""
    if not on(cfg) or p.rule not in ORDER_RULES or _d(p.action).get("recipe") != "mechanisms":
        return 0
    return max(0, lacks(s, "mechanism") + reserve(s, cfg) - max(0, free_stock(s, "mechanisms")) - queued(s, {"mechanisms"}))


def stock_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The reserve ordered in quiet, fed days when nothing else orders mechanisms (the Engineering slider's own spares are another matter)."""
    from planner_core import supply_order_kept, young_fort
    from planner_siege_lane import lane_quiet
    n = reserve(s, ctx.cfg)
    have = max(0, free_stock(s, "mechanisms"))
    if (have >= n or young_fort(s, ctx.cfg) or queued(s, {"mechanisms"})
            or any(_d(p.action).get("recipe") == "mechanisms" for p in proposals)
            or not lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg)
            or any(supply_order_kept(s, k, ctx.cfg) for k in ("brew_drink", "prepare_easy_meal"))):
        return
    proposals.append(Proposal("defence_parts", {"type": "work_order", "recipe": "mechanisms", "amount": n - have},
                              f"{n} mechanisms kept ready where a gate stands, for a lever and its link ({have} free)", 5, True))


def coming_cages(s: dict) -> int:
    """(0.118) Cage traps ordered and not standing yet, wherever they are."""
    return sum(1 for r in rows(s) if r.get("trap") == "CageTrap")


def cages_short(s: dict) -> bool:
    """(0.118) A cage trap stands and holds no cage, and none lies free for it: it guards nothing. In four first years of
    26 Dec the cage's job waited 5, 6, 9 and 15 days at the carpenter's with nobody at it, and in the Monastery 28: the
    order was then cancelled as stuck, no other let through for 56 days, and two of three traps stood empty for 114."""
    c = _d(_d(s.get("siege_lane")).get("cages"))
    empty, free = _int(c.get("empty")), _int(c.get("free"))
    return empty is not None and free is not None and empty > free


def part_kinds(s: dict, cfg) -> frozenset:
    """The recipes whose waiting job goes first now."""
    if not on(cfg):
        return frozenset()
    from planner_built import _links_short
    out = {"bolt_thrower_parts"}                    # (nothing but the defence's own thrower orders them)
    if lacks(s, "mechanism") or _links_short(s):
        out.add("mechanisms")
    if lacks(s, "hatch"):
        out.add("stone_hatch_cover")
    if cages_short(s):
        out.add("wooden_cage")
    return frozenset(out)


def engine_has_parts(s: dict) -> bool:
    """A placed engine waits for nothing but a builder: its part is no longer in store because it lies in the engine."""
    return any(r.get("kind") == "SiegeEngine" and not r.get("planned") and not _l(r.get("wants")) for r in rows(s))


def built_rule(s: dict, ctx, unbuilt: list, seal: set, proposals: list) -> set:
    """Asks for the guarding pieces whose parts are there. {id}: all it looks after (the furniture's asking leaves them)."""
    cfg = ctx.cfg
    if not on(cfg):
        return set()
    book = _d(_d(ctx.memory.ext.get("finished")).get("guard"))
    mine = [r for r in unbuilt if guards(r) and r["id"] not in seal and r["cause"] == "idle" and not r["held"]
            and r["days"] >= _opt(cfg, "finished_guard_days")]
    mine.sort(key=lambda r: (KINDS.index(r["kind"]) if r["kind"] in KINDS else len(KINDS), -r["days"], r["id"]))
    go = [r for r in mine if _row(book, r["id"])[0] < _opt(cfg, "finished_guard_tries")]
    # (twelve are taken at a time: those nobody came to are not to keep the thirteenth waiting for their four askings)
    go = sorted(go, key=lambda r: _waited(book, r["id"], ctx.now))[:12]
    due = [r for r in go if _due(book, r["id"], ctx.now, cfg)]
    if due:
        kinds = ", ".join(dict.fromkeys(r["kind"] for r in due))
        proposals.append(Proposal(RULE, {"type": "pieces_first", "ids": [r["id"] for r in go], "any": True, "guard": True},
                                  f"{len(due)} piece(s) that guard the fort ({kinds}) have their parts and nobody at them (the oldest "
                                  f"ordered {max(r['days'] for r in due)} days ago): built before the furniture", 3))
    return {r["id"] for r in mine}


def _row(book: dict, i) -> tuple:
    r = _l(book.get(str(i)))
    return (_int(r[0]) or 0, _int(r[1])) if len(r) == 2 else (0, None)


def _waited(book: dict, i, now: int) -> bool:
    n, at = _row(book, i)
    return bool(n) and at is not None and now - at >= YIELD_DAYS * TICKS_PER_DAY


def _due(book: dict, i, now: int, cfg) -> bool:
    n, at = _row(book, i)
    return not n or at is None or not 0 <= now - at < _opt(cfg, "finished_guard_again_days") * TICKS_PER_DAY


def record(action: dict, reply: dict, memory, now: int) -> None:
    """Counted at the pieces the game took, once an asking."""
    if _d(reply).get("ok") is not True or action.get("dry_run"):
        return
    e = _d(getattr(memory, "ext", None)).setdefault("finished", {})
    book = dict(_d(e.get("guard")))
    for i in _l(reply.get("ids")) or _l(action.get("ids")):
        if _due(book, i, now, CONFIG):
            n = _row(book, i)[0]
            book.pop(str(i), None)
            book[str(i)] = [n + 1, now]
    e["guard"] = dict(list(book.items())[-60:])


WAITS = {"parts": "for a part", "nobody": "with nobody at it", "asked": "asked first and nobody at it", "alarm": "under the alarm",
         "kept": "past the near-gates burrow", "held": "its job held up", "fetching": "its parts being brought",
         "going": "its builder on his way", "building": "being built",
         "bench_none": "with no job for them at a bench", "bench_nobody": "with nobody at the bench", "bench_worked": "being made"}


def hours_journal(x: dict, ext: dict) -> list:
    """(0.115) One line for each piece that stands since the last look: where its days went (lua/ai-build-hours.lua)."""
    out, last = [], _int(ext.get("hours_at")) or 0
    done = [r for r in _l(_d(x.get("hours")).get("done")) if isinstance(r, dict) and _int(r.get("tick")) is not None]
    if done and max(r["tick"] for r in done) < last:
        last = 0                                      # (an older save)
    for r in done:
        if r["tick"] <= last:
            continue
        h = {k: v for k, v in _d(r.get("hours")).items() if _int(v)}
        text = ", ".join(f"{v} {WAITS.get(k, k)}" for k, v in sorted(h.items(), key=lambda kv: -kv[1]))
        left = _int(r.get("left")) or 0
        out.append({"kind": "build_hours", "id": r.get("id"), "what": r.get("kind"), "x": r.get("x"), "y": r.get("y"), "z": r.get("z"),
                    "days": r.get("days"), "hours": h, **{k: r[k] for k in ("takes", "left", "went", "far", "asks") if r.get(k)},
                    "text": ("what guards the fort lacked parts for" if r.get("kind") == "parts" else f"{r.get('kind')} built after")
                            + f" {r.get('days')} days; hours: {text or 'under one'}"
                            + (f"; {left} builder(s) let it go ({', '.join(map(str, _d(r.get('went'))))})" if left else "")})
    if done:
        ext["hours_at"] = max(r["tick"] for r in done)
    return out
