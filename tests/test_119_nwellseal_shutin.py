"""(0.119 night wellseal) The Garden fort and the War-hold, night of 28 Dec.

Garden: the hatch over a new cavern well's stair (968, x69 y137 z163) was locked by the seal while it was ordered and not
built, Logem one level under it: 48 days, thirst 66,546, the shaft's bottom still rock. A dining hall was dug under that
hatch two days later: Logem's own pocket made the level "reached". War-hold: the cavern way 1,028 days at its last tile for
want of a door, its cavern well (90 tiles) 299 days at priority 4.

    python tests/test_119_nwellseal_shutin.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_saved = harness.test, harness.make_test, harness.finish
harness.test, harness.finish = (lambda name: (lambda f: f)), (lambda *a, **k: None)
harness.make_test = lambda **k: (lambda name: (lambda f: f))
import test_110_beasts_seal as BS  # noqa: E402
import test_1094_stair_reached as SR  # noqa: E402
import test_live_fixes as LF  # noqa: E402
import test_r47_wellsafe as S  # noqa: E402
harness.test, harness.make_test, harness.finish = _saved
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

HATCH = {"x": 71, "y": 58, "z": 70}


# --- 1. the seal --------------------------------------------------------------------------------------------

def seal_rig():
    lua = S.LuaRuntime(unpack_returned_tuples=True)
    E = lua.execute(S._const("test_k51_cavern_r3.py", "THREATS_GAME"), module_src("ai-threats.lua"))
    G, t = E.G, lua.table_from
    G.mods["ai-gates"] = t({"GATES": t({"entrances": t([])})})
    G.mods["ai-builder"] = t({"well_lids": lambda *a: t([])})
    G.mods["ai-well-safety"] = t({"fort_doors": lambda *a: t([t({"project_id": 67, "x": 20, "y": 20, "z": 30})]),
                                  "door_blocked": lambda o, *a: None, "door_seal_skip": lambda o, *a: None})
    b = G.bld(968, "Hatch")
    G.tiles["20,20,30"] = b
    b.stage = 0
    b.getBuildStage, b.getMaxBuildStage = lua.eval("function(b) return b.stage end"), lua.eval("function() return 3 end")
    d = E.load_state()
    E.gather_openings(d, 0)
    E.reqscript("ai-util").site_put(E.STATE_KEY, d)
    return E, b, lambda: E.seal_cavern("all caverns", t({}), False, False, 1, 5, True)


@test("the seal never locks a hatch that is ordered and not built; it waits, and locks it once it stands")
def _():
    need_lua()
    E, b, seal = seal_rig()
    r = seal()
    assert b.door_flags.forbidden is False and not r.ok and r.waiting is True, dict(r)
    b.stage = 3
    r = seal()
    assert r.ok and r.locked == 1 and b.door_flags.forbidden is True, dict(r)


def garden_well(held=True, **more):
    """The well at `held`: its hatch over the stair's top step, the last level and the step beside it rock."""
    S._reset()
    kw = {"held": S.LUA.table_from({"z": 63, "stair": S.LUA.table_from({"x": 71, "y": 58})})} if held else {}
    S.add_project(S.well_rec(67, phase="dig", fort_door=S.LUA.table_from(dict(HATCH, kind="hatch")), **kw, **more))
    for z in range(63, 70):
        S.W.set(70, 58, z, S.LUA.table_from({"shape": "WALL"}))
    for z in range(64, 71):
        S.W.set(71, 58, z, S.LUA.table_from({"shape": "STAIR_UPDOWN"}))
    S.W.set(71, 58, 63, S.LUA.table_from({"shape": "WALL"}))


def skip():
    return S.WS.door_seal_skip(S.LUA.table_from(HATCH))


@test("a well whose shaft is still rock at its bottom is no way in: its hatch is left alone; open, let go to dig, or unread: locked as before")
def _():
    need_lua()
    garden_well()
    assert "not open to the cavern yet" in (skip() or "")
    S.W.set(71, 58, 63, S.LUA.table_from({"shape": "STAIR_UP"}))       # the step beside it dug
    assert skip() is None
    garden_well()
    S.W.set(70, 58, 63, S.LUA.table_from({"shape": "EMPTY"}))
    assert skip() is None
    garden_well(held=False)
    assert skip() is None


@test("a hatch held by the seal is let go: at once over a closed shaft; over an open one for somebody beyond, and only with no danger near")
def _():
    need_lua()
    go = lambda who=None: S.WS.door_let_go(S.LUA.table_from(HATCH), who)      # noqa: E731
    real = S.B.shaft_threats
    try:
        S.B.shaft_threats = S.LUA.eval("function() return {} end")
        garden_well()
        assert go()
        garden_well(held=False)
        assert go() is None and "Logem" in go("Logem")
        S.B.shaft_threats = S.LUA.eval("function() return {{d = 12}} end")
        assert go("Logem") is None
        S.B.shaft_threats = S.LUA.eval("function() error('unread') end")
        assert go("Logem") is None
        assert S.WS.door_let_go(S.LUA.table_from({"x": 1, "y": 1, "z": 1}), "Logem") is None      # (no well's door)
    finally:
        S.B.shaft_threats = real


