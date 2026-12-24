"""(0.109, t1) Two failures of the bench of 23 Dec 20:05 on 0.107.0 (fort B's copy, 11 dwarves).

goblins (scn-20261223200904-92df): five at the map's edge. The hatch shut at day 1.3; at day
3.65, all five over 60 tiles off and in sight, the watcher opened it "found open" since the
gatehouse's bridge had never come up; a goblin under a tree 40 tiles west (x68 y156 z169) read
as inside the fort and the gate guard, three recruits, was sent at it: two dead.
two (scn-20261223203603-3806): the alarm down after three marmots (day 15), five goblins on
day 25: held down by the switch (2 s left), then by "3 min and 2 game days", to the run's end.

    python tests/test_109_t1_fights.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None                    # (two of these files end in a bare finish(): only their helpers here)
import test_hunt as TH  # noqa: E402
import test_item15_alarm_hold as TA  # noqa: E402
import test_k48_gates as TK  # noqa: E402
harness.finish = finish
from planner import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
import planner_alarm as PA  # noqa: E402
import planner_military_few as FEW  # noqa: E402
import planner_switch as SW  # noqa: E402
from planner_core import abs_tick  # noqa: E402

CFG = dict(PLANNER_CONFIG)


# --- the gate ---------------------------------------------------------------------------------

def lost_pull(invader=True, switch=True, seen_up=False):
    """The hatch shut and the bridge's pull queued with an enemy near; the pull taken away, the enemy 100 tiles off."""
    L, M = TK.gates_world(dist=5)
    L.execute("""local M, sw = ...
      local old = M.reqscript
      M.reqscript = function(n)
        if n == 'ai-feat-gates' then return {on = function() return true end, SWITCH = {lost_close = sw}, count = function() end} end
        return old(n)
      end""", M, switch)
    L.execute("DANGERS = {{id = 17059, pos = {x = 0, y = 0, z = 0}, invader = %s}}" % str(invader).lower())
    M.check()
    assert M.GATES.closed[1] is True and L.eval("B[7].door_flags.forbidden") is True
    if seen_up:
        L.execute("DO_PULL(91, 8)")
        M.check()
        L.execute("B[8].gate_flags.raised = false")
    M.DIST = 100
    L.execute("B[91].jobs = {}")
    L.execute("df.global.cur_year_tick = df.global.cur_year_tick + 11 * 100")
    M.check()
    return L, M


@test("goblins in sight, 100 tiles off, the bridge never up since the close: the hatch stays shut, the bridge pulled again")
def _():
    need_lua()
    L, M = lost_pull()
    assert M.GATES.closed[1] is True and L.eval("B[7].door_flags.forbidden") is True, "opened with invaders in sight"
    assert len(TK.lst(L.eval("B[91].jobs"))) == 1, "the bridge's pull not asked again"


@test("as before: no invader about; a bridge that was up and was let down (the player's pull); switched off")
def _():
    need_lua()
    for kw in ({"invader": False}, {"seen_up": True}, {"switch": False}):
        L, M = lost_pull(**kw)
        assert not M.GATES.closed[1] and L.eval("B[7].door_flags.forbidden") is False, kw


# --- under a tree -----------------------------------------------------------------------------

@test("a goblin under a tree at x68 y156 z169 is on the surface for the hunt's targets, under a roof inside")
def _():
    need_lua()
    for canopy, want in ((True, "surface"), (False, "inside")):
        lua, env, w = TH.world()
        lua.execute("""local env, c = ...
          local old = env.reqscript
          env.reqscript = function(n)
            if n == 'ai-gates' then return {GATES = {closed = {}}, canopy_at = function() return c end} end
            return old(n)
          end""", env, canopy)
        TH.unit(lua, w, id=17059, name="Goblin", f={"danger": True, "invader": True},
                pos={"x": 68, "y": 156, "z": 100}, group=1)
        got = {t["id"]: t["region"] for t in TH.report(lua, env, w)["targets"]}
        assert got == {17059: want}, got


@test("canopy_at: the open surface under a crown, not a room under a roof, not rock; off by its switch")
def _():
    need_lua()
    L, M = TK.gates_world()
    L.execute("""local M = ...
      SWITCHES = {}
      M.reqscript = function(n) if n == 'ai-feat-gates' then return {SWITCH = SWITCHES} end error(n) end
      M.tile = function(x) if x == 3 then error('unread') end return {canopy = x == 1} end""", M)
    assert [M.canopy_at(x, 0, 0) for x in (1, 2, 3)] == [True, False, False]
    L.execute("SWITCHES.canopy = false")
    assert M.canopy_at(1, 0, 0) is False


