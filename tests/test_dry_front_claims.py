"""Live reservation seams for wagon routes, yards, caps and firing decks."""

from harness import ROOT, finish, need_lua, test

SCRIPTS = ("ai-builder-deepdepot", "ai-builder-wagonroad", "ai-wagon-way", "ai-dry-front-claims",
           "ai-walled-yards", "ai-flush-roof", "ai-fire-deck", "ai-receiving")

WORLD = r"""
local sources = ...
local w = {site = {}, turns = 0, marks = 0, fixes = 0, saves = 0}
local mods = {}
local function module(name, env)
    if sources[name] then
        env = setmetatable(env or {}, {__index = _G})
        assert(load(sources[name], name, 't', env))()
        mods[name] = env
        return env
    end
end
function reqscript(name) return assert(mods[name], name) end
local function p(x, y, z) return {x = x, y = y, z = z} end
local function k(x, y, z) return (z * 4096 + y) * 4096 + x end
function xyz2pos(x, y, z) return p(x, y, z) end
local function get(name, default) return w.site[name] or default or {} end
local function put(name, data) w.site[name] = data; w.saves = w.saves + 1; return true end
function w.claim(fields)
    local center = p(9, 10, 9)
    center.dx, center.dy, center.standing, center.arms = 1, 0, true, {{}, {}}
    local pave = p(10, 12, 9)
    pave.stands = {p(11, 12, 9)}
    local plan = {front = center, pave = {pave}, cut = {}, jobs = {pave},
                  work = {}, support = {}, access = {}, approach = {}, bypasses = {{}, {}}, footprint = {}}
    for name, value in pairs(fields) do plan[name] = value end
    w.site['ai-overseer/dry-front'] = {plan = plan, paused = true, stage = 'complete'}
end
local e = {id = 4, x = 9, y = 10, z = 9, kind = 'surface', sealed = true,
           inside_list = {k(9, 10, 9)}, outs = {[k(8, 10, 9)] = true}}
local g = {GATES = {entrances = {e}, inside = {[k(10, 10, 9)] = true}},
           entrance = function() return e end, lid_hatch = function() end, deep_road_keys = function() return {} end}
local ground, buildings, ids = {}, {}, {}
local stone = {shape = 'WALL', material = 'STONE', outside = true}
local floor = {shape = 'FLOOR', material = 'SOIL', outside = true}
local inside_floor = {shape = 'FLOOR', material = 'STONE', outside = false}
local sky = {shape = 'EMPTY', outside = true}
local stair = {shape = 'STAIR_DOWN', material = 'STONE', outside = false}
local function tile(x, y, z)
    if w.world == 'roof' then
        if x == 10 and y == 10 and z == 10 then return sky end
        if x == 10 and y == 10 and z == 9 then return stair end
        if x == 11 and y == 10 then return z == 10 and floor or stone end
        return stone
    elseif w.world == 'deck' then
        if z == 10 and x == 17 and y == 20 then return inside_floor end
        if z == 11 and x == 20 and y == 20 then return sky end
        return stone
    end
    if x < 0 or y < 0 or x >= 40 or y >= 40 then return nil end
    if w.corridor and (x < 14 or x > 16 or z ~= 10) then return stone end
    return ground[k(x, y, z)] or floor
end
function w.ground(x, y, z, shape)
    ground[k(x, y, z)] = {shape = shape, material = 'STONE', outside = true}
end
function w.built(x, y, z, name)
    local trap = {id = 9, kind = 'Trap', name = name or 'AI trap', occ = 'Obstacle', trap_type = 5}
    buildings[k(x, y, z)], ids[trap.id] = trap, trap
end
df = {
    global = {cur_year = 250, world = {buildings = {other = {TRADE_DEPOT = {{centerx = 15, centery = 20, z = 10}}}}}},
    building = {find = function(id) return ids[id] end}, trap_type = {Lever = 7},
}
dfhack = {onStateChange = {}, buildings = {findAtTile = function(q) return buildings[k(q.x, q.y, q.z)] end}}
SC_MAP_LOADED, SC_MAP_UNLOADED, SC_WORLD_UNLOADED = 1, 2, 3
local function qf(mode, cells, z, x, y, dry)
    if dry and w.when_dry then w.when_dry(); w.when_dry = nil end
    if not dry then
        w.marks = w.marks + 1
        if mode == 'dig' then w.fixes = w.fixes + 1 end
    end
    return true
end
local b = module('ai-builder-deepdepot', {
    PARTS = {}, info = tile, ez = function(z) return z end, tile_info = tile, now_tick = function() return 1000 end,
    site_get = get, site_put = put, qf_try = qf,
    is_tree = function() return false end, tile_taken = function() return false end, job_tiles = function() return {} end,
    deep_depot_data = function() end, pasture_anchors = function() return {} end, level_areas = function() return {} end,
    court_data = function() return {x = 20, y = 20, z = 10, r = 4, door = {x = 24, y = 20}, secured = true} end,
    court_door_state = function() return 'built' end, map_size = function() return 40, 40 end,
    walk_group = function(x, y, z) local t = tile(x, y, z); return t and t.shape ~= 'WALL' and 1 or 0 end,
})
mods['ai-builder'] = b
assert(load(sources['ai-builder-wagonroad'], 'wagonroad', 't', b))()
function b.wagon_building(x, y, z) return buildings[k(x, y, z)] end
function b.remove_building(id) w.fixes = w.fixes + 1; return true end
mods['ai-util'] = {site_get = get, site_put = put, dig_forbidden = function() end,
                  abs_tick = function() return 1000 end, TICKS_PER_DAY = 1200}
mods['ai-gates'] = g
mods['ai-defence-works'] = {boxes = function() return {} end, line_bridges = function() return {} end}
mods['ai-military'] = {barracks_report = function() return {{id = 7}} end}
mods['ai-slices'] = {hunt = function(_, spec)
    if not w.pause then return 'done', spec.fn() end
    if not w.candidate then
        w.candidate, w.candidate_info = spec.fn()
        assert(w.candidate)
        return 'looking'
    end
    if not w.return_without_check and not spec.check(w.candidate, w.candidate_info) then return 'changed' end
    return 'done', w.candidate, w.candidate_info
end}
local claims = module('ai-dry-front-claims')
local way, yard = module('ai-wagon-way'), module('ai-walled-yards')
local roof, deck = module('ai-flush-roof'), module('ai-fire-deck')
module('ai-receiving')
function w.bay(x, y, z)
    w.site['ai-overseer/receiving'] = {store = {x1 = x, y1 = y, x2 = x + 1, y2 = y + 1, z = z,
        neck = {p(x, y + 2, z), p(x + 1, y + 2, z)}, state = 'ready', bay = true, depot_id = 44, gate_id = 45}}
end
function w.deck_world()
    w.world = 'deck'
    e.x, e.y, e.z = 19, 20, 10
    e.inside_list, e.outs = {k(19, 20, 10)}, {[k(20, 20, 10)] = true}
    g.GATES.inside = {[k(17, 20, 10)] = true}
    ids[7] = {centerx = 17, centery = 20, z = 10}
end
"""


