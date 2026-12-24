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
from features import f_alarm as FA  # noqa: E402
import planner_military_few as FEW  # noqa: E402
import planner_switch as SW  # noqa: E402
from planner_core import abs_tick  # noqa: E402

CFG = dict(PLANNER_CONFIG)


# --- the gate ---------------------------------------------------------------------------------

def lost_pull(invader=True, switch=True, seen_up=False, then="", looks=1):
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
    L.execute("local M = ...; " + then, M)
    for _ in range(looks):
        M.check()
    return L, M


@test("review: the bridge caught lowering, rising or unread for one look, then down: not taken for one that was up")
def _():
    need_lua()
    for flag in ("lowering", "raising"):
        L, M = lost_pull(then=f"B[8].gate_flags.{flag} = true")
        L.execute(f"B[8].gate_flags.{flag} = false")
        M.check()
        assert M.GATES.closed[1] is True and L.eval("B[7].door_flags.forbidden") is True, flag
    L, M = lost_pull(then="FLAGS = B[8].gate_flags; B[8].gate_flags = nil")
    L.execute("B[8].gate_flags = FLAGS")
    M.check()
    assert M.GATES.closed[1] is True and L.eval("B[7].door_flags.forbidden") is True, "unread"


HATCH = """local g = M.GATES.entrances[1].equipment[1]
g.lever_driven, g.drive_lever, g.drive_ai = true, 95, true
B[7].door_flags.forbidden, B[7].door_flags.closed = false, false
M.pull_instant = function(l) table.insert(PULLS, l); if l == 95 and not STUCK then B[7].door_flags.closed = true end return true end
"""


@test("review: the lever's hatch reads open behind the bridge still to come up: shut again, the entrance not let go; "
      "a hatch that won't shut leaves the bridge's close going on")
def _():
    need_lua()
    L, M = lost_pull(then=HATCH)
    assert M.GATES.closed[1] is True and TK.lst(L.eval("PULLS")) == [95] and L.eval("B[7].door_flags.closed") is True
    assert len(TK.lst(L.eval("B[91].jobs"))) == 1, "the close pull cancelled"
    L, M = lost_pull(then="STUCK = true; " + HATCH, looks=3)
    assert M.GATES.closed[1] is True and len(TK.lst(L.eval("B[91].jobs"))) == 1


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

def guard(n, mp, **k):
    return dict({"id": 192, "name": "the guard", "members": n, "guarding": True, "ai_orders": 1, "orders": 1,
            "power": {"armed": n, "power": mp, "melee_power": mp, "weapons": {"axe": n}, "best_skill": 0}}, **k)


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


@test("review: the guard's own number is counted, others on the intruder only in the odds; another order is no fight under way")
def _():
    def go(other, guards):
        t = {i: {"id": i, "name": "Goblin", "invader": True, "layer": "upper_levels", "size": 6099,
                 "can_reach_dwarves": True, "distance_to_nearest_dwarf": 40} for i in (1, 2, 3)}
        p = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 7, "kill": [1, 2, 3]}, "sent now", 0)]
        FEW.guards_in({}, CFG, [other, guards], [1, 2, 3], t, set(), p)
        return [x.action["squad_id"] for x in p[1:]]
    busy = guard(2, 1.6, id=7, guarding=False, kill_ids=[])
    assert go(busy, guard(4, 5.0)) == [], "0.7 to 1 with the two others, far from any dwarf"
    assert go(dict(busy, kill_ids=[1, 2, 3]), guard(4, 5.0)) == [192], "a fight under way is helped"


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


