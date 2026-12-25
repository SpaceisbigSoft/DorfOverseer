"""(0.110, 2.7) The full report every second calm day in a grown fort, and by turns (brain/report_keep.py).

    python tests/test_110_speed_reports.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import make_test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import game_speed  # noqa: E402
import overseer  # noqa: E402
import report_keep as rk  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

LUA = (ROOT / "lua" / "ai-bridge-sections.lua").read_text(encoding="utf-8")
PULSE = re.findall(r"'(\w+)'", re.sub(r"--[^\n]*", "", LUA[LUA.index("PULSE_SECTIONS = {"):LUA.index("TIERS = {")]))
YEAR = 336 * 1200
CALM = {"others_on_map": {"threats": []}, "civ_alert": False, "threats": {"were": []}, "world": {}, "hazards": {},
        "tantrums": {}, "military": {}}


def _before():
    overseer.LAST_FULL.clear()
    PLANNER_CONFIG["faster_report_on"] = True
    PLANNER_CONFIG["faster_turns_on"] = False        # (the first round's rule; the turns have their own tests below)
    rk.KEEP_AFTER_ACTIONS = True
    game_speed.reset()
    game_speed.LAST.update(at=1.0, why="")


test = make_test(before=_before)


def report(tick=5000, year=250, ms=1400, **kw):
    s = {**copy.deepcopy(CALM), "fort": {"site_id": 1, "world": "W"}, "date": {"year": year, "tick": tick}, "tier": "daily",
         "bridge_version": "x", "dwarves": {"total": 100}, "supplies": {"n": 1}, "health": {"n": 1},
         "labor": {"n": 1}, "offices": {"n": 1}, "needs": {"n": 1}, "new_section": {"n": 1}, "_timing": {}, **kw}
    s["perf"] = {"total_ms": ms, "sections": {k: 1.0 for k in s if k not in ("tier", "_timing")}, "cached": {}}
    return s


class Game:
    """The bridge's side of --tier and --sections (lua/ai-bridge.lua build_state_body)."""

    def __init__(self, s):
        self.s, self.calls = s, []

    def state(self, include_units=True, tier=None, sections=None):
        self.calls.append((tier, sections))
        out = copy.deepcopy(self.s)
        if tier != "pulse":
            return out
        extra = [n for n in sections or [] if n in self.s["perf"]["sections"] and n not in PULSE]
        out = {k: v for k, v in out.items() if k in PULSE + extra + ["perf", "_timing"]}
        out["tier"] = "pulse"
        out["perf"]["sections"] = {k: v for k, v in out["perf"]["sections"].items() if k in PULSE + extra}
        if extra:
            out["sections_extra"] = extra
        return out

    def day(self, ticks=1300):
        self.s["date"]["tick"] += ticks
        d = self.s["date"]
        tier = rk.day_tier(overseer.LAST_FULL, d["year"] * YEAR + d["tick"])
        return tier, overseer.get_state(self, tier)


def rule(kind, reads=None):
    p = NS(action={"type": kind})
    if reads is not None:
        p.reads = frozenset(reads)
    return p


@test("every second calm day is a day report: all but the slow sections read afresh")
def _():
    g = Game(report())
    assert g.day()[0] == "daily"
    for k in ("supplies", "health", "labor", "needs", "new_section"):
        g.s[k] = {"n": 2}
    tier, s = g.day()
    assert tier == "day" and g.calls[-1][0] == "pulse", g.calls[-1]
    assert s["supplies"] == s["health"] == s["new_section"] == {"n": 2}, "a section nobody listed is read each day"
    assert s["labor"] == s["needs"] == {"n": 1}, "the slow ones wait a day"
    assert not (set(g.calls[-1][1]) & (rk.SLOW_LIVE | rk.SLOW_CACHED))
    tier, s = g.day()
    assert tier == "daily" and s["labor"] == {"n": 2}, tier
    assert g.day()[0] == "day"


