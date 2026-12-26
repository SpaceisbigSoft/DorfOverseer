"""(0.113) A beast whose breath, dust or webs bar melee is INSIDE the fort: who goes where, and when it is fought.

Fort B, 28 Slate 258 (99 dwarves, 51 soldiers): Smoxspu's dust took 33 at one stair. 0.112 keeps the squads 25 tiles off and
then nothing is sent at it at all, and the civilians were told "no level holds you, stay where you are" with it among them:
the level was judged by drink and food for a long stay, and by the walk from a surface hatch it was nowhere near.

  short_shelter  (`beast_short_shelter_on`) such a beast ends in a day or two, one way or the other: nobody thirsts in that
                 time. So with no level that holds the civilians for a siege, the farthest one they reach before the BEAST
                 (its own walk, not the gates') is good for `beast_short_days`, with room to stand. A burrow only: no door
                 is locked, nobody is shut in. Then the ordinary rules again, for a day at least.
  strike         (`beast_waves_on`, OFF: it spends soldiers and no game has shown it) when waiting costs more than a fight:
                 somebody died since it came in, the civilians have no place away from it, it stands beside them, or a day
                 has gone. NOT everybody at once: tools/beast_inside_sim.py, held to B's own numbers, loses some 27 so (the
                 cloud touches all who crowd round, eight can strike at a time, one good blow ends it) and some 13-15 with
                 one full squad at a time, the best armed first, the next when half of that one is down. Not on a stair or
                 in a corridor while it can wait: there two or three reach it and all breathe the dust.

What the two know of the game: docs/beasts.md, "One comes up into the fort"."""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _int

__all__ = ["CONFIG", "plan_inside", "breathers_inside", "forget", "short_shelter", "strike", "striking", "waves"]

CONFIG = {
    "beast_short_shelter_on": True,
    "beast_short_days": 2.0,        # so long on a level without drink, at most
    "beast_short_rest_days": 1.0,   # and so long under the ordinary rules before the next such stay
    "beast_waves_on": False,
    "beast_wait_days": 1.0,         # nobody hurt and the civilians away: left alone so long
    "beast_near_tiles": 12,         # this near a dwarf it is as good as among them
    "beast_wave_min": 6,            # soldiers a wave: squads smaller than this go two together
    "beast_wave_room": 5,           # walkable tiles round it, of eight, for a fight; fewer is a corridor
}


def _cfg(cfg, key):
    v = (cfg or {}).get(key)
    return CONFIG[key] if v is None else v


def plan_inside(s: dict) -> dict:
    """{id: row} of the dangers the shelter plan finds on the fort's own ground. (The report's `layer` said "Cavern1" of
    Smoxspu while it stood in the stair among the squads: a level's name, not a place.)"""
    p = _d(s.get("shelter_plan"))
    if p.get("error") or p.get("danger") is not True:
        return {}
    return {t["id"]: t for t in _l(p.get("dangers")) if isinstance(t, dict) and t.get("inside") is True and t.get("id") is not None}


def breathers_inside(s: dict) -> dict:
    """{id: threat row} of the forgotten beasts inside that no melee squad may face."""
    from planner_beast_posture import bad_traits, line_beast
    from planner_inside_beast import beast_inside
    ins = plan_inside(s)
    return {t["id"]: t for t in _l(_d(s.get("others_on_map")).get("threats"))
            if isinstance(t, dict) and t.get("id") is not None and line_beast(t) and bad_traits(t)
            and t.get("can_reach_dwarves") is not False and (t["id"] in ins or beast_inside(s, t))}


def _rec(memory) -> dict:
    r = getattr(memory, "beast_strike", None) if memory is not None else None
    return r if isinstance(r, dict) else {}


def forget(s: dict, memory) -> None:
    """Dead, gone or down again: the next one in is a new one."""
    if "others_on_map" in _d(s.get("_errors")) or _d(s.get("others_on_map")).get("error"):
        return                      # (not read this cycle: nothing of it is known)
    rec = _rec(memory)
    if not rec:
        return
    here = {str(i) for i in breathers_inside(s)}
    if not here:
        memory.beast_strike = {}
        return
    memory.beast_strike = {k: {i: v for i, v in _d(m).items() if i in here} if k in ("began", "wave") else m for k, m in rec.items()}


# --- the civilians ---------------------------------------------------------------------------------

