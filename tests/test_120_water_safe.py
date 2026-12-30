from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime


def run(script):
    lua = LuaRuntime()
    load_module = lua.eval(
        """function(src, name)
            local env = setmetatable({}, {__index = _G})
            assert(load(src, name, "t", env))()
            return env
        end"""
    )
    for name, filename in (("water", "ai-watersim.lua"), ("safe", "ai-water-safe.lua")):
        path = ROOT / "lua" / filename
        lua.globals()[name] = load_module(path.read_text(encoding="utf-8"), "@" + filename)
    lua.execute(
        """
        function p(x, y, z)
            return {x = x, y = y, z = z}
        end

        function world()
            local map, ground, sinks = {}, {}, {}
            return {
                sim = water, open = {}, sources = {}, gates = {},
                map = map, ground = ground, sinks = sinks,
                tile = function(x, y, z)
                    local k = water.key(x, y, z)
                    return map[k] or water.SOLID, sinks[k]
                end,
                dwarf = function(x, y, z) return ground[water.key(x, y, z)] end,
            }
        end

        function dig(o, x, y, z, shape)
            local tile = p(x, y, z)
            tile.shape = shape or "floor"
            o.open[#o.open + 1] = tile
            return tile
        end

        function ground(o, x, y, z, class)
            local k = water.key(x, y, z)
            o.map[k], o.ground[k] = class or water.FLOOR, "in"
        end

        function source(o, x, y, z, top, units)
            local tile = p(x, y, z)
            tile.top, tile.units = top, units
            o.sources[#o.sources + 1] = tile
        end

        function shaft(o)
            dig(o, 50, 50, 10)
            for z = 11, 13 do dig(o, 50, 50, z, "fall") end
            source(o, 50, 50, 13, 12)
        end

        function gate(o, x, name)
            local tile = p(x, 50, 10)
            tile.name = name
            o.gates[#o.gates + 1] = tile
        end

        function observe(o, watch)
            local current
            o.sim = setmetatable({new = function(opts)
                current = water.new(opts)
                return current
            end}, {__index = water})
            o.pause = function() watch(current) end
        end

        function scripted(o, step)
            o.sim = setmetatable({new = function(opts)
                local s = water.new(opts)
                function s:step()
                    self.steps = self.steps + 1
                    step(self)
                end
                return s
            end}, {__index = water})
        end

        function astray()
            local o = world()
            shaft(o)
            for x = 51, 56 do dig(o, x, 50, 10) end
            dig(o, 54, 51, 10)
            for y = 52, 56 do ground(o, 54, y, 10) end
            return o
        end
        """
    )
    lua.execute(script)


@test("a stuck gate below a straight shaft floods the hall")
def _():
    run("""
        local o = world()
        shaft(o)
        dig(o, 51, 50, 10)
        gate(o, 51, "sluice")
        ground(o, 52, 50, 10)
        ground(o, 53, 50, 10)
        o.grace = 0
        local r = safe.check(o)
        assert(not r.ok and r.case == "stuck sluice", r.why)
        assert(r.at.x >= 52 and r.at.x <= 53 and r.at.y == 50 and r.at.z == 10)
        assert(r.why:match("with sluice stuck open$"))
        assert(#r.cases == 3 and r.cases[1].name == "shut" and r.cases[1].ok)
        assert(r.cases[2].name == "open" and r.cases[2].ok)
        assert(r.cases[3].name == r.case and not r.cases[3].ok)
    """)


@test("a full closed room stays clear of the hall")
def _():
    run("""
        local o, peak = world(), 0
        shaft(o)
        dig(o, 51, 50, 10)
        dig(o, 51, 51, 10)
        ground(o, 54, 50, 10)
        observe(o, function(s) peak = math.max(peak, s:depth(51, 51, 10)) end)
        local r = safe.check(o)
        assert(r.ok and r.out == nil and #r.cases == 1, r.why)
        assert(peak == 7 and r.cases[1].settled)
    """)


