"""(0.118f, 3.6) What the "Store item in bin" jobs are spent on: read from the jobs, for a target bin never gets DF's `in_job` flag.

    python tests/test_118_goods_jobs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

WORLD = r"""
local jobs_src, piles_src = ...
local env = setmetatable({}, {__index = _G})
local names = {}
for i, k in ipairs({'BIN', 'AMULET', 'PANTS', 'BAR'}) do names[i], names[k] = k, i end
local W = {other = setmetatable({}, {__index = function(t, k) t[k] = {} return t[k] end}), piles = {}, list = {}}
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {item_type = names, building_type = {Workshop = 1, Stockpile = 2}, job_type = {[1] = 'StoreItemInBin', [2] = 'Dig'},
  job_role_type = {Hauled = 2, TargetContainer = 6}, specific_ref_type = {JOB = 1},
  global = {world = {items = {other = W.other}, jobs = {list = W.list}, buildings = {other = {STOCKPILE = W.piles}}}}}
env.dfhack = {job = {getWorker = function(j) return j.worker end},
  maps = {getWalkableGroup = function(p) return p.x >= 90 and 9 or 1 end,
    getTileFlags = function(x) return {pile = x < 20, outside = x >= 50}, {item = false} end},
  buildings = {containsTile = function() return true end, getStockpileContents = function(sp) return sp.has end},
  items = {getHolderUnit = function(it) return it.unit end, getHolderBuilding = function(it) return it.shop end, getPosition = function(it) return it.x, 1, 1 end,
    getContainedItems = function() return {} end, getSpecificRef = function(it) return {data = {job = it.job}} end}}
local jobs, piles
env.reqscript = function(n)
  if n == 'ai-goods-jobs' then return jobs end
  if n == 'ai-util' then return {item_free = function() return true end} end
  if n == 'ai-bridge' then return {main_walk_groups = function() return {[1] = true} end} end
  if n == 'ai-society' then return {find_burrow = function() end, CUP_OTHER_MATS = {wood = 0, bone = 2}, cup_material = function(it) return it.mat end} end
  if n == 'ai-near-gates' then return {BURROW_NAME = 'x'} end
  error('no ' .. n)
end
local function load_in(src) local e = setmetatable({}, {__index = env}); assert(load(src, 'x', 't', e))() return e end
jobs = load_in(jobs_src); piles = load_in(piles_src)
W.P = piles
local id, shop = 0, {getType = function() return 1 end}
function W.item(kind, x, o)
  o = o or {}; id = id + 1
  local it = {id = id, x = x, flags = {forbid = o.forbid, in_job = o.in_job}, shop = o.shop and shop, unit = o.unit, mat = o.mat or {kind = 'inorganic', index = 1}, age = o.age or 0,
    subtype = {armorlevel = 0}, getType = function() return names[kind] end, getQuality = function() return o.q or 0 end, getOverallQuality = function() return o.q or 0 end}
  table.insert(W.other[kind], it)
  return it
end
function W.pile(pid, bins)
  local fg = {type = {[2] = true, [3] = true}, mats = {[1] = true}, other_mats = {[0] = true, [2] = false}, quality_core = {[0] = true}, quality_total = {[0] = true}}
  table.insert(W.piles, {id = pid, x1 = 1, x2 = 4, y1 = 1, y2 = 1, z = 1, has = bins, storage = {max_bins = 4}, stockpile_flag = {use_links_only = false},
    settings = {flags = {finished_goods = true}, finished_goods = fg}})
end
function W.job(bin, thing, worker, kind)
  local j = {job_type = kind or 1, worker = worker, items = {{item = bin, role = 6}, {item = thing, role = 2}}}
  thing.job, thing.flags.in_job = j, true
  local at = W.list
  while at.next do at = at.next end
  at.next = {item = j}
end
return W
"""


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8") for n in ("ai-goods-jobs", "ai-goods-piles")]
    lua.globals().W = lua.eval("function(...) " + WORLD + " end")(*src)
    return lua


if LuaRuntime is not None:
    @test("lua: a bin a job names is busy though it bears no in_job flag; the jobs by where their thing lies, and who is on them")
    def _():
        lua = world()
        lua.execute("""
            B = {} for i = 1, 6 do B[i] = W.item('BIN', i) end
            W.pile(7, {B[1], B[2], B[3], B[4], B[5]})                      -- (the sixth lies in a pile of bars)
            W.job(B[1], W.item('PANTS', 60)); W.job(B[2], W.item('PANTS', 95)); W.job(B[3], W.item('PANTS', 30, {forbid = true}))
            W.job(B[4], W.item('AMULET', 30, {shop = true}), {}); W.job(B[4], W.item('AMULET', 30, {unit = {}}), {})
            W.job(B[6], W.item('BAR', 30)); W.job(B[5], W.item('BAR', 30), nil, 2)
        """)
        r = lua.eval("W.P.report()")
        f = r.filling
        assert (f.jobs, f.taken, f.goods, f.bins, f.most, f.odd) == (6, 2, 5, 4, 2, None), dict(f)
        assert {k: (v.n, v.taken) for k, v in f["from"].items()} == {
            "outside": (1, 0), "cut_off": (1, 0), "forbidden": (1, 0), "shop": (1, 1), "carried": (1, 1)}
        assert dict(f.kinds) == {"clothes": 3, "goods": 2}
        assert r.piles[1].busy == 4 and r.piles[1].bins == 5

    @test("lua: no job at all: every bin is free, and that is told as 0")
    def _():
        lua = world()
        lua.execute("W.pile(7, {W.item('BIN', 1)})")
        r = lua.eval("W.P.report()")
        assert r.piles[1].busy == 0 and r.filling.jobs == 0

    @test("lua: what lies in a shop without a job: which setting refuses it, or none does; DF's age is ten ticks a step")
    def _():
        lua = world()
        lua.execute("""
            W.pile(7, {})
            W.item('AMULET', 30, {shop = true, age = 1210})
            W.item('AMULET', 30, {shop = true, mat = {kind = 'bone'}}); W.item('AMULET', 30, {shop = true, q = 5})
            W.item('AMULET', 30, {shop = true, mat = {kind = 'other'}})
        """)
        s = lua.eval("W.P.report().shops")
        assert (s.n, s.fit, s.oldest, s.unread) == (4, 2, 10, None), dict(s)
        assert dict(s.unfit) == {"material": 1, "quality": 1}
        lua.execute("W.pile(8, {}); W.piles[2].settings.finished_goods.other_mats[2] = true")
        assert dict(lua.eval("W.P.report().shops.unfit")) == {"quality": 1}      # one pile that takes it is enough


if __name__ == "__main__":
    sys.exit(finish())
