from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime


FIXTURE = r"""
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
function pos(x, y, z) return {x = x, y = y, z = z} end
function cell(x, y, z, text) return {x = x, y = y, z = z, text = text} end

fake = {
    tick = 10, state = {}, map = {}, buildings = {}, reads = {}, orders = {}, logs = {}, actions = {},
    checks = {}, answers = {}, saves = 0, loads = 0, homes = {[7] = true},
    parts = {break_ = true, overflow = true, drain = true}, lever = {ok = true},
    works = {}, sweeps = 0, mends = 0, sim = {},
}
local f = fake

function ground(x, y, z, tile)
    f.map[key(x, y, z)] = tile
end

function water(x, y, z, depth, material)
    ground(x, y, z, {shape = 'FLOOR', liquid = true, depth = depth, material = material})
end

function building(x, y, z, kind, complete, closed)
    local b = {
        getType = function() return kind end,
        getBuildStage = function() return complete and 1 or 0 end,
        getMaxBuildStage = function() return 1 end,
        gate_flags = {closed = closed},
    }
    f.buildings[key(x, y, z)] = b
    return b
end

function opened(o, x, y, z)
    local found
    for _, c in ipairs(o.open) do
        if c.x == x and c.y == y and c.z == z then
            assert(not found, 'duplicate open tile')
            found = c
        end
    end
    return found
end

function cistern(shaft)
    local p = {
        cistern = {x1 = 8, y1 = 8, x2 = 9, y2 = 9, z = 2},
        well = pos(8, 8, 3), floodgate = pos(10, 8), plug = pos(11, 8),
        tunnel_path = {pos(10, 8), pos(11, 8)}, water = pos(12, 8), lever = pos(7, 8, 3),
    }
    if shaft then p.shaft, p.intake_z = pos(10, 7), 4 end
    return p
end

function reserve()
    return {
        x = 20, y = 20, zb = 1, zr = 2, zw = 5,
        tunnel = {pos(23, 20), pos(24, 20)}, gate = pos(23, 20), plug = pos(24, 20),
        water = pos(25, 20), lever = pos(22, 20), stair = pos(22, 22),
        seal = pos(21, 23), land = {pos(22, 22), pos(22, 23)},
    }
end

function waterwork(kind)
    return {
        kind = kind, tiles = {pos(6, 6, 2), pos(7, 6, 2)},
        dig = {cell(6, 6, 2, 'h'), cell(7, 6, 2, 'd')},
        dig2 = {cell(6, 6, 2, 'd'), cell(8, 6, 2, 'i'), cell(9, 6, 2, 'j')},
        gate = pos(8, 6, 2), plug = pos(9, 6, 2), lever = pos(5, 5, 3), src = pos(10, 6, 2),
    }
end

function mist()
    local p = waterwork('mist')
    p.gate2 = pos(7, 6, 2)
    p.phases = {
        {name = 'first', cells = {cell(6, 6, 2, 'h'), cell(7, 6, 2, 's')}},
        {name = 'second', cells = {cell(6, 6, 2, 'F'), cell(8, 6, 2, 'F')}},
    }
    return p
end

local core = {
    check = function(o)
        f.checks[#f.checks + 1] = o
        local answer = f.answers[o.tag] or {ok = true, cases = {}}
        if type(answer) == 'string' then error(answer, 0) end
        return answer
    end,
    mend = function(o, r, may_wall)
        f.mends = f.mends + 1
        assert(may_wall == o.may_wall)
        return f.mend
    end,
    way_out = function(o, x, y, z) return x ~= f.blocked_x end,
    parts = function(o, r) return f.parts end,
    lever = function(o, r, at, home)
        assert(at == o.lever)
        f.lever_home = home(at.x, at.y, at.z)
        return f.lever
    end,
    sweep = function(tiles, read)
        f.sweeps = f.sweeps + 1
        if f.aquifer_probe then return f.aquifer_probe(tiles, read) end
        return {}
    end,
}

local B = {
    designate = function(cells, z, mode)
        f.orders[#f.orders + 1] = {cells = cells, z = z, mode = mode}
        return f.designation
    end,
    load_cistern = function()
        f.loads = f.loads + 1
        return f.cistern
    end,
    cistern_shut = function(dry_run)
        assert(dry_run == false)
        f.actions[#f.actions + 1] = {kind = 'cistern'}
    end,
    pull = function(id, dry_run)
        f.actions[#f.actions + 1] = {kind = 'reserve', id = id, flag = dry_run}
    end,
}
local W = {
    load_state = function() return {works = f.works} end,
    step = function(kind, opts) f.actions[#f.actions + 1] = {kind = kind, opts = opts} end,
}
local L = {load_state = function() return f.reserve end}

df = {building_floodgatest = {
    is_instance = function(_, b) return b:getType() == 'Floodgate' end,
}}
GAME = {
    B = function() return B end,
    W = function() return W end,
    L = function() return L end,
    core = function() return core end,
    sim = function() return f.sim end,
    T = function(x, y, z)
        local k = key(x, y, z)
        f.reads[k] = (f.reads[k] or 0) + 1
        return f.map[k]
    end,
    size = function() return 32, 32, 12 end,
    now = function() return f.tick end,
    group = function(x, y, z)
        local t = f.map[key(x, y, z)]
        return t and t.walk_group or 0
    end,
    homes = function() return f.homes end,
    building = function(x, y, z) return f.buildings[key(x, y, z)] end,
    load = function() return f.state end,
    save = function(d) f.state, f.saves = d, f.saves + 1 end,
    log = function(s) f.logs[#f.logs + 1] = s end,
}
"""


