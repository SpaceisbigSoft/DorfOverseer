--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-decor (0.109.2, brain/features/f_decor.py): what a room is worth finishing, how far the halls are
-- finished, and a workshop put up in a hall that stands.
--
--   section halls          ai-builder-projects-polish halls_report: {list = [{id, kind, elevation, state, tiles, smooth
--                          and engraved (percent), value, days (since it was read)}], finished, unread, tiles, smooth,
--                          to_engrave, engraved, value}, and no_shop_room: no workshop hall had room lately
--   action shop_in_hall    {shops}: 3x3 workshops and furnaces, each one building on free floor in one of the AI's
--                          workshop halls; no level dug, no building slot taken. The night of 24 Dec: C's kiln
--                          was refused 12 times and F's twice ("already N unfinished building projects"), such halls standing.
--   ranker()               f(x, y, z) -> the worth of finishing that tile's rock: 1 the most (RANK)

-- The nobles' own rooms, then ai-builder's POLISH_ORDER (dining, temple, tavern, bedrooms...): up to GOOD, rooms people
-- use. Then what is nobody's level (the player's marks, an archers' wall), the dead, the shops, corridors, stores.
GOOD = 12
RANK = {tombs = 13, landmark = 13, unknown = 14, workshops = 20, corridor = 21, stairwell = 21, storage = 22, farms = 23,
        were_cells = 23, well = 23, way_in = 23}

SHOP_KEYS = {Kiln = 'ek', Tanners = 'wn', Ashery = 'wy', SoapMaker = 'wS', Smelter = 'es', WoodFurnace = 'ew', GlassFurnace = 'eg',
             MetalsmithsForge = 'wf', Butchers = 'wu', Fishery = 'wh', Farmers = 'ww', Loom = 'wo', Clothiers = 'wk',
             Leatherworks = 'we', Jewelers = 'wj', Bowyers = 'wb', Mechanics = 'wt', Craftsdwarfs = 'wr', Masons = 'wm',
             Carpenters = 'wc', Kitchen = 'wz', Still = 'wl'}
FURNACES = {Kiln = true, Smelter = true, WoodFurnace = true, GlassFurnace = true}
NO_ROOM_DAYS = 3

local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function reject(why) return {ok = false, rejected = true, error = why} end

-- --- the worth of a room -------------------------------------------------------------

GAME = GAME or {}
-- the zones the fort's office holders own: {{x1, y1, x2, y2, z}}
GAME.noble_rooms = function()
    local out = {}
    for _, u in ipairs(U.report_citizens(true)) do
        local ok, np = pcall(dfhack.units.getNoblePositions, u)
        if ok and np and #np > 0 then
            for _, z in ipairs(u.owned_buildings) do
                table.insert(out, {x1 = z.x1, y1 = z.y1, x2 = z.x2, y2 = z.y2, z = z.z})
            end
        end
    end
    return out
end

MAP = MAP or {}          -- {day, at = {[z] = {[y * 4096 + x] = rank}}}: every level's tiles, made once a game day

local function make_map(b, list)
    local at = {}
    local function set(x, y, z, r, over)
        local l = at[z]
        if not l then l = {}; at[z] = l end
        local k = y * 4096 + x
        if over or not l[k] or r < l[k] then l[k] = r end
    end
    for _, p in ipairs(list) do
        local a = b.anchor_of(p)
        if p.phase ~= 'cancelled' and type(a) == 'table' then
            local r = b.POLISH_ORDER[p.kind] or RANK[p.kind] or RANK.unknown
            local way = {}
            for _, l in ipairs(type(p.links) == 'table' and p.links or {}) do
                if type(l) == 'table' and l.x and l.y then way[l.y * 4096 + l.x] = true end
            end
            local own = b.layouts.tiles_from_dig(b.cells_of(p, 'dig'))
            for x, col in pairs(own) do
                local left, right = own[x - 1] or {}, own[x + 1] or {}
                for y in pairs(col) do
                    local rr = way[y * 4096 + x] and RANK.corridor or r
                    if col[y - 1] and col[y + 1] and left[y] and right[y] then
                        set(a.x + x, a.y + y, p.z, rr)
                    else
                        -- (a wall is its room's: the ring round the floor; the better of two rooms')
                        for dx = -1, 1 do for dy = -1, 1 do set(a.x + x + dx, a.y + y + dy, p.z, rr) end end
                    end
                end
            end
        end
    end
    -- the nobles' rooms, wherever they are, with their walls
    pcall(function()
        for _, z in ipairs(GAME.noble_rooms()) do
            for x = z.x1 - 1, z.x2 + 1 do for y = z.y1 - 1, z.y2 + 1 do set(x, y, z.z, 1, true) end end
        end
    end)
    -- (0.110 6.3) the hall in hand before all else, with its walls: its level may have left the projects' list long ago
    pcall(function()
        local z = reqscript('ai-feat-showhalls').in_hand()
        if z then for x = z.x1 - 1, z.x2 + 1 do for y = z.y1 - 1, z.y2 + 1 do set(x, y, z.z, 0, true) end end end
    end)
    return at
