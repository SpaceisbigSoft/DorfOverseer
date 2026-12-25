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

(0.110, 2.7 second round: `faster_turns_on`) By turns instead of all at once. The full report comes
every `faster_report_full_days` game days, a day report on each day between, and a slow section
is read beside it when its own turn is up (TURN_DAYS): no day pays for all of them. In danger too: a day of
danger reads everything but what no danger concerns (LEAVES: labours, farms, halls, ...), which goes
on by turns; those of the slow ones a fight may need (DANGER_DAILY) are read each day. A report between the
days stands on nothing older than a day in danger, or the full one is read (over_day). An action in danger
that names no section has everything read again but the leaves its rule did not read.
`faster_turns_on` False: the full report every second calm day, as above.

(0.111, 2.7: `early_report_on`) Less read in danger, so that it is looked at more often. In the first game of 0.110 five
goblins were looked at every 8-14 s (1000 ticks): each cycle of the alarm read a full report (1000-1400 ms), or a day
report and then a full one because the day's was not enough, and the pace gives a cycle four times its own length
of rest. Now, with the turns on:
- a cycle between the days (urgent_pace: danger's answers only go) reads the pulse and, of what the last actions
  changed, the sections those answers are made from (EARLY_SEED, and what they were seen to read since:
  note_urgent). The rest stays stale and is read by the day's own report;
- where a report in danger stands on sections over a day old, those are read, not everything (top_up: the
  bridge's tier "more", the asked sections alone);
- an action of a rule whose reads are not known has everything read again by the day's report (or, of
  that, what danger needs by the next early one); a lost answer still clears the kept report.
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
    "faster_turns_on": True,         # (0.110) False: the full report every second calm day, none skipped in danger
    "faster_report_full_days": 4,    # game days from one full report to the next (a new year has its own)
    "early_report_on": True,         # (0.111) False: a cycle in danger reads all but the leaves, or the full report
}
PLANNER_CONFIG.update({k: v for k, v in FASTER_CONFIG.items() if k not in PLANNER_CONFIG})
# cached by the bridge (SECTION_CACHE_DAYS): a day's report would mostly be sent the same copy
SLOW_CACHED = frozenset("""room_gaps planned needs registry noble_rooms locations petitions diplomacy crossings
    missions homes citizens_taste disposal constructions food_store noble_demands pile_links siege paper artifacts
    killzones benches logistics industry""".split())
# built at each report, dear, about things that change over weeks. (Not here, though dear: supplies and
# order_desk, read against live orders; infection, syndromes, deep: they kill.)
SLOW_LIVE = frozenset("""labor offices siege_lane miasma wood farms farms_kitchen cleanup stuck traffic
    floors landmarks smoothing renewal forestry provisions hauling""".split())
# (0.110) the slow sections of the second round of tracks, and older ones as slow to change: read by turns only
SLOW_TURNS = frozenset("""stock_word bodies stores_watch crafts_watch zoo_watch finished show_halls built_watch
    buildings herd saga_people""".split())
# game days from one reading of a slow section to the next (what the acting rule read is read again at once,
# whatever this says). 2 where none is given; a cached one is sent from the bridge's cache until it is due there.
TURN_DAYS = {"finished": 3, "offices": 4, "siege_lane": 4, "cleanup": 4, "traffic": 4, "landmarks": 4, "renewal": 4, "forestry": 4,
             "floors": 3, "smoothing": 3, "crafts_watch": 4, "zoo_watch": 4, "show_halls": 3, "herd": 3, "saga_people": 4,
             "room_gaps": 4, "registry": 3, "noble_rooms": 3, "locations": 3, "petitions": 3, "diplomacy": 7, "crossings": 7,
             "missions": 4, "citizens_taste": 4, "constructions": 4, "food_store": 3, "noble_demands": 4, "pile_links": 4,
             "paper": 4, "artifacts": 4, "killzones": 3, "benches": 4, "logistics": 4, "industry": 7}