def run_lua(scenario: str) -> None:
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(FIXTURE)
    source = (ROOT / "lua" / "ai-water-safe-works.lua").read_text(encoding="utf-8")
    lua.execute(
        """
        local src, name = ...
        work = setmetatable({}, {__index = _G})
        assert(load(src, name, "t", work))()
        """,
        source,
        "@lua/ai-water-safe-works.lua",
    )
    lua.execute(scenario)


@test("cistern with a shaft opens the room, well and raised intake")
def _():
    run_lua("""
        water(12, 8, 4, 6)
        water(12, 8, 5, 4)
        water(12, 8, 6, 2)
        assert(work.ask('cistern', cistern(true)) == nil)
        local o = fake.checks[1]
        assert(o.sim == fake.sim and #o.open == 10)
        assert(opened(o, 9, 9, 2).shape == 'floor')
        assert(opened(o, 8, 8, 3).shape == 'fall' and opened(o, 8, 8, 3).mouth)
        assert(opened(o, 10, 7, 2).shape == 'floor')
        assert(opened(o, 10, 7, 3).shape == 'fall' and opened(o, 10, 7, 4).shape == 'fall')
        assert(opened(o, 11, 8, 4).shape == 'floor')
        assert(o.gates[1].name == 'its gate' and o.gates[1].x == 10 and o.gates[1].z == 4)
        assert(o.plug.x == 11 and o.plug.z == 4 and o.lever.z == 3)
        local s = o.sources[1]
        assert(#o.sources == 1 and s.x == 12 and s.y == 8 and s.z == 4 and s.top == 5 and s.units == 12)
    """)


@test("cistern without a shaft uses the room level and one finite source")
def _():
    run_lua("""
        water(12, 8, 2, 5)
        local o = assert(work.read_work('cistern', cistern(false), {}))
        assert(#o.open == 7 and not opened(o, 10, 7, 2))
        assert(opened(o, 10, 8, 2).shape == 'floor' and opened(o, 11, 8, 2).shape == 'floor')
        assert(#o.gates == 1 and o.gates[1].z == 2)
        assert(#o.sources == 1 and o.sources[1].top == 1 and o.sources[1].units == 5)
    """)