@test("switched off, in a small fort, in danger and in a new year: the full report each day, as before")
def _():
    g = Game(report())
    g.day()
    PLANNER_CONFIG["faster_report_on"] = False
    assert g.day()[0] == "daily"
    PLANNER_CONFIG["faster_report_on"] = True
    game_speed.LAST["why"] = "a siege"
    assert g.day()[0] == "daily"
    game_speed.LAST["why"] = ""
    small = Game(report(ms=300))
    overseer.LAST_FULL.clear()
    small.day()
    assert small.day()[0] == "daily"
    g.s["date"].update(year=251, tick=0)
    assert g.day()[0] == "daily"


@test("a danger found by a day report: the full report at once")
def _():
    g = Game(report())
    g.day()
    g.s["civ_alert"], g.s["labor"] = True, {"n": 2}
    tier, s = g.day()
    assert tier == "day" and g.calls[-1] == (None, None) and s["labor"] == {"n": 2}, g.calls


@test("a cap that lets two days pass between looks: every look is a full one")
def _():
    g = Game(report())
    g.day()
    assert g.day(2500)[0] == "daily"


@test("an action that names no section: calm, its rule's slow sections are read again; in danger all of them")
def _():
    g = Game(report())
    g.day()
    res = [(rule("assign_labor", ["labor", "needs", "stocks"]), {"ok": True})]
    assert "labor" in rk.after_actions(overseer.LAST_FULL, res, calm=True)
    g.s["labor"] = {"n": 2}
    g.s["offices"] = {"n": 2}
    s = g.day()[1]
    assert s["labor"] == {"n": 2} and s["offices"] == {"n": 1}
    assert rk.after_actions(overseer.LAST_FULL, res, calm=False) is None and not overseer.LAST_FULL


@test("a work order leaves the dwarves' labours; a step of no known rule or a lost answer clears the report")
def _():
    g = Game(report())
    g.day()
    full = copy.deepcopy(overseer.LAST_FULL)
    got = rk.after_actions(overseer.LAST_FULL, [(rule("work_order", ["labor", "farms_kitchen"]), {"ok": True})], calm=True)
    assert "labor" not in got and "farms_kitchen" in got
    for res in ([(rule("scan_entrances"), {"ok": True})], [(rule("assign_labor", ["labor"]), {"ok": None})], [(None, {"ok": True})]):
        overseer.LAST_FULL.clear()
        overseer.LAST_FULL.update(copy.deepcopy(full))
        assert rk.after_actions(overseer.LAST_FULL, res, calm=True) is None, res


@test("a section that is nil now is not kept from the day before")
def _():
    g = Game(report())
    g.day()
    g.s.pop("health")
    s = g.day()[1]
    assert "health" not in s


@test("the planner's rules sign their steps with what they read")
def _():
    import read_guard
    from planner_core import Proposal
    out = []

    def r(s, props):
        s.get("labor")
        props.append(Proposal("x", {"type": "assign_labor"}, "", 1))
    s = {"labor": {}}
    read_guard.call(r, (s, out), {}, s, out, [], {}, set())
    assert out[0].reads == {"labor"}


@test("the lists fit the bridge: cached there, live there, none in the pulse")
def _():
    cached = set(re.findall(r"SECTION_CACHE_DAYS\.(\w+)", LUA))
    blk = LUA[LUA.index("SECTION_CACHE_DAYS = {"):]
    cached |= set(re.findall(r"(\w+) = \d", blk[:blk.index("}")]))
    assert rk.SLOW_CACHED == cached, rk.SLOW_CACHED ^ cached
    assert not rk.SLOW_TURNS & (rk.SLOW_LIVE | rk.SLOW_CACHED)
    assert set(rk.TURN_DAYS) | rk.DANGER_DAILY <= rk.SLOW_TURNS | rk.SLOW_LIVE | rk.SLOW_CACHED
    assert not (rk.SLOW_LIVE | rk.SLOW_CACHED | rk.SLOW_TURNS) & (set(PULSE) | set(rk.KEPT_CRITICAL) - {"killzones"})
    everything = LUA + "".join(p.read_text(encoding="utf-8") for p in (ROOT / "lua").glob("ai-feat-*.lua"))
    for n in rk.SLOW_LIVE | rk.SLOW_TURNS:
        assert re.search(rf"\b{n} = ", everything), n


def turns(g):
    PLANNER_CONFIG["faster_turns_on"] = True
    g.day()
    return g


