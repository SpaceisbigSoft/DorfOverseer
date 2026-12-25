"""(0.110) The squads' trips taken in turn, and the errands beyond pillage.

Four War-holds, six years each (24 Dec 2026): "Raid" asked 66 times of Findkiss, where DF's
Mission details offers only "Explore" (its New mission says "No civilized population"), and one
camp of 5 people pillaged 54 times, with 25 other sites in reach. So:

  missions_turns_on (1.13)
    * a site whose Mission details was read and has no such row is never asked for it again (book
      `never`), unless somebody else has taken it over; one whose row merely wasn't read rests 28
      days, then longer; either holds up only that site, not the goal;
    * no site is gone to more than missions_trips_a_year times a year, and of the sites left the one gone
      to least comes first;
    * a people the fort hasn't met whose sites are towns, halls or retreats (they send caravans)
      is left alone: 12 raids hit such a kingdom before its first caravan came.
  missions_errands_on (4.3)
    * a site that offers only "Explore" is explored, once; a ruin once in missions_explore_again_years;
    * a hostile site already hit is asked for tribute on its next turn, then pillaged;
    * a rescue or an artifact by DF's own lists (lua/ai-mission-send-errands.lua); no artifact
      from a people at peace; one peaceful errand a season;
    * the messenger's errands (planner_messenger.envoy_plan), one try a month.

The book: memory.missions_seen["turns"] = {hits: {site: [[tick, goal]]}, never: {site: {goals, at,
owner, offers}}, miss: {"site:goal": [n, tick]}, explored: {site: tick}, last: {goal: tick},
failed: {"goal:id": [n, tick]}, setup: {controller: [site, goal, tick]}}; a trip counts (hits, explored)
once somebody set out for it, not when it was set up. note_turns writes it, all else reads.
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick
from planner_messenger import on
from util import int_or_none as _int

__all__ = ["note_turns", "turns_book", "refused_here", "rested", "hits_of", "passed_over", "explore_targets",
           "may_trade", "turn_goals", "not_offered", "own_stop", "target_key", "times_failed", "BOOK_MAX"]

BOOK_MAX = 80
WAR_GOALS = ("tribute", "raid", "pillage", "conquer")
TRADING_SITES = ("Town", "Hamlet", "ForestRetreat", "MountainHalls")
MISS_REST_DAYS = 28                   # the goal's word not read at a site (a half-drawn panel, or no such row): this long...
MISS_REST_MAX = 336                   # ...three times longer each time, up to this
SETUP_DAYS = 28                       # a mission set up, gone from the list and never seen to leave: forgotten after this
TARGET_REST_DAYS = 84                 # a person or artifact DF's list lacks, or that DF places elsewhere than was judged
UNLISTED = ("not_listed", "other_site")
TARGET_GOALS = {"rescue": "hf_id", "recover_artifact": "artifact_id"}


def turns_book(memory) -> dict:
    ms = getattr(memory, "missions_seen", None) if memory is not None else None
    return _d(_d(ms).get("turns"))


def not_offered(o: dict) -> bool:
    """A run DF's Mission details stopped for want of the goal's own row."""
    o = _d(o)
    return o.get("step") == "intent" and o.get("reason") in ("not_offered", "not_found")


def target_key(goal, row) -> str | None:
    """"rescue:6012": the person or artifact an errand is for (a target's row or a run's outcome)."""
    n = _int(_d(row).get(TARGET_GOALS.get(goal, "")))
    return None if n is None else f"{goal}:{n}"


def own_stop(o: dict, cfg) -> bool:
    """A stop that says something of its site or its target alone, and that note_turns books there:
    it never holds up the whole goal."""
    o = _d(o)
    if _int(o.get("tick")) is None:
        return False
    if on("missions_turns_on", cfg) and o.get("goal") in WAR_GOALS and not_offered(o) and _int(o.get("site_id")) is not None:
        return True
    if on("missions_errands_on", cfg) and o.get("goal") == "explore" and not_offered(o) and _int(o.get("site_id")) is not None:
        return True                                  # (0.112) one site without "Explore" held up every exploration
    return (on("missions_errands_on", cfg) and o.get("reason") in UNLISTED
            and target_key(o.get("goal"), o) is not None)


def _owner_now(s: dict, sid: int):
    for r in _l(_d(_d(s.get("missions")).get("raid_sites")).get("rows")):
        if _d(r).get("site_id") == sid:
            n = _int(_d(r).get("owner_id"))
            return -1 if n is None else n            # listed and nobody's: somebody may settle there later
    return None


def _trim(d: dict, at) -> None:
    for k in sorted(d, key=lambda k: at(d[k]))[:max(0, len(d) - BOOK_MAX)]:
        del d[k]


def _went(b: dict, site: str, goal: str, t: int) -> None:
    h = b["hits"].setdefault(site, [])
    h.append([t, goal])
    del h[:-12]
    if goal == "explore":
        b["explored"][site] = t


def note_turns(s: dict, memory, cfg=None) -> None:
    """Each goal's last run booked once, by its tick (note_cycle)."""
    if memory is None:
        return
    ms = getattr(memory, "missions_seen", None)
    if not isinstance(ms, dict):
        ms = memory.missions_seen = {}
    b = ms.get("turns")
    if not isinstance(b, dict):
        b = ms["turns"] = {}
    for k in ("hits", "never", "miss", "explored", "last", "failed", "setup"):
        if not isinstance(b.get(k), dict):
            b[k] = {}
    now = abs_tick(s)
    send = _d(_d(s.get("missions")).get("send"))
    one = _d(send.get("last"))
    for g, o in (_d(send.get("last_by_goal")) or {str(one.get("goal")): one}).items():
        o = _d(o)
        sid, t, g = _int(o.get("site_id")), _int(o.get("tick")), str(o.get("goal") or g)
        if sid is None or t is None or t > now or b["last"].get(g) == t:
            continue                                 # (booked once: a refusal is not told again to a new owner)
        b["last"][g] = t
        k, who = str(sid), target_key(g, o)
        if g == "explore" and o.get("instead") in WAR_GOALS:      # (0.113) the attack asked for had no row there
            e = _d(b["never"].get(k))
            b["never"][k] = {"at": t, "owner": _owner_now(s, sid), "goals": sorted({o["instead"], *_l(e.get("goals"))}), "offers": "EXPLORE"}
        if o.get("result") == "sent":
            if g in WAR_GOALS + ("explore", "rescue", "recover_artifact"):
                if _int(o.get("sent_ac")) is None:   # (an older bridge doesn't say which mission it made)
                    _went(b, k, g, t)
                else:
                    b["setup"][str(o["sent_ac"])] = [k, g, t]
            b["miss"].pop(f"{k}:{g}", None)
            b["failed"].pop(who, None)
        elif g in WAR_GOALS + ("explore",) and not_offered(o):
            m = b["miss"].get(f"{k}:{g}")
            b["miss"][f"{k}:{g}"] = [(m[0] if isinstance(m, list) and len(m) == 2 else 0) + 1, t]
            if o.get("reason") == "not_offered":     # the panel read, and no such row on it
                e = _d(b["never"].get(k))
                b["never"][k] = {"at": t, "owner": _owner_now(s, sid), "goals": sorted({g, *_l(e.get("goals"))}),
                                 "offers": o.get("offers") or e.get("offers")}
        elif who and (o.get("reason") in UNLISTED or o.get("step") == "pick"):
            m = b["failed"].get(who)
            b["failed"][who] = [(m[0] if isinstance(m, list) and len(m) == 2 else 0) + 1, t]
    listed = {str(_d(c).get("id")): _d(c) for c in _l(_d(s.get("missions")).get("controllers"))}
    left = _d(ms.get("departed"))
    for ac, (k, g, t) in list(b["setup"].items()):
        c = listed.get(ac, {})
        if ac in left or c.get("departed") is True or (_int(c.get("away")) or 0) > 0:
            _went(b, k, g, t)
            del b["setup"][ac]
        elif not 0 <= now - t < SETUP_DAYS * TICKS_PER_DAY:
            del b["setup"][ac]                       # nobody ever left for it, still on DF's list or not (r3)
    for k in list(b["never"]):                       # taken over by somebody since: it may be asked again
        was, is_ = _d(b["never"][k]).get("owner"), _owner_now(s, int(k))
        if was is not None and is_ is not None and was != is_:
            del b["never"][k]
            for m in [m for m in b["miss"] if m.startswith(k + ":")]:
                del b["miss"][m]
            for book in (_d(ms.get("unavailable")), _d(ms.get("absent"))):      # (r3) "goal:site" (planner_missions_stops)
                for m in [m for m in book if str(m).partition(":")[2] == k]:
                    del book[m]
    _trim(b["hits"], lambda h: h[-1][0])
    _trim(b["never"], lambda e: _d(e).get("at") or 0)
    _trim(b["miss"], lambda m: m[1])
    _trim(b["failed"], lambda m: m[1])
    _trim(b["explored"], lambda t: t)


