"""(0.107 firstyear) What cost the first year most, in the order dug and asked.

Six forts, one save, 23 Dec 2026, a game year each (11 to 21 dwarves). The first
two waves were 2 to 8 dwarves whatever the fort was worth (E: 8 at 3,451, B: 2 at
6,701), so what a fort can do is to be ready, and to have goods by autumn. Here:

  * momentary   a new level refused for how things stood that minute ("no staircase
                found where the dwarves live", "already N unfinished building
                projects") was held 10, 20, then 300 game days (2, 4, 60 real
                minutes at 100 fps). F's first workshops: asked on day 15, dug from day 57,
                standing on day 126; the other five had theirs on day 61-63. It is
                asked again in two days instead, uncounted (planner_record).
  * shops_first while a fort has no still, kitchen or carpenter's and none is being
                dug, no home, shrine or hall takes the level they need (F: suites
                and bedrooms took both, then "no safe level found").
  * one_suite   the manager needs an office; four suites (210 to 335 tiles, 36
                pieces of furniture) for a fort of seven took the miners from the
                bedrooms: dug out on day 124-214. One, while the fort is small.
  * beds_first  the shrine and the other halls (120 tiles, ten days of three miners)
                and the smoothing of the nobles' rooms (177 such jobs waited in A in
                autumn, two dwarves without a bed) wait for a bed each: only while
                the bedrooms are being dug or furnished, the fort is calm, and at
                most firstyear_wait_days in all.
  * basics      a workshops level somebody asks for brings the basic shops the fort
                lacks. F had no craftsdwarf's shop (nor a butcher's) in its first
                year: nothing to sell, "none of the fort's crafts are at the depot".
                The rule for them came after beds and dining and never had a slot.
                A mechanic's too while traps or levers wait for mechanisms (A: 120
                days without). With nobody asking, they are asked for here.

State, memory.ext["firstyear"]: {"shops": tick, "beds": tick}: since when each
holds others back. A hold that has run out does not begin again until its cause
has gone.
"""

from __future__ import annotations

import re

from digest import _d, _l
from planner_core import SURVIVAL_SHOPS, TICKS_PER_DAY, Proposal, abs_tick

__all__ = ["CONFIG", "momentary", "note_cycle", "order_filter", "basics_rule", "missing_basics"]

CONFIG = {
    "firstyear_on": True,
    "firstyear_momentary": True,      # refusals of the moment asked again in two days
    "firstyear_far_stairs": True,     # a level may start from the fort's known stairs, wherever the dwarves stand
    "firstyear_shops_first": True,
    "firstyear_shops_days": 21,       # ...at most
    "firstyear_one_suite": True,
    "firstyear_beds_first": True,
    "firstyear_wait_days": 84,        # ...at most
    "firstyear_basics": True,
    "firstyear_shops_most": 6,        # shops in one level (the first level's own number)
    "firstyear_small": 20,            # dwarves: a fort under this is small
    "firstyear_unhappy_pct": 10,      # more unhappy than this: the shrine and the halls don't wait
    "firstyear_basics_cooldown_ticks": 7 * TICKS_PER_DAY,
}
MOMENTARY = re.compile(r"no staircase found where the dwarves live|already \d+ unfinished building projects")
# what may wait for the first workshops; for beds (a shrine, halls, prettier rooms)
HOMES = {"suites", "bedrooms", "dining"}
HALLS = {"temple", "tavern", "library", "garden", "memorial"}         # (never the soldiers' halls)
BASICS = ("Craftsdwarfs", "Masons", "Butchers")


# (r6 c2) kept local: unlike util's helpers (this module's CONFIG, None falls back)
def _c(cfg, key):
    v = _d(cfg).get(key)
    return CONFIG[key] if v is None else v


def _on(cfg, key) -> bool:
    return bool(_c(cfg, "firstyear_on")) and bool(_c(cfg, key))


def momentary(p, r, cfg) -> bool:
    """A new level refused for something that passes by itself."""
    a, r = _d(getattr(p, "action", None)), _d(r)
    return (_on(cfg, "firstyear_momentary") and a.get("type") == "start_project" and r.get("ok") is False
            and not r.get("halted") and bool(MOMENTARY.search(str(r.get("error") or ""))))