def fixture(body, sources=None):
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    if sources is None:
        paths = {n: ROOT / "lua" / f"{n}.lua" for n in SCRIPTS}
        sources = {n: p.read_text(encoding="utf-8") for n, p in paths.items() if p.is_file()}
    return lua.execute(WORLD + body, lua.table_from(sources))


@test("a fresh acceptance scan rejects a wagon candidate prepared before the dry-front claim")
def _():
    fixture("""
        w.pause = true
        assert(way.step().searching and w.saves == 0)
        w.claim({work = {w.candidate[2]}})
        local reply = way.step()
        assert(not reply.ok and reply.search_outcome == 'inconclusive')
        assert(w.saves == 0 and w.fixes == 0)
    """)


@test("a wagon result returned without the slice check cannot save a newly blocked route")
def _():
    fixture("""
        w.pause = true
        assert(way.step().searching)
        w.claim({support = {w.candidate[2]}})
        w.return_without_check = true
        local reply = way.step()
        assert(not reply.ok and reply.search_outcome == 'inconclusive')
        assert(w.saves == 0 and w.fixes == 0)
    """)


@test("a saved receiving bay takes precedence over a new or already searched wagon route")
def _():
    fixture("""
        w.corridor = true
        for x = 14, 16 do w.ground(x, 30, 10, 'WALL') end
        w.bay(15, 10, 10)
        assert(not way.step().led and w.fixes == 0)
    """)
    fixture("""
        w.corridor, w.pause = true, true
        assert(way.step().searching)
        local p = w.candidate[2]
        w.bay(p.x, p.y, p.z)
        w.return_without_check = true
        local reply = way.step()
        assert(not reply.ok and reply.search_outcome == 'inconclusive')
        assert(w.saves == 0 and w.fixes == 0)
    """)


