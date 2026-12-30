from __future__ import annotations

import sys
from pathlib import Path

from lupa.lua53 import LuaRuntime

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402


def run(script):
    lua = LuaRuntime()
    lua.execute(
        """
        modules = {}
        function reqscript(name) return assert(modules[name], name) end
        function load_module(name, src)
            local env = setmetatable({}, {__index = _G})
            assert(load(src, '@' .. name .. '.lua', 't', env))()
            modules[name] = env
        end
        """
    )
    for name in ("ai-water-drain", "ai-water-safe", "ai-watersim"):
        lua.globals().load_module(name, (ROOT / "lua" / f"{name}.lua").read_text(encoding="utf-8"))
    lua.execute(
        """
        drain = reqscript('ai-water-drain')
        sim = reqscript('ai-watersim')
        function p(x, y, z) return {x = x, y = y, z = z} end
        function room(z)
            z = z or 10
            local map = {}
            local work = {p(50, 50, z)}
            local function look(x, y, level)
                return map[sim.key(x, y, level)] or 'rock'
            end
            return {levels = {[z] = work}, height = z, source_z = z + 2,
                    mass = 42, fort_floor = z + 1, look = look}, map
        end

        function mark(map, x, y, z, v) map[sim.key(x, y, z)] = v end

        function layout(o, d)
            assert(d and #d.overflow == 1 and #d.plugs == 1)
            local mouth, first = d.overflow[1], d.drain[1]
            assert(d.plugs[1] == mouth and mouth.z == o.height)
            assert(first.z == mouth.z and math.abs(first.x - mouth.x) == 1
                and math.abs(first.y - mouth.y) == 1)
            assert(#d.basin * 7 >= o.mass)
            local seen = {}
            for _, group in ipairs({d.overflow, d.drain, d.basin}) do
                for _, tile in ipairs(group) do
                    local k = sim.key(tile.x, tile.y, tile.z)
                    assert(not seen[k] and o.look(tile.x, tile.y, tile.z) == 'rock')
                    seen[k] = true
                end
            end
            for i = 2, #d.drain do
                local a, b = d.drain[i - 1], d.drain[i]
                assert(a.z == b.z and math.abs(a.x - b.x) + math.abs(a.y - b.y) == 1)
            end
            for _, tile in ipairs(d.basin) do
                assert(tile.z == o.height - (d.kind == 'below' and 1 or 0))
            end
        end

        function verify_water(o, d)
            local safe = reqscript('ai-water-safe')
            local z = o.height
            local gate = {x = 50, y = 50, z = z + 1, name = 'intake'}
            local source = {x = 50, y = 50, z = o.source_z, top = o.source_z, units = o.mass}
            local open = {{x = 50, y = 50, z = z, shape = 'floor'}}
            for level = z + 1, o.source_z do
                open[#open + 1] = {x = 50, y = 50, z = level, shape = 'fall'}
            end
            for _, group in ipairs({d.overflow, d.drain, d.basin}) do
                for _, cell in ipairs(group) do open[#open + 1] = cell end
            end
            local ground = sim.key(53, 53, z + 1)
            local peak, state, trial = 0, nil, 0
            local observed = setmetatable({new = function(args)
                trial = trial + 1
                state = sim.new(args)
                return state
            end}, {__index = sim})
            local opts = {
                sim = observed,
                open = open, overflow = d.overflow, sources = {source}, gates = {gate}, grace = 0,
                tile = function(x, y, level)
                    return sim.key(x, y, level) == ground and sim.FLOOR or sim.SOLID
                end,
                dwarf = function(x, y, level)
                    return sim.key(x, y, level) == ground and 'in' or nil
                end,
                pause = function()
                    local inlet = d.basin[1]
                    if trial == 3 then peak = math.max(peak, state:depth(inlet.x, inlet.y, inlet.z)) end
                end,
            }
            local result = safe.check(opts)
            assert(result.ok, result.why)
            assert(#result.cases == 4 and result.cases[3].name == 'stuck intake' and result.cases[3].ok)
            assert(result.cases[4].name == 'overflow blocked' and result.cases[4].ok)
            local parts = safe.parts(opts, result)
            assert(parts.overflow and parts.break_ and peak > 0)
        end
        """
    )
    lua.execute(script)