def _margin(c: dict) -> int | None:
    """How much sooner the civilians are there than the beast; None: not to be used."""
    n = _int(c.get("civ_reached")) or 0
    if n <= 0 or 10 * (_int(c.get("civ_exposed")) or 0) > n:        # more than one in ten would pass it
        return None
    d, walk = _int(c.get("d_inside")), _int(c.get("civ_p90"))
    return 10 ** 6 if d is None else d - (walk or 0)


def _short_levels(plan: dict, cfg: dict, civs: int, ban: set) -> dict | None:
    gap = int(cfg.get("shelter_pick_margin", 5))
    ok = [(_margin(c), c) for c in _l(plan.get("candidates")) if isinstance(c, dict) and _int(c.get("z")) is not None and c["z"] not in ban]
    # (a barracks' level last: the squads wait out of the breath there, and never on the civilians' own level)
    bars = {b.get("z") for b in _l(plan.get("barracks")) if isinstance(b, dict) and b.get("walkable")}
    ok = sorted(((m, c) for m, c in ok if m is not None and m >= gap),
                key=lambda x: (x[1]["z"] in bars, -x[0], -(_int(x[1].get("tiles")) or 0)))
    for m, main in ok:
        got, room = [main["z"]], _int(main.get("tiles")) or 0
        for _m, c in sorted(ok, key=lambda x: abs(x[1]["z"] - main["z"])):
            if room >= civs or len(got) >= int(cfg.get("shelter_pick_max_levels", 3)):
                break
            if c is not main and abs(c["z"] - main["z"]) <= 2 and (c["z"] not in bars or main["z"] in bars):
                got.append(c["z"])
                room += _int(c.get("tiles")) or 0
        if room >= civs:
            return {"levels": sorted(got), "margin": m, "tiles": room, "walk": _int(main.get("civ_p90")), "beast": _int(main.get("d_inside"))}
    return None


def short_shelter(s: dict, cfg: dict, plan: dict, proposals: list, notes: list, memory) -> bool:
    """The civilians on a level away from it for a day or two. True: this rule has the shelter in hand (planner_shelter's
    ordinary choice waits); False: nothing of it is needed, wanted or possible."""
    if memory is None:
        return False
    from planner_core import TICKS_PER_DAY, Proposal, abs_tick
    from planner_shelter import _levels, _needs, _shortfalls, choose_shelter, shelter_supplies
    beasts, now = breathers_inside(s), abs_tick(s)
    rec = _rec(memory)
    if not beasts or not _cfg(cfg, "beast_short_shelter_on"):
        return False
    ins = plan_inside(s)
    # only where each beast's own walk was measured (the plan walked with it inside)
    if (_int(plan.get("intruders_walked")) or 0) < len([i for i in beasts if i in ins]) or not any(i in ins for i in beasts):
        return False
    cur = _levels(_d(plan.get("current")).get("levels"))
    civs = _int(plan.get("civilians")) or 0
    near = [t for i, t in ins.items() if i in beasts]
    flee = int(cfg.get("shelter_flee_tiles", 20))
    close = [t for t in ins.values() if _int(t.get("to_shelter")) is not None and t["to_shelter"] <= flee]
    have = _d(rec.get("short"))
    since = _int(have.get("since"))
    if since is not None and now >= since:
        age = (now - since) / TICKS_PER_DAY
        most = float(_cfg(cfg, "beast_short_days"))
        if age >= most + float(_cfg(cfg, "beast_short_rest_days")):
            have = {}
        elif age >= most:
            if cur and cur == _levels(have.get("levels")):
                notes.append(f"the civilians have been {age:.1f} days on a level without drink: the shelter by the ordinary rules again")
            return False
        elif cur and cur == _levels(have.get("levels")) and not close:
            notes.append(f"the civilians stay on level{'s' if len(cur) > 1 else ''} {', '.join(map(str, cur))}, away from the "
                         f"beast, {most - age:.1f} days more at most (no drink there)")
            return True
    else:
        have = {}
    if cur and not close and not have:
        sup = shelter_supplies(plan, cur)
        if sup is None or not _shortfalls(sup["tiles"], sup["drink"], sup["wells"], sup["food"], _needs(civs, cfg)):
            return False            # a picked shelter that holds them, the beast not near it
    zs = {_int(t.get("z")) for t in [*near, *close]} - {None}       # (0.113 review: any danger beside the shelter, not the beasts alone)
    full = choose_shelter(plan, cfg, exclude={z + d for z in zs for d in (-1, 0, 1)}, citizens=civs)
    if full and full["safe"] and full["livable"] and full["drink"]:
        return False                # one for a long stay: planner_shelter's
    pick = (_short_levels(plan, cfg, civs, {z + d for z in zs for d in (-1, 0, 1)} | (set(cur) if close else set()))
            or _short_levels(plan, cfg, civs, zs | (set(cur) if close else set())))
    if not pick or pick["levels"] == cur:
        return False
    name = near[0].get("name") or "the beast"
    lv = f"level{'s' if len(pick['levels']) > 1 else ''} {', '.join(map(str, pick['levels']))}"
    far = "it can't walk there" if pick["beast"] is None else f"its walk there is {pick['beast']}, theirs {pick['walk']} (90%)"
    why = f"{name} is inside the fort and its breath kills: the civilians go to {lv} at once ({far}; no drink for a long stay, {float(_cfg(cfg, 'beast_short_days')):g} days at most)"
    proposals.append(Proposal("shelter_flee", {"type": "shelter_pick", "levels": pick["levels"], "why": why[:200]}, why, 0))
    again = _int(have.get("asked")) is not None and pick["levels"] == _levels(have.get("levels"))      # (told before, and not there: no news)
    memory.beast_strike = {**rec, "short": {"since": have.get("since", now), "levels": pick["levels"], "asked": have["asked"] if again else now}}
    return True