@test("reserve opens its lower room and the stair takes precedence over land")
def _():
    run_lua("""
        water(25, 20, 2, 7)
        local o = assert(work.read_work('reserve', reserve()))
        assert(opened(o, 18, 18, 1).shape == 'floor' and opened(o, 22, 22, 1).shape == 'floor')
        assert(opened(o, 23, 20, 2).shape == 'floor' and opened(o, 24, 20, 2).shape == 'floor')
        assert(opened(o, 21, 23, 2).shape == 'floor' and opened(o, 22, 23, 2).shape == 'floor')
        assert(opened(o, 22, 22, 2).shape == 'fall' and opened(o, 22, 22, 4).shape == 'fall')
        assert(not opened(o, 22, 22, 5))
        local mouth = opened(o, 20, 20, 5)
        assert(mouth.shape == 'fall' and mouth.mouth)
        assert(#o.gates == 1 and o.gates[1].x == 23 and o.gates[1].z == 2)
        assert(o.lever.z == 5 and o.plug.z == 2)
        assert(o.sources[1].x == 25 and o.sources[1].top == 1 and o.sources[1].units == 7)
        local p = reserve()
        p.land = pos(22, 23)
        o = assert(work.read_work('reserve', p))
        assert(opened(o, 22, 23, 2).shape == 'floor')
        p.zb, p.land, p.seal = nil, nil, nil
        assert(opened(assert(work.read_work('reserve', p)), 18, 18, 2).shape == 'floor')
    """)


@test("irrigation keeps a stuck gate open, adds aquifers and shares the waterworks overlays")
def _():
    run_lua("""
        water(10, 6, 2, 7)
        ground(6, 7, 2, {shape = 'WALL', aquifer = true})
        ground(7, 7, 2, {shape = 'FLOOR', aquifer = true})
        fake.aquifer_probe = function(tiles, read)
            assert(#tiles == 4 and read(6, 7, 2) == 'aquifer' and read(7, 7, 2) == nil)
            return {{x = 6, y = 6, z = 2, top = 2}}
        end
        local p = waterwork('irrigation')
        local o = assert(work.read_work('irrigation', p))
        assert(o.grace == nil and #o.gates == 1 and o.gates[1].x == 8)
        assert(opened(o, 6, 6, 2).shape == 'fall' and opened(o, 7, 6, 2).shape == 'floor')
        assert(opened(o, 8, 6, 2).shape == 'fall' and opened(o, 9, 6, 2).shape == 'floor')
        assert(#o.sources == 2 and o.sources[1].units == 7 and o.sources[2].x == 6)
        fake.aquifer_probe = nil
        p.lifts = setmetatable({}, {__index = function() error('lifts read') end})
        local pump = assert(work.read_work('pump', p))
        assert(pump.pumps == nil and #pump.sources == 1)
        p.river, p.pressure_top = p.src, 6
        p.src = nil
        local moat = assert(work.read_work('moat', p))
        assert(moat.sources[1].top == 6 and moat.splash == 4)
    """)


@test("mist sets its two gates in order and gives the watcher one hundred steps")
def _():
    run_lua("""
        water(10, 6, 2, 4, 'BROOK')
        local o = assert(work.read_work('mist', mist()))
        assert(o.grace == 100)
        assert(#o.gates == 2 and o.gates[1].name == 'gate A' and o.gates[1].x == 7)
        assert(o.gates[2].name == 'gate B' and o.gates[2].x == 8)
        assert(opened(o, 6, 6, 2).shape == 'fall' and opened(o, 7, 6, 2).shape == 'floor')
        assert(opened(o, 8, 6, 2).shape == 'floor' and opened(o, 9, 6, 2).shape == 'floor')
        assert(#o.sources == 1 and o.sources[1].x == 10 and o.sources[1].top == 1 and o.sources[1].units == nil)
    """)


@test("source bodies count connected water and refresh on the next tick")
def _():
    run_lua("""
        local src = pos(12, 8, 2)
        water(12, 8, 2, 3)
        water(13, 8, 2, 4)
        water(13, 8, 3)
        water(13, 9, 4, 7)
        ground(13, 8, 4, {shape = 'EMPTY', liquid = true, depth = 7, magma = true})
        local result = work.body(src)
        assert(result.top == 3 and result.units == 14 and result.endless == false)
        water(13, 8, 3, 7, 'RIVER')
        assert(work.body(src).endless == false and fake.reads['13,8,3'] == 1)
        fake.tick = fake.tick + 1
        result = work.body(src)
        assert(result.endless and result.top == 3 and result.units == 14)
        local o = assert(work.read_work('cistern', cistern(false)))
        assert(o.sources[1].top == 2 and o.sources[1].units == nil)
    """)


