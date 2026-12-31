"""Tests of the gated yard's claims and its built perimeter."""

from pathlib import Path
from harness import finish, need_lua, test
from types import SimpleNamespace
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))


@test("F2 honors switch off, surface, caution, and the shared yearly allowance")
def traits():
    from planner import Memory, PLANNER_CONFIG
    from planner_core import TICKS_PER_YEAR
    from planner_walled_yards import off, offer

    s = {"civ_alert": False, "others_on_map": {"threats": []}, "walled_yards": {"court": True}}
    cfg = dict(PLANNER_CONFIG)
    ctx = SimpleNamespace(cfg=cfg, traits={"surface": 20, "caution": 50, "husbandry": 50, "agriculture": 39},
                          memory=Memory(), rules={}, now=250 * TICKS_PER_YEAR)
    picked = []
    offer(s, ctx, picked, [])
    assert not picked
    ctx.traits["caution"] = 49
    ctx.traits["surface"] = 19
    offer(s, ctx, picked, [])
    assert not picked
    ctx.traits["surface"] = 20
    cfg["walled_yards_on"] = False
    offer(s, ctx, picked, [])
    assert not picked and "walled_yards" not in ctx.memory.ext
    cfg["walled_yards_on"] = True
    s["walled_yards"]["year"] = 250
    offer(s, ctx, picked, [])
    assert not picked
    ctx.now += TICKS_PER_YEAR
    offer(s, ctx, picked, [])
    assert [p.action["kind"] for p in picked] == ["pen"]
    ctx.now += cfg["walled_yards_cooldown_ticks"]
    ctx.traits.update(caution=50, agriculture=40)
    offer(s, ctx, picked, [])
    assert [p.action["kind"] for p in picked] == ["pen", "plot"]
    s["walled_yards"].update(count=1, enabled=True)
    s["civ_alert"] = True
    ctx.cfg["walled_yards_on"] = False
    off(s, ctx, picked, [])
    assert picked[-1].action == {"type": "walled_yards", "enabled": False}
    s["walled_yards"]["enabled"] = False
    ctx.cfg["walled_yards_on"] = True
    offer(s, ctx, picked, [])
    assert picked[-1].action == {"type": "walled_yards", "enabled": True}


