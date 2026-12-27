"""(0.110 1.9) One owner of a dig that stands still (the switch: dig_crew_on, features/f_dig_crew.py).

Five rules judged one stall, each by its own clock: the raise (dig_first), the freed jobs (dig_jobs), the dig
check at 21 days, the stuck sweep at 84 and the cancel at 56, which blamed the spot. The night of 24 Dec:
1,358 raises, all "ok"; 31 of 38 cancelled levels had not one tile dug, and the next one starved the same
way. Now each cycle gives a level one named cause, and the cause says what is done:

  cause       what it is                                   what follows
  behind      (0.118c) another level's hall on the way to it is not dug yet: raised with it, its place not to blame
  unreached   no dwarf can get beside any of its tiles     given up, the spot left alone a while
  stone       warm or damp rock at every tile in reach     given up likewise
  lost        nothing of it is designated any more         (the project rules mark it again or end it)
  alarm, food, no_miner, no_pick, elsewhere, idle          its site is kept, its clock stands still
  taken       a dwarf holds its jobs and digs nothing      they are let go (dig_jobs)
  no_job      designated, DF made no job of it             raised

A level is raised once (once more, to the front, a fortnight on). While one stands for want of hands no
ordinary new level is begun, for HOLD_MOST days at most. After slow_dig_days without a tile a level goes,
however much of it is dug. Wells, ways in and landmarks keep their own rules.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick
from planner_core_base import stamp_tick
from util import int_or as _int

HANDS = ("no_miner", "no_pick", "idle", "food", "elsewhere", "behind")      # it waits for somebody to dig it
KEPT = HANDS + ("alarm",)                                         # the spot is not to blame: its clock stands still
AGAIN_DAYS = 14                 # from the first raise to the second, and last
STONE_DAYS = 28                 # warm or damp at every job so long: given up
SAID_DAYS = 7                   # a cause is told from here on
HOLD_DAYS = {"elsewhere": 28}   # ordinary new levels wait from here (the others: 14)
HOLD_MOST = 84                  # ...and no longer than to here: one level must not hold the whole fort up
ROCK = ("warm stone", "damp", "aquifer")        # (not "hidden": every tile inside solid rock is)


def on(cfg: dict) -> bool:
    return isinstance(cfg, dict) and cfg.get("dig_crew_on") is True


def owns(p, cfg: dict) -> bool:
    """Is this level's stalled digging judged here, and by nobody else?"""
    from planner_slots import STAGED_DIG_KINDS
    return on(cfg) and isinstance(p, dict) and p.get("phase") == "dig" and p.get("kind") not in STAGED_DIG_KINDS


def _open(s: dict) -> list:
    return [p for p in _l(_d(s.get("projects")).get("open"))
            if isinstance(p, dict) and p.get("phase") == "dig" and isinstance(p.get("id"), int)]


def bad_rock(dig: dict, waiting: list) -> bool:
    """Is every tile a dwarf can get beside warm or damp? By the bridge's `rock`, or (older) by waiting
    lines that name every job there is; a sample alone never says so."""
    rock = dig.get("rock")
    if isinstance(rock, dict):
        return rock.get("partial") is not True and _int(rock.get("near"), 0) > 0 and rock.get("sound") == 0
    jobs = _int(dig.get("digging"), 0) + _int(dig.get("queued"), 0)
    return 0 < jobs <= len(waiting) and all(any(b in w for b in ROCK) for w in waiting)


