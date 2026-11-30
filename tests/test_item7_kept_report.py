"""(item7 b) A kept report's sections carry their age; a time-critical one
past a short limit is stale, not fresh (brain/report_keep.py, brain/overseer.py
get_state, brain/read_guard.py kept_stale).

- each kept section's read time (game tick, real second) in LAST_FULL["read_at"]
  (all of them on a full report, theirs on a pulse's absorbed ones); a pulse
  cycle's report has perf.kept_age {name: {"days", "real_s"}}
- the time-critical ones (KEPT_CRITICAL: threats, squads, gates, the beasts
  below ...) past one game hour or three real minutes are asked again in the
  next pulse (critical_due), and a rule that read one still past it has its
  steps naming ids or tiles held: "held: ... kept ... (stale ...)", told apart
  from "read failed section" (F4's stale vs unread)

Evidence: the 27 Nov foundation round's builders: a kept report's uncached
sections (threats among them) could be up to a day old on a pulse cycle and
were read as fresh.

    python tests/test_item7_kept_report.py
"""

from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import make_test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import memstore  # noqa: E402
import overseer  # noqa: E402
import report_keep as RK  # noqa: E402
import read_guard as RG  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402

overseer.THROTTLE_MEMORY_SAVE = False
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
TMP = Path(tempfile.mkdtemp())
memstore.FORTS_DIR = TMP / "forts"
memstore.LEGACY_FILE = TMP / "overseer-memory.json"
overseer.say = lambda m: None
CFG = dict(PLANNER_CONFIG)
CLOCK = [1000.0]


def _before():
    shutil.rmtree(memstore.FORTS_DIR, ignore_errors=True)
    overseer.LAST_FULL.clear()
    RK.REFRESH_CRITICAL = True
    CLOCK[0] = 1000.0


test = make_test(before=_before)
overseer.time.monotonic = lambda: CLOCK[0]      # the real clock, the test's


def rep(tick, **secs):
    r = {"fort": "F", "date": {"year": 250, "tick": tick}, "tier": "daily"}
    r.update(secs)
    return r


class Fake:
    """A bridge: the full report and the pulse (fort, date, military) plus --sections."""

    def __init__(self):
        self.s = copy.deepcopy(BASE)
        self.s["tier"] = "daily"
        self.s["threats"] = {"marker": 0}
        self.calls = []

    def state(self, include_units=True, tier=None, **kw):
        self.calls.append((tier, kw.get("sections")))
        out = copy.deepcopy(self.s)
        if tier == "pulse":
            keep = ["fort", "date", "military"] + list(kw.get("sections") or [])
            out = {k: out[k] for k in keep if k in out}
            out["tier"] = "pulse"
        return out

    def at(self, tick):
        self.s["date"] = dict(self.s["date"], tick=tick)


# --- report_keep: the ages ---------------------------------------------------------------

@test("a full report: each section's read time; a pulse: the kept ones' age in game days and real seconds")
def _():
    lf = {"state": rep(1000, threats={"a": 1}, stocks={})}
    RK.read_full(lf, lf["state"], 10.0)
    assert lf["read_at"]["threats"] == {"tick": 1000, "mono": 10.0, "base": 0.0}
    assert "date" in lf["read_at"] and "tier" not in lf["read_at"]
    ages = RK.kept_ages(lf, {"date": {"tick": 1600}, "stocks": {}}, 130.0)
    assert ages["threats"] == {"days": 0.5, "real_s": 120.0}, ages
    assert "stocks" not in ages, "a section the pulse carried is no kept one"


@test("an absorbed section ages from its own read, not the full report's; cache_age set right")
def _():
    lf = {"state": rep(1000, threats={"a": 1}, needs={})}
    RK.read_full(lf, lf["state"], 10.0)
    p1 = {"date": {"tick": 1600}, "threats": {"a": 2}, "perf": {"cache_age": {"threats": 0}}}
    RK.absorb(lf, p1, ["threats"], 70.0)
    assert lf["state"]["threats"] == {"a": 2} and lf["read_at"]["threats"]["tick"] == 1600
    p2 = {"date": {"tick": 1660}}
    merged = dict(lf["state"], perf={"cache_age": {"threats": 0.6, "needs": 0.6}})
    RK.mark_ages(merged, lf, p2, 80.0)
    ka = merged["perf"]["kept_age"]
    assert ka["threats"] == {"days": 0.05, "real_s": 10.0} and ka["needs"]["days"] == 0.55, ka
    assert merged["perf"]["cache_age"]["threats"] == 0.1 and merged["perf"]["cache_age"]["needs"] == 0.6


@test("the limits: six game hours or three real minutes, whichever comes first")
def _():
    assert not RK.critical_over({"days": 0.24, "real_s": 60})
    assert RK.critical_over({"days": 0.26, "real_s": 1})
    assert RK.critical_over({"days": 0.0, "real_s": 200}), "a paused or slow game: real minutes"
    assert not RK.critical_over({"days": 0.0, "real_s": None})
    assert not RK.critical_over(None)


