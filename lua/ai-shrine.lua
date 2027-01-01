--@ module = true
-- A small room off the first bedroom landing and a turned temple route.
VERSION_MARK = '0.110.0'

local TICKS_PER_YEAR, TICKS_PER_SEASON = 403200, 100800

function season(now)
    return now.year * 4 + now.tick // TICKS_PER_SEASON
end

local function stamp(now)
    if type(now) == 'table' and math.tointeger(now.year) and math.tointeger(now.tick) then
        return now.year * TICKS_PER_YEAR + now.tick
    end
end

function used(data, now, landmarks)
    if data.shrine_season == season(now) then return true end
    for _, p in ipairs(data.list or {}) do
        if p.kind == 'temple' and not (p.params or {}).profession and stamp(p.started)
                and season(p.started) == season(now) then return true end
    end
    for _, p in ipairs((landmarks or {}).list or {}) do
        if p.zone == 'temple' and stamp(p.started) and season(p.started) == season(now) then return true end
    end
    return false
end

function home(data)
    local first = data.shrine_home
    if first then return first end
    -- Archived boxes are older than the kept finished bedroom levels.
    for _, a in ipairs(data.old_areas or {}) do
        if a.kind == 'bedrooms' and not a.abandoned and math.tointeger(a.z) then
            if a.landing then return {z = a.z, x = a.landing.x, y = a.landing.y} end
            return {z = a.z, x = (a.x1 + a.x2) // 2, y = (a.y1 + a.y2) // 2, area = a}
        end
    end
    for _, p in ipairs(data.list or {}) do
        if p.kind == 'bedrooms' and p.phase ~= 'cancelled' and math.tointeger(p.z) then
            if p.phase == 'dig' then return end
            local a = p.stair or p.anchor
            if a and math.tointeger(a.x) and math.tointeger(a.y) then
                return {z = p.z, x = a.x, y = a.y, project_id = p.id}
            end
        end
    end
end

function layout(L, width, dig_rect, add)
    local top = -(width // 2)
    dig_rect(L, 1, top, width, width)
    add(L, 'build', width, 0, 's', 'Statue')
    add(L, 'zone', 1, top, ('m{location=temple}(%dx%d)'):format(width, width))
    L.halls[1] = {x = 1, y = top, w = width, h = width}
    L.summary = {temple = 'shrine', shrine_role = 'home', statues = 1}
end

function zone(p)
    local c = p.cells and p.cells.zone and p.cells.zone[1]
    local w, h
    if c then w, h = c.text:match('%((%d+)x(%d+)%)$') end
    if not w then return end
    local x, y = p.anchor.x + c.x, p.anchor.y + c.y
    local site = dfhack.world.getCurrentSite()
    if not site or not site.buildings then return nil, nil, true end
    for _, loc in ipairs(site.buildings) do
        if df.abstract_building_type[loc:getType()] == 'TEMPLE' and not loc.flags.DOES_NOT_EXIST then
            for _, id in ipairs(loc:getContents().building_ids) do
                local z = df.building.find(id)
                if z and z.z == p.z and z.x1 == x and z.x2 == x + tonumber(w) - 1
                        and z.y1 == y and z.y2 == y + tonumber(h) - 1 and z.location_id == loc.id then return loc, z end
            end
        end
    end
end

function dedicated(loc, pr)
    if not pr.religion and not pr.deity_hf then return true end
    if pr.religion then
        return df.religious_practice_type[loc.deity_type] == 'RELIGION_ENID' and loc.deity_data.Religion == pr.religion
    end
    return df.religious_practice_type[loc.deity_type] == 'WORSHIP_HFID' and loc.deity_data.Deity == pr.deity_hf
end

local function roles(data, out)
    local best
    for _, p in ipairs(data.list or {}) do
        if p.kind == 'temple' and not (p.params or {}).profession then
            local t = stamp(p.started)
            if t and (not best or best < t) then best, out.started = t, p.started end
            local role = (p.summary or {}).shrine_role
            if role and p.phase ~= 'cancelled' and (p.phase == 'dig' or zone(p)) then
                out[role == 'home' and 'home_shrine' or 'ceremonial'] = true
            end
        end
    end
end

local STEPS = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}}
local FLOOR = {FLOOR = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP = true}
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end

