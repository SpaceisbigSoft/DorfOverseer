"""planner_army_size (0.110, 1.8): an army the fort can afford.

The night of 24 Dec: 65 to 73 soldiers of about 101 adults for five years in all four
forts, 31 civilians holding every trade, 65% of the adults asked for by the slider alone.
The owner, 24 Dec 22:56: at least 45% of the adults stay workers, at Extreme Militarism too. (0.114) Now a share by the
fort's type, 30 to 60%: planner_fort_type.

  * the cap: the adults less the workers' share of them (planner_military_squads.civilian_cap);
    the training squad's volunteers are no workers either;
  * steady numbers: the wanted number swung (A: 52, 66, 52, 85, 56 within two years: a need, an
    enemy, a mission), each swing drafted a few and each return sent others home. Drafting goes
    by the lowest number of the last two weeks, sending home by the highest of the last four, so
    between the two nothing moves. A real danger's floor and the guard of 3 count at once; a
    slider moved starts afresh;
  * there within a season: a green squad the AI made (and only such) goes home whole, one in
    `gear_afford_squad_days`; the rest a few a week, out of the greenest squad first. Veterans go
    last, and only while the workers are under their floor;
  * who may be drafted: lua/ai-army.lua may_draft.
`gear_afford_on` False: as in 0.109.5 (the bridge is told: army_mode)."""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, is_ranged
from planner_gear_state import gear_mem, on

__all__ = ["CONFIG", "workers_floor", "held_numbers", "army_trim", "army_mode", "fill_first", "book_disband",
           "volunteers_room"]

CONFIG = {
    "gear_afford_on": True,            # (0.110 1.8) all of the above
    "gear_floor_by_type_on": True,     # (0.114) the workers' share and their leisure by the fort's sliders (planner_fort_type)
    "gear_afford_workers": 0.45,       # ...that switched off: this share in every fort
    "gear_workforce_on": True,         # (0.114) those off work are no workers either (planner_workforce)
    "gear_afford_margin": 3,           # soldiers over the number before any goes home...
    "gear_afford_week": 6,             # ...then this many a week
    "gear_afford_whole_on": True,      # a green squad home whole (off: a few men a week only)
    "gear_afford_squad_days": 14,      # a green squad home whole, one in so many days
    "gear_afford_stuck_days": 84,      # one the game kept (some of it): not asked again so long
    "gear_afford_green": 5.0,          # mean weapon skill under this: green
}
WEEK = 7 * TICKS_PER_DAY


def _n(v) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def workers_floor(s: dict, cfg: dict, adults: int, before: int) -> int:
    """Those kept out of the squads (`before`: the floor by the older settings): the workers' share, and (0.114) who is off
    work for the cure, in hospital or unfit."""
    if not on(cfg, "gear_afford_on"):
        return before
    mil = _d(s.get("military"))
    apart = max(0, (_n(mil.get("soldiers_all")) or 0) - (_n(mil.get("soldiers")) or 0))
    from planner_fort_type import workers_share
    from planner_workforce import held_off
    return max(before, math.ceil(adults * workers_share(s, cfg) - 1e-9) + apart + held_off(s, cfg))


def share_cap(s: dict, cfg: dict) -> int | None:
    """The most soldiers, a training squad's volunteers among them, that leave the workers their share of the
    adults (None: not read). Without `civilians_min`, which a small fort's guard may pass."""
    a = _n(_d(s.get("dwarves")).get("adults"))
    if not on(cfg, "gear_afford_on") or not a or a < 0:
        return None
    from planner_fort_type import workers_share
    from planner_recovery import soldiers_away
    a += soldiers_away(s)
    return a - math.ceil(a * workers_share(s, cfg) - 1e-9)


def danger_cap(s: dict, cfg: dict, floor: int) -> int:
    """(0.114) The soldiers a remembered danger asks for: a peaceful type's higher share of workers takes none of those the
    old share for every fort (`gear_afford_workers`) left it. Meant: under the type's own floor, for the danger alone; never
    under 30% at work (planner_fort_type.LOW)."""
    from planner_fort_type import by_type, workers_share
    old = workers_share(s, dict(cfg, gear_floor_by_type_on=False))
    if floor <= 0 or not by_type(cfg) or workers_share(s, cfg) <= old:
        return 0
    from planner_military_squads import civilian_cap
    return min(floor, civilian_cap(s, dict(cfg, gear_floor_by_type_on=False)) or 0)


def volunteers_room(s: dict, cfg: dict) -> int | None:
    """How many more may join the training squad before the workers are under their share (None: no bound).
    Its volunteers came on top of a full army, and as many soldiers were sent home for them."""
    from planner_workforce import all_off
    cap, mil = share_cap(s, cfg), _d(s.get("military"))
    have = _n(mil.get("soldiers_all"))
    have = _n(mil.get("soldiers")) if have is None else have
    return None if cap is None or have is None else max(0, cap - have - all_off(s, cfg))


