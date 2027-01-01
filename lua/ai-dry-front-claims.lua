--@ module = true
PART_VERSIONS = {['ai-dry-front-claims'] = '0.110.0'}

-- The last verified footprint belongs to this loaded map.
-- Only work and support deny passage to wagons.
local KEY = 'ai-overseer/dry-front'
local WHY = 'the dry front'
local last

local function integer(n) return type(n) == 'number' and math.tointeger(n) ~= nil end
local function natural(n) return integer(n) and n >= 0 end
local function point(p)
    return type(p) == 'table' and natural(p.x) and natural(p.y) and natural(p.z)
end

local function array(list, valid)
    if type(list) ~= 'table' or #list > 1024 then return false end
    local count = 0
    for i, value in pairs(list) do
        if not natural(i) or i < 1 or i > #list or not valid(value) then return false end
        count = count + 1
    end
    return count == #list
end

local function sides(list)
    return array(list, function(side) return array(side, point) end) and #list == 2
end

local function job(p)
    return point(p) and array(p.stands, point) and #p.stands == 1
end

local function pending(p)
    return type(p) == 'table' and natural(p.item) and natural(p.mat) and integer(p.index) and natural(p.kind)
        and (p.id == nil or natural(p.id))
end

local function key(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

local function footprint(record)
    if type(record) ~= 'table' or (record.enabled ~= nil and type(record.enabled) ~= 'boolean') then return end
    local plan, done, route = record.plan, record.done, record.route
    local found = {cells = {}, all = {}, hard = {}}
    if plan == nil then
        if record.pending == nil and done == nil and route == nil then return found end
        return
    end
    if type(plan) ~= 'table' then return end
    local f = plan.front
    if not (point(f) and integer(f.dx) and integer(f.dy) and math.abs(f.dx) + math.abs(f.dy) == 1
        and f.standing == true and sides(f.arms) and array(plan.pave, job) and #plan.pave > 0
        and array(plan.cut, job) and array(plan.jobs, job)) then return end
    if done ~= nil and (not natural(done) or done > #plan.pave) then return end
    if record.pending ~= nil and (not pending(record.pending) or not plan.pave[(done or 0) + 1]) then return end
    if route ~= nil and not (type(route) == 'table' and point(route.hatch) and natural(route.hatch.id)
        and natural(route.bridge)) then return end
    if not sides(plan.bypasses) then return end
    local function add(list, blocks_wagons)
        if not array(list, point) then return false end
        for _, p in ipairs(list) do
            local k = key(p.x, p.y, p.z)
            if not found.all[k] then
                found.all[k] = true
                found.cells[#found.cells + 1] = {x = p.x, y = p.y, z = p.z}
            end
            if blocks_wagons then found.hard[k] = true end
        end
        return true
    end
    if add(plan.work, true) and add(plan.support, true) and add(plan.access) and add(plan.approach)
        and add(plan.bypasses[1]) and add(plan.bypasses[2]) and add(plan.footprint) then return found end
end

function remember(record)
    local verified = footprint(record)
    if verified then last = verified end
    return verified ~= nil
end

function load()
    local u = reqscript('ai-util')
    local native = dfhack and dfhack.persistent and dfhack.persistent.getSiteData
    local ok, record
    if native and not (u.site_held and u.site_held(KEY)) then
        ok, record = pcall(native, KEY, nil)
    else
        ok, record = pcall(u.site_get, KEY, {})
    end
    if not ok then return nil, false end
    if record == nil then record = {} end
    if not remember(record) then return nil, false end
    return record, true
end

function boxes()
    local _, verified = load()
    local out = {}
    for _, p in ipairs(last and last.cells or {}) do
        out[#out + 1] = {x1 = p.x, x2 = p.x, y1 = p.y, y2 = p.y, z = p.z, kind = 'dry_front', why = WHY}
    end
    return out, verified
end

-- Callers can use known overlaps alongside their own live clearances.
function blocker()
    local _, verified = load()
    if not last or not next(last.all) then return nil, verified end
    local all, hard = last.all, last.hard
    return function(x, y, z, wagon_only)
        local ix, iy, iz = math.tointeger(x), math.tointeger(y), math.tointeger(z)
        if ix and iy and iz and (wagon_only and hard or all)[key(ix, iy, iz)] then return WHY end
    end, verified
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-dry-front-claims'] = function(sc)
        if sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then last = nil end
    end
end
