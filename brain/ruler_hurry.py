"""(0.109.5) The ruler's hall that the fort itself needs now.

While his level of a kind is open the fort begins none of that kind, and his is dug last (priority 5-6, raised
to 4 when left lying): a fort that needs a temple waited longer because the ruler had chosen one. So once a day
the fort's own building rules are asked what they would begin if his level were not there (asked). A level of the
same kind: his is dug at the priority the fort's own would have, 2 for an urgent one, 4 for an ordinary one.

Two marks: the need must have been there ON_DAYS, and be gone OFF_DAYS, before the digging changes. It yields at
once (yields) to danger, water, a way out, walled cells and any urgent level of the fort's, and comes back
REST_DAYS after the last of those. Its place, its action slot, the lease's promise and its count stay the ruler's.

memory.ext["ruler_slot"]["hurry"]: {"id", "at" the priority it stands at, "rest" the one it goes back to, "want"
(0: no hurry), "looked", "need"/"urgent": [first, last seen], "held" when it last yielded, "why"}.
Hooks: planner.plan (look, before the digging rules), planner_building_rooms._dig_stall_rule (level), ruler_place.split
(step), features/f_ruler (record), ruler_facts.flags.
"""

from __future__ import annotations

import copy

from digest import _d, _l
import ruler_place as place

__all__ = ["RULE", "KINDS", "look", "level", "step", "record", "hurried", "yields", "asked"]

DAY = 1200
RULE = place.BACK           # (read_guard.OWN_GUARD_RULES: an unread water work is why it goes back, not why it may not)
KINDS = frozenset({"temple", "tavern", "dining", "jail", "bedrooms"})     # what the fort begins as urgent or as a need
URGENT, ORDINARY, LAST = 2, 4, 6
ON_DAYS, OFF_DAYS, REST_DAYS = 1, 7, 3
# levels of the fort's own that go first, urgent or not: water, food, ways out, defence, the wounded, the dead
FIRST = frozenset({"well", "farms", "way_in", "dig_way_in", "were_cells", "barracks", "hospital", "tombs"})


def _on(cfg) -> bool:
    return place._on(cfg, "ruler_hurry_on") and place._on(cfg, "ruler_slot_on")


def _book(memory) -> dict:
    return _d(_d(_d(getattr(memory, "ext", None)).get("ruler_slot")).get("hurry"))


def asked(s, traits, cfg, can_use, memory, p, proposals=()) -> tuple[int, str]:
    """(priority, the rule's words) of the level of p's kind the fort would begin now if p were not there; (0, "")."""
    from planner_building import _project_rules
    pr = s["projects"]
    s2 = dict(s, projects=dict(pr, open=[q for q in _l(pr.get("open")) if q is not p]))
    if type(pr.get("max_open")) is int:
        s2["projects"]["max_open"] = pr["max_open"] - 1                    # (the game counts his place in)
    if type(_d(s.get("labor")).get("dig")) is int:
        s2["labor"] = dict(s["labor"], dig=s["labor"]["dig"] - place.waiting_tiles(s, cfg))
    got = list(proposals)
    n = len(got)
    _project_rules(s2, traits, cfg, got, [], can_use, copy.deepcopy(memory))
    best = (0, "")
    for x in got[n:]:
        a = _d(x.action)
        if a.get("type") == "start_project" and a.get("kind") == p.get("kind") and a.get("ruler") is not True:
            if a.get("urgent") is True:
                return URGENT, str(x.reason)
            best = best if best[0] else (ORDINARY, str(x.reason))
    return best


def yields(s, memory, p) -> str:
    """What his level may take no miner from now ("" when nothing). What can't be read counts."""
    import dig_keepers
    why = place.danger(s, memory)
    if why:
        return why
    digs = dig_keepers.fort_digs(s)
    if digs:
        return f"the fort's own digging ({digs})"
    cells = s.get("werewatch")
    if cells != [] and (not isinstance(cells, dict) or "error" in cells or "werewatch" in _d(s.get("_errors")) or cells.get("digging")):
        return "a walled cell to dig"                   # (0.117: or it can't be read; [] is Lua's empty table)
    for q in _l(_d(s.get("projects")).get("open")):
        if not isinstance(q, dict) or q is p or q.get("ruler") is True or q.get("phase") != "dig":
            continue
        dig = _d(q.get("dig"))
        reach = _d(dig.get("reach"))
        if (reach.get("reachable") == 0 and reach.get("partial") is not True) or 0 < _n(dig.get("total")) <= _n(dig.get("dug")):
            continue                                    # nobody can dig there now, or all is dug
        if q.get("urgent") or q.get("need") or q.get("kind") in FIRST:
            return f"the fort's {q.get('kind')} level (project {q.get('id')})"
    return ""


def _n(v) -> int:
    return v if type(v) is int else 0


def _seen(b: dict, key: str, hit: bool, now: int) -> None:
    r = b.get(key)
    if hit:
        b[key] = [r[0] if r else now, now]
    elif r and (r[1] - r[0] < ON_DAYS * DAY or now - r[1] >= OFF_DAYS * DAY):
        del b[key]


def _stands(b: dict, key: str) -> bool:
    r = b.get(key)
    return bool(r) and r[1] - r[0] >= ON_DAYS * DAY


