"""(0.106 fps) DF's speed cap: raised when the owner asks, lowered in danger.

All six forts of 5 Dec ran at DF's default cap of 100 ticks a second with 7
dwarves and with 100 (plan/reports/W6-dfhack.md). config.json:

    "game_speed_cap": 300        ticks a second (50-1000); absent: DF's own
                                 cap is left alone, nothing here acts

The overseer's loop calls Governor.step() each poll. The cap goes up once the
reports have been calm for fps_calm_s real seconds, a game day and two reports
in a row, and back to DANGER_CAP at the first report with a danger (danger()):
a threat that can reach the dwarves, invaders, a siege, a were in beast form outside its cell
or a cursed dwarf near the change, somebody berserk or in a tantrum, the
civilian alarm, the AI's gates shut, or something the game lets go of unless the
brain renews it by the game's clock (_leased). A report that could not be read, or none
for STALE_S seconds, is a danger too. Between reports the game's own watcher
(lua/ai-feat-fps.lua, every 100 ticks) lowers it by itself, also when the
overseer goes silent.

The AI must keep up, too (keep_pace): it takes a few steps each time it thinks, about
once a game day at DF's default speed. At a raised cap a day is over sooner (4 s at
300, 1.2 s at 1000) while a report, a plan and its orders still take 1-3 s real, more
with six games on one PC. When it thinks less than every PACE_DAYS_MAX game days, the
cap comes down by itself to what the AI can follow, and up again in steps when there
is room; never above what config.json asks for, never under DANGER_CAP.

The owner's hand wins: when DF's cap is not what the AI set last (a `setfps`
typed in DFHack), the AI leaves it alone until DF is restarted.

f_fps.py notes each cycle's report here (note_report); the state is one
process's, as the overseer has one game.
"""

from __future__ import annotations

import time

import util
from util import as_dict as _d, as_list as _l, date_tick, is_num as _num

CONFIG_KEY = "game_speed_cap"
CAP_MIN, CAP_MAX = 50, 1000
DANGER_CAP = 100                 # DF's default: every fight so far was fought at it
STALE_S = 120.0                  # no report this long (real seconds): not known to be calm
RETRY_S = 20.0                   # an ask that failed is tried again after
POLL_MIN_S = 0.5                 # each poll starts a dfhack-run (~35 ms)
SMALL_FORT, BIG_FORT = 60, 150   # dwarves: slowness judged by the least floor up to the one, in full from the other
SMALL_SHARE = 0.6
PACE_DAYS_MAX = 2.5              # game days between two thoughts, the middle one of PACE_N: more is too fast
PACE_DAYS_AIM = 1.5              # the cap is lowered to about this many
PACE_DAYS_ROOM = 1.4             # all of PACE_N under this: a quarter more is tried
PACE_N = 5

FPS_CONFIG = {
    "fps_on": True,
    "fps_fights_on": True,    # (0.110, 1.4) a squad out to kill, a fight, the first days of something urgent: held at 100
    "fps_calm_s": 60,            # calm this many real seconds (and a game day) before the cap goes up
}

READ = ("others_on_map", "civ_alert", "threats", "world", "hazards", "tantrums", "military")   # what danger() goes by


def watched() -> tuple:
    """The sections danger() goes by now; the fights only while they hold the cap (fps_fights_on)."""
    return READ + (("fights",) if _fight_on() else ())


NEAR_CHANGE = "a cursed dwarf near the change"       # (ruler_place.danger knows it by this)

LAST: dict = {}                  # the last report's word (note_report)


def reset() -> None:
    """For the tests, and when another fort is loaded."""
    LAST.clear()
    LAST.update(at=None, why="no report yet", calm_at=None, calm_tick=None, calm_n=0, tick=None,
                cap=None, ours=False, owner=False, have=False, pop=None, sealed=[], calm_s=FPS_CONFIG["fps_calm_s"],
                gaps=[], pace_cap=None, urgent="", fights=None, requested_cap=None)


reset()


def _on(cfg=None) -> bool:
    if cfg is None:
        from planner_config import PLANNER_CONFIG as cfg
    return bool(cfg.get("fps_on", True))


def configured_cap(cfg: dict | None = None) -> tuple[int | None, str]:
    """(the cap config.json asks for or None, what is wrong with it)."""
    if cfg is None:
        from dfhack import read_config
        cfg = read_config()
    v = _d(cfg).get(CONFIG_KEY)
    if v is None:
        return None, ""
    if not _num(v) or not CAP_MIN <= v <= CAP_MAX:
        return None, f"config.json's {CONFIG_KEY} is {v!r}, not a number from {CAP_MIN} to {CAP_MAX}"
    return int(v), ""


# --- the danger ---------------------------------------------------------------------------