# --- the soldiers ----------------------------------------------------------------------------------

def _worth(q: dict) -> float:
    p, n = _d(q.get("power")), max(1, _int(q.get("members")) or 0)
    cover = p.get("coverage")
    cover = float(cover) if isinstance(cover, (int, float)) and not isinstance(cover, bool) else 1.0
    return float(p.get("melee_power") or p.get("power") or 0) / n * max(0.1, cover)


def waves(squads: list, least: int) -> list:
    """The melee squads in the order they go, the best armed and trained a head first; small ones two together."""
    out: list = []
    for q in sorted(squads, key=lambda q: (-_worth(q), str(q.get("id")))):
        if out and sum(_int(x.get("members")) or 0 for x in out[-1]) < least:
            out[-1].append(q)
        else:
            out.append([q])
    return out


def _short_now(s: dict, rec: dict) -> bool:
    """Are the civilians on the short stay's levels as the bridge has them, or told to go there in this very cycle?"""
    from planner_core import abs_tick
    from planner_shelter import _levels
    short = _d(rec.get("short"))
    lv = _levels(short.get("levels"))
    return bool(lv) and (_int(short.get("asked")) == abs_tick(s) or lv == _levels(_d(_d(s.get("shelter_plan")).get("current")).get("levels")))


def _why_now(s: dict, memory, cfg: dict, t: dict, since: int) -> str:
    """Why waiting costs more than a fight ("" while it doesn't)."""
    from planner_core import TICKS_PER_DAY, abs_tick
    from planner_inside_beast import no_refuge
    now = abs_tick(s)
    rec = _rec(memory)
    was, n = _int(_d(_d(rec.get("began")).get(str(t.get("id")))).get("citizens")), _int(_d(s.get("dwarves")).get("total"))
    if was is not None and n is not None and n < was:
        return f"{was - n} of the fort's died since it came in"
    d = t.get("distance_to_nearest_dwarf")
    if isinstance(d, (int, float)) and not isinstance(d, bool) and d <= int(_cfg(cfg, "beast_near_tiles")):
        return f"it is {d:g} tiles from the nearest dwarf"
    if not _short_now(s, rec) and no_refuge(s, cfg, memory):
        return "the civilians have no place away from it"
    days = (now - since) / TICKS_PER_DAY
    if days >= float(_cfg(cfg, "beast_wait_days")):
        return f"it has been inside {days:.1f} days"
    return ""


def _narrow(s: dict, t: dict, cfg: dict) -> str:
    """Where it stands, when few could reach it there ("" in the open, or not told by the bridge)."""
    row = _d(plan_inside(s).get(t.get("id")))
    if row.get("stair") is True:
        return "it is on a stair"
    r = _int(row.get("room"))
    return f"only {r} of the 8 tiles round it are free" if r is not None and r < int(_cfg(cfg, "beast_wave_room")) else ""