def _steady_cap(s: dict, m: dict, cfg: dict, cap: int, now_off: int, steady: int) -> int:
    """`cap` as it would be with only those off work who have been so for weeks."""
    from planner_military_squads import civilian_cap
    share, mil = share_cap(s, cfg), _d(s.get("military"))
    plain = civilian_cap(s, dict(cfg, gear_workforce_on=False))
    if now_off <= steady or share is None or plain is None:
        return cap
    apart = max(0, (_n(mil.get("soldiers_all")) or 0) - (_n(mil.get("soldiers")) or 0))
    return max(cap, min(plain, share - apart - steady))


def held_numbers(s: dict, memory, cfg: dict, want: int, floor_: dict, cap: int | None) -> tuple[int, int]:
    """(the number to draft up to, the number to send home down to)."""
    if memory is None or not on(cfg, "gear_afford_on"):
        return want, want
    m, week = gear_mem(memory), abs_tick(s) // WEEK
    rows = [r for r in _l(m.get("wants")) if isinstance(r, list) and len(r) == 3 and week - 4 <= r[0] <= week]
    if rows and rows[-1][0] == week:
        rows[-1] = [week, min(rows[-1][1], want), max(rows[-1][2], want)]
    else:
        rows.append([week, want, want])
    m["wants"] = rows
    low = min(r[1] for r in rows if r[0] >= week - 2)
    if float(_d(floor_).get("real") or 0) > 0:
        low = max(low, int(floor_.get("soldiers") or 0))
    low = min(want, max(low, int(cfg.get("guard_min_soldiers", 3))))
    high = max(r[2] for r in rows)
    from planner_workforce import held_off, steady_off
    now_off = held_off(s, cfg)
    steady = steady_off(m, week, now_off)
    if cap is not None and now_off > steady:               # (0.114) a week's sick send nobody home
        full = _steady_cap(s, m, cfg, cap, now_off, steady)
        high, cap = max(high, min(full, want + now_off - steady) if want >= cap else high), full
    if cap is not None:
        high = max(want, min(high, cap))
    return low, high


def _trimmed(memory, now: int, days: float) -> int:
    from planner_squad_trim import trimmed_since
    return trimmed_since(memory, now, days)


def _skill(q: dict) -> float:
    """(0.118) A squad away on a raid reads skill 0 and power 0.0: not known, no recruits."""
    v = None if _d(q.get("power")).get("power") == 0 else _d(q.get("power")).get("skill")
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 99.0


def _green(s: dict, memory, cfg: dict, squads: list) -> list:
    """The green melee squads the AI itself made, the greenest first."""
    made = set(getattr(memory, "squads_made", None) or [])
    top = float(cfg.get("gear_afford_green", 5.0))
    rows = [q for q in squads if q.get("id") in made and q.get("ai_uniform") and int(q.get("members") or 0) > 0
            and not is_ranged(q) and not q.get("orders") and not q.get("training") and _skill(q) < top]
    return sorted(rows, key=lambda q: (_skill(q), -int(q["members"]), q["id"]))


def _bound(s: dict) -> set:
    """The squads with a mission, set out or still assembling: nobody leaves or joins them."""
    out = {r.get("id") for r in _l(_d(s.get("army")).get("squads")) if isinstance(r, dict) and r.get("mission")}
    return out | {r.get("id") for r in _l(_d(s.get("missions")).get("squads")) if isinstance(r, dict)
                  and (_n(r.get("controller")) is not None or (_n(r.get("away")) or 0) > 0)}


def _home_whole(s: dict, memory, cfg: dict, squads: list, over: int, now: int) -> tuple[dict, list] | None:
    """(the squad to send home whole, the squads that take its veterans)."""
    if not on(cfg, "gear_afford_whole_on"):
        return None
    t = gear_mem(memory).get("disbanded_at")
    if isinstance(t, int) and 0 <= now - t < float(cfg.get("gear_afford_squad_days", 14)) * TICKS_PER_DAY:
        return None
    rows = {r.get("id"): r for r in _l(_d(s.get("army")).get("squads")) if isinstance(r, dict)}
    bound = _bound(s)
    stuck, wait = _d(gear_mem(memory).get("stuck")), float(cfg.get("gear_afford_stuck_days", 84)) * TICKS_PER_DAY
    for q in _green(s, memory, cfg, squads):
        r, t = _d(rows.get(q["id"])), stuck.get(str(q["id"]))
        if (q["id"] in bound or r.get("office") != "MILITIA_CAPTAIN" or r.get("away") or r.get("here") != q["members"]
                or isinstance(t, int) and 0 <= now - t < wait):
            continue
        into = [x for x in squads if x.get("id") != q["id"] and x.get("id") not in bound and x.get("ai_uniform") and not is_ranged(x)
                and not x.get("orders") and not x.get("training") and x.get("leader")
                and 0 < int(x.get("members") or 0) < min(10, int(x.get("size") or 10))
                and _skill(x) >= float(cfg.get("gear_afford_green", 5.0))][:6]
        # only the veterans who find a place stay soldiers: the others count among those who go
        places = sum(min(10, int(x.get("size") or 10)) - int(x["members"]) for x in into)
        if int(q["members"]) - min(int(_n(r.get("vets")) or 0), places) <= over:
            return q, [x["id"] for x in into]
    return None


