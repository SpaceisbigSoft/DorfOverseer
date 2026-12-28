"""(buckets) The winter tank filled by bucket was filled from its own well: DF fetches water from the source with the shortest way
(bug tracker 0000649, 0001409, 0007548). 27 Dec 2026, run f599: one well, over its tank; 3/7 from autumn 250 to spring 252 with a
hauler at it on 4 to 7 days a week, in the winters too, when the pond was frozen and no zone and no other well was on the map.

    python tests/test_118y_buckets_tank.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LUA = ROOT / "lua"
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua, test  # noqa: E402

import planner  # noqa: E402,F401
from planner_core import PLANNER_CONFIG  # noqa: E402

lua_test = make_test(before=need_lua)
DAY = 1200

# a fort with one tank (pond zone and well at 10,10,5; its water on level 4), a pond's zone at 60,60 and, when W.second, a cavern
# well at 30,30; haul() is one trip as DF makes it: from the nearest source that gives water, the tank's own well among them
MAP = """
local src, W = ...
local function parts() return {{item = {flags = {forbid = false}}}, {item = {flags = {forbid = false}}}} end
local function built(self) return 3 end
local function well(x, y, z)
    return {centerx = x, centery = y, z = z, contained_items = parts(), getBuildStage = built, getMaxBuildStage = built}
end
local own, second = well(10, 10, 5), well(30, 30, 5)
W.own, W.second_well = own, second
local pond = {id = 77, type = 'Pond', name = 'AI winter cistern', centerx = 10, centery = 10, z = 5, x1 = 10, y1 = 10, x2 = 10, y2 = 10,
              zone_settings = {pond = {flag = {keep_filled = true}}}}
W.flag = pond.zone_settings.pond.flag
local shore = {id = 78, type = 'WaterSource', name = '', centerx = 60, centery = 60, z = 9, x1 = 59, y1 = 59, x2 = 61, y2 = 61}
local tank_zone = {id = 79, type = 'WaterSource', name = '', centerx = 10, centery = 10, z = 4, x1 = 9, y1 = 9, x2 = 11, y2 = 11}
W.thirst = 0
local function depth_at(x, y, z)
    if z == 4 and x == 10 and y == 10 then return W.depth end
    if z == 9 and not W.ice then return 7 end
