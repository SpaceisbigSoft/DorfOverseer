"""(0.118g flow) The ninth game: the pump stack's one pull stood 21 days (day 38 to 60, "no dwarf has taken it", taken off and
queued afresh 6 times), the forge hall's link 7 days and its proof pull about 6. A gate's pull goes before other work since 0.109;
a big work's lever did not.

    python tests/test_118g_flow_levers.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua  # noqa: E402
from lua_modules_util import donow  # noqa: E402

test = make_test(before=need_lua)
TS = SimpleNamespace(__file__=__file__)
exec((ROOT / "tests/test_stuck.py").read_text(encoding="utf-8").split("# --- 1.")[0], TS.__dict__)

RIG = r"""
local D, G, pull_src, link_src = ...
local PULL, LINK, OTHER = 77, 78, 12
local lever = {id = 5, jobs = {}}
local B = {find = function(id) return id == 5 and lever or nil end}
D.df = {building = B, job_type = {PullLever = PULL, LinkBuildingToTrigger = LINK}}
local n = 0
local function post(kind)
  n = n + 1
  local j = {id = n, job_type = kind, flags = {do_now = false, suspend = false}}
  table.insert(lever.jobs, j); table.insert(G.jobs, j)
  return j
end
local e = setmetatable({}, {__index = _G})
e.CR_OK, e.df = 0, D.df
e.lever_pull_pending = function() for _, j in ipairs(lever.jobs) do if j.job_type == PULL then return true end end return false end
e.cancel_lever_pulls, e.lever_in_step, e.shuts_off = function() lever.jobs = {} end, function() end, function() return false end
e.dfhack = {run_command_silent = function(...) local a = {...}; if a[#a] ~= '--instant' then post(PULL) end return '', 0 end}
e.reqscript = function(name)
  if name == 'ai-feat-donow' then return D end
  if name == 'ai-gates' then return {link_lever = function() post(LINK) return {ok = true} end} end
  error('no ' .. name)
end
assert(load(pull_src, 'pull', 't', e))()
assert(load(link_src, 'link', 't', e))()
return e, lever
"""


def cut(name, head, end="\nend\n"):
    src = (ROOT / "lua" / name).read_text(encoding="utf-8")
    i = src.find(head)
    return src[i:src.index(end, i) + len(end)] if i >= 0 else ""


def rig():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    G = lua.table_from({"t": 1000, "workers": 48, "jobs": lua.table()})
    D = donow(lua, G)
    st = "ai-builder-cistern-status.lua"
    head = cut(st, "function lever_first", "\n") + cut(st, "function pull(")
    ln = (ROOT / "lua/ai-waterworks.lua").read_text(encoding="utf-8")
    i = ln.index("function link(lever_id")
    e, lever = lua.execute(RIG, D, G, head, ln[i:ln.index("-- every lever's links", i)])
    return lua, G, D, e, lever


@test("a work's pull and its link go before other work; asked again while it stands, it keeps its place; an instant pull marks nothing")
def _():
    lua, G, D, e, lever = rig()
    e.link(5, 9)
    assert lever.jobs[1].flags.do_now is True, "the link"
    lever.jobs = lua.table()
    G.jobs = lua.table()
    assert e.pull(5, False)[0] is True
    j = lever.jobs[1]
    assert j.flags.do_now is True, "the pull"
    G.t += 2 * 1200
    e.pull(5, False)
    G.t += 2 * 1200                           # (a lease of three days, asked for again on the second)
    D.settle()
    assert len(list(lever.jobs.values())) == 1 and j.flags.do_now is True
    lever.jobs, G.jobs = lua.table(), lua.table()
    e.pull(5, True)
    assert not list(lever.jobs.values())


@test("the ledger: a big work's lever stands behind the wounded, the cells and the gates, before furniture and orders")
def _():
    D = rig()[2]
    r = {k: v.rank for k, v in D.CLASSES.items()}
    assert r["gates"] < r["fallen"] and r["guard"] < r["works"] < r["moods"] < r["orders"], r
    assert r["works"] > D.VITAL


@test("the stuck sweep's fresh pull is put first too: queued behind all the others it was never come to")
def _():
    lua, env, w = TS.world()
    asked = []
    old = env.reqscript
    env.reqscript = lambda n: lua.table_from({"lever": lambda i, c=None: asked.append((i, c))}) if n == "ai-feat-donow" else old(n)
    w.lever(1416, "AI pump", TS.T(lua, [{"id": 1, "job_type": 77, "flags": {}}]))
    r = env.reset(TS.T(lua, {"kind": "lever", "id": 1416, "mode": "reissue"}), False)
    assert r.ok and r.queued == 1, dict(r)
    assert asked == [(1416, "works")], asked


if __name__ == "__main__":
    finish()
