--@ module = true
PART_VERSIONS = {['ai-dry-front-claims'] = '0.110.0'}

-- Keep the whole approved plan reserved while work waits and after it stands.
-- Only the work and support deny passage to wagons. Do not clear any of it.
local KEY = 'ai-overseer/dry-front'
local WHY = 'the dry front'
local UNREAD = 'the dry front claim could not be read'

function load()
    local u = reqscript('ai-util')
    local native = dfhack and dfhack.persistent and dfhack.persistent.getSiteData
    local ok, record
    if native and not (u.site_held and u.site_held(KEY)) then
        ok, record = pcall(native, KEY, nil)
    else
        ok, record = pcall(u.site_get, KEY, {})
    end
    if not ok or record ~= nil and type(record) ~= 'table' then return nil, false end
    if record and record.plan ~= nil and type(record.plan) ~= 'table' then return nil, false end
    return record or {}, true
end

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end

local function points()
    local record, read = load()
    if not read then return nil end
    local plan = record.plan
    local cells, all, hard = {}, {}, {}
    if type(plan) ~= 'table' then return cells, all, hard end
    local function add(list, blocks_wagons)
        if type(list) ~= 'table' then return end
        for _, p in ipairs(list) do
            if type(p) == 'table' then
                local x, y, z = math.tointeger(p.x), math.tointeger(p.y), math.tointeger(p.z)
                if x and y and z and x >= 0 and y >= 0 and z >= 0 then
                    local k = key(x, y, z)
                    if not all[k] then
                        all[k] = true
                        cells[#cells + 1] = {x = x, y = y, z = z}
                    end
                    if blocks_wagons then hard[k] = true end
                end
            end
        end
    end
    add(plan.work, true)
    add(plan.support, true)
    add(plan.access)
    add(plan.approach)
    if type(plan.bypasses) == 'table' then
        for _, side in ipairs(plan.bypasses) do add(side) end
    end
    add(plan.footprint)
    return cells, all, hard
end

function boxes()
    local cells = points()
    if not cells then return nil end
    local out = {}
    for _, p in ipairs(cells) do
        out[#out + 1] = {x1 = p.x, x2 = p.x, y1 = p.y, y2 = p.y, z = p.z, kind = 'dry_front', why = WHY}
    end
    return out
end

-- One saved snapshot for a search. Ask again before accepting a paused search.
function blocker()
    local cells, all, hard = points()
    if not cells then return function() return UNREAD end end
    if not next(all) then return end
    return function(x, y, z, wagon_only)
        local k = key(math.tointeger(x) or x, math.tointeger(y) or y, math.tointeger(z) or z)
        if (wagon_only and hard or all)[k] then return WHY end
    end
end
