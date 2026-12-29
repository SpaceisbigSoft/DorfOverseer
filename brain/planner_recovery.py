"""(0.105.46, I4) Collapse recovery: a fort that has fallen goes into
survival mode until it is back on its feet.

Why (the run of 14 Nov): B fell from 100 to 1 (thirst) and came back to 28,
E from 58 to 23, F from 100 to 46 (a titan in the shelter); D (the Hermit
hold, Outsiders -150) sat at 15 dwarves for ten years, then 8: DF sent it
no migrants. Each fallen fort went on opening libraries, statues, hunts and
kill zones with a handful of dwarves.

The state (memory.recovery, kept by note_recovery before each plan):

  * enters when the citizens are under the floor, max(`recovery_floor_min`,
    `recovery_floor_peak_share` of the most the fort ever had), and the fort
    was once over it (a new fort of 7 is not a fallen one); or when they
    fell by `recovery_drop_share` (a third) within a game year from a high
    of `recovery_drop_min` or more, and stayed there `recovery_drop_days`;
  * leaves when back at the floor or over it for `recovery_leave_days` (a
    season), and at least `recovery_min_days` after it began. The year's
    high starts again from there (the same fall is not counted twice).
    Never in Extreme-low Growth: that fort shrinks on purpose.

While in it (recovery_apply, after every rule in plan()): the survival
rules go on (water, wells, drink, food, farms, kitchens, beds and rooms,
the hospital and care, burial, the guard and its squads, the gates, the
threats' answers: traps, the cavern doors, a vampire sent away, wild_hunt)
and the expansion steps wait (brain/hold_classes.py, the same table crisis
mode holds by): hunts, kill zones, lures, missions, landmarks, the hall and
wings above ground, siege works, gatehouses, artifacts on show, polish,
export orders, and every new level that is not bedrooms, a dining hall, a
hospital, a well, farms, storage, workshops, tombs, a tavern, a temple, a
jail or suites (urgent ones and a strange mood's workshop always go; an
expansion rule's level waits whatever its kind). The crafts stay: DF sends migrants by the wealth the
fort created (reported by the outgoing dwarven caravan).

Closed forts still take migrants: the Outsiders slider shuts the fort to
visitors (petitions, locations, the citizenship of visitors) and trade,
never to migrants. Nothing the AI does for "closed" touches DF's
population cap; what held D at 15 was the cap held at the fort's size while
it was strained (planner_growth: the strain hold), with DF's own rules for
waves after the second (no wealth reported, no migrants). In recovery the
cap is opened (open_cap, called from _pop_cap_rule): at least the floor
and `recovery_cap_room` over the citizens (never past Maintain's own size,
never in Extreme-low Growth), the strict cap over it, the baby caps raised
as under the survival floor.

When DF still sends none (`recovery_migrants_wait_days` with no newcomer,
the cap open, no siege) the AI calls a wave itself with DFHack's `force
Migrants` (the `call_migrants` action, Rules `call_migrants`), once a
`recovery_migrants_cooldown_ticks` at most. A Needs you only when it can't:
the player's own cap (Rules set_pop_cap off) under the citizens, DFHack's
own `hermit` tool on, no force script, the switch off, or
`recovery_migrants_max_calls` calls that brought nobody.

The same call helps a fort stalled under the survival floor (D at 15 for
ten years): `recovery_stall_days` without a newcomer under
`survival_floor`, in recovery or not.

Reported in the notes, the digest (s["_recovery"], digest.recovery_line)
and the fort's journal (recovery_journal: entered, left, calls).
"""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import (PLANNER_CONFIG, TICKS_PER_DAY, Proposal, abs_tick, ask_player, growth_mode,
                          growth_target, player_rules)

__all__ = ["SURVIVAL_KINDS", "HOLD_TYPES", "HOLD_RULES", "recovery_floor", "in_recovery", "note_recovery",
           "held_in_recovery", "recovery_apply", "open_cap", "_migrants_rule", "recovery_journal",
           "recovery_line", "stalled", "soldiers_away", "fort_pop", "migrants_wait"]

TICKS_PER_WEEK = 7 * TICKS_PER_DAY
TICKS_PER_YEAR = 336 * TICKS_PER_DAY