def _were_near(s: dict) -> str:
    """A cursed dwarf not shut in a cell, with the change close (or a moon not read)."""
    w = _d(s.get("threats")).get("were")
    if w == []:                      # (Lua's empty table)
        return ""
    if not isinstance(w, dict) or not (isinstance(w.get("list"), list) or w.get("list") == {}):
        return "the cursed could not be read"
    rows = [x for x in _l(w.get("list")) if isinstance(x, dict) and not (x.get("sealed") is True and x.get("locked"))]
    if not rows:
        return ""
    from planner_core import PLANNER_CONFIG
    from planner_threats import moon_change_close
    if any(x.get("changed") for x in rows):
        return "one of the fort's cursed is in beast form"
    if not _num(w.get("moon_phase")):
        return "a cursed dwarf in the fort and the moon is not known"
    return NEAR_CHANGE if moon_change_close(_l(w.get("changes")), w["moon_phase"],
                                               PLANNER_CONFIG) else ""


def _leased(s: dict) -> str:
    """What the game's side lets go of when the brain has not asked again for a few game
    days: the cavern recall (ai-threats-seal SEAL_PLAN_STALE, 3 days), the weather's keep-in
    (WK_STALE_TICKS, 2 days), an armed Drop (ai-drop RENEW_TICKS, 3 days). A cycle takes real
    seconds: at a raised cap the lease ran out between two of them (3 days are 12 s at 300,
    under 4 at 1000), and the dwarves went back to the beast or out into the cloud."""
    if _d(_d(s.get("threats")).get("cavern_recall")).get("on") is True:
        return "the dwarves are called up from the caverns"
    n = _d(_d(s.get("society")).get("weather_keep_in")).get("members")
    if _num(n) and n > 0:
        return "the civilians are kept in from evil weather"
    if _d(s.get("drop")).get("state") in ("armed", "fired"):
        return "the Drop is armed"
    return ""


def _fight_on() -> bool:
    from planner_config import PLANNER_CONFIG
    return bool(PLANNER_CONFIG.get("fps_fights_on", True))


def fighting(s: dict) -> str:
    """(0.110) The fort's own fights, which no danger on the map need show: a hunt on birds or a beast
    out of the dwarves' reach. A hunt gone badly is called back at the next look: 1200 ticks at 100,
    up to three times as many at 300."""
    for q in _l(_d(s.get("military")).get("squads")):
        q = _d(q)
        gone = set(_l(q.get("kill_dead"))) | set(_l(q.get("kill_spared")))
        if any(i not in gone for i in _l(q.get("kill_ids"))):
            return "a squad is out to kill"
    return "a fight" if _l(_d(s.get("fights")).get("now")) else ""


def danger(s: dict, memory=None) -> str:
    """Why the game must not run fast now ("" when the report says calm)."""
    o = s.get("others_on_map")
    if not isinstance(o, dict) or "error" in o or not isinstance(o.get("threats"), list):
        return "the threats on the map could not be read"
    if not isinstance(s.get("civ_alert"), bool):
        return "the civilian alarm could not be read"
    # (a section that failed is an empty default by now: digest.normalize)
    bad = [k for k in watched() if k in _d(s.get("_errors")) or "error" in _d(s.get(k))]
    if bad:
        return f"the report's {bad[0]} could not be read"
    sieges = _d(s.get("world")).get("sieges")        # (none at all: the field is left out)
    if sieges is not None and not isinstance(sieges, list) and sieges != {}:
        return "the sieges could not be read"
    from fresh_start import calm_verdict
    from planner_military_weres import were_beasts
    if were_beasts(s):
        return "a werebeast is loose"
    why, _threat = calm_verdict(s, memory)
    if why:
        return why[0]
    if any(isinstance(e, dict) and e.get("active") for e in _l(sieges)):
        return "a siege"
    return _were_near(s) or _leased(s) or (fighting(s) if _fight_on() else "")


