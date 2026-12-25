"""(0.110, split out of planner_missions) The missions' goals and words, the reserve that stays
home, the squads free to go, and what of the danger could not be read."""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import PLANNER_CONFIG, player_rules, _traits
from planner_messenger import on


# the goals in the order the AI prefers them (the contract's order)
MISSION_GOALS = ("rescue", "recover_artifact", "explore", "tribute", "raid", "pillage", "conquer")
OFFENSIVE_GOALS = ("tribute", "raid", "pillage", "conquer")    # can start a war: only at 'all', only vs the hostile
# the Rules switch `missions` -> the goals it allows
MISSION_LEVELS = {"off": (), "rescue": ("rescue", "recover_artifact"),
                  "explore": ("rescue", "recover_artifact", "explore"), "all": MISSION_GOALS}
MISSION_WORDS = {"rescue": "rescue", "recover_artifact": "recover an artifact", "explore": "explore",
                 "tribute": "demand tribute", "raid": "raid", "pillage": "pillage", "conquer": "conquer",
                 "make_contact": "make contact", "open_trade": "open trade", "improve_trade": "ask for more trade",
                 "request_peace": "offer peace"}
# (0.105.39 review) the switches as the Army tab names them (lua/gui/ai-overseer-rules.lua)
MISSIONS_SWITCH = 'the Army tab\'s "Missions to send out"'
SEND_SWITCH = 'the Army tab\'s "Send missions by the World screen"'
JOURNAL_MAX = 12          # mission journal entries waiting for the overseer at most
TRACK_MAX = 10            # missions followed at most (the report's controllers cap)


def _m(s: dict) -> dict:
    return _d(s.get("missions"))


from util import int_or_none as _int  # noqa: E402  (r6 c2) was a copy here


def allowed_goals(s: dict) -> tuple:
    """The goals the Rules switch `missions` allows."""
    return MISSION_LEVELS.get(player_rules(s)["missions"], ())


# --- the reserve and the squads -----------------------------------------------------

def _home_share(s: dict, cfg: dict) -> float:
    """The share of soldiers that stays home, from the Militarism slider
    (-100 .. 0 .. +100 -> mission_home_share_low .. _mid .. _high, linear;
    an Extreme slider past 100 counts as 100)."""
    m = _traits(s).get("militarism", 0)
    m = m if isinstance(m, (int, float)) and not isinstance(m, bool) else 0
    m = max(-100.0, min(100.0, float(m)))
    lo, mid, hi = cfg["mission_home_share_low"], cfg["mission_home_share_mid"], cfg["mission_home_share_high"]
    return mid + (lo - mid) * (-m / 100) if m < 0 else mid + (hi - mid) * (m / 100)


def _soldiers(s: dict) -> int:
    mil = _d(s.get("military"))
    n = _int(mil.get("soldiers"))
    if n is None:
        n = sum(_int(q.get("members")) or 0 for q in _l(mil.get("squads")) if isinstance(q, dict))
    return max(0, n)


def mission_reserve(s: dict, cfg: dict = PLANNER_CONFIG) -> int:
    """Soldiers that must stay home: max(the guard, ceil(soldiers x share)),
    the share from Militarism."""
    return max(int(cfg.get("guard_min_soldiers", 3)), math.ceil(_soldiers(s) * _home_share(s, cfg) - 1e-9))


def _away_squads(s: dict) -> dict:
    """The `missions` report's squads: id -> row."""
    return {q.get("id"): q for q in _l(_m(s).get("squads")) if isinstance(q, dict) and q.get("id") is not None}


def _squad_free(q: dict, away: dict) -> str | None:
    """None when a squad may go, else why not (words)."""
    members = _int(q.get("members")) or 0
    if members <= 0:
        return "no members"
    if q.get("id") not in away:
        return "not in the missions report"      # (0.105.39 review) where it is isn't known: not free
    a = _d(away.get(q.get("id")))
    if (_int(a.get("away")) or 0) > 0 or _int(a.get("controller")) is not None:
        return "away"
    if q.get("sheltering"):
        return "hiding"
    if q.get("kill_ids") or q.get("guarding"):
        return "in a fight or on guard"
    if (_int(q.get("orders")) or 0) > 0 or (_int(q.get("ai_orders")) or 0) > 0:
        return "on duty"
    if q.get("parched"):
        return "thirsty"
    armed = _d(q.get("power")).get("armed")
    # (0.105.48, K9) a member gone from the map (the missions report's `gone`:
    # left, sent away, no unit, and no mission) can't be armed: not counted
    gone = min(max(0, _int(a.get("gone")) or 0), members - 1)
    if _int(armed) is None or armed < members - gone:
        return "not all armed"
    return None


