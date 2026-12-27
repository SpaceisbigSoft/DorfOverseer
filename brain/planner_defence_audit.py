"""(0.110 3.8) What of the defence was ordered and what stands: every gate piece, lever, bridge, engine and
trap, how long it waits, whether a dwarf can get there, and the true reason.

The night of 24 Dec: fort A's cavern drawbridge was ordered 1,810 days before (`reach: false`), a third of
the siege works never came, and nothing said so but one line among sixty of `built_watch`. Here the report's
own sections are put side by side:

  built_watch   every building not finished: its days, whether anyone can walk to it, its parts, its worker
  entrances     levers with no link, drawbridges no lever works, ways in and what shuts them
  siege         the engines, their parts, the openings; siege_lane: cage traps with no cage
  cavern_way    what cuts its builders off

  rows(s, ...)  [{key, what, where, days, reach, why}], the longest waiting first; pure
  audit_rule    a note for what waits over `defence_audit_days`, by its reason (the same words while the
                reason is the same: no new note a day); the switches sent to the game's side when they differ
  journal       one line a season, and one when something first waits that long

A thing without days in the report (a lever unlinked, a trap with no cage) is timed here:
memory.ext["defence"]["seen"] {key: tick first seen}.
"""
from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, abs_tick
from util import is_int as _is_int

__all__ = ["rows", "note_audit", "audit_rule", "audit_journal"]

SEASON = 84 * TICKS_PER_DAY
PIECES = {"Bridge": "a drawbridge", "SiegeEngine": "a siege engine", "Hatch": "a hatch", "Floodgate": "a floodgate",
          "Door": "a door"}
TRAPS = {"Lever": "a lever", "WeaponTrap": "a weapon trap", "CageTrap": "a cage trap", "StoneFallTrap": "a stone-fall trap"}
SEEN_MAX = 60


def _near(r: dict, e: dict, far: int = 8) -> bool:
    try:
        return abs(r["z"] - e["z"]) <= 1 and max(abs(r["x"] - e["x"]), abs(r["y"] - e["y"])) <= far
    except (KeyError, TypeError):
        return False


def _ways(s: dict) -> list:
    return [e for e in _l(_d(s.get("entrances")).get("entrances")) if isinstance(e, dict)]


def _cut_off(r: dict, s: dict) -> str:
    """Why nobody can walk to it, as far as the report tells."""
    w = _d(s.get("cavern_way"))
    if r.get("id") is not None and r.get("id") in (w.get("bridge_id"), w.get("door_id"), w.get("bridge_lever_id")):
        if w.get("hatch_closed"):
            near = _l(w.get("dangers"))
            return ("the cavern way's own hatch is shut over it"
                    + (f", with {game_text(_d(near[0]).get('name'), 40)} near the way" if near
                       else "; it is opened for the builders"))
        return "no dwarf can walk to it down the cavern way"
    shut = [e for e in _ways(s) if e.get("closed") and _near(r, e, 20)]
    if shut:
        return f"the gate at x{shut[0].get('x')} y{shut[0].get('y')} is shut between it and the builders"
    return "no dwarf can walk there"


def _why(r: dict, s: dict) -> str:
    if r.get("reach") is False:
        return _cut_off(r, s)
    wants = [str(w) for w in _l(r.get("wants"))]
    if wants:
        return "it waits for " + game_text(", ".join(wants), 80)
    if r.get("worker"):
        return "a dwarf is on it"
    if r.get("holders") == 0:
        return f"nobody has the labour {str(r.get('labour') or '').lower()}"
    if r.get("suspended"):
        return "its work is suspended" + (f" ({game_text(r.get('why'), 60)})" if r.get("why") else "")
    if r.get("nojob"):
        return "it has no building job"
    return "it can be walked to and nobody has taken the work"


