from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime, lua_type  # noqa: E402


FAKE = r"""
local key = 'ai-overseer/wagon_way'
local f = {tick = 0, site = {}, reads = 0, writes = 0, anchors = {}, depots = {},
           felled = 0, smoothed = 0, removed = 0}
local ground, buildings, ids = {}, {}, {}
local floor = {}
local function k(x, y, z) return (z * 60 + y) * 60 + x end
local function tile(x, y, z)
    if z ~= 10 or x < 0 or y < 0 or x >= 60 or y >= 60 then return nil end
    return ground[k(x, y, z)] or floor
end

function f.ground(x, y, what)
    ground[k(x, y, 10)] = what and {what = what} or nil
end

function f.build(x, y, kind, id, name, what, trap_type)
    local b = {kind = kind, id = id, name = name, what = what, trap_type = trap_type}
    buildings[k(x, y, 10)], ids[id] = b, b
end

function f.depot(x, y, z)
    f.depots[#f.depots + 1] = {centerx = x, centery = y, z = z or 10}
end

function f.drop_depots()
    for i = #f.depots, 1, -1 do f.depots[i] = nil end
end

function f.anchor(x, y)
    f.anchors[#f.anchors + 1] = {x = x, y = y, z = 10}
end

function f.enclose(width)
    for i = 12, 47 do
        f.ground(12, i, 'rock')
        f.ground(47, i, 'rock')
        f.ground(i, 47, 'rock')
        f.ground(i, 12, 'rock')
    end
    for x = 29, 28 + width do f.ground(x, 12, nil) end
end

function f.ravine()
    for y = 0, 59 do
        for x = 0, 59 do
            if x < 29 or x > 31 or y > 22 then f.ground(x, y, 'rock') end
        end
    end
    f.depot(30, 20)
end

function f.seed_junk()
    local log = {'junk'}
    for i = 2, 13 do log[i] = {tick = i + 0.5, text = 'line ' .. i} end
    f.site[key] = {
        on = 'junk', from = {x = 30.9, y = 15, z = 10, why = 'depot'},
        path = {{x = 30.9, y = 15.1, z = 10.8}, 'junk', {x = 31, y = 'bad', z = 10},
                [5] = {x = 31, y = 15, z = 10}},
        state = 'clear', looked = 20.4, log = log,
    }
end

local b = {}
function b.map_size() return 60, 60 end
function b.deep_depot_data() return f.deep end
function b.pasture_anchors() return f.anchors end
function b.now_tick() return f.tick end
function b.site_get(name)
    f.reads = f.reads + 1
    return f.site[name] or {}
end
function b.site_put(name, value)
    f.writes = f.writes + 1
    f.site[name] = value
end

function b.wagon_lookup()
    return {
        tile = tile,
        building = function(x, y, z) return buildings[k(x, y, z)] end,
        group = function(x, y, z)
            local t = tile(x, y, z)
            return t and not t.what and 1 or 0
        end,
    }
end

function b.wagon_fits_with(look, x, y, z, g)
    local blocks = {}
    for yy = y - 1, y + 1 do
        for xx = x - 1, x + 1 do
            local t, built = look.tile(xx, yy, z), look.building(xx, yy, z)
            local what = not t and 'the map\'s edge' or (built and built.what) or (t and t.what)
            if not what and look.group(xx, yy, z) ~= g then what = 'unreachable ground' end
            if what then blocks[#blocks + 1] = {x = xx, y = yy, z = z, what = what, b = built} end
        end
    end
    if #blocks > 0 then return false, blocks end
    return true, {}
end

function b.wagon_block_fix(_, blk)
    if blk.b then return nil end
    if blk.what == 'a tree' then return 'fell' end
    if blk.what == 'a boulder' then return 'smooth' end
end

function b.fell_tree(x, y, z)
    local t = tile(x, y, z)
    assert(t.what == 'a tree' and not t.designated)
    f.felled, t.designated = f.felled + 1, true
    return true
end

function b.qf_try(mode, cells, z, x, y, dry)
    local t = tile(x, y, z)
    assert(mode == 'dig' and #cells == 1 and cells[1].x == 0 and cells[1].y == 0 and cells[1].text == 's')
    assert(t.what == 'a boulder' and not t.designated and not dry)
    f.smoothed, t.designated = f.smoothed + 1, true
    return true
end

function b.remove_building(id)
    assert(ids[id] and ids[id].trap_type ~= 7)
    f.removed = f.removed + 1
    if not f.hold_building then
        for pos, built in pairs(buildings) do
            if built.id == id then buildings[pos] = nil end
        end
        ids[id] = nil
    end
    return true
end

local slices = {}
function slices.hunt(name, spec)
    assert(name == 'wagon_way')
    if not f.thread or f.hunt_key ~= spec.key then
        f.hunt_key = spec.key
        f.thread = coroutine.create(function()
            local paused = false
            return spec.fn(function()
                if not paused then
                    paused = true
                    coroutine.yield()
                    return true
                end
                return false
            end)
        end)
    end
    local ok, path, info = coroutine.resume(f.thread)
    assert(ok, path)
    if coroutine.status(f.thread) ~= 'dead' then return 'looking', 0 end
    f.thread = nil
    if not spec.check(path, info) then return 'changed' end
    return 'done', path, info
end

local env = setmetatable({
    reqscript = function(name)
        if name == 'ai-builder' then return b end
        if name == 'ai-slices' and f.use_slices then return slices end
        error(name)
    end,
    df = {
        global = {world = {buildings = {other = {TRADE_DEPOT = f.depots}}}},
        building = {find = function(id) return ids[id] end},
        trap_type = {Lever = 7},
    },
    dfhack = {},
    xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end,
}, {__index = _G})
return env, f
"""