@test("review: two seen behind the gate when it came down and one new since are no new band; three new ones are")
def _():
    m = Memory()
    s = {"date": TA.at(48), "stocks": {"drink": 200}, "others_on_map": {"threats": goblins((1, 2, 3))}}
    m.atlas = {"lockdown": {"new": 5, "seen": [1, 2]}}
    PA.note_alarm_change(m, abs_tick(s), False, "x", wall=48.0)
    m.atlas = {"lockdown": {"new": abs_tick(s) + 1200, "seen": [1, 2, 3]}}
    s["date"] = TA.at(96)
    assert FA.new_band(s, m, CFG) == 0
    s["others_on_map"]["threats"] = goblins((3, 4, 5))
    assert FA.new_band(s, m, CFG) == 3


@test("review: an older save loaded: neither the cap nor the hold of a lowering still to come keeps the alarm down")
def _():
    s = {"date": TA.at(0), "wall_time": 60.0, "civ_alert": False, "stocks": {"drink": 200}, "perf": {"fps": 100},
         "others_on_map": {"threats": goblins((1, 2, 3))}}
    m, later = Memory(), abs_tick(s) + 80 * 1200
    m.atlas = {"lockdown": {"new": later - 9000, "seen": [1, 2, 3]}}
    PA.note_alarm_change(m, later, False, PA.REACH_CAP_WHY + " 3 days", wall=48.0)
    m.atlas["lockdown"]["new"] = abs_tick(s)
    assert PA.reach_raise_held(s, m, CFG, [1, 2, 3]) == ""
    assert FA.new_band(s, m, CFG) == 3
    sw = type("S", (), {"record": lambda self: {"on": False, "at": 48.0}})()
    on = [Proposal("threat_alert", dict(TA.ON), "1 threat(s) can reach the dwarves", 0)]
    one = dict(s, others_on_map={"threats": goblins((1,))})
    assert PA._rehold(one, m, CFG, sw, on) == ""


SHELTER = """local env, c = ...
  local old = env.reqscript
  env.reqscript = function(n) if n == 'ai-gates' then return {GATES = {}, canopy_at = function(x, y, z) return c and x == 5 end} end return old(n) end"""


@test("review: the shelter's report and its refresh take a goblin under a tree (or beside it, up in it) for outside too")
def _():
    need_lua()
    import test_h5_shelter_plan as TP
    from lua_modules_util import module_src
    for canopy in (True, False):
        lua = TK.LuaRuntime(unpack_returned_tuples=True)
        env, _w = lua.execute(TP.FAKE, module_src("ai-shelter-plan.lua"))
        lua.execute(SHELTER, env, canopy)
        grid = lua.table()
        grid[env.K(5, 5, 100)] = env.INSIDE
        for x in (5, 6):
            assert env.inside_any(grid, lua.eval("function(x) return {{id = 1, x = x, y = 5, z = 100}} end")(x)) is not canopy
    text = (ROOT / "lua" / "ai-shelter-plan.lua").read_text(encoding="utf-8")
    assert text.count("inside_danger_key(") == 4


@test("review: a ramp's open top is no roof: a goblin on a wooded slope is under the tree; under a floor he is not")
def _():
    need_lua()
    L, M = TK.gates_world()
    L.execute("""local M = ...
      local up = {[1] = 'top', [2] = 'leaf'}
      SHAPES = {top = {shape = 'RAMP_TOP', material = 'AIR'}, leaf = {shape = 'BRANCH', material = 'TREE'},
                floor = {shape = 'FLOOR', material = 'STONE'}}
      UP = {'top', 'leaf'}
      local enums = {}
      dfhack.maps = {getTileType = function(x, y, z) return UP[z] end}
      df.tiletype = {attrs = setmetatable({}, {__index = function(_, k) return SHAPES[k] end})}
      df.tiletype_shape = setmetatable({attrs = setmetatable({}, {__index = function() return {walkable = false} end})},
                                       {__index = function(_, k) return k end})
      df.tiletype_material = setmetatable({}, {__index = function(_, k) return k end})""", M)
    assert M.under_tree(0, 0, 0) is True
    L.execute("UP = {'top', 'floor', 'leaf'}")
    assert M.under_tree(0, 0, 0) is False


if __name__ == "__main__":
    finish()