def _open(s: dict) -> list:
    return [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]


def _read(s: dict) -> bool:
    """The buildings, the open levels and the dwarves were read."""
    b, pr = s.get("buildings"), s.get("projects")
    return (not {"buildings", "projects", "dwarves"} & set(_d(s.get("_errors")))
            and isinstance(b, dict) and "error" not in b and isinstance(pr, dict) and isinstance(pr.get("open"), list))


def _pop(s: dict) -> int:
    n = _d(s.get("dwarves")).get("total")
    return n if isinstance(n, int) and not isinstance(n, bool) else 0


def _small(s: dict, cfg: dict) -> bool:
    return 0 < _pop(s) < int(_c(cfg, "firstyear_small"))


def _shops_lacking(s: dict, names) -> list:
    """Those of `names` that neither stand nor come with an open level."""
    from planner_capacity import coming, has
    b = _d(s.get("buildings"))
    return [w for w in names if not has(b, w) and not coming(s, w)]


def _beds_wait(s: dict, cfg: dict) -> bool:
    """A small, calm fort with fewer beds than dwarves, its bedrooms on the way."""
    if not _small(s, cfg):
        return False
    beds = _d(_d(s.get("buildings")).get("other")).get("Bed") or 0
    if beds >= _pop(s) or not any(p.get("kind") == "bedrooms" for p in _open(s)):
        return False
    st = _d(_d(s.get("dwarves")).get("stress"))
    if not st:
        return False                              # their mood unread: nobody waits for it on a guess
    low = sum(int(st.get(k) or 0) for k in ("unhappy", "very_unhappy", "miserable"))
    return 100 * low <= float(_c(cfg, "firstyear_unhappy_pct")) * _pop(s)


def note_cycle(s: dict, memory, cfg: dict) -> None:
    """Since when the shops, and the beds, are waited for."""
    if not _read(s):
        return
    book, now = memory.ext.setdefault("firstyear", {}), abs_tick(s)
    for key, wait in (("shops", bool(_shops_lacking(s, SURVIVAL_SHOPS)) and _small(s, cfg)),
                      ("beds", _beds_wait(s, cfg))):
        if not wait:
            book.pop(key, None)
        elif not isinstance(book.get(key), int) or book[key] > now:      # (an older save loaded)
            book[key] = now


def _waits(s: dict, memory, key: str, days) -> bool:
    t = _d(_d(getattr(memory, "ext", None)).get("firstyear")).get(key)
    return isinstance(t, int) and 0 <= abs_tick(s) - t < int(days) * TICKS_PER_DAY


def missing_basics(s: dict) -> list:
    """The basic shops the fort lacks; a mechanic's while something waits for mechanisms."""
    from planner_building_stores import planned_wants
    names = list(BASICS)
    # (0.107.2 y2) or for a well: A, 5 Dec: its winter cistern dug on 3 Timber, the well's
    # mechanism 62 days late for want of the shop, the ice in between
    if planned_wants(s).get("mechanism") or any(p.get("kind") == "well" for p in _open(s)):
        names.append("Mechanics")
    return _shops_lacking(s, names)


