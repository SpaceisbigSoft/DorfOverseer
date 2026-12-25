"""(0.111 crafts, 9.5) The stone line: its course on drawn maps, its steps on a made-up fort, the brain's rule.

    python tests/test_111_crafts_cartline.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_cartline as C  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402
from lupa.lua53 import LuaRuntime  # noqa: E402

features.load()
FIX = json.loads((ROOT / "tests/fixtures/f111/crafts-game1.json").read_text(encoding="utf-8"))

# A side view, west to east, the highest level first: '#' rock, '.' stone floor, '~' water behind the wall.
# Every row stands for a band of rock three tiles deep on either side.
HILL = ["###############..",
        "#################",
        "#################",
        "#################",
        "...##############"]

WORLD = r"""
local plan_src, feat_src, rows = ...
local W = {t = {}, site = {}, tick = 1200, marks = {}, calls = {}, bld = {}, boulders = {}, group2 = {}}
local top = #rows
for i, row in ipairs(rows) do
  local z = top - i + 1
  for x = 1, #row do for y = -8, 8 do
    local ch = (y == 0 or row:sub(x, x) == '.' and math.abs(y) <= 1) and row:sub(x, x) or '#'
    W.t[x .. ',' .. y .. ',' .. z] = {shape = ch == '.' and 'FLOOR' or 'WALL', material = 'STONE', liquid = ch == '~'}
  end end
