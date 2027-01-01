--@module = true
PART_VERSION = '0.110.0'
-- Audit dining and library seats and place chairs where tables need them.

local function B() return reqscript('ai-builder') end

local SEATS = reqscript('ai-seats')
local SITE_KEY = 'ai-overseer/seats'
local SIDES = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

GAME = GAME or {}

function GAME.zones()
    local zones, libraries = {}, {}

    local function add_zones(group, kind, include)
        pcall(function()
            for _, zone in ipairs(df.global.world.buildings.other[group]) do
                local ok, entry = pcall(function()
                    if include(zone) then
                        return {
                            id = zone.id, kind = kind, z = zone.z,
                            x1 = zone.x1, y1 = zone.y1, x2 = zone.x2, y2 = zone.y2,
                        }
                    end
                end)
                if ok and entry then zones[#zones + 1] = entry end
            end
        end)
    end

    add_zones('ZONE_DINING_HALL', 'dining', function(zone)
        return zone.assigned_unit_id == -1
    end)

    pcall(function()
        local site = dfhack.world.getCurrentSite()
        if not site then return end
        for _, loc in ipairs(site.buildings) do
            pcall(function()
                if df.abstract_building_type[loc:getType()] == 'LIBRARY' and not loc.flags.DOES_NOT_EXIST then
                    for _, id in ipairs(loc:getContents().building_ids) do
                        libraries[id] = true
                    end
                end
            end)
        end
    end)

    add_zones('ZONE_MEETING_HALL', 'library', function(zone)
        return libraries[zone.id] == true
    end)
    return zones
end

function GAME.has(zone, x, y)
    local ok, contains = pcall(function()
        return dfhack.buildings.containsTile(df.building.find(zone.id), x, y)
    end)
    return not ok or contains
end

function GAME.piece(x, y, z)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    if not b then return nil end
    return df.building_type[b:getType()], b:getBuildStage() >= b:getMaxBuildStage()
end

function GAME.tile(x, y, z)
    return B().tile_info(x, y, z)
end

function GAME.place(x, y, z, dry)
    return B().qf_try('build', {{x = 0, y = 0, text = 'c'}}, z, x, y, dry)
end

function GAME.off()
    return B().elevation_offset()
end

function GAME.mode()
    return reqscript('ai-util').site_get(SITE_KEY, {}).on
end

function GAME.set_mode(v)
    reqscript('ai-util').site_put(SITE_KEY, {on = v})
end

local function integer(v)
    return type(v) == 'number' and math.tointeger(v) ~= nil
end

local function fits(zone)
    return type(zone) == 'table' and integer(zone.id) and integer(zone.z)
        and (zone.kind == 'dining' or zone.kind == 'library')
        and integer(zone.x1) and integer(zone.x2) and integer(zone.y1) and integer(zone.y2)
        and zone.x1 <= zone.x2 and zone.x2 - zone.x1 < 64
        and zone.y1 <= zone.y2 and zone.y2 - zone.y1 < 64
end

local function look(zone, max, chair_floor)
    local x1, y1, x2, y2, z = zone.x1, zone.y1, zone.x2, zone.y2, zone.z
    local left, top = x1 - 2, y1 - 2
    local width = x2 - x1 + 5
    local tiles, members = {}, {}
    local tables, chairs, built_tables, built_chairs = {}, {}, {}, {}

    local function key(x, y)
        return (y - top) * width + (x - left)
    end

    local function sample(x, y)
        local i = key(x, y)
        if not tiles[i] then
            local tile_ok, tile = pcall(GAME.tile, x, y, z)
            local piece_ok, kind, built = pcall(GAME.piece, x, y, z)
            if not piece_ok then kind, built = nil, false end
            local walkable = tile_ok and type(tile) == 'table' and tile.shape == 'FLOOR' and not tile.hidden
                and (not tile.liquid or tile.liquid == 0) and piece_ok
                and (kind == 'Door' or kind == 'Hatch' or (kind == nil and (not tile.building or tile.building == 0)))
            tiles[i] = {kind = kind, built = built, free = walkable}
        end
        return tiles[i]
    end

    local function free(x, y)
        return x >= left and x <= x2 + 2 and y >= top and y <= y2 + 2 and sample(x, y).free
    end

    local function inside(x, y)
        return x >= x1 and x <= x2 and y >= y1 and y <= y2 and members[key(x, y)] == true
    end

    for y = y1, y2 do
        for x = x1, x2 do
            if GAME.has(zone, x, y) then
                members[key(x, y)] = true
                local p = sample(x, y)
                if p.kind == 'Table' then
                    tables[#tables + 1] = {x, y}
                    if p.built then built_tables[#built_tables + 1] = {x, y} end
                elseif p.kind == 'Chair' then
                    chairs[#chairs + 1] = {x, y}
                    if p.built then built_chairs[#built_chairs + 1] = {x, y} end
                end
            end
        end
    end

    local starts = {}
    for y = y1, y2 do
        for x = x1, x2 do
            if inside(x, y) and free(x, y) then
                for _, side in ipairs(SIDES) do
                    local nx, ny = x + side[1], y + side[2]
                    if not inside(nx, ny) and free(nx, ny) then
                        starts[#starts + 1] = {x, y}
                        break
                    end
                end
            end
        end
    end
    if #starts == 0 then starts = nil end

    local audit = SEATS.audit(tables, chairs, free, starts)
    audit.built = 0
    if #built_tables == #tables and #built_chairs == #chairs then
        audit.built = audit.seats
    elseif #built_tables > 0 and #built_chairs > 0 then
        audit.built = SEATS.audit(built_tables, built_chairs, free, starts).seats
    end
    audit.coming = audit.seats - audit.built

    local spots, none = SEATS.mend(tables, chairs, free, starts, max or 4, chair_floor)
    return audit, spots, none
end

local cursor, cache

local function forget()
    cursor, cache = nil, {}
end

forget()

local function section()
    if GAME.mode() ~= true then
        forget()
        return {mode = false}
    end

    local zones, seen, kept = {}, {}, {}
    for _, zone in ipairs(GAME.zones() or {}) do
        if fits(zone) and not seen[zone.id] then
            seen[zone.id] = true
            zones[#zones + 1] = zone
            kept[zone.id] = cache[zone.id]
        end
    end
    cache = kept

    local report = {mode = true, halls = {}, seats = 0, built = 0, coming = 0, tables = 0, lone = 0, mend = 0}
    if #zones == 0 then
        cursor = nil
        return report
    end

    table.sort(zones, function(a, b) return a.id < b.id end)
    local first = 1
    if cursor then
        for i, zone in ipairs(zones) do
            if zone.id > cursor then
                first = i
                break
            end
        end
    end

    local off = GAME.off()
    for i = first, math.min(first + 11, #zones) do
        local zone = zones[i]
        local audit, spots, none = look(zone)
        local hall = {
            id = zone.id, kind = zone.kind, e = zone.z + off,
            tables = audit.tables, seats = audit.seats, built = audit.built,
            lone = #audit.lone, shut = #audit.shut, spare = #audit.spare, mend = #spots, none = #none,
        }
        report.halls[#report.halls + 1] = hall
        cache[zone.id] = hall
        cursor = zone.id
    end

    for _, zone in ipairs(zones) do
        local hall = cache[zone.id]
        if hall then
            report.lone = report.lone + hall.lone
            report.mend = report.mend + hall.mend
            if zone.kind == 'dining' then
                report.tables = report.tables + hall.tables
                report.seats = report.seats + hall.seats
                report.built = report.built + hall.built
                report.dining_mend = (report.dining_mend or 0) + hall.mend
            end
        end
    end
    report.coming = report.seats - report.built
    for _, zone in ipairs(zones) do if not cache[zone.id] then report.seats = nil end end      -- (not all looked at yet: no count)
    return report
end

local function reject(message)
    return {ok = false, rejected = true, error = message}
end

local function place(x, y, z, dry)
    local ok, placed = pcall(GAME.place, x, y, z, dry)
    return ok and placed
end

local function seats_mend(a)
    if type(a) ~= 'table' or not integer(a.zone) then
        return reject('zone must be an integer')
    end
    local max = a.max
    if max == nil then max = 2 end
    if not integer(max) or max < 1 or max > 4 then
        return reject('max must be an integer from 1 to 4')
    end

    local ok, alert = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx end)
    if ok and alert ~= nil and alert ~= 0 then return reject('the alarm is up') end

    local dry, placed = a.dry_run == true, {}
    for _, zone in ipairs(GAME.zones() or {}) do
        if fits(zone) and zone.id == a.zone then
            local chair_floor
            if a.dance_floor == true then
                local read, floors, unknown = pcall(function() return reqscript('ai-feat-taverns').dance_floors(zone.z) end)
                if not read then return reject('the tavern floor could not be read') end
                local W = reqscript('ai-working-halls')
                chair_floor = function(x, y)
                    for _, floor in ipairs(floors) do if W.in_dance(floor, x, y, zone.z) then return false end end
                    for _, area in ipairs(unknown or {}) do if W.in_dance(area, x, y, zone.z) then return false end end
                    return true
                end
            end
            local _, spots = look(zone, max, chair_floor)
            for _, spot in ipairs(spots) do
                local x, y = spot[1], spot[2]
                local ok, tile = pcall(GAME.tile, x, y, zone.z)
                if ok and type(tile) == 'table' and not tile.items and GAME.has(zone, x, y) and place(x, y, zone.z, true)
                    and (dry or place(x, y, zone.z, false)) then
                    placed[#placed + 1] = {x, y}
                end
            end
            break
        end
    end

    if #placed == 0 then
        return reject('no table there wants a chair that can have one')
    end
    return {ok = true, zone = a.zone, placed = #placed, spots = placed, dry_run = dry}
end

local function seats_mode(a)
    if type(a) ~= 'table' or type(a.on) ~= 'boolean' then
        return reject('on must be a boolean')
    end
    local dry = a.dry_run == true
    if not dry then
        GAME.set_mode(a.on)
        if not a.on then forget() end
    end
    return {ok = true, on = a.on, dry_run = dry}
end

FEATURE = {
    name = 'seats',
    actions = {seats_mend = seats_mend, seats_mode = seats_mode},
    dry_ok = {'seats_mend', 'seats_mode'},
    sections = {seats = section},
    on_load = forget,
    on_unload = forget,
}