# --- the guard --------------------------------------------------------------------------------

def guard(n, mp):
    return {"id": 192, "name": "the guard", "members": n, "guarding": True, "ai_orders": 1, "orders": 1,
            "power": {"armed": n, "power": mp, "melee_power": mp, "weapons": {"axe": n}, "best_skill": 0}}


def sent(squads, dist, cfg=CFG):
    t = {17059: {"id": 17059, "name": "Goblin", "invader": True, "layer": "upper_levels", "size": 6099,
                 "can_reach_dwarves": True, "distance_to_nearest_dwarf": dist}}
    p: list = []
    FEW.guards_in({}, cfg, squads, [17059], t, set(), p)
    return [x.action["squad_id"] for x in p]


@test("three recruits at the gate, one goblin inside, 0.75 to 1: they hold it; one at a dwarf's side brings them; a strong guard goes")
def _():
    assert sent([guard(3, 2.4)], 40) == []
    assert sent([guard(3, 2.4)], 3) == [192]
    assert sent([guard(3, 6.0)], 40) == [192]
    assert sent([guard(8, 2.4)], 40) == [192], "more than a handful: as before"
    assert sent([guard(3, 2.4)], 40, dict(CFG, gear_guards_few=0)) == [192]


# --- the alarm --------------------------------------------------------------------------------

def goblins(ids, invader=True):
    return [{"id": i, "name": "Goblin", "invader": invader, "can_reach_dwarves": True, "layer": "upper_levels",
             "size": 6099, "distance_to_nearest_dwarf": 150} for i in ids]


def second_danger(rows, after_s, cfg=CFG, drink=200):
    """The alarm of the run up for three marmots, down on facts 48 s (4.1 days) later; `rows` come after_s real seconds after."""
    m = Memory()
    fps = {"perf": {"fps": 100}}

    def go(w, on, action, why, threats):
        s = dict(fps, date=TA.at(w), wall_time=w, civ_alert=on, stocks={"drink": drink}, others_on_map={"threats": threats})
        SW.note_switches(s, m)
        props, notes = [Proposal("threat_alert", dict(action), why, 0)], []
        PA.govern_alarm(s, m, cfg, props, notes)
        for p in props:
            SW.note_switch(p, {"ok": True}, s, m)
            m.ai_alert_raised = p.action["on"]
            PA.note_alarm_change(m, abs_tick(s), p.action["on"], p.reason, wall=w)
        return [p for p in props if p.action == action]
    assert go(0.0, False, TA.ON, "3 threat(s) can reach the dwarves", goblins((17094, 17095, 17096), invader=False))
    m.ext["alarm"]["up"]["foes"] = {str(i): ["Giant Hoary Marmot", "here"] for i in (17094, 17095, 17096)}
    TA.idle(m)
    old, PA._facts_off = PA._facts_off, lambda *a, **k: True          # (every enemy it was up for is gone)
    try:
        assert go(48.0, True, TA.OFF, PA.FACTS_WHY, [])
    finally:
        PA._facts_off = old
    TA.idle(m)
    return bool(go(48 + after_s, False, TA.ON, f"{len(rows)} threat(s) can reach the dwarves", rows))


FIVE = (17111, 17112, 17113, 17114, 17115)


@test("two: five new goblins in reach 119 s after the alarm came down (and 20 s): it sounds at once")
def _():
    assert second_danger(goblins(FIVE), 119)
    assert second_danger(goblins(FIVE), 122)
    assert second_danger(goblins(FIVE), 20)


@test("held as before: one or two far ones, no invaders, the enemies it was up for, no drink, switched off")
def _():
    assert not second_danger(goblins(FIVE[:2]), 122)
    assert not second_danger(goblins(FIVE, invader=False), 122)
    assert not second_danger(goblins((17094, 17095, 17096)), 122)
    assert not second_danger(goblins(FIVE), 122, drink=0)
    assert not second_danger(goblins(FIVE), 122, dict(CFG, alarm_band_min=0))


if __name__ == "__main__":
    finish()