@test("a joined depot's existing road checks the bay at its mouth and on the way down")
def _():
    fixture("""
        local road = {start = p(15, 20, 10), dir = {0, 1}, depot = p(15, 24, 10),
                      tiles = {{x = 15, y = 23, z = 10, r = 'd'}}}
        for _, y in ipairs({19, 23}) do
            w.bay(15, y, 10)
            local r = b.deep_wagon_check(road)
            assert(r.state == 'blocked' and r.block.what == 'the depot transfer bay' and not r.block.fix)
        end
        assert(w.fixes == 0)
    """)


@test("the wagon search avoids an existing gate trap and preserves it when rerouting is impossible")
def _():
    fixture("""
        w.built(15, 10, 10, '')
        assert(way.step().led)
        for _, p0 in ipairs(w.site['ai-overseer/wagon_way'].path) do
            assert(p0.z ~= 10 or math.max(math.abs(p0.x - 15), math.abs(p0.y - 10)) > 1)
        end
        assert(w.fixes == 0)
    """)
    fixture("""
        w.corridor = true
        for x = 14, 16 do w.ground(x, 30, 10, 'WALL') end
        w.built(15, 10, 10, '')
        assert(not way.step().led and w.fixes == 0)
    """)


@test("an unchecked wagon result cannot promise a repair in a newly reserved bypass")
def _():
    fixture("""
        w.corridor, w.pause = true, true
        for x = 14, 16 do w.ground(x, 30, 10, 'WALL') end
        w.ground(15, 10, 10, 'BOULDER')
        assert(way.step().searching and w.candidate_info.cleared == 1)
        w.claim({bypasses = {{p(15, 10, 10)}, {p(16, 10, 10)}}})
        w.return_without_check = true
        local reply = way.step()
        assert(not reply.ok and reply.search_outcome == 'inconclusive')
        assert(w.saves == 0 and w.fixes == 0)
    """)


@test("wagons can use a bypass but cannot clear an obstruction in the reserved ground")
def _():
    fixture("""
        w.corridor = true
        w.claim({work = {p(15, 23, 10)}, support = {p(15, 22, 10)},
                 bypasses = {{p(15, 10, 10)}, {p(16, 10, 10)}}})
        assert(way.step().led)
        local path = w.site['ai-overseer/wagon_way'].path
        assert(path[#path].y == 1)
        assert(not b.wagon_lookup().surface_block(15, 10, 10))
        assert(b.wagon_lookup().surface_block(15, 22, 10))
        assert(not b.wagon_lookup().surface_block(15, 22, 11))
        for _, obstruction in ipairs({'boulder', 'trap'}) do
            if obstruction == 'boulder' then w.ground(15, 10, 10, 'BOULDER') end
            if obstruction == 'trap' then w.ground(15, 10, 10, 'FLOOR'); w.built(15, 10, 10) end
            assert(not way.step({look = true}).ok and w.fixes == 0 and w.marks == 0)
        end
    """)


