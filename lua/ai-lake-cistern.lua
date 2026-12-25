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
--   * the gate is tried open and shut dry, while a dwarf can still mend it (`proven`);
--   * the plug is dug by DFHack's dig-now with nobody below, and the gate opens only while no great beast could be
--     at the lake's side in time (ai-shaft-reach) and no enemy is near it. While it stands open a watcher looks every
--     100 ticks and shuts it. Full: shut, and the lake's beasts don't matter to this well any more;
--   * the gate gone: the well is taken down and floored over (the shaft is a way up then).
-- Stages: dig, gate, link, try_open, try_shut, shaft, top, floor, well, plug, filling, done | capping, capped
--
--   step(opts)      the action `lake_cistern`: {dry_run, open_caverns, retire}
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
LAKE_LOOK = 3000          -- ...and at most: looked at for water a level up and for a river
SLICE = 0.12              -- seconds of a call's search
FULL, LOW = 6, 4          -- of 7: shut at, refilled under
FILL_DAYS = 28            -- open this long and not full: shut, and said
RETRY_DAYS = 112          -- after a search with no place
SPAN = 60                 -- the search's box round the lake's nearest tile
WATCH = WATCH or {on = false}
SEARCH = SEARCH or nil

local DIR4 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
local NATURAL = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-lake-cistern'] = function(sc)
        if sc == SC_MAP_UNLOADED then WATCH, SEARCH = {on = false}, nil end
    end
end

function B() return BUILDER or reqscript('ai-builder') end
local function T(x, y, z) return B().tile_info(x, y, z) end
local function now() return B().now_tick() end
function load_state() local d = B().site_get(KEY); return type(d) == 'table' and d or {} end
function save_state(d) B().site_put(KEY, d); pcall(function() reqscript('ai-feat-works_finish').forget() end) end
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
local function capped(t) return t ~= nil and (t.shape == 'WALL' or t.shape == 'FLOOR') and not t.liquid end

-- == The place ==

function sources()
    local ok, w = pcall(function() return LAST_SURVEY or reqscript('ai-water').last() end)
    local out = {}
    for _, b in ipairs(ok and type(w) == 'table' and type(w.waters) == 'table' and w.waters or {}) do
        if b.kind == 'cavern' and type(b.nearest) == 'table' and (tonumber(b.salt_share) or 0) == 0
                and (tonumber(b.tiles) or 0) >= LAKE_MIN and math.tointeger(b.nearest.x) then
            table.insert(out, b)
        end
    end
    return out
end

