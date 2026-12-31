"""Read-only siege aftermath reports against a small Lua 5.3 construction map."""

from harness import ROOT, finish, need_lua, test

FEATURE_FILE = ROOT / "lua" / "ai-feat-siege_aftermath.lua"

MAP = r"""
local src = ...
local w = {tiles = {}, constructions = {}, buildings = {}, mutations = 0,
           band_reads = 0, siege_reads = 0, danger_reads = 0,
           siege = {{flags = {siege = true, active = false}}}, dangers = {}, unread = 0}
local shape = {'WALL', 'FLOOR', 'STAIR_DOWN', 'RAMP', 'STAIR_UP', 'STAIR_UPDOWN'}
local material = {'CONSTRUCTION', 'STONE'}
local attrs = {}
for i = 1, #shape do attrs[i] = {shape = i, material = 1} end
attrs[7] = {shape = 4, material = 2}
attrs[8] = {shape = 1, material = 2}

local function mutation()
    w.mutations = w.mutations + 1
    error('report attempted to change the game')
end
local function tile_key(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
local function xyz2pos(x, y, z) return {x = x, y = y, z = z} end
local function pos_key(p) return tile_key(p.x, p.y, p.z) end
local function add(x, y, z, tt, opts)
    opts = opts or {}
    local k = tile_key(x, y, z)
    local flags = {hidden = false, outside = not opts.inside, subterranean = false}
    w.tiles[k] = {tt = tt, flags = setmetatable({}, {__index = flags, __newindex = mutation})}
    if attrs[tt].material == 1 then
        w.constructions[k] = {pos = xyz2pos(x, y, z), item_type = 1,
                              flags = {top_of_wall = opts.top == true}}
    end
    if opts.pending then
        w.buildings[k] = {getType = function() return 99 end,
                         getBuildStage = function() return 0 end,
                         getMaxBuildStage = function() return 1 end}
    end
end

-- Both floor records contain identical evidence apart from position. Their
-- actual makers only appear here in the fixture, outside the report's view.
add(10, 10, 5, 1)
add(10, 9, 5, 2)                      -- player floor
add(11, 9, 5, 2)                      -- siege engineer floor
add(10, 11, 5, 3)                     -- recorded AI stair
add(11, 11, 5, 7)                     -- natural ramp
add(9, 10, 5, 2, {pending = true})    -- unfinished build at the tile
add(10, 10, 6, 2, {top = true})       -- automatic top of the wall
add(13, 10, 5, 2)                     -- beyond the wall band
add(20, 10, 5, 8)                     -- recorded wall replaced by natural rock
add(20, 11, 5, 2)
add(23, 10, 5, 1, {inside = true})    -- recorded wall no longer exterior
add(23, 11, 5, 2)
w.add = add
function w.set_scenario(state)
    if state == 'active' then
        table.insert(w.siege, {flags = {siege = true, active = true}})
    elseif state == 'historical raid' then
        w.siege = {{flags = {siege = false, active = false}}}
    elseif state == 'missing' then
        w.siege = false
    elseif state == 'unknown active' then
        w.siege = {{flags = {siege = true}}}
    elseif state == 'unread danger' then
        w.unread = 1
    elseif state == 'danger' then
        w.dangers = {{x = 10, y = 8, z = 5}}
    end
end

local list = setmetatable({}, {__index = function(_, field)
    if field ~= 'list' then return nil end
    w.siege_reads = w.siege_reads + 1
    if w.siege == false then error('invasion state unreadable') end
    return w.siege
end})
local df = {
    global = {plotinfo = {invasions = list}},
    tiletype = {attrs = attrs}, tiletype_shape = shape, tiletype_material = material,
    building_type = {[99] = 'Construction', Construction = 99},
}
local dfhack = {
    maps = {
        getTileSize = function() w.band_reads = w.band_reads + 1; return 32, 32, 10 end,
        getTileType = function(x, y, z)
            w.band_reads = w.band_reads + 1
            local tile = w.tiles[tile_key(x, y, z)]
            return tile and tile.tt
        end,
        getTileFlags = function(x, y, z)
            w.band_reads = w.band_reads + 1
            local tile = w.tiles[tile_key(x, y, z)]
            return tile and tile.flags
        end,
        setTileType = mutation,
    },
    constructions = {
        findAtTile = function(p)
            w.band_reads = w.band_reads + 1
            return w.constructions[pos_key(p)]
        end,
        designateNew = mutation, designateRemove = mutation,
    },
    buildings = {findAtTile = function(p) return w.buildings[pos_key(p)] end, deconstruct = mutation},
    persistent = {saveSiteData = mutation, deleteSiteData = mutation},
}
local saved = {ours = {['10,11,5'] = 'stair'}}
local modules = {
    ['ai-util'] = {
        danger_spots_read = function() w.danger_reads = w.danger_reads + 1; return w.dangers, w.unread end,
        site_get = function(key, default) return key == 'ai-overseer/stair-cut' and saved or default end,
        site_put = mutation,
    },
    ['ai-gates'] = {
        wing_records = function()
            return {['10,10,5'] = {'10,10,5', '20,10,5', '23,10,5'}}
        end,
        close = mutation, open = mutation,
    },
    ['ai-feat-siege'] = {records = function() return {lane = {walls = {{10, 10, 5}}}} end},
    ['ai-builder'] = {projects_read_only = function() return {list = {}} end, qf_try = mutation},
    ['ai-wagon-way'] = {GAME = {owned = function() error('building ownership cannot name the construction maker') end}},
}
local env = setmetatable({df = df, dfhack = dfhack, xyz2pos = xyz2pos,
                          reqscript = function(name) return assert(modules[name], name) end}, {__index = _G})
assert(load(src, 'ai-feat-siege_aftermath', 't', env))()
w.feature, w.config = env.FEATURE, env.CONFIG
w.report = assert(w.feature.sections.siege_aftermath)
return w
"""