def setup():
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, fake = lua.execute(FAKE)
    load = lua.eval("function(src, name, env) return assert(load(src, name, 't', env))() end")
    source = ROOT / "lua" / "ai-wagon-way.lua"
    load(source.read_text(encoding="utf-8"), "@" + str(source), env)
    return env, fake


def plain(value):
    if lua_type(value) != "table":
        return value
    keys = list(value)
    if keys and set(keys) == set(range(1, len(keys) + 1)):
        return [plain(value[i]) for i in range(1, len(keys) + 1)]
    return {key: plain(value[key]) for key in keys}


@test("open ground gives a straight three-wide claim all the way to the edge")
def _():
    way, fake = setup()
    fake.depot(30, 26)
    result = way.step()
    assert result.led and result.length == 26 and result.cleared == 0
    reads = fake.reads
    for y in range(28):
        for x in range(29, 32):
            assert way.claimed(x, y, 10)
        assert not way.claimed(28, y, 10)
        assert not way.claimed(32, y, 10)
    assert not way.claimed(30, 5, 11)
    assert fake.reads == reads + 1
    assert plain(way.boxes()) == [
        {"x1": 29, "y1": 0, "x2": 31, "y2": 27, "z": 10, "why": "the wagons' way", "wagon": True}
    ]


@test("switching off releases the claim and keeps the recorded path")
def _():
    way, fake = setup()
    fake.depot(30, 20)
    assert way.step().led
    assert way.claimed(30, 0, 10)
    assert way.set_on(False).changed
    assert not way.claimed(30, 0, 10)
    assert len(way.boxes()) == 0
    assert way.report().length == 20
    assert way.step().error == "the wagons' way is switched off"
    assert way.set_on(True).changed
    assert way.claimed(30, 0, 10)


@test("a three-wide gap gives a route and a two-wide gap starts a 28-day wait")
def _():
    way, fake = setup()
    fake.depot(30, 25)
    fake.enclose(2)
    result = way.step()
    assert result.error == "no way 3 tiles wide to the map's edge"
    assert way.report().state == "none"
    assert way.report().looked == 0
    fake.enclose(3)
    fake.tick = 28 * 1200 - 1
    assert way.step().waiting
    fake.tick = 28 * 1200
    assert way.step().led
    path, info = way.search(way.origin(), False)
    assert {"x": 30, "y": 12, "z": 10} in plain(path)
    assert info.cleared == 0


@test("the seasonal look leads the way round a new statue")
def _():
    way, fake = setup()
    fake.depot(30, 20)
    assert way.step().led
    fake.build(30, 10, "Statue", 4, "Memorial", "a statue")
    fake.tick = 100800
    result = way.step()
    assert result.led and result.round
    assert not way.claimed(30, 10, 10)
    assert fake.removed == 0
    assert way.report().state == "clear"