@test("F2 the road can refuse the yard and a planned wall cannot release a pen")
def yard():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua" / "ai-walled-yards.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local court = {x=20, y=20, z=10, r=4}
        local yard = layout(court, 1, 0, 'pen')
        local d = {year=250, yards={yard}}
        assert(available(d, 251) == yard)
        yard.done = true
        local p, allowed = available(d, 250)
        assert(not p and not allowed)
        p, allowed = available(d, 251)
        assert(not p and allowed)
        reqscript = function(name)
            assert(name == 'ai-util')
            return {site_get=function() return d end}
        end
        local obstruction = blocker()
        assert(obstruction(yard.x1, yard.y1, yard.z) == 'the walled yard')
        assert(not obstruction(yard.x1-1, yard.y1, yard.z))
        local function ground() return true end
        assert(fits(yard, ground))
        assert(not fits(yard, function(x,y,z)
            return not (x == yard.x2 and y == yard.y2 and z == yard.z)
        end))
        local states = {}
        local function read(x,y,z) return states[x .. ',' .. y] or 'clear' end
        local stage, cells = next_stage(yard, read)
        assert(stage == 'walls' and #cells > 0)
        for _, c in ipairs(cells) do states[c.x .. ',' .. c.y] = 'wall' end
        local last = cells[#cells]
        local k = last.x .. ',' .. last.y
        states[k] = 'planned_wall'
        assert(next_stage(yard, read) == 'walls')
        states[k] = 'wall'
        assert(next_stage(yard, read) == 'gate')
        local gate = yard.gate.x .. ',' .. yard.gate.y
        states[gate] = 'planned_gate'
        assert(next_stage(yard, read) == 'gate')
        states[gate] = 'gate'
        assert(next_stage(yard, read) == 'use')
        states[k] = 'clear'
        assert(next_stage(yard, read) == 'walls')
    """)


@test("F2 reserves exactly the yard and its single gate approach on the yard level")
def approach_claim():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua" / "ai-walled-yards.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local saved = {yards={}, enabled=false}
        reqscript = function(name)
            assert(name == 'ai-util')
            return {site_get=function() return saved end}
        end
        assert(#boxes() == 0 and not blocker())
        for _, dir in ipairs({{1,0},{0,1},{-1,0},{0,-1}}) do
            local p = layout({x=20,y=20,z=10,r=4}, dir[1],dir[2],'pen')
            saved.yards = {p}
            local x, y = p.approach.x, p.approach.y
            local area = boxes()
            assert(#area == 2, 'surface searches cannot see the gate approach')
            assert(area[1].x1 == p.x1 and area[1].y1 == p.y1 and area[1].x2 == p.x2 and area[1].y2 == p.y2)
            assert(area[1].z == p.z and area[2].z == p.z)
            assert(area[2].x1 == x and area[2].x2 == x and area[2].y1 == y and area[2].y2 == y)
            assert(#saved.yards == 1 and blocker()(x,y,p.z) and not blocker()(x,y,p.z+1))
        end
    """)


def gate_scenario(scenario):
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua" / "ai-walled-yards.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local p = layout({x=20,y=20,z=10,r=4}, 1,0,'pen')
        p.done = true
        local yards = {yards={p},year=250}
        local moves, folk = {}, {{x=p.x1+1,y=p.y1+1,z=p.z}}
        local gate = {id=7, door_flags={forbidden=false}}
        function gate:getType() return 1 end
        function gate:getBuildStage() return self.stage or 1 end
        function gate:getMaxBuildStage() return 1 end
        local at_gate, refuse_save = gate, false
        local function copy(t)
            if type(t) ~= 'table' then return t end
            local out = {}
            for k,v in pairs(t) do out[k]=copy(v) end
            return out
        end
        df = {building_type={Door=1}, global={cur_year=251},
              building={find=function(id) return at_gate and at_gate.id == id and at_gate or nil end}}
        function xyz2pos(x,y,z) return {x=x,y=y,z=z} end
        dfhack = {buildings={findAtTile=function(c)
            if c.x == p.gate.x and c.y == p.gate.y then return at_gate end
        end}}
        reqscript = function(name)
            if name == 'ai-builder' then return {
                citizen_positions=function() return folk end,
                tile_info=function(x,y)
                    if x == p.gate.x and y == p.gate.y then return {shape='FLOOR'} end
                    return {shape='WALL'}
                end,
            } end
            assert(name == 'ai-util')
            return {site_get=function() return copy(yards) end, site_put=function(_, d)
                        if refuse_save then return false end
                        yards = copy(d)
                        return true
                    end,
                    lock_door=function(b,on)
                        b.door_flags.forbidden = on
                        moves[#moves+1] = on
                        return true,true
                    end}
        end
        local gates = {entrances={{id=1,kind='surface'}},closed={[1]=true}}
    """ + scenario)


@test("F2 follows the surface gates, waits for a citizen, and keeps a preexisting lock")
def gate_follow():
    gate_scenario("""
        follow(gates)
        assert(#moves == 0)
        folk = {}
        follow(gates)
        assert(#moves == 1 and moves[1] and yards.yards[1].lock == 7)
        gates.closed = {}
        follow(gates)
        assert(#moves == 2 and not moves[2] and yards.yards[1].lock == nil)
        gate.door_flags.forbidden = true
        gates.closed = {[1]=true}
        follow(gates)
        gates.closed = {}
        follow(gates)
        assert(#moves == 2 and gate.door_flags.forbidden)
    """)


@test("F2 clears a stale saved lock and retries if the save is refused")
def stale_gate_lock():
    gate_scenario("""
        folk = {}
        local function last_lock() return yards.yards[1].lock end
        follow(gates)
        assert(last_lock() == 7 and gate.door_flags.forbidden)
        gates.closed = {}
        local replacement = setmetatable({id=99, door_flags={forbidden=false}}, {__index=gate})
        at_gate = replacement
        refuse_save = true
        assert(follow(gates), 'the watcher must retry a failed stale-lock save')
        assert(last_lock() == 7 and #moves == 1)
        refuse_save = false
        assert(not follow(gates) and last_lock() == nil)
        local zone = {name=p.name}
        assert(pen_ready(zone) and #moves == 1)

        gates.closed = {[1]=true}
        follow(gates)
        assert(last_lock() == 99 and replacement.door_flags.forbidden)
        gate.id, gate.door_flags.forbidden = 101, false
        at_gate = gate
        follow(gates)
        assert(last_lock() == 101 and gate.door_flags.forbidden)
        at_gate = nil
        assert(not follow(gates) and last_lock() == nil)
        replacement.stage, replacement.door_flags.forbidden = 0, false
        at_gate = replacement
        yards.yards[1].lock = 99
        assert(not follow(gates) and last_lock() == nil)
    """)


@test("F2 accounts for elevated citizens before locking and while holding its gate")
def elevated_citizens():
    gate_scenario("""
        local inside = folk[1]
        inside.z = p.z + 1
        follow(gates)
        assert(#moves == 0, 'a citizen above the yard needs the gate open')
        folk = {{x=inside.x,y=inside.y,z=p.z-1}, {x=inside.x,y=inside.y,z=p.z+6},
                {x=p.approach.x,y=p.approach.y,z=p.z+1}}
        follow(gates)
        assert(#moves == 1 and moves[1])
        inside.z = p.z + 5
        folk = {inside}
        follow(gates)
        assert(#moves == 2 and not moves[2] and yards.yards[1].lock == nil)
        assert(gates.closed[1])
    """)


@test("F2 the restored gate watcher manages a disabled yard and preserves its claims")
def reload_alarm():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    for name, file in (("YARD", "ai-walled-yards.lua"), ("WATCH", "ai-gates-watch-look.lua"), ("WAGON", "ai-wagon-way.lua")):
        lua.globals()[name] = (ROOT / "lua" / file).read_text(encoding="utf-8")
    lua.execute("""
        local function copy(t)
            if type(t) ~= 'table' then return t end
            local out = {}
            for k,v in pairs(t) do out[k]=copy(v) end
            return out
        end
        local function module(source, env)
            env = setmetatable(env or {}, {__index=_G})
            assert(load(source, 'fixture', 't', env))()
            return env
        end
        local yard = module(YARD)
        local p = yard.layout({x=20,y=20,z=10,r=4}, 1,0,'pen')
        local saved = {yards={p},year=250}
        local road = {on=true, path={{x=p.x1-2, y=p.y1+1, z=10}}}
        local wagon = module(WAGON)
        local folk = {{x=p.x1+1,y=p.y1+1,z=10}}
        local gate = {id=7,door_flags={forbidden=false}}
        local zone = {name=p.name, assigned_units={42}}
        local timer, refuse_open
        function gate:getType() return 1 end
        function gate:getBuildStage() return 1 end
        function gate:getMaxBuildStage() return 1 end
        df = {building_type={Door=1},global={cur_year=250,cur_year_tick=5}}
        function xyz2pos(x,y,z) return {x=x,y=y,z=z} end
        dfhack = {
            timeout=function(_,_,fn) timer=fn; return 1 end,
            timeout_active=function() return true end,
            buildings={findAtTile=function(c)
                if c.x == p.gate.x and c.y == p.gate.y and c.z == 10 then return gate end
            end},
        }
        local function site_get(key)
            if key == 'ai-overseer/wagon_way' then return copy(road) end
            assert(key == 'ai-overseer/walled-yards')
            return copy(saved)
        end
        local util = {abs_tick=function() return 5 end, site_get=site_get,
            site_put=function(key,d) assert(key == 'ai-overseer/walled-yards'); saved=copy(d); return true end,
            lock_door=function(b,on)
                if not on and refuse_open then return false,false end
                b.door_flags.forbidden = on
                return true,true
            end}
        reqscript = function(name)
            if name == 'ai-walled-yards' then return yard end
            if name == 'ai-builder' then return {
                site_get=site_get,
                citizen_positions=function() return folk end,
                court_data=function() return nil end,
                tile_info=function(x,y) return {shape=x==p.gate.x and y==p.gate.y and 'FLOOR' or 'WALL'} end,
            } end
            if name == 'ai-util' then return util end
            error(name)
        end
        local function watcher()
            local gates = {scanned=true,entrances={{id=8,kind='surface'}}}
            local w = module(WATCH, {GATES=gates, U=util, CHECK_TICKS=100, REOPEN_CHECKS=6,
                set_entrance=function(e,on) gates.closed[e.id] = on or nil end})
            w.check = function() end -- main fort gates retain the restored alarm
            assert(w.arm({closed={[8]=true},hold=true}).ok)
            return w
        end
        local w = watcher()
        assert(not gate.door_flags.forbidden)
        folk = {}
        timer()
        assert(gate.door_flags.forbidden and saved.yards[1].lock == 7) -- built door, zone still pending
        local result = yard.step({enabled=false,dry_run=true})
        assert(result.ok and result.changed and saved.enabled == nil)
        assert(yard.step({enabled=false}).ok and saved.enabled == false)
        assert(not yard.step({kind='pen'}).ok)
        assert(wagon.claimed(p.x1-1,p.y1,10) and not wagon.claimed(p.x1,p.y1,10))
        assert(yard.blocker()(p.x1,p.y1,10) and yard.blocker()(p.approach.x,p.approach.y,10))
        saved.yards[1].done = true -- an existing pen on the next load
        yard = module(YARD)
        wagon = module(WAGON)
        w = watcher()
        assert(gate.door_flags.forbidden and not yard.pen_ready(zone))
        folk = {{x=p.gate.x,y=p.gate.y,z=10}}
        timer()
        assert(not gate.door_flags.forbidden and not yard.pen_ready(zone) and zone.assigned_units[1] == 42)
        folk = {}
        timer()
        local resumed = yard.step({enabled=true})
        assert(resumed.ok and resumed.changed and gate.door_flags.forbidden and not yard.pen_ready(zone))
        folk = {{x=p.gate.x,y=p.gate.y,z=10}}
        timer()
        assert(not gate.door_flags.forbidden) -- a citizen inside takes precedence over this secondary gate
        folk = {}
        timer()
        assert(gate.door_flags.forbidden)
        refuse_open = true
        w.open_all()
        assert(gate.door_flags.forbidden and saved.yards[1].lock == 7)
        refuse_open = false
        timer()
        assert(not gate.door_flags.forbidden and saved.yards[1].lock == nil and yard.pen_ready(zone))
        assert(zone.assigned_units[1] == 42 and yard.blocker()(p.x2,p.y2,10))
        assert(wagon.claimed(p.x1-1,p.y1,10) and not wagon.claimed(p.x1,p.y1,10))
    """)


@test("F2 a refused completion save retries the same interior after reload")
def completion_save():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    source = (ROOT / "lua" / "ai-walled-yards.lua").read_text(encoding="utf-8")
    lua.execute("""
        local source = ...
        local function reload()
            local env = setmetatable({}, {__index=_G})
            assert(load(source, 'yard', 't', env))()
            return env
        end
        local function copy(t)
            if type(t) ~= 'table' then return t end
            local out = {}
            for k, v in pairs(t) do out[k] = copy(v) end
            return out
        end
        df = {building_type={Door=1, FarmPlot=2}, civzone_type={Pen=3}, global={cur_year=250}}
        function xyz2pos(x,y,z) return {x=x,y=y,z=z} end
        for _, kind in ipairs({'pen', 'plot'}) do
            local yard = reload()
            local p = yard.layout({x=20,y=20,z=10,r=4}, 1,0,kind)
            local saved = {yards={p},year=250}
            local gate = {id=7,door_flags={forbidden=false}}
            function gate:getType() return 1 end
            function gate:getBuildStage() return 1 end
            function gate:getMaxBuildStage() return 1 end
            local interior, writes, saves, refuse = nil, 0, 0, true
            dfhack = {buildings={
                findAtTile=function(c)
                    if c.x == p.gate.x and c.y == p.gate.y then return gate end
                    if kind == 'plot' then return interior end
                end,
                findCivzonesAt=function() return kind == 'pen' and {interior} or {} end,
            }}
            reqscript = function(name)
                if name == 'ai-util' then return {
                    site_get=function() return copy(saved) end,
                    site_put=function(_, d)
                        saves = saves + 1
                        if refuse then return false end
                        saved = copy(d)
                        return true
                    end,
                } end
                if name == 'ai-builder' then return {
                    court_data=function() return nil end,
                    tile_info=function(x,y) return {shape=x==p.gate.x and y==p.gate.y and 'FLOOR' or 'WALL'} end,
                    qf_try=function(mode, _, z, x, y, dry)
                        assert(mode == (kind == 'pen' and 'zone' or 'build') and z == p.z)
                        if not dry then
                            writes = writes + 1
                            assert(writes == 1)
                            interior = {name=p.name,type=3,x1=x,y1=y,x2=p.x2-1,y2=p.y2-1}
                            function interior:getType() return 2 end
                        end
                        return true
                    end,
                } end
                if name == 'ai-fire-deck' then return {boxes=function() return {} end} end
                error(name)
            end
            assert(yard.step({kind=kind,dry_run=true}).stage == 'use')
            assert(saves == 0 and writes == 0)
            local result = yard.step({kind=kind})
            assert(not result.ok and result.error:find('could not save'), result.error or 'false success')
            assert(saves == 1 and writes == 1 and not saved.yards[1].done)
            yard = reload()
            assert(yard.report().pending == kind and yard.blocker()(p.approach.x,p.approach.y,p.z))
            if kind == 'pen' then assert(not yard.pen_ready(interior)) end
            assert(not yard.step({kind=kind}).ok and saves == 2 and writes == 1)
            refuse = false
            assert(yard.step({kind=kind}).ok and saves == 3 and writes == 1)
            assert(yard.report().done[kind] and not yard.report().pending)
            if kind == 'pen' then assert(yard.pen_ready(interior)) end
        end
    """, source)


if __name__ == "__main__":
    finish()
