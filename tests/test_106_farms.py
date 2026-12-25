"""(0.106 farms) One crop a plot a season, kitchen bans that do something, brews first
while drink is thin, and hands emptied when a burrow cuts a dwarf off from the pile.

    python tests/test_106_farms.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import planner_farms as PF  # noqa: E402
import planner_farms_supply as F  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

FIX = json.loads((ROOT / "tests/fixtures/f106/farms.json").read_text(encoding="utf-8"))
DAY = 1200

WORLD = r"""
local H, farms_src, feat_src, donow = ...
local strict = H.strict
local W = {seeds = {}, site = {}, ground = {}, removed = 0, assigned = {}, danger = {}, spots = 0, halted = false}
local env = setmetatable({}, {__index = _G})
W.env = env
env._G = env
local ALL = {'SPRING', 'SUMMER', 'AUTUMN', 'WINTER'}
local function raw(id, brews, seasons)
  local f = setmetatable({SEED = true}, {__index = function() return false end})
  for _, s in ipairs(seasons or ALL) do f[s] = true end
  local mats = {}
  if brews then mats[1] = {id = 'STRUCTURAL', reaction_product = {id = {'DRINK_MAT'}}} end
  return {id = id, name = id:lower(), flags = f, material = mats}
end
W.raws = {[1] = raw('BERRY', true), [2] = raw('LEEK'), [3] = raw('CABBAGE'), [4] = raw('RADISH', true)}
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {plant_raw = {find = function(i) return W.raws[i] end},
  building_type = {FarmPlot = 7, Workshop = 8}, workshop_type = {Still = 3},
  item_type = {[1] = 'SEEDS', [2] = 'PLANT'},
  job_type = {[1] = 'PlantSeeds', [2] = 'StoreItemInBin', [3] = 'CustomReaction', [4] = 'Dig', [5] = 'StoreItemInBarrel'},
  burrow = {find = function(i) return {id = i, name = 'AI recreation'} end},
  global = {cur_year = 251, cur_year_tick = 10, plotinfo = {alerts = {civ_alert_idx = 0}}, world = {buildings = {all = {}},
            items = {other = {SEEDS = {}, PLANT = {}, PLANT_GROWTH = {}, BARREL = {}, TOOL = {}}}}}}
env.dfhack = {isMapLoaded = function() return true end,
  timeout = function(n, u, f) W.timer = f; return 1 end, timeout_active = function() end,
  units = {}, maps = {},
  items = {getHolderUnit = function(it) return W.holder[it.id] end,
           getPosition = function(it) return it.pos.x, it.pos.y, it.pos.z end,
           moveToGround = function(it, p) W.holder[it.id] = nil; table.insert(W.ground, {id = it.id, x = p.x}); return true end},
  job = {removeJob = function(j) W.removed = W.removed + 1; for _, u in ipairs(W.units) do
           if u.job.current_job == j then u.job.current_job = nil end end end,
         getWorker = function(j) return nil end},
  maps = {getTileFlags = function(p) return {outside = W.sky[p.x .. ',' .. p.y .. ',' .. p.z] == true} end},
  burrows = {isAssignedTile = function(b, p) return W.assigned[p.x .. ',' .. p.y .. ',' .. p.z] == true end,
             setAssignedTile = function(b, p, on) W.assigned[p.x .. ',' .. p.y .. ',' .. p.z] = on or nil end}}
W.holder, W.units, W.sky = {}, {}, {}
local U = {now_tick = function() return df_now() end, site_put = function(k, v) W.site[k] = v; return true end,
  site_get = function(k, d) return W.site[k] or d end,
  units_active = function() if W.unread then error('no units') end return {} end,
  citizens = function() return W.units end, name_of = function(u) return 'dwarf ' .. u.id end,
  danger_spots = function() return W.danger end,
  near_danger = function(sp, x, y, z, t) for _, d in ipairs(sp) do
     if math.abs(d.x - x) + math.abs(d.y - y) <= t then return true end end return false end}