def refused_here(s: dict, site_id, memory, goal: str = "raid") -> bool:
    """DF offers no such mission at this site (for good), or its row wasn't read there lately. A site
    without "Raid", or with "Explore" alone, is refused for every attack."""
    b = turns_book(memory)
    e = _d(_d(b.get("never")).get(str(site_id)))
    asked = {"raid", goal}
    if goal == "explore":                            # (0.112) its own row alone counts
        asked = {goal}
    elif e.get("offers") == "EXPLORE":
        return True
    if asked & set(_l(e.get("goals"))):
        return True
    for g in asked:
        m = _d(b.get("miss")).get(f"{site_id}:{g}")
        if isinstance(m, list) and len(m) == 2:
            rest = min(MISS_REST_MAX, MISS_REST_DAYS * 3 ** max(0, min(9, m[0] - 1)))
            if 0 <= abs_tick(s) - m[1] < rest * TICKS_PER_DAY:
                return True
    return False


def times_failed(s: dict, t: dict, memory) -> tuple:
    """(runs for this person or artifact that stopped at DF's list, the last one's tick)."""
    m = _d(turns_book(memory).get("failed")).get(target_key(_d(t).get("goal"), t))
    return tuple(m) if isinstance(m, list) and len(m) == 2 else (0, None)