def fixture():
    need_lua()
    from lupa.lua53 import LuaRuntime

    assert FEATURE_FILE.is_file(), "the siege aftermath report feature is missing"
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute(MAP, FEATURE_FILE.read_text(encoding="utf-8"))


def candidates(report):
    rows = report.candidates
    return [(rows[i].x, rows[i].y, rows[i].z, rows[i].shape, rows[i].attribution)
            for i in range(1, len(rows) + 1)]


@test("finished access works only: identical adjacent floors carry the same unverified attribution")
def _():
    _, w = fixture()
    assert not w.feature.actions or not list(w.feature.actions.keys())
    report = w.report()
    assert report.status == "clear"
    assert candidates(report) == [
        (10, 9, 5, "FLOOR", "ownership unverified"),
        (11, 9, 5, "FLOOR", "ownership unverified"),
    ]
    assert w.mutations == 0


@test("the wall band reports completed ramps and stairs, with a stable x/y/z order")
def _():
    _, w = fixture()
    w.add(9, 11, 5, 6)    # STAIR_UPDOWN
    w.add(10, 9, 6, 4)    # constructed ramp above the player floor
    w.add(10, 8, 5, 5)    # STAIR_UP
    expected = [
        (9, 11, 5, "STAIR_UPDOWN", "ownership unverified"),
        (10, 8, 5, "STAIR_UP", "ownership unverified"),
        (10, 9, 5, "FLOOR", "ownership unverified"),
        (10, 9, 6, "RAMP", "ownership unverified"),
        (11, 9, 5, "FLOOR", "ownership unverified"),
    ]
    assert candidates(w.report()) == candidates(w.report()) == expected
    assert w.mutations == 0


@test("completed siege evidence and readable safe conditions are required before any band reads")
def _():
    scenarios = (
        ("active", "siege_active"),
        ("historical raid", "no_ended_siege"),
        ("missing", "unavailable"),
        ("unknown active", "unavailable"),
        ("unread danger", "unavailable"),
        ("danger", "danger_present"),
    )
    for state, status in scenarios:
        _, world = fixture()
        world.set_scenario(state)
        report = world.report()
        assert report.status == status, (state, report.status)
        assert not report.candidates or not candidates(report)
        assert world.band_reads == world.mutations == 0, state


@test("switch off omits the report without reading siege, danger or wall band")
def _():
    _, w = fixture()
    w.config.siege_aftermath_report_on = False
    assert w.report() is None
    assert w.siege_reads == w.danger_reads == w.band_reads == w.mutations == 0


if __name__ == "__main__":
    finish()
