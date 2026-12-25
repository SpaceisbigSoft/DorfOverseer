"""(F3a) The last full report kept after the AI acts.

Before, any cycle that acted cleared overseer.LAST_FULL, so the next cycle
paid for a whole report (2-6 s of a stopped game on a big fort). Now the
bridge's answer to an action names the sections it changed (`invalidates`,
from CACHE_INVALIDATES in lua/ai-bridge-sections.lua, plus any it called
`stale`); those are marked stale in LAST_FULL and the next pulse asks for
them beside its own (`state --tier pulse --sections a,b`), merging them into
the kept report. An action whose answer names none (one the table doesn't
know, a lost reply, an older bridge) clears LAST_FULL as before: the next
cycle reads the full report. The kept report still ages out after a game
day (overseer.get_state's fresh check).

(item7) Each kept section's age is marked: LAST_FULL["read_at"] holds the game
tick and the real (monotonic) second each section was read (the full report:
all of them; a pulse's absorbed ones: theirs), and a pulse cycle's merged
report carries perf.kept_age {name: {"days", "real_s"}} for every section that
came from the kept report. The time-critical ones (KEPT_CRITICAL: threats,
squads, gates, the beasts below ...) are stale past KEPT_CRITICAL_DAYS (one game
hour) or KEPT_CRITICAL_REAL_S (three real minutes): the next pulse asks for them
again beside the stale ones (REFRESH_CRITICAL), and a rule that read one still
past its limit has its steps that name ids or tiles held (read_guard: stale,
not unread).

(0.110, 2.7) The full report every second calm day. In the night of 24 Dec 95% of
the days with an action had one whose answer names no section, so the kept report was
cleared and the pulse almost never ran (0.06 a day against 1.2 full reports, which were
two thirds of the AI's time). Now, in a grown fort (a full report of FASTER_CONFIG
faster_report_min_ms) with nothing dangerous about:
- every second day is read as a day report (day_tier): the pulse and every other
  section but the slow ones (SLOW_CACHED: the bridge itself keeps them for days;
  SLOW_LIVE: dear, and nothing dies of a day's wait). A section this file doesn't
  know is read each day;
- an action that names no section no longer clears the kept report: the next report
  reads all but the slow ones, and those of SLOW_LIVE that the rule which acted had
  read (read_guard notes them on its proposals). A step of no known rule, or anything
  done in danger, clears it as before;
- a day report that shows a danger is followed by the full one at once.
`faster_report_on` False: exactly the old rule.
"""

from __future__ import annotations

from planner_core import PLANNER_CONFIG

KEEP_AFTER_ACTIONS = True     # False: every acting cycle clears the kept report (the old rule)

# (item7) the time-critical sections: a kept copy older than this is stale
# (not unread: read_guard says which). Sections the bridge itself caches for
# days (siege, killzones: SECTION_CACHE_DAYS) are aged by perf.cache_age and the
# read_cache_cap_days rule, not here
KEPT_CRITICAL = ("threats", "units", "others_on_map", "military", "entrances", "civ_alert", "deep",
                 "killers", "necro", "captives", "hunt", "field_watch", "lures", "cavern_way",
                 "near_gates", "shelter_plan", "hazards", "tantrums")
KEPT_CRITICAL_DAYS = 1 / 4    # six game hours (~3 pulses; one hour re-read them every pulse)
KEPT_CRITICAL_REAL_S = 180    # three real minutes (a paused or slow game)
REFRESH_CRITICAL = True       # False: the pulse never asks for them; read_guard alone holds
TICKS_PER_DAY = 1200
DAY_TICKS = TICKS_PER_DAY
FASTER_CONFIG = {
    "faster_report_on": True,        # (0.110, 2.7) False: the full report each game day, as before
    "faster_report_min_ms": 600,     # the last full report cost this much: a grown fort
}
PLANNER_CONFIG.update({k: v for k, v in FASTER_CONFIG.items() if k not in PLANNER_CONFIG})
# cached by the bridge (SECTION_CACHE_DAYS): a day's report would mostly be sent the same copy
SLOW_CACHED = frozenset("""room_gaps planned needs registry noble_rooms locations petitions diplomacy crossings
    missions homes citizens_taste disposal constructions food_store noble_demands pile_links siege paper artifacts
    killzones benches logistics industry""".split())
