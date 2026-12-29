"""planner_stair_wall (0.119): an old stair held by a hatch alone closed for good, once two gates with a drawbridge stand.

28 Dec, armies: the founding stair at x133 y127. No gatehouse fits round its hatch, a building destroyer breaks a hatch: two
breaches, and the hole open for 41 days, beside two gates with drawbridges. The owner, 28 Dec: "yes walling stairs is fine".

Here: which stair, and when to ask. lua/ai-stair-wall.lua looks at the walk itself (through each gate alone to the map's edge),
has one stair built from the inside, under the hatch, and gives it up by itself when a danger comes; it can refuse, and says why.
Opened again (rule `stair_open`) once fewer than two such gates have worked for `stair_wall_lost_days` calm days, or the fort is
sealed in; not closed again before `stair_wall_again_days`. Off (`stair_wall_on`): none is begun; one closed can still be opened."""

from __future__ import annotations

from digest import _d, _l

__all__ = ["DEFAULTS", "stair_wall_rule", "stair_wall_filter", "note_stair_wall", "old_stair", "bridged_gates", "closed_there"]

DAY = 1200
DEFAULTS = {
    "stair_wall_on": True,
    "stair_wall_calm_days": 7,       # so long no enemy, alarm or shut gate before it is begun
    "stair_wall_ask_days": 2,        # "not now" (a caravan, somebody on the stair): asked again
    "stair_wall_refused_days": 28,   # "not there" (the walk, the step's shape): asked again
    "stair_wall_mission_days": 28,   # a party out is waited for so long, no longer
    "stair_wall_lost_days": 7,       # calm days with fewer than two working gates: opened again
    "stair_wall_again_days": 56,     # opened: not closed again before
}
# what would build at an entrance or take its gate down, held back while it is being closed (its hatch works on as its gate)
WORKS = {"fortify_entrance", "cut_entrance", "build_gate_doors", "build_gatehouse", "unstick_gate", "build_killzone", "build_wings",
         "place_traps", "place_gate_lever", "link_lever", "clear_gate"}


def _setting(cfg, k):
    v = _d(cfg).get(k)
    return DEFAULTS[k] if v is None else v


def _book(memory) -> dict:
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    g = memory.ext.get("gates")
    if not isinstance(g, dict):
        g = memory.ext["gates"] = {}
    b = g.get("stair_wall")
    if not isinstance(b, dict):
        b = g["stair_wall"] = {}
    return b


def _section(s: dict) -> dict | None:
    sec = _d(_d(s.get("entrances")).get("gates_watch")).get("stair_wall")
    return sec if isinstance(sec, dict) else None


def _surface(s: dict) -> list:
    return [e for e in _l(_d(s.get("entrances")).get("entrances")) if isinstance(e, dict) and e.get("kind") == "surface"]


def _pieces(e: dict) -> list:
    return [g for g in _l(e.get("equipment")) + _l(e.get("outer")) if isinstance(g, dict)]


def bridged_gates(s: dict) -> list:
    """The ways in with a drawbridge on a lever that stand open now."""
    return [e for e in _surface(s) if e.get("sealed") and e.get("closed") is not True and not e.get("split")
            and any(g.get("kind") == "bridge" and g.get("lever_id") is not None for g in _pieces(e))]


def old_stair(e: dict) -> bool:
    """A stair under one hatch, and no gatehouse fits round it."""
    g = _pieces(e)
    return (e.get("lid") is True and e.get("gatehouse") == "none" and len(g) == 1 and g[0].get("kind") == "hatch"
            and not e.get("closing") and e.get("closed") is not True and not e.get("split"))