def army_trim(s: dict, memory, cfg: dict, have: int, want: int, squads: list, mil: dict, militarism: float,
              floor_: dict, any_reach: bool, berserk_now: bool, proposals: list, notes: list, tag: str = "") -> None:
    """`have` soldiers, `want` the held number: a green squad home whole, or a few men, or why none now."""
    over, now, cap = have - want, abs_tick(s), share_cap(s, cfg)
    if cap is not None:
        from planner_workforce import counted, steady_off
        if counted(cfg):
            cap -= steady_off(gear_mem(memory), now // WEEK)
        cap = max(0, cap - max(0, (_n(mil.get("soldiers_all")) or 0) - (_n(mil.get("soldiers")) or 0)))
    begun = _trimmed(memory, now, 28) > 0 or (cap is not None and have > cap)      # (the workers' share has no margin)
    if over <= 0 or (over <= int(cfg.get("gear_afford_margin", 3)) and not begun):
        return
    head = f"{have} soldiers, the fort wants {want}"
    from planner_squad_trim import green_left, hold_why, stood_long
    why = hold_why(s, memory, cfg, floor_, any_reach, berserk_now)
    if (why is None and s.get("civ_alert") is True and on(cfg, "gear_workforce_on")
            and not stood_long(s, memory, cfg)):
        why = "the alarm is on: no soldier goes home until it is over"
    if why is not None:
        if why:
            notes.append(f"{head}: {why}")
        return
    whole = _home_whole(s, memory, cfg, squads, over, now)
    if whole:
        q, into = whole
        act = {"type": "squad_trim", "count": int(q["members"]), "disband": q["id"], "most": over}
        if into:
            act["into"] = into
        proposals.append(Proposal("squad_trim", act,
                                  f"{head}{tag}: {q.get('name') or 'squad ' + str(q['id'])} (mean skill "
                                  f"{_skill(q):g}, the greenest the AI made) goes back to work whole, its veterans "
                                  "to the other squads", 5))
        return
    week = _trimmed(memory, now, 7)
    room = int(cfg.get("gear_afford_week", 6)) - week
    if room <= 0:
        notes.append(f"{head}: {week} sent home this week already: more next week")
        return
    act = {"type": "squad_trim", "count": min(over, int(cfg.get("max_trim_per_cycle", 2)), room)}
    veterans = militarism >= cfg["trim_veterans_militarism"]
    who = "the unhappiest and least skilled first"
    if veterans:
        green = _n(_d(s.get("army")).get("green"))                  # the bridge's own look; an older one: reckoned
        green = green_left(mil, cfg, have) if green is None else green
        act["longing_too"] = True
        if green is not None and green <= 0 and (cap is None or have <= cap):
            notes.append(f"{head}: all of them are veterans or squad leaders, and workers enough are left: they stay")
            return
        if green is not None and green <= 0:
            act.update(vets_last=True, veterans_stay=True, count=min(act["count"], have - cap))
            who = "only veterans are left and the workers are too few: the least skilled first"
        else:
            act["veterans_stay"] = True
            act["count"] = min(act["count"], act["count"] if green is None else green)
            who = "the least skilled first, the veterans and the crossbow squads kept"
    first = next(iter(_green(s, memory, cfg, squads)), None)
    if first:
        act["first"] = first["id"]
    proposals.append(Proposal("squad_trim", act, f"{head} (Militarism {int(militarism):+d}{tag}): {act['count']} go "
                              f"back to work, {who} ({week + act['count']} this week)", 5))


def fill_first(cfg: dict, open_: list) -> list:
    """The squads with room, those with men before one that was sent home whole."""
    if not on(cfg, "gear_afford_on"):
        return open_
    return sorted(open_, key=lambda r: int(r[0].get("members") or 0) == 0)


def book_disband(action: dict, reply: dict, memory, now) -> None:
    """(the feature's record hook)"""
    if (_d(action).get("type") != "squad_trim" or action.get("disband") is None or not isinstance(now, int)
            or action.get("dry_run") or _d(reply).get("dry_run") or memory is None):
        return
    m, sid, reply = gear_mem(memory), str(action["disband"]), _d(reply)
    if reply.get("ok") is True and not action.get("join"):      # (0.111: a squad of one joined to the others is no such step)
        m["disbanded_at"] = now                          # its men are home, or most of them: the pace goes by them
    if reply.get("kept") or (reply.get("ok") is False and not reply.get("rejected")):
        m["stuck"] = {k: t for k, t in _d(m.get("stuck")).items() if isinstance(t, int) and now - t < 336 * TICKS_PER_DAY}
        m["stuck"][sid] = now                            # its leader wouldn't go: no more asked of this one


def army_mode(s: dict, cfg: dict, proposals: list) -> None:
    """The bridge's side of the switch: the trades' best kept out of the draft."""
    has, want = _d(s.get("army")).get("trades"), on(cfg, "gear_afford_on")
    if isinstance(has, bool) and has != want:
        proposals.append(Proposal("army_mode", {"type": "army_mode", "trades": want},
                                  "the best at the fort's trades " + ("are" if want else "aren't") + " kept out of the "
                                  "draft: as the AI's settings have it", 2))