def hits_of(s: dict, site_id, memory, years: float) -> list:
    now = abs_tick(s)
    return [h for h in _l(_d(turns_book(memory).get("hits")).get(str(site_id)))
            if isinstance(h, list) and len(h) == 2 and 0 <= now - h[0] < years * TICKS_PER_YEAR]


def rested(s: dict, site_id, memory, cfg: dict) -> bool:
    """Gone to fewer than missions_trips_a_year times in the last year."""
    return len(hits_of(s, site_id, memory, 1)) < int(cfg.get("missions_trips_a_year", 2))


def may_trade(r: dict) -> bool:
    """A people not met yet, not hostile, whose site is one that sends caravans."""
    return (_d(r).get("relation") in ("NoContact", None, "unknown") and str(r.get("type") or "") in TRADING_SITES
            and not (r.get("hostile") or r.get("at_war") or r.get("bandit")))


def _errand_wait(s: dict, memory, cfg: dict) -> bool:
    """A peaceful errand of the squads went out this season."""
    now, days = abs_tick(s), int(cfg.get("missions_errand_days", 84))
    for h in _d(turns_book(memory).get("hits")).values():
        for t, g in [x for x in _l(h) if isinstance(x, list) and len(x) == 2]:
            if g in ("explore", "recover_artifact") and 0 <= now - t < days * TICKS_PER_DAY:
                return True
    return False