end

function changed() MAP = {} end        -- (0.110 6.3) another hall in hand: made anew at the next look

function ranker()
    local b = B()
    local day = U.abs_tick() // 1200
    if not (MAP.at and MAP.day == day) then
        MAP = {day = day, at = make_map(b, b.projects_read_only().list)}
    end
    local at = MAP.at
    return function(x, y, z) return at[z] and at[z][y * 4096 + x] or RANK.unknown end
end

-- --- a workshop in a hall that stands --------------------------------------------------

-- kinds placed and not built yet
GAME.unbuilt = function(kind)
    local list = FURNACES[kind] and df.global.world.buildings.other.FURNACE_ANY or df.global.world.buildings.other.WORKSHOP_ANY
    local names = FURNACES[kind] and df.furnace_type or df.workshop_type
    for _, x in ipairs(list) do
        if names[x.type] == kind and x:getBuildStage() < x:getMaxBuildStage() then return true end
    end
    return false
end

NO_ROOM = NO_ROOM or {}       -- {at}: the last look that found none
WORKING_REST = WORKING_REST or {}

local function no_room()
    return NO_ROOM.at ~= nil and U.abs_tick() >= NO_ROOM.at and U.abs_tick() - NO_ROOM.at < NO_ROOM_DAYS * 1200
end

