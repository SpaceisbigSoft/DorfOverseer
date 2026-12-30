from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402


MODULE = ROOT / "lua" / "ai-stages.lua"

LOAD_CASE = """
local src, name, case, ways_src = ...
local env = setmetatable({
    dfhack_flags = {module = true},
    reqscript = function(name)
        if name == 'ai-stages-ways' then
            if not WAYS then WAYS = setmetatable({}, {__index = _G}); assert(load(ways_src, name, 't', WAYS))() end
            return WAYS
        end
        error("no connected scripts")
    end,
}, {__index = _G})
local api = assert(load(src, name, 't', env))()
assert(load(case, '@test_120_stages.lua', 't', _G))(type(api) == "table" and api or env)
"""

FIXTURES = """
local stages = ...

local function key(x, y, z)
    return table.concat({x, y, z}, ",")
end

local function cell(x, y, z, op)
    return {x = x, y = y, z = z, op = op or "dig"}
end

local shapes = {
    ["#"] = "WALL", ["."] = "FLOOR", ["-"] = "EMPTY",
    u = "STAIR_UP", j = "STAIR_DOWN", C = "FLOOR", O = "FLOOR",
}

local function map(levels, edits)
    levels, edits = levels or {}, edits or {}
    local tiles = {}
    local reads = {n = 0, by_key = {}}
    local function read(x, y, z)
        local k = key(x, y, z)
        reads.n = reads.n + 1
        reads.by_key[k] = (reads.by_key[k] or 0) + 1
        local row = (levels[z] or {})[y]
        local glyph = row and x >= 1 and row:sub(x, x) or ""
        if glyph == "?" then return nil end
        if glyph == "!" then error("tile unavailable") end
        if not tiles[k] then
            local tile = {
                shape = shapes[glyph] or "WALL", material = "STONE", depth = 0,
                aquifer = false, liquid = false, magma = false, warm = false,
                feature = glyph == "C", outside = glyph == "O", hidden = false,
            }
            for field, value in pairs(edits[k] or {}) do tile[field] = value end
            tiles[k] = tile
        end
        return tiles[k]
    end
    return read, reads
end

local function shaft(x, y, z_top, z_bottom, steps)
    return {x = x, y = y, z_top = z_top, z_bottom = z_bottom, steps = steps}
end

local function rock(edits, upper)
    return map({
        [-1] = {"########", "u#######", "########"},
        [0] = {"########", "j.######", "########"},
        [1] = upper,
    }, edits)
end

local function room()
    return {cell(3, 2, 0), cell(4, 2, 0), cell(5, 2, 0), cell(4, 3, 0), cell(5, 3, 0)}
end

local function ring(x, y, gap)
    local cut = {}
    for dy = -1, 1 do
        for dx = -1, 1 do
            local center = dx == 0 and dy == 0
            local leave = gap and dx == 0 and dy == -1
            if not center and not leave then
                cut[#cut + 1] = cell(x + dx, y + dy, 0, "channel")
            end
        end
    end
    return cut
end

local function corridor(detour)
    return map({
        [-1] = {"#########", "u##-#####", "#########"},
        [0] = {"#########", "j.......#", detour and "##...####" or "#########"},
    })
end

local function ok(result)
    assert(result.ok == true, tostring(result.code) .. " " .. tostring(result.words))
end

local function fault(result, code, words)
    assert(result.ok == false and result.code == code, tostring(result.code) .. " " .. tostring(result.words))
    assert(result.checks[code] == "fault" and result.faults[code] >= 1, code)
    if words then assert(result.words:find(words, 1, true), result.words) end
end

local function same(actual, expected, field)
    if type(expected) == "table" then
        assert(type(actual) == "table", field)
        for k, value in pairs(expected) do same(actual[k], value, field .. "." .. tostring(k)) end
        for k in pairs(actual) do assert(expected[k] ~= nil, field .. "." .. tostring(k)) end
    else
        assert(actual == expected, field .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual))
    end
end
"""