def passed_over(s: dict, t: dict, memory, cfg: dict) -> bool:
    """This target is not to be gone to now, by the book."""
    goal, sid = t.get("goal"), t.get("site_id")
    book = _d(turns_book(memory).get("setup"))
    if (on("missions_turns_on", cfg) or on("missions_errands_on", cfg)) and any(v[0] == str(sid) for v in book.values()):
        return True                                  # one is set up for it, and hasn't been seen to leave yet
    if on("missions_turns_on", cfg):
        if goal in WAR_GOALS and refused_here(s, sid, memory, goal):
            return True
        if not rested(s, sid, memory, cfg):
            return True
    from planner_mission_outcomes import rests
    if rests(s, t, memory, cfg):
        return True                                  # (0.112) it cost dear, brought nothing, or soured them
    if on("missions_errands_on", cfg):
        if goal == "explore":
            if refused_here(s, sid, memory, "explore"):
                return True
            at = _int(_d(turns_book(memory).get("explored")).get(str(sid)))
            if at is not None and 0 <= abs_tick(s) - at < int(cfg.get("missions_explore_again_years", 10)) * TICKS_PER_YEAR:
                return True
        if goal in ("explore", "recover_artifact") and _errand_wait(s, memory, cfg):
            return True
        at = times_failed(s, t, memory)[1]
        if at is not None and 0 <= abs_tick(s) - at < TARGET_REST_DAYS * TICKS_PER_DAY:
            return True                              # this one rests: the next on the list may be tried
        if goal == "recover_artifact":
            from planner_raids import _at_peace
            if _at_peace(s, t):
                return True                          # taking it would be an attack on them
    return False


def _folkless(s: dict, r: dict, cfg: dict) -> bool:
    """(0.112) The bridge counted who lives there (lua/ai-raids.lua site_folk) and nobody civilized does: Findkiss was
    asked for a raid 66 times in four forts, and once more in each game of 0.110, before it could be explored."""
    if r.get("folk") != 0 or not (_int(r.get("pop")) or 0) > 0 or may_trade(r):
        return False
    d = _int(r.get("dist"))
    if d is None or d > int(cfg.get("missions_explore_tiles", 40)):
        return False
    from planner_raids import _at_peace
    return not _at_peace(s, r)


def explore_targets(s: dict, memory, cfg: dict) -> list:
    """The sites DF offered nothing but "Explore" at, as targets."""
    if not on("missions_errands_on", cfg):
        return []
    never, out = _d(turns_book(memory).get("never")), []
    for r in _l(_d(_d(s.get("missions")).get("raid_sites")).get("rows")):
        r = _d(r)
        e = _d(never.get(str(r.get("site_id"))))
        why = "DF offers only Explore there: nobody civilized lives in it" if e.get("offers") == "EXPLORE" else None
        if why is None and on("missions_explore_folk_on", cfg) and _folkless(s, r, cfg):
            why = "none of those living there can speak: DF offers Explore there, and no raid"      # (0.112)
        if why:
            out.append({**{k: r.get(k) for k in ("site_id", "site", "dist", "civ", "civ_id", "type", "pop")},
                        "goal": "explore", "why": why})
    return out


def turn_goals(s: dict, rows: list, memory, cfg: dict, allowed) -> list:
    """The aggressive fort's candidates, the site gone to least in three years first (else as they
    stand); one row a hostile site, its goal by turns: raid, tribute, pillage."""
    seen, out = set(), []
    for r in rows:
        sid = r.get("site_id")
        if sid in seen:
            continue
        seen.add(sid)
        n = len(hits_of(s, sid, memory, 3))
        if r.get("hostile") or r.get("at_war") or r.get("relation") in ("TotalWar", "Skirmishing"):
            from planner_mission_outcomes import rests
            from planner_missions_stops import _stopped
            turns = [g for g in ("raid", "tribute", "pillage") if g in allowed
                     and (g != "tribute" or on("missions_errands_on", cfg))
                     and not refused_here(s, sid, memory, g)
                     and not (g == "tribute" and rests(s, {**r, "goal": g}, memory, cfg))
                     and _d(_stopped(s, g, cfg)).get("step") != "intent"]      # (its row alone failed: the next goal)
            if turns:                                # the one after the last goal it was gone to for
                past = [h[1] for h in hits_of(s, sid, memory, 10 ** 4) if h[1] in turns]
                r = {**r, "goal": turns[(turns.index(past[-1]) + 1) % len(turns)] if past else turns[0]}
        if n:
            r = {**r, "why": f"{r.get('why')}; gone to {n} time(s) in three years"}
        out.append((n, r))
    out.sort(key=lambda x: x[0])                    # stable: the policy's own order within each count
    return [r for _, r in out]


def turns_words(rows: list) -> str:
    return ", ".join(game_text(r.get("site") or f"site {r.get('site_id')}", 30) for r in rows[:3])