def look(s, traits, cfg, proposals, notes, can_use, memory) -> None:
    """Once a plan, before the digging rules: how his open level is to be dug now. Adds the step that puts it back."""
    if memory is None or not (_on(cfg) or _book(memory)):
        return
    from planner_core import NO_COOLDOWN, Proposal, abs_tick
    NO_COOLDOWN.add(RULE)                     # what comes first does not wait two days for the miners
    if not _on(cfg):                          # switched off (or the ruler): a level still hurried goes back, once
        b, p = _book(memory), place.own_project(s)
        if (p is None or p.get("id") != b.get("id") or p.get("phase") != "dig" or type(b.get("at")) is not int
                or type(b.get("rest")) is not int or b["at"] >= b["rest"]):
            place.side(memory).pop("hurry", None)
            return
        b["want"] = 0
        proposals.append(Proposal("ruler_hurry", {"type": "prioritize_dig", "project_id": p["id"], "priority": b["rest"], "lower": True},
                                  f"the ruler's {p.get('kind')} level (project {p['id']}) back to priority {b['rest']}: "
                                  "the hurry is switched off", 3))
        return
    own, p = place.side(memory), place.own_project(s)
    if p is None or p.get("phase") != "dig" or p.get("kind") not in KINDS or type(p.get("id")) is not int:
        own.pop("hurry", None)
        return
    now, b = abs_tick(s), _d(own.get("hurry"))
    rec = _d(_d(getattr(memory, "dig_seen", None)).get(str(p["id"])))
    if b.get("id") != p["id"]:
        at = ORDINARY if rec.get("raised_ok") else LAST
        b = own["hurry"] = {"id": p["id"], "at": at, "rest": at, "want": 0}
    if type(b.get("looked")) is int and b["looked"] > now:                  # an older save
        for key in ("looked", "need", "urgent", "held"):
            b.pop(key, None)
    if now - b.get("looked", now - DAY) >= DAY:
        pri, why = asked(s, traits, cfg, can_use, memory, p, proposals)
        b["looked"] = now
        _seen(b, "need", pri > 0, now)
        _seen(b, "urgent", pri == URGENT, now)
        if why:
            b["why"] = why[:90]
    want = URGENT if _stands(b, "urgent") else ORDINARY if _stands(b, "need") else 0
    wait = yields(s, memory, p) if want else ""
    if wait:
        b["held"] = now
    if want and now - b.get("held", now - REST_DAYS * DAY) < REST_DAYS * DAY:
        notes.append(f"the ruler's {p['kind']} level, which the fort needs too, goes on being dug last: "
                     + (wait or "the more urgent digging is only just done"))
        want = 0
    b["want"] = want
    if want:
        notes.append(f"the ruler's {p['kind']} level is dug as the fort's own would be (priority {want}): {b.get('why')}")
        if b["at"] > want:
            for key in ("raised_ok", "raised_pri"):                         # to be raised: _dig_stall_rule asks until it is
                rec.pop(key, None)
    back = want or b["rest"]
    if b["at"] < back:
        proposals.append(Proposal("ruler_hurry", {"type": "prioritize_dig", "project_id": p["id"], "priority": back, "lower": True},
                                  f"the ruler's {p['kind']} level (project {p['id']}) back to priority {back}: "
                                  + (wait or "the fort's own need of it is less now"), 3))


def level(p: dict, memory, cfg) -> dict:
    """The report's row as _dig_stall_rule is to take it: his hurried level counts as urgent there."""
    if p.get("ruler") is not True or not _on(cfg):
        return p
    b = _book(memory)
    want = b.get("want") if b.get("id") == p.get("id") else 0
    return dict(p, urgent=True, hurry=want) if want else p


def step(a: dict, memory, cfg) -> dict:
    """A prioritize_dig of his level as it goes to the game: at 4 at most, or at the fort's own priority."""
    if a.get("lower") is True:
        return a
    b = _book(memory) if _on(cfg) else {}
    if b.get("want") == URGENT and b.get("id") == a.get("project_id"):
        return dict(a, priority=URGENT, hurry=True)
    return dict(a, priority=place.RULER_DIG_RAISED)


def record(action, reply, memory) -> None:
    """The game's answer: where the level stands now, and the fort's hurry in the journal and on the lease."""
    a, b = _d(action), _book(memory)
    if a.get("type") != "prioritize_dig" or not b or a.get("project_id") != b.get("id") or a.get("dry_run"):
        return
    r = _d(reply)
    if r.get("ok") is not True and "nothing left to dig" not in str(r.get("error")):
        return
    was, b["at"] = b["at"], a["priority"]
    if not b["want"] and not a.get("lower"):
        b["rest"] = a["priority"]                   # raised for being left lying: that is where it goes back to
    if b["want"] and b["at"] < was and r.get("ok") is True:
        own = place.side(memory)
        lease = next((k for k, v in _d(own.get("starts")).items() if _d(v).get("project") == b["id"]), None)
        if lease is not None:
            own["hurried"] = [*[x for x in _l(own.get("hurried")) if x != lease], lease][-3:]
        import ruler_loop
        ruler_loop.LIVE["out"].append({"kind": "ruler", "what": "hurried", "lease": lease, "project": b["id"],
                                       "priority": b["at"], "why": b.get("why")})


def hurried(memory, lease_id) -> bool:
    """Was this lease's level ever dug at the fort's priority?"""
    return str(lease_id) in _l(_d(_d(getattr(memory, "ext", None)).get("ruler_slot")).get("hurried"))
