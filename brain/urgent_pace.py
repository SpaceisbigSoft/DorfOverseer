"""(0.107.2) The urgent pace: cycles between two game days while it matters.

One cycle a game day is the overseer's own choice (overseer_loop.PLAN_EVERY_TICKS):
1200 ticks at the game's 100 a second are 12 s, the poll adds a second, and of these
13 s the AI's calls take 0.9-1.8 s. A dwarf bleeds to death, a siege walks in and a
were bites within that day. So while the last report shows something urgent
(reasons) a small report is read and acted on every `urgent_pace_ticks` (a quarter
day, 3 s at full speed); the daily full report goes on as ever. Between the days
only the answers to danger go (only_urgent: the emergency rules and the survival and
defence steps); the rest is planned once a day as before.

What starts one: the last report's reasons, or the status poll's `watch` (counts taken
in the game every poll, lua/ai-pace-watch.lua) going up: an enemy come in sight, a
dwarf bleeding, one gone berserk or changed. (An arrival, an invasion, a death or evil
weather was already an event with a cycle of its own.)

What it may cost: after an early cycle the next waits until its time is at most
`urgent_pace_share` of the whole (0.2, beside the daily cycle's 0.07-0.12: over 11,000
rows of perf.jsonl the game kept 98-99% of its speed while the AI's share was under
0.2, 94-96% at 0.2-0.3, 85% over 0.3), so a big
fort or a busy PC slows it down by itself; twice as far apart while the game runs
slowly. A reason that stays (a beast sealed in its cavern, a chronic patient) has the
quarter days for its first days (DAYS), then half days as long again, then none until
it ends or grows.

`urgent_pace_on` False: a cycle a day, as before.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, limit_exempt, wildlife_threat
from util import is_num as _num

__all__ = ["URGENT_CONFIG", "DAYS", "reasons", "only_urgent", "Pace"]

URGENT_CONFIG = {
    "urgent_pace_on": True,
    "urgent_pace_ticks": 300,        # game ticks between two cycles (at least)...
    "urgent_pace_min_s": 2.0,        # ...and real seconds from one's end to the next...
    "urgent_pace_share": 0.2,        # ...and the early cycles' own time at most this share of the whole
    # (0.111) an enemy that reaches the dwarves, the alarm up: in its first days (DAYS) a larger share
    "urgent_pace_danger_share": 0.35,
    # (0.111) between the days only what planner_slot_order calls survival or defence (hold_classes, made for a crisis,
    # calls crafts, trade and the dumps survival too: in the siege of 25 Dec they went at every look)
    "urgent_vital_on": True,
}
PLANNER_CONFIG.update({k: v for k, v in URGENT_CONFIG.items() if k not in PLANNER_CONFIG})
# the game days a reason has at the quarter day (then as many at half a day)
DAYS = {"danger": 14, "alarm": 14}
DAYS_USUAL = 5
GONE_TICKS = TICKS_PER_DAY           # a reason away this long has ended: its days start afresh
# (0.111) the searches that wait for the day: slices of a long survey, no answer to any danger
NOT_BETWEEN = frozenset({"survey_water"})
WATCH = ("foes", "hurt", "mad", "changed", "inside")
WATCH_TICKS = 100                    # after a cycle, at the earliest, for a count gone up
WATCH_WORDS = {"foes": "an enemy came in sight", "hurt": "a dwarf is bleeding", "mad": "a dwarf went berserk",
               "changed": "a dwarf changed shape", "inside": "an invader is within the walls"}


def _n(v) -> int:
    return int(v) if _num(v) and v > 0 else 0


def _count(d, k) -> int:
    v = _d(d).get(k)
    return len(v) if isinstance(v, (list, dict)) else _n(v)


def _fires_near(s: dict) -> int:
    """(0.118w) Fires within `hazard_near` tiles of a dwarf, burning grass too (threats.fire): `hazards.burning`
    is who stands in magma, so the fire guard moved with a fire once a day."""
    near = PLANNER_CONFIG.get("hazard_near")
    near = near if _num(near) else 20
    spots = _l(_d(_d(s.get("threats")).get("fire")).get("spots"))
    return 1 if any(_num(_d(x).get("near")) and x["near"] <= near for x in spots) else 0


def reasons(s: dict) -> dict:
    """{reason: how much of it} in this report. What wasn't read gives none: the
    daily cycle looks again."""
    out = {}
    try:
        o = _d(s.get("others_on_map"))
        rows = [t for t in _l(o.get("threats")) if isinstance(t, dict)]
        foes = [t for t in rows if t.get("can_reach_dwarves") is True and not t.get("caged")
                and (t.get("attacking") or not wildlife_threat(t))]
        # (reachable ones the list doesn't show are counted too)
        extra = max(0, _n(o.get("threats_that_can_reach_dwarves"))
                    - sum(1 for t in rows if t.get("can_reach_dwarves") is True))
        w = _d(s.get("werewatch"))
        found = {
            "danger": len(foes) + extra,
            "alarm": 1 if s.get("civ_alert") is True else 0,
            "hurt": _n(_d(s.get("dwarves")).get("needs_medical_care")),
            "cursed": _count(w, "loose"),
            "thirst": _n(_d(s.get("thirst")).get("dehydrated")),
            "stranded": _count(s.get("well_safety"), "feet"),
            "rage": sum(_n(_d(s.get("tantrums")).get(k)) for k in ("loose", "berserk")) + _count(s.get("fights"), "now"),
            "fire": _count(s.get("hazards"), "burning") + _count(_d(_d(s.get("env_hazards")).get("magma")), "loose")
                    + _fires_near(s),
        }
        out = {k: n for k, n in found.items() if n}
    except Exception:  # noqa: BLE001  (an odd report: the daily pace)
        pass
    return out


def only_urgent(proposals: list) -> list:
    """Between the days: the emergency rules, and the survival and defence steps."""
    from hold_classes import step_class
    from planner_slot_order import vital
    strict = PLANNER_CONFIG.get("urgent_vital_on", True) is not False

    def keep(p):
        try:
            if strict and (getattr(p, "action", None) or {}).get("type") in NOT_BETWEEN:
                return False
            if strict:
                return vital(p)
            return limit_exempt(p.rule) or step_class(p) in ("survival", "defence")
        except Exception:  # noqa: BLE001  (not known: it goes, the limits still hold)
            return True
    return [p for p in proposals if keep(p)]


def _cfg(k):
    v = PLANNER_CONFIG.get(k)
    return v if _num(v) else URGENT_CONFIG[k]


def _on() -> bool:
    return PLANNER_CONFIG.get("urgent_pace_on", True) is not False


class Pace:
    """The main loop's: watch() each poll, due() when no other cycle is, begin() and
    end() round every cycle."""

    def __init__(self):
        self.book: dict = {}         # reason -> {from, seen, n}
        self.now: list = []          # the reasons with days left at the last cycle
        self.every = 0               # ticks between two cycles now (0: none early)
        self.counts: dict = {}       # the watch's last counts
        self.rose: list = []         # those gone up since the last cycle
        self.began = 0.0
        self.hot = False             # (0.111) danger or the alarm among the reasons, in its first days
        self.free_at = float("-inf")   # no early cycle before this (monotonic)
        self.said = False

    def watch(self, st: dict) -> None:
        w = st.get("watch")
        if not isinstance(w, dict):
            return                       # not read: the next one is compared with the last that was (0.107.4)
        for k in WATCH:
            n = w.get(k)
            if not _num(n):
                continue
            if k in self.counts and n > self.counts[k] and k not in self.rose:
                self.rose.append(k)
            self.counts[k] = n

    def leave(self) -> None:
        """No fort loaded: the next one's counts are not compared with this one's."""
        self.counts, self.rose = {}, []

    def rested(self, mono: float) -> bool:
        return not _on() or mono >= self.free_at

    def due(self, now: int, last: int, mono: float, slow: bool = False, acting: bool = True) -> list:
        """Why a cycle is due between the days ([]: none)."""
        if not _on() or not acting or last is None or now < last or not self.rested(mono):
            return []
        if self.rose and now - last >= WATCH_TICKS:
            return [WATCH_WORDS[k] for k in self.rose]
        if self.every and now - last >= self.every * (2 if slow else 1):
            return list(self.now)
        return []

    def event(self) -> list:
        """(0.111) An event's cycle while an enemy is about: one more look at him. The fort's own work waits for the day."""
        return list(self.now) if _on() and self.hot else []

    def ask(self, last_full: dict) -> None:
        """The wounded are looked after from a section the small report lacks."""
        last_full["early"] = True        # (0.111) report_keep.early_split
        if ("hurt" in self.now or "hurt" in self.rose) and isinstance(last_full.get("state"), dict) \
                and "health" in last_full["state"]:
            stale = last_full.setdefault("stale", [])
            if "health" not in stale:
                stale.append("health")

    def begin(self, mono: float) -> None:
        self.began = mono

    def end(self, mono: float, now: int, found, say=None, early: bool = False) -> None:
        took = max(0.0, mono - self.began)
        self.rose = []
        found = found if isinstance(found, dict) and _on() else {}
        for k in [k for k, r in self.book.items() if not 0 <= now - r["seen"] < GONE_TICKS + 300 and k not in found
                  or now < r["from"]]:
            del self.book[k]
        quarter = half = self.hot = False
        self.now = []
        for k, n in found.items():
            r = self.book.get(k)
            if r is None or n > r["n"]:
                r = self.book[k] = {"from": now, "seen": now, "n": n}
            r["seen"] = now
            if n == r["n"]:
                r.pop("less", None)
            else:                        # (0.107.4) fewer for a whole day: more than that is news again
                less = r.setdefault("less", [now, n])
                less[1] = max(less[1], n)
                if now - less[0] >= GONE_TICKS:
                    r["n"] = less[1]
                    del r["less"]
            days, most = (now - r["from"]) / TICKS_PER_DAY, DAYS.get(k, DAYS_USUAL)
            if days < 2 * most:
                self.now.append(k)
                quarter, half = quarter or days < most, True
                self.hot = self.hot or k in DAYS and days < most
        share = min(1.0, max(0.02, float(_cfg("urgent_pace_share")), float(_cfg("urgent_pace_danger_share")) if self.hot else 0.0))
        self.free_at = max(self.free_at, mono + max(float(_cfg("urgent_pace_min_s")), took * (1 - share) / share if early else 0.0))
        self.every = int(_cfg("urgent_pace_ticks")) * (1 if quarter else 2) if half else 0
        if say and bool(self.now) != self.said:
            self.said = bool(self.now)
            say(f"Urgent ({', '.join(self.now)}): a cycle every {self.every} ticks until it is over."
                if self.said else "Nothing urgent any more (or it stays as it is): a cycle a game day again.")

    def poll(self, usual: float) -> float:
        return min(usual, 1.0) if _on() and (self.every or self.rose) else usual
