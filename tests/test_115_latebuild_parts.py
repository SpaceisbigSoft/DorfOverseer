"""(0.115 latebuild) The parts of what guards the fort, first at their bench while it lacks them: lua/ai-build-hours.lua parts.
Fort B, game 6 (y257): eight weapon traps wanted 7 mechanisms, one Mechanic's bench, one job there at a time, 26 days.

    python tests/test_115_latebuild_parts.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, need_lua, test  # noqa: E402

import planner  # noqa: E402,F401
import planner_guard_first as GF  # noqa: E402
from features import f_finished as F  # noqa: E402
from lua_modules_util import donow  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

lua_test = make_test(before=need_lua)
CFG = dict(PLANNER_CONFIG)
NOW = 103_808_496

# the real ledger (ai-feat-donow) under the real ai-build-hours
SIM = r"""
local src, D, G = ...
local W = {saved = {}, age = 900, all = {}, building = {}, made = {}, next_id = 100}
local function copy(x) if type(x) ~= 'table' then return x end local o = {} for k, v in pairs(x) do o[k] = copy(v) end return o end
local mods = {['ai-util'] = {abs_tick = function() return G.t end, site_get = function(_, d) return copy(W.saved) or d end,
                             site_put = function(_, v) W.saved = copy(v) return true end}, ['ai-feat-donow'] = D}
local e = setmetatable({reqscript = function(n) return mods[n] or error('no ' .. n) end}, {__index = _G})
e._G = e
assert(load(src, 'ai-build-hours', 't', e))()
local M = e.GAME
M.halted = function() return G.halted == true end
M.alarm = function() return false end
M.age = function() return W.age end
M.kind = function(b) return b.kind end
M.gate_door = function() return false end
M.planned = function(b) return b.lacks ~= nil end
M.wants = function(b) return {{left = b.lacks and 1 or 0, thing = b.lacks or 'mechanism'}, {left = 0, thing = 'trapcomp'}} end
M.cut_off = function() return false end
M.worker = function(j) return j.worker end
M.hold = function() return nil end
M.building = function(id) return W.all[id] end
M.jobs = function() return W.building, W.made end
local function all_jobs() G.jobs = {} for _, x in ipairs(W.building) do table.insert(G.jobs, x.j) end
    for _, l in pairs(W.made) do for _, j in ipairs(l) do table.insert(G.jobs, j) end end end
function W.piece(id, kind, lacks)
    local b = {id = id, kind = kind, lacks = lacks, x1 = 1, x2 = 1, y1 = 1, y2 = 1, z = 1, centerx = 1, centery = 1,
               getBuildStage = function() return 0 end, getMaxBuildStage = function() return 1 end}
    W.all[id] = b
    table.insert(W.building, {b = b, j = {id = id, flags = {suspend = lacks ~= nil}, items = {}}})
    return b
end
function W.bench(t)
    W.next_id = W.next_id + 1
    local j = {id = W.next_id, flags = {}}
    W.made[t] = W.made[t] or {}
    table.insert(W.made[t], j)
    return j
end
function W.pass(n, o)
    for _ = 1, n do G.t = G.t + 300 all_jobs() e.look(o or {on = true, parts = true}) D.settle() end
