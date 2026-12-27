"""(0.118, 3.6) "Store item in bin: Drop-off inaccessible", 2,516 times in three days: a dwarf in a burrow with his hands full, not a bin.

Game 8, fort B: the row began at tick 103826135 and stood at 2,516 in the state of 103828650; the name in the reports kept is that of one
put in the recreation burrow days before; the old look (ai-feat-farms look_hands) had freed 0.

    python tests/test_118_bins_hands.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import planner_farms_supply as F  # noqa: E402
from planner_core import Memory  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

WORLD = r"""
local told_src, farms_src = ...
local W = {tick = 1000, units = {}, rows = {}, ground = {}, removed = 0, move = true, halted = false}
local env = setmetatable({}, {__index = _G}); env._G = env
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {job_type = {[2] = 'StoreItemInBin', [4] = 'Dig', [6] = 'Drink'}, item_type = {[1] = 'GOBLET'}, inv_item_role_type = {Hauled = 0, Worn = 2},
  global = {plotinfo = {alerts = {civ_alert_idx = 0}}}, burrow = {find = function() return nil end}}
env.dfhack = {units = {getReadableName = function(u) return u.name end}, timeout = function(_, _, f) W.timer = f; return 1 end, timeout_active = function() end,
  isMapLoaded = function() return true end,
  job = {removeJob = function(j) W.removed = W.removed + 1; for _, u in ipairs(W.units) do if u.job.current_job == j then u.job.current_job = nil end end end},
  items = {getHolderUnit = function(it) return it.holder end, moveToGround = function(it, p)
    if not W.move then return false end
    for _, u in ipairs(W.units) do for i = #u.inventory, 1, -1 do if u.inventory[i].item == it then table.remove(u.inventory, i) end end end
    it.holder = nil; table.insert(W.ground, it.id); return true end}}
local U = {now_tick = function() return W.tick end, citizens = function() return W.units end, name_of = function(u) return u.name end,
  site_get = function(_, d) return d or {} end, site_put = function() end}
local told, farms
env.reqscript = function(n)
  if n == 'ai-util' then return U end
  if n == 'ai-threats' then return {cancel_rows = function() return W.rows end} end
  if n == 'ai-full-hands' then return told end
  if n == 'ai-status' then return {is_halted = function() return W.halted end} end
  error('no ' .. n)
end
told = setmetatable({}, {__index = env}); assert(load(told_src, 'told', 't', told))()
farms = setmetatable({}, {__index = env}); farms._G = farms; assert(load(farms_src, 'farms', 't', farms))()
W.told, W.farms = told, farms
function W.dwarf(id, name, o)
  local it = {id = 500 + id, getType = function() return 1 end}
  local u = {id = id, name = name, pos = {x = 10, y = 10, z = 5}, job = {}, burrows = o.free and {} or {1},
             inventory = {{mode = 2, item = {id = 900 + id}}, {mode = 0, item = it}}}
  it.holder = u
  if o.job then u.job.current_job = {id = 7, job_type = o.job, items = {{item = it}}} end
  table.insert(W.units, u)
  return u
end
-- n looks of the bridge's watch, fifty ticks apart; the storm: one cancel a tick under one row, while he holds the thing
function W.look(n, u, text)
  for _ = 1, n do
    W.tick = W.tick + 50
    if u and #u.inventory > 1 then
      if not W.row then W.row = {text = text, n = 0}; table.insert(W.rows, W.row) end
      W.row.n = W.row.n + 50
    end
    farms.look_hands(false); W.old = farms.look_hands and #W.ground or 0; told.look(false)
  end
end
return W
"""
CANCEL = "{} cancels Store item in bin: Drop-off inaccessible."


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8") for n in ("ai-full-hands", "ai-feat-farms")]
    return lua, lua.eval("function(...) " + WORLD + " end")(*src)


if LuaRuntime is not None:
    @test("lua: a dwarf without a job between two ticks, named by DF's cancels each tick, is freed within 250 ticks; the old look alone never did")
    def _():
        lua, W = world()
        u = W.dwarf(1, 'Mafol Nishfikod "Tradeglazed", Miner', lua.table())
        for _i in range(50):
            W.farms.look_hands(False)
            W.tick += 50
        assert len(W.ground) == 0
        W.look(10, u, CANCEL.format("Mafol Nishfikod, Miner"))
        assert list(W.ground.values()) == [501], list(W.ground.values())
        assert W.rows[1].n <= 250 and len(u.inventory) == 1, W.rows[1].n
        assert W.removed == 0
        r = W.told.report()
        assert r.freed == 1 and r.last[1].job == "none" and r.last[1].kind == "GOBLET"

    @test("lua: he is freed too when he walks about with a store job standing")
    def _():
        lua, W = world()
        u = W.dwarf(1, 'Eral Limulethad "Golddecent", Administrator', lua.table(job=2))
        for i in range(8):
            u.pos.x = 10 + i
            W.look(1, u, CANCEL.format("Eral Limulethad, Administrator"))
        assert list(W.ground.values()) == [501] and W.removed == 1

    @test("lua: left alone: one whose name another's begins with, one in no burrow, one who drinks, and one whose row stands still")
    def _():
        lua, W = world()
        W.dwarf(1, 'Mafol Umam "A", Doctor', lua.table())                 # the storm is Mafol Umamiteb's
        W.dwarf(2, 'Mafol Umamiteb "B", Doctor', lua.table(free=True))
        W.dwarf(3, 'Rith Asen "C", Cook', lua.table(job=6))
        W.dwarf(4, 'Olin Zes "D", Scholar', lua.table())
        u = W.units[2]
        W.rows[1] = lua.table(text=CANCEL.format("Olin Zes, Scholar"), n=2000)
        W.rows[2] = lua.table(text=CANCEL.format("Rith Asen, Cook"), n=0)
        for _i in range(8):
            W.rows[2].n += 50
            W.look(1, u, CANCEL.format("Mafol Umamiteb, Doctor"))
        assert len(W.ground) == 0 and W.removed == 0

    @test("lua: a refused drop is told, and a dry look changes nothing")
    def _():
        lua, W = world()
        W.move = False
        u = W.dwarf(1, 'Mafol Nishfikod "T", Miner', lua.table())
        W.look(6, u, CANCEL.format("Mafol Nishfikod, Miner"))
        r = W.told.report()
        assert r.refused >= 1 and r.freed == 0 and r.now[1].item == 501
        n = r.refused
        W.told.look(True)
        assert W.told.report().refused == n and len(W.ground) == 0

    @test("lua: the bridge's own watch runs it, and not while the AI is halted")
    def _():
        lua, W = world()
        W.dwarf(1, 'Mafol Nishfikod "T", Miner', lua.table())
        W.rows[1] = lua.table(text=CANCEL.format("Mafol Nishfikod, Miner"), n=50)
        W.halted = True
        W.farms.start()
        for i in range(12):
            if i == 6:
                assert len(W.ground) == 0
                W.halted = False
            W.tick += 50
            W.rows[1].n += 50
            W.timer()
        assert list(W.ground.values()) == [501]


@test("journal: one freed by DF's cancels gets the same line, once")
def _():
    m = Memory()
    s = {"farms_watch": {"freed": 0, "last": [], "full_hands": {"freed": 1, "last": [{"id": 1, "kind": "GOBLET"}]}}}
    rows = F.journal(s, m)
    assert rows and rows[0]["total"] == 1 and rows[0]["last"][0]["kind"] == "GOBLET", rows
    assert F.journal(s, m) == []


if __name__ == "__main__":
    sys.exit(finish())