def run(case: str) -> None:
    lua = LuaRuntime()
    lua.execute(LOAD_CASE, MODULE.read_text(encoding="utf-8"), f"@{MODULE}", FIXTURES + case,
                (ROOT / "lua" / "ai-stages-ways.lua").read_text(encoding="utf-8"))


@test("op_of reads Quickfort keys and designation suffixes")
def _():
    run("""
local keys = {
    d = "dig", h = "channel", r = "ramp", u = "up", j = "down", i = "updown",
    Cw = "wall", Cf = "floor", Cu = "up", Cd = "down", Cx = "updown",
    d1 = "dig", j7 = "down", ["h(2x1)"] = "channel", ["d2(3x2)"] = "dig",
}
for text, op in pairs(keys) do assert(stages.op_of(text) == op, text) end
for _, text in ipairs({"", "x", "C?", "d0", "d8", "d22", "d(3x)"}) do
    assert(stages.op_of(text) == nil, text)
end
""")


@test("cells_of expands offsets and keeps the last valid cell on each level")
def _():
    run("""
local cut = stages.cells_of({
    {x = 2, y = 3, text = "d2(3x2)"},
    {x = 3, y = 4, text = "Cw"},
    {x = 3, y = 4, z = 6, text = "Cx"},
    {x = 2, y = 3, text = "unknown"},
    {x = 8, y = 8, text = "unknown"},
}, 5, 10, 20, {gate = true, wet = true})
assert(#cut == 7)
local ops = {}
for _, c in ipairs(cut) do
    local k = key(c.x, c.y, c.z)
    assert(ops[k] == nil and c.gate == true and c.wet == true, k)
    ops[k] = c.op
end
for y = 23, 24 do
    for x = 12, 14 do
        local expected = x == 13 and y == 24 and "wall" or "dig"
        assert(ops[key(x, y, 5)] == expected)
    end
end
assert(ops[key(13, 24, 6)] == "updown")
""")


@test("a room in rock reaches a stair through its corridor")
def _():
    run("""
local cut, read = room(), rock()
local result = stages.check(cut, read, {stairs = {shaft(1, 2, 0, -1)}})
ok(result)
same(result.checks, {WATER = "ok", SUPPORT = "ok", AIR = "ok", WAY = "ok"}, "checks")
assert(stages.verdict(result, cut) == true)
""")


@test("a proved water check leaves an aquifer out of the decision")
def _():
    run("""
local read = rock({[key(4, 1, 0)] = {aquifer = true}})
local result = stages.check({cell(3, 2, 0)}, read, {proved = {WATER = true}})
ok(result)
assert(result.checks.WATER == "proved")
""")


@test("a diagonal aquifer beside a dig faults WATER")
def _():
    run("""
local read = rock({[key(4, 1, 0)] = {aquifer = true}})
local cut = {cell(3, 2, 0)}
local result = stages.check(cut, read)
fault(result, "WATER", "aquifer")
local go, words = stages.verdict(result, cut)
assert(go == false and words == result.words)
""")


@test("water or magma above a dig faults WATER")
def _():
    run("""
for _, kind in ipairs({"water", "magma"}) do
    local read = rock({[key(3, 2, 1)] = {
        shape = "FLOOR", liquid = true, depth = 2, magma = kind == "magma",
    }})
    fault(stages.check({cell(3, 2, 0)}, read), "WATER", kind)
end
""")


@test("warm rock faults WATER")
def _():
    run("""
local read = rock({[key(3, 2, 0)] = {warm = true}})
fault(stages.check({cell(3, 2, 0)}, read), "WATER", "warm rock")
""")