TURN_USUAL = 2
# of the slow ones, those a fight, a siege or a shut-in fort may need: each day while there is danger
# (stuck: a squad's kill order is called stuck after a day, a lever's pull after two; buildings: what an enemy breaks,
# wells, traps and forges, is counted there. `caverns` is in every pulse: lua/ai-feat-caverns.lua)
DANGER_DAILY = frozenset("siege killzones siege_lane food_store provisions homes stuck buildings".split())
# (0.111) what danger's answers are made from, the leaves apart: read_guard's word over 38 saved forts (5-23 Dec)
EARLY_SEED = frozenset("""alarm_foes alerts army arrivals buildings captives civ_alert_shelter dead deep diplomacy
    entrances fights field_watch food_store hazards health homes hunt infection insane insane_spared jobs justice killers
    killzones lake_cistern lures military mood_help mood_stock moods muster near_gates necro order_desk orders
    others_on_map patient_water projects provisions siege siege_lane society stocks stuck supplies taverns tantrums
    thirst threats trade water way_out well_safety welfare werewatch world wounded""".split())
EARLY_SEEN: set = set()          # and what they read since this process began (note_urgent)
# actions that change none of these sections, whatever their rule read
ORDER_ACTIONS = frozenset({"work_order", "cancel_work_order", "orders_first", "dismiss_alerts"})
ORDER_LEAVES = frozenset({"labor", "offices", "siege_lane", "miasma", "cleanup", "traffic", "floors",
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
    if names is None and (calm or turns()) and KEEP_AFTER_ACTIONS and grown(last_full):
        names = _by_rule(last_full, results, calm)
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
            bad = s.pop("_errors", None)
            if isinstance(bad, dict) and any(k in bad for k in game_speed.watched()):
                return False                         # (its empty default would read as calm once the mark is gone)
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


def turns() -> bool:
    """The slow sections by turns (else the full report every second calm day)."""
    return bool(_cfg("faster_report_on") and _cfg("faster_turns_on"))


def early_on() -> bool:
    return turns() and bool(_cfg("early_report_on"))


def note_urgent(proposals) -> None:
    """The sections the answers to danger were made from this cycle."""
    from urgent_pace import only_urgent
    for p in only_urgent(list(proposals or [])):
        EARLY_SEEN.update(getattr(p, "reads", None) or ())


def early_split(last_full: dict, names: list) -> tuple[list, list]:
    """(what this cycle asks for, what waits for the day's report): all of it now but in an early cycle."""
    if not (last_full.pop("early", False) and early_on()):
        return names, []
    need = EARLY_SEED | EARLY_SEEN
    return [n for n in names if n in need], [n for n in names if n not in need]


def top_up(last_full: dict, pulse: dict, old: list, ask) -> bool:
    """The sections `old` read now and put into the pulse (ask(names) -> the bridge's report of tier "more"). False:
    they did not come."""
    if not early_on() or not old:
        return False
    got = ask(old)
    if not (isinstance(got, dict) and got.get("tier") == "more" and got.get("fort") == pulse.get("fort")
            and not got.get("_bridge_stale") and not set(old) - built(got)):
        return False
    for n in old:
        if n in got:
            pulse[n] = got[n]
    extra = pulse.get("sections_extra")
    pulse["sections_extra"] = (extra if isinstance(extra, list) else []) + old
    p, q = pulse.get("perf"), got.get("perf")
    if isinstance(p, dict) and isinstance(q, dict):              # (perf.jsonl: both reports' time)
        for k in ("sections", "cached", "cache_age"):
            if isinstance(q.get(k), dict):
                p[k] = {**(p[k] if isinstance(p.get(k), dict) else {}), **{n: v for n, v in q[k].items() if n in old}}
        if isinstance(p.get("total_ms"), (int, float)) and isinstance(q.get("total_ms"), (int, float)):
            p["total_ms"] += q["total_ms"]
    return True


def limit_ticks(last_full: dict) -> int:
    """How old the kept report may be for a pulse to stand on it (in danger over_day() looks at each section)."""
    if not grown(last_full):
        return DAY_TICKS
    if turns():
        return int(_cfg("faster_report_full_days") * DAY_TICKS)
    return 2 * DAY_TICKS if calm() else DAY_TICKS


def leaves() -> frozenset:
    """The slow sections no danger concerns."""
    return (SLOW_CACHED | SLOW_LIVE | SLOW_TURNS) - DANGER_DAILY


def over_day(last_full: dict, pulse: dict) -> list[str]:
    """The kept sections this pulse did not bring that were read over a game day ago, the leaves apart: no
    report in danger stands on them. A section never seen read counts as the full report's."""
    ages = kept_ages(last_full, pulse, None)
    known = _known(last_full.get("state"))
    return sorted(k for k, a in ages.items() if a["days"] > 1 and k in known and k not in leaves() and k not in ("date",))


def day_tier(last_full: dict, now: int) -> str:
    """The tier of the cycle a new game day starts at tick `now` (year and all): "day" when
    the last full report is under two days old in a calm grown fort, else "daily"."""
    full = last_full.get("state")
    d = full.get("date") if isinstance(full, dict) else None
    t = _tick(full)
    if t is None or not isinstance(d.get("year"), int) or not grown(last_full) or not (turns() or calm()):
        return "daily"
    year, tick = divmod(now, 336 * DAY_TICKS)
    last_full["day_at"] = tick
    return "day" if d["year"] == year and 0 <= tick - t < limit_ticks(last_full) else "daily"


def _known(full) -> dict:
    """What the bridge calls a section, by the full report's perf section: also those that were nil then."""
    p = full.get("perf") if isinstance(full, dict) else None
    known = p.get("sections") if isinstance(p, dict) else None
    return known if isinstance(known, dict) else {}


def day_sections(last_full: dict, danger: bool = False) -> list[str]:
    """The sections a day report reads beside the pulse's own: all but the slow ones, and of these those
    whose turn it is (danger: every one but the leaves)."""
    full = last_full.get("state")
    known = _known(full)
    slow = SLOW_CACHED | SLOW_LIVE | (SLOW_TURNS if turns() else frozenset())
    skip = {"date"} | set(META) | set(last_full.get("pulse_keys") or [])
    out = [k for k in known if isinstance(k, str) and k not in slow and k not in skip]
    if turns():
        out += [k for k in slow if k in known and k not in skip
                and (danger and k in DANGER_DAILY or _turn_up(last_full, k))]
    return sorted(out)


def _turn_up(last_full: dict, name: str) -> bool:
    """Whether a slow section was read long enough ago (the bridge's own cache age counted in)."""
    t0, now = _tick(last_full.get("state")), last_full.get("day_at")
    at = last_full.get("read_at") if isinstance(last_full.get("read_at"), dict) else {}
    ra = at.get(name) if isinstance(at.get(name), dict) else {}
    t = ra.get("tick") if isinstance(ra.get("tick"), int) else t0
    if not isinstance(now, int) or not isinstance(t, int):
        return True
    age = (now - t) / DAY_TICKS + float(ra.get("base") or 0.0)
    return age > TURN_DAYS.get(name, TURN_USUAL) - 0.5         # (a day's look comes 1.0 to 1.1 days after the last)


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


def _by_rule(last_full: dict, results, calm_now: bool = True) -> list[str] | None:
    """What to read again after actions some of which name no section (see the top)."""
    slow = SLOW_LIVE | (SLOW_CACHED | SLOW_TURNS if turns() else frozenset())
    if turns():                     # (what is due by turns the day's own report asks for)
        keep = slow - (frozenset() if calm_now else DANGER_DAILY)
        skip = {"date"} | set(META) | set(last_full.get("pulse_keys") or [])
        names = sorted(k for k in _known(last_full.get("state")) if k not in keep and k not in skip)
    else:
        names = day_sections(last_full)
    for p, r in results or []:
        got = invalidated([(p, r)])
        if got is None:
            reads = getattr(p, "reads", None)
            kind = (getattr(p, "action", None) or {}).get("type")
            if not isinstance(r, dict) or not isinstance(r.get("ok"), bool):
                return None                       # a lost answer: nobody knows what it did
            if kind in ORDER_ACTIONS:
                got = (reads or frozenset()) & (slow - ORDER_LEAVES)
            elif reads is None:
                if not early_on():
                    return None
                got = frozenset(k for k in _known(last_full.get("state")) if k not in ("date", *META)
                                and k not in (last_full.get("pulse_keys") or ()))
            else:
                got = reads & slow
        names += [n for n in sorted(got) if n not in names]
    return names


def stale(last_full: dict) -> list[str]:
    """The sections the next pulse must read again ([] for none)."""
    s = last_full.get("stale")
    return [n for n in s if isinstance(n, str)] if isinstance(s, list) else []


def built(pulse) -> set:
    """What a report's bridge built, those that came out nil too (perf.sections; sections_extra; its keys)."""
    out = set(_known(pulse))
    if isinstance(pulse, dict):
        extra = pulse.get("sections_extra")
        out |= {k for k in pulse if isinstance(k, str)} | {n for n in (extra if isinstance(extra, list) else []) if isinstance(n, str)}
    return out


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