# built at each report, dear, about things that change over weeks. (Not here, though dear: supplies and
# order_desk, read against live orders; infection, syndromes, deep: they kill.)
SLOW_LIVE = frozenset("""labor offices siege_lane miasma wood farms farms_kitchen cleanup caverns stuck traffic
    floors landmarks smoothing renewal forestry provisions hauling""".split())
# actions that change none of these sections, whatever their rule read
ORDER_ACTIONS = frozenset({"work_order", "cancel_work_order", "orders_first", "dismiss_alerts"})
ORDER_LEAVES = frozenset({"labor", "offices", "siege_lane", "miasma", "cleanup", "caverns", "traffic", "floors",
                          "landmarks", "smoothing"})
# report keys that are no section (never aged)
META = ("perf", "tier", "bridge_version", "protocol", "sections_extra")


def invalidated(results) -> list[str] | None:
    """The section names the cycle's actions changed, or None when any action's
    answer doesn't say (the full report is needed). results: [(proposal, reply)]."""
    names: list[str] = []
    for _p, r in results or []:
        inv = r.get("invalidates") if isinstance(r, dict) else None
        if isinstance(inv, dict) and not inv:
            inv = []                      # an empty Lua table comes as {}
        if not isinstance(inv, list) or not all(isinstance(n, str) and n for n in inv):
            return None
        names += [n for n in inv if n not in names]
    return names


def after_actions(last_full: dict, results, calm: bool = False) -> list[str] | None:
    """After an acting cycle: mark the changed sections stale in the kept
    report, or clear it (None returned) when that can't be known. calm: nothing
    dangerous in the report acted on (the 2.7 rule may stand in for a full one)."""
    names = invalidated(results) if KEEP_AFTER_ACTIONS else None
    if names is None and calm and KEEP_AFTER_ACTIONS and grown(last_full):
        names = _by_rule(last_full, results)
    if names is None or not isinstance(last_full.get("state"), dict):
        last_full.clear()
        return None
    stale = last_full.setdefault("stale", [])
    stale += [n for n in names if n not in stale]
    return list(stale)


# --- (0.110, 2.7) the full report every second calm day ---------------------------------

def _cfg(k):
    return PLANNER_CONFIG.get(k, FASTER_CONFIG[k])


def calm(state=None) -> bool:
    """Nothing dangerous: by this report, or (none given) by the last cycle's (game_speed)."""
    try:
        import json
        import game_speed
        if state is not None:
            from digest import normalize
            s = json.loads(json.dumps(state))        # (the rules' own shape: an empty Lua table is no unread section)
            s.pop("_errors", None)
            return not game_speed.danger(normalize(s) or s)
        return game_speed.LAST["at"] is not None and not game_speed.LAST["why"]
    except Exception:  # noqa: BLE001  (not known to be calm)
        return False


def grown(last_full: dict) -> bool:
    """On, and the kept full report was a dear one."""
    full = last_full.get("state")
    p = full.get("perf") if isinstance(full, dict) else None
    ms = p.get("total_ms") if isinstance(p, dict) else None
    return bool(_cfg("faster_report_on")) and isinstance(ms, (int, float)) and ms >= _cfg("faster_report_min_ms")


def limit_ticks(last_full: dict) -> int:
    """How old the kept report may be for a pulse to stand on it."""
    return 2 * DAY_TICKS if grown(last_full) and calm() else DAY_TICKS


def day_tier(last_full: dict, now: int) -> str:
    """The tier of the cycle a new game day starts at tick `now` (year and all): "day" when
    the last full report is under two days old in a calm grown fort, else "daily"."""
    full = last_full.get("state")
    d = full.get("date") if isinstance(full, dict) else None
    t = _tick(full)
    if t is None or not isinstance(d.get("year"), int) or not grown(last_full) or not calm():
        return "daily"
    year, tick = divmod(now, 336 * DAY_TICKS)
    return "day" if d["year"] == year and 0 <= tick - t < 2 * DAY_TICKS else "daily"


def day_sections(last_full: dict) -> list[str]:
    """The sections of the kept report a day report reads beside the pulse's own."""
    full = last_full.get("state")
    if not isinstance(full, dict):
        return []
    p = full.get("perf")
    known = p.get("sections") if isinstance(p, dict) else None      # (what the bridge calls a section)
    if not isinstance(known, dict):
        return []
    skip = SLOW_CACHED | SLOW_LIVE | {"date"} | set(META) | set(last_full.get("pulse_keys") or [])
    return sorted(k for k in full if k in known and k not in skip)