@test("a missing or throwing neighbour leaves WATER unknown and stops the cut")
def _():
    run("""
local cut = {cell(3, 2, 0)}
for _, glyph in ipairs({"?", "!"}) do
    local read = map({[0] = {"###" .. glyph, "j.######", "########"}})
    local result = stages.check(cut, read)
    assert(result.ok == nil and result.checks.WATER == "unknown")
    local unknown = assert(result.unknown.WATER)
    assert(unknown.n >= 1 and type(unknown.words) == "string")
    local go, words = stages.verdict(result, cut)
    assert(go == false and words:find("not known whether water comes in: ", 1, true) == 1)
end
""")


@test("a wet cell and its aquifer are allowed next to a dry cell of the cut")
def _():
    run("""
local read = rock({[key(4, 2, 0)] = {aquifer = true, warm = true}})
local dry, wet = cell(3, 2, 0), cell(4, 2, 0)
wet.wet = true
local result = stages.check({dry, wet}, read)
ok(result)
assert(result.checks.WATER == "ok")
""")


@test("a room can be dug below an existing room")
def _():
    run("""
local read = rock(nil, {"########", "###..###", "###..###"})
local result = stages.check(room(), read)
ok(result)
assert(result.checks.SUPPORT == "ok")
""")


@test("a complete channel ring leaves a floor hanging and a gap holds it")
def _():
    run("""
local levels = {
    [-1] = {"---", "---", "---"},
    [0] = {"...", "...", "..."},
}
local enclosed, gapped = map(levels), map(levels)
local result = stages.check(ring(2, 2, false), enclosed)
fault(result, "SUPPORT")
assert(result.x == 2 and result.y == 2 and result.z == 0)
ok(stages.check(ring(2, 2, true), gapped))
""")


@test("a floor that already hung before the cut is allowed")
def _():
    run("""
local read = map({
    [-1] = {"-----", "-----", "-----", "-----", "-----"},
    [0] = {"-----", "-...-", "-...-", "-...-", "-----"},
})
local result = stages.check(ring(3, 3, false), read)
ok(result)
assert(result.checks.SUPPORT == "ok")
""")


@test("a cavern connection faults AIR unless a gate separates it from the fort")
def _():
    run("""
local levels = {[0] = {"#######", "#.###C#", "#######"}}
local opened, gated = map(levels), map(levels)
local cut = {cell(3, 2, 0), cell(4, 2, 0), cell(5, 2, 0)}
local result = stages.check(cut, opened)
fault(result, "AIR")
assert(result.x == 6 and result.y == 2 and result.z == 0)
cut[2].gate = true
ok(stages.check(cut, gated))
""")


@test("a cut with outside contacts only passes AIR")
def _():
    run("""
local read = map({[0] = {"######", "#O####", "######"}})
local result = stages.check({cell(3, 2, 0), cell(4, 2, 0)}, read)
ok(result)
assert(result.checks.AIR == "ok")
""")


@test("an isolated room faults WAY")
def _():
    run("""
local read = rock()
local result = stages.check({cell(6, 2, 0), cell(7, 2, 0)}, read, {stairs = {shaft(1, 2, 0, -1)}})
fault(result, "WAY", "cut off from the stairs")
""")


@test("a channel across the only corridor strands a start")
def _():
    run("""
local read = corridor(false)
local result = stages.check({cell(4, 2, 0, "channel")}, read, {
    stairs = {shaft(1, 2, 0, -1)},
    starts = function() return {{x = 7, y = 2, z = 0}} end,
})
fault(result, "WAY", "the way to the stairs is cut")
assert(result.half == nil)
""")


@test("a corridor closure is safe with a detour or an empty far side")
def _():
    run("""
local cut = {cell(4, 2, 0, "channel")}
local detour, single = corridor(true), corridor(false)
local opts = {stairs = {shaft(1, 2, 0, -1)}, starts = {{x = 7, y = 2, z = 0}}}
ok(stages.check(cut, detour, opts))
opts.starts = {{x = 2, y = 2, z = 0}}
ok(stages.check(cut, single, opts))
""")