@test("a diagonal breaks pressure to a well mouth that a straight passage floods")
def _():
    run("""
        local o, peak = world(), 0
        shaft(o)
        dig(o, 51, 51, 10)
        dig(o, 52, 51, 10)
        dig(o, 52, 51, 11, "fall").mouth = true
        ground(o, 52, 51, 11, water.FALL)
        observe(o, function(s) peak = math.max(peak, s:depth(52, 51, 11)) end)
        local r = safe.check(o)
        assert(r.ok and peak == 0, r.why)
        dig(o, 51, 50, 10)
        r = safe.check(o)
        assert(not r.ok and r.case == "open", r.why)
        assert(r.at.x == 52 and r.at.y == 51 and r.at.z == 11 and peak >= 4)
    """)


@test("pressure rises through the far side of a U-bend")
def _():
    run("""
        local o = world()
        shaft(o)
        dig(o, 51, 50, 10)
        dig(o, 52, 50, 10)
        dig(o, 52, 50, 11, "fall")
        dig(o, 52, 50, 12, "fall")
        ground(o, 53, 50, 12)
        local r = safe.check(o)
        assert(not r.ok and r.at.x == 53 and r.at.z == 12, r.why)
    """)


@test("either of two gates holds after grace but a single stuck gate cannot")
def _():
    run("""
        local o = world()
        shaft(o)
        for x = 51, 56 do dig(o, x, 50, 10) end
        gate(o, 53, "inner")
        gate(o, 55, "outer")
        ground(o, 57, 50, 10)
        o.grace = 1
        local r = safe.check(o)
        assert(r.ok and #r.cases == 4, r.why)
        assert(r.cases[3].name == "stuck inner" and r.cases[4].name == "stuck outer")
        o.gates[2] = nil
        r = safe.check(o)
        assert(not r.ok and r.case == "stuck inner" and r.at.x == 57, r.why)
    """)


@test("edge overflow keeps the hall dry until it is blocked")
def _():
    run("""
        local o = world()
        source(o, 50, 1, 10, 11)
        dig(o, 50, 0, 10)
        o.sinks[water.key(50, 0, 10)] = true
        o.overflow = {p(50, 0, 10)}
        dig(o, 50, 1, 11, "fall")
        ground(o, 51, 1, 11)
        local r = safe.check(o)
        assert(not r.ok and r.case == "overflow blocked", r.why)
        assert(r.cases[1].name == "open" and r.cases[1].ok and r.cases[1].wet == 0)
        assert(r.why:match("with its overflow blocked$"))
        local parts = safe.parts(o, r)
        assert(parts.overflow and parts.drain and parts.gate == 0)
    """)


@test("a finite pond spreads safely into a large room")
def _():
    run("""
        local o, added = world(), 0
        source(o, 50, 50, 10, 10, 20)
        for y = 43, 57 do
            for x = 43, 57 do
                ground(o, x, y, 10)
                if math.abs(x - 50) <= 2 and math.abs(y - 50) <= 2 then dig(o, x, y, 10) end
            end
        end
        observe(o, function(s) added = s.added end)
        local r = safe.check(o)
        assert(r.ok and r.cases[1].settled, r.why)
        assert(added >= 20 and added < 34)
    """)


@test("mend plugs a stray dig at the corridor dead end when walling is allowed")
def _():
    run("""
        local o = astray()
        o.walls = {p(60, 60, 10)}
        local r = safe.check(o)
        assert(not r.ok and r.case == "open", r.why)
        assert(r.out.x == 54 and r.out.y == 52 and r.out.z == 10)
        local patch = safe.mend(o, r, function(x, y, z) return safe.way_out(o, x, y, z) end)
        assert(patch and patch.kind == "plug" and patch.result.ok)
        assert(#patch.walls == 2 and #o.walls == 1)
        assert(patch.walls[2].x == 54 and patch.walls[2].y == 52 and patch.walls[2].z == 10)
        local refused, why = safe.mend(o, r, function() return false end)
        assert(refused == nil and type(why) == "string")
    """)