def cause(s: dict, cfg: dict, p: dict, moving: set) -> tuple[str, str]:
    """(cause, in words) of a level nobody digs now. moving: ids of levels that got a tile of late."""
    from dig_keepers import digs_on
    from planner_slots import cut_off
    dig, lb = _d(p.get("dig")), _d(s.get("labor"))
    waiting = [str(w) for w in _l(dig.get("waiting"))]
    held, queued = _int(dig.get("digging"), 0), _int(dig.get("queued"), 0)
    left = _int(dig.get("total"), 0) - _int(dig.get("dug"), 0)
    lost = _int(dig.get("stuck"), 0) + _int(dig.get("marked"), 0) + _int(dig.get("redig_due"), 0) - _int(dig.get("hall_redig_due"), 0)
    if left > 0 and lost >= left:
        return "lost", "none of its tiles is designated for digging any more"
    if s.get("civ_alert") is True:
        return "alarm", "the alarm keeps the miners in the shelter"
    if cut_off(p, dig, waiting):
        return "unreached", f"no dwarf can get to where its digging starts ({waiting[0] if waiting else 'no tile in reach'})"
    if lb.get("miners") == 0 or lb.get("picks") == 0 and lb.get("miners") is not None:
        if lb.get("picks") == 0:
            return "no_pick", "the fort has no pick a civilian may use"
        return "no_miner", "nobody in the fort is a miner"
    if bad_rock(dig, waiting):
        return "stone", f"DF calls its digging off ({waiting[0] if waiting else 'warm or damp rock'})"
    if _int(dig.get("hall_way"), 0) > 0 and digs_on(s, cfg):
        return "behind", f"it lies behind a hall not dug yet ({dig['hall_way']} tiles of another level's on the way)"
    if held:
        return "taken", f"{held} of its jobs are held by a dwarf who digs nothing"
    if any(q["id"] in moving or _int(_d(q.get("dig")).get("digging"), 0) for q in _open(s) if q["id"] != p["id"]):
        return "elsewhere", "the miners are digging another level"
    if not digs_on(s, cfg):
        return "food", "drink or meals are short: the miners brew, plant and cook"
    if not queued:
        return "no_job", "its tiles are designated, but DF has made no dig job of them"
    crew = _d(s.get("dig_crew"))
    doing = ", ".join(str(r.get("job")) for r in _l(crew.get("members")) if isinstance(r, dict))
    smooth = _int(crew.get("smooth"), 0)
    return "idle", (f"{queued} dig job(s) in reach and no miner takes one"
                    + (f" (the crew: {doing})" if doing else "")
                    + (f"; {smooth} smoothing jobs stand on the same board" if smooth >= 500 else ""))