SLOW = {"labor": {"n": 1}, "offices": {"n": 1}, "siege_lane": {"n": 1}, "killzones": {"n": 1}, "stock_word": {"n": 1}}


@test("by turns: the full report every fourth day, each slow section on its own day between, none older than its turn")
def _():
    g = turns(Game(report(**SLOW)))
    read = {k: [0] for k in SLOW}
    tiers = []
    for day in range(1, 13):
        for k in SLOW:
            g.s[k] = {"n": day}
        tier, s = g.day()
        tiers.append(tier)
        for k in SLOW:
            if s[k]["n"] == day:
                read[k].append(day)
        assert s["supplies"] == {"n": 1} and (tier == "daily" or "supplies" in g.calls[-1][1])
        assert s["tier"] == tier
    assert tiers.count("daily") == 3, tiers
    gaps = {k: max(b - a for a, b in zip(v, v[1:])) for k, v in read.items()}
    assert all(gaps[k] <= rk.TURN_DAYS.get(k, rk.TURN_USUAL) for k in SLOW), gaps
    assert gaps["labor"] == 2 and gaps["offices"] >= 3, gaps


@test("by turns, in danger: a day report with all but the leaves; the first sight of it is followed by a full one")
def _():
    g = turns(Game(report(**SLOW)))
    g.day()
    g.s["civ_alert"] = True
    for k in SLOW:
        g.s[k] = {"n": 7}
    tier, s = g.day()                                  # the lane was last read two days ago: not in danger
    assert tier == "day" and g.calls[-1] == (None, None) and s["siege_lane"] == {"n": 7}
    game_speed.LAST["why"] = "the civilian alarm"
    for k in SLOW:
        g.s[k] = {"n": 8}
    tier, s = g.day()
    assert tier == "day" and g.calls[-1][0] == "pulse", g.calls[-1]
    assert s["siege_lane"] == s["killzones"] == {"n": 8} and s["offices"] == {"n": 7}
    assert not rk.DANGER_DAILY & rk.leaves()


@test("(the review) an event's pulse that shows a danger does not stand on sections over a day old")
def _():
    for on in (False, True):
        overseer.LAST_FULL.clear()
        g = Game(report(tick=5000, **SLOW))
        PLANNER_CONFIG["faster_turns_on"] = on
        g.day(0)
        assert g.day()[0] == "day"
        g.s["date"]["tick"], g.s["civ_alert"] = 6500, True
        s = overseer.get_state(g, "pulse")
        assert g.calls[-1] == (None, None) and s["tier"] == "daily", (on, g.calls[-1])
    g.s["date"]["tick"] = 6800                         # (read 300 ticks ago: the pulse is enough)
    overseer.get_state(g, "pulse")
    assert g.calls[-1][0] == "pulse"


@test("(the review) a section the bridge did not build though asked: the full report")
def _():
    for on in (False, True):
        overseer.LAST_FULL.clear()
        g = Game(report())
        PLANNER_CONFIG["faster_turns_on"] = on
        g.day()
        real = g.state
        g.state = lambda include_units=True, tier=None, sections=None: real(include_units, tier, [])
        g.s["supplies"] = {"n": 9}
        assert g.day()[1]["supplies"] == {"n": 9} and g.calls[-1][0] is None


@test("(the review) a section that was nil in the full report is asked for, and there once it has something")
def _():
    s0 = report()
    s0["perf"]["sections"]["seldom"] = 0.0
    g = turns(Game(s0))
    assert "seldom" in rk.day_sections(overseer.LAST_FULL)
    g.day()
    assert g.calls[-1][0] == "pulse"
    g.s["seldom"] = {"n": 1}
    assert g.day()[1]["seldom"] == {"n": 1}


@test("(the review) a report with a failed danger section is not calm")
def _():
    s = report()
    assert rk.calm(s)
    assert not rk.calm({**s, "_errors": {"military": "x"}}) and rk.calm({**s, "_errors": {"farms": "x"}})