-- Follow a short same-level walk. Each step is read live, even on a paused map.
function walk_route(h, zone, read, contains)
    if h.z ~= zone.z then return 'unreadable' end
    local margin, limit, seconds = 3, 384, 0.08  -- guesses for the short walk from the landing
    local x1, x2 = math.min(h.x, zone.x1) - margin, math.max(h.x, zone.x2) + margin
    local y1, y2 = math.min(h.y, zone.y1) - margin, math.max(h.y, zone.y2) + margin
    local queue, seen, uncertain, danger = {}, {}, false, false
    local deadline = os.clock() + seconds
    local function step(x, y, prev)
        local k = key(x, y, h.z)
        if seen[k] then return end
        seen[k] = true
        local state = read(x, y, h.z)
        if x < x1 or x > x2 or y < y1 or y > y2 then
            if state == 'dangerous' then
                danger = true
            elseif state ~= 'blocked' then
                uncertain = true
            end
            return
        end
        if state == 'open' then
            queue[#queue + 1] = {x = x, y = y, z = h.z, prev = prev}
        elseif state == 'dangerous' then
            danger = true
        elseif state ~= 'blocked' then
            uncertain = true
        end
    end
    step(h.x, h.y)
    local i = 1
    while i <= #queue do
        if i > limit or os.clock() > deadline then return 'unreadable' end
        local p = queue[i]
        if p.x >= zone.x1 and p.x <= zone.x2 and p.y >= zone.y1 and p.y <= zone.y2 and contains(p.x, p.y) then
            local path = {}
            while p do path[#path + 1] = {x = p.x, y = p.y, z = p.z}; p = p.prev end
            return 'reachable', path
        end
        for _, d in ipairs(STEPS) do step(p.x + d[1], p.y + d[2], p) end
        i = i + 1
    end
    return danger and 'dangerous' or uncertain and 'unreadable' or 'blocked'
end

local function live_reader(B, h)
    local U = reqscript('ai-util')
    local spots, unread = U.danger_spots_read()
    local alert = df.global.plotinfo.alerts.civ_alert_idx ~= 0
    local w, ht = B.map_size()
    local group = B.walk_group(h.x, h.y, h.z)
    return function(x, y, z)
        if alert then return 'dangerous' end
        if x < 0 or y < 0 or x >= w or y >= ht then return 'blocked' end
        local t = B.tile_info(x, y, z)
        if not t then return 'unreadable' end
        if t.shape == 'WALL' then return 'blocked' end
        if t.hidden then return 'unreadable' end
        if t.liquid or U.near_danger(spots, x, y, z) then return 'dangerous' end
        if unread > 0 then return 'unreadable' end
        if not FLOOR[t.shape] then return 'blocked' end
        if t.building then
            local _, occupancy = dfhack.maps.getTileFlags(x, y, z)
            local occ = occupancy and df.tile_building_occ[occupancy.building]
            if not occ then return 'unreadable' end
            if occ == 'Obstacle' or occ == 'Impassable' or occ == 'Well' or occ == 'Planned' then return 'blocked' end
            if occ == 'Dynamic' then
                local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
                local kind = b and df.building_type[b:getType()]
                if kind == 'Door' or kind == 'Hatch' then
                    if b.door_flags.forbidden then return 'blocked' end
                elseif kind == 'Floodgate' or kind == 'GrateWall' or kind == 'BarsVertical' then
                    if b.gate_flags.closed then return 'blocked' end
                elseif kind ~= 'Trap' then
                    return 'unreadable'
                end
            end
        end
        if group == 0 or B.walk_group(x, y, z) ~= group then return 'blocked' end
        return 'open'
    end
end

local function read_routes(B, data, h)
    local out, path, active, incomplete = {state = 'missing'}, nil, {}, false
    if not h then return out, path, active end
    local ok_read, read = pcall(live_reader, B, h)
    local deadline = os.clock() + 0.35
    -- New rooms are last in saved order. Prefer a replacement only once it serves a live walk.
    for i = #(data.list or {}), 1, -1 do
        local p = data.list[i]
        if p.kind == 'temple' and p.phase ~= 'cancelled' and (p.summary or {}).shrine_role == 'home' then
            if os.clock() >= deadline then
                if not path then out.state = 'unreadable' end
                incomplete = true
                break
            end
            local ok, loc, z, missing = pcall(zone, p)
            local state = 'unreadable'
            if not ok or missing then
                incomplete = true
            elseif loc and z then
                if z.spec_sub_flag.active == true then
                    active[loc.id] = true
                    if ok_read and not path then
                        local walked_ok, status, walked = pcall(walk_route, h, z, read,
                            function(x, y) return dfhack.buildings.containsTile(z, x, y) end)
                        if walked_ok then state = status end
                        if walked_ok and walked then
                            out.state, out.location_id, out.zone_id, out.project_id = state, loc.id, z.id, p.id
                            path = walked
                        end
                    end
                elseif z.spec_sub_flag.active == false then
                    state = 'blocked'
                end
            elseif p.phase == 'dig' or p.phase == 'furnish' then
                out.pending = out.pending or p.id
                state = 'missing'
            else
                state = 'blocked'
            end
            if not path and (out.state == 'missing' or state == 'dangerous' or state == 'unreadable' and out.state == 'blocked') then
                out.state = state
            end
        end
    end
    return out, path, active, incomplete
end

function route_read(B, data, h)
    local ok, route, path, active, incomplete = pcall(read_routes, B, data, h)
    if ok then return route, path, active, incomplete end
    return {state = 'unreadable'}, nil, {}, true
end

function keeps(B)
    local data, read = B.projects_read_only(true)
    if read == false then return {}, nil, true end
    local route, path, active, incomplete = route_read(B, data, home(data))
    if path then return {[route.location_id] = true}, path end
    return active, nil, incomplete
end

function claim(B, z)
    local _, path = keeps(B)
    local held = {}
    for _, p in ipairs(path or {}) do
        if p.z == z then held[key(p.x, p.y, p.z)] = true end
    end
    return function(x, y) return held[key(x, y, z)] == true end
end

function report(prayer_access)
    local B = reqscript('ai-builder')
    local data = B.projects_read_only()
    local out = {available = true, season = data.shrine_season}
    local h = home(data)
    if h then out.home = {elevation = h.z + B.elevation_offset(), project_id = h.project_id} end
    roles(data, out)
    if prayer_access ~= false and h then out.home_route = route_read(B, data, h) end
    for _, p in ipairs(B.landmarks_data().list or {}) do
        if p.zone == 'temple' and stamp(p.started) and (not stamp(out.started) or stamp(p.started) > stamp(out.started)) then
            out.started = p.started
        end
    end
    return out
end

local function dining_boxes(data)
    local by_z = {}
    local function add(z)
        by_z[z.z] = by_z[z.z] or {}
        table.insert(by_z[z.z], z)
    end
    for _, z in ipairs(df.global.world.buildings.other.ZONE_DINING_HALL or {}) do add(z) end
    for _, p in ipairs(data.list or {}) do
        if p.kind == 'dining' and p.phase ~= 'cancelled' and p.anchor and p.z then
            for _, c in ipairs(p.cells and p.cells.zone or {}) do
                local w, h = c.text:match('^d.*%((%d+)x(%d+)%)$')
                if w then
                    local x, y = p.anchor.x + c.x, p.anchor.y + c.y
                    add({x1 = x, x2 = x + tonumber(w) - 1, y1 = y, y2 = y + tonumber(h) - 1, z = p.z, planned = true})
                end
            end
        end
    end
    return by_z
end

local function dining(boxes, x, y)
    for _, z in ipairs(boxes or {}) do
        if x >= z.x1 and x <= z.x2 and y >= z.y1 and y <= z.y2
                and (type(z) == 'table' and z.planned or dfhack.buildings.containsTile(z, x, y)) then
            return true
        end
    end
    return false
end

local function walk_cells(stair, anchor, dx, dy, length)
    local cells = {}
    for i = 1, length do
        table.insert(cells, {x = stair.x + dx * i - anchor.x, y = stair.y + dy * i - anchor.y})
    end
    return cells
end

-- Older shrine records saved the corridor cut, but not the floor already
-- walked from the stair. Its first straight link gives the direction.
function legacy_walk(p)
    local role = (p.summary or {}).shrine_role
    if not role or not p.stair or not p.anchor then return {} end
    local corridor, cut = math.tointeger(p.corridor), math.tointeger(p.new_corridor)
    if not corridor or not cut then return {} end
    local length = corridor - cut - (role == 'ceremonial' and 2 or 0)
    if length <= 0 then return {} end
    local ax, ay = p.anchor.x - p.stair.x, p.anchor.y - p.stair.y
    local first
    for _, c in ipairs(p.links or {}) do
        local dx, dy = ax + c.x, ay + c.y
        local steps = math.abs(dx) + math.abs(dy)
        if (dx == 0 or dy == 0) and steps > length and (not first or steps < first.steps) then
            first = {dx = dx, dy = dy, steps = steps}
        end
    end
    if not first and role == 'home' and (ax == 0 or ay == 0) then
        local steps = math.abs(ax) + math.abs(ay)
        if steps > length then first = {dx = ax, dy = ay, steps = steps} end
    end
    if not first then return {} end
    return walk_cells(p.stair, p.anchor, first.dx // first.steps, first.dy // first.steps, length)
end

local function slab_at(x, y, z)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    return b and b:getType() == df.building_type.Slab
end

function site(B, L, params, data, stairs, reserved, ceil)
    local h = home(data)
    if not h then return nil, 'the first bedroom landing is not ready' end
    local groups = B.citizen_groups()
    local home_stair, distance
    for _, s in ipairs(stairs) do
        local x, y = h.x, h.y
        if h.area then
            x = math.max(h.area.x1, math.min(h.area.x2, s.x))
            y = math.max(h.area.y1, math.min(h.area.y2, s.y))
        end
        local d = math.abs(x - s.x) + math.abs(y - s.y)
        if (not distance or d < distance) and h.z >= s.z_bottom and h.z <= s.z_top
                and groups[B.walk_group(s.x, s.y, h.z)] and B.stair_reach(s)(h.z) then
            home_stair, distance = s, d
        end
    end
    if not home_stair or distance > 10 then return nil, 'the first bedroom landing cannot be reached' end -- a guess
    local boxes, noon = dining_boxes(data), os.clock()
    local function approach(z, turned)
        for step = math.min(h.z, z), math.max(h.z, z) do
            if dining(boxes[step], home_stair.x, home_stair.y) then return end
        end
        if ceil and z > ceil then return end
        local grammar = {dogleg = turned, require_turn = turned, avenue = 1, doors = 'open', keep_walk = true,
                         skip_walk = function(x, y) return dining(boxes[z], x, y) or slab_at(x, y, z) end}
        local found = B.offset_sites(L, home_stair, z, reserved, function(ok, _, s)
            if os.clock() - noon > 0.45 then error('shrine search timed out') end  -- a guess
            if not ok or (not turned and s.corridor > 10) then return end  -- a guess for the landing path
            for x, col in pairs(s.extra) do
                for y in pairs(col) do
                    if dining(boxes[z], s.anchor.x + x, s.anchor.y + y) then return end
                end
            end
            return s
        end, nil, grammar, B.room_tiles(z, data))
        if found then
            found.stair = home_stair
            local d = found.direction
            found.shrine_walk = walk_cells(home_stair, found.anchor, d.x, d.y, found.walked)
        end
        return found
    end
    local ok, found = pcall(function()
        if params.shrine_role == 'home' then return approach(h.z, false) end
        local reach = B.stair_reach(home_stair)
        for _, lv in ipairs(B.stair_levels(home_stair)) do
            if not lv.extend and lv.z ~= h.z and reach(lv.z) then
                local s = approach(lv.z, true)
                if s then return s end
            end
        end
    end)
    if ok and found then return found, nil, h end
    return nil, 'no safe prayer room with a clear approach at the required landing'
end