@test("the replacement stairs must stand before the old stair is closed")
def _():
    run("""
local levels = {
    [-1] = {"########", "#u..####", "########"},
    [0] = {"########", "#j....u#", "########"},
    [1] = {"########", "######j#", "########"},
}
local opts = {
    stairs = {shaft(2, 2, 0, -1), shaft(7, 2, 1, 0)},
    starts = {{x = 4, y = 2, z = -1}},
}
local close = cell(2, 2, 0, "wall")
local upper, lower = cell(5, 2, 0, "down"), cell(5, 2, -1, "up")
local combined, built_first = map(levels), map(levels)
local result = stages.check({close, upper, lower}, combined, opts)
fault(result, "WAY", "the new way must stand before the old one is closed")
assert(result.half == true)

levels[0][2] = "#j..j.u#"
levels[-1][2] = "#u..u###"
ok(stages.check({close}, built_first, opts))
""")


@test("one step of a three-by-three shaft can close and all nine cannot")
def _():
    run("""
local levels = {
    [-1] = {"#########", "#uuu...##", "#uuu...##", "#uuu...##", "#########"},
    [0] = {"#########", "#jjj...u#", "#jjj...##", "#jjj...##", "#########"},
    [1] = {"#########", "#######j#", "#########", "#########", "#########"},
}
local steps, cut = {}, {}
for dy = 0, 2 do
    for dx = 0, 2 do
        steps[#steps + 1] = {dx, dy}
        cut[#cut + 1] = cell(2 + dx, 2 + dy, 0, "wall")
    end
end
local opts = {
    stairs = {shaft(2, 2, 0, -1, steps), shaft(8, 2, 1, 0)},
    starts = {{x = 6, y = 3, z = -1}},
}
local one, all = map(levels), map(levels)
ok(stages.check({cut[1]}, one, opts))
fault(stages.check(cut, all, opts), "WAY", "the way to the stairs is cut")
""")


@test("a pillar of two tiles that hangs from its side alone falls when that side goes")
def _():
    run("""
local levels = {
    [0] = {"#######", "#.....#", "#.....#", "#.....#", "#######"},
    [1] = {"#######", "#-----#", "#-#---#", "#-----#", "#######"},
    [2] = {"#######", "#-----#", "###---#", "#-----#", "#######"},
}
fault(stages.check({cell(2, 3, 2, "channel")}, map(levels), {proved = {WATER = true, WAY = true}}), "SUPPORT")
""")


@test("a floor cut open downwards: water or a cavern under it is a fault, plain rock is not")
def _():
    run("""
local opts = {stairs = {shaft(1, 2, 0, -1)}}
ok(stages.check({cell(2, 2, 0, "down"), cell(2, 2, -1, "up")}, rock(), opts))
fault(stages.check({cell(2, 2, 0, "down")}, rock({["2,2,-1"] = {aquifer = true}}), opts), "WATER", "aquifer below")
fault(stages.check({cell(3, 2, 0, "dig"), cell(4, 2, 0, "dig"), cell(5, 2, 0, "dig"), cell(2, 2, 0, "down")},
    rock({["2,2,-1"] = {shape = "FLOOR", feature = true}}), opts), "AIR")
""")


@test("a channel from the surface into the rock beside a hall opens the hall to the sky")
def _():
    run("""
local levels = {[0] = {"######", "j.#..#", "######"}, [1] = {"OOOOOO", "OOOOOO", "OOOOOO"}}
fault(stages.check({cell(3, 2, 1, "channel")}, map(levels), {proved = {WATER = true, WAY = true}}), "AIR")
""")