@test("dry sources and bodies with ice have unknown units")
def _():
    run_lua("""
        local src = pos(12, 8, 2)
        local function check(body_top, source_top)
            local result = work.body(src)
            assert(result.endless and result.top == body_top)
            local o = assert(work.read_work('cistern', cistern(false)))
            assert(o.sources[1].units == nil and o.sources[1].top == source_top)
        end

        ground(12, 8, 2, {shape = 'FLOOR', liquid = true, depth = 0})
        water(12, 8, 4, 5)
        check(2, 1)

        fake.tick = fake.tick + 1
        ground(12, 8, 2, {shape = 'WALL', material = 'FROZEN_LIQUID'})
        ground(12, 8, 3, {shape = 'WALL', material = 'FROZEN_LIQUID'})
        check(4, 3)

        fake.tick = fake.tick + 1
        water(12, 8, 2, 5)
        ground(12, 8, 4, {shape = 'EMPTY', material = 'FROZEN_LIQUID', depth = 0})
        check(4, 3)
    """)


@test("map reads classify sinks, water, buildings and home tiles for the core")
def _():
    run_lua("""
        ground(0, 4, 2, {shape = 'EMPTY'})
        ground(0, 5, 2, {shape = 'WALL'})
        ground(4, 4, 2, {shape = 'FLOOR', walk_group = 7, outside = true})
        ground(4, 5, 2, {shape = 'FLOOR', walk_group = 7})
        for x = 5, 9 do ground(x, 4, 2, {shape = 'FLOOR'}) end
        water(10, 6, 2, 7)
        water(11, 6, 2, 7)
        building(5, 4, 2, 'Floodgate', true, false)
        building(6, 4, 2, 'Door', true, true)
        building(7, 4, 2, 'Bridge', true, false)
        building(8, 4, 2, 'Bridge', false, false)
        fake.blocked_x = 9
        local o = assert(work.read_work('irrigation', waterwork('irrigation')))
        local class, sink = o.tile(-1, 4, 2)
        assert(class == 1 and sink)
        class, sink = o.tile(0, 4, 2)
        assert(class == 1 and sink)
        class, sink = o.tile(0, 5, 2)
        assert(class == 0 and not sink)
        assert(o.tile(1, 1, 1) == 0)
        assert(o.tile(10, 6, 2) == 1 and o.tile(11, 6, 2) == 0)
        assert(o.tile(5, 4, 2) == 1 and o.tile(6, 4, 2) == 1)
        assert(o.tile(7, 4, 2) == 1 and o.tile(8, 4, 2) == 1)
        assert(o.dwarf(4, 4, 2) == 'out' and o.dwarf(4, 5, 2) == 'in')
        assert(not o.may_wall(5, 4, 2) and not o.may_wall(9, 4, 2))
        assert(fake.reads['4,4,2'] == 1 and fake.reads['10,6,2'] == 1)
        ground(9, 5, 2, {shape = 'FLOOR'})
        fake.blocked_x = nil
        assert(o.may_wall(9, 5, 2))
    """)


@test("a pass tells the missing niceties and saves no change for the tick alone")
def _():
    run_lua("""
        fake.parts, fake.lever = {}, {ok = false}
        local p = waterwork('irrigation')
        local why, extra = work.ask('irrigation', p)
        assert(why == nil and extra.result.ok and extra.lever.ok == false and extra.parts)
        local report = work.report()
        local entry = report.works.irrigation
        assert(report.on and report.todo == nil)
        assert(entry.ok and entry.why == nil and entry.case == nil and entry.walls == 0)
        assert(entry.words == 'no pressure break; no overflow; no drain; lever not reached')
        assert(fake.state.works.irrigation.at == fake.tick and fake.saves == 1 and #fake.logs == 1)
        work.ask('irrigation', p)
        assert(#fake.checks == 1)
        fake.tick = fake.tick + 1
        work.ask('irrigation', p)
        assert(#fake.checks == 2 and fake.saves == 1 and #fake.logs == 1)
    """)


