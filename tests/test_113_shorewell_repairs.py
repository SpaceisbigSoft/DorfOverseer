"""(0.113 shorewell) DFHack's own repairs: which run, and two of them at once: lua/ai-feat-repairs.lua, features/f_repairs.py.

    python tests/test_113_shorewell_repairs.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import features  # noqa: E402
from effects import shorewell_repairs as EF  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

features.load()
from features import f_repairs as F  # noqa: E402

WORLD = r"""
local src = ...
local env = setmetatable({CR_OK = 0}, {__index = _G})
local W = {ran = {}, stuck = {}, buckets = {}, have = true, sched = {'control-panel/fix/dry-buckets', 'control-panel/fix/stuck-squad', 'my own'}}
env.W = W
env.reqscript = function() return {} end
env.df = {building_type = {Well = 1}, item_type = {LIQUID_MISC = 2}, global = {world = {items = {other = {BUCKET = W.buckets}}}}}
env.dfhack = {matinfo = {find = function() return {type = 6} end}, items = {getHolderBuilding = function(i) return i.well end,
  getContainedItems = function(i) return i.inside end}, df2utf = function(s) return s end}
assert(load(src, 'repairs', 't', env))()
local G = env.GAME
G.registry = function() return {{command = 'fix/dry-buckets', mode = 'repeat', default = true}, {command = 'fix/stuck-squad', mode = 'repeat', default = true},
  {command = 'fix/general-strike', mode = 'repeat', default = true}, {command = 'combine', mode = 'repeat'}, {command = 'autochop', mode = 'enable'}} end
G.running = function() return W.sched end
G.has = function() return W.have end
G.squads = function() return W.stuck, W.out, W.back end
G.squad_name = function(id) return 'The Axes ' .. id end
G.run = function(name) table.insert(W.ran, name)
  if name == 'fix/dry-buckets' then for _, b in ipairs(W.buckets) do if not b.flags.in_job then b.inside = {} end end else W.stuck = {} end
  return 'done', W.rv or 0 end
function W.bucket(carried, well, whole)
  local w = {flags = {}, getMaterial = function() return 6 end, getType = function() return 2 end}
  local b = {flags = {in_job = carried, in_building = well}, inside = {w},
    well = well and {well_tag = {whole = whole or 0}, getType = function() return 1 end} or nil}
  table.insert(W.buckets, b) end
return env
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(WORLD, (ROOT / "lua" / "ai-feat-repairs.lua").read_text(encoding="utf-8"))
    return lua, env, env.W, lambda **a: env.repair(lua.table_from(a))


@test("lua: which run and which are off though on by default; a panel that can't be read says so")
def _():
    lua, env, W, act = world()
    s = env.section()
    assert s.known and list(s.on.values()) == ["fix/dry-buckets", "fix/stuck-squad"] and list(s.off.values()) == ["fix/general-strike"] and s.custom == 1
    env.GAME.registry = lua.eval("function() error('moved') end")
    s = env.section()
    assert s.known is False and len(s.on) == 0 and s.water.left == 0


@test("lua: dry-buckets only with water left in one nobody carries, never one drawing from a well; none in this DFHack: refused")
def _():
    lua, env, W, act = world()
    W.bucket(True, False)
    W.bucket(False, True, 3)
    assert not act(fix="dry-buckets").ok and len(W.ran) == 0
    W.bucket(False, False)
    W.bucket(False, True, 0)
    assert dict(env.section().water) == {"left": 2, "clogged": 1}
    assert act(fix="dry-buckets", dry_run=True).n == 2 and len(W.ran) == 0
    r = act(fix="dry-buckets")
    assert r.ok and r.n == 2 and list(W.ran.values()) == ["fix/dry-buckets"], dict(r)
    W.have = False
    assert "no fix/dry-buckets" in act(fix="dry-buckets").error and env.section().water is None
    assert not act(fix="loyaltycascade").ok


@test("lua: stuck-squad only with somebody on the way home (the script throws without)")
def _():
    lua, env, W, act = world()
    assert "no squad of ours" in act(fix="stuck-squad").error
    W.stuck = lua.eval("{{squad = {id = 7}}}")
    W.out = True
    assert "on its way home" in act(fix="stuck-squad").error and env.section().home == "out" and env.section().lost[1].name == "The Axes 7"
    W.back = True
    assert act(fix="stuck-squad").ok and list(W.ran.values()) == ["fix/stuck-squad"]


def ask(s, m=None, now=10 ** 6):
    m = m or SimpleNamespace(ext={"repairs": {}})
    p, n = [], []
    F.repairs_rule(s, SimpleNamespace(cfg=PLANNER_CONFIG, memory=m, now=now), p, n)
    return [x.action for x in p], n, m


@test("brain: a thirsty patient and full buckets: emptied, once a day; no patient or none full: not")
def _():
    sec = {"known": True, "on": ["fix/dry-buckets"], "off": ["fix/ownership"], "water": {"left": 3, "clogged": 1}, "lost": []}
    sick = {"list": [{"id": 1, "timer": 26000, "reason": "injured"}, {"id": 2, "timer": 40000, "reason": "no_path"}]}
    a, _, m = ask({"repairs": sec, "thirst": sick})
    assert a == [{"type": "dfhack_repair", "fix": "dry-buckets"}]
    F.record(a[0], {"ok": True}, m, 10 ** 6)
    assert ask({"repairs": sec, "thirst": sick}, m, 10 ** 6 + 600)[0] == [] and ask({"repairs": sec, "thirst": sick}, m, 10 ** 6 + 1200)[0]
    assert ask({"repairs": sec, "patient_water": {"list": [{"id": 3, "thirst": 30000}]}})[0]
    assert ask({"repairs": sec, "thirst": {"list": sick["list"][1:]}})[0] == [] and ask({"repairs": {**sec, "water": {"left": 0}}, "thirst": sick})[0] == []
    assert ask({"thirst": sick})[0] == []
    row = F.journal({"repairs": sec, "date": {"year": 257, "season": "autumn"}}, m)
    assert "1 run here" in row[0]["text"] and "fix/ownership" in row[0]["text"] and F.journal({"repairs": sec, "date": {"year": 257, "season": "autumn"}}, m) == []
    assert EF.mended({"repairs": sec}, {"repairs": {**sec, "water": {"left": 1}}}, a[0], {}) is True and EF.mended({"repairs": sec}, {"repairs": sec}, a[0], {}) is False
    assert EF.mended({}, {}, a[0], {}) is None and EF.off_here({"repairs": sec}) == 1


@test("brain: a lost squad: brought by one on its way home, else said")
def _():
    lost = {"known": True, "lost": [{"id": 7, "name": "The Axes"}]}
    assert ask({"repairs": {**lost, "home": "returning"}})[0] == [{"type": "dfhack_repair", "fix": "stuck-squad"}]
    a, n, _ = ask({"repairs": {**lost, "home": "out"}})
    assert not a and "once that turns home" in n[0]
    assert "sent out" in ask({"repairs": lost})[1][0]


if __name__ == "__main__":
    finish()
