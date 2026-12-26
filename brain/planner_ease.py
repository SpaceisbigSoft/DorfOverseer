"""planner_ease (0.114): an old fort takes a new version's rules one after another, not all in its first hour.

A fort of 0.109.3 meets everything built since in one step, with nobody watching. The games on a copy of fort B showed it
(25 Dec 2026): in the first five days a whole squad of ten sent home, a captain replaced, crews of diggers, hall workers
and bench hands taken from 29 free hands while 8 others rested, all fields planned anew, an archers' room, larger homes.
Nothing of that is wrong alone. So each package named in STEPS stays switched off (a switch off is exactly the old behaviour) until its
day after the upgrade has come, GAP days have passed since the last one began, and no alarm is up. Everything else
works from the first cycle: what answers danger, thirst, hunger, wounds and moods is never in STEPS (the fields' plan is
both: it begins at once in a fort short of drink).

`memory.upgrade_ease` {"at": tick of the first cycle, "began": {step: tick}}. A fort in its first year begins with all of
them; so does a scenario copy (its run is too short to ease; `upgrade_ease_copies_on` for a test of the easing). A step
added by a later release is eased in the same way, from the day an old fort first sees it. A switch the config has off stays off.

(0.117) `ask_again`: what the old version had tried in vain, and rests for up to a year, is tried once more by the new one.
`memory.upgrade_ease["v"]`: the version (its first two numbers) that did so last.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick

GAP = 2                  # days between two steps
LATEST = 42              # so long after its day a step begins, alarm or not
OLD_POP = 50             # citizens at the very first sight of a fort: no embark (its memory was lost, or never was)
# (step, days after the upgrade, its switches, the words)
# The army first: these forts have too few workers, and the crews below take theirs from those who come home. The few men
# a week over the army's number go home from the first cycle, as ever.
STEPS = (
    ("whole_squad", 2, ("gear_afford_whole_on",), "a green squad over the army's number sent home whole"),
    ("captains", 4, ("friends_captain_on",), "unhappy captains relieved"),
    ("diggers", 6, ("dig_crew_on",), "a digging crew"),
    ("fields", 8, ("stores_fields_on",), "the season's fields planned as a whole"),
    ("small_squads", 10, ("gear_life_merge_on",), "squads of one or two joined to others"),
    ("benches", 12, ("orders_crew_on",), "a crew for the benches"),
    ("archers", 14, ("defence_archers_on",), "archers' rooms and bolt throwers at the gates"),
    ("free_days", 20, ("freetime_on",), "free days for resting squads"),
    ("halls", 23, ("showhalls_on",), "a crew that finishes the halls"),
    ("homes", 28, ("mansions_on", "court_on"), "larger homes and the court's rooms"),
    ("cavern_wood", 35, ("caverns_wood_on",), "wood cut in the caverns"),
    ("landmarks", 42, ("showpieces_on",), "given-up landmarks dug to their end"),
    ("zoo", 45, ("zoo_show_on", "zoo_catch_on"), "a zoo stocked and shown"),
)


def old_fort(state: dict, memory) -> bool:
    t = _d(getattr(memory, "timeline", None))
    if t.get("years") or len(_l(t.get("seasons"))) >= 4:
        return True
    pop = _d(state.get("dwarves")).get("total")
    return not t.get("days") and not t.get("seasons") and isinstance(pop, int) and pop >= OLD_POP


def _alarm(state: dict) -> bool:
    return state.get("civ_alert") is True


def _thirsty(state: dict, cfg: dict) -> bool:
    from planner_stores import thirsty
    return thirsty(state, cfg)


def ease(state: dict, memory, cfg: dict) -> tuple[dict, list[str]]:
    """(the settings with what waits switched off, the lines to say). Once a cycle; asked twice it says the same."""
    if cfg.get("upgrade_ease_on") is not True or not isinstance(_d(state.get("date")).get("tick"), int):
        return cfg, []
    now = abs_tick(state)
    m = getattr(memory, "upgrade_ease", None)
    if not isinstance(m, dict):
        m = memory.upgrade_ease = {}
    began = m.get("began")
    if not isinstance(began, dict):
        began = m["began"] = {}
    waiting = [x for x in STEPS if x[0] not in began]
    if not waiting:
        m.pop("at", None)
        return cfg, []
    copy = bool(_d(state.get("fort")).get("run_id")) and cfg.get("upgrade_ease_copies_on") is not True
    if copy or "at" not in m and not old_fort(state, memory):
        began.update({x[0]: now for x in waiting})
        m.pop("at", None)
        return cfg, []
    said = []
    if not isinstance(m.get("at"), int) or m["at"] > now:
        m["at"] = now
        said.append(f"new to this fort, begun one after another over {waiting[-1][1]} days: " + "; ".join(x[3] for x in waiting))
    # (0.114 review) thirst waits for no turn and no alarm: the season's plan puts the crops a still can brew first
    if any(x[0] == "fields" for x in waiting) and _thirsty(state, cfg):
        began["fields"] = now
        said.append("new to this fort, from today (drink is short): " + next(x[3] for x in waiting if x[0] == "fields"))
        waiting = [x for x in waiting if x[0] != "fields"]
        if not waiting:
            return cfg, said
    last = max([t for t in began.values() if isinstance(t, int) and t <= now], default=None)
    name, days, _, words = waiting[0]
    due = (now - m["at"]) / TICKS_PER_DAY - days
    if due >= 0 and (last is None or now - last >= GAP * TICKS_PER_DAY) and (due >= LATEST or not _alarm(state)):
        began[name] = now
        waiting = waiting[1:]
        said.append(f"new to this fort, from today: {words}")
    off = {k: False for x in waiting for k in x[2] if cfg.get(k) is not False}
    return ({**cfg, **off} if off else cfg), said


def ask_again(state: dict, memory, cfg: dict) -> list[str]:
    """(0.117) The first cycle of another version: every hold of the attempt ledger (planner_attempts) ends, one a day.

    The ledger keeps its holds through a new version (F2b: in 0.105 there were several a day). The real forts jump seven
    releases at once: in their memory of 24 Dec 2026 the leash rests 265 to 337 days for a fault of 0.109.0 that 0.109.1
    mended, cheese 75 to 318, the inner depot 337. The seventh game (a copy of B on 0.115) said after 20 minutes still:
    "dairy: ... x8; asks again in 280 day(s)". The count of tries stays: one more no, and it rests as long as before."""
    v = ".".join(str(state.get("bridge_version") or "").split(".")[:2])
    if cfg.get("upgrade_ask_again_on") is not True or "." not in v or not isinstance(_d(state.get("date")).get("tick"), int):
        return []
    m = getattr(memory, "upgrade_ease", None)
    if not isinstance(m, dict):
        m = memory.upgrade_ease = {}
    if m.get("v") == v:
        return []
    m["v"] = v
    now, book = abs_tick(state), _d(getattr(memory, "repeat_book", None)).get("attempts")
    held = sorted((r["u"], k) for k, r in _d(book).items()
                  if isinstance(r, dict) and isinstance(r.get("u"), int) and r["u"] > now)
    for i, (until, k) in enumerate(reversed(held)):              # (the longest rest first)
        book[k]["u"] = min(until, now + i * TICKS_PER_DAY)
    return [f"{len(held)} step(s) the version before gave up for a time are tried once more, one a day"] if held else []