end
W.e = e
return W
"""


def sim(workers=28):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    G = lua.eval("{t = 1000, jobs = {}, workers = %d}" % workers)
    D = donow(lua, G)
    W = lua.execute(SIM, (ROOT / "lua" / "ai-build-hours.lua").read_text(encoding="utf-8"), D, G)
    lua.globals().W, lua.globals().G, lua.globals().D = W, G, D
    return lua


@lua_test("bench: each new mechanism job is first at once while a trap lacks one; half a day after none lacks one, no more")
def _():
    lua = sim()
    lua.execute("b = W.piece(1435, 'WeaponTrap', 'mechanism'); j = W.bench('ConstructMechanisms'); W.pass(1); a1 = j.flags.do_now "
                "W.made.ConstructMechanisms = {}; k = W.bench('ConstructMechanisms'); W.pass(1); a2 = k.flags.do_now "
                "b.lacks = nil; W.pass(1); a3 = k.flags.do_now; W.pass(3); a4 = k.flags.do_now")
    g = lua.globals()
    assert (g.a1, g.a2, g.a3, g.a4) == (True, True, True, False), (g.a1, g.a2, g.a3, g.a4)


@lua_test("bench: no more jobs first than parts wanted, only those that make them; none for a coffin, a young fort, halted, or switched off")
def _():
    lua = sim()
    lua.execute("W.piece(1, 'Hatch', 'hatch cover'); W.piece(2, 'SiegeEngine', 'bolt thrower part'); W.piece(3, 'Coffin', 'mechanism') "
                "h1, h2 = W.bench('ConstructHatchCover'), W.bench('ConstructHatchCover'); t = W.bench('ConstructBoltThrowerParts') "
                "m = W.bench('ConstructMechanisms'); W.pass(2)")
    g = lua.globals()
    assert (g.h1.flags.do_now, g.h2.flags.do_now, g.t.flags.do_now, g.m.flags.do_now) == (True, None, True, None)
    for setup in ("W.age = 59", "G.halted = true", "o = {on = true, at_once = true}"):
        lua = sim()
        lua.execute(f"W.piece(1, 'Lever', 'mechanism'); m = W.bench('ConstructMechanisms'); {setup}; W.pass(3, o)")
        assert not lua.globals().m.flags.do_now, setup


@lua_test("bench: a ready trap goes before the parts of the next, and short meals keep half the places from both")
def _():
    lua = sim(workers=8)                       # two places
    lua.execute("for i = 1, 3 do W.piece(i, 'WeaponTrap', 'mechanism') end; r = {id = 9, flags = {}} m = W.bench('ConstructMechanisms') "
                "f = {id = 10, flags = {}} table.insert(W.building, {b = W.piece(8, 'Coffin'), j = r}) table.insert(W.building, {b = W.all[8], j = f}) "
                "G.jobs = {r, f, m} D.want('guard', {r}); W.pass(1); a = r.flags.do_now and m.flags.do_now "
                "D.want('food', {f}); G.t = G.t + 1200; W.pass(3); n = (r.flags.do_now and 1 or 0) + (m.flags.do_now and 1 or 0) + (f.flags.do_now and 10 or 0)")
    g = lua.globals()
    assert g.a is True and g.n == 11 and g.r.flags.do_now, (g.a, g.n)


@lua_test("hours: how long parts were lacking, and how the bench stood meanwhile, in one row")
def _():
    lua = sim()
    lua.execute("b = W.piece(1435, 'WeaponTrap', 'mechanism'); W.pass(5); j = W.bench('ConstructMechanisms'); W.pass(2) "
                "j.worker = {id = 7}; W.pass(3); b.lacks = nil; W.pass(3); r = W.e.report().done")
    r = lua.globals().r
    assert len(r) == 1 and r[1].kind == "parts" and dict(r[1].hours) == {"bench_none": 24, "bench_nobody": 12, "bench_worked": 18}, dict(r[1].hours)
    row = {"id": 0, "kind": "parts", "days": 2, "tick": NOW, "hours": dict(r[1].hours)}
    (line,) = GF.hours_journal({"hours": {"done": [row]}}, {})
    assert line["text"] == ("what guards the fort lacked parts for 2 days; hours: 24 with no job for them at a bench, 18 being made, "
                            "12 with nobody at the bench"), line["text"]


@test("brain: the game is told both, each by its own switch; an older bridge only what it knows")
def _():
    def ask(fin, **cfg):
        m, ps = Memory(), []
        m.ext["finished"] = {}
        s = {"date": {"year": 257, "tick": 1}, "built_watch": {"n": 0, "list": []}, "finished": {"mode": True, "pieces": {}, "levels": [], **fin}}
        F.finished_rule(s, NS(cfg=dict(CFG, **cfg), memory=m, now=NOW), ps, [])
        return [p.action for p in ps]
    mode = {"type": "finished_mode", "on": True}
    assert ask({"at_once": True, "parts": False}) == [{**mode, "at_once": True, "parts": True}]
    assert ask({"at_once": True, "parts": True}) == [] == ask({"at_once": True}) == ask({})
    assert ask({"at_once": True, "parts": True}, finished_guard_parts_on=False) == [{**mode, "at_once": True, "parts": False}]
    assert ask({"at_once": True, "parts": True}, finished_guard_on=False) == [{**mode, "at_once": False, "parts": False}]


if __name__ == "__main__":
    finish()