@test("the same tick rechecks a different plan or a moved plug or gate")
def _():
    run_lua("""
        local p = waterwork('irrigation')
        work.ask('irrigation', p)
        p = waterwork('irrigation')
        fake.answers.irrigation = {ok = false, why = 'unsafe irrigation', cases = {}}
        assert(work.ask('irrigation', p) == 'the water check: unsafe irrigation: the work stays dry')
        assert(#fake.checks == 2)
        p.plug = pos(9, 6, 2)
        work.ask('irrigation', p)
        assert(#fake.checks == 2)

        local count = #fake.checks
        for _, field in ipairs({'plug', 'gate'}) do
            for _, axis in ipairs({'x', 'y', 'z'}) do
                p[field][axis] = p[field][axis] + 1
                work.ask('irrigation', p)
                count = count + 1
                assert(#fake.checks == count)
                local o = fake.checks[count]
                local at = field == 'plug' and o.plug or o.gates[1]
                assert(at[axis] == p[field][axis])
            end
        end

        local m = mist()
        work.ask('mist', m)
        m.gate2.x = m.gate2.x + 1
        work.ask('mist', m)
        assert(#fake.checks == count + 2 and fake.checks[count + 2].gates[1].x == m.gate2.x)

        local c = cistern(true)
        work.ask('cistern', c)
        c.floodgate.y = c.floodgate.y + 1
        work.ask('cistern', c)
        assert(#fake.checks == count + 4 and fake.checks[count + 4].gates[1].y == c.floodgate.y)
        c.intake_z = c.intake_z + 1
        work.ask('cistern', c)
        assert(#fake.checks == count + 5 and fake.checks[count + 5].gates[1].z == c.intake_z)
    """)


@test("a failed check orders the mend once, retries after seven days and stops after twenty-eight")
def _():
    run_lua("""
        local p = waterwork('moat')
        local at = pos(12, 12, 2)
        ground(at.x, at.y, at.z, {shape = 'FLOOR'})
        fake.answers.moat = {ok = false, why = 'dwarves get wet', case = 'gate stuck', at = at, cases = {}}
        fake.mend = {kind = 'plug', walls = {at}, result = {ok = true, cases = {}}}
        local waiting = 'the water check: dwarves get wet; a wall is being built at 12 12 2'
        assert(work.ask('moat', p, {dry_run = true}) == waiting)
        assert(#fake.orders == 0 and fake.saves == 0 and #fake.logs == 0)
        local why, extra = work.ask('moat', p)
        assert(why == waiting and extra.mend == fake.mend)
        assert(#fake.checks == 1 and #fake.orders == 1)
        local order = fake.orders[1]
        assert(order.mode == 'build' and order.z == 2 and #order.cells == 1)
        assert(order.cells[1].x == 12 and order.cells[1].y == 12 and order.cells[1].text == 'Cw')
        local start = fake.tick
        local entry = fake.state.works.moat
        assert(entry.wall_from == start and entry.at_tile.x == 12 and entry.case == 'gate stuck')
        assert(work.ask('moat', p) == waiting and #fake.orders == 1 and fake.saves == 1)
        fake.tick = start + 7 * 1200 - 1
        assert(work.ask('moat', p) == waiting and #fake.orders == 1)
        fake.tick = fake.tick + 1
        assert(work.ask('moat', p, {dry_run = true}) == waiting and #fake.orders == 1)
        assert(work.ask('moat', p) == waiting and #fake.orders == 2 and #fake.logs == 1)
        fake.tick = start + 28 * 1200
        assert(work.ask('moat', p) == 'the water check: dwarves get wet: the work stays dry')
        assert(#fake.orders == 2 and #fake.logs == 2 and work.report().works.moat.walls == 1)
    """)


@test("a refused wall starts the twenty-eight-day clock and is retried after seven days")
def _():
    run_lua("""
        local p, at = waterwork('moat'), pos(12, 12, 2)
        ground(at.x, at.y, at.z, {shape = 'FLOOR'})
        fake.answers.moat = {ok = false, why = 'dwarves get wet', cases = {}}
        fake.mend = {kind = 'plug', walls = {at}, result = {ok = true, cases = {}}}
        fake.designation = {ok = false}
        local waiting = 'the water check: dwarves get wet; a wall is being built at 12 12 2'
        local start = fake.tick
        assert(work.ask('moat', p) == waiting)
        assert(#fake.orders == 1 and fake.state.works.moat.wall_from == start)
        fake.tick = start + 7 * 1200 - 1
        assert(work.ask('moat', p) == waiting and #fake.orders == 1)
        fake.tick = fake.tick + 1
        assert(work.ask('moat', p) == waiting and #fake.orders == 2)
        assert(fake.state.works.moat.wall_from == start)
        fake.tick = start + 28 * 1200
        assert(work.ask('moat', p) == 'the water check: dwarves get wet: the work stays dry')
        assert(#fake.orders == 2)
    """)