def _restless(s: dict) -> str | None:
    """Why it is no calm time (None: it is); what the report does not say is not calm."""
    ent, o = _d(s.get("entrances")), s.get("others_on_map")
    if s.get("civ_alert") is not False:
        return "the alarm"
    if not isinstance(o, dict) or not isinstance(o.get("threats_that_can_reach_dwarves"), int):
        return "the threats were not read"
    if o["threats_that_can_reach_dwarves"] > 0 or any(isinstance(t, dict) and t.get("invader") for t in _l(o.get("threats"))):
        return "an enemy"
    if ent.get("armed") is not False:
        return "the gates are watched"
    return None


def _guests(s: dict) -> str | None:
    fw = _d(s.get("field_watch"))
    if _l(_d(s.get("trade")).get("caravans")) or _l(fw.get("caravan")) or int(fw.get("merchants") or 0) > 0:
        return "a caravan is here"
    if int(_d(s.get("others_on_map")).get("diplomats") or 0) > 0:
        return "an envoy is here"
    return None


def _party_out(s: dict) -> bool:
    out = any(isinstance(c, dict) and int(c.get("away") or 0) > 0 and not c.get("stale") for c in _l(_d(s.get("missions")).get("controllers")))
    return out or any(isinstance(q, dict) and _l(q.get("kill_ids")) for q in _l(_d(s.get("military")).get("squads")))


def _spot(e: dict) -> str:
    return f"{e.get('x')},{e.get('y')},{e.get('z')}"