@test("enough room down a level and the overflow works with the gate stuck")
def _():
    run("""
        local o = room()
        local d, why = drain.plan(o)
        assert(d and d.kind == 'below', why)
        assert(d.drain[#d.drain].shape == 'fall')
        layout(o, d)
        verify_water(o, d)
    """)


@test("nowhere to dig returns a reason")
def _():
    run("""
        local o = room()
        o.look = function() return 'open' end
        local d, why = drain.plan(o)
        assert(d == nil and type(why) == 'string')
    """)


@test("an aquifer below keeps both the drop and the basin outside its buffer")
def _():
    run("""
        local o, map = room()
        mark(map, 53, 51, 9, 'aquifer')
        local d = assert(drain.plan(o))
        layout(o, d)
        for _, group in ipairs({d.overflow, d.drain, d.basin}) do
            for _, t in ipairs(group) do
                assert(math.max(math.abs(t.x - 53), math.abs(t.y - 51), math.abs(t.z - 9)) > 2)
            end
        end
    """)


@test("shallow rock keeps a basin on the same level and five tiles off the fort")
def _():
    run("""
        local o, map = room(0)
        mark(map, 50, 50, 0, 'open')
        mark(map, 54, 50, 0, 'fort')
        local d, why = drain.plan(o)
        assert(d and d.kind == 'level', why)
        layout(o, d)
        for _, t in ipairs(d.basin) do
            assert(math.max(math.abs(t.x - 54), math.abs(t.y - 50)) >= 5)
        end
        verify_water(o, d)
    """)


@test("an otherwise good route gives a stair two tiles of rock")
def _():
    run("""
        local o, map = room()
        local first = assert(drain.plan(o)).overflow[1]
        local x, y = first.x + (first.x - 50) * 2, first.y + (first.y - 50) * 2
        mark(map, x, y, 10, 'bad')
        local d = assert(drain.plan(o))
        assert(d.overflow[1].x ~= first.x or d.overflow[1].y ~= first.y)
        layout(o, d)
    """)


@test("a high source can use a low mouth and cannot set a mouth at the fort floor")
def _():
    run("""
        local o = room()
        o.source_z = 70
        local d = assert(drain.plan(o))
        assert(d.overflow[1].z < o.fort_floor)
        verify_water(o, d)
        o.fort_floor = o.height
        assert(drain.plan(o) == nil)
    """)


@test("zero release needs no work")
def _():
    run("""
        local o = room()
        o.mass = 0
        o.look = function() error('no tile should be read') end
        local d, why = drain.plan(o)
        assert(d == nil and why == 'no water to catch')
    """)


@test("junk arguments and map read errors return a reason")
def _():
    run("""
        local o = room()
        for _, bad in ipairs({false, {}, {look = 2}, {height = 0 / 0}}) do
            local d, why = drain.plan(bad)
            assert(d == nil and type(why) == 'string')
        end
        o.levels[o.height][1].y = -1
        assert(drain.plan(o) == nil)
        o = room()
        o.look = function() error('map read failed') end
        local d, why = drain.plan(o)
        assert(d == nil and why:match('map read'))
    """)


@test("the seed picks between equally short and safe sides")
def _():
    run("""
        local o = room()
        local a = assert(drain.plan(o))
        o.seed = 2
        local b = assert(drain.plan(o))
        local again = assert(drain.plan(o))
        local function mouth(d) return sim.key(d.overflow[1].x, d.overflow[1].y, d.overflow[1].z) end
        assert(mouth(a) ~= mouth(b) and mouth(b) == mouth(again))
        assert(#a.drain == #b.drain and #a.basin == #b.basin and a.kind == b.kind)
    """)


@test("a bounded search for a larger release takes less than 0.3 seconds")
def _():
    run("""
        local o = room()
        o.mass = 700
        local start = os.clock()
        local d = assert(drain.plan(o))
        assert(os.clock() - start < 0.3)
        layout(o, d)
    """)


if __name__ == "__main__":
    finish()
