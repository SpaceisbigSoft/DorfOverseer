"""(0.119 quarry) A way to new rock, when the quarry finds no wall or a room shuts the main stair's way down.

The Garden fort of 28 Dec, its fourth year: from 19 Limestone 253 on 10 quarries were refused ("no wall of ordinary (non-economic)
stone beside the dwarves' ground, away from the levels") and 9 levels ("no safe level found near 4 staircase(s)"); its main stair
ended at elevation 34 over a suite. Winter: 0 boulders for the masons, 32% at work.

Asked for (lua/ai-builder-quarryway.lua does the search and refuses what is not safe):
  stone    the masons have had under stone_low boulders, and quarryway_refusals quarries in a row found no wall: a second stair when
           a room shuts the main one, else a drift to rock further off and a chamber there
  levels   so many new levels in a row found no place: the second stair only
Short begins under stone_low and ends at twice that (no chattering). One way at a time: the next `quarryway_days` later, after
new refusals. A search that found nothing is made again after quarryway_again_days, then twice as long, at most a year;
one cut short in 2 days, with twice the time. Marks nobody
touched for quarryway_stall_days are taken off. Not under the alarm, with an enemy who can reach the dwarves, without a miner, nor
while much other digging or a quarry waits.

memory.ext["quarryway"]: {"short": bool, "quarry": [refusals in a row, tick], "level": the same, "at": tick of the last way, "until":
no search before, "nos": searches that found nothing, "cuts": searches cut short; "stair": {the same three} of the searches for a stair
only (a drift was never looked for in them: no rest for the masons' stone), "left": [tiles to dig, since], "say": lines for the journal}."""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

BOOK = "quarryway"
CONFIG = {
    "quarryway_on": True,
    "quarryway_refusals": 2,        # quarries (or levels) refused in a row for want of a place
    "quarryway_fresh_days": 84,     # the last of them no longer ago
    "quarryway_days": 28,           # between two ways
    "quarryway_again_days": 56,     # after a search that found nothing (doubled each time, a year at most)
    "quarryway_stall_days": 28,     # marks nobody touched so long are taken off
}
NO_WALL = "no wall of ordinary"             # lua/ai-industry.lua quarry
NO_LEVEL = "no safe level found near"       # lua/ai-builder-sites.lua choose_site
YEAR = 336


def _book(memory) -> dict:
    return memory.ext.setdefault(BOOK, {})


def _tries(book: dict, stair) -> dict:
    """Where the searches of this kind are counted: until, nos, cuts."""
    return book.setdefault("stair", {}) if stair else book


def _streak(book: dict, key: str, now: int, c: dict) -> bool:
    n, at = (_l(book.get(key)) + [0, None])[:2] if _l(book.get(key)) else (0, None)
    return (n >= c["quarryway_refusals"] and isinstance(at, int) and 0 <= now - at <= c["quarryway_fresh_days"] * TICKS_PER_DAY)


def _say(book: dict, text: str, **row) -> None:
    book["say"] = [*_l(book.get("say")), {"kind": "quarry_way", **row, "text": "way to new rock: " + text}][-6:]


def _name(kind) -> str:
    return "a second stair" if kind == "stair" else "a drift"


