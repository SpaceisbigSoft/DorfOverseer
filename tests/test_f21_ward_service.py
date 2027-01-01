from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]

from harness import finish, need_lua, test  # noqa: E402


def ward_world():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua.execute(r'''
    local path = ...
    local world = {alarm = true, rev = 1}
    local function p(x, y) return {x=x,y=y,z=1} end
    local function building(id, x, y)
        return {id=id, x=x,y=y,z=1,x1=x,y1=y,x2=x,y2=y}
    end
    local mask = {['0,0']=true,['1,0']=true,['2,0']=true,['1,1']=true,
        ['6,0']=true,['7,0']=true,['7,1']=true,['9,0']=true,['9,1']=true}
    local buildings = {BED={building(1,0,0), building(2,7,0), building(3,9,0), building(4,3,0)},
        BOX={building(11,2,0), building(12,7,1), building(13,9,1)},
        WELL={building(20,2,2)}, STOCKPILE={building(30,2,1)}}
    function world.module()
        local mod = setmetatable({dfhack={onStateChange={}}, SC_MAP_UNLOADED=1, SC_WORLD_UNLOADED=2}, {__index=_G})
        assert(loadfile(path,'t',mod))()
        mod.GAME = {
            context=function() return tostring(world.rev), world.alarm end,
            zones=function() return {{id=41, location_id=7, x1=0,y1=0,x2=8,y2=1,z=1},
                {id=42, location_id=7, x1=9,y1=0,x2=9,y2=1,z=1}} end,
            contains=function(id,x,y)
                if world.unread and id == 42 then return nil end
                return mask[x..','..y] == true
            end,
            list=function(kind) return buildings[kind] end,
            patients=function() return {p(0,0)}, {{id=77,x=1,y=1,z=1}, {id=78,x=6,y=0,z=1}} end,
            well=function()
                if world.well_unread then return nil end
                return true
            end,
            stock=function() return {drink={building(30,2,1)}, food={building(30,2,1)}} end,
            chest=function(id) return {thread=id-10} end,
            walk=function() return true end,
            tile=function(a)
                if a.z ~= 1 or a.x < 0 or a.x > 10 or a.y < 0 or a.y > 3 then return false end
                if world.alarm and (a.x == 4 or a.x >= 8) then return false end
                return 'FLOOR'
            end,
        }
        return mod
    end
    return world
    ''', (ROOT / "lua" / "ai-ward-service.lua").as_posix())


def completed(mod, steps=200):
    for _ in range(1000):
        out = mod.report(steps)
        if out.state != "scanning":
            return out
    raise AssertionError("ward survey did not finish")


@test("an irregular zone shares stock across bays but each bed needs its own sheltered route")
def _():
    world = ward_world()
    mod = world.module()
    out = completed(mod)
    assert out.state == "ready" and len(out.zones) == 2 and out.reachable_beds == 1
    main, annex = out.zones[1].bays[1], out.zones[1].bays[2]
    assert (main.finished, main.occupied, main.access, main.beds[1].well) == (1, 1, "reachable", 20)
    assert (annex.finished, annex.access, annex.beds[1].well) == (1, "blocked", None)
    assert main.walking[1].drink == 30 and annex.walking[1].routes.drink == "blocked"
    assert main.chests[1].stock.thread == 1 and annex.chests[1].stock.thread == 2
    assert out.zones[1].stock.thread == 3 and out.zones[2].stock.thread == 3
    assert out.zones[2].id == 42 and out.zones[2].bays[1].access == "blocked"


@test("a reload discards partial routes and a failed zone read stays unknown")
def _():
    world = ward_world()
    mod = world.module()
    assert mod.report(1).state == "scanning"
    world.rev, world.alarm, world.unread = 2, False, True
    assert mod.report(1).state == "scanning"
    mod.dfhack.onStateChange["ai-ward-service"](mod.SC_MAP_UNLOADED)
    out = completed(mod, 5)
    assert out.zones[1].bays[1].occupied == 1
    assert out.zones[1].bays[2].access == "reachable"
    assert out.zones[2].state == "unread" and out.reachable_beds == 2


@test("an unread well stays unread even when the ward chest and bed are both reachable")
def _():
    world = ward_world()
    world.well_unread = True
    out = completed(world.module())
    bed = out.zones[1].bays[1].beds[1]
    assert bed.routes.well == "unread" and bed.chest == 11 and bed.access == "unread"
    assert out.reachable_beds == 0


@test("turning the survey off requests the legacy ward section and does not call the survey")
def _():
    from bridge import Bridge
    from planner_config import PLANNER_CONFIG

    class RequestCaptured(Exception):
        pass

    class Request:
        def _call(self, *args, **kwargs):
            self.args = args
            raise RequestCaptured

    req = Request()
    for on in (True, False):
        with patch.dict(PLANNER_CONFIG, {"wards_zone_reads_on": on}):
            try:
                Bridge.state(req)
            except RequestCaptured:
                pass
        assert ("--no-ward-zone-reads" in req.args) is not on

    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r'''
    local calls, resets, path = 0, 0, ...
    local e = setmetatable({reqscript = function(name)
        if name == 'ai-wards' then return {report = function() return {zone_id=41, finished=4} end} end
        calls = calls + 1
        return {report = function() return {state='ready'} end, reset = function() resets = resets + 1 end}
    end}, {__index=_G})
    assert(loadfile(path, 't', e))()
    local report = e.FEATURE.sections.wards
    local legacy = report({ward_zone_reads=false})
    assert(legacy.zone_id == 41 and legacy.finished == 4 and legacy.service == nil and calls == 0)
    assert(report({}).service.state == 'ready' and calls == 1)
    assert(report({ward_zone_reads=false}).service == nil and calls == 1 and resets == 1)
    ''', (ROOT / "lua" / "ai-feat-wards.lua").as_posix())


if __name__ == "__main__":
    finish()