def armed_home(s: dict, without=()) -> int:
    """(0.110) Soldiers with a weapon who are at home and stay: no squad of `without`, none under a
    mission's controller (set up counts as gone), none away or off the map. What wasn't read counts as none."""
    rows, n = _away_squads(s), 0
    for q in _l(_d(s.get("military")).get("squads")):
        q = _d(q)
        a = _d(rows.get(q.get("id")))
        if q.get("id") in without or q.get("id") not in rows or _int(a.get("controller")) is not None:
            continue
        there = (_int(q.get("members")) or 0) - (_int(a.get("away")) or 0) - (_int(a.get("gone")) or 0)
        n += max(0, min(there, _int(_d(q.get("power")).get("armed")) or 0))
    return n


def sendable_squads(s: dict, cfg: dict = PLANNER_CONFIG, ignore_pets: bool = False) -> tuple[list, int, int]:
    """(squads, soldiers sent, reserve): whole squads that may go, the
    strongest first, while the soldiers left home stay at the reserve or
    more. Empty when fewer than `mission_min_soldiers` would go.
    (0.105.47, J17) A squad whose soldier's pet is held where the AI can't
    let it out (a cage, a chain, the player's zone) stays home (live 17:38:
    the squad waited at the map edge for its pets) unless ignore_pets."""
    from planner_raids import stuck_pets
    mil = _d(s.get("military"))
    squads = [q for q in _l(mil.get("squads")) if isinstance(q, dict) and q.get("id") is not None]
    away = _away_squads(s)
    reserve = mission_reserve(s, cfg)
    # (0.110) one on a squad's roll but gone from the map (left, sent away) guards nothing
    lost = {k: _int(_d(a).get("gone")) or 0 for k, a in away.items()}
    roll = {q["id"]: _int(q.get("members")) or 0 for q in squads}
    # (r3) a squad set up for a mission and still assembling is as good as away: all of it
    out_now = sum(max(_int(_d(a).get("away")) or 0,
                      roll.get(k, 0) - lost[k] if _int(_d(a).get("controller")) is not None else 0) for k, a in away.items())
    home = _soldiers(s) - out_now - sum(lost.values())
    free = [q for q in squads if _squad_free(q, away) is None
            and (ignore_pets or not stuck_pets(s, [q["id"]]))]
    # (0.106 missions) never more than a third of the army away, whatever the sliders say
    gone = out_now
    most = int(_soldiers(s) * float(cfg.get("missions_away_share", 1 / 3)) + 1e-9) if on("missions_away_cap", cfg) else 10 ** 6
    free.sort(key=lambda q: (-float(_d(q.get("power")).get("power") or 0), -(_int(q.get("members")) or 0),
                             q.get("id")))
    out, sent = [], 0
    for q in free:
        n = max(0, (_int(q.get("members")) or 0) - lost.get(q["id"], 0))
        # (0.110) and three of those who stay hold a weapon: recruits without one are no guard
        if home - sent - n >= reserve and gone + sent + n <= most \
                and armed_home(s, {x["id"] for x in out} | {q["id"]}) >= int(cfg.get("guard_min_soldiers", 3)):
            out.append(q)
            sent += n
    if sent < cfg["mission_min_soldiers"]:
        return [], 0, reserve
    return out, sent, reserve


_DANGER_SECTIONS = ("others_on_map", "world", "civ_alert")


def _unread_danger(s: dict) -> str:
    """(0.105.39 review) The sections a threat is read from that failed
    (in _errors, or still {"error": ...}): "" when all were read. A failed
    read is never taken for "no threat"."""
    errs = _d(s.get("_errors"))
    bad = [k for k in _DANGER_SECTIONS if k in errs or (isinstance(s.get(k), dict) and "error" in s[k])]
    return " and ".join(f"the {k.replace('_', ' ')} section" for k in bad)


def _seen(memory) -> dict:
    ms = getattr(memory, "missions_seen", None)
    if not isinstance(ms, dict):
        ms = {}
        memory.missions_seen = ms
    return ms
