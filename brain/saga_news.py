"""New kinds of events in the saga (0.112, 4.5): what 0.111 taught the forts to do or to see.

    walled    (0.118) a vampire who would not go, walled in for good     the cells' line (weres: "for good into")
    exile     a vampire among ours, found out and sent away         the game's own line of the leaving
    breach    enemies within the walls                              the siege watch's line (siege_breach)
    heir      a trade that has pupils beside its last master, or    planner_heirs' line
              one that died out with them
    contact   a people our messenger was at for the first time      the mission's line
    level     (saga.py's) said by what it is for: rooms for the nobles, cells for the cursed

The rule of the house holds: a sentence says only what its row says. Switch `saga_news_on` (f_saga); off, none of
these is a row and the words are 0.111's. saga.py hands over each line, saga_tales.py asks for the sentences."""

from __future__ import annotations

import re

from util import DAY_TICKS, as_dict as _d, as_list as _l, is_int as _int

KINDS = ("exile", "walled", "breach", "heir", "contact")
LEFT = re.compile(r"^(?P<who>.+?, .+?) vampire has abandoned the settlement")
WALLED = re.compile(r"^(?P<who>.+?, .+?)(?: vampire)?, a vampire, for good into ")
LEVELS = {"suites": "rooms for the nobles", "were cells": "cells for the cursed", "tombs": "tombs", "dining": "a dining hall",
          "jail": "a jail", "library": "a library", "temple": "a temple", "tavern": "a tavern", "hospital": "a hospital",
          "barracks": "a barracks", "archery": "an archery range", "garden": "a garden of statues", "memorial": "a memorial hall"}

OF = {"workshops": "workshops", "bedrooms": "bedrooms", "farms": "farm plots", "storage": "stores"}


# --- the rows -----------------------------------------------------------------------------

def report(saga, ev: dict, t: int) -> None:
    """One of the game's announcements."""
    from saga import key_of, parse, who
    m = LEFT.match(" ".join(str(ev.get("text") or "").split()))
    if m:
        k = key_of(parse(m["who"])["native"])
        p = saga.person(m["who"], "dwarf", "ours", t=t)
        saga.add(f"exile:{k}", "exile", t, [p], f"{who(p)}, a vampire, was sent away", 38, f"life:{k}", ev, tags=["curse"])


def line(saga, e: dict, t: int) -> None:
    """One dated line of the journal."""
    from saga import key_of
    kind = e.get("kind")
    if kind == "siege" and e.get("what") == "siege_breach":
        n = len(_l(e.get("ids")))
        if n:
            shut = e.get("gates_shut") is True
            what = (f"{'an enemy' if n == 1 else f'{n} enemies'} got into the fort"
                    + (" though every gate was shut" if shut else " by a way that stood open"))
            tick = e.get("tick") if _int(e.get("tick")) and 0 <= t - e["tick"] <= 28 * DAY_TICKS else t
            saga.add(f"breach:{tick // DAY_TICKS}", "breach", tick, [], what, 44, n=n, shut=shut or None)
    elif kind == "heir" and e.get("text") and e.get("step") in ("lost", "taught"):
        lost = e["step"] == "lost"
        saga.add(f"heir:{key_of(str(e.get('trade')))}:{e['step']}:{t // (336 * DAY_TICKS)}", "heir", t, [], str(e["text"]).rstrip("."),
                 20 if lost else 12, step=e["step"], trade=str(e.get("trade")))
    elif kind == "weres" and e.get("what") == "in":
        from saga import parse, who
        m = WALLED.match(str(e.get("text") or ""))
        if m:
            k = key_of(parse(m["who"])["native"])
            p = saga.person(m["who"], "dwarf", "ours", t=t)
            saga.add(f"walled:{k}", "walled", t, [p], f"{who(p)}, a vampire, was walled in for good", 38, f"life:{k}", tags=["curse"])
    elif kind == "mission" and e.get("event") == "back" and e.get("goal") == "make_contact":
        site = " ".join(str(e.get("site") or "").replace('"', "").split())
        if site:
            days = e.get("days") if isinstance(e.get("days"), (int, float)) else None
            saga.add(f"contact:{key_of(site)}", "contact", t, [], f"our messenger came home from {site}", 12, site=site, days=days)


# --- the sentences --------------------------------------------------------------------------

def _day(r: dict) -> str:
    from saga_words import day
    return day(r)


def _breach(r: dict) -> str:
    from saga_words import num
    n = r.get("n") or 1
    who = "an enemy stood" if n == 1 else f"{num(n)} enemies stood"
    return f"On {_day(r)} {who} within our walls, " + ("though every gate was shut" if r.get("shut") else "come in by a way that stood open") + "."