@test("critical_due: by the last report seen and the game's speed lately; off with REFRESH_CRITICAL")
def _():
    lf = {"state": rep(1000, threats={}, needs={}, military={})}
    RK.read_full(lf, lf["state"], 0.0)
    assert RK.critical_due(lf, 1.0) == [], "just read"
    RK.seen(lf, {"date": {"tick": 1030}}, 3.0)            # 10 ticks a real second
    assert lf["tps"] == 10.0
    due = RK.critical_due(lf, 28.0)                       # ~280 ticks since the read: under six hours
    assert due == [], due
    due = RK.critical_due(lf, 32.0)                       # ~320 ticks: past it
    assert "threats" in due and "military" in due and "needs" not in due, due
    RK.REFRESH_CRITICAL = False
    assert RK.critical_due(lf, 6.0) == []


# --- get_state -----------------------------------------------------------------------------

@test("get_state: the pulse cycle's report marks the kept sections' ages; the next pulse asks the critical ones "
      "again (not the ones the pulse carries)")
def _():
    b = Fake()
    b.at(1000)
    overseer.get_state(b, "daily")
    b.at(1600)
    CLOCK[0] += 30
    s = overseer.get_state(b, "pulse")
    assert b.calls[-1] == ("pulse", None), b.calls      # the first pulse: nothing known to be old yet
    ka = s["perf"]["kept_age"]
    assert ka["threats"] == {"days": 0.5, "real_s": 30.0}, ka
    assert "military" not in ka, "the pulse carried it"
    b.s["threats"] = {"marker": 1}
    CLOCK[0] += 1
    b.at(1620)
    s = overseer.get_state(b, "pulse")
    asked = b.calls[-1][1] or []
    assert "threats" in asked and "military" not in asked, b.calls[-1]
    assert s["threats"] == {"marker": 1} and "threats" not in s["perf"]["kept_age"]
    assert overseer.LAST_FULL["read_at"]["threats"]["tick"] == 1620


@test("get_state: an older bridge that leaves the asked sections out: the full report, as before")
def _():
    class Old(Fake):
        def state(self, include_units=True, tier=None, **kw):
            kw.pop("sections", None)
            return Fake.state(self, include_units, tier)
    b = Old()
    b.at(1000)
    overseer.get_state(b, "daily")
    b.at(1600)
    CLOCK[0] += 400                                     # past the real minutes: threats is due
    s = overseer.get_state(b, "pulse")
    assert b.calls[-1] == (None, None) and s["tier"] == "daily", b.calls


# --- read_guard: stale is not fresh, and not unread ----------------------------------------

def guarded(s, action, rule="build"):
    def a_rule(st, props):
        st.get("threats")
        props.append(Proposal(rule, dict(action), "x", 4))
    props, notes = [], []
    RG.call(a_rule, (s, props), {}, s, props, notes, CFG, set())
    return props, notes


TILE = {"type": "start_project", "kind": "workshops", "x": 1, "y": 2, "z": 3}
PLAIN = {"type": "start_project", "kind": "workshops"}


@test("a rule that read threats kept half a day: its step naming a tile held as stale; one naming none goes")
def _():
    s = {"_errors": {}, "threats": {}, "perf": {"kept_age": {"threats": {"days": 0.5, "real_s": 30.0}}}}
    props, notes = guarded(s, TILE)
    assert not props and len(notes) == 1 and "kept 12.0 game hours and 0.5 real minutes ago (stale" in notes[0], notes
    assert "failed" not in notes[0]
    props, notes = guarded(s, PLAIN)
    assert props and not notes


@test("fresh enough, a section the pulse carried, or a section that isn't time-critical: nothing held")
def _():
    for ka in ({"threats": {"days": 0.02, "real_s": 20.0}}, {}, {"needs": {"days": 0.9, "real_s": 900.0}}):
        s = {"_errors": {}, "threats": {}, "perf": {"kept_age": ka}}
        props, notes = guarded(s, TILE)
        assert props and not notes, (ka, notes)


@test("three real minutes alone make it stale (a paused game); a defence step still goes")
def _():
    s = {"_errors": {}, "threats": {}, "perf": {"kept_age": {"threats": {"days": 0.0, "real_s": 400.0}}}}
    props, _n = guarded(s, TILE)
    assert not props
    props, _n = guarded(s, {"type": "squad_orders", "squad_id": 3, "kill": [9]}, rule="squad_attack")
    assert props, "a defence step is never held"


@test("unread and stale told apart: a failed threats says failed")
def _():
    s = {"_errors": {"threats": "boom"}, "threats": {}, "perf": {"kept_age": {"threats": {"days": 0.5}}}}
    props, notes = guarded(s, TILE)
    assert not props and notes == ["held: build read failed section threats"], notes


@test("plan() on real reports with every non-pulse critical section kept half a day: only steps naming ids or "
      "tiles can be held (here none: the plan is the same)")
def _():
    from planner import Memory, plan
    for f in ("test_fort.json", "real/enxah-0.104.52-y73-winter.json", "real/region2-0.83-y62-spring.json"):
        st = json.loads((ROOT / "tests" / "fixtures" / f).read_text(encoding="utf-8"))
        fresh, _n = plan(copy.deepcopy(st), Memory())
        st["perf"] = {"kept_age": {k: {"days": 0.5, "real_s": 600.0}
                                   for k in ("threats", "deep", "killers", "necro", "captives")}}
        kept, notes = plan(st, Memory())
        gone = [p for p in fresh if p.action not in [q.action for q in kept]]
        assert all(RG.names_ids_or_tiles(p) for p in gone), (f, [p.rule for p in gone])
        assert [p.action for p in kept] == [p.action for p in fresh], f
        assert all("read section" in n for n in notes if "(stale: read before" in n)


finish()