@test("a reserved bypass at a saved yard's approach blocks the yard before its next mark")
def _():
    fixture("""
        local result = yard.step({kind = 'plot'})
        assert(result.ok and w.marks == 1)
        local approach = w.site['ai-overseer/walled-yards'].yards[1].approach
        local q = p(approach.x, approach.y, 10)
        w.claim({bypasses = {{q}, {p(1, 2, 3)}}})
        assert(not yard.step({kind = 'plot'}).ok and w.marks == 1)
        assert(w.site['ai-overseer/walled-yards'].yards[1].approach.x == q.x)
    """)


@test("the saved claim lists exact cells on every level and stays active when paused or completed")
def _():
    fixture("""
        local work, under, approach, access = p(11, 9, 6), p(11, 9, 5), p(12, 10, 6), p(9, 10, 6)
        w.claim({work = {work}, support = {under}, approach = {approach}, access = {access},
                 bypasses = {{p(10, 11, 6)}, {p(11, 11, 6)}}, footprint = {under, p(7, 10, 6)}})
        local boxes = claims.boxes()
        local seen = {}
        for _, box in ipairs(boxes) do
            assert(box.x1 == box.x2 and box.y1 == box.y2)
            seen[k(box.x1, box.y1, box.z)] = true
        end
        assert(#boxes == 7 and claims.load().stage == 'complete' and claims.load().paused)
        local all = claims.blocker()
        for _, point in ipairs({work, under, approach, access, p(10, 11, 6), p(11, 11, 6), p(7, 10, 6)}) do
            assert(seen[k(point.x, point.y, point.z)] and all(point.x, point.y, point.z))
        end
        assert(all(11, 9, 5, true) and all(11, 9, 6, true))
        assert(not all(11, 9, 4) and not all(10, 11, 6, true) and not all(12, 10, 6, true))
        assert(w.saves == 0)
    """)


@test("a deep-road repair cannot smooth reserved ground or ignore a hard block at its mouth")
def _():
    fixture("""
        local road = {start = p(15, 20, 10), dir = {0, 1}, depot = p(15, 24, 10),
                      tiles = {{x = 15, y = 23, z = 10, r = 'd'}}}
        w.ground(15, 20, 10, 'BOULDER')
        assert(b.deep_wagon_check(road).block.fix == 'smooth')
        w.claim({bypasses = {{p(15, 20, 10)}, {p(1, 2, 3)}}})
        local r = b.deep_wagon_check(road)
        assert(r.state == 'blocked' and r.block.fix == nil and r.block.what == 'the dry front')
        w.ground(15, 20, 10, 'FLOOR')
        w.claim({support = {p(14, 19, 10)}})
        r = b.deep_wagon_check(road)
        assert(r.state == 'blocked' and r.block.fix == nil and r.block.what == 'the dry front')
        assert(w.fixes == 0)
    """)


@test("an unread apron keeps verified overlaps and leaves the ordinary wagon survey available")
def _():
    fixture("""
        local native_fails = false
        dfhack.persistent = {getSiteData = function(key, default)
            if native_fails then error('could not read the save') end
            return w.site[key] or default
        end}
        local absent, ok = claims.load()
        assert(ok and not next(absent) and not claims.blocker() and #claims.boxes() == 0)
        w.claim({work = {p(1, 2, 3)}})
        assert(claims.blocker()(1, 2, 3, true))
        native_fails = true
        local unread, read = claims.load()
        assert(unread == nil and read == false)
        local blocked, verified = claims.blocker()
        assert(verified == false and blocked(1, 2, 3, true) and not blocked(15, 20, 10, true),
               'an unread apron denied an unrelated tile or discarded a verified overlap')
        local boxes, boxes_verified = claims.boxes()
        assert(boxes_verified == false and #boxes == 1 and boxes[1].z == 3)
        assert(way.step().ok and w.saves == 1)
        native_fails = false
        w.site['ai-overseer/dry-front'] = nil
        local cleared, cleared_read = claims.load()
        assert(cleared_read and not next(cleared))
        native_fails = true
        blocked, verified = claims.blocker()
        assert(not blocked and verified == false, 'record deletion left stale overlaps')
    """)