def season(t, now: list) -> list[str]:
    """The season's sentences."""
    from saga import listed, person, same
    out = []
    for r in now:
        if r["kind"] == "walled":
            left = any(x["kind"] == "exile" and same(person(x, "dwarf"), person(r, "dwarf")) for x in now)
            out.append(f"{t.who(person(r, 'dwarf'))} turned out to be a vampire{', did not go when sent away,' if left else ''} and was walled in on {_day(r)}.")
        if r["kind"] == "exile" and not any(x["kind"] == "walled" and same(person(x, "dwarf"), person(r, "dwarf")) for x in now):
            out.append(t.pick("exile", [
                "{who} turned out to be a vampire and was sent away on {day}.",
                "On {day} the gates closed behind {who}, who was a vampire."]).format(who=t.who(person(r, "dwarf")), day=_day(r)))
    breaches = [r for r in now if r["kind"] == "breach"]
    if len(breaches) == 1:
        out.append(_breach(breaches[0]))
    elif breaches:
        from saga_tales import times
        out.append(f"Enemies got within our walls {times(len(breaches))}, first on {_day(breaches[0])}.")
    for r in [r for r in now if r["kind"] == "heir"][:2]:
        out.append(f"{r['what'][:1].upper()}{r['what'][1:]}"
                   + (", and no pupil ready to follow." if r.get("step") == "lost" else "."))
    met = [r for r in now if r["kind"] == "contact"]
    if len(met) == 1:
        r = met[0]
        gone = f" after {round(r['days'])} days on the road" if (r.get("days") or 0) >= 2 else ""
        out.append(f"Our messenger came home from {r.get('site')}{gone}, the first in this book to go there.")
    elif met:
        out.append(f"Our messenger went for the first time to {listed([str(r.get('site')) for r in met])}.")
    return out


def year(t, now: list) -> list[str]:
    """The year's sentences: one a kind."""
    from saga import listed, person, same
    from saga_words import num
    out = []
    shut = [person(r, "dwarf") for r in now if r["kind"] == "walled"]
    if shut:
        out.append(f"{listed([t.who(p) for p in shut])} {'was found to be a vampire' if len(shut) == 1 else 'were found to be vampires'} and walled in for good.")
    gone = [t.who(person(r, "dwarf")) for r in now if r["kind"] == "exile" and not any(same(person(r, "dwarf"), p) for p in shut)]
    if gone:
        out.append(f"{listed(gone)} {'was found to be a vampire' if len(gone) == 1 else 'were found to be vampires'} and sent away.")
    breaches = [r for r in now if r["kind"] == "breach"]
    if len(breaches) == 1:
        out.append(_breach(breaches[0]))
    elif breaches:
        from saga_tales import cap, times
        out.append(f"{cap(times(len(breaches)))} enemies got within our walls.")
    met = [str(r.get("site")) for r in now if r["kind"] == "contact"]
    if met:
        out.append(f"Our messenger went for the first time to {listed(met) if len(met) <= 3 else f'{num(len(met))} places'}.")
    lost = [r for r in now if r["kind"] == "heir" and r.get("step") == "lost"]
    out += [f"{r['what'][:1].upper()}{r['what'][1:]}." for r in lost[:2]]
    return out


def names(now: list) -> list[tuple]:
    """What a year may be named by: [(weight, name)]."""
    out = []
    for r in now:
        if r["kind"] in ("exile", "walled"):
            out.append((44, "the vampire"))
        elif r["kind"] == "breach":
            out.append((46, "the enemy within the walls"))
        elif r["kind"] == "contact":
            out.append((14, f"the messenger to {r.get('site')}"))
    return out


def level_words(kind: str, n: int) -> str:
    """Levels of one kind that came into use."""
    from saga import article
    from saga_words import num
    if kind in OF:                                        # (0.118) "two workshops levels"
        return f"{'a level' if n == 1 else num(n) + ' levels'} of {OF[kind]}"
    w = LEVELS.get(kind)
    if w and n > 1 and w.startswith(("a ", "an ")) and kind != "garden":
        w = w.split(" ", 1)[1]
        return f"{num(n)} {w[:-1] + 'ies' if w.endswith('y') else w if w.endswith('s') else w + 's'}"
    if w and (n == 1 or not w.startswith(("a ", "an "))):
        return w
    return article(f"{kind} level") if n == 1 else f"{num(n)} {kind} levels"