end
W.top = top
local env = setmetatable({}, {__index = _G})
local function vec(t)
  t = t or {}
  return setmetatable(t, {__index = {insert = function(self, _, v) rawset(self, #self, type(v) == 'table' and W.made(v) or v) end,
    resize = function(self) for k in pairs(self) do self[k] = nil end end},
    __len = function(s) local n = 0 while rawget(s, n) ~= nil do n = n + 1 end return n end})
end
env.ipairs = function(t)
  local mt = getmetatable(t)
  if mt and mt.__len then return function(s, i) i = i + 1 if rawget(s, i) ~= nil then return i, rawget(s, i) end end, t, -1 end
  return ipairs(t)
end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.require = function() return {import_settings = function(name, o) W.settings = {name, o.route_id, o.stop_id} end} end
W.hauling = {routes = vec(), next_id = 5}
W.vehicles = {}
env.df = {workshop_type = {[1] = 'Masons'}, item_type = {[3] = 'TOOL'},
  item = {find = function(id) return {flags = {}, getType = function() return 3 end} end},
  global = {plotinfo = {hauling = W.hauling}, world = {vehicles = {active = W.vehicles}, items = {other = {BOULDER = W.boulders}},
    buildings = {other = {STOCKPILE = {}, WORKSHOP_ANY = {{type = 1, z = top, getBuildStage = function() return 3 end, getMaxBuildStage = function() return 3 end}}}}}}}
-- a new route, stop or condition: what DFHack makes of {new = type, ...}
function W.made(v)
  for _, k in ipairs({'stops', 'vehicle_ids', 'vehicle_stops', 'conditions', 'stockpiles'}) do v[k] = v[k] or vec() end
  return v
end
env.dfhack = {buildings = {findAtTile = function(p) return W.bld[p.x .. ',' .. p.y .. ',' .. p.z] end}}
local B = {citizen_groups = function() return {[1] = true} end, walk_group = function(x, y, z) return W.group2[z] and 2 or 1 end,
  load_projects = function() return {} end, open_projects = function() return W.projects or {} end, add_work_boxes = function() end,
  inside_any = function(list, x, y, z) for _, a in ipairs(list) do if a.z == z and x >= a.x1 and x <= a.x2 and y >= a.y1 and y <= a.y2 then return true end end return false end,
  tile_info = function(x, y, z) return W.t[x .. ',' .. y .. ',' .. z] end, tile_taken = function() return false end,
  qf_try = function(mode, cells, z, x, y, dry)
    if dry then return true end
    table.insert(W.calls, mode .. ' ' .. cells[1].text)
    local t, s = W.t[x .. ',' .. y .. ',' .. z], cells[1].text
    if mode == 'dig' then W.marks[x .. ',' .. y .. ',' .. z] = s
    elseif mode == 'build' then W.bld[x .. ',' .. y .. ',' .. z] = {getBuildStage = function() return W.built and 3 or 0 end, getMaxBuildStage = function() return 3 end}
    elseif mode == 'place' then table.insert(env.df.global.world.buildings.other.STOCKPILE, W.pile(z, x, y)) end
    return true end}
function W.pile(z, x, y) return {id = 77, z = z, centerx = x, centery = y, settings = {flags = {stone = true}}, linked_stops = vec()} end
-- the miners do what is marked: a ramp opens the tile over it
function W.work()
  for k, s in pairs(W.marks) do
    local t = W.t[k]
    if s == 'r' then
      t.shape = 'RAMP'
      local x, y, z = k:match('^(-?%d+),(-?%d+),(-?%d+)$')
      W.t[x .. ',' .. y .. ',' .. math.tointeger(tonumber(z) + 1)].shape = 'RAMP_TOP'
    elseif s == 'd' then t.shape = 'FLOOR' else t.track = true end
  end
  W.marks = {}
end
local U = {now_tick = function() return W.tick end, site_get = function(k, d) return W.site[k] or d end,
  site_put = function(k, v) W.site[k] = v return true end}
env.reqscript = function(n) return ({['ai-util'] = U, ['ai-builder'] = B, ['ai-cartline-plan'] = W.plan,
  ['ai-food-store'] = {inside_rect = function(box, w, h) return {x = box.x1 + 5, y = box.y1, z = box.z, w = w, h = h} end}})[n] end
local function load_(src, name) local e = setmetatable({}, {__index = env}); assert(load(src, name, 't', e))(); return e end
W.plan = load_(plan_src, 'plan')
W.feat = load_(feat_src, 'feat')
W.feat.RISE_MIN = 3
W.env = env
return W
"""


def world(rows=HILL, stones=40):
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / f).read_text(encoding="utf-8") for f in ("ai-cartline-plan.lua", "ai-feat-cartline.lua")]
    w = lua.execute(WORLD, *src, lua.table_from(rows))
    for i in range(1, stones + 1):
        w.boulders[i] = lua.eval("{flags = {}, pos = {x = 2, y = 0, z = 1}}")
    return lua, w


def step(lua, w, code="{}"):
    return w.feat.FEATURE.actions.cart_step(lua.eval(code))


def course(rows, x=3):
    lua, w = world(rows)
    return w.plan.course(w.feat.real_map(), lua.table_from({"x": x, "y": 0, "z": 1}), w.top, w.plan.DIRS[1])


@test("course: a ramp a level in a straight row, a short tunnel, and the first floor of the level above")
def _():
    c = course(HILL)
    got = [(t.x, t.z, t.what) for t in c.tiles.values()]
    assert got == [(3, 1, "floor"), (4, 1, "ramp"), (5, 2, "ramp"), (6, 3, "ramp"), (7, 4, "ramp")] \
        + [(x, 5, "run") for x in range(8, 16)] + [(16, 5, "land")], got


@test("course: never through or beside water, into a room on the way, off the map, or up a level that isn't there")
def _():
    for bad in (["###############..", "#################", "####~############", "#################", "...##############"],
                ["###############..", "#################", "#####.###########", "#################", "...##############"],
                ["#################"] + HILL[1:]):
        c, why = course(bad)
        assert c is None and why, bad
    lua, w = world(HILL[-1:])
    assert w.plan.course(w.feat.real_map(), lua.table_from({"x": 3, "y": 0, "z": 1}), 1, w.plan.DIRS[1])[0] is None
    lua, w = world()
    w.projects = lua.eval("{{area = {x1 = 6, y1 = -1, x2 = 6, y2 = 1, z = 3}}}")          # a project's own dig there
    assert w.plan.course(w.feat.real_map(), lua.table_from({"x": 3, "y": 0, "z": 1}), 5, w.plan.DIRS[1])[0] is None


@test("line: dug, carved, a stop that tips the stone, the route up when half full and back when empty, then the cart")
def _():
    lua, w = world()
    dry = step(lua, w, "{dry_run = true}")
    assert dry.ok and len(w.calls) == 0 and not list(w.site.keys()), dict(dry)
    r = step(lua, w)
    assert r.stage == "dig" and sorted(w.marks.values()) == ["d"] * 8 + ["r"] * 4, dict(r)
    w.work()
    r = step(lua, w)
    assert r.stage == "track" and sorted(set(w.marks.values())) == ["trackE", "trackEW", "trackW"], sorted(w.marks.values())
    w.work()
    r = step(lua, w)
    assert r.stage == "stop" and list(w.calls.values())[-1].startswith("build CSd"), list(w.calls.values())[-1]
    assert step(lua, w).rejected, "the stop is not built yet"
    w.built = True
    assert step(lua, w).stage == "pile"                      # no stone pile below: a small one
    r = step(lua, w)
    route = w.hauling.routes[0]
    up, back = route.stops[0].conditions[0], route.stops[1].conditions[0]
    assert r.stage == "route" and route.id == 5 and w.hauling.next_id == 6
    assert route.stops[0].stockpiles[0].building_id == 77
    assert (up.direction, up.mode, up.load_percent, up.flags.at_most) == (2, 2, 50, False)
    assert (back.direction, back.mode, back.load_percent, back.flags.at_most) == (3, 2, 0, True)
    assert list(w.settings.values()) == ["library/cat_stone", 5, 1]
    assert step(lua, w).error == "no free minecart"
    lua.execute("local w = ... ; w.vehicles[1] = {id = 9, item_id = 4, route_id = -1}", w)
    assert step(lua, w).stage == "runs" and route.vehicle_ids[0] == 9 and w.vehicles[1].route_id == 5
    assert step(lua, w).rejected
    assert w.feat.report().carts == 1
    assert w.feat.FEATURE.actions.cart_stop(lua.eval("{}")).ok and w.vehicles[1].route_id == -1


@test("line: a tile the miners left is marked again, and no other")
def _():
    lua, w = world()
    step(lua, w)
    w.work()
    w.t["6,0,3"].shape = "WALL"
    r = step(lua, w)
    assert r.stage == "dig" and r.left == 1 and dict(w.marks) == {"6,0,3": "r"}, dict(w.marks)


@test("line: no level with stone enough, or none the dwarves reach: nothing is dug")
def _():
    lua, w = world(stones=5)
    assert step(lua, w).rejected and len(w.calls) == 0
    lua, w = world()
    w.group2[1] = True
    assert step(lua, w).rejected and len(w.calls) == 0 and w.feat.report().stones is None


def rep(w, **kw):
    s = copy.deepcopy(FIX)
    s.update(orders=[], civ_alert=False, cart_watch=w)
    s["buildings"]["workshops"] = {"Carpenters": 1}
    s.update(kw)
    return s


def ask(s, m=None, **kw):
    if m is None:
        m = Memory()
        m.ext = {"cartline": {}}
    p = []
    C.rule(s, NS(memory=m, cfg={**PLANNER_CONFIG, "cartline_on": True, **kw}, citizens=99, traits={}, rules={}, now=0), p, [])
    return [x.action for x in p]


@test("brain: off as shipped; begun with stone below, calm and a free hand; the cart is ordered when the line is laid; a rest after failures")
def _():
    s = rep({"stones": 60, "below": 12})
    assert PLANNER_CONFIG["cartline_on"] is False and ask(s, cartline_on=False) == []
    assert ask(s) == [{"type": "cart_step"}]
    assert ask(rep({})) == [] and ask(rep({"stones": 60}, civ_alert=True)) == []
    assert ask(rep({"stones": 60}, dwarves=dict(s["dwarves"], idle_free=0))) == []
    assert ask(rep({"stage": "route", "carts": 0, "carts_free": 0})) == [{"type": "work_order", "recipe": "wooden_minecart", "amount": 1}]
    assert ask(rep({"stage": "route", "carts": 0, "carts_free": 1})) == [{"type": "cart_step"}]
    assert ask(rep({"stage": "runs", "carts": 1})) == []
    m, now = Memory(), planner.abs_tick(s)
    m.ext = {"cartline": {}}
    for i in range(4):
        C.record({"type": "cart_step"}, {"ok": False}, m, now)
    s["date"]["tick"] += 20 * 1200
    assert ask(s, m) == []
    m.ext["cartline"]["fails"] = 1
    assert ask(s, m) == [{"type": "cart_step"}]


finish()
