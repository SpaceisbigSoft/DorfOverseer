"""(0.109 inbox3) Wells, levers and gates before traps in line for parts; a gate's link takes the mechanisms idle
traps hold, and its order waits for no other; the census counts no cell as a free bedroom; no stairwell asked for a
district at the stair's top; a cistern's plug refused is no longer ordered dug.

    python tests/test_109_partsfirst.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test, need_lua  # noqa: E402

import features  # noqa: E402
import masterplan  # noqa: E402
import order_check  # noqa: E402
import planner_built as pb  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, Proposal  # noqa: E402
from planner_gates import _lever_rule  # noqa: E402

features.load()
DAY = 1200


def ctx(mem=None, **cfg):
    return SimpleNamespace(memory=mem or Memory(), cfg={**CFG, **cfg}, traits={}, citizens=50, rules={}, now=0)


def state(first=(), day=100, **kw):
    s = {"date": {"year": 250, "tick": day * DAY}, "wall_time": 1e9, "orders": [], "dwarves": {"total": 50},
         "buildings": {"workshops": {"Mechanics": 1}, "furnaces": {}}, "supplies": {"mechanisms_free": 0},
         "built_watch": {"n": 12, "list": [], "first": list(first)}}
    s.update(kw)
    return s


def row(i, kind, days=60, **q):
    return {"id": i, "kind": kind, "x": 1, "y": 2, "e": 40, "days": days, "q": q}


def first(s, c):
    p = []
    pb.first_rule(s, c, p, [])
    return p[0].action["ids"] if p else None


@test("a well behind eleven traps goes first; those at the head already, or only behind each other, don't")
def _():
    assert first(state([row(9, "Well", mechanism=12)]), ctx()) == [9]
    assert first(state([row(9, "Well", mechanism=12)]), ctx(built_first_on=False)) is None
    assert first(state([row(9, "Well", mechanism=1)]), ctx()) is None
    assert first(state([row(9, "Well", mechanism=2), row(8, "Lever", mechanism=1)]), ctx()) is None
    assert first(state([row(9, "Well", mechanism=3), row(8, "Lever", mechanism=1), row(7, "Door", door=1)]), ctx()) == [7, 9, 8]
    assert first(state(built_watch={"error": "x"}), ctx()) is None


@test("moved three times and still behind: left for 28 days")
def _():
    c, s = ctx(), state([row(9, "Well", mechanism=12)])
    for n in range(3):
        assert first(s, c) == [9], n
        pb.record({"type": "built_first", "ids": [9]}, {"ok": True}, c.memory, (100 + n) * DAY + 250 * 403200)
    assert first(state([row(9, "Well", mechanism=12)], day=103), c) is None
    assert first(state([row(9, "Well", mechanism=12)], day=131), c) == [9]


GATE = {"id": 1, "kind": "surface", "x": 108, "y": 149, "z": 170, "sealed": False, "bridges_unworked": [32]}


def links(s, **cfg):
    import planner_gates as PG
    p, old = [], (PG._free_gate_levers, PG._link_wanted, PG._lever_far_enough)
    PG._free_gate_levers = lambda s: [{"id": 49}]
    PG._link_wanted = lambda s, e, lid, hatches=False: [32]
    PG._lever_far_enough = lambda lv, e: True
    try:
        _lever_rule(s, Memory(), {**CFG, **cfg}, [GATE], 0, p)
    finally:
        PG._free_gate_levers, PG._link_wanted, PG._lever_far_enough = old
    return [(x.rule, x.action) for x in p]


@test("a gate's link takes the mechanisms of the traps that wait for blades; too few there: ordered as before")
def _():
    s = state(entrances={"free_mechanisms": 1, "entrances": [GATE]})
    s["built_watch"]["spare"] = 10
    assert links(s) == [("gate_lever", {"type": "link_lever", "lever_id": 49, "target_id": 32, "spare": True})]
    assert links(s, built_spare_on=False)[0][0] == "mechanisms"
    s["built_watch"]["spare"] = 1
    s["entrances"]["free_mechanisms"] = 0
    assert links(s)[0][0] == "mechanisms"
    s["entrances"]["free_mechanisms"] = 2
    assert links(s) == [("gate_lever", {"type": "link_lever", "lever_id": 49, "target_id": 32})]


@test("the link's mechanisms wait neither for stone the cups claimed nor for an old cancel; the traps' do")
def _():
    orders = [{"id": 1, "recipe": "stone_mugs", "by_ai": True, "active": True, "amount_left": 50, "material": "INORGANIC"}]
    s = state(orders=orders, entrances={"free_mechanisms": 1, "entrances": []}, stone_use={"usable": 40},
              supplies={"mechanisms_free": 1, "usable_boulders": 40}, stocks={"boulders": 40})
    old = pb._links_short
    old_f = order_check.order_feasible
    miss = {"ok": False, "missing": "inputs", "key": "boulders", "have": 40, "what": "46 of them claimed"}
    order_check.order_feasible = lambda *a, claims=True, **k: dict(miss) if claims else {"ok": True}
    try:
        m = Memory()
        m.order_loop = {"misses": {"mechanisms|": {"tick": 250 * 403200 + 95 * DAY, "what": "no job made", "snap": {}}}}
        now = 250 * 403200 + 100 * DAY

        def held(rule="mechanisms", **cfg):
            p = Proposal(rule, {"type": "work_order", "recipe": "mechanisms", "amount": 9}, "", 4, is_order=True)
            return order_check.order_gate(p, s, m, {**CFG, **cfg}, now), p.action["amount"]
        pb._links_short = lambda s: 1
        assert held() == (None, 1) and held("mechanism_stock") == (None, 1)
        assert "claimed" in held(built_spare_on=False)[0] and "claimed" in held("planned_parts")[0]
        pb._links_short = lambda s: 0
        assert "claimed" in held()[0]
    finally:
        pb._links_short, order_check.order_feasible = old, old_f


@test("no stairwell for a district the main stair doesn't reach two levels above (A: asked 7 times)")
def _():
    m = Memory()
    ds = [{"id": "defence", "kind": "defence", "lo": 41, "hi": 42, "dirs": ["east"], "levels": [1, 2]},
          {"id": "industry", "kind": "industry", "lo": 20, "hi": 25, "dirs": ["east"], "levels": []}]
    m.atlas = {"plan": {"spine": {"x": 1, "y": 1, "top": 42, "bottom": 5}, "districts": ds}}
    assert masterplan.stairwell_district(m)["id"] == "industry"
    m.atlas["plan"]["districts"] = ds[:1]
    assert masterplan.stairwell_district(m) is None


# buildingplan as buildingplan_cycle.cpp has it: a queue a part, the first in line served
PLAN = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
local W = {all = {}, saved = {}, q = {}, free = 0, next = 100, own = {}}
env.W = W
local function enum(t) local e = {}; for i, k in ipairs(t) do e[k], e[i] = i, k end; return e end
env.df = {global = {cur_year = 250, cur_year_tick = 0, world = {buildings = {all = W.all}}},
  building_type = enum{'Trap', 'Well', 'Door', 'Civzone', 'Stockpile'}, trap_type = enum{'WeaponTrap', 'Lever'},
  job_type = enum{'ConstructBuilding', 'DestroyBuilding'}, unit_labor = {},
  building = {find = function(id) for _, b in ipairs(W.all) do if b.id == id then return b end end end}}
function W.add(id, kind, x, trap, ...)
  local wants, els = {...}, {}
  for i in ipairs(wants) do els[i] = i end
  local b = {id = id, x1 = x, x2 = x, y1 = 5, y2 = 5, z = 3, centerx = x, centery = 5, name = '', wants = {},
             jobs = {{job_type = 1, flags = {}, job_items = {elements = els}}}, trap_type = trap and env.df.trap_type[trap]}
  for i, w in ipairs(wants) do b.wants[i] = {w, 1}; W.q[w] = W.q[w] or {}; table.insert(W.q[w], b) end
  function b:getType() return env.df.building_type[kind] end
  function b:getBuildStage() return 0 end
  function b:getMaxBuildStage() return 1 end
  table.insert(W.all, b)
  return b
end
local function pull(b)
  for _, q in pairs(W.q) do for i = #q, 1, -1 do if q[i] == b then table.remove(q, i) end end end
end
function W.cycle(n)                       -- n mechanisms made
  W.free = W.free + n
  local q = W.q.Mechanism
  while W.free > 0 and q[1] do
    for _, w in ipairs(q[1].wants) do if w[1] == 'Mechanism' then w[2] = 0 end end
    table.remove(q, 1); W.free = W.free - 1
  end
end
function W.has(id) return env.df.building.find(id).wants[1][2] == 0 end
local BP = {isPlannedBuilding = function(b) return b.wants ~= nil end,
  getDescString = function(b, i) local w = b.wants[i + 1]; return w[2] .. ' ' .. w[1] .. ' (any material)' end,
  getQueuePosition = function(b, i) local w = b.wants[i + 1]
    if w[2] == 0 then return 0 end
    for k, x in ipairs(W.q[w[1]]) do if x == b then return k end end return 0 end,
  makeTopPriority = function(b)
    for _, q in pairs(W.q) do for i, x in ipairs(q) do if x == b then table.remove(q, i); table.insert(q, 1, b) break end end end end}
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.dfhack = {job = {getWorker = function() end}, maps = {getWalkableGroup = function() return 1 end},
  units = {getCitizens = function() return {} end},
  buildings = {deconstruct = function(b)
      if b.wants[1][2] == 0 then W.free = W.free + 1 end
      pull(b)
      for i, x in ipairs(W.all) do if x == b then table.remove(W.all, i) break end end
      return true end,
    findAtTile = function(p) for _, b in ipairs(W.all) do if b.centerx == p.x then return b end end end}}
local U = {now_tick = function() return env.df.global.cur_year * 403200 + env.df.global.cur_year_tick end,
  site_get = function(k, d) return W.saved[k] or d end, site_put = function(k, v) W.saved[k] = v end}
local B = {elevation_offset = function() return 0 end, citizen_groups = function() return {[1] = true} end,
  qf_try = function(mode, cells, z, x)
    W.next = W.next + 1; W.own[W.next] = true
    W.add(W.next, 'Trap', x, 'WeaponTrap', 'Mechanism', 'Trapcomp')
    return true end}
env.reqscript = function(n) return ({['ai-util'] = U, ['ai-builder'] = B,
  ['ai-gates'] = {ai_planned_building = function(b) return W.own[b.id] == true end}})[n] or {} end
env.require = function(n) if n == 'plugins.buildingplan' then return BP end error('none') end
assert(load(src, 'ai-feat-built', 't', env))()
return env
"""