def short_of_stone(s: dict, book: dict, cfg: dict) -> bool:
    """On under stone_low, off at twice that; what was, when the report doesn't say."""
    n = _int(_d(s.get("stone_use")).get("usable"))
    if n is not None:
        low = int(cfg["stone_low"])
        book["short"] = n < (2 * low if book.get("short") else low)
    return bool(book.get("short"))


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal
    from planner_industry_stone import quarry_size, quarry_wait
    m, cfg = ctx.memory, ctx.cfg
    if m is None or "stone_use" in _d(s.get("_errors")):
        return
    c = {k: _d(cfg).get(k, v) for k, v in CONFIG.items()}
    book, now = _book(m), abs_tick(s)
    short = short_of_stone(s, book, cfg)
    way = _d(_d(s.get("stone_use")).get("way"))
    left = _int(way.get("pending")) or 0
    what = _name(way.get("kind"))
    if left:
        was = _l(book.get("left"))
        if len(was) != 2 or was[0] != left or not 0 <= now - was[1]:
            book["left"] = was = [left, now]
        days = (now - was[1]) // TICKS_PER_DAY
        if days >= c["quarryway_stall_days"] and s.get("civ_alert") is not True:
            proposals.append(Proposal("quarry_way", {"type": "quarry_way", "drop": True},
                                      f"{left} tiles of the way to new rock ({what}) stood untouched for {days} days: their marks are "
                                      "taken off", 5))
        else:
            notes.append(f"way to new rock: {what}, {left} of {way.get('tiles')} tiles still to dig")
        return
    if _l(book.get("left")):
        book["left"] = []
        _say(book, f"{what}: {_int(way.get('dug')) or 0} tiles dug, {_int(way.get('dropped')) or 0} left as they were",
             state="dug" if not _int(way.get("dropped")) else "ended", way=way.get("kind"), dug=_int(way.get("dug")),
             undug=_int(way.get("dropped")))
    lb = _d(s.get("labor"))
    if (s.get("civ_alert") is True or not _int(lb.get("miners")) or _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves")
            or (_int(lb.get("dig")) or 0) >= int(cfg["quarry_when_dig_below"])):
        return
    at = book.get("at")
    if isinstance(at, int) and 0 <= now - at < c["quarryway_days"] * TICKS_PER_DAY:
        return
    stone = short and _streak(book, "quarry", now, c)
    tries = _tries(book, not stone)
    until = tries.get("until")
    if isinstance(until, int) and 0 < until - now <= YEAR * TICKS_PER_DAY:
        return
    if not stone and not _streak(book, "level", now, c) or quarry_wait(s, m, cfg):
        return
    act = {"type": "quarry_way", "count": min(40, quarry_size(s, cfg))}
    if not stone:
        act["stair"] = True
    if _int(tries.get("cuts")):
        act["longer"] = 2 ** tries["cuts"]
    spine = _d(_d(_d(getattr(m, "atlas", None)).get("plan")).get("spine"))
    if _int(spine.get("x")) is not None and _int(spine.get("y")) is not None:
        act["spine"] = {"x": spine["x"], "y": spine["y"]}
    n = book["quarry" if stone else "level"][0]
    why = (f"{_d(s.get('stone_use')).get('usable')} boulders for the masons and {n} quarries in a row found no wall of ordinary stone: "
           "dig a way to new rock, by a second stair if a room shuts the main one, else by a drift" if stone else
           f"{n} new levels in a row found no place: a second stair past the room, if one shuts the main stair's way down")
    proposals.append(Proposal("quarry_way", act, why, 4 if stone else 6))


def record(action: dict, reply: dict, memory, now: int) -> None:
    r, t = _d(reply), action.get("type")
    if memory is None or action.get("dry_run") or r.get("dry_run") or t not in ("quarry", "start_project", "quarry_way"):
        return
    book, ok, why = _book(memory), r.get("ok") is True, str(r.get("error") or "")
    if t != "quarry_way":
        key, word = ("quarry", NO_WALL) if t == "quarry" else ("level", NO_LEVEL)
        if ok:
            book[key] = []
        elif word in why:
            book[key] = [(_l(book.get(key)) or [0])[0] + 1, now]
        return
    if action.get("drop"):
        if ok or r.get("rejected"):
            book["left"] = []
            for stair in (False, True):
                _tries(book, stair)["until"] = now + int(CONFIG["quarryway_again_days"]) * TICKS_PER_DAY
            _say(book, f"given up, {_int(r.get('dropped')) or 0} marks taken off", state="given up", way=r.get("kind"), undug=r.get("dropped"))
    elif ok:
        book.update(at=now, quarry=[], level=[], nos=0, cuts=0, until=None, stair={}, left=[_int(r.get("tiles")) or 0, now])
        _say(book, f"{_name(r.get('kind'))} begun, {r.get('tiles')} tiles, to x{r.get('x')} y{r.get('y')} z{r.get('z')}", state="begun", way=r.get("kind"), tiles=r.get("tiles"), x=r.get("x"), y=r.get("y"), z=r.get("z"))
    elif r.get("rejected"):
        tries = _tries(book, action.get("stair") is True)
        nos, cuts = _int(tries.get("nos")) or 0, _int(tries.get("cuts")) or 0
        if r.get("timed_out") and cuts < 2:             # twice as long next time; cut short a third time: nothing found
            days, tries["cuts"] = 2, cuts + 1
        else:
            days = min(YEAR, int(CONFIG["quarryway_again_days"]) * 2 ** min(nos, 3))
            tries["nos"], tries["cuts"] = nos + 1, 0
        tries["until"] = now + days * TICKS_PER_DAY
        _say(book, f"none found, looked for again in {days} days ({why[:200]})", state="none found", next_days=days)


def journal(s: dict, memory) -> list[dict]:
    book = _book(memory)
    out = _l(book.get("say"))
    if out:
        book["say"] = []
    return out