@test("by turns: an action in danger that names no section leaves only the leaves its rule did not read")
def _():
    g = turns(Game(report(**SLOW)))
    got = rk.after_actions(overseer.LAST_FULL, [(rule("civ_alert", ["offices", "threats"]), {"ok": True})], calm=False)
    assert {"supplies", "siege_lane", "killzones", "offices"} <= set(got) and "labor" not in got, got
    overseer.LAST_FULL.pop("stale")
    got = rk.after_actions(overseer.LAST_FULL, [(rule("civ_alert", ["offices"]), {"ok": True})], calm=True)
    assert "offices" in got and not {"labor", "siege_lane"} & set(got)
    # (0.111) reads not known: everything again, by the day's report; before, the kept report was cleared
    assert {"labor", "offices", "needs", "supplies"} <= set(rk.after_actions(
        overseer.LAST_FULL, [(rule("civ_alert"), {"ok": True})], calm=False))
    PLANNER_CONFIG["early_report_on"] = False
    try:
        assert rk.after_actions(overseer.LAST_FULL, [(rule("civ_alert"), {"ok": True})], calm=False) is None
    finally:
        PLANNER_CONFIG["early_report_on"] = True


@test("perf.jsonl: the day reports, the reports' whole time and who is on the map")
def _():
    import perf
    m = perf.Meter(write=False, clock=iter(range(0, 1000, 10)).__next__)
    st = {"tier": "pulse", "sections_extra": [f"s{i}" for i in range(12)]}
    m.note("k", 0, 0.0)
    row = m.note("k", 1200, 900.0, 2, {"total_ms": 600.0, "sections": {}, "units": {"citizens": 90}}, state=st)
    assert row["day"] == 1 and row["day_ms"] == 600.0 and row["reports_ms"] == 600.0 and row["pulse"] == row["full"] == 0
    assert row["units"] == {"citizens": 90}
    import bridge
    m.note("k", 2400, 900.0, 2)
    bridge.note_call_ms(100.0, 20)
    bridge.note_call_ms(50.0)
    row = m.note("k", 3600, 1050.0, 4, {"total_ms": 5.0, "sections": {}, "lua_mb": [40, 55]}, state={"tier": "day"})
    assert (row["game_ms"], row["wait_ms"], row["lua_mb"], row["day"]) == (20.0, 80.0, [40, 55], 1), row


@test("(lupa) rock and air by their tile type alone, the rest as read; the units by kind")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute("""
        U = {}
        function reqscript(n) error('none') end
        function unit(t) return t end
        dfhack = {maps = {getTileType = function(x) if x < 0 then return nil end return x end},
          units = {isDead = function(u) return u.dead end, isActive = function(u) return not u.gone end,
                   isCitizen = function(u) return u.own end, isInvader = function(u) return u.inv end,
                   isGreatDanger = function(u) return false end, isVisitor = function(u) return u.guest end,
                   isAnimal = function(u) if u.bad then error('x') end return u.beast end, isTame = function(u) return u.tame end}}
        df = {tiletype = {attrs = {[1] = {shape = 7}, [2] = {shape = 8}}}, tiletype_shape = {[7] = 'WALL', [8] = 'FLOOR'},
          global = {world = {units = {all = {1, 2, 3}, active = {{own = true}, {dead = true, own = true}, {inv = true}, {guest = true},
            {beast = true, tame = true}, {beast = true}, {gone = true}, {bad = true}}}}}}
    """)
    src = (ROOT / "lua" / "ai-cavern-ways.lua").read_text(encoding="utf-8")
    fn = src[src.index("function rock_first"):src.index("function map_blocks")]
    L.execute(fn)
    L.execute("READS = 0; q = rock_first(function(x) READS = READS + 1; return {shape = 'read', x = x} end)")
    assert L.eval("q(1, 0, 0).shape") == "WALL" and L.globals().READS == 0
    assert L.eval("q(2, 0, 0).shape") == "read" and L.eval("q(-1, 0, 0).shape") == "read"
    L.execute((ROOT / "lua" / "ai-unit-kinds.lua").read_text(encoding="utf-8"))
    got = dict(L.eval("counts()"))
    assert got == {"citizens": 1, "dead": 1, "foes": 1, "visitors": 1, "animals": 1, "wild": 1, "others": 1, "all": 3}, got


if __name__ == "__main__":
    finish()
