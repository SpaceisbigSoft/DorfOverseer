--@ module = true
-- Site record for an ore wall left standing beside a hall.
VERSION_MARK = '0.110.0'

KEY = 'ai-overseer/ore-monument'
REFUSAL = 'reserved for the ore monument'

local function integer(n)
    if type(n) == 'number' and n >= 0 then return math.tointeger(n) end
end

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end

local function checked(record)
    if type(record) ~= 'table' or type(record.tiles) ~= 'table' then return nil end
    local inorganic, tiles = integer(record.inorganic), record.tiles
    local n = #tiles
    if not inorganic or n < 4 or n > 12 then return nil end
    for i in pairs(tiles) do
        if not integer(i) or i < 1 or i > n then return nil end
    end
    local seen, copy = {}, {inorganic = inorganic, tiles = {}}
    for i = 1, n do
        local p = tiles[i]
        if type(p) ~= 'table' then return nil end
        local x, y, z = integer(p.x), integer(p.y), integer(p.z)
        if not (x and y and z) then return nil end
        local k = key(x, y, z)
        if seen[k] then return nil end
        seen[k], copy.tiles[i] = true, {x = x, y = y, z = z}
    end
    return copy
end

local function same(a, b)
    if not a or a.inorganic ~= b.inorganic or #a.tiles ~= #b.tiles then return false end
    for i, p in ipairs(a.tiles) do
        local q = b.tiles[i]
        if p.x ~= q.x or p.y ~= q.y or p.z ~= q.z then return false end
    end
    return true
end

-- The returned coordinates are detached from the saved record.
function load()
    local ok, record = pcall(function() return dfhack.persistent.getSiteData(KEY, false) end)
    if not ok then return nil, 'the ore monument record could not be read' end
    if record == false then return nil end
    local copy = checked(record)
    if not copy then return nil, 'the ore monument record is invalid' end
    return copy
end

local function wall_at(p, inorganic)
    local maps = dfhack.maps
    local tt = maps.getTileType(p.x, p.y, p.z)
    local attrs = tt and df.tiletype.attrs[tt]
    if not attrs or df.tiletype_shape[attrs.shape] ~= 'WALL' or df.tiletype_material[attrs.material] ~= 'MINERAL' then return false end
    local flags = maps.getTileFlags(p.x, p.y, p.z)
    if not flags or flags.hidden ~= false then return false end
    local block = maps.getTileBlock(p.x, p.y, p.z)
    if not block then return false end
    for _, ev in ipairs(block.block_events) do
        if df.block_square_event_mineralst:is_instance(ev)
                and maps.getTileAssignment(ev.tile_bitmask, p.x & 15, p.y & 15) then
            return ev.inorganic_mat == inorganic
        end
    end
    return false
end

-- The caller must be able to read the live switch, usable stock and critical demand.
-- Only an affirmative result protects the wall. The stock check receives the raw ID.
local function active_checked(record, authorize)
    if type(authorize) ~= 'function' then return false end
    local ok, active = pcall(function()
        if authorize(record.inorganic) ~= true then return false end
        for _, p in ipairs(record.tiles) do
            if not wall_at(p, record.inorganic) then return false end
        end
        return true
    end)
    return ok and active == true
end

function active(record, authorize)
    local copy = checked(record)
    return copy ~= nil and active_checked(copy, authorize)
end

function reserve(record, authorize)
    local copy = checked(record)
    if not copy then return false, 'the ore monument record is invalid' end
    local old, why = load()
    if why then return false, why end
    if old and not same(old, copy) then return false, 'another ore monument is already saved' end
    if not active_checked(copy, authorize) then return false, 'the ore monument is no longer eligible' end
    if old then return true end
    local ok, saved = pcall(function() return dfhack.persistent.saveSiteData(KEY, copy) end)
    if ok and (saved == true or saved == nil and same(load(), copy)) then return true end
    return false, 'the ore monument could not be saved'
end

-- Read the site once per map reader. Check live conditions only at a saved coordinate.
function lookup(authorize)
    local record = load()
    if not record then return function() end end
    local seen = {}
    for _, p in ipairs(record.tiles) do seen[key(p.x, p.y, p.z)] = true end
    return function(x, y, z)
        x, y, z = integer(x), integer(y), integer(z)
        if x and y and z and seen[key(x, y, z)] and active_checked(record, authorize) then return REFUSAL end
    end
end