def stair_wall_rule(s, ctx, proposals, notes) -> None:
    from planner_core import Proposal, player_rules
    sec, ent = _section(s), _d(s.get("entrances"))
    if sec is None or not ent.get("scanned") or ent.get("capped"):
        return                                  # an older bridge, or the ways in not read
    book, now, cfg = _book(ctx.memory), ctx.now, ctx.cfg
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    op = _d(sec.get("op"))
    if op:
        shut = op.get("stage") == "shut"         # (built: the way is closed, its hatch alone is left)
        notes.append(f"the old stair at x{op.get('x')} y{op.get('y')} is "
                     + ("being opened again" if op.get("stage") in ("up", "open") else "closed for good; its hatch is shut next" if shut
                        else "being closed for good")
                     + (f": it waits, {op['why']}" if op.get("why") else ""))
        return
    restless, good = _restless(s), bridged_gates(s)
    calm = book.get("calm")
    if restless:
        book.pop("calm", None)
        book.pop("lost", None)                  # (seven calm days: a siege's are none)
        return                                  # (what a siege shuts is no gate lost: judged in calm times)
    if not isinstance(calm, int) or now < calm or any(e.get("closed") for e in _surface(s)):
        calm = book["calm"] = now
    closed = [w for w in _l(sec.get("walled")) if isinstance(w, dict) and not isinstance(w.get("opened"), int)]
    if any(w.get("lid") == "open" for w in closed):
        notes.append("an old stair is built up again: its hatch is still to be opened, the bridge sees to it")
        return
    from planner_way_out import sealed
    lost = bool(closed) and (len(good) < 2 or sealed(s) is True)
    if not lost:
        book.pop("lost", None)
    else:
        since = book.get("lost")
        if not isinstance(since, int) or now < since:
            since = book["lost"] = now
        days, asked = (now - since) // DAY, book.get("open_asked")
        why = "the fort is sealed in" if sealed(s) is True else f"{len(good)} of its two gates with a drawbridge left"
        w = closed[0]
        where = f"the old stair at x{w.get('x')} y{w.get('y')} elevation {(w.get('z') or 0) + off}"
        if sealed(s) is not True and days < int(_setting(cfg, "stair_wall_lost_days")):
            notes.append(f"{where} was closed for good, and {why}: opened again if that lasts "
                         f"{int(_setting(cfg, 'stair_wall_lost_days'))} calm days ({days} so far)")
        elif not (isinstance(asked, int) and 0 <= now - asked < DAY // 2):
            proposals.append(Proposal("stair_open", {"type": "stair_wall", "open": True, "x": w.get("x"), "y": w.get("y"), "z": w.get("z"), "why": why},
                                      f"{where} was closed for good, and {why}: open it again", 0))
        return
    if not _setting(cfg, "stair_wall_on"):
        return
    rules = player_rules(s)
    if not rules.get("fortify_entrances", True) or not rules.get("build_gate_doors", True):
        return                                  # the Rules tab: the player sees to the entrances
    if now - calm < int(_setting(cfg, "stair_wall_calm_days")) * DAY or len(good) < 2:
        return
    if _guests(s):
        return
    if _party_out(s):
        out = book.get("out")
        if not isinstance(out, int) or now < out:
            out = book["out"] = now
        if now - out < int(_setting(cfg, "stair_wall_mission_days")) * DAY:
            return
    else:
        book.pop("out", None)
    opened = [w["opened"] for w in _l(sec.get("walled")) if isinstance(w, dict) and isinstance(w.get("opened"), int)]
    if any(0 <= now - t < int(_setting(cfg, "stair_wall_again_days")) * DAY for t in opened):
        return
    asked = _d(book.get("asked"))
    for e in _surface(s):
        if not old_stair(e) or len([g for g in good if g.get("id") != e.get("id")]) < 2:
            continue
        rec = _d(asked.get(_spot(e)))
        rest = int(_setting(cfg, "stair_wall_refused_days" if rec.get("never") else "stair_wall_ask_days")) * DAY
        where = f"the old stair under a hatch at x{e.get('x')} y{e.get('y')} elevation {(e.get('z') or 0) + off}"
        if isinstance(rec.get("tick"), int) and 0 <= now - rec["tick"] < rest:
            if rec.get("why"):
                notes.append(f"{where} is not closed for good yet: {rec['why']}")
            continue
        proposals.append(Proposal("stair_wall", {"type": "stair_wall", "entrance_id": e.get("id"), "entrance_spot": _spot(e)},
                                  f"{where}: no gatehouse fits round it, and whoever breaks buildings breaks a hatch; {len(good)} gates with a "
                                  "drawbridge stand: close it for good from the inside, under its hatch", 6))
        return


def closed_there(s: dict, x: int, y: int, z: int) -> bool:
    """Is that the spot of an old stair closed for good, or being seen to? Its hatch stays on, though no way in is mapped there."""
    sec = _d(_section(s))
    here = [w for w in _l(sec.get("walled")) if isinstance(w, dict) and not isinstance(w.get("opened"), int)] + [_d(sec.get("op"))]
    return any(w.get("x") == x and w.get("y") == y and isinstance(w.get("z"), int) and abs(w["z"] - z) <= 1 for w in here)


def stair_wall_filter(s, ctx, proposals, notes) -> None:
    """While a stair is being closed no other rule builds there or takes its hatch down."""
    op = _d(_d(_section(s)).get("op"))
    if not all(isinstance(op.get(k), int) for k in "xyz"):
        return
    here = {e.get("id") for e in _surface(s) if e.get("x") == op["x"] and e.get("y") == op["y"] and abs((e.get("z") or 0) - op["z"]) <= 1}

    def held(p) -> bool:
        a = _d(getattr(p, "action", None))
        if a.get("type") not in WORKS:
            return False
        i = a.get("entrance_id") if a.get("entrance_id") is not None else a.get("id")
        return i in here or a.get("x") == op["x"] and a.get("y") == op["y"]
    proposals[:] = [p for p in proposals if not held(p)]


def note_stair_wall(action, reply, memory, now) -> None:
    a, r = _d(action), _d(reply)
    if a.get("type") != "stair_wall" or a.get("dry_run"):
        return
    book = _book(memory)
    if a.get("open"):
        book["open_asked"] = now
        return
    book.setdefault("asked", {})[str(a.get("entrance_spot"))] = {
        "tick": now, **({} if r.get("ok") else {"why": str(r.get("error") or "no answer")[:160], "never": not r.get("waiting")})}