def own_keys(pulse: dict, asked) -> list[str]:
    """The pulse's own sections, those it was asked for beside them left out."""
    extra = pulse.get("sections_extra")
    out = set(extra) if isinstance(extra, list) else set(asked)
    return [k for k in pulse if isinstance(k, str) and k not in out]


def drop_gone(last_full: dict, pulse: dict, asked) -> None:
    """A section asked for and built that is nil now (the bridge names it in sections_extra):
    out of the kept report too."""
    full, built = last_full.get("state"), pulse.get("sections_extra")
    if isinstance(full, dict) and isinstance(built, list):
        for n in asked:
            if n in built and n not in pulse:
                full.pop(n, None)


def _by_rule(last_full: dict, results) -> list[str] | None:
    """What to read again after actions some of which name no section (see the top)."""
    names = day_sections(last_full)
    for p, r in results or []:
        got = invalidated([(p, r)])
        if got is None:
            reads = getattr(p, "reads", None)
            kind = (getattr(p, "action", None) or {}).get("type")
            if not isinstance(r, dict) or not isinstance(r.get("ok"), bool):
                return None                       # a lost answer: nobody knows what it did
            if kind in ORDER_ACTIONS:
                got = (reads or frozenset()) & (SLOW_LIVE - ORDER_LEAVES)
            elif reads is None:
                return None
            else:
                got = reads & SLOW_LIVE
        names += [n for n in sorted(got) if n not in names]
    return names


def stale(last_full: dict) -> list[str]:
    """The sections the next pulse must read again ([] for none)."""
    s = last_full.get("stale")
    return [n for n in s if isinstance(n, str)] if isinstance(s, list) else []


def has_sections(report, names) -> bool:
    """Whether a report carries every asked section (an older bridge ignores
    --sections: then the full report is read)."""
    return isinstance(report, dict) and all(n in report for n in names or [])


def absorb(last_full: dict, report: dict, names, mono: float | None = None) -> None:
    """The freshly read sections written into the kept report; nothing stale left.
    (item7) Each one's read time noted (the report's tick, `mono` real seconds)."""
    import json
    full = last_full.get("state")
    if isinstance(full, dict):
        got = [n for n in names or [] if n in report]
        for n in got:
            full[n] = json.loads(json.dumps(report[n]))
        note_read(last_full, got, report, mono)
    last_full.pop("stale", None)


# --- (item7) the kept sections' ages ----------------------------------------------------

def _tick(report) -> int | None:
    d = report.get("date") if isinstance(report, dict) else None
    t = d.get("tick") if isinstance(d, dict) else None
    return t if isinstance(t, int) and not isinstance(t, bool) else None


def _cache_age(report, name) -> float:
    p = report.get("perf") if isinstance(report, dict) else None
    a = p.get("cache_age") if isinstance(p, dict) and "error" not in p else None
    v = a.get(name) if isinstance(a, dict) else None
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def note_read(last_full: dict, names, report: dict, mono: float | None) -> None:
    """The game tick (the report's date) and real second each of `names` was
    read, with the bridge's own cache age of it then: LAST_FULL["read_at"]."""
    t = _tick(report)
    if t is None:
        return
    at = last_full.setdefault("read_at", {})
    for n in names or []:
        if isinstance(n, str) and not n.startswith("_") and n not in META:
            at[n] = {"tick": t, "mono": mono, "base": _cache_age(report, n)}
    seen(last_full, report, mono)


def read_full(last_full: dict, report: dict, mono: float | None) -> None:
    """A full report kept: every section read now."""
    last_full["read_at"] = {}
    note_read(last_full, [k for k in report if isinstance(k, str)], report, mono)


def seen(last_full: dict, report: dict, mono: float | None) -> None:
    """The latest game tick and real second a report was read at (any tier):
    the estimate of how old the kept copies are before the next pulse comes."""
    t = _tick(report)
    if t is None:
        return
    old = last_full.get("seen") if isinstance(last_full.get("seen"), dict) else {}
    t0, m0 = old.get("tick"), old.get("mono")
    if (isinstance(t0, int) and isinstance(m0, (int, float)) and isinstance(mono, (int, float))
            and mono > m0 and t >= t0):
        last_full["tps"] = round((t - t0) / (mono - m0), 2)    # the game's ticks a real second lately
    last_full["seen"] = {"tick": t, "mono": mono}