def book(s: dict, memory, cfg: dict) -> dict:
    """{project id: {cause, words, days, blame}} of every level owned here that stands still; days: with no
    tile dug, blame: how long this very cause has been seen, if it is one the spot answers for (an alarm or
    want of hands between stops that clock; another cause of the spot's own starts it anew)."""
    ext = memory.ext.setdefault("dig_crew", {})
    old, now, new, out = _d(ext.get("levels")), abs_tick(s), {}, {}
    rows = _open(s)
    for p in rows:
        dug = _int(_d(p.get("dig")).get("dug"), 0)
        was = _d(old.get(str(p["id"])))
        if was.get("dug") != dug or not isinstance(was.get("since"), int) or now < was["since"]:
            # (since: from its start where nothing was dug and it is new to this book)
            seen = _d(_d(memory.dig_seen).get(str(p["id"])))
            since = seen["tick"] if seen.get("dug") == dug and isinstance(seen.get("tick"), int) else now
            begun = stamp_tick(p.get("started"))
            if not was and isinstance(begun, int):
                # (a save from before this book: nothing dug since it was begun; a level given up and taken up
                # again: what stood before that is not counted)
                since = begun if not dug else max(since, begun)
            was = {"dug": dug, "since": min(since, now), "at": now, "blame": 0, "moved": bool(was)}
        new[str(p["id"])] = was
    moving = {p["id"] for p in rows if new[str(p["id"])].get("moved")
              and now - new[str(p["id"])]["since"] < 3 * TICKS_PER_DAY}
    for p in rows:
        if not owns(p, cfg):
            continue
        r = new[str(p["id"])]
        days = (now - r["since"]) // TICKS_PER_DAY
        dig = _d(p.get("dig"))
        if days < 1 or _int(dig.get("total"), 0) <= r["dug"]:
            r["at"] = now
            continue
        why, words = cause(s, cfg, p, moving)
        if why not in KEPT and why != "lost":     # (0.111: DF takes the marks off warm or damp rock again and again: its clock runs on)
            if r.get("blamed") != why:
                r["blamed"], r["blame"] = why, 0
            elif r.get("cause") == why:
                r["blame"] = r.get("blame", 0) + max(0, now - r.get("at", now))
        if r.get("cause") != why:
            r["cause"], r["from"] = why, now
        r["at"] = now
        out[p["id"]] = {"cause": why, "words": words, "days": days, "blame": r["blame"] // TICKS_PER_DAY,
                        "from": (now - r.get("from", now)) // TICKS_PER_DAY}
    ext["levels"] = new
    return out


def settle(s: dict, memory, cfg: dict, proposals: list, notes: list, crew: int) -> dict:
    """After the project rules: what they ask of a stalled dig held to its cause; levels given up by it.
    crew: how many stand (or are to stand) in the digging crew; with one no raise asks for miners."""
    from planner_slots import staged_dig
    now, rows = abs_tick(s), {p["id"]: p for p in _open(s)}
    said = book(s, memory, cfg)
    ending = {_d(q.action).get("project_id") for q in proposals if _d(q.action).get("type") == "cancel_project"}
    drop = []
    for q in proposals:
        a = _d(q.action)
        id_ = a.get("project_id")
        if a.get("type") != "prioritize_dig" or a.get("lower") or id_ not in rows:
            continue
        rec = _d(_d(memory.dig_seen).get(str(id_)))
        raised, pri = rec.get("raised_ok"), _int(rec.get("raised_pri"), 0)
        if isinstance(raised, int) and owns(rows[id_], cfg):
            # DF's answer to the first was "ok", 1,358 times: the second goes to the front, there is no third
            if pri == 1 or now - raised < AGAIN_DAYS * TICKS_PER_DAY or a.get("priority") != 1 and pri == a.get("priority"):
                drop.append(q)
                continue
        if crew and "miners" in a:
            q.action = {k: v for k, v in a.items() if k not in ("miners", "spare")}
            q.reason = q.reason.split(" miner(s) kept to digging")[0].rsplit(",", 1)[0]
        if id_ in said and said[id_]["days"] >= 1:
            q.reason += f"; {said[id_]['words']}"
    if drop:
        proposals[:] = [q for q in proposals if not any(q is x for x in drop)]
    for id_, c in said.items():
        p = rows[id_]
        dig = _d(p.get("dig"))
        dug, total = _int(dig.get("dug"), 0), _int(dig.get("total"), 0)
        what = f"the {p.get('kind')} level (project {id_}: {dug} of {total} tiles dug, none for {c['days']} days)"
        if id_ in ending:
            continue
        wait = {"unreached": cfg["unreached_dig_days"] if staged_dig(p) or dug else cfg["h3_dig_check_days"],
                "stone": STONE_DAYS}.get(c["cause"])
        if wait is not None and c["blame"] >= int(wait) and dug * 2 < total:
            proposals.append(Proposal("slots", {"type": "cancel_project", "project_id": id_, "unreached": True},
                                      f"{what}: {c['words']}: give it up and keep off that spot a while", 4))
            ending.add(id_)
        elif c["days"] >= cfg["slow_dig_days"]:
            proposals.append(Proposal("slots", {"type": "cancel_project", "project_id": id_},
                                      f"{what}: {c['words']}: a year is enough, its slot goes to what waits (the spot is not to blame)", 5))
            ending.add(id_)
        elif c["days"] >= SAID_DAYS:
            notes.append(f"{what}: {c['words']}" + (": its site is kept" if c["cause"] in HANDS else ""))
    # (0.109's dig_waits did so at 56 days) an urgent level finds no place at all: the one that stands longest
    # with nothing dug, for want of hands, gives way to it; the spot is not to blame
    from planner_slots import BRIDGE_URGENT_EXTRA
    pr = _d(s.get("projects"))
    n_open, most = len(_l(pr.get("open"))), pr.get("max_open")
    if (isinstance(most, int) and n_open >= most + BRIDGE_URGENT_EXTRA and not ending & set(rows)
            and any(_d(q.action).get("type") == "start_project" and _d(q.action).get("urgent") for q in proposals)):
        old = sorted((-c["days"], i) for i, c in said.items() if c["cause"] in HANDS and not rows[i].get("urgent")
                     and c["days"] >= cfg["unreached_dig_days"] and not _int(_d(rows[i].get("dig")).get("dug"), 0))
        if old:
            i = old[0][1]
            proposals.append(Proposal("slots", {"type": "cancel_project", "project_id": i},
                                      f"the {rows[i].get('kind')} level (project {i}: nothing dug for {said[i]['days']} days): "
                                      f"{said[i]['words']}: it gives way to an urgent level that finds no place", 4))
    s["_dig_causes"] = [{"id": i, "kind": rows[i].get("kind"), **c} for i, c in said.items()]
    return said


def wants_hands(said: dict) -> list:
    """The levels that have stood so long for want of somebody to dig them that nothing new is to be begun."""
    return [i for i, c in said.items() if c["cause"] in HANDS
            and HOLD_DAYS.get(c["cause"], 14) <= c["days"] < HOLD_MOST]


def ordinary(a: dict) -> bool:
    """A new level the fort can wait for (not an urgent one, a small need's, the were cells, the ruler's own)."""
    if a.get("type") == "dig_stairwell":
        return True
    return (a.get("type") == "start_project" and not a.get("urgent") and not a.get("need") and not a.get("mood")
            and not a.get("ruler") and not a.get("crossbows") and a.get("kind") not in ("were_cells", "way_in", "well", "hospital", "tombs", "farms"))