class Garden(BS.World):
    """Hatch 968 at 15,22 in the hall, its stair and the hall dug off it one level down; Logem there."""

    def __init__(self, beast_there=False):
        super().__init__()
        G = self.G
        self.hatch = G.door(968, 15, 22, "Hatch")
        G.tiles["15,22,5"] = "STAIR_DOWN"
        for x in range(15, 25):
            G.tiles[f"{x},22,4"] = "FLOOR"
        self.lua.execute("""
            local w, F, G = ...
            local was, B = F.reqscript, {projects_read_only = function() return {list = {}} end}
            w.released, w.danger = 0, false
            local mods = {['ai-builder'] = B,
              ['ai-well-safety'] = {
                door_let_go = function(o, who) if who and not w.danger then return who end end,
                door_danger = function() return w.danger end},
              ['ai-cavern-apart'] = {on = function() return false end, release = function(id)
                w.released = w.released + 1
                for _, rec in pairs(G.td.sealed) do for i = #rec.ids, 1, -1 do if rec.ids[i] == id then table.remove(rec.ids, i) end end end
                G.blds[id].door_flags.forbidden = false
                return true end}}
            F.reqscript = function(n) return mods[n] or was(n) end""", self.lua.globals().w or self._w(), self.F, G)
        G.man("Logem", 23, 22)
        self.logem = list(G.cit.values())[-1]
        self.logem.pos.z = 4
        if beast_there:
            G.units[7] = self.lua.table_from({"name": "Lakecaves", "pos": self.lua.table_from({"x": 18, "y": 22, "z": 4})})
            G.td.seal_plan = self.lua.table_from({"layer": "all caverns", "beast_ids": self.lua.table_from([7])})
        self.seal([968])

    def _w(self):
        self.w = self.lua.table_from({})
        return self.w

    def letting(self):
        return self.F.letting(15, 22, 5)


@test("Logem, wandered into the hall under the hatch, is let out at the next look; a day's grace, then the seal may lock it again")
def _():
    need_lua()
    w = Garden()
    w.look(True)
    assert w.w.released == 0 and not w.letting(), "a report does nothing"
    w.look()
    assert w.w.released == 1 and w.hatch.door_flags.forbidden is False and w.letting() is True
    w.w.danger = True
    assert w.letting() is False, "a danger near: the seal locks it"
    w.w.danger = False
    w.G.t += 1200
    assert w.letting() is False


@test("not let out with a danger near the shaft, nor with the seal's own beast on the ground he stands on; nobody beyond: it stays")
def _():
    need_lua()
    w = Garden()
    w.w.danger = True
    w.look()
    assert w.w.released == 0 and w.hatch.door_flags.forbidden is True
    w = Garden(beast_there=True)
    w.look()
    assert w.w.released == 0
    w = Garden()
    w.logem.pos.x, w.logem.pos.z = 12, 5
    w.look()
    assert w.w.released == 0


# --- 2. no rooms under it -------------------------------------------------------------------------------------

def bridge(main):
    SR.LUA.execute("""local B, main = ...
        WAS = WAS or B.reqscript or reqscript
        B.reqscript = function(n) if n == 'ai-bridge' then return {main_walk_groups = function() return {[1] = true, [2] = true}, main end} end return WAS(n) end""",
                   SR.B, main)


@test("a level only the one shut in stands on is not reached: judged from where most of the fort stands")
def _():
    need_lua()
    SR._reset()
    SR.hatch()
    SR.B.citizen_positions = SR.LUA.eval("function() return {{x = 60, y = 60, z = 70}, {x = 60, y = 60, z = 62}} end")
    bridge(1)
    try:
        assert sorted(z for z, _ in SR.levels()) == list(range(66, 81))
    finally:
        SR.B.reqscript = SR.LUA.globals().WAS


@test("no level off a cavern well's own stair from its hatch down, the hatch open as the day the baron's suite was dug")
def _():
    need_lua()
    SR._reset()
    SR.hatch(0)
    was = SR.B.projects_read_only
    SR.B.projects_read_only = SR.LUA.eval("""function() return {list = {
        {kind = 'well', shaft_stairs = {{x = 60, y = 60, z = 72}, {x = 60, y = 60, z = 71}, {x = 60, y = 60, z = 60}}},
        {kind = 'well', shaft_stairs = {{x = 90, y = 60, z = 99}}}, {kind = 'bedrooms'}}} end""")
    try:
        assert sorted(z for z, _ in SR.levels()) == list(range(73, 81))
    finally:
        SR.B.projects_read_only = was


# --- 3. a door for the cavern way ------------------------------------------------------------------------------