end
local df_ = {civzone_type = {Pond = 'Pond', WaterSource = 'WaterSource'}, job_type = {FillPond = 'FillPond'},
    building = {find = function(id) return id == 77 and pond or nil end},
    global = setmetatable({plotinfo = {alerts = {civ_alert_idx = 0}}}, {__index = function(_, k)
        if k == 'cur_season' then return W.ice and 3 or 1 end
        if k == 'world' then
            local zones, wells = {pond}, {}
            if W.zone then zones[2] = shore end
            if W.emergency then zones[#zones + 1] = tank_zone end
            if not W.unbuilt then wells[1] = own end
            if W.second then wells[#wells + 1] = second end
            return {buildings = {other = {ANY_ZONE = zones, WELL = wells}}, jobs = {list = {}}}
        end
    end})}
local mods = {
    ['ai-builder'] = {FILLED_WELL_ZONE = 'AI winter cistern', tile_info = function(x, y, z)
        local d = depth_at(x, y, z)
        return {liquid = d ~= nil and d > 0, depth = d}
    end},
    ['ai-util'] = {abs_tick = function() return W.t end, site_get = function(k, d) return W.site[k] or d end,
                   site_put = function(k, v) W.site[k] = v return true end},
    ['ai-hazards'] = {well_water = function(w) return 'water', nil, w.x == 30 and 7 or W.depth end},
    ['ai-lake-cistern'] = {KEY = 'lake', ensure = function() end}, ['ai-cistern-swim'] = {ensure = function() end},
    ['ai-shaft-reach'] = {on = function() return false end}, ['ai-feat-donow'] = {want = function() return {first = 0} end},
}
W.site = {}
W.load = function()
    local env = setmetatable({df = df_, reqscript = function(n) return mods[n] or error(n) end,
        dfhack = {units = {getCitizens = function() return {{counters2 = {thirst_timer = W.thirst}}} end}}}, {__index = _G})
    assert(load(src, 'water', 't', env))()
    W.E = env
end
W.load()
W.own_open = function() return not own.contained_items[1].item.flags.forbid and not own.contained_items[2].item.flags.forbid end
W.haul = function()
    if not W.flag.keep_filled or W.depth >= 6 then return nil end
    if not W.unbuilt and W.own_open() and W.depth >= 3 then return 'itself' end
    if W.second or W.zone and not W.ice then W.depth = W.depth + 1 return 'elsewhere' end
end
"""


class Tank:
    def __init__(self, **kw):
        from lupa.lua53 import LuaRuntime
        self.L = LuaRuntime(unpack_returned_tuples=True)
        self.W = self.L.table_from({"t": 101_000_000, "depth": 3, **kw})
        self.L.execute(MAP, (LUA / "ai-feat-water.lua").read_text(encoding="utf-8"), self.W)

    def days(self, n, every=4):
        """n days, a trip each `every`th: what the trips were."""
        got = []
        for d in range(n):
            for _ in range(6):
                self.W.t += 200
                self.W.E.FEATURE.ensure()
            if d % every == 0:
                got.append(self.W.haul())
        return got


@lua_test("f599: a tank at 3/7 under the fort's only well is not filled from itself, pond's zone or none, a reload or not")
def _():
    for kw in ({"zone": True}, {"ice": True}, {}):
        f = Tank(**kw)
        assert f.days(40) == [None] * 10 and f.W.own_open() and f.W.depth == 3, kw
        f.W.load()
        assert f.days(20) == [None] * 5, kw


@lua_test("under 3/7 its well is shut, it is filled from the pond to 6/7, then its well opens and nobody carries")
def _():
    f = Tank(zone=True, depth=2)
    f.days(1, 9)
    assert not f.W.own_open() and f.W.flag.keep_filled
    f.W.load()                                            # the shut well is remembered
    assert "itself" not in f.days(30)
    assert f.W.depth == 6 and f.W.own_open() and not f.W.flag.keep_filled


@lua_test("somebody thirsty, or winter: the well opens at 3/7, half filled or not; shut again only under 3/7")
def _():
    for need in ("thirst", "ice"):
        f = Tank(zone=True, depth=2)
        f.days(5)
        assert f.W.depth in (3, 4) and not f.W.own_open()
        f.W[need] = 30_000 if need == "thirst" else True
        f.days(1, 9)
        assert f.W.own_open() and not f.W.flag.keep_filled, need
        f.W[need] = 0 if need == "thirst" else False
        f.days(1, 9)
        assert f.W.own_open(), need


@lua_test("nothing to fill it from: nobody is sent, and the emergency zone over the tank is no other water")
def _():
    f = Tank(depth=1, emergency=True)
    f.days(3)
    assert not f.W.flag.keep_filled and f.W.own_open()
    f.W.second = True
    f.days(1, 9)
    assert f.W.flag.keep_filled and not f.W.own_open()


@lua_test("28 days without a rise: its well opened and nobody sent for 84 days, then tried again")
def _():
    f = Tank(zone=True, depth=1)
    f.days(27, 999), setattr(f.W, "depth", 1)
    assert f.W.flag.keep_filled
    f.days(4, 999), setattr(f.W, "depth", 1)
    f.days(60, 999)
    assert not f.W.flag.keep_filled and f.W.own_open()
    f.days(30, 999)
    assert f.W.flag.keep_filled


@lua_test("a tank somebody gave up is left so, its well open; one whose well is not built yet is not touched")
def _():
    f = Tank(zone=True, depth=1)
    f.days(1, 9)
    f.W.flag.keep_filled = False                          # filled_well_stop_old, or the player
    f.days(3)
    assert not f.W.flag.keep_filled and f.W.own_open()
    f = Tank(zone=True, depth=2)
    f.days(1, 9)
    f.W.site["lake"] = f.L.table_from({"tanks_off": True})
    f.days(1, 9)
    assert f.W.own_open()
    f = Tank(zone=True, unbuilt=True, depth=3)
    f.days(3, 9)
    assert f.W.flag.keep_filled and f.W.own_open()


@test("a tank's well shut while it fills past 3/7: no water from it yet, the pond's zone stays, and it is not called slow")
def _():
    from planner import TICKS_PER_DAY, Memory
    import planner_wells_winter as W2
    well = {"id": 5, "x": 10, "y": 10, "z": 5, "water": "water", "pond": True, "depth": 4, "shut": True}
    s = {"date": {"year": 251, "season": "summer", "month": "Galena", "tick": 170_000}, "buildings": {"other": {"Well": 1}},
         "env_hazards": {"frost": {"surface_temp": 10024, "zones": [], "wells": [well]}}}
    assert W2.usable_wells(s) == 0 and W2.cistern_filling(s)
    m = Memory()
    assert not W2._slow_cisterns(s, m, PLANNER_CONFIG, W2.filling_cisterns(s))
    s["date"]["tick"] += 60 * TICKS_PER_DAY
    assert not W2._slow_cisterns(s, m, PLANNER_CONFIG, W2.filling_cisterns(s))
    well["shut"] = None
    assert W2.usable_wells(s) == 1 and not W2.cistern_filling(s)


@test("a new tank has two tiles: 12 buckets to 6/7, not 18; its well does not go on at 3/7 after 112 days")
def _():
    assert PLANNER_CONFIG["water_cistern_tiles"] == 2
    src = (LUA / "ai-builder-wells-place.lua").read_text(encoding="utf-8")
    assert "FILL_FULL, FILL_MIN, FILL_DAYS_MAX = 6, 3, 336" in src


if __name__ == "__main__":
    sys.exit(finish())