@test("walling a corridor is harmless at its dead end and cuts it in the middle")
def _():
    run("""
        local o = world()
        for x = 40, 44 do ground(o, x, 50, 10) end
        assert(not safe.way_out(o, 42, 50, 10))
        assert(safe.way_out(o, 44, 50, 10))
    """)


@test("a dry lever can be reached by a walk to the main stair")
def _():
    run("""
        local o = world()
        ground(o, 30, 30, 10)
        ground(o, 31, 30, 10)
        ground(o, 31, 30, 11, water.FALL)
        local r = safe.check(o)
        local lever = safe.lever(o, r, p(30, 30, 10), function(x, y, z)
            return x == 31 and y == 30 and z == 11
        end)
        assert(lever.ok, lever.why)
    """)


@test("a flooded hall cuts a dry lever off from the fort")
def _():
    run("""
        local o = world()
        for x = 20, 80 do ground(o, x, 52, 10) end
        shaft(o)
        dig(o, 50, 51, 10)
        local function home(x, y, z) return x == 79 and y == 52 and z == 10 end
        local at = p(21, 52, 10)
        assert(safe.lever(o, {deepest = {}}, at, home).ok)
        local r = safe.check(o)
        assert(not r.ok and r.at.y == 52, r.why)
        local lever = safe.lever(o, r, at, home)
        assert(not lever.ok and lever.why == "its lever can't be reached with the water in")
    """)


@test("sweep makes one slow source per tile beside or under an aquifer")
def _():
    run("""
        local o = world()
        local aquifer = {
            [water.key(49, 50, 10)] = true,
            [water.key(50, 50, 11)] = true,
            [water.key(60, 60, 11)] = true,
            [water.key(71, 71, 10)] = true,
            [water.key(80, 80, 9)] = true,
        }
        local sources = safe.sweep({p(50, 50, 10), p(50, 50, 10), p(60, 60, 10), p(70, 70, 10), p(80, 80, 10)},
            function(x, y, z) return aquifer[water.key(x, y, z)] and "aquifer" end)
        assert(#sources == 2 and sources[1].x == 50 and sources[2].x == 60)
        for _, s in ipairs(sources) do
            assert(s.top == s.z - 1 and s.rate == 0.1)
        end
        o.sources, o.steps = sources, 20
        local added = 0
        observe(o, function(s) added = s.added end)
        assert(safe.check(o).ok)
        assert(added >= 2 and added <= 4)
    """)


@test("parts detects a corner-only join and a source top at the height of the work")
def _():
    run("""
        local o = world()
        source(o, 50, 50, 10, 12)
        dig(o, 50, 50, 10)
        dig(o, 51, 51, 10)
        assert(safe.parts(o, safe.check(o)).break_)
        dig(o, 51, 50, 10)
        assert(not safe.parts(o, safe.check(o)).break_)
        o.sources[1].top = 10
        assert(safe.parts(o, safe.check(o)).break_)
    """)


@test("check, mend, and lever report broken inputs without throwing")
def _():
    run("""
        for _, f in ipairs({safe.check, safe.mend, safe.lever}) do
            for _, junk in ipairs({{}, 42, false}) do
                local r = f(junk)
                assert(r.ok == false and r.why:match("^the check broke: "))
            end
            local r = f(nil)
            assert(r.ok == false and r.why:match("^the check broke: "))
        end
    """)


@test("repeating the same check gives the same report")
def _():
    run("""
        local function equal(a, b)
            if type(a) ~= type(b) then return false end
            if type(a) ~= "table" then return a == b end
            for k, value in pairs(a) do if not equal(value, b[k]) then return false end end
            for k in pairs(b) do if a[k] == nil then return false end end
            return true
        end
        local o = astray()
        local a, b = safe.check(o), safe.check(o)
        assert(not a.ok and a.out and next(a.deepest))
        assert(equal(a, b))
    """)


