-- (0.110 2.1) The reserve: a sealed cistern beside the cavern lake, under its own well.
--
-- Why: every well of the night forts of 24 Dec hung on one cavern layer through one hatch; with the hatch shut there
-- was no water at all, no bucket cistern ever got past 2/7, and the old cistern (ai-builder-cistern: a room right
-- under a fort floor, its water 0-8 levels over it) can't use a lake 15-30 levels down: 1,548 searches, no plan.
--
--     zw   fort level   gallery .... [ well room 4x3: W well, S stair (floored over later), L lever ]
--      :   solid rock                  W's shaft, one tile wide   S's stair column beside it (the miners' way)
--     zr   lake's top level   lake ~~ plug - tunnel - gate - [ room 5x5 ]
--
-- What makes it safe (each checked on the map before anything is dug, and again before the plug):
--   * water stands no higher than its own surface: the room is on the lake's TOP level with no water a level up
--     anywhere in the part of the lake walked, no river in it, and the fort's floor is two levels up at least;
--   * the room, tunnel, stair and shaft have natural rock all round: nothing else opens into the cavern;
--   * the stair is taken away before the water comes: its top channelled, a built floor over it (no creature breaks a
--     built floor); what is left is the one-tile shaft under the well, over a full room;
--   * the gate stands and works before anybody digs towards the water: the tunnel beyond it is dug with the gate open
--     and watched (wet: shut at once), then the gate is tried shut, still dry (`proven`);
--   * its own rock is kept from every dig and site search of the AI (ai-util dig_keep_off);
--   * the plug is dug by DFHack's dig-now with nobody below. Before every opening, a refill's too: the whole lake is
--     walked again, the rock round the water is whole, nobody is below, no great beast could be at the lake's side in
--     time (ai-shaft-reach) and no enemy is near it. While it stands open a watcher looks every 100 ticks, until the
--     gate itself reads shut. Full: shut, and the lake's beasts don't matter to this well any more;
--   * switched off (`close`): its gate shut, an open stair closed;
--   * the gate gone: the well is taken down and floored over (the shaft is a way up then).
-- Stages: dig, gate, link, try_open, tunnel, try_shut, shaft, top, floor, well, plug, filling, done | capping, capped
-- (0.111) With `seal` the room lies a level lower and, once full, the way to the lake is walled up from the inside:
-- ai-lake-cistern-seal.lua, stages drain, down, wall, (floor), done; unwall before a refill.
--
--   step(opts)      the action `lake_cistern`: {dry_run, open_caverns, close}
--   ensure()        after a load and every few seconds: its rock kept off, an open gate watched
--   report()        the section's row
--   boxes()         the tiles it holds, for site searches: {{x1, y1, x2, y2, z}}
--@ module = true

KEY = 'ai-overseer/lake_cistern'
HALF = 2
TUNNEL_MAX = 30
GALLERY_MAX = 40
LEVELS_MAX = 4
COLUMN_MAX = 60           -- levels from the fort floor down to the lake
LAKE_MIN = 200            -- tiles of the lake walked at least
LAKE_LOOK = 40000         -- ...and at most, whole: looked at for water a level up and for a river (past it: refused)
TRIES = 3                 -- the gate pulled this often without an answer: its link is looked at again; as often: given up
KEEP = 'lake_cistern'
KEEP_WHY = 'the rock of the water reserve'
SLICE = 0.12              -- seconds of a call's search
FULL, LOW = 6, 4          -- of 7: shut at, refilled under
FILL_DAYS = 28            -- open this long and not full: shut, and said
RETRY_DAYS = 112          -- after a search with no place
SPAN = 60                 -- the search's box round the lake's nearest tile
WATCH = WATCH or {on = false}
SEARCH = SEARCH or nil
ONLY = nil                -- {[cavern] = true}: the caverns a search may look in (nil: every one)
CHECK = CHECK or nil      -- the lake walked again before an opening
KEPT = KEPT or nil        -- the plan whose rock is kept off now
SEAL = false              -- plan the shape that can be walled up (the brain's water_reserve_seal_on)

local function S() return SEALER or reqscript('ai-lake-cistern-seal') end
local function zb(p) return p.zb or p.zr end                      -- the room's level

local DIR4 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
local NATURAL = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-lake-cistern'] = function(sc)
        if sc == SC_MAP_UNLOADED then
            WATCH, SEARCH, CHECK, KEPT = {on = false}, nil, nil, nil
            pcall(function() reqscript('ai-util').dig_keep_off(KEEP, nil) end)
        end
    end
end

function B() return BUILDER or reqscript('ai-builder') end
local function T(x, y, z) return B().tile_info(x, y, z) end
local function now() return B().now_tick() end
function load_state() local d = B().site_get(KEY); return type(d) == 'table' and d or {} end
function save_state(d)
    B().site_put(KEY, d, true); keep_off(d)
    pcall(function() reqscript('ai-feat-works_finish').forget() end)
end
local function key(x, y) return x * 4096 + y end
local function log(msg) pcall(function() print('[ai-lake-cistern] ' .. msg) end) end

-- a wall of natural rock, nothing wet or warm in it. The cavern's own rim may carry the cavern's feature flag.
function rock(t)
    return t ~= nil and t.shape == 'WALL' and not t.liquid and not t.aquifer and not t.warm and NATURAL[t.material] == true
end
local function lake(t)
    return t ~= nil and t.liquid and not t.magma and not t.salt and (t.depth or 0) >= 4
        and t.material ~= 'RIVER' and t.material ~= 'BROOK'
end
function tile(x, y, z) return T(x, y, z) end
local function capped(t) return t ~= nil and (t.shape == 'WALL' or t.shape == 'FLOOR') and not t.liquid end

-- == The place ==

function sources()
    local ok, w = pcall(function() return LAST_SURVEY or reqscript('ai-water').last() end)
    local out = {}
    for _, b in ipairs(ok and type(w) == 'table' and type(w.waters) == 'table' and w.waters or {}) do
        if b.kind == 'cavern' and type(b.nearest) == 'table' and (tonumber(b.salt_share) or 0) == 0
                and (tonumber(b.tiles) or 0) >= LAKE_MIN and math.tointeger(b.nearest.x) then
            if not ONLY or ONLY[tostring(b.cavern)] then table.insert(out, b) end
        end
    end
    return out
end

-- The lake's part round (x, y) on level z: {tiles, high (water a level up), river}
local function look_at_lake(x, y, z, breath)
    local seen, q, h, high, river, part = {[key(x, y)] = true}, {{x, y}}, 1, false, false, false
    while h <= #q do
        breath()
        local c = q[h]; h = h + 1
        local up = T(c[1], c[2], z + 1)
        if up and up.liquid then high = true break end
        for _, d in ipairs(DIR8) do
            local nx, ny = c[1] + d[1], c[2] + d[2]
            if not seen[key(nx, ny)] then
                seen[key(nx, ny)] = true
                local t = T(nx, ny, z)
                if t and t.liquid and (t.material == 'RIVER' or t.material == 'BROOK') then river = true end
                if t and t.liquid and not t.magma then
                    if #q < LAKE_LOOK then table.insert(q, {nx, ny}) else part = true end
                end
            end
        end
        if part then break end
    end
    return {tiles = #q, high = high, river = river, part = part, list = q}
end

function lake_bad(L)
    if L.river then return 'a river runs into it' end
    if L.high then return 'its water stands a level higher elsewhere' end
    if L.part then return ('it is too big to walk whole (over %d tiles)'):format(LAKE_LOOK) end
    return nil
end

-- From the lake's shore through solid rock: every tile a tunnel may use, how far, and the next one to the water.
local function shore_walk(L, z, box, breath)
    local far, nxt, q, h = {}, {}, {}, 1
    local function free(x, y, plug)
        if not rock(T(x, y, z)) or not capped(T(x, y, z + 1)) or not capped(T(x, y, z - 1)) then return false end
        for _, d in ipairs(DIR8) do
            local t = T(x + d[1], y + d[2], z)
            if not (rock(t) or (plug and t and t.liquid and not t.magma)) then return false end
        end
        return true
    end
    for _, c in ipairs(L.list) do
        for _, d in ipairs(DIR4) do
            local x, y = c[1] + d[1], c[2] + d[2]
            breath()
            if far[key(x, y)] == nil and x > box.x1 and x < box.x2 and y > box.y1 and y < box.y2
                    and lake(T(c[1], c[2], z)) and free(x, y, true) then
                far[key(x, y)], nxt[key(x, y)] = 1, {c[1], c[2], water = true}
                table.insert(q, {x, y})
            end
        end
    end
    while h <= #q do
        breath()
        local c = q[h]; h = h + 1
        local n = far[key(c[1], c[2])]
        if n < TUNNEL_MAX then
            for _, d in ipairs(DIR4) do
                local x, y = c[1] + d[1], c[2] + d[2]
                if far[key(x, y)] == nil and x > box.x1 and x < box.x2 and y > box.y1 and y < box.y2 then
                    far[key(x, y)] = false
                    if free(x, y, false) then
                        far[key(x, y)], nxt[key(x, y)] = n + 1, {c[1], c[2]}
                        table.insert(q, {x, y})
                    end
                end
            end
        end
    end
    return far, nxt, q
end

local function room_ok(cx, cy, z)
    for y = cy - HALF - 1, cy + HALF + 1 do
        for x = cx - HALF - 1, cx + HALF + 1 do
            if not rock(T(x, y, z)) then return false end
            if math.abs(x - cx) <= HALF and math.abs(y - cy) <= HALF
                    and not (capped(T(x, y, z + 1)) and capped(T(x, y, z - 1))) then return false end
        end
    end
    return true
end

local function column_ok(cx, cy, z1, z2)
    for z = z1, z2 do
        for y = cy - 1, cy + 1 do
            for x = cx - 1, cx + 2 do if not rock(T(x, y, z)) then return false, z end end
        end
    end
    return true
end

local function inside(list, x, y, z) return list and B().inside_any(list, x, y, z) end

-- The well room on zw (solid now), its gallery to a floor the citizens reach: {{x, y}...} from the fort's floor on.
-- a tile the gallery may run through; and one it may come out on
local function gallery_dry(x, y, zw, groups)
    for _, d in ipairs(DIR8) do
        local s = T(x + d[1], y + d[2], zw)
        if not s or s.liquid or s.aquifer or s.warm or s.outside then return false end
        -- beside an open tile only where it is the fort's own: a dry cavern's floor, or a hollow nobody has
        -- seen, would be let into the fort long before any gate stands
        if s.shape ~= 'WALL' and (s.feature or not groups[B().walk_group(x + d[1], y + d[2], zw)]) then return false end
    end
    return true
end
local function gallery_end(x, y, zw, groups)
    local t = T(x, y, zw)
    if not (t and t.shape == 'FLOOR' and not t.liquid and not t.outside and not t.building and not t.feature
            and groups[B().walk_group(x, y, zw)]) then return false end
    for _, z in ipairs(B().zone_types and B().zone_types(x, y, zw) or {}) do
        if z ~= 'MeetingHall' then return true, false end
    end
    return true, true
end

local function gallery(cx, cy, zw, groups, taken, breath)
    for y = cy - 2, cy + 2 do
        for x = cx - 2, cx + 3 do
            local t = T(x, y, zw)
            if not rock(t) or inside(taken, x, y, zw) then return nil end
        end
    end
    local prev, q, h = {}, {}, 1
    for y = cy - 1, cy + 1 do for x = cx - 1, cx + 2 do prev[key(x, y)] = false end end
    local function add(x, y, p, n)
        if prev[key(x, y)] == nil then prev[key(x, y)] = p or false; table.insert(q, {x, y, n}) end
    end
    for x = cx - 1, cx + 2 do add(x, cy - 2, nil, 1); add(x, cy + 2, nil, 1) end
    for y = cy - 1, cy + 1 do add(cx - 2, y, nil, 1); add(cx + 3, y, nil, 1) end
    while h <= #q do
        breath()
        local c = q[h]; h = h + 1
        local x, y, n = c[1], c[2], c[3]
        local t = T(x, y, zw)
        local floor, quiet = gallery_end(x, y, zw, groups)
        if floor then
            if quiet then
                local path, p = {}, prev[key(x, y)]
                while p do table.insert(path, {x = p[1], y = p[2]}); p = prev[key(p[1], p[2])] end
                return path, {x = x, y = y}
            end
        elseif rock(t) and n < GALLERY_MAX and not inside(taken, x, y, zw) then
            if gallery_dry(x, y, zw, groups) then for _, d in ipairs(DIR4) do add(x + d[1], y + d[2], {x, y}, n + 1) end end
        end
    end
    return nil
end

local function taken_now()
    local taken = {}
    for _, p in ipairs((B().load_projects() or {}).list or {}) do
        if type(p.area) == 'table' and p.phase ~= 'cancelled' then table.insert(taken, p.area) end
    end
    pcall(B().add_work_boxes, taken)
    return taken
end

-- The whole search; breath() rests between slices. plan, or nil and why (every source's own reason).
function find_place(breath)
    breath = breath or function() end
    local srcs, whys = sources(), {}
    if #srcs == 0 then return nil, 'the survey knows no fresh cavern lake', true end
    local area = B().fort_scan_area(GALLERY_MAX)
    if not area then return nil, 'no citizens' end
    local taken = taken_now()
    local levels = {}
    for _, l in ipairs(area.levels) do if #levels < 8 then table.insert(levels, l.z) end end
    table.sort(levels)
    for _, b in ipairs(srcs) do
        local function no(why) table.insert(whys, ('%s: %s'):format(tostring(b.cavern or 'the cavern lake'), why)) end
        local zr = math.tointeger(b.z2) or b.nearest.z
        local sx, sy
        -- the lake's own top level near its nearest tile
        for r = 0, 12 do
            for y = b.nearest.y - r, b.nearest.y + r do
                for x = b.nearest.x - r, b.nearest.x + r do
                    if not sx and lake(T(x, y, zr)) then sx, sy = x, y end
                end
            end
            if sx then break end
        end
        if not sx then no('its top level has no deep water near') else
            local L = look_at_lake(sx, sy, zr, breath)
            local bad = lake_bad(L)
            if bad then no(bad)
            elseif L.tiles < LAKE_MIN then no(('only %d tiles of water'):format(L.tiles))
            else
                local mx, my = math.floor(area.cx), math.floor(area.cy)
                local box = {x1 = math.max(area.x1, math.min(mx, sx) - SPAN), x2 = math.min(area.x2, math.max(mx, sx) + SPAN),
                             y1 = math.max(area.y1, math.min(my, sy) - SPAN), y2 = math.min(area.y2, math.max(my, sy) + SPAN)}
                local far, nxt, tiles = shore_walk(L, zr, box, breath)
                local rooms, columns, zs = 0, 0, {}
                for _, z in ipairs(levels) do
                    if z >= zr + 3 and z - zr <= COLUMN_MAX and #zs < LEVELS_MAX then table.insert(zs, z) end
                end
                -- a room for each tile its tunnel may end in, the shortest way to the fort's middle first
                local cand, had = {}, {}
                for _, q in ipairs(tiles) do
                    if far[key(q[1], q[2])] >= 2 then
                        for _, d in ipairs(DIR4) do
                            local cx, cy = q[1] + d[1] * (HALF + 1), q[2] + d[2] * (HALF + 1)
                            if not had[key(cx, cy)] then
                                had[key(cx, cy)] = true
                                table.insert(cand, {cx, cy, q[1], q[2], far[key(q[1], q[2])]
                                                    + math.abs(cx - mx) + math.abs(cy - my)})
                            end
                        end
                    end
                end
                table.sort(cand, function(p, q) return p[5] < q[5] end)
                for _, c in ipairs(cand) do
                    breath()
                    local cx, cy = c[1], c[2]
                    local zroom, seal, land = zr, nil, nil
                    if SEAL then
                        zroom = zr - 1
                        seal, land = S().shape_ok(_ENV, cx, cy, c[3], c[4], zr)
                    end
                    if #zs > 0 and (seal or not SEAL) and room_ok(cx, cy, zroom) then
                        rooms = rooms + 1
                        local good, bad = column_ok(cx, cy, zr + 1, zs[1] - 1)
                        if good then
                            columns = columns + 1
                            for _, zw in ipairs(zs) do
                                if not column_ok(cx, cy, zr + 1, zw - 1) then break end
                                local g, from = gallery(cx, cy, zw, area.groups, taken, breath)
                                if g then
                                    -- the tunnel from the room's side out to the water
                                    local path, x, y, water = {}, c[3], c[4], nil
                                    while true do
                                        table.insert(path, {x = x, y = y})
                                        local n = nxt[key(x, y)]
                                        if n.water then water = {x = n[1], y = n[2]} break end
                                        x, y = n[1], n[2]
                                    end
                                    -- the tunnel never runs back through the room's ring
                                    local clear = true
                                    for i = 2, #path do
                                        if math.abs(path[i].x - cx) <= HALF + 1 and math.abs(path[i].y - cy) <= HALF + 1 then clear = false end
                                    end
                                    if clear then
                                        return {v = 1, x = cx, y = cy, zw = zw, zr = zr, gallery = g, from = from,
                                                tunnel = path, gate = path[1], plug = path[#path], water = water,
                                                stair = {x = cx + 1, y = cy}, lever = {x = cx + 2, y = cy + 1},
                                                seal = seal, land = land, zb = seal and zroom or nil,
                                                cavern = b.cavern, lake = L.tiles}
                                    end
                                end
                            end
                        end
                    end
                end
                no(#zs == 0 and ('no fort level the dwarves use lies 3-%d levels over it'):format(COLUMN_MAX)
                   or #cand == 0 and 'no solid rock beside it within the fort\'s reach'
                   or rooms == 0 and ('no 5x5 room of solid rock within %d tiles of its shore'):format(TUNNEL_MAX)
                   or columns == 0 and ('%d rooms, but the cavern or a dug place lies over each of them'):format(rooms)
                   or ('%d places, none within %d tiles of rock from a fort floor'):format(columns, GALLERY_MAX))
            end
        end
    end
    return nil, table.concat(whys, '; '), true
end

-- A place found in the frames waits up to a day for the next call: is it all rock still, its gallery's end a floor? (review) And what
-- lies beside the way: a dig meanwhile may have let a cavern in there, or cut its end off from the citizens
local function still_rock(p)
    if not p then return true end
    if not room_ok(p.x, p.y, p.zb or p.zr) or not column_ok(p.x, p.y, p.zr + 1, p.zw) then return false end
    if p.seal and not S().shape_ok(_ENV, p.x, p.y, p.gate.x, p.gate.y, p.zr) then return false end
    for _, c in ipairs(p.tunnel) do if not rock(T(c.x, c.y, p.zr)) then return false end end
    local area = B().fort_scan_area(GALLERY_MAX)
    if not area then return false end
    local taken = taken_now()
    for y = p.y - 2, p.y + 2 do
        for x = p.x - 2, p.x + 3 do if not rock(T(x, y, p.zw)) or inside(taken, x, y, p.zw) then return false end end
    end
    for _, c in ipairs(p.gallery) do
        if not rock(T(c.x, c.y, p.zw)) or inside(taken, c.x, c.y, p.zw) or not gallery_dry(c.x, c.y, p.zw, area.groups) then return false end
    end
    for i, c in ipairs(p.tunnel) do
        if not capped(T(c.x, c.y, p.zr + 1)) or not capped(T(c.x, c.y, p.zr - 1)) then return false end
        for _, d in ipairs(DIR8) do
            local t = T(c.x + d[1], c.y + d[2], p.zr)
            if not rock(t) and not (i == #p.tunnel and t and t.liquid and not t.magma) then return false end
        end
    end
    local floor, quiet = gallery_end(p.from.x, p.from.y, p.zw, area.groups)
    return floor and quiet
end

-- Is a place being looked for? (one nobody asks about any more: no)
function searching()
    if SEARCH then return true end
    local ok, yes = pcall(function()
        local Z = reqscript('ai-slices')
        local h = Z.HUNTS.lake_cistern
        return h ~= nil and now() >= h.at and now() - h.at <= Z.HUNT_DAYS * 1200
    end)
    return ok and yes or nil
end

-- The search spread over the calls: 'looking' | 'done', plan, why, whole
-- (0.119) and over the frames between two calls, as the other site searches are (ai-slices). The two games of 28 Dec: a call a
-- game day, 0.12 s each: 20 and 47 days before a place was named
local function search()
    local oks, Z = pcall(reqscript, 'ai-slices')
    if oks and type(Z) == 'table' and type(Z.hunt) == 'function' and Z.HUNT_ON then
        local only = {}
        for c in pairs(ONLY or {}) do table.insert(only, c) end
        table.sort(only)
        local ok, st, plan, why, whole = pcall(Z.hunt, 'lake_cistern', {key = tostring(SEAL) .. '|' .. (ONLY and table.concat(only, ',') or 'all'),
                                                                        now = now(), fn = find_place, check = still_rock})
        if not ok then return 'done', nil, 'the search failed: ' .. tostring(st):sub(1, 160), false end
        if st == 'looking' or st == 'done' then return st, plan, why, whole end
        return 'done', nil, 'the search was given up: ' .. tostring(st), false
    end
    if not SEARCH then
        SEARCH = {calls = 0}
        SEARCH.co = coroutine.create(function()
            return find_place(function()
                if os.clock() > SEARCH.till then coroutine.yield() end
            end)
        end)
    end
    SEARCH.calls, SEARCH.till = SEARCH.calls + 1, os.clock() + SLICE
    local ok, plan, why, whole = coroutine.resume(SEARCH.co)
    if ok and coroutine.status(SEARCH.co) ~= 'dead' then return 'looking', nil, nil, SEARCH.calls end
    SEARCH = nil
    if not ok then return 'done', nil, 'the search failed: ' .. tostring(plan):sub(1, 160), false end
    return 'done', plan, why, whole
end

-- The lake walked again before water is let in: 'looking', or false and why, or true
local function lake_checked(p)
    local at = p.water.x .. ',' .. p.water.y
    if not CHECK or CHECK.at ~= at then
        CHECK = {at = at}
        CHECK.co = coroutine.create(function()
            return look_at_lake(p.water.x, p.water.y, p.zr, function() if os.clock() > CHECK.till then coroutine.yield() end end)
        end)
    end
    CHECK.till = os.clock() + SLICE
    local ok, L = coroutine.resume(CHECK.co)
    if ok and coroutine.status(CHECK.co) ~= 'dead' then return 'looking' end
    CHECK = nil
    if not ok then return false, 'its lake can\'t be read' end
    local bad = lake_bad(L)
    if bad then return false, bad end
    return true
end

-- == Its tiles ==

local function room(p)
    local out = {}
    for y = p.y - HALF, p.y + HALF do for x = p.x - HALF, p.x + HALF do table.insert(out, {x = x, y = y}) end end
    return out
end
local function way(p, from) local o = {}; for i = from or 1, #p.tunnel - 1 do table.insert(o, p.tunnel[i]) end return o end
function S_inner(p) return p.seal and S().inner(p) or {} end
local function gate_of(p) return bld(p.gate.x, p.gate.y, p.zr) end
local function lever_of(p) return bld(p.lever.x, p.lever.y, p.zw) end

-- {id, type, built, closed, b} at a tile, or nil; nil, true: it could not be read (tests replace it)
function bld(x, y, z)
    local ok, b = pcall(dfhack.buildings.findAtTile, xyz2pos(x, y, z))
    if not ok then return nil, true end                  -- (unread: not the same as nothing there)
    if not b then return nil end
    local r = {id = b.id, b = b}
    pcall(function() r.type = df.building_type[b:getType()] end)
    pcall(function() r.built = b:getBuildStage() >= b:getMaxBuildStage() end)
    pcall(function() r.closed = b.gate_flags.closed end)
    pcall(function() r.closing = b.gate_flags.closing == true end)
    pcall(function() r.opening = b.gate_flags.opening == true end)
    r.unread = r.type == 'Floodgate' and r.opening == nil or nil      -- (closed, and perhaps on its way open)
    return r
end

function boxes(d)
    d = d or load_state()
    local p = d.plan
    if not p then return {} end                 -- (0.117: capped too: its room and tunnel stay full and open to the lake)
    local out = {{x1 = p.x - HALF - 1, y1 = p.y - HALF - 1, x2 = p.x + HALF + 1, y2 = p.y + HALF + 1, z = p.zr}}
    if p.zb then table.insert(out, {x1 = out[1].x1, y1 = out[1].y1, x2 = out[1].x2, y2 = out[1].y2, z = p.zb}) end
    for z = p.zr + 1, p.zw do table.insert(out, {x1 = p.x - 1, y1 = p.y - 1, x2 = p.x + 2, y2 = p.y + 1, z = z}) end
    for _, t in ipairs(p.tunnel) do table.insert(out, {x1 = t.x - 1, y1 = t.y - 1, x2 = t.x + 1, y2 = t.y + 1, z = p.zr}) end
    -- (0.111) the lid over its water and the floor under it
    for i = 1, #out do
        local b = out[i]
        if b.z <= p.zr then
            for _, z in ipairs({b.z - 1, b.z + 1}) do table.insert(out, {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = z}) end
        end
    end
    return out
end

-- Its rock kept from every dig of the AI (each asks ai-util dig_forbidden), but its own (`mine`).
function keep_off(d)
    local p = d.plan
    local want = p or nil
    local k = want and (want.x .. ',' .. want.y .. ',' .. want.zr) or nil
    pcall(function()
        local U = reqscript('ai-util')
        if KEPT == k and (not k or U.KEEP_OFF[KEEP]) then return end
        local set = {}
        for _, b in ipairs(want and boxes(d) or {}) do
            for y = b.y1, b.y2 do for x = b.x1, b.x2 do set[x .. ',' .. y .. ',' .. b.z] = true end end
        end
        U.dig_keep_off(KEEP, want and set or nil, KEEP_WHY)
        KEPT = k
    end)
end

local function mine(fn, ...)
    local U, old
    pcall(function() U = reqscript('ai-util'); old = U.KEEP_OFF[KEEP]; U.KEEP_OFF[KEEP] = nil end)
    local r = table.pack(pcall(fn, ...))
    if old then U.KEEP_OFF[KEEP] = old end
    if not r[1] then error(r[2], 0) end
    return table.unpack(r, 2, r.n)
end
function mark(cells, z, mode) return mine(B().designate, cells, z, mode) end
-- dug at once by DFHack's dig-now: true when the tile is no longer what it was
function dig_now(x, y, z, key_)
    local was = T(x, y, z)
    was = was and was.shape
    mark({{x = x, y = y, text = key_}}, z, 'dig')
    local pos = ('%d,%d,%d'):format(x, y, z)
    pcall(dfhack.run_command_silent, 'dig-now', pos, pos)
    local t = T(x, y, z)
    if t ~= nil and t.shape ~= was then return true end
    -- (0.117) never left for a miner, who would come days later with nobody looking who is below
    local cells = {{x = x, y = y, z = z}}
    pcall(function() local W = reqscript('ai-waterworks'); W.undesignate(cells); W.cancel_dig_jobs(cells) end)
    return false
end

-- Rock (or a wall) all round where the water will stand, and a lid over it. nil, or where it is open.
function open_at(p)
    local shaft = key(p.x, p.y)
    local stair = key(p.stair.x, p.stair.y)
    local function say(x, y, z) return ('x%d y%d elevation %d'):format(x, y, z + (B().OFFSET or 0)) end
    local function look(c, z, own, plug)
        for _, d in ipairs(DIR8) do
            local x, y = c.x + d[1], c.y + d[2]
            if not own[key(x, y)] then
                local t = T(x, y, z)
                if not (t and t.shape == 'WALL') and not (plug and t and t.liquid) then return say(x, y, z) end
            end
        end
        local k = key(c.x, c.y)
        if k ~= shaft and k ~= stair then
            local over = T(c.x, c.y, z + 1)
            -- (the landing over the room: its own floor, wet or not)
            if not capped(over) and not (z < p.zr and over and over.shape == 'FLOOR') then return say(c.x, c.y, z + 1) end
        end
        local here = T(c.x, c.y, z)
        if here and (z == zb(p) or k ~= shaft and k ~= stair)
                and (here.shape == 'EMPTY' or here.shape == 'RAMP_TOP' or here.shape == 'STAIR_DOWN' or here.shape == 'STAIR_UPDOWN') then
            return say(c.x, c.y, z)
        end
    end
    local own, low = {}, {}
    for _, c in ipairs(room(p)) do low[key(c.x, c.y)] = true end
    if not p.seal then own = low else own[shaft] = true end
    for _, c in ipairs(p.tunnel) do own[key(c.x, c.y)] = true end
    for _, c in ipairs(S_inner(p)) do own[key(c.x, c.y)] = true end
    for _, c in ipairs(room(p)) do local w = look(c, zb(p), low); if w then return w end end
    for i, c in ipairs(p.tunnel) do local w = look(c, p.zr, own, i == #p.tunnel); if w then return w end end
    for _, c in ipairs(S_inner(p)) do local w = look(c, p.zr, own); if w then return w end end
    if p.seal then local w = look({x = p.x, y = p.y}, p.zr, own); if w then return w end end
    for z = p.zr + 1, p.zw - 1 do
        for y = p.y - 1, p.y + 1 do
            for x = p.x - 1, p.x + 2 do
                local k = key(x, y)
                if k ~= shaft and k ~= stair then
                    local t = T(x, y, z)
                    if not (t and t.shape == 'WALL') then return say(x, y, z) end
                end
            end
        end
    end
    return nil
end

-- Living creatures in the room, the tunnel, the stair and the shaft.
-- `ours`: the fort's own alone. Once water was let in, the lake's fish swim in it: they held the gate shut for good.
function anybody_below(p, ours)
    local n = B().units_on_tiles(room(p), zb(p), ours) + B().units_on_tiles(way(p), p.zr, ours)
    if p.seal then n = n + B().units_on_tiles(S_inner(p), p.zr, ours) end
    for z = zb(p) + 1, p.zw - 1 do n = n + B().units_on_tiles({{x = p.x, y = p.y}, p.stair}, z, ours) end
    return n
end
-- what a stair, a wall or a well needs undone (ai-lake-cistern-seal)
function drop_building(b) pcall(dfhack.buildings.deconstruct, b.b) end
function take_up(c, z) pcall(dfhack.constructions.designateRemove, xyz2pos(c.x, c.y, z)) end
function full_at(p) return p.seal and S().FULL_LOW or FULL end

-- Why the gate may not stand open now (nil: it may): a great beast that could be at the lake's side in time, or any
-- other danger or hunter near it. Unread: it stays shut.
function danger_at(p, open)
    if DANGER_FN then return DANGER_FN(p, open) end
    local w = {x = p.water.x, y = p.water.y, z = p.zw, hz = p.zr + 1, looks = 3}      -- (a floodgate shuts 100 ticks after its lever)
    local ok, v = pcall(function() return reqscript('ai-shaft-reach').verdict(w, not open, {all = true, force = true}) end)
    if not ok or not v.read then return 'the beasts of the cavern can\'t be read' end
    if not v.clear then
        local g = v.great[1] or {}
        return ('%s, %s tiles off'):format(tostring(g.name or 'a great beast'), tostring(g.d))
    end
    -- the lesser dangers by the watcher's near ranges, asked twice: from the water's level, and from ten levels up
    -- (it looks below `hz` alone, and a cavern is high: a bat over the lake, a troll on a ledge)
    local ok2, hits = pcall(function()
        local a = {x = w.x, y = w.y, z = w.z, hz = w.hz, shut = not open}
        local b = {x = w.x, y = w.y, z = w.z, hz = math.min(p.zr + 10, p.zw - 1), shut = not open}
        local r = B().shaft_threats({a})[1]
        b.cave = a.cave                -- (0.111: ten levels up may be another cavern: then nothing over this lake counted)
        return {r or B().shaft_threats({b})[1]}
    end)
    if not ok2 then return 'the dangers near the lake can\'t be read' end
    local hit = hits[1]
    if hit then
        local okn, nm = pcall(dfhack.units.getReadableName, hit.u)
        return ('%s near its lake'):format(okn and nm or 'a danger')
    end
    return nil
end

-- Why no water may be let in now, whatever swims in the lake (nil: it may)
function leaky(p)
    local bad = open_at(p)
    if bad then return 'it is open at ' .. bad end
    local lid, w = T(p.stair.x, p.stair.y, p.zw), bld(p.x, p.y, p.zw)
    if not (lid and lid.shape == 'FLOOR') then return 'its stair is not floored over' end
    if not (w and w.type == 'Well' and w.built) then return 'no well stands over its shaft' end
    return nil
end

local function wet(tiles, z)
    for _, c in ipairs(tiles) do local t = T(c.x, c.y, z); if t and t.liquid then return true end end
    return false
end

-- true: shut, or shutting now; false: the pull failed; nil: it still opens (a pull now would be lost or turn it about
-- unseen): asked again at the next beat. Three looks of distance (danger_at) hold for that too.
local function backup_open(p)
    return p.gate2 and reqscript('ai-water-second-gate').open_or_moving(p)
end

local function shut_now(p, d)
    if p.gate2 then return reqscript('ai-water-second-gate').operate('reserve', B(), d, true, true) end
    local g = gate_of(p)
    if g and g.built and g.opening then return nil end
    if not (g and g.built) or g.closed or g.closing then return true end
    if not d.lever_id then return false end
    pcall(B().cancel_lever_pulls, d.lever_id)            -- (one more pull would open it again)
    local ok, r = pcall(B().pull, d.lever_id, true)
    return ok and r and true or false
end

-- == The watcher while the gate stands open ==

-- Why the open gate must shut now (nil: it may stand open)
local function must_shut(p, d)
    if d.off then return 'switched off' end
    if d.stage == 'tunnel' then return wet(way(p), p.zr) and 'water in its tunnel' or nil end
    if d.stage ~= 'filling' then return (AFTER[d.stage] or d.after) and 'it is ' .. tostring(d.stage) or nil end
    if depth_of(p) >= full_at(p) then return 'full' end
    local bad = leaky(p)
    if bad then return bad end
    if anybody_below(p, true) > 0 then return 'somebody is below' end
    return danger_at(p, true)
end
AFTER = {filling = true, done = true, capping = true, plug = true, drain = true, down = true, wall = true, unwall = true}

-- It goes on until the gate itself reads shut: a pull that failed is pulled again, an error is no reason to stop.
local function watch_tick()
    WATCH.timer = nil
    if not WATCH.on then return end
    local over = false
    local ok, err = (dfhack.ai_watched or pcall)(function()
        local d = load_state()
        local p = d.plan
        local g, unread
        if p then g, unread = gate_of(p) end
        if unread or g and (g.unread or not g.type) then error('its gate could not be read') end      -- (it may stand open: looked at again)
        local backup = p and backup_open(p)
        if not (d.stage == 'tunnel' or AFTER[d.stage] or d.after)
                or (not backup and (not (g and g.type == 'Floodgate') or (g.closed and not g.opening))) then
            over = true return
        end
        local why = (not g and backup and 'its main gate is gone') or must_shut(p, d)
        if not why then return end
        local done = shut_now(p, d)
        WATCH.failed = done == false and (WATCH.failed or 0) + 1 or nil
        if why ~= 'full' and d.held ~= why then
            d.held, d.held_at = why, d.held and d.held_at or now()
            save_state(d)
        end
        if done and WATCH.said ~= why then WATCH.said = why; log('its gate is being shut: ' .. why) end
        if WATCH.failed == 1 then log('its gate did not answer its lever (' .. why .. '): pulled again') end
    end, 'lake_gate')
    WATCH.error = (not ok) and tostring(err):sub(1, 160) or nil
    if over then WATCH = {on = false} return end
    WATCH.timer = dfhack.timeout(100, 'ticks', watch_tick)
end

function watch_start()
    if WATCH.on and WATCH.timer and (type(dfhack.timeout_active) ~= 'function' or dfhack.timeout_active(WATCH.timer)) then return end
    WATCH = {on = true}
    WATCH.timer = dfhack.timeout(100, 'ticks', watch_tick)
end

function ensure()
    local d = load_state()
    keep_off(d)
    if not d.plan or not (d.stage == 'tunnel' or AFTER[d.stage] or d.after) then return end
    local g = gate_of(d.plan)
    if (g and g.built and (not g.closed or g.opening)) or backup_open(d.plan) then watch_start() end
end

-- == One step ==

local function walls_left(tiles, z)
    local n = 0
    for _, c in ipairs(tiles) do local t = T(c.x, c.y, z); if t and t.shape == 'WALL' then n = n + 1 end end
    return n
end

function depth_of(p)
    local least
    for _, c in ipairs(room(p)) do
        local t = T(c.x, c.y, zb(p))
        local v = t and t.liquid and not t.magma and t.depth or 0
        if not least or v < least then least = v end
    end
    return least or 0
end

local function well_room(p)
    local out = {}
    for y = p.y - 1, p.y + 1 do for x = p.x - 1, p.x + 2 do table.insert(out, {x = x, y = y}) end end
    return out
end

-- What is still to be dug (counted for the report): the gallery, the well room, the stair, the room, the tunnel.
function dig_left(p)
    local n = walls_left(p.gallery, p.zw) + walls_left(well_room(p), p.zw) + walls_left(room(p), zb(p)) + walls_left({p.gate}, p.zr)
        + walls_left(S_inner(p), p.zr)
    for z = zb(p) + 1, p.zw - 1 do n = n + walls_left({p.stair}, z) end
    local top = T(p.stair.x, p.stair.y, p.zw)
    if not (top and (top.shape == 'STAIR_DOWN' or top.shape == 'STAIR_UPDOWN')) then n = n + 1 end
    return n
end

local function designate_all(p, dry)
    local function text(tiles, k, skip)
        local out = {}
        for _, c in ipairs(tiles) do
            if not (skip and skip(c)) then table.insert(out, {x = c.x, y = c.y, text = k}) end
        end
        return out
    end
    local function is_stair(c) return c.x == p.stair.x and c.y == p.stair.y end
    local jobs = {{text(p.gallery, 'd2'), p.zw}, {text(well_room(p), 'd2', is_stair), p.zw}, {{{x = p.stair.x, y = p.stair.y, text = 'j2'}}, p.zw}}
    for z = p.zw - 1, zb(p) + 1, -1 do table.insert(jobs, {{{x = p.stair.x, y = p.stair.y, text = 'i2'}}, z}) end
    table.insert(jobs, {{{x = p.stair.x, y = p.stair.y, text = 'u2'}}, zb(p)})
    table.insert(jobs, {text(room(p), 'd2', is_stair), zb(p)})
    table.insert(jobs, {text(S_inner(p), 'd2', is_stair), p.zr})
    table.insert(jobs, {text({p.gate}, 'd2'), p.zr})
    return mark_jobs(jobs, dry)
end

-- Only what is still rock and not under way: true, or false and the level the game refused.
function mark_jobs(jobs, dry)
    local D = mark
    local busy = B().job_tiles()          -- a tile being dug has lost its mark
    for _, j in ipairs(jobs) do
        local cells = {}
        for _, c in ipairs(j[1]) do
            local t = T(c.x, c.y, j[2])
            if t and (t.shape == 'WALL' or c.text:sub(1, 1) == 'j' and t.shape == 'FLOOR') and not t.designated
                    and not busy[c.x .. ',' .. c.y .. ',' .. j[2]] then table.insert(cells, c) end
        end
        if #cells > 0 and not dry and not D(cells, j[2], 'dig') then return false, j[2] end
    end
    return true
end

-- The bucket tanks given up while the reserve holds water, filled again when it holds none.
function tanks(want, dry)
    local n = B().filled_wells_keep(want, dry)
    if n == 0 then
        -- (none is left to fill again, the zones gone: no longer given up either, or it is asked for ever)
        local d = want and load_state()
        if not (d and d.tanks_off) then return {ok = false, rejected = true, error = 'no bucket tank to change'} end
        if not dry then d.tanks_off = nil; save_state(d) end
        return {ok = true, tanks = 0, filled = true, dry_run = dry or nil}
    end
    if not dry then local d = load_state(); d.tanks_off = (not want) or nil; save_state(d) end
    return {ok = true, tanks = n, filled = want, dry_run = dry or nil}
end

-- Switched off: its gate shut and kept so (the watcher sees to it); nothing else is touched.
function close(d, dry)
    local p, g = d.plan, d.plan and gate_of(d.plan)
    if not p or ((not g or not g.built or (g.closed and not g.opening)) and not backup_open(p)) then
        if p and not d.off and not dry then d.off = true; save_state(d) end
        return {ok = false, rejected = true, stage = d.stage, closed = true, error = 'its gate is shut'}
    end
    if not dry then
        d.off = true
        save_state(d)
        shut_now(p, d)
        if d.stage == 'tunnel' or AFTER[d.stage] or d.after then watch_start() end
    end
    return {ok = true, stage = d.stage, shutting = true, dry_run = dry or nil}
end

function gate_shut(gate, wall_up) return wall_up or (gate and gate.closed and not gate.opening) or false end

-- (0.112) step() and report() are in ai-lake-cistern-step.lua, loaded at this file's end.

-- (0.112) this file's locals the part uses, handed on (it takes them back as locals of its own): all
-- functions, tables and fixed values, set once here
LAKE_PART_LOCALS = {S = S, zb = zb, T = T, now = now, log = log, lake = lake, search = search, lake_checked = lake_checked, room = room, way = way, gate_of = gate_of, lever_of = lever_of, mine = mine, wet = wet, shut_now = shut_now, backup_open = backup_open, must_shut = must_shut, walls_left = walls_left, designate_all = designate_all}

-- (0.112) The rest is in parts beside this file (ai-lake-cistern-<part>.lua), ai-gates' way: each runs in this module's
-- own environment, so its names stay reqscript('ai-lake-cistern').name. DFHack reloads a module when its own file
-- changes: a change to a part alone is picked up once ai-lake-cistern.lua is touched too, or the game restarts.
PARTS = {'step'}
PART_VERSIONS = {['ai-lake-cistern'] = '0.110.0'}   -- bumped with BRIDGE_VERSION

local function part_path(name)
    local dir = debug.getinfo(1, 'S').source:match('^@(.*[/\\])')
    if dir then
        local f = io.open(dir .. name .. '.lua', 'r')
        if f then f:close() return dir .. name .. '.lua' end
    end
    return dfhack.findScript and dfhack.findScript(name) or nil
end

-- a test that loads this file from its text hands the parts' texts in PART_SOURCES (tests/lua_modules_util.py)
for _, part in ipairs(PARTS) do
    local name = 'ai-lake-cistern-' .. part
    local src = type(PART_SOURCES) == 'table' and PART_SOURCES[name] or nil
    if src then
        assert(load(src, name, 't', _ENV))()
    else
        local path = part_path(name)
        if not path then error('ai-lake-cistern: ' .. name .. '.lua is missing (it goes beside ai-lake-cistern.lua)') end
        assert(loadfile(path, 't', _ENV))()
    end
end