def _what(r: dict, ways: list) -> str | None:
    kind = r.get("kind")
    if kind == "Trap":
        return TRAPS.get(r.get("trap"))
    if kind in ("Door", "Hatch"):
        return PIECES[kind] if r.get("own") or any(_near(r, e, 3) for e in ways) else None
    return PIECES.get(kind)


def rows(s: dict, seen: dict | None = None, now: int | None = None) -> list:
    """Everything of the defence that is ordered and not in use, the longest waiting first."""
    ways, out, seen = _ways(s), [], seen or {}
    for r in _l(_d(s.get("built_watch")).get("list")):
        what = _what(r, ways) if isinstance(r, dict) else None
        if what:
            out.append({"key": f"b{r.get('id')}", "what": what, "x": r.get("x"), "y": r.get("y"), "z": r.get("z"),
                        "days": r.get("days") if _is_int(r.get("days")) else 0, "reach": r.get("reach"),
                        "why": _why(r, s)})

    def add(key, what, at, why, reach=None):
        since = seen.get(key)
        days = max(0, (now - since) // TICKS_PER_DAY) if _is_int(now) and _is_int(since) else 0
        out.append({"key": key, "what": what, "x": at.get("x"), "y": at.get("y"), "z": at.get("z"), "days": days,
                    "reach": reach, "why": why})

    ent = _d(s.get("entrances"))
    free = ent.get("free_mechanisms")
    short = f"; a link takes 2 mechanisms, {free} free" if _is_int(free) and free < 2 else ""
    for lv in _l(ent.get("unlinked_levers")):
        if isinstance(lv, dict) and lv.get("id") is not None:
            job = _d(lv.get("link"))
            add(f"l{lv['id']}", "a gate lever with no link", lv,
                "its link can't be walked to" if job.get("reach") is False else "it works nothing yet" + short, job.get("reach"))
    for e in ways:
        for b in _l(e.get("bridges_unworked")):
            add(f"u{b}", "a drawbridge no lever works", e, "it stands and nothing raises it" + short)
    sg = _d(s.get("siege"))
    parts = _d(sg.get("ammo")).get("ballista_parts")
    for g in _l(sg.get("engines")):
        if isinstance(g, dict) and g.get("ai") and g.get("built") is False and not any(r["key"] == f"b{g.get('id')}" for r in out):
            add(f"b{g.get('id')}", "a siege engine", g, f"it waits for its parts ({parts or 0} there)")
    empty = _d(_d(s.get("siege_lane")).get("cages")).get("empty")
    if _is_int(empty) and empty > 0:
        add("cages", f"{empty} cage trap(s) with no cage", {}, "they catch nothing until a cage is made and brought")
    out.sort(key=lambda r: (-r["days"], r["key"]))
    return out


def _ext(memory) -> dict:
    return memory.ext.setdefault("defence", {})


def note_audit(s: dict, memory, cfg: dict) -> None:
    """The date each thing without one of its own was first seen."""
    if not cfg.get("defence_audit_on") or "entrances" in _d(s.get("_errors")) or "built_watch" in _d(s.get("_errors")):
        return
    now, m = abs_tick(s), _ext(memory)
    seen = m.get("seen") if isinstance(m.get("seen"), dict) else {}
    there = [r["key"] for r in rows(s) if not r["key"].startswith("b") or r["days"] == 0]
    m["seen"] = {k: (seen[k] if _is_int(seen.get(k)) and seen[k] <= now else now) for k in there[:SEEN_MAX]}


def _place(r: dict) -> str:
    return f" at x{r['x']} y{r['y']} z{r['z']}" if _is_int(r.get("x")) else ""


def overdue(s: dict, memory, cfg: dict) -> list:
    return [r for r in rows(s, _d(_ext(memory).get("seen")), abs_tick(s)) if r["days"] >= int(cfg["defence_audit_days"])]


def audit_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    if not ctx.cfg.get("defence_audit_on"):
        return
    late = overdue(s, ctx.memory, ctx.cfg)
    for r in late[:3]:
        notes.append(f"the defence: {r['what']}{_place(r)} has waited over {int(ctx.cfg['defence_audit_days'])} days: {r['why']}")
    if len(late) > 3:
        notes.append(f"the defence: {len(late) - 3} more piece(s) have waited as long")


def audit_journal(s: dict, memory, cfg: dict) -> list[dict]:
    """(from note_cycle: the journal hook has no settings)"""
    if not cfg.get("defence_audit_on") or not isinstance(s.get("built_watch"), dict):
        return []
    m, now = _ext(memory), abs_tick(s)
    all_ = rows(s, _d(m.get("seen")), now)
    late = [r for r in all_ if r["days"] >= int(cfg["defence_audit_days"])]
    told = m.get("late") if isinstance(m.get("late"), list) else []
    new = [r for r in late if r["key"] not in told] if len(told) < SEEN_MAX else []
    m["late"] = ([k for k in told if any(r["key"] == k for r in late)] + [r["key"] for r in new])[:SEEN_MAX]
    at = m.get("audit_at")
    if not new and _is_int(at) and 0 <= now - at < SEASON:
        return []
    m["audit_at"] = now
    ways = [e for e in _ways(s) if e.get("kind") != "cavern"]
    second = [e for e in ways if two_ways_shut(e, s)]
    return [{"kind": "defence_audit", "waiting": len(all_), "late": len(late), "ways_in": len(ways),
             "ways_with_a_bridge": len(second), "gates": gate_kills(memory), "rows": [{k: r[k] for k in ("what", "x", "y", "z", "days", "reach", "why")} for r in all_[:12]]}]


def thrower_journal(s: dict, memory, cfg: dict) -> list[dict]:
    """(0.118) Why a bolt thrower stands empty (lua/ai-thrower.lua): one row when a link breaks that never broke before, and every four
    weeks with how often each was seen; a season's report shows one moment of it, and its job comes and goes."""
    if not cfg.get("defence_audit_on"):
        return []
    book, now, out = _ext(memory).setdefault("throwers", {}), abs_tick(s), []
    for e in _l(_d(s.get("siege")).get("engines")):
        c = _d(_d(e).get("chain"))
        if not c.get("link"):
            continue
        b = book.setdefault(str(e.get("id")), {"links": {}, "jobs": 0, "job": None, "at": now})
        new = c["link"] not in b["links"] and len(b["links"]) < 12
        if new or c["link"] in b["links"]:
            b["links"][c["link"]] = b["links"].get(c["link"], 0) + 1
        job = _d(c.get("job")).get("id")
        if job is not None and job != b["job"]:
            b["jobs"], b["job"] = b["jobs"] + 1, job
        if new or now - b["at"] >= 28 * TICKS_PER_DAY:
            b["at"] = now
            out.append({"kind": "thrower", "id": e.get("id"), "link": c["link"], "seen": dict(b["links"]), "jobs": b["jobs"],
                        "job": c.get("job"), "bolts": c.get("bolts"), "hands": c.get("hands"), "alert": c.get("alert")})
    return out


def gate_kills(memory) -> list:
    """(0.111 5.6) By gate, over the fort's life: how many came, died there, and fell to its traps."""
    out = []
    for spot, r in sorted(_d(_d(getattr(memory, "atlas", None)).get("entrances")).items()):
        if isinstance(r, dict) and (r.get("threats") or r.get("kills")):
            out.append({"spot": spot, "came": r.get("threats") or 0, "killed": r.get("kills") or 0, "by_traps": r.get("trap_kills") or 0,
                        "bled": r.get("bled") or 0})
    return out[:8]


def two_ways_shut(e: dict, s: dict) -> bool:
    """Is there a working drawbridge at this way in, outside its hatch, in it or behind it?"""
    if any(isinstance(g, dict) and g.get("kind") == "bridge" for g in _l(e.get("equipment")) + _l(e.get("outer"))):
        return True
    from planner_defence import line_at
    return _d(line_at(s, e)).get("state") == "ready"