@test("a way walled two tiles thick, and a shaft severed in its middle, are ways cut")
def _():
    run("""
local thick = corridor()
local opts = {stairs = {shaft(1, 2, 0, -1)}, starts = {{x = 7, y = 2, z = 0}}}
fault(stages.check({cell(4, 2, 0, "wall"), cell(5, 2, 0, "wall")}, thick, opts), "WAY", "the way to the stairs is cut")
local levels = {}
for z = 0, 6 do levels[z] = {"#####", z == 6 and "#j..#" or z == 0 and "#u..#" or "#X..#", "#####"} end
local edits = {}
for z = 1, 5 do edits["2,2," .. z] = {shape = "STAIR_UPDOWN"} end
local tall = {stairs = {shaft(2, 2, 6, 0)}, starts = {{x = 4, y = 2, z = 1}, {x = 4, y = 2, z = 6}}}
fault(stages.check({cell(2, 2, 3, "wall")}, map(levels, edits), tall), "WAY", "the way to the stairs is cut")
tall.starts = {{x = 4, y = 2, z = 6}}
ok(stages.check({cell(2, 2, 3, "wall")}, map(levels, edits), tall))
""")


@test("small steps obey the read budget and agree with check")
def _():
    run("""
local cut, whole = room(), rock()
local read, reads = rock()
local opts = {stairs = {shaft(1, 2, 0, -1)}}
local state = stages.begin(cut, read, opts)
local budget = 2
local result, yielded
for _ = 1, 1000 do
    local before = reads.n
    result = stages.step(state, budget)
    assert(reads.n - before <= budget)
    if result ~= nil then break end
    yielded = true
end
assert(result and yielded)
local expected = stages.check(cut, whole, opts)
for _, field in ipairs({"ok", "code", "x", "y", "z", "words", "faults", "unknown", "half", "looked", "checks"}) do
    same(result[field], expected[field], field)
end
assert(result.looked == reads.n)
for k, n in pairs(reads.by_key) do assert(n == 1, k) end
""")


@test("a read cap permits a plain dig with proof of WATER and stops it without proof")
def _():
    run("""
local cut, cap = {cell(3, 2, 0)}, 5
for _, proved in ipairs({true, false}) do
    local read, reads = rock()
    local result = stages.check(cut, read, {max_reads = cap, proved = proved and {WATER = true} or nil})
    assert(result.ok == nil and result.looked == reads.n and reads.n <= cap)
    local go, words = stages.verdict(result, cut)
    if proved then
        assert(result.checks.WATER == "proved")
        assert(go == true and words:find("not known:", 1, true) == 1)
    else
        assert(result.checks.WATER == "unknown" and result.unknown.WATER)
        assert(go == false and words:find("not known whether water comes in: ", 1, true) == 1)
    end
end
""")


@test("the cut leaves the reader's tile tables intact")
def _():
    run("""
local read, reads = rock({[key(3, 2, 0)] = {liquid = true, depth = 1}})
local originals = {}
local function watch(x, y, z)
    local tile = read(x, y, z)
    if not originals[tile] then
        local snapshot = {}
        for k, v in pairs(tile) do snapshot[k] = v end
        originals[tile] = snapshot
    end
    return tile
end
local dig = cell(3, 2, 0)
dig.wet = true
ok(stages.check({dig, cell(4, 2, 0, "ramp")}, watch))
assert(reads.by_key[key(3, 2, 0)] and reads.by_key[key(4, 2, 1)])
for tile, snapshot in pairs(originals) do same(tile, snapshot, "reader tile") end
""")


@test("empty cuts and junk input do not throw")
def _():
    run("""
assert(stages.op_of(nil) == nil and stages.op_of({}) == nil)
assert(#stages.cells_of(nil, 0, 0, 0) == 0)
assert(#stages.cells_of({false, {}, {x = "x", y = 1, text = "d"}}, 0, 0, 0) == 0)
local read = map()
ok(stages.check(nil, read))
assert(pcall(stages.check, {false, {}, {x = 1, y = 2, op = "dig"}}, read, nil))
ok(stages.step(stages.begin({}, read)))
assert(pcall(stages.step, nil))
assert(pcall(stages.verdict, nil, nil))
assert(stages.refused(nil, nil) == false)
""")


if __name__ == "__main__":
    sys.exit(finish())