def keep_pace(tick: int, cap, ours: bool) -> None:
    """(0.108.1) The game days since the last report, while the AI's own cap is up: LAST["pace_cap"]
    is the most the AI can follow (None: no limit known)."""
    before, gaps = LAST["tick"], LAST["gaps"]
    # (0.118y) brought down all the way to DANGER_CAP by this very limit, it is measured there too: nothing else ever took it up again
    low = _num(cap) and cap == DANGER_CAP and _num(LAST["pace_cap"]) and LAST["pace_cap"] <= DANGER_CAP
    if not (ours and _num(cap) and (cap > DANGER_CAP or low) and _num(LAST["cap"]) and abs(LAST["cap"] - cap) < 0.5
            and before and tick >= before):
        gaps.clear()                 # another cap, or an older save: measured afresh
        return
    if tick == before:               # the game stood still (a trade screen, an answer): no pace to measure
        return
    gaps.append((tick - before) / util.DAY_TICKS)
    del gaps[:-PACE_N]
    if len(gaps) < PACE_N:
        return
    mid = sorted(gaps)[PACE_N // 2]
    if mid > PACE_DAYS_MAX:
        LAST["pace_cap"] = max(DANGER_CAP, int(cap * PACE_DAYS_AIM / mid) // 10 * 10)
        gaps.clear()
    elif LAST["pace_cap"] and max(gaps) <= PACE_DAYS_ROOM:
        LAST["pace_cap"] = min(CAP_MAX, max(int(cap), LAST["pace_cap"]) * 5 // 4)
        gaps.clear()


def note_report(s: dict, memory=None, cfg: dict | None = None, now: float | None = None) -> None:
    """Each cycle's report: calm or not, the cap in force, the population."""
    now = time.monotonic() if now is None else now
    d = _d(s.get("date"))
    dated = all(util.is_int(d.get(k)) for k in ("year", "tick"))
    tick = date_tick(d) if dated else 0
    try:
        why = danger(s, memory) if dated else "the date could not be read"
    except Exception as e:  # noqa: BLE001  (a report that can't be judged is not calm)
        why = f"the danger could not be judged ({type(e).__name__})"
    g = _d(s.get("game_speed"))
    try:                             # (a were sealed in its cell turns every moon: no danger)
        from planner_military_weres import sealed_were_ids
        sealed = sorted(sealed_were_ids(s))[:30]
    except Exception:  # noqa: BLE001
        sealed = []
    seen = _d(g.get("danger"))       # the game's watcher still sees one
    if not why and seen:
        why = f"{seen.get('why') or 'a danger'} seen in the game"
    if why or (LAST["tick"] or 0) > tick or LAST["at"] is None or now - LAST["at"] > STALE_S:
        LAST.update(calm_at=None, calm_tick=None, calm_n=0)
    if not why:
        if LAST["calm_at"] is None:
            LAST.update(calm_at=now, calm_tick=tick, calm_n=0)
        LAST["calm_n"] += 1
    pop = _d(s.get("dwarves")).get("total")
    calm_s = _d(cfg).get("fps_calm_s")
    if dated:
        keep_pace(tick, g.get("cap"), g.get("ours") is True)
    LAST.update(at=now, why=why, tick=tick, sealed=sealed, have=_num(g.get("cap")),
                cap=g["cap"] if _num(g.get("cap")) else None, ours=g.get("ours") is True,
                fights=g["fights"] if isinstance(g.get("fights"), bool) else None,
                owner=g.get("owner") is True, pop=pop if util.is_int(pop) else None,
                calm_s=calm_s if _num(calm_s) else FPS_CONFIG["fps_calm_s"])


# --- the cap --------------------------------------------------------------------------------

def note_urgent(pace) -> None:
    """(0.110) The loop's urgent pace, each poll: while it looks every quarter day (the first days of a
    wound, a thirst, a were) or the game's watch rose, the game runs at 100. A look takes real seconds:
    at 300 the quarter day (1 s) would be most of one."""
    try:
        from urgent_pace import PLANNER_CONFIG as cfg
        first = pace.every and pace.every <= cfg.get("urgent_pace_ticks", 300)
        LAST["urgent"] = ", ".join(pace.now) if first else ", ".join(pace.rose)
        if LAST["urgent"] and _fight_on():           # the calm is counted anew once it is over
            LAST.update(calm_at=None, calm_tick=None, calm_n=0)
    except Exception:  # noqa: BLE001  (not known: the report's own word stands)
        LAST["urgent"] = ""


def calm_ready(now: float) -> bool:
    """Calm for long enough that the cap may go up: fresh, two reports, the time, a game day."""
    return (LAST["at"] is not None and now - LAST["at"] <= STALE_S and not LAST["why"] and LAST["calm_n"] >= 2
            and now - LAST["calm_at"] >= LAST["calm_s"] and LAST["tick"] - LAST["calm_tick"] >= util.DAY_TICKS)


def wanted(cap: int, now: float) -> tuple[int, str]:
    """(the cap to have now, why). step() lets a change up wait for calm_ready, whatever this says."""
    low = min(cap, DANGER_CAP)
    if LAST["at"] is None or now - LAST["at"] > STALE_S:
        return low, "no fresh report"
    if LAST["why"]:
        return low, LAST["why"]
    if LAST["urgent"] and _fight_on():
        return low, f"urgent: {LAST['urgent']}"
    if _num(LAST["cap"]) and LAST["ours"] and LAST["cap"] > low:
        return cap, "calm"
    return (cap, "calm") if calm_ready(now) else (low, "calm, but not for long enough yet")


class Governor:
    """One loop's hand on DF's cap. step() never raises."""

    def __init__(self, say=print, cap=None, cfg=None):
        self.say = say
        self.cap, bad = (cap, "") if cap is not None else configured_cap(cfg)
        LAST["requested_cap"] = self.cap
        if bad:
            say(f"Game speed: {bad}: DF's own cap is left alone.")
        self.tried_at, self.tried, self.told = float("-inf"), None, None

    def _tell(self, line: str) -> None:
        if line != self.told:
            self.told = line
            self.say(line)

    def _act(self, bridge, action: dict, now: float) -> dict | None:
        key = (action.get("cap"), bool(action.get("restore")))
        if key == self.tried and now - self.tried_at < RETRY_S:
            return None
        self.tried, self.tried_at = key, now
        try:
            r = bridge.act(action)
        except Exception as e:  # noqa: BLE001  (the speed never stops the overseer)
            r = {"ok": False, "error": str(e)}
        r = _d(r)
        if _num(r.get("cap")):
            LAST.update(cap=r["cap"], ours=r.get("ours") is True, owner=r.get("owner") is True)
        if not r.get("ok") and not r.get("owner"):
            self._tell(f"Game speed: the cap couldn't be changed ({str(r.get('error'))[:160]}).")
        return r

    def step(self, bridge, st: dict, now: float, may: bool = True) -> None:
        if not _d(st).get("in_fort"):        # (also a closed game: another save may come)
            if LAST["at"] is not None:
                reset()
                util.pace_reset()            # the fort's memory has its own copy of the clock
            return
        if not may or not LAST["have"]:
            return
        if self.cap is None or not _on():
            if LAST["ours"] and not LAST["owner"]:       # raised by an overseer before this one
                r = self._act(bridge, {"type": "game_speed", "restore": True}, now)
                if r and r.get("ok"):
                    self._tell(f"Game speed: DF's own cap is back ({r.get('cap'):g} ticks a second).")
            return
        if LAST["owner"]:
            self._tell(f"Game speed: DF's cap was changed by hand to {LAST['cap']:g}: left alone until DF is restarted.")
            return
        top = min(self.cap, LAST["pace_cap"] or self.cap)      # (0.108.1) no faster than the AI can think
        cap, why = wanted(top, now)
        if why == "calm" and top < self.cap:
            why = "calm; faster than this the AI doesn't keep up"
        if _num(LAST["cap"]) and abs(LAST["cap"] - cap) < 0.5:
            if not (LAST["ours"] and cap > DANGER_CAP and LAST["fights"] in (True, False) and LAST["fights"] != _fight_on()):
                return                   # (0.110) else the watcher in the game goes by another run's switch: told anew
        if not LAST["ours"] and cap < top:
            return                       # DF's own cap, never raised by us yet: nothing to lower
        if cap > LAST["cap"] and not calm_ready(now):
            return                       # never up on a danger, nor on the first calm report
        r = self._act(bridge, {"type": "game_speed", "cap": cap, "low": min(self.cap, DANGER_CAP),
                               "sealed": LAST["sealed"], **({"fights": True} if _fight_on() else {})}, now)
        if r and r.get("ok"):
            LAST["fights"] = _fight_on()
            self._tell(f"Game speed: the cap is {cap} ticks a second now ({why}).")


# --- what the cap changes elsewhere -----------------------------------------------------------

def poll_seconds(base: float, st: dict | None = None) -> float:
    """The loop's sleep: `base` at DF's default cap, less at a raised one, so a poll
    still comes about every base * 100 game ticks."""
    st = _d(st)
    cap = LAST["cap"]
    if not _on() or not _num(cap) or cap <= util.HOLD_TPS or st.get("paused") or not st.get("in_fort"):
        return base
    fps = st.get("fps")
    pace = min(cap, fps) if _num(fps) and fps > 0 else cap
    return min(base, max(POLL_MIN_S, base * util.HOLD_TPS / pace))


def slow_levels(peak, least: tuple, share: tuple, *, sample=None, cfg=None) -> tuple[float, float]:
    """(slow under, fine again over) for the median FPS. A share of the cap in force
    (at most DF's default 100: 120 at a cap of 300 is not slow; the cap not known: the
    session's best, at most 100), and less of it in a small fort: there the slowness
    is not the dwarves', and keeping newcomers away cures nothing."""
    if not _on(cfg):
        return max(least[0], share[0] * peak), max(least[1], share[1] * peak)
    cap, pop = (LAST["cap"], LAST["pop"]) if sample is None else sample
    ref = min(util.HOLD_TPS, cap if _num(cap) and cap > 0 else peak)
    k = 1.0
    if pop is not None:
        k = util.clamp(SMALL_SHARE + (1 - SMALL_SHARE) * (pop - SMALL_FORT) / (BIG_FORT - SMALL_FORT), SMALL_SHARE, 1.0)
    return max(least[0], share[0] * ref * k), max(least[1], share[1] * ref * k)