def striking(q: dict, memory, cfg: dict | None = None) -> bool:
    """A squad of the wave now on the beast: no other rule calls it to a barracks (planner_army)."""
    if cfg is not None and not _cfg(cfg, "beast_waves_on"):
        return False                             # (0.114 review) switched off: the last wave's book holds nobody
    kill = {x for x in _l(q.get("kill_ids")) if isinstance(x, int)}
    return any(q.get("id") in _l(_d(w).get("squads")) and (w.get("beast") in kill or w.get("fresh") is True)
               for w in _d(_rec(memory).get("wave")).values())


def strike(s: dict, memory, cfg: dict, t: dict, since: int, squads: list, ordered: set, proposals: list, notes: list) -> bool:
    """One wave at the beast, the next when half of it is down. True: the squads are on it or going."""
    if not _cfg(cfg, "beast_waves_on") or memory is None:
        return False
    from planner_core import Proposal, abs_tick, can_fight
    from planner_matchup import shoots
    i, rec, now = t.get("id"), dict(_rec(memory)), abs_tick(s)
    name = t.get("name") or "the beast"
    began, going, k = dict(_d(rec.get("began"))), dict(_d(rec.get("wave"))), str(i)       # (by beast: two may be in at once)
    if _int(_d(began.get(k)).get("since")) != since:       # new, or this one in again
        began[k] = {"since": since, "citizens": _int(_d(s.get("dwarves")).get("total"))}
        going.pop(k, None)
    rec["began"], rec["wave"] = began, going
    memory.beast_strike = rec
    others = {x for j, w in going.items() if j != k for x in _l(_d(w).get("squads"))}
    able = [q for q in squads if isinstance(q, dict) and not shoots(q) and (_int(q.get("members")) or 0) > 0
            and not int(q.get("orders") or 0) > int(q.get("ai_orders") or 0)]
    by = {q.get("id"): q for q in able}
    wave = _d(going.get(k))
    out = [by[x] for x in _l(wave.get("squads")) if x in by] if wave.get("beast") == i else []
    left = sum(_int(q.get("members")) or 0 for q in out)
    if out and 2 * left > (_int(wave.get("went")) or 0):
        ordered.update(q["id"] for q in out)
        off = [q for q in out if i not in _l(q.get("kill_ids"))]
        if off and now - (_int(wave.get("asked")) or 0) >= 100:
            for q in off:
                proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": [i]},
                                          f"{name}: {q.get('name') or 'the squad'} is to be on it and is not: sent again", 0))
            going[k] = {**wave, "asked": now, "fresh": True}
            return True
        going[k] = {**wave, "fresh": bool(off)}      # (the order went a moment ago: not seen in the report yet)
        notes.append(f"{name}: a wave of {wave.get('went')} is on it, {left} still standing; the others wait out of its breath")
        return True
    why = "" if out else _why_now(s, memory, cfg, t, since)
    if wave.get("beast") == i and not why:
        why = f"{(_int(wave.get('went')) or 0) - left} of the last wave's {wave.get('went')} are down"
    if not why:
        notes.append(f"{name} is inside the fort: nobody hurt and the civilians away from it, so nobody is sent yet "
                     f"({float(_cfg(cfg, 'beast_wait_days')):g} day(s) at most)")
        return False
    tight = _narrow(s, t, cfg)
    if tight and not out and why.startswith("it has been"):
        notes.append(f"{name}: {why}, but {tight}: a fight there is a squad in its cloud and two at its throat; waited for till it moves")
        return False
    fresh = [q for q in able if can_fight(q, cfg) and q["id"] not in ordered and q["id"] not in others and q not in out]
    line = waves(fresh, int(_cfg(cfg, "beast_wave_min")))
    if not line:
        notes.append(f"{name}: {why}, and no melee squad is left to send")
        for q in out:
            ordered.add(q["id"])
        return bool(out)
    go = line[0]
    went = left + sum(_int(q.get("members")) or 0 for q in go)
    for q in go:
        proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": [i]},
                                  f"{name}: {why}. Waiting costs more than a fight: {q.get('name') or 'the squad'} goes, the best armed "
                                  f"first ({q.get('members')} soldiers); {len(line) - 1} more wave(s) wait out of its breath", 0))
    ids = [q["id"] for q in go] + [q["id"] for q in out]
    ordered.update(ids)
    going[k] = {"beast": i, "squads": ids, "went": went, "tick": now, "asked": now, "fresh": True, "n": (_int(wave.get("n")) or 0) + 1}
    notes.append(f"{name}: wave {going[k]['n']} goes ({why})")
    return True