@test("a broken check lets drinking water through and refuses a moat")
def _():
    run_lua("""
        fake.answers.cistern, fake.answers.reserve, fake.answers.moat = 'cannot simulate', 'cannot simulate', 'cannot simulate'
        local why, extra = work.ask('cistern', cistern(false), {thirst = true})
        assert(why == nil and extra.broken == 'cannot simulate')
        why, extra = work.ask('reserve', reserve())
        assert(why == nil and extra.broken == 'cannot simulate')
        why, extra = work.ask('moat', waterwork('moat'))
        assert(why == 'the water check broke: cannot simulate' and extra.broken == 'cannot simulate')
        local report = work.report()
        assert(report.works.cistern.broken == 'cannot simulate' and not report.works.cistern.ok)
        assert(report.works.reserve.broken == 'cannot simulate' and report.works.moat.broken == 'cannot simulate')
    """)


@test("ask catches errors outside the check and returns their details")
def _():
    run_lua("""
        local load = GAME.load
        GAME.load = function() error('site unavailable', 0) end
        local why, extra = work.ask('cistern', cistern(false))
        assert(why == nil and extra.broken == 'site unavailable')
        why, extra = work.ask('reserve', reserve())
        assert(why == nil and extra.broken == 'site unavailable')
        why, extra = work.ask('moat', waterwork('moat'))
        assert(why == 'the water check broke: site unavailable' and extra.broken == 'site unavailable')
        assert(#fake.checks == 0)

        GAME.load = load
        GAME.save = function()
            error(setmetatable({}, {__tostring = function() error('cannot print', 0) end}), 0)
        end
        why, extra = work.ask('moat', waterwork('moat'))
        assert(#fake.checks == 1)
        assert(why == 'the water check broke: unknown error' and extra.broken == 'unknown error')
    """)


@test("a core error result without cases never orders repairs or shuts standing gates")
def _():
    run_lua("""
        local p, m = cistern(false), waterwork('moat')
        local broken = {ok = false, why = 'the check broke: cannot simulate'}
        fake.answers.cistern, fake.answers.moat = broken, broken
        local why, extra = work.ask('cistern', p, {dry_run = true})
        assert(why == nil and extra.broken == 'cannot simulate')
        why, extra = work.ask('moat', m, {dry_run = true})
        assert(why == 'the water check broke: cannot simulate' and extra.broken == 'cannot simulate')
        assert(fake.mends == 0 and #fake.orders == 0 and fake.saves == 0)

        local cistern_gate = building(10, 8, 2, 'Floodgate', true, false)
        local moat_gate = building(8, 6, 2, 'Floodgate', true, false)
        fake.cistern = {stage = 'well', plan = p}
        fake.works = {{stage = 'filling', plan = m}}
        assert(work.standing({}) == 'cistern' and work.standing({}) == 'moat')
        assert(#fake.actions == 0 and not cistern_gate.gate_flags.closed and not moat_gate.gate_flags.closed)
        local report = work.report()
        for _, kind in ipairs({'cistern', 'moat'}) do
            local entry = report.works[kind]
            assert(entry.standing and not entry.ok and not entry.shut and entry.broken == 'cannot simulate')
            assert(entry.why == 'the water check broke: cannot simulate')
        end
    """)


@test("the switch persists live changes and skips checking and discovery while off")
def _():
    run_lua("""
        assert(work.mode().on)
        local dry = work.set({on = false}, true)
        assert(dry.ok and dry.dry_run and dry.water_safe.on == false)
        assert(work.mode().on and fake.saves == 0)
        local live = work.set({on = false})
        assert(live.ok and live.dry_run == nil and fake.state.on == false and fake.saves == 1)
        assert(work.ask('moat', nil) == nil and work.standing({}) == nil)
        assert(#fake.checks == 0 and fake.sweeps == 0 and fake.loads == 0)
        work.begin()
        assert(work.report().on == false and work.report().todo == nil)
    """)


