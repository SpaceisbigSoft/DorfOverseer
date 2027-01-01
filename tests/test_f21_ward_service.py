from pathlib import Path
import sys
from time import perf_counter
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
    local world = {alarm = true, rev = 1, stock_reads = 0, paths_read = 0}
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
            zones=function() return {{id=41, location_id=7, x1=0,y1=0,x2=world.overlap and 9 or 8,y2=1,z=1},
                {id=42, location_id=7, x1=9,y1=0,x2=9,y2=1,z=1}} end,
            contains=function(id,x,y)
                if world.unread and id == 42 then return nil end
                if world.overlap and id == 42 and x == 9 then return true end
                if world.mask_changed and x == 2 and y == 0 then return false end
                return mask[x..','..y] == true
            end,
            list=function(kind) return buildings[kind] end,
            patients=function()
                return {p(0,0)}, {{id=77,x=1,y=1,z=1}, {id=78,x=6,y=0,z=1}},
                    {{id=79,x=1,y=1,z=1,state='unable'}}
            end,
            well=function()
                if world.well_unread then return nil end
                return true
            end,
            stock=function()
                world.stock_reads = world.stock_reads + 1
                if world.depleted then return {drink={}, food={}} end
                return {drink={building(30,2,1)}, food=world.food_depleted and {} or {building(30,2,1)}}
            end,
            chest=function(id) return {thread=id-10} end,
            walk=function() world.paths_read = world.paths_read + 1; return true end,
            tile=function(a)
                if a.z ~= 1 or a.x < 0 or a.x > 10 or a.y < 0 or a.y > 3 then return false end
                if world.wall and a.x == 4 then return false end
                if world.repaint and a.x == 1 then return false end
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
    assert len(main.walking) == 1 and main.mobility[1].id == 79 and main.mobility[1].state == "unable"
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


@test("a current closed passage stops ordinary routes despite old matching walk groups")
def _():
    world = ward_world()
    world.alarm, world.wall = False, True
    out = completed(world.module())
    annex = out.zones[1].bays[2]
    assert annex.beds[1].well is None and annex.beds[1].routes.well == "blocked"
    assert out.reachable_beds == 1


@test("depleted stock in a pending scan loses its reachability at publication")
def _():
    for change in ("depleted", "food_depleted"):
        world = ward_world()
        mod = world.module()
        for _ in range(250):
            assert mod.report(1).state == "scanning"
            if world.stock_reads > 0:
                break
        assert world.stock_reads > 0
        world[change] = True
        out = completed(mod)
        walker = out.zones[1].bays[1].walking[1]
        assert walker.food is None and walker.routes.food == "unread"
        if change == "depleted":
            assert walker.drink is None and walker.routes.drink == "unread"
        else:
            assert walker.drink == 30 and walker.routes.drink == "reachable"
        assert out.reachable_beds == 1


@test("changed shelter or mask tiles invalidate old route or ownership evidence")
def _():
    for change in ("repaint", "mask_changed"):
        world = ward_world()
        mod = world.module()
        for _ in range(250):
            assert mod.report(1).state == "scanning"
            if world.paths_read > 0:
                break
        assert world.paths_read > 0
        world[change] = True
        out = completed(mod)
        if change == "repaint":
            assert out.partial is True and out.reachable_beds == 0
            assert out.zones[1].bays[1].beds[1].routes.well == "unread"
        else:
            assert out.state == "unread" and out.zones is None


@test("both zones report unread ownership when their masks share furniture")
def _():
    world = ward_world()
    world.overlap = True
    out = completed(world.module())
    assert out.ambiguous.beds[1] == 3 and out.ambiguous.chests[1] == 13
    for i in (1, 2):
        assert out.zones[i].ownership == "unread" and out.zones[i].stock_state == "unread"
        for bay in out.zones[i].bays.values():
            assert all(b.id != 3 for b in bay.beds.values())
            assert all(c.id != 13 for c in bay.chests.values())


def native_lua(code):
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    setup = r'''
    local path = ...
    local make_module = function(fields)
        local mod = setmetatable(fields, {__index=_G})
        assert(loadfile(path, 't', mod))()
        return mod
    end
    '''
    return lua.execute(setup + code, (ROOT / "lua" / "ai-ward-service.lua").as_posix())


@test("an unread shaft hatch, frozen or foul liquid, and a clean open shaft have distinct verdicts")
def _():
    native_lua(r'''
    local hatch = {getType=function() return 2 end, door_flags={closed=true, forbidden=false}}
    local w = {id=91, x=7,y=7,z=4}
    local b = {getType=function() return 1 end, getBuildStage=function() return 1 end,
        getMaxBuildStage=function() return 1 end, centerx=7,centery=7,z=4}
    local fail, salt, frozen = false, false, false
    local field = {building={find=function() return b end}, building_type={Well=1,Hatch=2},
        tiletype={attrs={{shape=1,material=1},{shape=1,material=2}}}, tiletype_shape={'EMPTY'},
        tiletype_material={'AIR','FROZEN_LIQUID'}}
    local hook = {buildings={findAtTile=function(p)
        if p.z ~= 3 then return end
        if fail then error('unread hatch') end
        return hatch
    end}, maps={
        getTileType=function(p) return frozen and p.z == 2 and 2 or 1 end,
        getTileFlags=function(p)
            return {flow_size=p.z == 2 and 7 or 0, liquid_type=false, water_salt=salt, water_stagnant=false,
                    hidden=false, outside=false, feature_local=false, feature_global=false}
        end}}
    local mod = make_module({df=field,dfhack=hook, xyz2pos=function(x,y,z) return {x=x,y=y,z=z} end})
    assert(mod.GAME.well(w) == false)
    fail = true
    assert(mod.GAME.well(w) == nil)
    fail, hatch.door_flags.closed = false, false
    assert(mod.GAME.well(w) == true)
    salt = true
    assert(mod.GAME.well(w) == false)
    salt, frozen = false, true
    assert(mod.GAME.well(w) == false)
    ''')