@test("500 finite units keep a 150-tile tunnel unsettled as the front advances")
def _():
    run("""
        local o = world()
        for x = 40, 189 do dig(o, x, 50, 10) end
        ground(o, 190, 50, 10)
        o.deep = 3
        local function key(x) return water.key(x, 50, 10) end
        scripted(o, function(s)
            if s.steps == 1 then
                for x = 40, 110 do s:put(key(x), 7) end
                s:put(key(111), 3)
                s.added = 500
            elseif s.steps % 20 == 0 then
                local x = 111 + s.steps // 20
                s:put(key(x - 1), 0)
                s:put(key(x), 3)
            end
        end)
        o.steps = 1400
        local r = safe.check(o)
        assert(r.ok and r.out == nil and r.cases[1].steps == 1400 and not r.cases[1].settled, r.why)
        o.steps = nil
        r = safe.check(o)
        assert(not r.ok and r.at and r.at.x == 190 and r.cases[1].steps == 1580, r.why)
    """)


@test("slow aquifers keep the case unsettled while they can add water")
def _():
    run("""
        local o = world()
        o.steps = 100
        source(o, 50, 50, 10)
        o.sources[1].rate = 0.07
        local r = safe.check(o)
        assert(r.ok and not r.cases[1].settled, r.why)
        o.sources[1].rate = 0.005
        r = safe.check(o)
        assert(r.ok and not r.cases[1].settled, r.why)
        o.sources[1].rate, o.steps = 0.07, 300
        r = safe.check(o)
        assert(r.ok and r.cases[1].settled, r.why)
    """)


@test("a running drain can settle a case with steady net water")
def _():
    run("""
        local o = world()
        dig(o, 50, 50, 10)
        scripted(o, function(s)
            if s.steps == 1 then s:put(water.key(50, 50, 10), 1) end
            s.added, s.drained = 2 * s.steps + 1, 2 * s.steps
        end)
        local r = safe.check(o)
        assert(r.ok and r.cases[1].settled and r.cases[1].steps == 110, r.why)
    """)


@test("net growth extends only the default budget and fails on any wet indoor floor")
def _():
    run("""
        local function check(inside, steps)
            local o = world()
            o.steps, o.deep, o.splash = steps, 8, 4
            dig(o, 103, 50, 10)
            local function key(x) return water.key(x, 50, 10) end
            for x = 40, 103 do
                o.map[key(x)] = water.FLOOR
                if x < 40 + inside then ground(o, x, 50, 10) end
            end
            scripted(o, function(s)
                if s.steps == 1 then
                    for x = 40, 103 do s:put(key(x), 1) end
                    s.added = 64
                elseif s.steps % 10 == 0 then
                    local k = key(40 + (s.steps // 10 - 1) % 64)
                    s:put(k, s.d[k] + 1)
                    s.added = s.added + 1
                end
            end)
            local r = safe.check(o)
            assert(r.cases[1].steps == (steps or 4 * 506) and not r.cases[1].settled, r.why)
            if inside == 0 then
                assert(r.ok, r.why)
            else
                local why = ("water still rises on %d tiles of the fort's floor with every gate open"):format(inside)
                assert(not r.ok and r.why == why, r.why)
            end
        end
        check(0)
        check(1)
        check(1, 507)
        check(5, 507)
    """)


@test("the wet-tile limit remembers indoor water that has already dried")
def _():
    run("""
        local o = world()
        local floor = water.key(90, 90, 10)
        local wet_floor = false
        ground(o, 90, 90, 10)
        o.tile = function() return water.FLOOR end
        scripted(o, function(s)
            if s.steps == 1 then
                if wet_floor then
                    s:put(floor, 1)
                    s:put(floor, 0)
                    s.added, s.dried = 1, 1
                end
                for i = 0, 5999 do s:put(water.key(100 + i % 100, 100 + i // 100, 10), 1) end
                s.added = s.added + 6000
            elseif s.steps == 2 then
                s:put(water.key(100, 160, 10), 1)
                s.added = s.added + 1
            end
        end)
        local r = safe.check(o)
        assert(r.ok and r.cases[1].steps == 2 and not r.cases[1].settled, r.why)
        wet_floor = true
        r = safe.check(o)
        assert(not r.ok and r.cases[1].steps == 2 and not r.cases[1].settled, r.why)
        assert(r.why == "the water spreads over more than 6000 tiles with every gate open")
    """)