GUARD = r"""
local src, util = ...
local site, U = {}, {}
local e = setmetatable({}, {__index = _G})
assert(load(util, 'ai-util', 't', setmetatable(U, {__index = _G})))
U.site_get = function(k, d) return site[k] or d end
U.site_put = function(k, v) site[k] = v return true end
U.item_free = function(it, allow) return not it.flags.in_job and (not it.flags.forbid or allow and allow.forbid) and true or false end
e.reqscript = function() return U end
assert(load(src, 'ai-way-guard', 't', e))()
local doors, built = {}, {}
e.DOORS = {all = function() return doors end, item = function(id) return doors[id] end,
           build = function(it, p) if e.REFUSE then return nil end built[#built + 1] = {id = it.id, forbid = it.flags.forbid, x = p.x} return {} end}
for i = 1, 3 do doors[i] = {id = i, flags = {in_job = i == 1, forbid = false}} end
return e, doors, built
"""


@test("the first free door is set aside while the way waits at its last tile, and hung there; let go when the way needs none")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / f).read_text(encoding="utf-8") for f in ("ai-way-guard.lua", "ai-util.lua")]
    g, doors, built = lua.execute(GUARD, *src)
    marks = lambda: [doors[i].flags.forbid for i in (1, 2, 3)]      # noqa: E731
    g.keep_door("digging")
    assert g.kept_door() is None and marks() == [False] * 3
    g.keep_door("breach")
    g.keep_door("breaching")
    assert g.kept_door().id == 2 and marks() == [False, True, False]      # one, not one a look
    g.keep_door("none")
    assert marks() == [False] * 3 and g.kept_door() is None
    g.keep_door("breach")
    doors[2].flags.in_job = True                                           # taken all the same: another
    g.keep_door("door")
    assert g.kept_door().id == 3
    assert g.lay_door(lua.table_from({"x": 9})) is True
    assert [(b.id, b.forbid, b.x) for b in built.values()] == [(3, False, 9)] and g.lay_door(lua.table_from({"x": 9})) is False
    doors[2].flags.in_job, g.REFUSE = False, True
    doors[2].flags.forbid = False
    g.keep_door("door")
    assert g.lay_door(lua.table_from({"x": 9})) is False and doors[2].flags.forbid is False


# --- 4. the cavern well dug first --------------------------------------------------------------------------------

def warhold(dug, held, days, cavern=True):
    """Project 12 of the War-hold as its report read: 90 tiles, 0 dug on day 153, 39 with 35 held on 1 Opal."""
    from planner_building import _dig_stall_rule
    s, m = LF.dig_fort("well")
    s["projects"]["open"] = [{"id": 12, "kind": "well", "phase": "dig", "dig_done": "open", "need": "well",
                              "summary": {"cavern": cavern, "drop": 43, "well": 1},
                              "dig": {"total": 90 if cavern else 1, "dug": dug, "held": held, "digging": 0, "queued": 1,
                                      "well_check": {"cause": "held"}}}]
    m.dig_seen = {"12": {"dug": dug, "tick": LF.abs_tick(s) - days * LF.TICKS_PER_DAY}}
    props = []
    _dig_stall_rule(s, m, LF.PLANNER_CONFIG, s["projects"]["open"], props)
    return [p.action for p in props if p.rule == "dig_first"]


@test("brain: the War-hold's cavern well is dug first after a week with no tile; not while only its held levels are left, nor a one-tile well")
def _():
    got = warhold(39, 35, 8)
    assert got and got[0]["type"] == "prioritize_dig" and got[0]["project_id"] == 12 and got[0]["priority"] == 2, got
    assert warhold(0, 37, 14)
    assert not warhold(39, 35, 3)
    assert not warhold(88, 2, 30)
    assert not warhold(0, 0, 30, cavern=False)


@test("lua: a cavern well raised: its stairs still marked, never a held level; the levels to come take the priority; a plain well refused")
def _():
    need_lua()
    garden_well(dig_done="open")
    for z in range(64, 68):
        S.W.set(71, 58, z, S.LUA.table_from({"shape": "WALL", "designated": True}))
    seen, real = [], S.B.quickfort_apply

    def spy(mode, cells, z, x, y, *a):
        seen.extend((x + c.x, y + c.y, z, c.text) for c in cells.values() if mode == "dig")
        return real(mode, cells, z, x, y, *a)
    S.B.quickfort_apply = spy
    try:
        r = S.B.prioritize_project(67, 2)
    finally:
        S.B.quickfort_apply = real
    assert r.ok and r.way == 4, (r.error, r.way)
    dug = sorted(seen)
    assert dug == [(71, 58, z, "i2") for z in range(64, 68)], dug
    _, p = S.project(67)
    assert p.dig_pri == 2 and p.params.pri == 2
    S.add_project({"id": 68, "kind": "well", "phase": "dig", "dig_done": "open", "z": 70,
                   "anchor": S.LUA.table_from({"x": 90, "y": 58}), "stair": S.LUA.table_from({"x": 90, "y": 58})})
    assert S.B.prioritize_project(68, 2).rejected is True


if __name__ == "__main__":
    finish()