# (0.105.48, K5) what waits is one table for crisis and recovery
# (brain/hold_classes.py): every rule and action kind classed survival,
# defence or expansion; recovery holds the expansion steps. The names below
# are kept for older callers and tests, derived from the table.
import hold_classes as _hc  # noqa: E402

# levels that keep a fallen fort alive (a growth hall or a set piece of
# these kinds still waits)
SURVIVAL_KINDS = _hc.SURVIVAL_KINDS
# actions that wait while the fort recovers (unless a survival or defence rule sends them)
HOLD_TYPES = set(_hc.EXPANSION_ACTIONS)
# rules that wait
HOLD_RULES = set(_hc.EXPANSION_RULES)

try:
    import crisis as _crisis
    _KEEP_RULES = set(_crisis.RECOVERY_RULES)
except Exception:  # noqa: BLE001
    _KEEP_RULES = set()

from util import conf_lookup as _c  # noqa: E402  (r6 c2) was a copy here


def _rec(memory) -> dict:
    r = getattr(memory, "recovery", None)
    if not isinstance(r, dict):
        r = {}
        try:
            memory.recovery = r
        except Exception:  # noqa: BLE001
            pass
    return r


def recovery_floor(cfg: dict, peak) -> int:
    """max(recovery_floor_min, recovery_floor_peak_share of the fort's peak)."""
    p = int(peak or 0)
    return max(int(_c(cfg, "recovery_floor_min")), int(math.ceil(p * float(_c(cfg, "recovery_floor_peak_share")))))


def in_recovery(memory) -> dict:
    """The recovery under way ({since, why, floor, ...}) or {}."""
    r = getattr(memory, "recovery", None) if memory is not None else None
    return r if isinstance(r, dict) and isinstance(r.get("since"), int) else {}


def _timeline_peak(memory) -> int:
    """The most dwarves the timeline ever saw (days, seasons, years): a fort
    that fell before this version knows its peak."""
    t = _d(getattr(memory, "timeline", None))
    best = 0
    try:
        fields = _l(t.get("fields")) or ["day", "pop"]
        i = fields.index("pop") if "pop" in fields else 1
        for r in _l(t.get("days")):
            if isinstance(r, list) and len(r) > i and isinstance(r[i], (int, float)):
                best = max(best, int(r[i]))
        for part in _l(t.get("seasons")) + _l(t.get("years")):
            v = _d(_d(part).get("high")).get("pop")
            if isinstance(v, (int, float)):
                best = max(best, int(v))
    except Exception:  # noqa: BLE001
        pass
    return best


def _journal(rec: dict, entry: dict) -> None:
    j = rec.get("journal")
    if not isinstance(j, list):
        j = []
    j.append(entry)
    rec["journal"] = j[-20:]


def soldiers_away(s: dict) -> int:
    """(0.105.48, K5) Squad members away on a mission or raid (the missions
    section): not on the map, so not in dwarves.total, but not lost either. (0.111) dwarves.away first (fort_pop):
    fort B, 257: 17 out, the cached section said 0, "50 soldiers, the fort wants 43", and four sent home were
    drafted again once the squads were back."""
    off = _d(s.get("dwarves")).get("away")
    if isinstance(off, int) and not isinstance(off, bool) and off >= 0:
        return off
    m = s.get("missions")
    if not isinstance(m, dict) or "error" in m:
        return 0
    n = 0
    for q in _l(m.get("squads")):
        v = _d(q).get("away")
        if isinstance(v, int) and not isinstance(v, bool) and v > 0:
            n += v
    return n


def fort_pop(s: dict):
    """The citizens on the map and those away on missions (None when unread).
    (0.109.1) dwarves.away: the members of the squads out who are off the map,
    looked up by id in the same walk as the total (lua/ai-missions-report.lua
    off_map). The missions section is a cached copy up to 3 days old: B, 24 Dec,
    read "20 away" with all 96 home again (116), then "0 away" on the day the
    next 21 had left (76), and called it a fall by a third; three false
    recoveries of 84 days in four forts. An older bridge: the section, as before."""
    dw = _d(s.get("dwarves"))
    pop = dw.get("total")
    if not isinstance(pop, int) or isinstance(pop, bool):
        return None
    if pop <= 0:
        return pop
    off = dw.get("away")
    if isinstance(off, int) and not isinstance(off, bool) and off >= 0:
        return pop + off
    return pop + soldiers_away(s)