@test("water that has left the work and is still on its way at the step limit is refused, a few splashes are not")
def _():
    run("""
        local o = world()
        o.steps = 200
        o.tile = function() return water.FLOOR end
        scripted(o, function(s)
            if s.steps % 10 == 0 then s:put(water.key(100 + s.steps // 10, 100, 10), 1); s.added = s.added + 1 end
        end)
        local r = safe.check(o)
        assert(not r.ok and r.why:find("still spreads outside the work", 1, true), r.why)
        o.splash = 50
        assert(safe.check(o).ok)
    """)


@test("way_out excludes both caller walls and solid neighbours")
def _():
    run("""
        local o = world()
        for x = 49, 51 do ground(o, x, 50, 10) end
        ground(o, 50, 49, 10)
        assert(safe.way_out(o, 50, 50, 10))
        o.walls = {p(50, 49, 10)}
        assert(not safe.way_out(o, 50, 50, 10))
        o.walls = nil
        o.map[water.key(50, 49, 10)] = water.SOLID
        assert(not safe.way_out(o, 50, 50, 10))
    """)


@test("mend checks later plugs against the walls already proposed")
def _():
    run("""
        local o = world()
        o.walls = {}
        for x = 49, 51 do ground(o, x, 50, 10) end
        ground(o, 50, 49, 10)
        local first, second = water.key(50, 49, 10), water.key(50, 50, 10)
        scripted(o, function(s)
            if s.steps ~= 1 then return end
            for _, k in ipairs({first, second}) do
                if s:kind(k) ~= water.SOLID then
                    s:put(k, 4)
                    s.added = 4
                    return
                end
            end
        end)
        assert(safe.way_out(o, 50, 49, 10) and safe.way_out(o, 50, 50, 10))
        local r = safe.check(o)
        assert(not r.ok and r.out and r.out.y == 49, r.why)
        local patch, why = safe.mend(o, r, function(x, y, z) return safe.way_out(o, x, y, z) end)
        assert(patch == nil and why == "the wet tile cannot take a wall")
        assert(#o.walls == 0)
    """)


@test("a lever walk respects caller walls and solid tiles")
def _():
    run("""
        local o = world()
        for x = 30, 32 do ground(o, x, 50, 10) end
        gate(o, 31, "sluice")
        local function home(x) return x == 32 end
        local r, at = {deepest = {}}, p(30, 50, 10)
        assert(safe.lever(o, r, at, home).ok)
        o.walls = {p(31, 50, 10)}
        assert(not safe.lever(o, r, at, home).ok)
        o.walls = nil
        o.map[water.key(31, 50, 10)] = water.SOLID
        assert(not safe.lever(o, r, at, home).ok)
        ground(o, 31, 50, 10)
        o.map[water.key(30, 50, 10)] = water.SOLID
        assert(not safe.lever(o, r, at, home).ok)
    """)


@test("a lever walk reaching 20000 tiles reports that it stopped early")
def _():
    run("""
        local o, walked = world(), 0
        o.tile = function() return water.FLOOR end
        o.dwarf = function(x, y, z)
            if z == 10 and x >= 100 and x < 250 and y >= 100 and y < 250 then return "in" end
        end
        local r = safe.lever(o, {deepest = {}}, p(175, 175, 10), function()
            walked = walked + 1
            return false
        end)
        assert(walked == 20000 and r.ok and r.why == "not walked to its end")
    """)


if __name__ == "__main__":
    sys.exit(finish())
