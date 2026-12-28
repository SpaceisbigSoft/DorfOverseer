"""planner_squads_train (0.110, 1.7): every squad trains.

Fort A, 24 Dec: three of eight squads stood at skill 0.0 for years "on Constant training":
their barracks were lost to a failed move (mended in 0.109.5), and nothing looked. Three of
its four archery ranges had no squad. Seen from the report's `army` (lua/ai-army.lua):

  * a squad is given only a barracks or range it can walk to; one whose every room is out of
    reach for `gear_walk_days` on end gets another (a gate shut for a day is no reason);
  * an archery range nobody uses is given to a crossbow squad as a second one;
  * once a month the journal says for each squad its skill, what it gained in the last season,
    its rooms and since when it has none (`army_skill`); a squad on training with a room it can
    walk to that learns nothing for two months is named in the notes.
`gear_walk_on` False: as in 0.109.5."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, is_ranged
from planner_gear_state import ai_squad_ids, gear_mem, on, resting

__all__ = ["CONFIG", "long_bare", "open_rooms", "rooms_for", "squad_rooms", "train_rooms", "note_skill", "skill_line", "book_room", "cut_off"]

CONFIG = {
    "gear_walk_on": True,              # (0.110 1.7) all of the above
    "gear_walk_days": 3,               # out of reach this long, on end, before a squad gets another room
    "gear_bare_days": 84,              # (0.118t) no room at all this long: the fort's first barracks or range goes before the halls
    "gear_ranges_each": 2,             # ranges one crossbow squad may use while others stand empty
    "gear_skill_flat_days": 56,        # no gain in this long, on training with a room: named
    "gear_skill_enough": 20,           # ...not from this mean skill on (it grows slowly there)
}


def _float(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _rows(s: dict, key: str) -> list:
    return [r for r in _l(_d(s.get("army")).get(key)) if isinstance(r, dict) and r.get("id") is not None]


def _squads(s: dict) -> list:
    return [q for q in _l(_d(s.get("military")).get("squads"))
            if isinstance(q, dict) and q.get("id") is not None and int(q.get("members") or 0) > 0]


def _blocked(s: dict, sid) -> set:
    return next((set(_l(r.get("no_walk"))) for r in _rows(s, "squads") if r["id"] == sid), set())


def book_room(action: dict, reply: dict, memory, now) -> None:
    """(the feature's record hook) A room the game would not give this squad: another is tried, or the next squad."""
    if (_d(action).get("type") == "squad_barracks" and _d(reply).get("ok") is False and isinstance(now, int)
            and memory is not None and not action.get("dry_run")):
        m = gear_mem(memory)
        m["bad_room"] = {k: t for k, t in _d(m.get("bad_room")).items() if isinstance(t, int) and 0 <= now - t < 56 * TICKS_PER_DAY}
        m["bad_room"][f"{action.get('squad_id')}:{action.get('zone_id')}"] = now


def _not_refused(memory, cfg: dict, now: int, sid, zones: list) -> list:
    bad, days = _d(gear_mem(memory).get("bad_room")), int(cfg.get("gear_barracks_bad_days", 56)) * TICKS_PER_DAY
    return [z for z in zones if not (isinstance(bad.get(f"{sid}:{z.get('id')}"), int)
                                     and 0 <= now - bad[f"{sid}:{z.get('id')}"] < days)]


def rooms_for(s: dict, cfg: dict, sid, zones: list) -> list:
    """The zones (the report's barracks or ranges) this squad can walk to; not known: all of them."""
    if not on(cfg, "gear_walk_on"):
        return zones
    no = _blocked(s, sid)
    return [z for z in zones if z.get("id") not in no]


def open_rooms(s: dict, memory, cfg: dict, sid, zones: list) -> list:
    """(0.118t) ...and that the game did not refuse it lately: one refused was asked for every cycle, and as one squad a cycle is
    housed, every squad after it waited."""
    zones = rooms_for(s, cfg, sid, zones)
    return zones if memory is None else _not_refused(memory, cfg, abs_tick(s), sid, zones)


def long_bare(s: dict, memory, cfg: dict, kind: str) -> bool:
    """(0.118t) A squad a season without any room of its kind ("archery" for crossbows, else "barracks"): the ladder's first one goes
    before the halls (planner_growth.ladder_score). At Militarism -60 a range stands at 5.8 behind temples at 10.5 that never run out."""
    if memory is None or not on(cfg, "gear_walk_on"):
        return False
    since, now = _d(gear_mem(memory).get("bare")), abs_tick(s)
    return any(is_ranged(q) == (kind == "archery") and isinstance(since.get(str(q["id"])), int)
               and now - since[str(q["id"])] >= float(cfg.get("gear_bare_days", 84)) * TICKS_PER_DAY for q in _squads(s))


def cut_off(s: dict, memory, cfg: dict, squads: list, zones: list) -> list:
    """Those of `squads` that no zone of `zones` serves: all while there is none, else the ones that could walk to
    none of them (0.118u: or were refused the rest) for `gear_walk_days` on end."""
    if not zones:
        return squads
    if memory is None or not on(cfg, "gear_walk_on"):
        return []
    since, now = _d(gear_mem(memory).get("bare")), abs_tick(s)
    wait = float(cfg.get("gear_walk_days", 3)) * TICKS_PER_DAY
    return [q for q in squads if not open_rooms(s, memory, cfg, q["id"], zones) and isinstance(since.get(str(q["id"])), int)
            and now - since[str(q["id"])] >= wait]


def squad_rooms(s: dict, q: dict) -> tuple[list, list]:
    """(the rooms this squad has, those of them it can walk to): barracks, or ranges for crossbows
    (a crossbow squad with a barracks only has none for its bows)."""
    mil = _d(s.get("military"))
    zones = [z for z in _l(mil.get("ranges" if is_ranged(q) else "barracks")) if isinstance(z, dict)]
    has = [z["id"] for z in zones if q["id"] in _l(z.get("squads"))]
    no = _blocked(s, q["id"])
    return has, [i for i in has if i not in no]


def train_rooms(s, ctx, proposals, notes) -> None:
    """(works) One step a cycle: a room for a squad that cannot walk to any of its own, then an empty range."""
    cfg, memory = ctx.cfg, ctx.memory
    if not on(cfg, "gear_walk_on") or not _rows(s, "squads") or any(p.rule == "barracks_assign" for p in proposals):
        return
    mil, now = _d(s.get("military")), abs_tick(s)
    out = _d(gear_mem(memory).get("no_walk")) if memory is not None else {}
    mine = ai_squad_ids(memory, _squads(s))
    for q in _squads(s):
        since = out.get(str(q["id"]))
        if (q["id"] not in mine or q.get("orders") or q.get("sheltering") or not isinstance(since, int)
                or now - since < float(cfg.get("gear_walk_days", 3)) * TICKS_PER_DAY):
            continue
        kind = "ranges" if is_ranged(q) else "barracks"
        zones = [z for z in _l(mil.get(kind)) if isinstance(z, dict) and z.get("id") is not None]
        free = [z for z in rooms_for(s, cfg, q["id"], zones) if q["id"] not in _l(z.get("squads"))]
        free = [z for z in free if not z.get("drill")] or free
        name = q.get("name") or f"squad {q['id']}"
        if not free:
            notes.append(f"{name} can walk to no {'archery range' if kind == 'ranges' else 'barracks'}: it learns "
                         "nothing until one is joined to the fort")
            continue
        free = _not_refused(memory, cfg, now, q["id"], free)
        if not free:
            continue                             # the game refused each of them lately: the next squad's turn
        z = min(free, key=lambda z: len(_l(z.get("squads"))))
        proposals.append(Proposal("barracks_assign", {"type": "squad_barracks", "squad_id": q["id"], "zone_id": z["id"],
                                                      "walk": True},
                                  f"{name} can't walk to the room it trains in: it trains in another too", 4))
        return
    each = int(cfg.get("gear_ranges_each", 2))
    ranges = [z for z in _l(mil.get("ranges")) if isinstance(z, dict) and z.get("id") is not None]
    empty = [z for z in ranges if not _l(z.get("squads"))]
    for q in _squads(s) if empty else []:
        has = [z for z in ranges if q["id"] in _l(z.get("squads"))]
        if not is_ranged(q) or q["id"] not in mine or not has or len(has) >= each or q.get("orders"):
            continue
        z = next(iter(_not_refused(memory, cfg, now, q["id"], rooms_for(s, cfg, q["id"], empty))), None)
        if z:
            proposals.append(Proposal("barracks_assign", {"type": "squad_barracks", "squad_id": q["id"],
                                                          "zone_id": z["id"], "walk": True},
                                      f"an archery range stands empty: {q.get('name') or 'the crossbow squad'} "
                                      "shoots there too", 5))
            return


# --- what each squad learns -------------------------------------------------------------------------

def _gone(s: dict, q: dict) -> bool:
    """(0.111) Is it off the map, or part of it? Its skill reads 0 then (B, 257: 35.3, 0.0, 35.7 in three months)."""
    r = next((r for r in _rows(s, "squads") if r["id"] == q["id"]), {})
    return bool(r.get("away")) or r.get("here") == 0


def _shoots(q: dict) -> bool:
    return is_ranged(q) and _float(_d(q.get("power")).get("bow")) is not None


def _looks(m: dict, q: dict) -> list:
    """The looks kept that measured what skill_of(q) reads now: a crossbow squad's shooting has a fourth field."""
    return [r for r in _l(_d(m.get("skill")).get(str(q["id"]))) if isinstance(r, list) and len(r) == (4 if _shoots(q) else 3)]


def note_skill(s: dict, memory, cfg: dict) -> None:
    """Each cycle before planning: since when a squad has no room, or none it can walk to; its skill once
    in four weeks (five looks kept)."""
    if memory is None or not on(cfg, "gear_walk_on") or "military" in _d(s.get("_errors")):
        return
    m, now, day = gear_mem(memory), abs_tick(s), abs_tick(s) // TICKS_PER_DAY
    bare, cut, sk = (m.setdefault(k, {}) for k in ("bare", "no_walk", "skill"))
    here = set()
    for q in _squads(s):
        k = str(q["id"])
        here.add(k)
        if q.get("orders") or _gone(s, q):
            continue                             # out on orders: where it stands says nothing of its rooms
        has, walk = squad_rooms(s, q)
        if walk:
            bare.pop(k, None)
        else:
            bare.setdefault(k, now)
        if has and not walk:
            cut.setdefault(k, now)
        else:
            cut.pop(k, None)
        v, bow = skill_of(q), _shoots(q)
        rows = [r for r in _looks(m, q) if r[0] <= day]
        if v is not None and (not rows or day - rows[-1][0] >= 28):
            rows.append([day, v, int(q["members"]), *(["bow"] if bow else [])])      # (another count: no gain across the two)
        sk[k] = rows[-5:]
    from planner_squad_life import note_trained
    note_trained(s, memory, cfg, lambda q: squad_rooms(s, q)[1])
    for d in (bare, cut, sk):
        for k in [k for k in d if k not in here]:
            d.pop(k)


def skill_of(q: dict) -> float | None:
    """The mean skill a squad trains: a crossbow squad's with the crossbow (0.112: `skill` is each soldier's best
    of any weapon, and B's archers had learned the axe: 6.0, 5.9, 5.9 said nothing of their shooting)."""
    p = _d(q.get("power"))
    v = _float(p.get("bow")) if is_ranged(q) else None
    return _float(p.get("skill")) if v is None else v


def gain(rows: list, day: int, now: float | None, members: int, days: int) -> float | None:
    """Skill gained since the look at least `days` ago (None: too young, or others in the squad since)."""
    old = [r for r in rows if day - r[0] >= days]
    if now is None or not old or abs(old[-1][2] - members) > 1:
        return None
    return round(now - old[-1][1], 1)


def skill_line(s: dict, memory, cfg: dict) -> dict | None:
    """The month's journal line: every squad's skill, gain, rooms; the flat ones named."""
    if memory is None or not on(cfg, "gear_walk_on") or not _squads(s):
        return None
    m, now, day = gear_mem(memory), abs_tick(s), abs_tick(s) // TICKS_PER_DAY
    if isinstance(m.get("skill_said"), int) and 0 <= now - m["skill_said"] < 28 * TICKS_PER_DAY:
        return None
    m["skill_said"] = now
    from planner_squad_life import untrained
    out = []
    for q in _squads(s):
        k, v = str(q["id"]), None if _gone(s, q) else skill_of(q)
        idle, why = untrained(memory, q["id"], now)
        has, walk = squad_rooms(s, q)
        since = _d(m.get("bare")).get(k)
        out.append({"id": q["id"], "members": int(q["members"]), "skill": v,
                    "gain": gain(_looks(m, q), day, v, int(q["members"]), 84),
                    "rooms": has, "walks": len(walk),
                    "days_without": round((now - since) / TICKS_PER_DAY) if isinstance(since, int) else 0,
                    "untrained": idle, **({"why": why} if why else {}),
                    **({"ranged": True} if is_ranged(q) else {})})
    text = "; ".join(f"{r['id']}: skill {r['skill'] if r['skill'] is not None else '?'}"
                     + (f" ({r['gain']:+g} in a season)" if r["gain"] is not None else "")
                     + (f", {r['days_without']} days without a room to train in" if r["days_without"] else "")
                     + (f", not trained for {r['untrained']} days ({r.get('why')})" if r["untrained"] >= 7 else "")
                     for r in out)
    return {"kind": "army_skill", "squads": out, "text": f"the squads' training: {text}"}


def flat_squads(s, ctx, proposals, notes) -> None:
    """(works) On training, a room it can walk to, and no gain: said (the cause isn't the room)."""
    cfg, memory = ctx.cfg, ctx.memory
    if not on(cfg, "gear_walk_on") or memory is None:
        return
    m, day = gear_mem(memory), abs_tick(s) // TICKS_PER_DAY
    for q in _squads(s):
        v = skill_of(q)
        if v is None or v >= float(cfg.get("gear_skill_enough", 20)) or resting(q) or _gone(s, q) or not squad_rooms(s, q)[1]:
            continue
        days = int(cfg.get("gear_skill_flat_days", 56))
        got = gain(_looks(m, q), day, v, int(q["members"]), days)
        if got is not None and got <= 0:
            notes.append(f"{q.get('name') or 'squad ' + str(q['id'])} has a room to train in and learned nothing in "
                         f"{days} days (mean skill {v:g})")