def stalled(s: dict, memory, cfg: dict) -> bool:
    """Under the survival floor with no newcomer for recovery_stall_days
    (D: 15 dwarves for ten years), and watched that long."""
    rec = _d(getattr(memory, "recovery", None))
    pop = int(fort_pop(s) or 0)
    floor = int(cfg.get("survival_floor") or 0)
    now = abs_tick(s)
    first, rise = rec.get("first"), rec.get("last_rise")
    wait = int(_c(cfg, "recovery_stall_days")) * TICKS_PER_DAY
    return (0 < pop < floor and isinstance(first, int) and now - first >= wait
            and (not isinstance(rise, int) or now - rise >= wait))


def note_recovery(s: dict, memory, cfg: dict, notes: list) -> dict:
    """Bookkeeping before planning (note_cycle): the weekly highs, the peak,
    the last newcomer, the calls made; entering and leaving. Puts a copy in
    s["_recovery"] for the digest. Returns the recovery under way or {}."""
    s.pop("_recovery", None)
    # (0.105.48, K5) the soldiers away on a mission or raid count: a squad of
    # 10 out of 30 read as a fall by a third (recovery began, and their
    # return counted as newcomers)
    pop = fort_pop(s)
    if not isinstance(pop, int) or pop <= 0:
        return in_recovery(memory)
    now = abs_tick(s)
    rec = _rec(memory)
    # an older save loaded: forget what lies in its future
    for k in ("since", "above_since", "base_from", "last_rise", "first", "call_seen", "drop_since"):
        if isinstance(rec.get(k), int) and rec[k] > now:
            rec.pop(k, None)
    if not isinstance(rec.get("first"), int):
        rec["first"] = now
    # weekly highs, a year of them (since the last recovery ended)
    wk = now // TICKS_PER_WEEK
    weeks = [w for w in _l(rec.get("weeks")) if isinstance(w, list) and len(w) == 2
             and isinstance(w[0], int) and isinstance(w[1], int) and 0 <= wk - w[0] < 49 and w[0] <= wk]
    if weeks and weeks[-1][0] == wk:
        weeks[-1][1] = max(weeks[-1][1], pop)
    else:
        weeks.append([wk, pop])
    base = rec.get("base_from")
    if isinstance(base, int):
        weeks = [w for w in weeks if w[0] * TICKS_PER_WEEK >= base - TICKS_PER_WEEK] or [[wk, pop]]
    rec["weeks"] = weeks[-49:]
    # the peak: the fort's own, or the timeline's for a fort that fell before
    peak = max(int(rec.get("peak") or 0), pop)
    if not rec.get("peak_seeded"):
        peak = max(peak, _timeline_peak(memory))
        rec["peak_seeded"] = True
    rec["peak"] = peak
    # newcomers (migrants, births): any rise over the last count
    last = rec.get("last_pop")
    if isinstance(last, int) and pop > last:
        rec["last_rise"] = now
    rec["last_pop"] = pop
    # calls for migrants the AI made (record() kept the tick)
    lf = _d(getattr(memory, "last_fired", None)).get("recovery_migrants")
    if isinstance(lf, int) and lf != rec.get("call_seen") and lf <= now:
        rec["call_seen"] = lf
        rec["calls"] = (_l(rec.get("calls")) + [lf])[-10:]
        _journal(rec, {"event": "migrants_called", "pop": pop, "tick": lf})
    floor = recovery_floor(cfg, peak)
    year_high = max(w[1] for w in rec["weeks"])
    mode, _n = growth_mode(s, cfg) if isinstance(s.get("settings"), dict) else ("target", None)
    held = isinstance(rec.get("since"), int)
    if mode == "shrink":
        if held:
            _leave(rec, now, pop, "Extreme-low Growth shrinks the fort on purpose", notes)
        return {}
    if not held:
        why = []
        if pop < floor and peak > floor:
            why.append(f"down to {pop} dwarves, under its floor of {floor} (it once had {peak})")
        share = float(_c(cfg, "recovery_drop_share"))
        if year_high >= int(_c(cfg, "recovery_drop_min")) and pop <= year_high * (1 - share) + 1e-9:
            # (0.109.1) a fall lasts: a count off for a few days is none (under the floor it begins at once)
            if not isinstance(rec.get("drop_since"), int):
                rec["drop_since"] = now
            if now - rec["drop_since"] >= int(_c(cfg, "recovery_drop_days")) * TICKS_PER_DAY:
                why.append(f"fell from {year_high} to {pop} within a year")
        else:
            rec.pop("drop_since", None)
        if why:
            rec.pop("drop_since", None)
            rec.update({"since": now, "why": "; ".join(why), "floor": floor, "entered_pop": pop, "low": pop,
                        "above_since": now if pop >= floor else None, "calls": []})
            rec.pop("needs", None)
            notes.append("RECOVERY: the fort has fallen (" + "; ".join(why) + "): survival first (water, food, "
                         "drink, beds, the hospital, the guard, the gates); new projects, hunts, kill zones and "
                         "lures wait; DF's population cap opened to migrants")
            _journal(rec, {"event": "entered", "why": "; ".join(why), "pop": pop, "floor": floor, "peak": peak,
                           "tick": now})
    else:
        rec["floor"] = floor
        rec["low"] = min(int(rec.get("low") or pop), pop)
        if pop >= floor:
            if not isinstance(rec.get("above_since"), int):
                rec["above_since"] = now
        else:
            rec["above_since"] = None
        above = rec.get("above_since")
        if (isinstance(above, int) and now - above >= int(_c(cfg, "recovery_leave_days")) * TICKS_PER_DAY
                and now - rec["since"] >= int(_c(cfg, "recovery_min_days")) * TICKS_PER_DAY):
            _leave(rec, now, pop, f"back to {pop} dwarves, at its floor of {floor} or over for a season", notes)
    r = in_recovery(memory)
    if r:
        s["_recovery"] = {"since": r["since"], "why": r.get("why"), "floor": r.get("floor"), "peak": peak,
                          "pop": pop, "low": r.get("low"), "days": (now - r["since"]) // TICKS_PER_DAY,
                          "calls": len(_l(r.get("calls")))}
    elif stalled(s, memory, cfg):
        s["_recovery"] = {"stalled": True, "pop": pop, "floor": int(cfg.get("survival_floor") or 0), "peak": peak}
    return r