def basics_rule(s: dict, memory, cfg: dict, proposals: list) -> None:
    """The basic shops asked for in a level of their own when no other brings them."""
    if not _on(cfg, "firstyear_basics") or not _read(s) or _shops_lacking(s, SURVIVAL_SHOPS):
        return                                    # (none yet: the first workshops level's own rule)
    lack = missing_basics(s)
    if not lack:
        return
    # (0.107.3) only a start that can go: one the game refuses (held up to 300 days) brings them never;
    # (0.107.4) and only one with room for them (order_filter adds up to firstyear_shops_most)
    from planner_core import _refused_wait
    now, v = abs_tick(s), s.get("bridge_version")
    from planner_capacity import room_for
    most = int(_c(cfg, "firstyear_shops_most"))
    # (0.107.4) a level being dug that doesn't bring the mechanic's a well (water) waits for:
    # a second one beside it (capacity's own limit) rather than the months it takes
    digs = any(p.get("kind") == "workshops" and p.get("phase") == "dig" for p in _open(s))
    well = "Mechanics" in lack and any(p.get("kind") == "well" for p in _open(s))
    if digs and not (well and room_for(s, lack, cfg)) or any(
            p.action.get("type") == "start_project" and p.action.get("kind") == "workshops"
            and not p.action.get("crossbows") and len(_l(p.action.get("shops"))) < most and _refused_wait(memory, p, now, v, s) is None
            for p in proposals):
        return
    what = ("nothing to sell to the caravans without the craftsdwarf's" if "Craftsdwarfs" in lack
            else "the traps and levers wait for mechanisms" if lack == ["Mechanics"] else "the fort's work waits for them")
    proposals.append(Proposal("firstyear_basics", {"type": "start_project", "kind": "workshops", "shops": lack,
                                                   "urgent": True},
                              f"no {', '.join(lack)} workshop and none on its way: {what}", 3))


def _can_wait(p) -> bool:
    """(0.115) A workshops level nobody presses for: the new fort's loom and clothier's (170 tiles) were begun a week
    after eleven bedrooms, which took 29 days to dig while six of fifteen had no bed."""
    a = p.action
    return (a.get("kind") == "workshops" and not (a.get("urgent") or a.get("need") or a.get("mood") or a.get("crossbows"))
            and p.priority >= 4 and p.rule not in ("build", "firstyear_basics", "industry", "arms_forge", "mechanism_stock"))


def order_filter(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """The first year's order (the module's text), over every rule's new levels."""
    starts = [p for p in proposals if p.action.get("type") == "start_project"]
    if not _on(cfg, "firstyear_far_stairs"):
        for p in starts:
            p.action = dict(p.action, near_stairs_only=True)
    if not _read(s):
        return
    held = set()
    if _on(cfg, "firstyear_shops_first") and _waits(s, memory, "shops", _c(cfg, "firstyear_shops_days")):
        late = [p for p in starts if p.action.get("kind") in HOMES | HALLS]
        if late:
            held |= {id(p) for p in late}
            notes.append("no still, kitchen or carpenter's yet: their level is dug first; "
                         + ", ".join(sorted({f"{p.action.get('kind')} ({p.rule})" for p in late})) + " wait")
    if _on(cfg, "firstyear_beds_first") and _waits(s, memory, "beds", _c(cfg, "firstyear_wait_days")):
        late = [p for p in proposals if id(p) not in held and (
            p.rule == "noble_value" or p in starts and (p.action.get("kind") in HALLS or _can_wait(p)))]
        if late:
            held |= {id(p) for p in late}
            notes.append("fewer beds than dwarves and the bedrooms under way: "
                         + ", ".join(sorted({str(p.action.get("kind") or "the nobles' finer rooms") for p in late}))
                         + " wait for them")
    if held:
        proposals[:] = [p for p in proposals if id(p) not in held]
    for p in proposals:
        a = p.action
        if a.get("type") != "start_project":
            continue
        n = a.get("suites")
        if (a.get("kind") == "suites" and isinstance(n, int) and n > 1 and _small(s, cfg)
                and _on(cfg, "firstyear_one_suite")):
            p.action = dict(a, suites=1)
            p.reason += f" (one of the {n} for now: a small fort's miners have the bedrooms to dig)"
        elif a.get("kind") == "workshops" and not a.get("crossbows") and _on(cfg, "firstyear_basics"):
            shops = [str(w) for w in _l(a.get("shops"))]
            room = max(0, int(_c(cfg, "firstyear_shops_most")) - len(shops))
            asked = {str(w) for q in proposals if q is not p and q.action.get("type") == "start_project"
                     for w in _l(q.action.get("shops"))}           # (0.107.3) not twice in one cycle
            add = [w for w in missing_basics(s) if w not in shops and w not in asked][:room]
            if add:
                p.action = dict(a, shops=shops + add, added_shops=_l(a.get("added_shops")) + add)
                p.reason += f" (and {', '.join(add)}, which the fort lacks)"
