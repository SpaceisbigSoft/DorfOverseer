"""(0.118, ninth game) works_forge, works_job, works_pump, reserve_beasts: the link or pull at an AI work's lever waited 18 to 139
days in fort B, nobody at it and nothing cancelled. Both go before other work now (ai-feat-donow, class levers).

    python tests/test_118g_lever_first.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, make_test, need_lua  # noqa: E402
from lua_modules_util import donow  # noqa: E402

lua_test = make_test(before=need_lua)
DAY = 1200
STUB = r"""
local D, G = ...
local lever = {id = 7, centerx = 3, centery = 4, z = 9, jobs = {}, trap_type = 1, name = 'AI reserve',
               getType = function() return 1 end, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
setmetatable(lever.jobs, {__index = {insert = function(t, _, j) table.insert(t, j) end}})
local gate = {id = 8, getType = function() return 2 end, getBuildStage = lever.getBuildStage, getMaxBuildStage = lever.getMaxBuildStage}
local E = setmetatable({}, {__index = _G})
G.n = 100
local function job(kind)
    G.n = G.n + 1
    local j = {id = G.n, job_type = kind, flags = {do_now = false}, items = {}}
    table.insert(G.jobs, j)
    return j
end
E.df = {building = {find = function(id) return id == 7 and lever or id == 8 and gate or nil end},
        building_type = {'Trap', 'Floodgate', Trap = 1, Floodgate = 2}, trap_type = {Lever = 1},
        job_type = {PullLever = 'pull', LinkBuildingToTrigger = 'link'},
        general_ref_type = {BUILDING_HOLDER = 1, BUILDING_TRIGGERTARGET = 2},
        job = {new = function() return job('link') end}, global = {world = {items = {other = {TRAPPARTS = {}}}}}}
D.df = E.df
E.CR_OK = 0
E.dfhack = {job = {addGeneralRef = function() return true end, attachJobItem = function() return true end, linkIntoWorld = function() end},
            run_command_silent = function(...)
                for _, a in ipairs({...}) do if a == '--instant' then return '', 0 end end
                table.insert(lever.jobs, job('pull'))
                return '', 0
            end}
E.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
E.reqscript = function(n) return n == 'ai-feat-donow' and D or n == 'ai-gates' and {} or error('no ' .. n) end
E.LINK_TARGETS = {Floodgate = true}
E.lever_links = function() return {} end
E.link_roles = function() return {LinkToTarget = 1, LinkToTrigger = 2} end
E.free_mechanisms = function() return {{id = 1}, {id = 2}}, 0 end
E.lever_in_step = function() end
E.cancel_lever_pulls = function() end
E.lever_pull_pending = function() for _, j in ipairs(lever.jobs) do if j.job_type == 'pull' then return true end end return false end
E.lever = lever
return E"""


def fort():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    G = lua.table_from({"t": 1000, "workers": 40, "jobs": lua.table()})
    D = donow(lua, G)
    E = lua.execute(STUB, D, G)
    for name, fn in (("ai-builder-cistern-status", "pull"), ("ai-gates-works", "link_lever")):
        src = (ROOT / "lua" / f"{name}.lua").read_text(encoding="utf-8")
        body = re.search(rf"^function {fn}\(.*?^end$", src, re.M | re.S).group(0)
        lua.execute("local s, e = ...; assert(load(s, 'x', 't', e))()", body, E)
    return lua, G, D, E


@lua_test("a dwarf's pull at a work's lever is done before other work, one waiting from before too; a pull at once asks nobody")
def _():
    lua, G, D, E = fort()
    assert E.pull(7, True)[0] and len(E.lever.jobs) == 0
    assert E.pull(7, False)[0]
    j = E.lever.jobs[1]
    assert j.job_type == "pull" and j.flags.do_now is True
    j.flags.do_now, G.saved = False, None                       # (as an older bridge left it)
    assert E.pull(7, False)[0] and len(E.lever.jobs) == 1 and j.flags.do_now is True


@lua_test("a lever's link is done before other work, for two weeks: the brain asks a waiting work again after up to 8 days")
def _():
    lua, G, D, E = fort()
    r = E.link_lever(7, 8, False)
    assert r.ok, dict(r)
    j = E.lever.jobs[1]
    assert j.job_type == "link" and j.flags.do_now is True
    G.t += 9 * DAY
    D.settle()
    assert j.flags.do_now is True
    G.t += 6 * DAY
    D.settle()
    assert j.flags.do_now is False


@lua_test("it takes its turn: behind drink, cells and the gates, before weapons and orders")
def _():
    lua, G, D, E = fort()
    rank = {c: D.CLASSES[c].rank for c in ("water", "cells", "gates", "levers", "guard", "orders")}
    assert rank["gates"] < rank["levers"] < rank["guard"] < rank["orders"], rank



@lua_test("a work's wait says of its lever's job: taken or not, first or not, how many can walk to the lever and to what is linked")
def _():
    lua, G, D, E = fort()
    assert D.lever_look(7) is None
    lua.execute('''local D, E = ...
        E.link_lever(7, 8, false)
        local j = E.lever.jobs[1]
        j.posting_index = -1
        j.general_refs = {{getType = function() return 2 end, getBuilding = function() return {centerx = 20, centery = 20, z = 5} end}}
        D.dfhack = {maps = {getWalkableGroup = function(p) return p.z == 5 and 4 or p.x == 3 and 1 or 0 end}}
        D.reqscript('ai-util').citizens = function() return {{pos = {x = 3, y = 1, z = 9}}, {pos = {x = 3, y = 2, z = 9}}} end''', D, E)
    r = D.lever_look(7)
    assert (r.kind, r.taken, r.first, r.posted, r.reach, r.target, r.of) == ("link", False, True, False, 2, 0, 2), dict(r)
    W = (ROOT / "lua" / "ai-waterworks-steps.lua").read_text(encoding="utf-8")
    assert W.count("wk.lever_id)\n") >= 2 and "lever_job" in W


finish()
