--@ module = true
-- The first hospital's beds, and a dry four-bed room beside it.
VERSION_MARK = '0.110.0'

local function hospital(loc)
    return df.abstract_building_type[loc:getType()] == 'HOSPITAL' and not loc.flags.DOES_NOT_EXIST
end

local function locations()
    local site = dfhack.world.getCurrentSite()
    local rows = {}
    for _, loc in ipairs(site and site.buildings or {}) do
        if hospital(loc) then rows[#rows + 1] = loc end
    end
    table.sort(rows, function(a, b) return a.id < b.id end)
    return rows, site
end

local function contains(z, x, y)
    return x >= z.x1 and x <= z.x2 and y >= z.y1 and y <= z.y2 and dfhack.buildings.containsTile(z, x, y)
end

function find(zone_id)
    local zone = df.building.find(zone_id)
    if not zone then return end
    local rows = locations()
    for _, loc in ipairs(rows) do
        for _, id in ipairs(loc:getContents().building_ids) do
            if id == zone_id then return zone, loc end
        end
    end
end

function report()
    local rows = locations()
    local loc = rows[1]
    if not loc then return {available = true} end
    local zone, zones = nil, 0
    for _, id in ipairs(loc:getContents().building_ids) do
        local z = df.building.find(id)
        if z then
            zones = zones + 1
            if not zone or z.id < zone.id then zone = z end
        end
    end
    if not zone then return end
    local beds, finished = {}, 0
    for _, b in ipairs(df.global.world.buildings.other.BED or {}) do
        if b.z == zone.z and contains(zone, b.centerx, b.centery) and b:getBuildStage() == b:getMaxBuildStage() then
            beds[b.centerx * 100000 + b.centery] = true
            finished = finished + 1
        end
    end
    local used = 0
    for _, u in ipairs(dfhack.units.getCitizens()) do
        local j, p = u.job.current_job, u.pos
        local k = p.x * 100000 + p.y
        if p.z == zone.z and beds[k] and j and j.job_type == df.job_type.Rest then
            beds[k], used = nil, used + 1
        end
    end
    local out = {available = true, location_id = loc.id, zone_id = zone.id, finished = finished, occupied = used,
                 expansion = zones > 1 or #rows > 1, second_location = rows[2] and rows[2].id}
    for _, p in ipairs(reqscript('ai-builder').projects_read_only().list or {}) do
        if p.ward_from == zone.id then
            if p.phase == 'cancelled' then out.cancelled_project = p.id
            else out.expansion = true end
        end
    end
    return out
end

function point(q, x, y)
    if q == 1 then return -y, x end
    if q == 2 then return -x, -y end
    if q == 3 then return y, -x end
    return x, y
end

function layout(L, q, dig_rect, add)
    local function rect(x, y, w, h)
        local a, b = point(q, x, y)
        local c, d = point(q, x + w - 1, y + h - 1)
        return math.min(a, c), math.min(b, d), math.abs(a - c) + 1, math.abs(b - d) + 1
    end
    local function furniture(x, y, key, kind)
        x, y = point(q, x, y)
        add(L, 'build', x, y, key, kind)
    end
    dig_rect(L, rect(0, 0, 2, 2))
    dig_rect(L, rect(2, -2, 6, 6))
    for _, y in ipairs({-2, 3}) do
        furniture(3, y, 'b', 'Bed')
        furniture(5, y, 'b', 'Bed')
        furniture(7, y, 'h', 'Box')
    end
    furniture(7, 2, 't', 'Table')
    local x, y, w, h = rect(2, -2, 6, 6)
    add(L, 'zone', x, y, ('m(%dx%d)'):format(w, h))
    L.summary = {hospital_beds = 4, ward_bay = true}
end

local function entrances(z)
    local rows = {}
    for q = 0, 3 do
        local along_y = q % 2 == 0
        local first, last = along_y and z.y1 or z.x1, along_y and z.y2 or z.x2
        local mid = (first + last) // 2
        for gap = 0, math.min(8, last - first) do  -- a guess: try beside the main lane first
            for _, d in ipairs(gap == 0 and {0} or {-gap, gap}) do
                local p = mid + d
                if p > first and p < last then
                    local x = along_y and (q == 0 and z.x2 + 1 or z.x1 - 1) or p
                    local y = along_y and p or (q == 1 and z.y2 + 1 or z.y1 - 1)
                    rows[#rows + 1] = {q = q, x = x, y = y}
                end
            end
        end
    end
    return rows
end

function bay_site(B, z, stairs, reserved, style)
    local groups = B.citizen_groups()
    local layouts = reqscript('ai-layouts')
    local forms = {}
    local main, group
    for _, stair in ipairs(stairs) do
        local g = B.walk_group(stair.x, stair.y, z.z)
        if z.z >= stair.z_bottom and z.z <= stair.z_top and groups[g] and B.stair_reach(stair)(z.z) then
            main, group = stair, g
            break
        end
    end
    if not main then return end
    local started = os.clock()
    for _, a in ipairs(entrances(z)) do
        if os.clock() - started > 0.20 then return end  -- a guess for this bounded check
        local entry = {}
        local function connects(y)
            local dx, dy = point(a.q, -1, y)
            local x, yy = a.x + dx, a.y + dy
            local tile = B.info(x, yy, z.z)
            if contains(z, x, yy) and B.walk_group(x, yy, z.z) == group and tile
                    and not (tile.liquid or tile.aquifer or tile.outside) and not dfhack.buildings.findAtTile(xyz2pos(x, yy, z.z)) then
                entry[#entry + 1] = {x = x, y = yy}
                return true
            end
        end
        if connects(0) and connects(1) then
            forms[a.q] = forms[a.q] or layouts.make('hospital', {ward_turn = a.q, style = style})
            local L = forms[a.q]
            local clear, _, area = B.check_site(L, {}, a.x, a.y, z.z, reserved, nil, function(x, y)
                return contains(z, x, y) and B.walk_group(x, y, z.z) == group
            end)
            if clear then
                return {anchor = {x = a.x, y = a.y}, stair = main, z = z.z, area = area, extra = {},
                        corridor = 0, new_corridor = 0, ward_entry = entry}, L
            end
        end
    end
end

function second_site(B, L, stairs, reserved, ceil_z)
    local found = B.second_state()
    if not found or found.state ~= 'open' then return end
    local top, bottom = math.tointeger(found.elev_top), math.tointeger(found.elev_bottom)
    if not top or not bottom or top <= bottom then return end
    local offset = B.elevation_offset()
    top, bottom = top - offset, bottom - offset
    local stair
    for _, s in ipairs(stairs) do
        if s.x == found.x and s.y == found.y then stair = s break end
    end
    local groups = B.citizen_groups()
    if not stair then
        for z = top, bottom, -1 do
            if groups[B.walk_group(found.x, found.y, z)] and B.stair_shape(found.x, found.y, z) then
                local hi, lo = B.stair_run(found.x, found.y, z)
                stair = {x = found.x, y = found.y, z_top = hi, z_bottom = lo, citizen_z = z}
                break
            end
        end
    end
    if not stair then return end
    top, bottom = math.min(top, stair.z_top), math.max(bottom, stair.z_bottom)
    if top <= bottom then return end
    local wells = {}
    local burrows = reqscript('ai-society-burrows')
    for _, w in ipairs(df.global.world.buildings.other.WELL or {}) do
        if burrows.well_gives_water(w) then
            for _, d in ipairs({{-1, 0}, {1, 0}, {0, -1}, {0, 1}}) do
                wells[#wells + 1] = {x = w.centerx, y = w.centery, z = w.z,
                                   group = B.walk_group(w.centerx + d[1], w.centery + d[2], w.z)}
            end
        end
    end
    if #wells == 0 then return end
    local began = os.clock()
    local ok, site = pcall(function()
        for _, lv in ipairs(B.stair_levels(stair)) do
            local g = B.walk_group(stair.x, stair.y, lv.z)
            if not lv.extend and lv.z >= bottom and lv.z <= top and (not ceil_z or lv.z <= ceil_z) and groups[g] then
                local near = B.offset_sites(L, stair, lv.z, reserved, function(good, _, s)
                    if os.clock() - began > 0.25 then error('ward search timed out') end  -- a guess
                    if good then
                        for _, water in ipairs(wells) do
                            local steps = math.abs(s.anchor.x - water.x) + math.abs(s.anchor.y - water.y)
                                + 3 * math.abs(s.z - water.z)
                            if water.group == g and steps <= 28 then return s end  -- a guess for nearby water
                        end
                    end
                end, nil, nil, B.room_tiles(lv.z))
                if near then near.stair = stair; return near end
            end
        end
    end)
    if ok then return site end
end

-- Match only the new zone's exact rectangle, including on retry after reload.
function placed_zone(p)
    local c = p.cells and p.cells.zone and p.cells.zone[1]
    if not c then return end
    local w, h = c.text:match('%((%d+)x(%d+)%)$')
    if not w then return end
    local x, y = p.anchor.x + c.x, p.anchor.y + c.y
    for _, z in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(x, y, p.z)) or {}) do
        if z.x1 == x and z.y1 == y and z.x2 == x + tonumber(w) - 1 and z.y2 == y + tonumber(h) - 1
                and df.civzone_type[z.type] == 'MeetingHall' and (p.ward_location or find(z.id)) then return z end
    end
end

-- Extra furniture goes by the sides, clear of the lane and its entrances.
function side_slots(zone_id)
    local entries, ward = {}, nil
    for _, p in ipairs(reqscript('ai-builder').projects_read_only().list or {}) do
        if p.phase ~= 'cancelled' and (p.ward_from or p.ward_layout) then
            if p.ward_from == zone_id then
                for _, a in ipairs(p.ward_entry or {}) do entries[a.x * 100000 + a.y] = true end
            end
            local z = placed_zone(p)
            if z and z.id == zone_id then ward = z end
        end
    end
    if not ward and not next(entries) then return end
    return function(x, y)
        if entries[x * 100000 + y] then return false end
        if not ward then return true end
        local x_edge, y_edge = x == ward.x1 or x == ward.x2, y == ward.y1 or y == ward.y2
        local x_gap = math.abs(2 * x - ward.x1 - ward.x2) <= 2
        local y_gap = math.abs(2 * y - ward.y1 - ward.y2) <= 2
        return (x_edge or y_edge) and not (x_edge and y_gap or y_edge and x_gap)
    end
end

function parent(p)
    local parent, loc = find(p.ward_from)
    if parent and loc.id == p.ward_location then return loc end
end

function join(p, z)
    if not z then return false end
    local loc = parent(p)
    if not loc then return false end
    if z.location_id >= 0 and z.location_id ~= loc.id then return false end
    local ids = loc:getContents().building_ids
    local site = dfhack.world.getCurrentSite()
    if z.location_id == loc.id and z.site_id == site.id then
        for _, id in ipairs(ids) do if id == z.id then return true end end
    end
    z:uncategorize()
    z.site_id, z.location_id = site.id, loc.id
    z:categorize(true)
    for _, id in ipairs(ids) do if id == z.id then return true end end
    ids:insert('#', z.id)
    return true
end