@test("standing checks one work per call and shuts only open gates of failed works")
def _():
    run_lua("""
        fake.cistern = {stage = 'well', plan = cistern(true)}
        fake.reserve = {stage = 'unwall', plan = reserve(), lever_id = 42}
        fake.works = {
            {stage = 'held', plan = mist()},
            {stage = 'planned', kind = 'moat', plan = waterwork('moat')},
        }
        local cistern_gate = building(10, 8, 4, 'Floodgate', true, false)
        building(23, 20, 2, 'Floodgate', true, false)
        building(7, 6, 2, 'Floodgate', true, true)
        building(8, 6, 2, 'Floodgate', true, false)
        fake.answers.cistern = {ok = false, why = 'unsafe cistern', cases = {}}
        fake.answers.mist = {ok = false, why = 'unsafe mist', case = 'gate A stuck', cases = {}}
        assert(work.report().todo == nil)
        assert(work.standing({}) == 'cistern' and #fake.checks == 1 and work.report().todo == 2)
        assert(#fake.actions == 1 and fake.actions[1].kind == 'cistern')
        assert(work.standing({}) == 'reserve' and #fake.actions == 1 and work.report().todo == 1)
        assert(work.standing({}) == 'mist' and #fake.actions == 2 and work.report().todo == 0)
        assert(fake.actions[2].kind == 'mist' and fake.actions[2].opts.shut)
        assert(fake.actions[2].opts.why == 'the water check: unsafe mist')
        assert(work.standing({}) == nil and #fake.checks == 3 and fake.loads == 1)
        assert(#fake.orders == 0 and fake.mends == 0)
        local report = work.report()
        assert(report.works.cistern.standing and report.works.cistern.shut)
        assert(report.works.reserve.standing and report.works.reserve.ok and report.works.reserve.shut == nil)
        assert(report.works.mist.case == 'gate A stuck' and report.works.mist.shut)

        cistern_gate.gate_flags.closed = true
        fake.answers.reserve = {ok = false, why = 'unsafe reserve', cases = {}}
        work.begin()
        assert(work.report().todo == nil and work.standing({}) == 'cistern' and #fake.actions == 2)
        assert(work.standing({}) == 'reserve' and #fake.actions == 3)
        assert(fake.actions[3].kind == 'reserve' and fake.actions[3].id == 42 and fake.actions[3].flag == true)
    """)


@test("standing irrigation is checked and reported while its gate stays shut")
def _():
    run_lua("""
        fake.works = {{stage = 'drying', plan = waterwork('irrigation')}}
        local gate = building(8, 6, 2, 'Floodgate', true, true)
        fake.answers.irrigation = {ok = false, why = 'unsafe irrigation', cases = {}}
        assert(work.standing({}) == 'irrigation' and #fake.checks == 1)
        assert(work.standing({}) == nil and #fake.actions == 0 and gate.gate_flags.closed)
        local entry = work.report().works.irrigation
        assert(entry.standing and not entry.ok and not entry.shut)
        assert(entry.why == 'the water check: unsafe irrigation')
        assert(fake.logs[1] == 'irrigation: the water check: unsafe irrigation')
    """)


@test("junk plans name missing fields and never reach the core check")
def _():
    run_lua("""
        local o, why = work.read_work('cistern', {})
        assert(o == nil and why:find('cistern', 1, true))
        local p = reserve()
        p.tunnel = {}
        o, why = work.read_work('reserve', p)
        assert(o == nil and why:find('tunnel', 1, true))
        p = mist()
        p.phases[1].cells[1].z = nil
        o, why = work.read_work('mist', p)
        assert(o == nil and why:find('phase.cells.z', 1, true))
        assert(work.ask('cistern', {}) == nil)
        assert(work.ask('irrigation', {}) == 'the water check broke: missing or invalid tiles')
        assert(#fake.checks == 0 and #fake.orders == 0 and work.report().works.irrigation.broken)
    """)


if __name__ == "__main__":
    sys.exit(finish())