-- (0.109.2) A 3x3 workshop of `key` on free floor in one of the AI's workshop halls, never elsewhere; not where a
-- level still being dug is to have its own. `none`: no hall has room.
function place_hall_shop(kind, key, dry_run, working)
    local S = reqscript('ai-siege')
    local G = S.gates()
    local inside = (G.GATES or {}).inside
    if not inside then return {ok = false, rejected = true, error = 'the fort is not mapped yet'} end
    local ctx, T = S.shop_context(), S.SHOP_PARTS.reader()
    pcall(function()
        local B = S.builder()
        for _, p in ipairs(B.load_projects().list) do
            if p.phase == 'dig' then
                local a = B.anchor_of(p)
                for _, c in ipairs(B.cells_of(p, 'build')) do
                    local x, y = a.x + c.x, a.y + c.y
                    table.insert(ctx.taken, {x1 = x - 1, y1 = y - 1, x2 = x + 1, y2 = y + 1, z = p.z})
                end
            end
        end
    end)
    local fits = S.SHOP_PARTS.fits({}, inside, T, S.shop_purpose_test(ctx), 1)
    local from = (ctx.starts or {})[1] or {x = 0, y = 0, z = 0}
    local candidates = type(working) == 'table' and {} or nil
    local best, best_d
    for _, r in ipairs(ctx.rooms) do
        for y = r.y1 + 1, r.y2 - 1 do
            for x = r.x1 + 1, r.x2 - 1 do
                if inside[(r.z * 4096 + y) * 4096 + x] == true and fits(x, y, r.z) then
                    local d = math.abs(x - from.x) + math.abs(y - from.y) + 3 * math.abs(r.z - from.z)
                    local p = {x = x, y = y, z = r.z}
                    if not best_d or d < best_d then best, best_d = p, d end
                    if candidates and #candidates < 32 then candidates[#candidates + 1] = p end
                end
            end
        end
    end
    if not best then return {ok = false, rejected = true, none = true, error = ('no workshop hall has a free 3x3 for a %s'):format(kind)} end
    if candidates then
        local W
        local ok, preferred, searching, _, deadline = pcall(function()
            W = reqscript('ai-working-halls')
            return W.choose(kind, working, ctx, G, best, candidates, dry_run)
        end)
        if ok and searching then return {ok = false, searching = true, error = 'still checking nearby workshop supply paths'} end
        if ok and preferred and fits(preferred.x, preferred.y, preferred.z) then
            local place = S.SHOP_PARTS.place
            local ran, dry = pcall(place, {}, G, key, kind, false, true, 1, preferred)
            if ran and type(dry) == 'table' and dry.ok then
                if dry_run then dry.working_hall = true; return dry end
                local checked, current, route, gates = pcall(function()
                    local live = S.gates()
                    local choice, _, proof = W.choose(kind, working, ctx, live, best, {preferred}, true, deadline)
                    return choice, proof, live
                end)
                if checked and current then
                    local called, result = pcall(place, {}, gates, key, kind, false, false, 1, current)
                    if called and type(result) == 'table' and result.ok then
                        pcall(W.remember, kind, current, route)
                        result.working_hall = true
                        return result
                    end
                    WORKING_REST[kind] = U.abs_tick()
                    -- A native failure can still leave a building. Only try the old slot after a fresh empty read.
                    local known, empty = pcall(function()
                        if GAME.unbuilt(kind) ~= false then return false end
                        local live = S.SHOP_PARTS.reader()
                        for x = current.x - 1, current.x + 1 do for y = current.y - 1, current.y + 1 do
                            local t = live(x, y, current.z)
                            if not t or t.occupied then return false end
                        end end
                        return true
                    end)
                    if not (known and empty) then
                        pcall(W.remember, kind, current, route)
                        return called and type(result) == 'table' and result or reject('the workshop write could not be verified')
                    end
                end
            elseif not dry_run then
                WORKING_REST[kind] = U.abs_tick()
            end
        end
    end
    return S.SHOP_PARTS.place({}, G, key, kind, false, dry_run, 1, best)
end

function shop_in_hall(a)
    local shops = type(a.shops) == 'table' and a.shops or {}
    if #shops < 1 or #shops > 3 then return reject('shop_in_hall needs shops, 1 to 3 names') end
    for _, k in ipairs(shops) do
        if not SHOP_KEYS[k] then return reject('shop_in_hall: no 3x3 workshop ' .. tostring(k)) end
        if GAME.unbuilt(k) then return {ok = false, rejected = true, waiting = true, error = ('a %s is placed already and waits to be built'):format(k)} end
    end
    if no_room() then return reject('no workshop hall has a free 3x3 (looked lately)') end
    local out = {ok = true, placed = {}, dry_run = a.dry_run == true or nil}
    for _, k in ipairs(shops) do
        local working, rested = #shops == 1 and a.working_hall or nil, WORKING_REST[k]
        if rested then
            local ago = U.abs_tick() - rested
            if ago >= 0 and ago < NO_ROOM_DAYS * 1200 then working = nil end
        end
        local r = place_hall_shop(k, SHOP_KEYS[k], a.dry_run == true, working)
        if not r.ok then
            if r.none and not a.dry_run then NO_ROOM = {at = U.abs_tick()} end
            if #out.placed == 0 then return r end
            out.left, out.error = k, r.error
            break
        end
        table.insert(out.placed, {kind = k, x = r.at.x, y = r.at.y, z = r.at.z, working_hall = r.working_hall})
    end
    return out
end

function section()
    local out = B().halls_report()
    out.no_shop_room = no_room() or nil
    return out
end

local function forget()
    MAP, NO_ROOM, WORKING_REST = {}, {}, {}
    pcall(function() B().HALLS = {} end)
    pcall(function() reqscript('ai-working-halls').reset() end)
end

FEATURE = {
    name = 'decor',
    actions = {shop_in_hall = shop_in_hall},
    dry_ok = {'shop_in_hall'},
    sections = {halls = section},
    ensure = function() reqscript('ai-working-halls').watch() end,
    on_load = forget,
    on_unload = forget,
}