def kept_ages(last_full: dict, pulse: dict, mono: float | None) -> dict:
    """{section: {"days", "real_s"}} for each section of the kept report the
    pulse didn't carry: how long ago the brain read it (game days; real
    seconds, None when unknown). The bridge's cache age is not in it."""
    full = last_full.get("state")
    t1 = _tick(pulse)
    if not isinstance(full, dict) or t1 is None:
        return {}
    t0 = _tick(full)
    at = last_full.get("read_at") if isinstance(last_full.get("read_at"), dict) else {}
    out = {}
    for k in full:
        if not isinstance(k, str) or k.startswith("_") or k in META or k in pulse:
            continue
        ra = at.get(k) if isinstance(at.get(k), dict) else {}
        tk = ra.get("tick") if isinstance(ra.get("tick"), int) else t0
        if tk is None:
            continue
        m0 = ra.get("mono")
        real = (round(mono - m0, 1) if isinstance(m0, (int, float)) and isinstance(mono, (int, float))
                else None)
        out[k] = {"days": round(max(0, t1 - tk) / TICKS_PER_DAY, 3), "real_s": real}
    return out


def mark_ages(merged: dict, last_full: dict, pulse: dict, mono: float | None) -> dict:
    """A pulse cycle's merged report: perf.kept_age for the kept sections, and
    perf.cache_age set right for the ones a pulse absorbed since the full
    report (their read tick, not the full report's). In place; returns it."""
    ages = kept_ages(last_full, pulse, mono)
    p = merged.get("perf")
    p = dict(p) if isinstance(p, dict) and "error" not in p else {}
    p["kept_age"] = ages
    full = last_full.get("state") if isinstance(last_full.get("state"), dict) else {}
    at = last_full.get("read_at") if isinstance(last_full.get("read_at"), dict) else {}
    t0 = _tick(full)
    ca = dict(p.get("cache_age")) if isinstance(p.get("cache_age"), dict) else {}
    for k, a in ages.items():
        ra = at.get(k) if isinstance(at.get(k), dict) else {}
        if isinstance(ra.get("tick"), int) and t0 is not None and ra["tick"] != t0:
            ca[k] = round(float(ra.get("base") or 0.0) + a["days"], 1)
    if ca:
        p["cache_age"] = ca
    merged["perf"] = p
    return merged


def critical_over(age: dict, cfg=None) -> bool:
    """Whether one kept_age entry is past the time-critical limits."""
    c = cfg if isinstance(cfg, dict) else {}
    days = c.get("kept_critical_days", KEPT_CRITICAL_DAYS)
    secs = c.get("kept_critical_real_s", KEPT_CRITICAL_REAL_S)
    if not isinstance(age, dict):
        return False
    d, r = age.get("days"), age.get("real_s")
    return bool((isinstance(d, (int, float)) and days and d > days)
                or (isinstance(r, (int, float)) and secs and r > secs))


def critical_due(last_full: dict, mono: float | None) -> list[str]:
    """The time-critical sections of the kept report the next pulse should ask
    for again: read more than the limits ago, by the last report seen and the
    real seconds since (the game's speed between the last two reads covers the
    game time since). [] with REFRESH_CRITICAL off."""
    full = last_full.get("state")
    if not REFRESH_CRITICAL or not isinstance(full, dict):
        return []
    at = last_full.get("read_at") if isinstance(last_full.get("read_at"), dict) else {}
    sn = last_full.get("seen") if isinstance(last_full.get("seen"), dict) else {}
    t_seen, m_seen = sn.get("tick"), sn.get("mono")
    t0 = _tick(full)
    out = []
    for n in KEPT_CRITICAL:
        if n not in full:
            continue
        ra = at.get(n) if isinstance(at.get(n), dict) else {}
        tk = ra.get("tick") if isinstance(ra.get("tick"), int) else t0
        m0 = ra.get("mono")
        ticks = (t_seen - tk) if isinstance(t_seen, int) and isinstance(tk, int) else 0
        # the game time since the last report seen, at the game's speed lately
        tps = last_full.get("tps")
        if (isinstance(tps, (int, float)) and isinstance(mono, (int, float))
                and isinstance(m_seen, (int, float))):
            ticks += int(tps * max(0.0, mono - m_seen))
        real = mono - m0 if isinstance(mono, (int, float)) and isinstance(m0, (int, float)) else None
        if critical_over({"days": max(0, ticks) / TICKS_PER_DAY, "real_s": real}):
            out.append(n)
    return out
