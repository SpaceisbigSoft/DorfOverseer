"""(0.109) The trade depot inside, behind its own gate (lua/ai-feat-depot.lua, brain/planner_depot.py).

The real builder and the real gates over one drawn map: a stair down from open ground, the fort below.
Each step is taken and dug or built as the game would, and at every step the outside is walked in from
the map's edge: it must never reach the fort but by the stair's hatch and, once joined, the depot's
gate, which stands shut until the gates' own scan sees that it closes the new way in.

What only a game can say: that wagons come down the road. Needs lupa.

    python tests/test_109_depot.py
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

import features  # noqa: E402
import planner_depot as PD  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402

features.load()


def _harness() -> str:
    tree = ast.parse((ROOT / "tests" / "test_builder.py").read_text(encoding="utf-8"))
    return next(n.value.value for n in tree.body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "HARNESS")


SIM = r"""
local B, W, gates_src, feat_src = ...
local P = {blds = {}, next_id = 1, links = {}, caravans = {}, units = {}, dangers = {}, pulls = 0}
local function enum(names) local t = {} for i, n in ipairs(names) do t[n] = i; t[i] = n end return t end
df = {global = {cur_year = 250, cur_year_tick = 0, plotinfo = {caravans = P.caravans, civ_id = 1},
        world = {units = {active = P.units}, buildings = {all = P.blds, other = {TRADE_DEPOT = {}, TRAP = {}, ZONE_MEETING_HALL = {}}}}},
      building_type = enum{'Bridge', 'Trap', 'Door', 'Hatch', 'TradeDepot', 'Construction'},
      trap_type = enum{'Lever', 'CageTrap'}, construction_type = enum{'Wall', 'Fortification'},
      item_type = {}, caravan_state = {T_trade_state = enum{'Approaching', 'AtDepot', 'Leaving', 'None'}},
      building = {find = function(id) for _, b in ipairs(P.blds) do if b.id == id then return b end end end}}
local function noop() end
dfhack.timeout, dfhack.timeout_active = function() return 1 end, function() return true end
df.job_type = enum{'DestroyBuilding', 'LinkBuildingToTrigger'}
dfhack.units = {isDead = function(u) return u.dead == true end, isActive = function() return true end,
                getCitizens = function() return P.citizens end, isCitizen = function(u) return u.citizen == true end,
                isDanger = function(u) return u.bad == true end, isInvader = function(u) return u.bad == true end}
dfhack.gui = {showAnnouncement = noop}
dfhack.buildings = {
  findAtTile = function(p) for _, b in ipairs(P.blds) do
      if b.z == p.z and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2 then return b end end end,
  deconstruct = function(b)
      for i, o in ipairs(P.blds) do if o == b then table.remove(P.blds, i) break end end
      local td = df.global.world.buildings.other.TRADE_DEPOT
      for i, o in ipairs(td) do if o == b then table.remove(td, i) break end end
  end}
function P.add(kind, x1, y1, x2, y2, z, built, more)
  local b = {id = P.next_id, x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = z, centerx = (x1 + x2) // 2, centery = (y1 + y2) // 2,
             name = '', jobs = {}, stage = built and 1 or 0, linked_mechanisms = {}, general_refs = {},
             gate_flags = {raised = false, raising = false, lowering = false}, door_flags = {closed = false, forbidden = false}}
  P.next_id = P.next_id + 1
  b.kind = kind
  if kind == 'Lever' then b.trap_type = df.trap_type.Lever end
  function b:getType() return df.building_type[kind == 'Lever' and 'Trap' or kind] end
  function b:getBuildStage() return b.stage end
  function b:getMaxBuildStage() return 1 end
  for k, v in pairs(more or {}) do b[k] = v end
  table.insert(P.blds, b)
  if kind == 'TradeDepot' then table.insert(df.global.world.buildings.other.TRADE_DEPOT, b) end
  return b
end

