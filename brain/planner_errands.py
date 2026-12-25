"""(0.110) The squads' trips taken in turn, and the errands beyond pillage.

Four War-holds, six years each (24 Dec 2026): "Raid" asked 66 times of Findkiss, where DF's
Mission details offers only "Explore" (its New mission says "No civilized population"), and one
camp of 5 people pillaged 54 times, with 25 other sites in reach. So:

  missions_turns_on (1.13)
    * a site whose Mission details has no such row is never asked for a raid, pillage, tribute or
      conquest again (book `never`), unless somebody else has taken it over; the refusal holds up
      only that site, not the goal;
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

The book: memory.missions_seen["turns"] = {hits: {site: [[tick, goal]]}, never: {site: {at, owner,
offers}}, miss: {site: [n, tick]}, explored: {site: tick}}; note_turns writes it, all else reads.
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick
from planner_messenger import on
from util import int_or_none as _int

__all__ = ["note_turns", "turns_book", "refused_here", "rested", "hits_of", "passed_over", "explore_targets",
           "may_trade", "turn_goals", "not_offered", "BOOK_MAX"]

BOOK_MAX = 80
WAR_GOALS = ("tribute", "raid", "pillage", "conquer")
TRADING_SITES = ("Town", "Hamlet", "ForestRetreat", "MountainHalls")
MISSES_NEVER = 2                      # an older bridge's "not on the screen" (it can't tell a half-drawn panel)
MISS_REST_DAYS = 28


def turns_book(memory) -> dict:
    ms = getattr(memory, "missions_seen", None) if memory is not None else None
    return _d(_d(ms).get("turns"))


def not_offered(o: dict) -> bool:
    """A run DF's Mission details stopped for want of the goal's own row."""
    o = _d(o)
    return o.get("step") == "intent" and o.get("reason") in ("not_offered", "not_found")


def _owner_now(s: dict, sid: int):
    for r in _l(_d(_d(s.get("missions")).get("raid_sites")).get("rows")):
        if _d(r).get("site_id") == sid:
            return _int(_d(r).get("owner_id"))
    return None


def _trim(d: dict, at) -> None:
    for k in sorted(d, key=lambda k: at(d[k]))[:max(0, len(d) - BOOK_MAX)]:
        del d[k]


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
    for k in ("hits", "never", "miss", "explored"):
        if not isinstance(b.get(k), dict):
            b[k] = {}
    now = abs_tick(s)
    send = _d(_d(s.get("missions")).get("send"))
    for g, o in _d(send.get("last_by_goal")).items():
        o = _d(o)
        sid, t, g = _int(o.get("site_id")), _int(o.get("tick")), str(o.get("goal") or g)
        if sid is None or t is None or t > now:
            continue
        k = str(sid)
        if o.get("result") == "sent" and g in WAR_GOALS + ("explore", "rescue", "recover_artifact"):
            h = b["hits"].setdefault(k, [])
            if [t, g] not in h:
                h.append([t, g])
                del h[:-12]
            if g == "explore":
                b["explored"][k] = t
        elif g in WAR_GOALS and not_offered(o):
            m = b["miss"].get(k)
            if isinstance(m, list) and len(m) == 2 and m[1] == t:
                continue
            n = (m[0] if isinstance(m, list) and m else 0) + 1
            b["miss"][k] = [n, t]
            if o.get("reason") == "not_offered" or n >= MISSES_NEVER:
                b["never"][k] = {"at": t, "owner": _owner_now(s, sid), "offers": o.get("offers") or "EXPLORE"}
    for k in list(b["never"]):                       # taken over by somebody since: it may be asked again
        was, is_ = _d(b["never"][k]).get("owner"), _owner_now(s, int(k))
        if was is not None and is_ is not None and was != is_:
            del b["never"][k]
            b["miss"].pop(k, None)
    _trim(b["hits"], lambda h: h[-1][0])
    _trim(b["never"], lambda e: _d(e).get("at") or 0)
    _trim(b["miss"], lambda m: m[1])
    _trim(b["explored"], lambda t: t)


def refused_here(s: dict, site_id, memory) -> bool:
    """DF offered no attack at this site (for good), or didn't show one lately."""
    b = turns_book(memory)
    if str(site_id) in _d(b.get("never")):
        return True
    m = _d(b.get("miss")).get(str(site_id))
    return isinstance(m, list) and len(m) == 2 and 0 <= abs_tick(s) - m[1] < MISS_REST_DAYS * TICKS_PER_DAY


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
    if on("missions_turns_on", cfg):
        if goal in WAR_GOALS and refused_here(s, sid, memory):
            return True
        if not rested(s, sid, memory, cfg):
            return True
    if on("missions_errands_on", cfg):
        if goal == "explore":
            at = _int(_d(turns_book(memory).get("explored")).get(str(sid)))
            if at is not None and 0 <= abs_tick(s) - at < int(cfg.get("missions_explore_again_years", 10)) * TICKS_PER_YEAR:
                return True
        if goal in ("explore", "recover_artifact") and _errand_wait(s, memory, cfg):
            return True
        if goal == "recover_artifact":
            from planner_raids import _at_peace
            if _at_peace(s, t):
                return True                          # taking it would be an attack on them
    return False


def explore_targets(s: dict, memory, cfg: dict) -> list:
    """The sites DF offered nothing but "Explore" at, as targets."""
    if not on("missions_errands_on", cfg):
        return []
    never, out = _d(turns_book(memory).get("never")), []
    for r in _l(_d(_d(s.get("missions")).get("raid_sites")).get("rows")):
        r = _d(r)
        e = _d(never.get(str(r.get("site_id"))))
        if e.get("offers") == "EXPLORE":
            out.append({**{k: r.get(k) for k in ("site_id", "site", "dist", "civ", "civ_id", "type")},
                        "goal": "explore", "why": "DF offers only Explore there: nobody civilized lives in it"})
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
        if r.get("hostile") or r.get("at_war"):
            turns = [g for g in ("raid", "tribute", "pillage") if g in allowed
                     and (g != "tribute" or on("missions_errands_on", cfg))]
            if turns:
                r = {**r, "goal": turns[n % len(turns)]}
        if n:
            r = {**r, "why": f"{r.get('why')}; gone to {n} time(s) in three years"}
        out.append((n, r))
    out.sort(key=lambda x: x[0])                    # stable: the policy's own order within each count
    return [r for _, r in out]


def turns_words(rows: list) -> str:
    return ", ".join(game_text(r.get("site") or f"site {r.get('site_id')}", 30) for r in rows[:3])