def game(traps=11):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(PLAN, (ROOT / "lua" / "ai-feat-built.lua").read_text(encoding="utf-8"))
    for i in range(traps):
        env.W.add(i + 1, "Trap", 10 + i, "WeaponTrap", "Mechanism", "Trapcomp")
        env.W.own[i + 1] = True
    return lua, env, env.W


@test("lua: the well placed after eleven traps gets the next mechanism once put first, not the twelfth")
def _():
    need_lua()
    lua, env, W = game()
    W.add(50, "Well", 40, None, "Mechanism")
    W.add(51, "Door", 41, None, "Door")            # not the AI's gate piece
    r = env.watch()
    assert [(x.id, x.kind, x.q.mechanism) for x in r.first.values()] == [(50, "Well", 12)]
    W.cycle(1)
    assert not W.has(50)
    go = env.FEATURE.actions.built_first
    assert not go(lua.table_from({"ids": lua.table_from([1])})).ok              # a trap is never put first
    r = go(lua.table_from({"ids": lua.table_from([50])}))
    assert r.ok and list(r.moved.values()) == [50]
    W.cycle(1)
    assert W.has(50) and env.watch().first is None


@test("lua: the mechanisms idle traps hold come free for a link; the traps stand planned again, as old as they were")
def _():
    need_lua()
    lua, env, W = game(4)
    W.own[3] = False                                # the player's
    W.cycle(3)
    env.watch()
    env.df["global"].cur_year_tick = 30 * DAY
    assert env.watch().spare == 2
    assert env.spare_mechanisms(2) == 2 and W.free == 2
    r = env.watch()
    assert r.n == 4 and sorted(x.days for x in r.list.values()) == [30] * 4 and not any(x.re for x in r.list.values())
    assert env.spare_mechanisms(2) == 0


if __name__ == "__main__":
    finish()