function df_now() return env.df.global.cur_year * 403200 + env.df.global.cur_year_tick end
env.reqscript = function(n)
  if n == 'ai-util' then return U end
  if n == 'ai-feat-farms' then return env.feat end
  if n == 'ai-feat-donow' then return donow end
  if n == 'ai-builder' then return env end
  if n == 'ai-status' then return {is_halted = function() return W.halted end} end
  if n == 'ai-mood-help' then return {shelter_burrow = function() return {id = 1} end} end
  error('no ' .. n)
end
env.site_get = function(k) return W.site[k] or {} end
env.site_put = U.site_put
env.ez = function(z) return z end
env.item_held = function() return false end
local fenv = setmetatable({}, {__index = env}); fenv._G = fenv
assert(load(feat_src, 'feat', 't', fenv))()
env.feat = fenv
W.feat = fenv
assert(load(farms_src, 'farms', 't', env))()
env.plot_place = function() return {under = false} end

local function item(k, n) return {flags = {rotten = false}, getMaterialIndex = function() return k end,
                                   getStackSize = function() return n end, getType = function() return 1 end} end
function W.set_seeds()
  local l = {}
  for k = 1, 4 do if (W.seeds[k] or 0) > 0 then table.insert(l, item(k, W.seeds[k])) end end
  env.df.global.world.items.other.SEEDS = l
end
function W.plot(id)
  local b = strict('building_farmplotst', {id = id, centerx = 5, centery = 5, z = 10, x1 = 4, x2 = 6, y1 = 4, y2 = 6,
      plant_id = {[0] = -1, -1, -1, -1}, jobs = {}, contained_items = {}, flags = {exists = true}})
  rawset(b, 'getType', function() return 7 end)
  table.insert(env.df.global.world.buildings.all, b)
  return b