@test("a ravine route counts each tree, boulder and statue tile once and marks each fix")
def _():
    way, fake = setup()
    fake.ravine()
    fake.ground(30, 14, "a tree")
    fake.ground(30, 16, "a boulder")
    fake.build(30, 8, "Statue", 4, "AI Founder", "a statue")
    fake.build(31, 8, "Statue", 4, "AI Founder", "a statue")
    assert way.step().cleared == 4
    assert way.report().state == "clearing"
    fake.hold_building = True
    result = way.step({"look": True} if False else fake.look_options)
    assert result.done
    fake.tick = 1200
    result = way.step()
    assert result.marked == 3
    assert (fake.felled, fake.smoothed, fake.removed) == (1, 1, 1)

    way.forget()
    fake.tick = 2399
    assert way.step().done
    fake.tick = 2400
    fake.hold_building = False
    assert way.step().marked == 1
    assert (fake.felled, fake.smoothed, fake.removed) == (1, 1, 2)


@test("a lever blocks the ravine even when its name starts with AI")
def _():
    way, fake = setup()
    fake.ravine()
    assert way.step().led
    fake.build(30, 8, "Trap", 9, "AI Lever", "a trap or lever", 7)
    fake.tick = 100800
    result = way.step()
    assert result.rejected and result.error == "a trap or lever at x30 y8 z10"
    assert fake.removed == 0
    report = way.report()
    assert report.state == "blocked"
    assert plain(report.block) == {"x": 30, "y": 8, "z": 10, "what": "a trap or lever"}


@test("a depot replaces a way-in origin and a fallback way in keeps the path")
def _():
    way, fake = setup()
    fake.anchor(30, 30)
    assert way.step().led
    assert plain(way.report()["from"]) == {"x": 25, "y": 25, "z": 10, "why": "way in"}
    fake.depot(33, 22)
    assert way.step().led
    assert plain(way.report()["from"]) == {"x": 33, "y": 22, "z": 10, "why": "depot"}
    fake.drop_depots()
    assert way.step().done
    assert plain(way.report()["from"]) == {"x": 33, "y": 22, "z": 10, "why": "depot"}


@test("equal-cost ways are chosen in a stable order")
def _():
    way, fake = setup()
    fake.depot(29, 29)
    first, first_info = way.search(way.origin(), False)
    second, second_info = way.search(way.origin(), False)
    assert plain(first) == plain(second)
    assert plain(first_info) == plain(second_info) == {"cost": 28, "cleared": 0}
    assert plain(first)[-1] == {"x": 29, "y": 1, "z": 10}


@test("dry leading, switching and clearing leave the save and game alone")
def _():
    way, fake = setup()
    fake.ravine()
    fake.use_slices = True
    result = way.step(None, True)
    assert result.led and result.dry_run and fake.hunt_key is None
    assert way.report().length == 0 and fake.writes == 0
    assert way.set_on(False, True).changed and way.report().on

    fake.use_slices = False
    assert way.step().led
    fake.ground(30, 8, "a tree")
    fake.build(31, 10, "Statue", 4, "AI Founder", "a statue")
    fake.tick = 100800
    writes = fake.writes
    before = plain(way.report())
    result = way.step(None, True)
    assert result.dry_run and result.marked == 2
    assert plain(way.report()) == before
    assert (fake.felled, fake.removed, fake.writes) == (0, 0, writes)
    assert way.step().marked == 2


@test("junk entries are dropped and saved coordinates and ticks become integers")
def _():
    way, fake = setup()
    fake.seed_junk()
    assert way.claimed(29, 15, 10)
    assert way.claimed(32, 15, 10)
    report = plain(way.report())
    assert report["on"] and report["length"] == 2 and report["looked"] == 20
    assert report["from"] == {"x": 30, "y": 15, "z": 10, "why": "depot"}
    assert report["log"] == ["line 11", "line 12", "line 13"]


@test("a second clear look in the same season leaves the record alone")
def _():
    way, fake = setup()
    fake.depot(30, 20)
    assert way.step().led
    fake.tick = 100800
    assert way.step().clear
    writes = fake.writes
    fake.tick += 1200
    result = way.step()
    assert result.done and result.rejected and result.state == "clear"
    assert fake.writes == writes and way.report().looked == 100800


@test("a sliced search keeps its place and saves only when it finishes")
def _():
    way, fake = setup()
    fake.depot(30, 20)
    fake.use_slices = True
    result = way.step()
    assert result.searching and result.rejected
    assert fake.hunt_key == "30,20,10,depot"
    assert fake.writes == 0 and way.report().length == 0
    assert way.step().led
    assert way.report().length == 20 and fake.writes == 1


if __name__ == "__main__":
    sys.exit(finish())