@test("a malformed footprint or pending job is unread and cannot replace verified claims")
def _():
    fixture("""
        local k = 'ai-overseer/dry-front'
        w.claim({support = {p(15, 20, 9)}})
        assert(claims.blocker()(15, 20, 9, true))
        for _, malformed in ipairs({
            {plan = {work = 'unread'}},
            {plan = {access = {p(8, 9, 10), false}}},
            {plan = {support = {[3] = p(3, 4, 5)}}},
            {plan = {bypasses = {false}}},
            {plan = {work = {p(1, 2, 3)}}, pending = {id = 12}},
            {plan = {front = {arms = {{false}}}}},
        }) do
            w.claim(malformed.plan)
            w.site[k].pending = malformed.pending
            local state, read = claims.load()
            assert(not state and read == false, 'accepted a malformed apron')
            local blocked, verified = claims.blocker()
            assert(verified == false and blocked(15, 20, 9, true) and not blocked(1, 2, 3, true))
        end
        dfhack.onStateChange['ai-dry-front-claims'](SC_MAP_UNLOADED)
        local blocked, verified = claims.blocker()
        assert(not blocked and verified == false, 'a new map inherited the previous reservations')
    """)


@test("a roof checks its clearance and support on the lower level, including a late claim")
def _():
    fixture("""
        w.world = 'roof'
        w.claim({access = {p(10, 10, 9)}})
        assert(not roof.step({entrance_id = 4}).ok and w.marks == 0)
        w.site['ai-overseer/dry-front'] = nil
        w.when_dry = function() w.claim({support = {p(11, 10, 9)}}) end
        assert(not roof.step({entrance_id = 4}).ok and w.marks == 0)
        assert(w.saves == 0 and w.site['ai-overseer/flush-roofs'] == nil)
        assert(not roof.step({entrance_id = 4}).ok and w.marks == 0)
    """)


@test("a deck checks the roof shell and its lower support before selecting or renewing work")
def _():
    fixture("""
        w.deck_world()
        w.claim({bypasses = {{p(17, 21, 12)}, {p(1, 2, 3)}}})
        assert(not deck.step({entrance_id = 4}).ok and w.marks == 0)
        w.site['ai-overseer/dry-front'] = nil
        assert(deck.step({entrance_id = 4}).ok and w.marks == 1)
        w.claim({support = {p(18, 20, 10)}})
        assert(not deck.step({entrance_id = 4}).ok and w.marks == 1)
        assert(w.site['ai-overseer/fire-deck'].deck ~= nil)
    """)


@test("a claim made during preflight prevents conflicting yard and deck records as well as marks")
def _():
    fixture("""
        w.when_dry = function() w.claim({access = {p(25, 20, 10)}}) end
        assert(not yard.step({kind = 'plot'}).ok)
        assert(w.saves == 0 and w.marks == 0 and w.site['ai-overseer/walled-yards'] == nil)
        w.site['ai-overseer/dry-front'] = nil
        w.deck_world()
        w.when_dry = function() w.claim({bypasses = {{p(17, 21, 12)}, {}}}) end
        assert(not deck.step({entrance_id = 4}).ok)
        assert(w.saves == 0 and w.marks == 0 and w.site['ai-overseer/fire-deck'] == nil)
    """)


if __name__ == "__main__":
    finish()