-- The lake's part round (x, y) on level z: {tiles, high (water a level up), river}
local function look_at_lake(x, y, z, breath)
    local seen, q, h, high, river = {[key(x, y)] = true}, {{x, y}}, 1, false, false
    while h <= #q do
        breath()
        local c = q[h]; h = h + 1
        local up = T(c[1], c[2], z + 1)
        if up and up.liquid then high = true break end
        for _, d in ipairs(DIR8) do
            local nx, ny = c[1] + d[1], c[2] + d[2]
            if #q < LAKE_LOOK and not seen[key(nx, ny)] then
                seen[key(nx, ny)] = true
                local t = T(nx, ny, z)
                if t and t.liquid and (t.material == 'RIVER' or t.material == 'BROOK') then river = true end
                if t and t.liquid and not t.magma then table.insert(q, {nx, ny}) end
            end
        end
    end
    return {tiles = #q, high = high, river = river, list = q}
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
        if t and t.shape == 'FLOOR' and not t.liquid and not t.outside and not t.building and not t.feature
                and groups[B().walk_group(x, y, zw)] then
            local quiet = true
            for _, z in ipairs(B().zone_types and B().zone_types(x, y, zw) or {}) do
                if z ~= 'MeetingHall' then quiet = false end
            end
            if quiet then
                local path, p = {}, prev[key(x, y)]
                while p do table.insert(path, {x = p[1], y = p[2]}); p = prev[key(p[1], p[2])] end
                return path, {x = x, y = y}
            end
        elseif rock(t) and n < GALLERY_MAX and not inside(taken, x, y, zw) then
            local dry = true
            for _, d in ipairs(DIR8) do
                local s = T(x + d[1], y + d[2], zw)
                if not s or s.liquid or s.aquifer or s.warm or s.outside then dry = false end
            end
            if dry then for _, d in ipairs(DIR4) do add(x + d[1], y + d[2], {x, y}, n + 1) end end
        end
    end
    return nil
end

-- The whole search; breath() rests between slices. plan, or nil and why (every source's own reason).
function find_place(breath)
    breath = breath or function() end
    local srcs, whys = sources(), {}
    if #srcs == 0 then return nil, 'the survey knows no fresh cavern lake', true end
    local area = B().fort_scan_area(GALLERY_MAX)
    if not area then return nil, 'no citizens' end
    local taken = {}
    for _, p in ipairs((B().load_projects() or {}).list or {}) do
        if type(p.area) == 'table' and p.phase ~= 'cancelled' then table.insert(taken, p.area) end
    end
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
            if L.high or L.river then no(L.river and 'a river runs into it' or 'its water stands a level higher elsewhere')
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
                    if #zs > 0 and room_ok(cx, cy, zr) then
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

-- The search spread over the calls: 'looking' | 'done', plan, why, whole
local function search()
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

-- == Its tiles ==

local function room(p)
    local out = {}
    for y = p.y - HALF, p.y + HALF do for x = p.x - HALF, p.x + HALF do table.insert(out, {x = x, y = y}) end end
    return out
end
local function way(p) local o = {}; for i = 1, #p.tunnel - 1 do table.insert(o, p.tunnel[i]) end return o end
local function gate_of(p) return bld(p.gate.x, p.gate.y, p.zr) end
local function lever_of(p) return bld(p.lever.x, p.lever.y, p.zw) end

-- {id, type, built, closed, b} at a tile, or nil (tests replace it)
function bld(x, y, z)
    local ok, b = pcall(dfhack.buildings.findAtTile, xyz2pos(x, y, z))
    if not ok or not b then return nil end
    local r = {id = b.id, b = b}
    pcall(function() r.type = df.building_type[b:getType()] end)
    pcall(function() r.built = b:getBuildStage() >= b:getMaxBuildStage() end)
    pcall(function() r.closed = b.gate_flags.closed end)
    pcall(function() r.closing = b.gate_flags.closing == true end)
    pcall(function() r.opening = b.gate_flags.opening == true end)
    return r
end

function boxes()
    local d = load_state()
    local p = d.plan
    if not p or d.stage == 'capped' then return {} end
    local out = {{x1 = p.x - HALF - 1, y1 = p.y - HALF - 1, x2 = p.x + HALF + 1, y2 = p.y + HALF + 1, z = p.zr}}
    for z = p.zr + 1, p.zw do table.insert(out, {x1 = p.x - 1, y1 = p.y - 1, x2 = p.x + 2, y2 = p.y + 1, z = z}) end
    for _, t in ipairs(p.tunnel) do table.insert(out, {x1 = t.x - 1, y1 = t.y - 1, x2 = t.x + 1, y2 = t.y + 1, z = p.zr}) end
    return out
end

-- Rock (or a wall) all round where the water will stand, and a lid over it. nil, or where it is open.
function open_at(p)
    local own = {}
    for _, c in ipairs(room(p)) do own[key(c.x, c.y)] = true end
    for _, c in ipairs(p.tunnel) do own[key(c.x, c.y)] = true end
    local shaft = key(p.x, p.y)
    local stair = key(p.stair.x, p.stair.y)
    local function say(x, y, z) return ('x%d y%d elevation %d'):format(x, y, z + (B().OFFSET or 0)) end
    local function look(c, plug)
        for _, d in ipairs(DIR8) do
            local x, y = c.x + d[1], c.y + d[2]
            if not own[key(x, y)] then
                local t = T(x, y, p.zr)
                if not (t and t.shape == 'WALL') and not (plug and t and t.liquid) then return say(x, y, p.zr) end
            end
        end
        local k = key(c.x, c.y)
        if k ~= shaft and k ~= stair and not capped(T(c.x, c.y, p.zr + 1)) then return say(c.x, c.y, p.zr + 1) end
        local here = T(c.x, c.y, p.zr)
        if here and (here.shape == 'EMPTY' or here.shape == 'RAMP_TOP' or here.shape == 'STAIR_DOWN' or here.shape == 'STAIR_UPDOWN') then
            return say(c.x, c.y, p.zr)
        end
    end
    for _, c in ipairs(room(p)) do local w = look(c); if w then return w end end
    for i, c in ipairs(p.tunnel) do local w = look(c, i == #p.tunnel); if w then return w end end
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
function anybody_below(p)
    local n = B().units_on_tiles(room(p), p.zr) + B().units_on_tiles(way(p), p.zr)
    for z = p.zr + 1, p.zw - 1 do n = n + B().units_on_tiles({{x = p.x, y = p.y}, p.stair}, z) end
    return n
end

-- Why the gate may not stand open now (nil: it may): a great beast that could be at the lake's side in time, or any
-- other danger or hunter near it. Unread: it stays shut.
function danger_at(p, open)
    if DANGER_FN then return DANGER_FN(p, open) end
    local w = {x = p.water.x, y = p.water.y, z = p.zw, hz = p.zr + 1}
    local ok, v = pcall(function() return reqscript('ai-shaft-reach').verdict(w, not open) end)
    if not ok or not v.read then return 'the beasts of the cavern can\'t be read' end
    if not v.clear then
        local g = v.great[1] or {}
        return ('%s, %s tiles off'):format(tostring(g.name or 'a great beast'), tostring(g.d))
    end
    local ok2, hits = pcall(function() return B().shaft_threats({{x = w.x, y = w.y, z = w.z, hz = w.hz, shut = not open}}) end)
    if not ok2 then return 'the dangers near the lake can\'t be read' end
    local hit = hits[1]
    if hit then
        local okn, nm = pcall(dfhack.units.getReadableName, hit.u)
        return ('%s near its lake'):format(okn and nm or 'a danger')
    end
    return nil
end

local function shut_now(p, d)
    local g = gate_of(p)
    if g and g.built and not g.closed and not g.closing and d.lever_id then      -- (one more pull would open it again)
        pcall(B().cancel_lever_pulls, d.lever_id)
        local ok = B().pull(d.lever_id, true)
        return ok and true or false
    end
    return false
end

-- == The watcher while the gate stands open ==

local function watch_tick()
    WATCH.timer = nil
    local ok = pcall(function()
        local d = load_state()
        local p = d.plan
        local g = p and gate_of(p)
        if not (p and d.stage == 'filling' and g and not g.closed) then WATCH.on = false return end
        local why = danger_at(p, true)
        if why then
            shut_now(p, d)
            d.held, d.held_at = why, now()
            save_state(d)
            WATCH.on = false
            log('its gate shut: ' .. why)
        end
    end)
    if not ok then WATCH.on = false end
    if WATCH.on then WATCH.timer = dfhack.timeout(100, 'ticks', watch_tick) end
end

function watch_start()
    if WATCH.on and WATCH.timer and (type(dfhack.timeout_active) ~= 'function' or dfhack.timeout_active(WATCH.timer)) then return end
    WATCH.on = true
    WATCH.timer = dfhack.timeout(100, 'ticks', watch_tick)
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
        local t = T(c.x, c.y, p.zr)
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
    local n = walls_left(p.gallery, p.zw) + walls_left(well_room(p), p.zw) + walls_left(room(p), p.zr) + walls_left(way(p), p.zr)
    for z = p.zr + 1, p.zw - 1 do n = n + walls_left({p.stair}, z) end
    local top = T(p.stair.x, p.stair.y, p.zw)
    if not (top and (top.shape == 'STAIR_DOWN' or top.shape == 'STAIR_UPDOWN')) then n = n + 1 end
    return n
end

local function designate_all(p, dry)
    local D = B().designate
    local function text(tiles, k, skip)
        local out = {}
        for _, c in ipairs(tiles) do
            if not (skip and skip(c)) then table.insert(out, {x = c.x, y = c.y, text = k}) end
        end
        return out
    end
    local function is_stair(c) return c.x == p.stair.x and c.y == p.stair.y end
    local jobs = {{text(p.gallery, 'd2'), p.zw}, {text(well_room(p), 'd2', is_stair), p.zw}, {{{x = p.stair.x, y = p.stair.y, text = 'j2'}}, p.zw}}
    for z = p.zw - 1, p.zr + 1, -1 do table.insert(jobs, {{{x = p.stair.x, y = p.stair.y, text = 'i2'}}, z}) end
    table.insert(jobs, {{{x = p.stair.x, y = p.stair.y, text = 'u2'}}, p.zr})
    table.insert(jobs, {text(room(p), 'd2', is_stair), p.zr})
    if #p.tunnel > 1 then table.insert(jobs, {text(way(p), 'd2'), p.zr}) end
    local busy = B().job_tiles()          -- a tile being dug has lost its mark
    for _, j in ipairs(jobs) do
        -- only what is still rock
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

function step(opts)
    opts = type(opts) == 'table' and opts or {}
    local dry = opts.dry_run == true
    pcall(function() B().OFFSET = B().elevation_offset() end)
    local d = load_state()
    local function out(t) t.stage = t.stage or d.stage; return t end
    local function wait(why, more)
        local r = {ok = false, rejected = true, waiting = true, stage = d.stage, error = why}
        for k, v in pairs(more or {}) do r[k] = v end
        return r
    end
    local function go(stage, more)
        if not dry then d.stage, d.since, d.fails = stage, now(), nil; save_state(d) end
        local r = {ok = true, stage = stage, dry_run = dry or nil}
        for k, v in pairs(more or {}) do r[k] = v end
        return r
    end
    local function refused(why)
        if not dry then d.fails = (d.fails or 0) + 1; save_state(d) end
        return {ok = false, stage = d.stage, error = why, fails = d.fails}
    end
    if not d.plan then
        if d.none and now() - (d.none_at or 0) < RETRY_DAYS * 1200 and now() >= (d.none_at or 0) and not opts.again then
            return {ok = false, rejected = true, permanent = true, error = d.none}
        end
        local st, plan, why, whole = search()
        if st == 'looking' then return {ok = false, rejected = true, waiting = true, searching = true, error = 'looking for a place beside the cavern lake'} end
        if not plan then
            if whole and not dry then d = {none = why, none_at = now()}; save_state(d) end
            return {ok = false, error = 'no reserve beside a cavern lake: ' .. tostring(why), permanent = whole or nil}
        end
        if dry then return {ok = true, dry_run = true, stage = 'dig', plan = plan} end
        d = {plan = plan, stage = 'dig', since = now(), begun = now()}
        local good, z = designate_all(plan)
        if not good then return refused(('the game would not designate its digging on level %s'):format(tostring(z))) end
        save_state(d)
        return {ok = true, stage = 'dig', x = plan.x, y = plan.y, elevation = plan.zw + (B().OFFSET or 0), depth = plan.zw - plan.zr,
                tunnel = #plan.tunnel, gallery = #plan.gallery}
    end
    local p = d.plan
    local gate, lever = gate_of(p), lever_of(p)
    -- the gate gone once the plug is dug: the shaft is a way up: the well down, a built floor over it
    if (d.stage == 'filling' or d.stage == 'done') and not (gate and gate.type == 'Floodgate') then
        if dry then return out{ok = true, dry_run = true, cap = true} end
        log('its gate is gone: the well is closed')
        return go('capping', {why = 'the gate is gone'})
    end
    if d.stage == 'dig' then
        local left = dig_left(p)
        if left > 0 then
            if not dry then designate_all(p) end        -- (what the game took off is marked again; the rest is left)
            if d.left ~= left and not dry then d.left, d.left_at = left, now(); save_state(d) end
            return wait(('%d tile(s) left to dig'):format(left), {left = left})
        end
        if dry then return go('gate') end
        if not B().designate({{x = p.gate.x, y = p.gate.y, text = 'x'}}, p.zr, 'build')
                or not B().designate({{x = p.lever.x, y = p.lever.y, text = 'Tl'}}, p.zw, 'build') then
            return refused('the game would not place the floodgate or the lever')
        end
        return go('gate')
    end
    if d.stage == 'gate' then
        if not gate then
            if not dry then B().designate({{x = p.gate.x, y = p.gate.y, text = 'x'}}, p.zr, 'build') end
            return wait('the floodgate is placed again')
        elseif not lever then
            if not dry then B().designate({{x = p.lever.x, y = p.lever.y, text = 'Tl'}}, p.zw, 'build') end
            return wait('the lever is placed again')
        end
        if not (gate.built and lever.built) then return wait('its floodgate and lever are being built') end
        if dry then return go('link') end
        local r = reqscript('ai-gates').link_lever(lever.id, gate.id, false)
        if not r.ok then return refused(tostring(r.error)) end
        d.lever_id, d.gate_id = lever.id, gate.id
        return go('link')
    end
    if d.stage == 'link' then
        local linked = false
        for _, id in ipairs((reqscript('ai-gates').lever_links() or {})[d.gate_id] or {}) do if id == d.lever_id then linked = true end end
        if not linked then
            local pending = lever and pcall(function()
                for _, j in ipairs(lever.b.jobs) do if j.job_type == df.job_type.LinkBuildingToTrigger then return end end
                error('none')
            end)
            if pending then return wait('the lever is being linked') end
            return dry and wait('the link is lost') or go('gate', {again = true})
        end
        if not dry then pcall(B().pull, d.lever_id, true) end
        return go('try_open')
    end
    if d.stage == 'try_open' or d.stage == 'try_shut' then
        if not gate then return go('gate', {again = true}) end
        local want_shut = d.stage == 'try_shut'
        if (gate.closed and true or false) ~= want_shut then
            if now() - d.since < 600 then return wait('the gate is being tried') end
            if not dry then B().pull(d.lever_id, true); d.since = now(); d.tries = (d.tries or 0) + 1; save_state(d) end
            return wait('the gate is pulled again', {tries = d.tries})
        end
        if not want_shut then
            local n = B().units_on_tiles(way(p), p.zr)
            if n > 0 then return wait('somebody stands behind its gate') end
            if not dry then pcall(B().pull, d.lever_id, true) end
            return go('try_shut')
        end
        if not dry then d.proven = now() end
        return go('shaft', {proven = true})
    end
    if d.stage == 'shaft' then
        -- from the bottom up, a level at a time, from the stair beside it; the well's own floor last
        for z = p.zr + 1, p.zw do
            local t = T(p.x, p.y, z)
            if t and t.shape ~= 'EMPTY' and t.shape ~= 'RAMP_TOP' then
                if t.designated or B().job_tiles()[p.x .. ',' .. p.y .. ',' .. z] then
                    return wait(('its shaft is being dug: %d level(s) left'):format(p.zw - z + 1))
                end
                local n = 0
                for zz = p.zr, p.zw - 1 do n = n + B().units_on_tiles({{x = p.x, y = p.y}}, zz) end
                if n > 0 then return wait('somebody stands under its shaft') end
                if not dry and not B().designate({{x = p.x, y = p.y, text = 'h1'}}, z, 'dig') then
                    return refused('the game would not dig its shaft')
                end
                return out{ok = true, level = z, left = p.zw - z + 1, dry_run = dry or nil}
            end
        end
        return go('top')
    end
    if d.stage == 'top' then
        local t = T(p.stair.x, p.stair.y, p.zw)
        if t and (t.shape == 'EMPTY' or t.shape == 'RAMP_TOP') then return go('floor') end
        local n = anybody_below(p)
        if n > 0 then return wait(('%d below: the stair stays until they are up'):format(n)) end
        local bad = open_at(p)
        if bad then return wait('it is open at ' .. bad .. ': nothing is closed or let in', {open_at = bad}) end
        if not t.designated and not dry and not B().designate({{x = p.stair.x, y = p.stair.y, text = 'h1'}}, p.zw, 'dig') then
            return refused('the game would not take its stair away')
        end
        return wait('its stair is being taken away')
    end
    if d.stage == 'floor' or d.stage == 'capping' then
        local cap = d.stage == 'capping'
        local at = cap and {x = p.x, y = p.y} or p.stair
        local t = T(at.x, at.y, p.zw)
        local b = bld(at.x, at.y, p.zw)
        if cap and b and b.type == 'Well' then
            if not dry then pcall(dfhack.buildings.deconstruct, b.b) end
            return wait('its well is being taken down')
        end
        if t and t.shape == 'FLOOR' and not b then return go(cap and 'capped' or 'well') end
        if not b then
            if not dry and not B().designate({{x = at.x, y = at.y, text = 'Cf'}}, p.zw, 'build') then
                return refused('the game would not floor over its stair')
            end
            return out{ok = true, floor = true, dry_run = dry or nil}
        end
        return wait('a floor is being built over it')
    end
    if d.stage == 'well' then
        local w = bld(p.x, p.y, p.zw)
        if not w then
            if not dry and not B().designate({{x = p.x, y = p.y, text = 'l'}}, p.zw, 'build') then return refused('the game would not place its well') end
            return out{ok = true, well = true, dry_run = dry or nil}
        end
        if not w.built then return wait('its well is being built') end
        return go('plug')
    end
    if d.stage == 'plug' then
        if opts.open_caverns ~= true then return wait('it is dug and dry: its water waits for leave to open the cavern', {asks_cavern = true}) end
        if not (gate and gate.built and d.proven) then return wait('its gate is not there') end
        if not gate.closed then shut_now(p, d) return wait('its gate is shut first') end
        if not lake(T(p.water.x, p.water.y, p.zr)) then return wait('the lake stands low beside its plug') end
        local n = anybody_below(p)
        if n > 0 then return wait(('%d below: the plug waits'):format(n)) end
        local bad = open_at(p)
        if bad then return wait('it is open at ' .. bad .. ': no water is let in', {open_at = bad}) end
        local deep = B().dig_check_tiles({{x = p.plug.x, y = p.plug.y}}, p.zr, (not dry) and 'lake_cistern' or nil)
        if deep then return wait('its plug is left alone: ' .. tostring(deep)) end
        local why = danger_at(p, false)
        if why then return wait('its plug waits: ' .. why, {danger = why}) end
        if dry then return out{ok = true, dry_run = true, plug = true} end
        B().forbid_items_on(room(p), p.zr); B().forbid_items_on(way(p), p.zr)
        B().designate({{x = p.plug.x, y = p.plug.y, text = 'd'}}, p.zr, 'dig')
        local pos = ('%d,%d,%d'):format(p.plug.x, p.plug.y, p.zr)
        pcall(dfhack.run_command_silent, 'dig-now', pos, pos)
        local t = T(p.plug.x, p.plug.y, p.zr)
        if t and t.shape == 'WALL' then return refused('dig-now did not dig its plug') end
        d.open_since = now()
        local ok = B().pull(d.lever_id, true)
        watch_start()
        return go('filling', {opened = ok and true or false})
    end
    local depth = depth_of(p)
    if d.stage == 'filling' then
        if depth >= FULL then
            if not gate.closed then
                if not dry then shut_now(p, d) end
                return out{ok = true, shut = true, depth = depth, dry_run = dry or nil}
            end
            if not dry then d.held, d.open_since, d.filled = nil, nil, now() end
            return go('done', {depth = depth})
        end
        local why = danger_at(p, not gate.closed)
        if why then
            if not dry then shut_now(p, d); d.held = why; save_state(d) end
            return wait(('%d/7, its gate shut: %s'):format(depth, why), {depth = depth, danger = why})
        end
        if gate.closed then
            if gate.opening or gate.closing then return wait('its gate moves') end
            if dry then return out{ok = true, dry_run = true, open = true, depth = depth} end
            d.held, d.open_since = nil, now(); save_state(d)
            local ok, e = B().pull(d.lever_id, true)
            watch_start()
            return out{ok = ok and true or false, opened = true, depth = depth, error = not ok and tostring(e) or nil}
        end
        if not dry then watch_start() end
        if now() - (d.open_since or now()) > FILL_DAYS * 1200 then
            if not dry then shut_now(p, d); d.slow = true; save_state(d) end
            return go('done', {depth = depth, slow = true})
        end
        return wait(('it fills: %d/7'):format(depth), {depth = depth})
    end
    if d.stage == 'done' then
        if not gate.closed then if not dry then shut_now(p, d) end return out{ok = true, shut = true, depth = depth, dry_run = dry or nil} end
        if depth < LOW and lake(T(p.plug.x, p.plug.y, p.zr)) then return go('filling', {refill = true, depth = depth}) end
        return {ok = false, rejected = true, done = true, stage = 'done', depth = depth, error = 'the reserve stands full enough'}
    end
    return {ok = false, rejected = true, stage = d.stage, error = 'the reserve is closed for good'}
end

-- == The report ==

function report()
    local d = load_state()
    local out = {stage = d.stage, none = d.none, none_at = d.none_at}
    local p = d.plan
    if not p then out.searching = SEARCH ~= nil or nil; return out end
    out.well = {x = p.x, y = p.y, z = p.zw}
    out.levels, out.tunnel, out.cavern = p.zw - p.zr, #p.tunnel, p.cavern
    out.since, out.begun, out.proven, out.filled, out.held, out.fails, out.slow = d.since, d.begun, d.proven, d.filled, d.held, d.fails, d.slow
    local g = gate_of(p)
    out.gate = g and (not g.built and 'planned' or g.closed and 'shut' or 'open') or 'none'
    if d.stage == 'dig' then out.left = dig_left(p) end
    if d.stage == 'filling' or d.stage == 'done' then
        out.depth = depth_of(p)
        out.unwatched = (out.gate == 'open' and not WATCH.on) or nil
    end
    if d.stage == 'gate' then
        local f, r = B().count_items('FLOODGATE')
        out.floodgates_free, out.floodgates_reserved = f, r
        out.mechanisms_free = #(reqscript('ai-gates').free_mechanisms(3, nil) or {})
    end
    return out
end
