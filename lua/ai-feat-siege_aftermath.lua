--@module = true
PART_VERSION = '0.110.0'

CONFIG = {siege_aftermath_report_on = true}

local WALL_LIMIT = 192           -- a guess: limit the number of saved wall tiles read in one look
local BAND, LEVELS = 2, 1        -- a guess: tiles beside a wall, and levels above or below it
local ACCESS = {FLOOR = true, RAMP = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local STAIR = {Cu = 'STAIR_UP', Cd = 'STAIR_DOWN', Cx = 'STAIR_UPDOWN'}

local function key(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

local function siege_status()
    local ended, active = false, false
    for _, invasion in ipairs(df.global.plotinfo.invasions.list) do
        local siege, on = invasion.flags.siege, invasion.flags.active
        if type(siege) ~= 'boolean' or type(on) ~= 'boolean' then return 'unavailable' end
        if siege then
            active, ended = active or on, ended or not on
        end
    end
    if active then return 'siege_active' end
    return ended and 'ended' or 'no_ended_siege'
end

local function earlier(a, b)
    if a.x ~= b.x then return a.x < b.x end
    if a.y ~= b.y then return a.y < b.y end
    return a.z < b.z
end

local function walls()
    local rows, seen, count = {}, {}, 0
    local function add(x, y, z)
        count = count + 1
        if count > WALL_LIMIT then return false end
        x, y, z = math.tointeger(x), math.tointeger(y), math.tointeger(z)
        if x and y and z then
            local id = key(x, y, z)
            if not seen[id] then
                seen[id] = true
                rows[#rows + 1] = {x = x, y = y, z = z}
            end
        end
        return true
    end
    for _, group in pairs(reqscript('ai-gates').wing_records()) do
        for _, pos in ipairs(group) do
            if not add(pos:match('^(-?%d+),(-?%d+),(-?%d+)$')) then return nil end
        end
    end
    for _, lane in pairs(reqscript('ai-feat-siege').records()) do
        for _, pos in ipairs(lane.walls or {}) do
            if not add(pos[1], pos[2], pos[3]) then return nil end
        end
    end
    return rows
end

local function known_works(U)
    local owned = {}
    local function add(where, shape) owned[where .. ':' .. shape] = true end
    local stairs = U.site_get('ai-overseer/stair-cut', {})
    for where, kind in pairs(stairs.ours or {}) do
        if kind == 'stair' then add(where, 'STAIR_DOWN') end
        if kind == 'floor' or kind == 'done' then add(where, 'FLOOR') end
    end
    local projects = reqscript('ai-builder').projects_read_only()
    for _, p in ipairs(projects.list) do
        if p.phase ~= 'cancelled' and math.tointeger(p.z) then
            for _, where in ipairs(p.soil_floors or {}) do
                add(where .. ',' .. p.z, 'FLOOR')
            end
            local anchor = p.anchor or {}
            for _, c in ipairs(p.shaft_stairs or {}) do
                local shape = c.mode == 'build' and STAIR[c.key]
                local x, y, z = math.tointeger(c.x or anchor.x), math.tointeger(c.y or anchor.y), math.tointeger(c.z)
                if shape and x and y and z then add(key(x, y, z), shape) end
            end
        end
    end
    return owned
end

local function construction(x, y, z, allowed)
    local tt = dfhack.maps.getTileType(x, y, z)
    local attrs = tt and df.tiletype.attrs[tt]
    if not attrs or df.tiletype_material[attrs.material] ~= 'CONSTRUCTION' then return nil end
    local shape = df.tiletype_shape[attrs.shape]
    if not allowed[shape] then return nil end
    local flags = dfhack.maps.getTileFlags(x, y, z)
    if not flags or flags.outside ~= true or flags.subterranean ~= false or flags.hidden ~= false then return nil end
    local pos = xyz2pos(x, y, z)
    local built = dfhack.constructions.findAtTile(pos)
    if not built or built.flags.top_of_wall ~= false then return nil end
    local b = dfhack.buildings.findAtTile(pos)
    if b and b:getType() == df.building_type.Construction and b:getBuildStage() < b:getMaxBuildStage() then return nil end
    return shape
end

local WALL = {WALL = true}
local function scan(U)
    local roots = walls()
    if not roots then return {status = 'unavailable', why = 'wall limit'} end
    local seen, candidates, count = {}, {}, 0
    if #roots == 0 then return {status = 'clear', walls = 0, candidates = candidates} end
    local w, h, d = dfhack.maps.getTileSize()
    local owned = known_works(U)
    for _, p in ipairs(roots) do
        if p.x >= 0 and p.x < w and p.y >= 0 and p.y < h and p.z >= 0 and p.z < d
                and construction(p.x, p.y, p.z, WALL) then
            count = count + 1
            for x = math.max(0, p.x - BAND), math.min(w - 1, p.x + BAND) do
                for y = math.max(0, p.y - BAND), math.min(h - 1, p.y + BAND) do
                    for z = math.max(0, p.z - LEVELS), math.min(d - 1, p.z + LEVELS) do
                        local id = key(x, y, z)
                        if not seen[id] then
                            seen[id] = true
                            local shape = construction(x, y, z, ACCESS)
                            if shape and not owned[id .. ':' .. shape] then
                                candidates[#candidates + 1] = {x = x, y = y, z = z, shape = shape, attribution = 'ownership unverified'}
                            end
                        end
                    end
                end
            end
        end
    end
    table.sort(candidates, earlier)
    return {status = 'clear', walls = count, candidates = candidates}
end

function report()
    if not CONFIG.siege_aftermath_report_on then return nil end
    local ok, status = pcall(siege_status)
    if not ok or status == 'unavailable' then return {status = 'unavailable', why = 'siege state'} end
    if status ~= 'ended' then return {status = status} end
    local readable, U, spots, unread = pcall(function()
        local util = reqscript('ai-util')
        return util, util.danger_spots_read()
    end)
    if not readable or type(spots) ~= 'table' or unread ~= 0 then return {status = 'unavailable', why = 'exterior danger'} end
    if next(spots) then return {status = 'danger_present'} end
    local mapped, out = pcall(scan, U)
    return mapped and out or {status = 'unavailable', why = 'construction band'}
end

FEATURE = {name = 'siege_aftermath', sections = {siege_aftermath = report}}