end
-- one season of a plot: sowing takes every seed of its crop, the harvest 25
-- days later brings them back; the crops are set again each day
function W.season(b, days, settle, params)
  W.site['ai-overseer/farm_crops'] = {settle = settle}
  local hist, sown_at, crop = {}, nil, nil
  for d = 1, days do
    env.df.global.cur_year_tick = d * 1200 - 600
    W.set_seeds()
    env.set_farm_crops(params or {}, false)
    local now = b.plant_id[0]
    if hist[#hist] ~= now then table.insert(hist, now) end
    if sown_at and d - sown_at >= 25 then W.seeds[crop] = 9; b.contained_items = {}; sown_at = nil end
    if not sown_at and (W.seeds[now] or 0) > 0 then
      crop, sown_at = now, d
      W.seeds[now] = 0
      b.contained_items = {{item = item(now, 9)}}
    elseif sown_at and now ~= crop and (W.seeds[now] or 0) > 0 then
      W.seeds[crop], crop, sown_at = 9, now, d       -- the new crop sown over; the old one's harvest comes in
      W.seeds[now] = 0
      b.contained_items = {{item = item(now, 9)}}
    end
  end
  return hist
end

-- a dwarf whose store job DF makes anew each tick, or a hauler with one job who walks
function W.dwarf(id, item_id, kind)
  local u = strict('unit', {id = id, pos = {x = 10, y = 10, z = 5}, job = {}, burrows = {1}})
  local it = {id = item_id}
  W.holder[item_id] = u
  W.jobs = W.jobs or 100
  local function mk()
    W.jobs = W.jobs + 1
    return strict('job', {id = W.jobs, job_type = 2, items = {{item = it}}})
  end
  u.job.current_job = mk()
  table.insert(W.units, u)
  W.step = W.step or {}
  table.insert(W.step, function()
    if kind == 'walks' then u.pos.x = u.pos.x + 3
    elseif kind == 'waits' then return
    elseif W.holder[item_id] == u then u.job.current_job = mk(); W.cancels = (W.cancels or 0) + 50 end
  end)
  return u
end
function W.look(n)
  local last
  for _ = 1, n do
    env.df.global.cur_year_tick = env.df.global.cur_year_tick + 50
    for _, f in ipairs(W.step or {}) do f() end
    last = W.feat.look_hands(false)
  end
  return last
end
function W.still(jobs)
  local b = strict('building_workshopst', {id = 14, x1 = 119, x2 = 121, y1 = 143, y2 = 145, centerx = 120, centery = 144,
      z = 169, type = 3, jobs = {}})
  rawset(b, 'getType', function() return 8 end)
  rawset(b, 'getBuildStage', function() return 3 end)
  rawset(b, 'getMaxBuildStage', function() return 3 end)
  for i = 1, jobs do table.insert(b.jobs, strict('job', {id = i, job_type = 3, reaction_name = 'BREW_DRINK_FROM_PLANT', flags = {}})) end
  table.insert(env.df.global.world.buildings.all, b)
  env.df.global.world.items.other.PLANT = {{flags = {forbid = false}, pos = {x = 113, y = 143, z = 169}},
                                           {flags = {forbid = false}, pos = {x = 160, y = 143, z = 169}}}
  return b
end
return W
"""


def world():
    from strict_fakes import install
    from lua_modules_util import donow
    lua = LuaRuntime(unpack_returned_tuples=True)
    H = lua.table()
    install(lua, H)
    src = [(ROOT / "lua" / f).read_text(encoding="utf-8") for f in ("ai-builder-farms.lua", "ai-builder-farms-crops.lua", "ai-feat-farms.lua")]
    src[:2] = ["\n".join(src[:2])]     # (0.112) the crops in a file of their own
    return lua, lua.execute(WORLD, H, *src, donow(lua))


def seq(t):
    return [t[i] for i in range(1, len(t) + 1)]


def flips(h):
    return sum(1 for i in range(2, len(h)) if h[i] == h[i - 2])


if LuaRuntime is not None:
    @test("crops: a plot keeps the season's crop while it is sown; the old rule went to and fro all season (C plot 6: 48 changes)")
    def _():
        got = {}
        for settle in (False, True):
            _lua, W = world()
            b = W.plot(6)
            for k in (1, 2, 3):
                W.seeds[k] = 9
            got[settle] = seq(W.season(b, 84, settle))
        assert flips(got[False]) >= 5, got[False]               # the bug, still there with the switch off
        assert len(got[True]) == 1, got[True]

    @test("crops: a bare plot with no seed left moves on once, never back; drink short swaps once")
    def _():
        _lua, W = world()
        b = W.plot(6)
        W.seeds[2], W.seeds[3] = 9, 5
        W.set_seeds()
        W.env.set_farm_crops(_lua.table(), False)
        first = b.plant_id[0]
        W.seeds[first] = 0                                   # its seeds eaten, nothing sown
        W.set_seeds()
        W.env.set_farm_crops(_lua.table(), False)
        second = b.plant_id[0]
        assert {first, second} == {2, 3}, (first, second)
        W.seeds[first], W.seeds[second] = 9, 0               # the first one's seeds are back
        W.set_seeds()
        W.env.set_farm_crops(_lua.table(), False)
        assert b.plant_id[0] == second
        W.seeds[1] = 9
        W.set_seeds()
        W.env.set_farm_crops(_lua.table_from({"drink": True}), False)
        assert b.plant_id[0] == 1
        W.env.df["global"].cur_year = 252                    # a new year: all open again
        W.seeds[1] = 0
        W.set_seeds()
        W.env.set_farm_crops(_lua.table(), False)
        assert b.plant_id[0] == first

    @test("crops: the report calls such a plot settled, and an unreadable one too")
    def _():
        _lua, W = world()
        b = W.plot(6)
        W.seeds[1], W.seeds[2] = 9, 9
        W.set_seeds()
        W.env.set_farm_crops(_lua.table(), False)
        W.seeds[b.plant_id[0]] = 0
        W.set_seeds()

        def row():
            return W.env.farm_plot_list(W.env.seed_stock(), 0)[1]
        assert row().ok_now is False and row().settled is False, dict(row())        # bare: ask
        b.contained_items = _lua.eval("{{item = {getType = function() return 1 end}}}")
        assert row().settled is True
        b.contained_items = None
        assert W.feat.sown(b) is None and row().settled is True

    @test("hands: a dwarf cut off from the pile by a burrow is freed within 200 ticks (E, Nil: 2,536 cancels in 2,535)")
    def _():
        n = FIX["nil"]
        assert n["first_cancel_tick"] - n["recreation_tick"] == 44
        assert abs(n["cancels"] - (n["snapshot_tick"] - n["first_cancel_tick"])) <= 1      # one a tick, to the snapshot
        _lua, W = world()
        W.dwarf(1, 501, "stuck")
        W.look(40)
        assert len(W.ground) == 1 and W.ground[1].id == 501 and W.removed == 1, W.cancels
        assert W.cancels <= 200, W.cancels
        r = W.feat.report()
        assert r.freed == 1 and r.last[1].burrows[1] == "AI recreation" and r.last[1].job == "StoreItemInBin"

    @test("hands: a hauler on his way, one standing with the same job, and a dry run are left alone")
    def _():
        _lua, W = world()
        W.dwarf(1, 501, "walks")
        W.dwarf(2, 502, "waits")
        W.look(10)
        assert len(W.ground) == 0 and W.removed == 0
        W.dwarf(3, 503, "stuck")
        W.look(2)
        W.feat.look_hands(True)
        assert len(W.ground) == 0

    @test("hands: only a dwarf kept to a burrow or by the alarm; a halt that can't be read is a halt")
    def _():
        lua, W = world()
        u = W.dwarf(1, 501, "stuck")
        u.burrows = lua.table()
        W.look(8)
        assert len(W.ground) == 0
        W.halted = None
        W.env.df["global"].plotinfo.alerts.civ_alert_idx = 1
        W.feat.start()
        for _i in range(6):
            W.step[1]()
            W.timer()
        assert len(W.ground) == 0
        W.look(8)
        assert len(W.ground) == 1

    @test("hands: the watch does nothing while the AI is halted, and starts over cleanly")
    def _():
        _lua, W = world()
        W.dwarf(1, 501, "stuck")
        W.halted = True
        W.feat.start()
        for _i in range(6):
            W.step[1]()
            W.timer()
        assert len(W.ground) == 0
        W.halted = False
        for _i in range(6):
            W.step[1]()
            W.timer()
        assert len(W.ground) == 1
        W.feat.start()
        W.feat.stop()

    @test("brewing: the still outside the shelter is put in with its plants, its brews first; out again when a danger comes")
    def _():
        _lua, W = world()
        b = W.still(2)
        rep = W.feat.report()
        assert rep.stills_outside == 1 and rep.brew_waiting == 2 and rep.brew_not_first == 2
        dry = W.feat.brew_now(_lua.table_from({"shelter": True, "dry_run": True}))
        assert dry.ok and dry.tiles == 26 and not W.assigned["120,144,169"], dict(dry)
        W.danger = _lua.eval("{{x = 125, y = 150, z = 169}}")
        r = W.feat.brew_now(_lua.table_from({"shelter": True}))
        assert r.near_danger == 1 and r.tiles == 0 and r.first == 2
        W.danger = _lua.table()
        r = W.feat.brew_now(_lua.table_from({"shelter": True}))
        assert r.ok and r.tiles == 26 and W.assigned["113,143,169"] and not W.assigned["160,143,169"], dict(r)
        assert b.jobs[1].flags.do_now and W.feat.report().brew_not_first is None
        W.danger = _lua.eval("{{x = 125, y = 150, z = 169}}")
        W.feat.start()                                        # a reload still knows the tiles, and takes them back
        assert not W.assigned["120,144,169"] and not W.assigned["113,143,169"]
        W.danger = _lua.eval("{{x = 90, y = 143, z = 169}}")  # 30 from the still's middle, 23 from its plants
        assert W.feat.brew_now(_lua.table_from({"shelter": True})).near_danger == 1
        W.danger, W.unread = _lua.table(), True               # the units can't be read: no
        assert W.feat.brew_now(_lua.table_from({"shelter": True})).tiles == 0
        W.unread = False
        W.feat.brew_now(_lua.table_from({"shelter": True}))
        W.danger = _lua.eval("{{x = 125, y = 150, z = 169}}")
        W.timer()
        assert not W.assigned["120,144,169"]

    @test("brewing: no tile under the open sky joins the shelter (the evil weather's keep-in uses it too)")
    def _():
        _lua, W = world()
        W.still(1)
        W.sky["113,143,169"] = True                            # the plants lie on the grass
        r = W.feat.brew_now(_lua.table_from({"shelter": True}))
        assert r.ok and W.assigned["120,144,169"] and not W.assigned["113,143,169"], dict(r)

    @test("brewing: tiles a freshly drawn shelter chose itself stay in it when a danger comes; one added after it goes")
    def _():
        _lua, W = world()
        W.still(1)
        W.feat.brew_now(_lua.table_from({"shelter": True}))    # the stair's gate open: the still left out, put in here
        W.assigned = _lua.table()                              # the gate shut: drawn afresh, the still inside by itself
        W.assigned["120,144,169"] = True
        W.site["ai-overseer/shelter-drawn"] = _lua.table_from({"tick": 5000})
        W.danger = _lua.eval("{{x = 125, y = 150, z = 169}}")
        W.feat.start()
        assert W.assigned["120,144,169"], "the still was taken out of the shelter's own tiles"
        W.danger = _lua.table()
        W.assigned = _lua.table()                              # drawn again, without it: put in, and known as added
        W.site["ai-overseer/shelter-drawn"] = _lua.table_from({"tick": 6000})
        W.feat.brew_now(_lua.table_from({"shelter": True}))
        W.danger = _lua.eval("{{x = 125, y = 150, z = 169}}")
        W.timer()
        assert not W.assigned["120,144,169"]

    @test("kitchen: the count of kinds no ban holds yet, and of the worthier food left")
    def _():
        lua, W = world()
        W.env.fake_bridge = lua.execute("""return {
          kitchen_holds_load = function(dry) assert(dry == true); return {a = {t = 5, s = -1, mt = 1, mi = 2}} end,
          cheap_cook_kinds = function(v) return {{t = 5, s = -1, mt = 1, mi = 2}, {t = 5, s = -1, mt = 1, mi = 3}}, 77 end}""")
        lua.execute("""local W = ...
          local old = W.env.reqscript
          W.env.reqscript = function(n) if n == 'ai-bridge' then return W.env.fake_bridge end return old(n) end
          W.env.df.item_type.DRINK = 68
          W.env.df.global.world.items.other.DRINK = {{mat_type = 1, mat_index = 2}, {mat_type = 1, mat_index = 2}}""", W)
        r = W.feat.kitchen_report()
        assert (r.cheap_new, r.cheap_kept, r.drinks_new) == (1, 77, 1), dict(r)

    @test("mode: farms_mode off brings the old crops back and stops the watch")
    def _():
        _lua, W = world()
        W.plot(6)
        W.set_seeds()
        assert W.env.farms_report().settle is True
        assert W.feat.mode(_lua.table_from({"on": False})).ok
        assert W.env.farms_report().settle is False
        assert not W.feat.mode(_lua.table()).ok


# --- the brain -------------------------------------------------------------------------

def state(name, **more):
    s = json.loads(json.dumps(FIX[name]))
    s.update(more)
    return s


def ctx(s, memory=None, **cfg):
    m = memory or Memory()
    return NS(memory=m, cfg=dict(PLANNER_CONFIG, **cfg), citizens=s["dwarves"]["total"], traits={}, rules={}, now=0)


WATCH = {"stills": 1, "brew_jobs": 2, "brew_waiting": 2, "brew_not_first": 2, "stills_outside": 1, "freed": 0}


@test("drink: E's winter 253 (alarm, 4.8 a dwarf, 303 plants, 33 barrels, nobody at the still): the still goes in, brews first")
def _():
    s = state("253-winter", farms_watch=WATCH)
    jobs = [o["jobs"] for o in s["orders"] if "brew" in o["recipe"]]
    assert s["civ_alert"] is True and len(jobs) == 2 and not any(j["working"] for j in jobs)
    out = []
    F.brew_rule(s, ctx(s), out, [])
    assert len(out) == 1 and out[0].action == {"type": "farms_brew_now", "shelter": True} and out[0].priority == 2
    s = state("254-spring", farms_watch=WATCH)             # the alarm down: first, no shelter; 2.2 a dwarf: urgent
    out = []
    F.brew_rule(s, ctx(s), out, [])
    assert out[0].action == {"type": "farms_brew_now"} and out[0].priority == 1
    s["stocks"]["drink"] = 900
    out = []
    F.brew_rule(s, ctx(s), out, [])
    del s["stocks"]["drink"]
    F.brew_rule(s, ctx(s), out, [])                         # unread: nothing
    assert not out


@test("drink: E's autumn 254 (4 stills, 13 empty for 486 plants): barrels for the brews to come")
def _():
    s = state("254-autumn")
    out = []
    F.containers_rule(s, ctx(s), out, [])
    assert len(out) == 1 and out[0].action["recipe"] == "wooden_barrel" and out[0].action["amount"] == 20, out
    s["supplies"]["empty_barrels"] = 90
    out = []
    F.containers_rule(s, ctx(s), out, [])
    assert not out


@test("crops: too few plants to brew and drink under the line: brewable crops before the urgent line")
def _():
    s = state("253-winter")
    assert not F.brew_plants_low(s, PLANNER_CONFIG)
    s["supplies"]["brewable_plants"], s["supplies"]["brewable_growths"] = 20, 0
    assert F.brew_plants_low(s, PLANNER_CONFIG) and not PF.drink_known_short(s, PLANNER_CONFIG)
    assert not F.brew_plants_low(s, dict(PLANNER_CONFIG, farms_on=False))
    del s["supplies"]["brewable_growths"]                   # the fruit unread: not "none"
    assert not F.brew_plants_low(s, PLANNER_CONFIG)


@test("farms_on False: a fort with no plots still has the bridge switched off; its rules say nothing")
def _():
    s, off = state("254-spring", farms_watch=WATCH), dict(PLANNER_CONFIG, farms_on=False)
    s["farms"] = {"settle": True}
    out = []
    PF._farm_crops_rule(s, Memory(), off, out, [])
    assert [p.action for p in out] == [{"type": "farms_mode", "on": False}], out
    out = []
    F.brew_rule(s, ctx(s, farms_on=False), out, [])
    F.containers_rule(state("254-autumn"), ctx(s, farms_on=False), out, [])
    assert not out


@test("trade: the meals sold are capped by the farms' surplus, not by an old one once farms is off")
def _():
    import planner_trade_terms as TT
    s, m = state("254-spring"), Memory()
    free = TT.surplus(s, PLANNER_CONFIG, m)["meals"]
    m.ext["farms"] = {"surplus_meals": 60}
    assert free > 50 and TT.surplus(s, PLANNER_CONFIG, m)["meals"] == 50
    assert TT.surplus(s, dict(PLANNER_CONFIG, farms_on=False), m)["meals"] == free


@test("crops: a settled plot is not idle")
def _():
    s = state("253-winter")
    s["farms"]["plot_list"] = [{"id": 1, "options": 2, "ok_now": False, "settled": True, "crops": ["", "", "", ""]}]
    s["farms"]["settle"] = True
    m = Memory()
    m.farm_steer = "crops"
    out = []
    PF._farm_crops_rule(s, m, PLANNER_CONFIG, out, [])
    assert not out, out
    out = []
    PF._farm_crops_rule(s, m, dict(PLANNER_CONFIG, farms_on=False), out, [])
    assert [p.action["type"] for p in out] == ["farms_mode", "set_farm_crops"] and out[0].action["on"] is False


@test("kitchen: a ban that stands is asked once, then only for a new kind or after 84 days")
def _():
    s, m = state("254-spring"), Memory()
    now = F.abs_tick(s)

    def asked(cfg=PLANNER_CONFIG):
        F.note_cycle(s, m, cfg)
        out = []
        PF._meal_cheap_rule(s, m, cfg, out)
        PF._meal_drink_rule(s, m, cfg, out)
        return [p.action for p in out]
    first = asked()
    assert {a["type"] for a in first} == {"kitchen_cheap", "kitchen_drinks"}, first
    for a in first:
        F.record(a, {"ok": True, "banned": 3}, m, now)
    m.cheap_cook_ban = m.drink_cook_ban = True
    assert asked() == []
    assert len(asked(dict(PLANNER_CONFIG, farms_on=False))) == 2                    # as before
    s["supplies"]["drink_by_kind"]["PLANT:NEW:DRINK"] = 5
    assert [a["type"] for a in asked()] == ["kitchen_drinks"]
    s["date"]["year"] += 1
    assert len(asked()) == 2


@test("kitchen: with the bridge's count a ban goes only when it bans or lets go something")
def _():
    s, m = state("254-spring"), Memory()

    def due(new, kept, banned):
        s["farms_kitchen"] = {"cheap_new": new, "cheap_kept": kept, "drinks_new": new}
        return F.ban_due(s, m, PLANNER_CONFIG, "kitchen_cheap", banned, 43)
    assert due(2, 100, False) and due(1, 100, True) and not due(0, 100, True)
    assert due(0, 10, True) and not due(5, 10, False)        # short: let go once, not asked again meanwhile
    assert not F.ban_due(dict(s, farms_kitchen={"cheap_new": 0, "cheap_kept": 9, "drinks_new": 0}), m, PLANNER_CONFIG,
                         "kitchen_drinks", True)
    s["farms_kitchen"] = {"error": "x"}
    assert F.ban_due(s, m, PLANNER_CONFIG, "kitchen_cheap", False, 43)


@test("seeds: a ban that comes straight back is lifted at more seeds the next time")
def _():
    m = Memory()
    assert F.lift_factor(m, PLANNER_CONFIG, "POTATO") == 1
    F.record({"type": "seed_reserve"}, {"ok": True, "lifted": ["POTATO"], "banned": {}}, m, 100 * DAY)
    F.record({"type": "seed_reserve"}, {"ok": True, "banned": ["POTATO"]}, m, 110 * DAY)
    assert F.lift_factor(m, PLANNER_CONFIG, "POTATO") == 2
    F.record({"type": "seed_reserve"}, {"ok": True, "lifted": ["POTATO"]}, m, 200 * DAY)
    F.record({"type": "seed_reserve"}, {"ok": True, "banned": ["POTATO"]}, m, 900 * DAY)
    assert F.lift_factor(m, PLANNER_CONFIG, "POTATO") == 1


@test("meals: the surplus past 10 a dwarf is said for the trader; none in an alarm or unread")
def _():
    s, m = state("254-spring"), Memory()
    F.note_cycle(s, m, PLANNER_CONFIG)
    have = min(s["stocks"]["prepared_meals"], s["supplies"]["meal_servings"])
    assert m.ext["farms"]["surplus_meals"] == min(300, have - 870) > 0
    assert F.surplus_meals(state("253-winter"), m, PLANNER_CONFIG) == 0
    del s["supplies"]["meal_servings"]
    assert F.surplus_meals(s, m, PLANNER_CONFIG) == 0
    assert len(json.dumps(m.ext["farms"])) < 4096


if __name__ == "__main__":
    finish()