-- (the save gives each reader its own copy, as the game's JSON does)
local function copy(v) if type(v) ~= 'table' then return v end local o = {} for a, b in pairs(v) do o[a] = copy(b) end return o end
dfhack.persistent.getSiteData = function(k, default) if W.persist[k] == nil then return default end return copy(W.persist[k]) end
dfhack.persistent.saveSiteData = function(k, v) W.persist[k] = copy(v) end

-- the gates, over the builder's map
local G = setmetatable({}, {__index = _G})
local base = reqscript
local mods = {}
reqscript = function(n)
  if n == 'ai-gates' then return G end
  if n == 'ai-builder' then return B end
  if mods[n] then return mods[n] end
  return base(n)
end
P.mods = mods
assert(load(gates_src, 'ai-gates', 't', G))()
local WALK = {FLOOR = true, RAMP = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
G.tile = function(x, y, z)
  local t = W.peek(x, y, z)
  if not t then return nil end
  return {walk = WALK[t.shape] == true, shape = t.shape, material = t.material, outside = t.outside == true, feature = false,
          liquid = false, depth = 0, occupied = dfhack.buildings.findAtTile({x = x, y = y, z = z}) ~= nil}
end
G.map_size = function() return W.size[1], W.size[2], W.size[3] end
G.building_at = function(x, y, z) return dfhack.buildings.findAtTile({x = x, y = y, z = z}) end
local KIND = {Bridge = 'bridge', Door = 'door', Hatch = 'hatch'}
G.gate_buildings = function()
  G.AI_LEVERS_WAITING, G.AI_LEVER_WAITING = {}, false
  local out = {}
  for _, b in ipairs(P.blds) do
    if KIND[b.kind] then
      local r = {id = b.id, kind = b.stage == 1 and KIND[b.kind] or 'pending', what = KIND[b.kind], x1 = b.x1, y1 = b.y1,
                 x2 = b.x2, y2 = b.y2, z = b.z, name = b.name, levers = {}, jobs = 1, suspended = 0}
      for _, l in ipairs(P.links[b.id] or {}) do
        local lv = df.building.find(l)
        if lv then table.insert(r.levers, {id = l, x = lv.x1, y = lv.y1, z = lv.z, name = lv.name, targets = {b.id}}) end
      end
      table.insert(out, r)
    end
  end
  return out
end
G.lever_links = function() return P.links end
G.unlinked_ai_levers = function() return {} end
G.link_lever = function(l, t, dry) if not dry then P.links[t] = {l} end return {ok = true, dry_run = dry or nil} end
G.visible_dangers = function() return P.dangers, 0 end
G.pull_instant = function(l)
  P.pulls = P.pulls + 1
  if P.stuck then return true end
  for t, ls in pairs(P.links) do if ls[1] == l then
    local b = df.building.find(t); if b then b.gate_flags.raised = not b.gate_flags.raised end end end
  return true
end
dfhack.run_command_silent = function(c, op, _, id) if c == 'lever' and op == 'pull' then G.pull_instant(tonumber(id)) end return '', 0 end
G.CR_OK, CR_OK = 0, 0
G.place_hook = function(text, pos)
  local w, h = text:match('%((%d+)x(%d+)%)')
  local kind = text:match('^g') and 'Bridge' or text == 'Tl' and 'Lever' or text == 'd' and 'Door'
  P.add(kind, pos.x, pos.y, pos.x + (tonumber(w) or 1) - 1, pos.y + (tonumber(h) or 1) - 1, pos.z, false, {text = text})
  return true
end
G.name_hook = function(pos, name) dfhack.buildings.findAtTile(pos).name = name end
P.G = G

-- a stair down from open ground at z80 under a hatch, the fort at z70-75
function P.world()
  W.reset()
  for z = 66, 80 do for x = 40, 80 do for y = 55, 65 do
    if not (x == 60 and y == 60) and (z > 75 or z < 70) then W.set(x, y, z, {shape = 'WALL'}) end
  end end end
  for x = 0, 119 do for y = 0, 119 do
    if not (x == 60 and y == 60) then W.set(x, y, 80, {shape = 'FLOOR', material = 'SOIL', outside = true}) end
    W.set(x, y, 81, {shape = 'EMPTY', outside = true})
  end end
  W.set(60, 60, 80, {shape = 'STAIR_DOWN', outside = true})
  P.citizens = {}
  W.citizens = {}
  for i = 1, 25 do
    table.insert(W.citizens, {x = 42 + i, y = 57, z = 72})
    table.insert(P.citizens, {pos = {x = 42 + i, y = 57, z = 72}, citizen = true, flags1 = {}})
  end
  for i = #P.blds, 1, -1 do P.blds[i] = nil end
  for i = #P.caravans, 1, -1 do P.caravans[i] = nil end
  for i = #P.units, 1, -1 do P.units[i] = nil end
  P.links, P.dangers, P.pulls, P.stuck = {}, {}, 0, nil
  df.global.world.buildings.other.TRADE_DEPOT = {}
  df.global.cur_year_tick = 0
  P.hatch = P.add('Hatch', 60, 60, 60, 60, 80, true)
  P.old = P.add('TradeDepot', 80, 78, 84, 82, 80, true)
  G.GATES = {scanned = false}
  G.scan(0)
end
B.pasture_anchors = function() return {{x = 60, y = 60, z = 80}} end
B.elevation_offset = function() return 0 end
B.wagon_building = function(x, y, z)
  local b = dfhack.buildings.findAtTile({x = x, y = y, z = z})
  if not b then return nil end
  if b.kind == 'Bridge' then return {occ = b.gate_flags.raised and 'Impassable' or 'Floored', kind = 'Bridge', id = b.id} end
  if b.kind == 'TradeDepot' then return {occ = 'Floored', kind = 'TradeDepot', id = b.id} end
  return {occ = 'Dynamic', kind = b.kind, id = b.id}
end
B.DEEP_DEPOT_SECONDS, B.DEEP_WAGON_SECONDS = 20, 10

-- the dwarves: what is marked is dug, what is placed is built
local SHAPE = {h = 'RAMP_TOP', d = 'FLOOR', ramp = 'RAMP'}
function P.work()
  local d = B.deep_depot_data()
  if d and d.stage == 'digging' then
    for _, t in ipairs(d.tiles) do W.set(t.x, t.y, t.z, {shape = SHAPE[t.r], designated = false, outside = t.r ~= 'd'}) end
  end
  for _, t in ipairs(d and d.passage or {}) do
    if W.get(t.x, t.y, t.z).designated then W.set(t.x, t.y, t.z, {shape = 'FLOOR', designated = false}) end
  end
  for _, c in ipairs(W.placed or {}) do
    if c.text == 'D' then P.inner = P.add('TradeDepot', c.x - 2, c.y - 2, c.x + 2, c.y + 2, c.z, true, {accessible = 0, times_wagon_completed_dropoff = 0}) end
  end
  W.placed = {}
  for _, b in ipairs(P.blds) do b.stage = 1 end
  B.DEEP_CHECK = {}
  P.said = P.env.guard()             -- (its timer, every 100 ticks in the game)
end

-- walked in from outside past what is shut (the hatch shut too): is the fort's stair reached? and the hall?
function P.breach()
  G.cache, G.edge_cache = {}, {}
  local seen, q, head = {}, {}, 1
  local function k(x, y, z) return (z * 4096 + y) * 4096 + x end
  local function go(x, y, z)
    if x < 30 or y < 30 or x > 95 or y > 95 then return end      -- (open ground out to the edge)
    local t = G.tile(x, y, z)
    if not t or not t.walk or seen[k(x, y, z)] then return end
    local b = dfhack.buildings.findAtTile({x = x, y = y, z = z})
    if b and (b.kind == 'Hatch' or b.kind == 'Door' and b.door_flags.forbidden or b.kind == 'Bridge' and b.gate_flags.raised) then return end
    seen[k(x, y, z)] = true
    table.insert(q, {x, y, z})
  end
  go(30, 30, 80)
  while head <= #q do
    local c = q[head]; head = head + 1
    G.moves(c[1], c[2], c[3], G.tile(c[1], c[2], c[3]), go)
  end
  local d = B.deep_depot_data()
  return seen[k(60, 60, 79)] == true, d ~= nil and d.depot ~= nil and seen[k(d.depot.x, d.depot.y, d.depot.z)] == true
end

local fenv = setmetatable({}, {__index = _G})
assert(load(feat_src, 'ai-feat-depot', 't', fenv))()
P.F, P.env = fenv.FEATURE, fenv
return P
"""

_RT: dict = {}


def world():
    need_lua()
    if not _RT:
        from lupa.lua53 import LuaRuntime
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().LUA_DIR = str(ROOT / "lua")
        B, W = lua.execute(_harness(), (ROOT / "lua/ai-layouts.lua").read_text(encoding="utf-8"),
                           (ROOT / "lua/ai-builder.lua").read_text(encoding="utf-8"))
        P = lua.execute(SIM, B, W, module_src("ai-gates.lua"), module_src("ai-feat-depot.lua"))
        _RT.update(lua=lua, B=B, W=W, P=P)
    _RT["P"].world()
    return _RT["lua"], _RT["B"], _RT["W"], _RT["P"]


def back(v):
    if type(v).__name__ != "_LuaTable":
        return v
    keys = list(v.keys())
    return [back(v[k]) for k in sorted(keys)] if keys and all(isinstance(k, int) for k in keys) else {k: back(v[k]) for k in keys}


def act(**kw):
    return back(_RT["P"].F.actions.inner_depot(_RT["lua"].table_from(kw)))


def sec():
    return back(_RT["P"].F.sections.inner_depot())


def days(n):
    _RT["lua"].eval("function(n) df.global.cur_year_tick = df.global.cur_year_tick + n end")(int(n * 1200))


def run(sec_, traits=None, citizens=40, fn=PD.depot_rule, mem=None, props=None, **more):
    s = {"inner_depot": sec_, "civ_alert": False, "others_on_map": {"threats": []}, "date": {"year": 252, "tick": 100},
         "entrances": {"free_mechanisms": 5, "entrances": []}, "dwarves": {"total": citizens}, "orders": [],
         "farms": {"plots": 5}, "stocks": {"food": 900, "drink": 900}, **more}
    m = mem or Memory()
    if not isinstance(getattr(m, "ext", None), dict):
        m.ext = {}
    ctx = SimpleNamespace(memory=m, cfg=dict(PLANNER_CONFIG), traits=traits or {}, citizens=citizens, rules={}, now=101_000_000)
    p, n = list(props or []), []
    fn(s, ctx, p, n)
    return p, n


def until(step, most=40, walk=False):
    """Steps taken and worked until `step` is the next. walk: the outside is walked in at each one."""
    P, seen = _RT["P"], []

    def closed(*what):
        s = sec()
        if walk and not (s.get("joined") is not None and not s.get("gate_up")):      # (open to all on purpose)
            assert P.breach()[0] is False, ("a way into the fort past the gates", s, *what)

    for _ in range(most):
        s = sec()
        closed(seen)
        if s["step"] == step and not s.get("waiting"):
            return seen
        if not s.get("waiting"):
            dry = act(dry_run=True)
            assert sec()["step"] == s["step"] and (dry.get("dry_run") or not dry["ok"] or dry.get("redig")), (s, dry)
            r = act()
            assert r["ok"] or r.get("waiting"), (s, r)
            seen.append(s["step"])
            closed(r)
        P.work()
        days(1)
    raise AssertionError((step, sec(), seen))


@test("the whole way: road, depot, bridge, lever, link, raised, passage, door, scan, lowered, moved; never an unguarded hole")
def _():
    lua, B, W, P = world()
    seen = until("move", walk=True)
    assert seen == ["plan", "dig", "bridge", "lever", "link", "raise", "passage", "door", "open", "scan", "lower"], seen
    d = B.deep_depot_data()
    es = [e for e in P.G.GATES.entrances.values() if e.deep_road]
    assert len(es) == 1 and es[0].sealed and [g.kind for g in es[0].equipment.values()] == ["bridge"], [back(e.equipment) for e in es]
    br = P.env.look_at(d.gate)
    assert br.kind == "Bridge" and not br.raised and (br.b.x2 - br.b.x1, br.b.y2 - br.b.y1) in ((2, 0), (0, 2))
    lv = P.env.look_at(d.lever)
    assert lv.b.name.lower().startswith("ai gate") and es[0].equipment[1].lever_id == lv.id, (lv.b.name, "the watcher can pull it")
    assert P.breach()[1] is True, "open: the caravans get to the depot"
    P.G.pull_instant(lv.id)
    assert P.breach() == (False, False), "shut: neither the fort nor the merchants are reached"
    P.G.pull_instant(lv.id)
    P.env.traded_at(P.inner)                            # (0.119) and a caravan traded there
    # the game's flag still at no: a year clear by the AI's own check is the proof, not a day less
    assert not act()["ok"] and sec()["waiting"]
    days(334)
    assert sec()["waiting"], sec()
    days(2)
    r = act()
    assert r["ok"] and r["proven_by"] == "our wagon check", r
    left = list(lua.eval("df.global.world.buildings.other.TRADE_DEPOT").values())
    assert len(left) == 1 and left[0].z == d.depot.z and sec()["step"] == "done"


@test("the depot outside goes only when the wagons are proven and no caravan is there")
def _():
    lua, B, W, P = world()
    until("lower")
    assert act()["ok"]
    s = sec()
    assert s["step"] == "move" and s["old"] == 1
    P.inner.accessible = 1                              # the game's own word
    P.env.traded_at(P.inner)                            # (0.119)
    lua.eval("function(P) table.insert(P.caravans, {trade_state = df.caravan_state.T_trade_state.AtDepot, time_remaining = 500}) end")(P)
    s = sec()
    assert s["waiting"] and "caravan" in s["why"], s
    assert not act()["ok"] and P.env.old_depots(B.deep_depot_data())[1] is not None
    lua.eval("function(P) P.caravans[1] = nil end")(P)
    r = act()
    assert r["ok"] and r["removed"] == 1 and r["proven_by"] == "the game", r
    assert sec()["step"] == "done"


@test("the lever pulled and the bridge not up: no passage is dug, the fort stays closed off from the hall")
def _():
    lua, B, W, P = world()
    until("raise")
    P.stuck = True
    act()
    for _ in range(12):
        P.work()
        days(1)
        s = sec()
        assert s["step"] == "raise", s
        if not s.get("waiting"):
            act()
    assert B.deep_depot_data().passage is None and P.breach()[0] is False and P.pulls >= 2


@test("an enemy near, the gates on guard, a caravan or a dwarf in the hall: the raise waits")
def _():
    lua, B, W, P = world()
    until("raise")
    d = B.deep_depot_data()
    P.dangers = lua.table_from([lua.table_from({"id": 1, "invader": True, "pos": lua.table_from({"x": 1, "y": 1, "z": 80})})])
    assert "danger" in sec()["why"] and not act()["ok"]
    P.dangers = lua.table()
    P.G.GATES.armed = True
    assert "danger" in sec()["why"]
    P.G.GATES.armed = None
    lua.eval("function(P, p) table.insert(P.units, {pos = {x = p.x, y = p.y, z = p.z}, flags1 = {}}) end")(P, d.depot)
    assert "in the hall" in sec()["why"]
    assert P.pulls == 0


def lose(P, lua, what):
    d = _RT["B"].deep_depot_data()
    b = P.env.look_at(d.gate).b
    if what == "gone":
        lua.eval("function(b) dfhack.buildings.deconstruct(b) end")(b)
    elif what == "lever":
        lua.eval("function(P, b) P.links[b.id] = nil; b.gate_flags.raised = false end")(P, b)
    else:
        b.gate_flags.raised = False


@test("the gate lost, unlinked or let down at any moment before it is joined: no way in is ever open, and the work goes on to its end")
def _():
    for at in ("door", "open", "dug", "scan"):
        for what in ("gone", "lever", "down"):
            lua, B, W, P = world()
            until("scan" if at in ("dug", "scan") else at)
            if at == "open":
                act()                                   # the last tile is marked, not dug
            lose(P, lua, what)
            P.env.guard()
            assert P.breach()[0] is False, (at, what)
            p = back(B.deep_depot_data().passage)[0]
            if at == "open" and what != "down":
                assert not W.get(p["x"], p["y"], p["z"]).designated, "the last rock stays"
            P.work()
            assert P.breach()[0] is False, (at, what)
            until("move")
            assert P.env.look_at(B.deep_depot_data().gate).built, (at, what)


@test("the last tile's dig job is taken off once: a freed job is not reached for again while the game stands paused")
def _():
    lua, B, W, P = world()
    until("open")
    act()                                               # the last tile is marked
    src = (ROOT / "lua/ai-builder.lua").read_text(encoding="utf-8")
    body = src[src.index("local JOB_TILES = {"):src.index("function map_size()")]
    lose(P, lua, "down")
    kept = B.job_tiles
    try:
        got = lua.eval("""function(P, B, body)
          local env = setmetatable({}, {__index = _G})
          assert(load(body, 'job_tiles', 't', env))()      -- (the builder's own, not the harness's)
          B.job_tiles = env.job_tiles
          local p = B.deep_depot_data().passage[1]
          local freed, bad = {}, 0
          local job = {pos = {x = p.x, y = p.y, z = p.z}, job_type = 1}
          df.global.world.jobs = {list = {next = {item = job}}}
          dfhack.job = dfhack.job or {}
          dfhack.job.removeJob = function(j)               -- (deletes the job, as Job::removeJob does)
            if freed[j] then bad = bad + 1 end
            freed[j] = true
            df.global.world.jobs.list.next = nil
          end
          env.job_tiles()                                  -- (read earlier in the same moment)
          P.env.guard(); P.env.guard()
          local left = next(B.job_tiles()) ~= nil
          return {n = freed[job] and 1 or 0, bad = bad, left = left}
        end""")(P, B, body)
        assert (got.n, got.bad, got.left) == (1, 0, False), back(got)
    finally:
        B.job_tiles = kept
        lua.execute("df.global.world.jobs = nil")


@test("at an alarm the passage's door is locked at once, while a dwarf walks to the lever; not on a dwarf in the hall")
def _():
    lua, B, W, P = world()
    until("lower")
    act()
    P.work()
    d = B.deep_depot_data()
    e = next(e for e in P.G.GATES.entrances.values() if e.deep_road)
    P.G.GATES.closed = lua.table_from({e.id: True})          # shut for the watcher, the bridge still down
    P.env.guard()
    assert P.breach()[0] is False
    P.G.pull_instant(P.env.look_at(d.lever).id)
    P.env.guard()
    assert not P.env.look_at(d.door).b.door_flags.forbidden and P.breach() == (False, False), "the bridge is up: the hall is safe"
    P.G.pull_instant(P.env.look_at(d.lever).id)
    P.citizens[1].pos = d.depot
    P.env.guard()
    assert not P.env.look_at(d.door).b.door_flags.forbidden, "let in first"


@test("the depot outside stays while the hall's road is blocked, though DFHack's check says a depot is reached")
def _():
    lua, B, W, P = world()
    until("lower")
    act()
    keep = B.dfhack_wagon_access, B.wagon_building
    lua.eval("function(B) B.dfhack_wagon_access = function() return true end end")(B)
    d = B.deep_depot_data()
    lua.eval("""function(B, d) local was = B.wagon_building
      B.wagon_building = function(x, y, z) if x == d.start.x and y == d.start.y and z == d.start.z then
        return {occ = 'Impassable', kind = 'Statue', id = 999} end return was(x, y, z) end end""")(B, d)
    try:
        for _ in range(8):
            P.work()
            days(5)
            if not sec().get("waiting"):
                act()
        s = sec()
        assert s["step"] == "move" and s["old"] == 1 and "statue" in s["why"], s
    finally:
        B.dfhack_wagon_access, B.wagon_building = keep


@test("a clock that went back, a bridge on the move, a depot already coming down, a depot lost behind its raised gate")
def _():
    lua, B, W, P = world()
    until("lower")
    b = P.env.look_at(B.deep_depot_data().gate).b
    b.gate_flags.lowering = True
    pulls = P.pulls
    assert sec()["waiting"] and "moving" in sec()["why"] and not act()["ok"] and P.pulls == pulls
    b.gate_flags.lowering = False
    lua.eval("function(P) dfhack.buildings.deconstruct(P.inner) end")(P)
    assert B.deep_depot_status().gate_up and sec()["step"] == "lower", sec()
    assert act()["ok"]
    lua.eval("""function(P) P.inner = P.add('TradeDepot', P.inner.x1, P.inner.y1, P.inner.x2, P.inner.y2, P.inner.z, true, {accessible = 0}) end""")(P)
    P.work()
    act()
    days(100)
    lua.eval("function(B) local d = B.deep_depot_data(); d.clear_since = d.clear_since + 200 * 1200; B.site_put(B.DEEP_DEPOT_KEY, d) end")(B)
    assert not sec().get("waiting") and not act()["ok"]
    days(337)
    lua.eval("function(P) table.insert(P.old.jobs, {job_type = df.job_type.DestroyBuilding}) end")(P)
    s = sec()
    assert s["waiting"] and "being taken down" in s["why"], s


@test("Codex: a pond by the channel, water come to the passage, a suspended link, two depots outside, a wagon that came once")
def _():
    lua, B, W, P = world()
    assert act()["ok"]
    chan = [(t.x, t.y) for t in B.deep_depot_data().tiles.values() if t.r == "h"]
    lua, B, W, P = world()
    dx, dy = chan[-1][0] - chan[0][0], chan[-1][1] - chan[0][1]
    pond = chan[-1][0] + (dx > 0) - (dx < 0), chan[-1][1] + (dy > 0) - (dy < 0)
    W.set(pond[0], pond[1], 80, lua.table_from({"liquid": True}))
    assert act()["ok"]
    for t in B.deep_depot_data().tiles.values():
        assert t.r != "h" or max(abs(t.x - pond[0]), abs(t.y - pond[1])) > 1, "the pond would run down the road"
    # the link's job suspended: resumed
    until("link")
    d = B.deep_depot_data()
    lua.eval("function(b) table.insert(b.jobs, {job_type = df.job_type.LinkBuildingToTrigger, flags = {suspend = true}}) end")(P.env.look_at(d.lever).b)
    assert not sec().get("waiting") and act()["resumed"] and sec()["waiting"]
    lua.eval("function(b) b.jobs = {} end")(P.env.look_at(d.lever).b)
    # water beside the passage since it was planned: not dug again, given up, the fort closed off
    until("passage")
    assert act()["ok"]
    t = back(B.deep_depot_data().passage)[2]
    W.set(t["x"], t["y"], t["z"], lua.table_from({"designated": False}))
    W.set(t["x"], t["y"], t["z"] - 1, lua.table_from({"liquid": True}))
    r = act()
    assert not r["ok"] and "given up" in r["error"] and not W.get(t["x"], t["y"], t["z"]).designated, r
    assert sec()["step"] == "lower" and act()["ok"] and sec()["step"] == "none" and P.breach()[0] is False
    # a wagon came once, the road is blocked since: no proof; two depots outside: neither goes
    P.inner.times_wagon_completed_dropoff = 2
    keep = B.wagon_building
    lua.eval("""function(B, d) local was = B.wagon_building
      B.wagon_building = function(x, y, z) if x == d.start.x and y == d.start.y then return {occ = 'Impassable', kind = 'Statue'} end
        return was(x, y, z) end end""")(B, d)
    B.DEEP_CHECK = lua.table()
    said = P.env.proven(B.deep_depot_data(), True)
    B.wagon_building = keep
    assert said[0] is False, said
    B.DEEP_CHECK = lua.table()
    assert P.env.proven(B.deep_depot_data(), True)[:2] == (True, "a wagon unloaded there")
    assert len(P.env.old_depots(B.deep_depot_data())) == 1
    P.add("TradeDepot", 20, 20, 24, 24, 80, True)
    assert len(P.env.old_depots(B.deep_depot_data())) == 0


@test("no rock for a passage from any hall: no road is dug at all; the search says so")
def _():
    lua, B, W, P = world()
    # the stair's column stands in a cavern-wet ring: water beside it on every level it could be joined on
    lua.eval("""function(W) for z = 76, 79 do for x = 57, 63 do for y = 57, 63 do
        if x == 57 or x == 63 or y == 57 or y == 63 then W.set(x, y, z, {aquifer = true}) end end end end end""")(W)
    r = act()
    assert not r["ok"] and r["no_road"] and "passage" in r["error"], r
    assert not any(t.designated for t in W.tiles.values())
    s = sec()
    assert s["step"] == "none" and s["waiting"] and "passage" in s["why"], s


@test("the passage never touches the road before the gate (no way round it), and ends beside the fort's inside")
def _():
    lua, B, W, P = world()
    until("scan")
    d = back(B.deep_depot_data())
    hall = d["hall"]
    road = {(t["x"], t["y"], t["z"]) for t in d["tiles"]
            if not (hall["x1"] <= t["x"] <= hall["x2"] and hall["y1"] <= t["y"] <= hall["y2"] and t["z"] == hall["z"])}
    for p in d["passage"]:
        assert not any((p["x"] + dx, p["y"] + dy, p["z"]) in road for dx in (-1, 0, 1) for dy in (-1, 0, 1)), p
    q = d["passage"][-1]
    assert abs(q["x"] - 60) + abs(q["y"] - 60) == 1, q
    boxes = [dict(b) for b in B.level_areas().values()]
    assert all(any(b["z"] == p["z"] and b["x1"] <= p["x"] <= b["x2"] and b["y1"] <= p["y"] <= b["y2"] for b in boxes)
               for p in d["passage"]), "the other digs keep out of it"


@test("traps behind the depot's gate go in the passage, never on the wagons' road or in the hall")
def _():
    lua, B, W, P = world()
    until("lower")
    act()
    d = back(B.deep_depot_data())
    e = next(e for e in P.G.GATES.entrances.values() if e.deep_road)
    P.G.cache, P.G.edge_cache = lua.table(), lua.table()
    ks = list(P.G.trap_tiles(e, 3, P.G.fort_starts(lua.table_from([c.pos for c in P.citizens.values()]))).values())
    got = {(k % 4096, (k // 4096) % 4096, k // (4096 * 4096)) for k in ks}
    assert got and got <= {(p["x"], p["y"], p["z"]) for p in d["passage"]}, (got, d["passage"])


@test("its bridge gone: the passage's door is the entrance's gate at the next scan; the bridge is built again")
def _():
    lua, B, W, P = world()
    until("lower")
    act()
    d = B.deep_depot_data()
    P.work()
    assert P.breach()[0] is True and not P.env.look_at(d.door).b.door_flags.forbidden, "open for all in peace"
    lua.eval("function(b) dfhack.buildings.deconstruct(b) end")(P.env.look_at(d.gate).b)
    P.env.guard()
    assert P.breach()[0] is False and P.G.GATES.scanned is False, "the door is locked before anything else"
    P.G.scan(1)
    e = next(e for e in P.G.GATES.entrances.values() if e.deep_road)
    assert e.sealed and [g.kind for g in e.equipment.values()] == ["door"], back(e.equipment)
    assert sec()["step"] == "bridge"
    assert until("move", walk=True) == ["bridge", "link", "scan", "lower"]
    P.env.guard()
    assert P.breach()[0] is True, "its gate works again: the door is open"


@test("goblins at the depot's road: the gates' own watcher raises its bridge with the merchants in, and says so")
def _():
    lua, B, W, P = world()
    until("lower")
    act()
    d = B.deep_depot_data()
    lua.eval("function(P, d) table.insert(P.units, {pos = d.depot, flags1 = {merchant = true}, civ_id = 7}) end")(P, d)
    P.dangers = lua.table_from([lua.table_from({"id": 1, "invader": True, "pos": d.start})])
    r = back(P.G.close_threatened_gates(False))
    assert P.env.look_at(d.gate).raised, r
    assert P.breach() == (False, False)
    s = sec()
    assert s["gate_up"] and s["merchants_in"] == 1, s
    p, n = run(dict(s, waiting=True))
    assert p == [] and any("wait out the danger" in x for x in n), n
    # our own step never lowers what the gates hold shut
    assert s["step"] != "lower", s


@test("a caravan's wagon on the gate holds its raise a look; with an enemy near the gate goes up")
def _():
    lua, B, W, P = world()
    until("lower")
    act()
    d = B.deep_depot_data()
    b = P.env.look_at(d.gate).b
    lua.eval("""function(P, b) table.insert(P.units, {pos = {x = b.x1, y = b.y1, z = b.z}, flags1 = {merchant = true}, civ_id = 7}) end""")(P, b)
    assert P.G.bridge_hold(b, True) == (True, "merchants on it")
    P.units[1].pos.x = b.x1 - 1
    assert P.G.bridge_hold(b, True) == (True, "merchants on it"), "one about to step on it"
    lua.eval("""function(P, b) P.units[2] = {pos = {x = b.x1 + 40, y = b.y1, z = b.z + 1}, flags1 = {}, bad = true, civ_id = 9} end""")(P, b)
    assert P.G.bridge_hold(b, True) is False, "an enemy 40 tiles off: no caravan holds the gate"
    lua.eval("""function(P, b) table.insert(P.units, {pos = {x = b.x1 + 5, y = b.y1, z = b.z}, flags1 = {}, bad = true, civ_id = 9}) end""")(P, b)
    assert P.G.bridge_hold(b, True) is False


@test("two depots while the new one is proven: the goods go to the one the merchants are at")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = module_src("ai-trade.lua")
    i = src.index("local function depot()")
    j = src.index("-- Caravans coming or at the depot")
    got = lua.execute("""
      dfhack = {units = {isDead = function() return false end}}
      local function dep(id, x, stage) return {id = id, x1 = x, x2 = x + 4, y1 = 0, y2 = 4, z = 1,
        getBuildStage = function() return stage end, getMaxBuildStage = function() return 1 end} end
      df = {global = {world = {units = {active = {}}, buildings = {other = {TRADE_DEPOT = {dep(1, 0, 1), dep(2, 20, 1)}}}}}}
    """ + src[i:j] + """
      local a = depot().id
      df.global.world.units.active[1] = {flags1 = {merchant = true}, pos = {x = 21, y = 1, z = 1}}
      return a, depot().id""")
    assert got == (1, 2), got


# --- the brain -----------------------------------------------------------------------------

@test("who gets one: the plain fort and four of the six presets; not the merchant city nor the hermit; the charter and the switch overrule")
def _():
    from design_rules import PRESET_SLIDERS
    cfg = dict(PLANNER_CONFIG)
    got = {k: PD.wanted(t, Memory(), cfg)[0] for k, t in PRESET_SLIDERS.items()}
    assert got == {"War-hold": True, "Monastery": True, "Merchant city": False, "Hermit hold": False, "Deep mine": True,
                   "Garden fort": True}, got
    assert PD.wanted({}, Memory(), cfg)[0] is True
    m = Memory()
    m.culture = {"charter": {"danger": "holds"}}
    assert PD.wanted(PRESET_SLIDERS["Merchant city"], m, cfg)[0] is True
    assert PD.wanted(PRESET_SLIDERS["Merchant city"], Memory(), dict(cfg, depot_where="inside"))[0] is True
    assert PD.wanted({}, Memory(), dict(cfg, depot_where="outside"))[0] is False


@test("the rule: a step in quiet times, none in a small fort, an alarm or while it waits")
def _():
    p, _n = run({"step": "plan"})
    assert [(x.rule, x.action) for x in p] == [("inner_depot", {"type": "inner_depot"})], (p, _n)
    assert run({"step": "plan"}, citizens=12)[0] == []
    assert run({"step": "plan"}, civ_alert=True)[0] == []
    assert run({"step": "plan"}, traits={"trade": 120, "outsiders": 100})[0] == []
    p, n = run({"step": "dig", "waiting": True, "why": "90 tile(s) to dig", "inside": True})
    assert p == [] and "90 tile" in n[0]
    # begun, it is finished whatever the sliders say since
    assert run({"step": "door", "inside": True}, traits={"trade": 120, "outsiders": 100})[0]


@test("mechanisms first: the lever and its link want three")
def _():
    p, _n = run({"step": "lever", "inside": True}, entrances={"free_mechanisms": 1, "entrances": []})
    assert [x.action for x in p] == [{"type": "work_order", "recipe": "mechanisms", "amount": 2}], p


@test("the second way to the surface waits for the wagon road, not for ever, and never where dwarves were cut off")
def _():
    sw = Proposal("second_way", {"type": "dig_way_in", "second": True}, "x", 9)
    d = {"step": "dig", "waiting": True, "inside": True}
    m = Memory()
    assert run(d, fn=PD.one_hole, mem=m, props=[sw])[0] == []
    m.ext["depot"]["since"] = 101_000_000 - 85 * 1200
    assert run(d, fn=PD.one_hole, mem=m, props=[sw])[0] == [sw]
    m.ext["depot"]["since"] = 101_000_000 + 20 * 1200       # an older save loaded
    assert run(d, fn=PD.one_hole, mem=m, props=[sw])[0] == []
    m = Memory()
    m.second_way = {"stranded_ever": 5}
    assert run(d, fn=PD.one_hole, mem=m, props=[sw])[0] == [sw]
    assert run({"step": "done", "waiting": True, "inside": True, "joined": 3}, fn=PD.one_hole, props=[sw])[0] == [sw]


@test("w1-clash: the second way's wait goes on counting past a report whose depot section was not read")
def _():
    sw = Proposal("second_way", {"type": "dig_way_in", "second": True}, "x", 9)
    d, m = {"step": "dig", "waiting": True, "inside": True}, Memory()
    run(d, fn=PD.one_hole, mem=m, props=[sw])
    m.ext["depot"]["since"] = 101_000_000 - 85 * 1200
    run({"error": "x"}, fn=PD.one_hole, mem=m, props=[sw])
    assert run(d, fn=PD.one_hole, mem=m, props=[sw])[0] == [sw]


@test("w1-clash: the gate's walled lane and wings keep off the mouth of the wagons' road; the road off the lane's ground")
def _():
    lua, B, W, P = world()
    until("lower")
    mouth = {(t.x, t.y) for t in B.deep_depot_mouth().values()}
    road = {(r.x1, r.y1) for r in P.G.wing_keepouts(80).values() if r.kind == "road"}
    assert mouth and road == mouth, (road, mouth)
    start = (B.deep_depot_data().start.x, B.deep_depot_data().start.y)
    # the same fort with a gatehouse whose lane is still to come runs that way: the road goes elsewhere
    lua, B, W, P = world()
    vx, vy = start[0] - 60, start[1] - 60
    d = (1 if vx > 0 else -1, 0) if abs(vx) >= abs(vy) else (0, 1 if vy > 0 else -1)
    lane = lua.eval("""function(P, dx, dy)
      local e = P.G.GATES.entrances[1]
      e.gatehouse = 'standing'
      local function at(u, v) return 60 + dx * u + math.abs(dy) * v, 60 + dy * u + math.abs(dx) * v end
      P.mods['ai-feat-siege'] = {LANE_MAX = 6, line_of = function() return {len = 4, z = 80, at = at} end}
    end""")
    lane(P, *d)
    r = act()
    P.mods["ai-feat-siege"] = None
    assert r["ok"], r
    front = {(60 + d[0] * u + abs(d[1]) * v, 60 + d[1] * u + abs(d[0]) * v) for u in range(14) for v in (-1, 0, 1)}
    assert not front & {(t.x, t.y) for t in B.deep_depot_mouth().values()}, (start, r)


@test("w1-clash: a door that can't be placed again unmaps the entrances once, not at every look (no gate could be armed)")
def _():
    lua, B, W, P = world()
    until("scan")
    d = B.deep_depot_data()
    place = P.G.place_piece
    P.G.place_piece = lua.eval("function() return false, 'no' end")
    lua.eval("function(b) dfhack.buildings.deconstruct(b) end")(P.env.look_at(d.door).b)
    P.env.look_at(d.gate).b.gate_flags.raised = False
    P.stuck = True
    P.env.guard()
    assert P.G.GATES.scanned is False
    P.G.scan(1)
    P.env.guard()
    P.G.place_piece = place
    assert P.G.GATES.scanned is True


@test("w1-clash: the caravan gone from the inside depot: its call and the fort's goods there are still seen to")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = module_src("ai-trade.lua")
    i = src.index("local function depot()")
    j = src.index("-- Caravans coming or at the depot")
    got = lua.execute("""
      dfhack = {units = {isDead = function() return false end}}
      local function dep(id, x) return {id = id, x1 = x, x2 = x + 4, y1 = 0, y2 = 4, z = 1, contained_items = {{use_mode = 2}},
        trade_flags = {trader_requested = false, anyone_can_trade = false},
        getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end} end
      local old, new = dep(1, 0), dep(2, 20)
      df = {building_item_role_type = {TEMP = 0, PERM = 2},
            global = {world = {units = {active = {}}, buildings = {other = {TRADE_DEPOT = {old, new}}}}}}
    """ + src[i:j] + """
      new.trade_flags.trader_requested = true
      local a = depot().id
      new.trade_flags.trader_requested = false
      new.contained_items[2] = {use_mode = 0}
      local b = depot().id
      new.contained_items[2] = nil
      return a, b, depot().id""")
    assert got == (2, 2, 1), got


@test("5 Dec, all six forts: no underground depot was ever asked for; today's rule asks for one in each at its last report")
def _():
    f = json.loads((ROOT / "tests/fixtures/f109/depot-dec5.json").read_text(encoding="utf-8"))
    assert len(f) == 6 and all(x["deep_depot"] is None and x["depot"] is True for x in f.values())
    want = {k: PD.wanted(x["traits"], Memory(), dict(PLANNER_CONFIG))[0] for k, x in f.items()}
    assert all(want.values()) and all(x["citizens"] >= PLANNER_CONFIG["depot_min_citizens"] for x in f.values()), want


if __name__ == "__main__":
    sys.exit(finish())