@test("only patients with readable mobility enter the food-and-drink route scan")
def _():
    native_lua(r'''
    local units = {}
    for i = 1, 4 do
        units[i] = {id=i, pos={x=i,y=1,z=2}, job={}, counters={unconscious=0},
            counters2={paralysis=0}, flags1={caged=false,chained=false,on_ground=false}}
    end
    units[1].counters.unconscious, units[1].flags1.on_ground = 10, true
    units[2].counters2.paralysis = nil
    units[4].job.current_job = {job_type=1}
    local mod = make_module({df={job_type={Rest=1},global={world={units={active=units}}}},
        dfhack={units={isCitizen=function() return true end,isDead=function() return false end}},
        reqscript=function() return {is_patient=function() return true end} end})
    local resting, walking, mobility = mod.GAME.patients()
    assert(#walking == 1 and walking[1].id == 3 and resting[1].id == 4)
    assert(mobility[1].id == 1 and mobility[1].state == 'unable')
    assert(mobility[2].id == 2 and mobility[2].state == 'unread')
    ''')


@test("a ground barrel with spoiled or reserved contents gives no food destination")
def _():
    native_lua(r'''
    local function item(id, kind, flags)
        return {id=id, getType=function() return kind end, flags=flags, general_refs={}}
    end
    local barrel = item(1, 1, {on_ground=true})
    local meal = item(2, 2, {in_inventory=true,rotten=true})
    local pile = {id=30,x1=2,x2=3,y1=1,y2=1,z=0,settings={flags={food=true}},name='food'}
    local mod = make_module({df={building={find=function() return pile end},
        item={find=function(id) return id == 1 and barrel or meal end},item_type={'BARREL','FOOD'}},
        dfhack={maps={getTileBlock=function() return {items={1}} end},
            buildings={containsTile=function() return true end,
                       getStockpileContents=function() error('unbounded stockpile materialization') end},
            items={getPosition=function() return {x=2,y=1,z=0} end,
                   getContainedItems=function() return {meal} end, getContainer=function() return barrel end}}})
    local food = function() return mod.GAME.stock(30).food end
    assert(#food() == 0)
    meal.flags.rotten = false
    assert(#food() == 1 and food()[1].id == 30)
    meal.flags.in_job = true
    assert(#food() == 0)
    ''')


@test("a dense stockpile has a bounded item scan and reports a truncated result unread")
def _():
    native_lua(r'''
    local ids, visits = {}, 0
    local pile = {id=30,x1=2,x2=3,y1=1,y2=1,z=0,settings={flags={food=true}},name='food'}
    for i = 1, 10000 do ids[i] = i end
    local mod = make_module({df={building={find=function() return pile end},
        item={find=function()
            visits=visits+1
            return {flags={forbid=true}}
        end}},dfhack={maps={getTileBlock=function() return {items=ids} end}}})
    assert(mod.GAME.stock(30) == nil and visits == 1200)
    ''')


@test("stale global walk groups cannot promote a closed or moving native gate tile")
def _():
    native_lua(r'''
    local gate = {getType=function() return 1 end,gate_flags={closed=true,closing=false,opening=false}}
    local field = {building_type={'Floodgate'}, tiletype={attrs={{shape=1}}},
                   tiletype_shape={'FLOOR'}, tile_building_occ={'Passable'}}
    local hook = {buildings={findAtTile=function() return gate end}, maps={
        isValidTilePos=function() return true end, getTileType=function() return 1 end,
        getTileFlags=function() return {hidden=false,flow_size=0}, {building=1} end,
        canWalkBetween=function() return true end}}
    local mod = make_module({df=field,dfhack=hook, xyz2pos=function(x,y,z) return {x=x,y=y,z=z} end})
    local p = {x=1,y=1,z=1}
    assert(mod.GAME.tile(p) == false and mod.GAME.walk(p,p) == true)
    gate.gate_flags.closed, gate.gate_flags.opening = false, true
    assert(mod.GAME.tile(p) == nil)
    gate.gate_flags.opening = false
    assert(mod.GAME.tile(p) == 'FLOOR')
    ''')


def site_discovery_timing():
    measure = native_lua(r'''
    local visits = 0
    local loc = {getType=function() visits=visits+1; return 1 end}
    local site = {buildings={}}
    for i = 1, 1800 do site.buildings[i] = loc end
    local mod = make_module({df={abstract_building_type={'TEMPLE'}},
        dfhack={world={getCurrentSite=function() return site end}}})
    mod.GAME.context = function() return 'site', false end
    return function(steps)
        local before = visits
        local out = mod.report(steps)
        return out.state, visits - before
    end
    ''')
    total, worst = 0, 0
    for count in range(1, 1001):
        started = perf_counter()
        state, visits = measure(10)
        spent = perf_counter() - started
        total, worst = total + spent, max(worst, spent)
        if state != "scanning":
            return state, visits, count, total, worst
        assert visits <= 10
    raise AssertionError("large site discovery did not finish")


@test("large site discovery resumes after bounded individual calls, including the final recheck")
def _():
    state, visits, count, _, worst = site_discovery_timing()
    assert count > 180
    assert state == "ready" and visits == 1800
    assert worst < 1.2, worst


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