def _leave(rec: dict, now: int, pop: int, why: str, notes: list) -> None:
    since = rec.get("since")
    days = (now - since) // TICKS_PER_DAY if isinstance(since, int) else 0
    notes.append(f"recovery over: {why}, after {days} days (the lowest {rec.get('low')}): the fort's own plans "
                 "go on")
    _journal(rec, {"event": "left", "why": why, "pop": pop, "days": days, "low": rec.get("low"), "tick": now})
    for k in ("since", "why", "floor", "entered_pop", "low", "above_since", "calls", "needs"):
        rec.pop(k, None)
    rec["base_from"] = now
    rec["weeks"] = [[now // TICKS_PER_WEEK, pop]]


def held_in_recovery(p) -> str | None:
    """What waits while the fort recovers (in words), or None for a step that
    goes: the expansion steps of hold_classes (0.105.48, K5: the rule before a
    new level's kind; a floodgate's shut, retire or recheck always goes; a
    vampire's expulsion, traps, the cavern doors and wild_hunt go)."""
    return _hc.held_words(p)


def recovery_apply(proposals: list, memory, notes: list) -> list:
    """While in recovery: the non-survival steps wait (said in one note);
    the survival rules move up a step (crisis mode moves them itself)."""
    r = in_recovery(memory)
    if not r:
        return proposals
    in_crisis = bool(_d(getattr(memory, "crisis", None)).get("why"))
    kept, waiting = [], []
    for p in proposals:
        w = held_in_recovery(p)
        if w:
            waiting.append(w)
            continue
        if p.rule in _KEEP_RULES and not in_crisis:
            p.priority -= 1
        kept.append(p)
    if waiting:
        names = sorted(set(waiting))
        notes.append(f"recovery ({r.get('why')}): {len(waiting)} step(s) wait until the fort is back on its "
                     f"feet: {', '.join(names[:8])}" + (" ..." if len(names) > 8 else ""))
    return kept


def open_cap(s: dict, memory, cfg: dict, citizens: int, cap: int, strict: int, why: str,
             babies: dict) -> tuple:
    """(called from planner_growth._pop_cap_rule) DF's cap opened to migrants
    while the fort recovers: at least the floor and recovery_cap_room over
    the citizens, past the strain and slow-game holds; never in Maintain
    (the player's size) past its own cap, never in Extreme-low Growth. The
    baby caps raised as under the survival floor. Returns (cap, strict, why)."""
    r = in_recovery(memory)
    if not r:
        return cap, strict, why
    rules_ = player_rules(s)
    mode, _n = growth_mode(s, cfg)
    if mode == "shrink":
        return cap, strict, why
    floor = int(r.get("floor") or 0)
    want = max(floor, citizens + int(_c(cfg, "recovery_cap_room")))
    if rules_.get("fort_goal") == "maintain":
        want = min(want, max(cap, floor))
    if want > cap:
        why = (f"{why}; but the fort is recovering ({r.get('why')}): DF's cap opened to migrants "
               f"(Outsiders shuts visitors and trade, not migrants)")
        cap = want
    strict = max(strict, cap + 10)
    so = _d(s.get("society"))
    for k, ck in (("baby_cap", "floor_baby_cap"), ("baby_pct", "floor_baby_pct")):
        have, w = so.get(k), int(cfg.get(ck) or 0)
        if isinstance(have, int) and not isinstance(have, bool) and w and have < w:
            babies[k] = max(int(babies.get(k) or 0), w)
    return cap, strict, why


def migrants_wait(s: dict, cfg: dict) -> str | None:
    """(0.105.48, K5) Why no wave is called now (words: "... once <why>"), or
    None. Migrants come in at the map's edge and need drink and meals: none
    while the civilian alert is on, an enemy can reach the dwarves, an invader
    or a beast is on the surface, or the fort is short of drink or meals (B
    fell from 100 to 1 by thirst: a wave called then dies the same way)."""
    if s.get("civ_alert"):
        return "the civilian alert is down"
    o = _d(s.get("others_on_map"))
    if o.get("threats_that_can_reach_dwarves"):
        return "no enemy can reach the dwarves"
    for t in _l(o.get("threats")):
        t = _d(t)
        if t.get("can_reach_dwarves") is True or t.get("invader") or t.get("layer") == "upper_levels":
            return "no enemy is on the surface or can reach the dwarves"
    try:
        from planner_growth import fort_strain
        short = [w for w in fort_strain(s, cfg) if w.startswith(("drink", "meals"))]
    except Exception:  # noqa: BLE001
        short = []
    if short:
        return f"the fort can feed newcomers ({', '.join(short)})"
    return None


def _migrants_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """A fallen fort (or one stalled under the survival floor) DF sends no
    migrants to: the AI calls a wave (DFHack's force Migrants), or says
    why it can't (Needs you only when nothing else can be done)."""
    r = in_recovery(memory)
    stall = not r and stalled(s, memory, cfg)
    if not r and not stall:
        return
    rec = _d(getattr(memory, "recovery", None))
    now = abs_tick(s)
    pop = int(_d(s.get("dwarves")).get("total") or 0)
    wait = int(_c(cfg, "recovery_migrants_wait_days")) * TICKS_PER_DAY
    rise = rec.get("last_rise")
    start = r.get("since") if r else rec.get("first")
    quiet_since = max(x for x in (rise, start) if isinstance(x, int)) if any(
        isinstance(x, int) for x in (rise, start)) else now
    if now - quiet_since < wait:
        return
    days = (now - quiet_since) // TICKS_PER_DAY
    so = _d(s.get("society"))
    rules_ = player_rules(s)
    pc = so.get("pop_cap")
    who = "recovering" if r else f"stalled under its floor of {int(cfg.get('survival_floor') or 0)}"
    if isinstance(pc, int) and pc <= pop:
        if not rules_.get("set_pop_cap", True):
            ask_player(notes, f"the fort is {who} ({pop} dwarves) and no newcomer came in {days} days: DF's "
                              f"population cap is {pc}, yours (the Rules' population cap is off), so DF sends no "
                              "migrants: raise it in DF's settings or turn the Rules' population cap back on")
        else:
            notes.append(f"the fort is {who}: DF's population cap ({pc}) is opened this cycle before migrants "
                         "are called")
        return
    mig = s.get("migration")
    if not isinstance(mig, dict) or "error" in mig or not mig:
        notes.append(f"the fort is {who} and no newcomer came in {days} days; this bridge doesn't say whether a "
                     "migrant wave can be called (no migration section)")
        return
    if mig.get("hermit_tool"):
        ask_player(notes, f"the fort is {who} ({pop} dwarves) and DFHack's own `hermit` tool is on: it turns away "
                          "every migrant (and caravan); turn it off (`disable hermit`) for the fort to grow again")
        return
    hold = migrants_wait(s, cfg)
    if hold:
        notes.append(f"the fort is {who}: a migrant wave is called once {hold}")
        return
    if int(mig.get("queued") or 0) > 0:
        from planner_migrant_calls import looks
        notes.append(f"the fort is {who}: " + looks(mig))
        return
    # (0.106) after the caravan from home has gone, not before (A and F, 251:
    # called with it still here, nobody came; the next call brought a wave)
    import planner_migrant_calls as CALLS
    out = _d(getattr(memory, "outside", None))
    ok, wait_why = CALLS.call_window(out, now, cfg)
    if not ok:
        notes.append(f"the fort is {who}: no newcomer in {days} days; {wait_why}")
        return
    calls = [t for t in _l(rec.get("calls")) if isinstance(t, int) and (not isinstance(rise, int) or t > rise)]
    if CALLS.enabled(cfg) and isinstance(out.get("own_left"), int):
        calls = [t for t in calls if t > out["own_left"]]       # a call before it left is no failed one
    if len(calls) >= int(_c(cfg, "recovery_migrants_max_calls")):
        ask_player(notes, f"the fort is {who} ({pop} dwarves): no newcomer in {days} days and {len(calls)} migrant "
                          "waves called brought nobody; DF sends migrants by the wealth the fort created (reported "
                          "by the dwarven caravan as it leaves) and only while the home civilisation lives and isn't "
                          "at civil war: the AI has nothing more to try; the fort goes on with what it has")
        return
    if not rules_.get("call_migrants", True):
        ask_player(notes, f"the fort is {who} ({pop} dwarves) and DF sent no migrants in {days} days though its "
                          "cap is open: the AI would call a wave (DFHack's force Migrants) but the Rules' "
                          "\"call migrants\" is off")
        return
    if not mig.get("force"):
        ask_player(notes, f"the fort is {who} ({pop} dwarves) and DF sent no migrants in {days} days though its "
                          "cap is open, and this DFHack has no `force` script to call a wave (a newer DFHack has "
                          "one); the fort goes on with what it has")
        return
    proposals.append(Proposal("recovery_migrants", {"type": "call_migrants"},
                              f"the fort is {who} ({pop} dwarves, the cap {pc}) and DF sent no migrants in "
                              f"{days} days: call a wave (DFHack's {mig.get('force')} Migrants)", 4))


def recovery_journal(memory) -> list:
    """The journal entries waiting (each written once)."""
    rec = getattr(memory, "recovery", None)
    if not isinstance(rec, dict):
        return []
    out = [e for e in _l(rec.get("journal")) if isinstance(e, dict)]
    rec["journal"] = []
    return out


def recovery_line(s: dict) -> str:
    """The digest's RECOVERY line, or ""."""
    r = s.get("_recovery")
    if not isinstance(r, dict) or not r:
        return ""
    if r.get("stalled"):
        return (f"RECOVERY stalled: {r.get('pop')} dwarves under the survival floor of {r.get('floor')} with no "
                f"newcomer a long while (peak {r.get('peak')})")
    return (f"RECOVERY {r.get('days')} days ({r.get('why')}) | floor {r.get('floor')} peak {r.get('peak')} now "
            f"{r.get('pop')} low {r.get('low')} | migrant waves called {r.get('calls') or 0} | survival first: "
            "new projects, hunts, kill zones, lures wait; the cap is open to migrants")
