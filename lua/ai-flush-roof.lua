--@ module = true
PART_VERSION = '0.110.0'

local KEY = 'ai-overseer/flush-roofs'
local DIRS = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}}
local REACH = 3 -- a guess for how far from the gate a cap still belongs to it
local function B() return reqscript('ai-builder') end
local function U() return reqscript('ai-util') end
local function G() return reqscript('ai-gates') end
local function book()
    local d = U().site_get(KEY, {})
    d.roofs = d.roofs or {}
    for key, caps in pairs(d.roofs) do
        if caps.x then d.roofs[key] = {caps} end -- saves with one cap
    end
    return d
end
local function gid(x, y, z) return (z * 4096 + y) * 4096 + x end
local function pos(k) return k % 4096, k // 4096 % 4096, k // (4096 * 4096) end
local function spot(e) return ('%d,%d,%d'):format(e.x, e.y, e.z) end
local function sound(t)
    return t and not (t.liquid or t.aquifer or t.designated or t.feature or t.hidden)
end

-- A one-tile cap beside standing ground. A down stair under it never
-- walks up to the cap. A ramp keeps its top on the level below the cap.
function plan_cap(c, read, claimed, is_exit, pending, support_taken)
    local x, y, z = c.x, c.y, c.z
    local t, lower = read(x, y, z), read(x, y, z - 1)
    if not (sound(t) and t.shape == 'EMPTY' and t.outside and (pending or not t.building) and sound(lower)) then return end
    local clear_z = z - 1
    if lower.shape == 'RAMP_TOP' then
        local ramp = read(x, y, z - 2)
        if not (sound(ramp) and ramp.shape == 'RAMP' and not ramp.building) then return end
        clear_z = z - 2
    elseif lower.shape ~= 'STAIR_DOWN' then return end
    if is_exit(x, y, z) then return end
    for zz = clear_z, z do if claimed(x, y, zz) then return end end
    local saved_support = type(pending) == 'table' and pending.support or nil
    local alternate
    for _, d in ipairs(DIRS) do
        local sx, sy = x + d[1], y + d[2]
        local floor, support = read(sx, sy, z), read(sx, sy, z - 1)
        if (not support_taken or not support_taken(sx, sy, z)) and sound(floor)
            and floor.shape == 'FLOOR' and floor.outside and not floor.building
            and sound(support) and support.shape == 'WALL' then
            local cap = {x = x, y = y, z = z, clear_z = clear_z, support = {x = sx, y = sy}}
            if not saved_support or (sx == saved_support.x and sy == saved_support.y) then return cap end
            alternate = alternate or cap
        end
    end
    return alternate
end

function blocker()
    local roofs = book().roofs
    if not next(roofs) then return end
    return function(x, y, z)
        for _, caps in pairs(roofs) do
            for _, p in ipairs(caps) do
                if x == p.x and y == p.y and z <= p.z and z >= p.clear_z then return 'the flush roof' end
            end
        end
    end
end

function boxes()
    local out = {}
    local function add(x, y, z)
        out[#out + 1] = {x1 = x, x2 = x, y1 = y, y2 = y, z = z, kind = 'flush_roof'}
    end
    for _, caps in pairs(book().roofs) do
        for _, p in ipairs(caps) do
            add(p.x, p.y, p.z)
            add(p.support.x, p.support.y, p.z)
            add(p.support.x, p.support.y, p.z - 1)
        end
    end
    return out
end

local function read(x, y, z) return B().tile_info(x, y, z) end

local function hatch(e)
    local p = G().lid_hatch(e)
    if not p then return end
    local t = read(p.x, p.y, p.z)
    if not (sound(t) and (t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN' or t.shape == 'FLOOR')) then return end
    for _, d in ipairs(DIRS) do
        local n = read(p.x + d[1], p.y + d[2], p.z)
        if sound(n) and n.shape == 'FLOOR' and n.outside then return p end
    end
end

local function find(e, prior)
    local g = G()
    local exits, horizontal = {}, false
    for _, way in ipairs(g.GATES.entrances or {}) do
        for k in pairs(way.outs or {}) do exits[k] = true end
        for _, k in ipairs(way.inside_list or {}) do exits[k] = true end
    end
    for _, k in ipairs(e.inside_list or {}) do
        local x, y, z = pos(k)
        for _, d in ipairs(DIRS) do
            if (e.outs or {})[gid(x + d[1], y + d[2], z)] then horizontal = true; break end
        end
        if horizontal then break end
    end
    if not horizontal then return end
    local wagon = reqscript('ai-wagon-way')
    local yard = reqscript('ai-walled-yards').blocker()
    local road = g.deep_road_keys(true)
    local function claimed(x, y, z)
        return wagon.claimed(x, y, z) or road[gid(x, y, z)] or yard and yard(x, y, z)
    end
    local function is_exit(x, y, z) return exits[gid(x, y, z)] end
    local function support_taken(x, y, z) return yard and (yard(x, y, z) or yard(x, y, z - 1)) end
    local function check(c)
        local k = gid(c.x, c.y, c.z - 1)
        local r = gid(c.x, c.y, c.z - 2)
        if (e.porch or {})[k] or (e.porch or {})[r] then return end
        if not prior and B().tile_taken(c.x, c.y, c.z) then return end
        local p = plan_cap(c, read, claimed, is_exit, prior, support_taken)
        if p and g.GATES.inside[gid(c.x, c.y, p.clear_z)] then return p end
    end
    if prior then return check(prior) end
    for z = e.z, e.z + 2 do
        for dist = 0, REACH do
            for x = e.x - dist, e.x + dist do
                for y = e.y - dist, e.y + dist do
                    if math.max(math.abs(x - e.x), math.abs(y - e.y)) == dist then
                        local p = check({x = x, y = y, z = z})
                        if p then return p end
                    end
                end
            end
        end
    end
end

local function roof_built(p)
    local t = read(p.x, p.y, p.z)
    return t and t.shape == 'FLOOR' and t.material == 'CONSTRUCTION'
end

local function pending(caps)
    for _, p in ipairs(caps or {}) do
        if not roof_built(p) then return p end
    end
end

function step(a)
    local g = G()
    local e = g.entrance(a.entrance_id)
    if not (e and e.kind == 'surface' and e.sealed and not e.deep_road and g.GATES.inside) then
        return {ok = false, error = 'a working surface gate is required'}
    end
    if hatch(e) then return {ok = true, stage = 'hatch', dry_run = a.dry_run or nil} end
    local d, key = book(), spot(e)
    local caps = d.roofs[key] or {}
    local prior = pending(caps)
    local p = find(e, prior)
    if not p and not prior and #caps > 0 then return {ok = true, stage = 'roofed', dry_run = a.dry_run or nil} end
    if not p then return {ok = false, error = 'no supported ground-level cap off the old gated route and wagon road'} end
    if prior and (prior.support.x ~= p.support.x or prior.support.y ~= p.support.y) then
        return {ok = false, error = 'the roof lost its original support'}
    end
    local t = read(p.x, p.y, p.z)
    if t.building then
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        if b and b:getType() == df.building_type.Construction and b.type == df.construction_type.Floor then
            return {ok = true, waiting = true, stage = 'roof', dry_run = a.dry_run or nil}
        end
        return {ok = false, error = 'a different building stands where the roof goes'}
    end
    local cells = {{x = 0, y = 0, text = 'Cf'}}
    if not B().qf_try('build', cells, p.z, p.x, p.y, true, 1, false) then
        return {ok = false, error = 'quickfort refused the flush roof'}
    end
    local out = {ok = true, stage = 'roof', x = p.x, y = p.y, z = p.z, dry_run = a.dry_run or nil}
    if a.dry_run then return out end
    if not prior then
        caps[#caps + 1] = p
        d.roofs[key] = caps
        if not U().site_put(KEY, d) then return {ok = false, error = 'could not reserve the flush roof'} end
    end
    if not B().qf_try('build', cells, p.z, p.x, p.y, false, 1, false) then
        return {ok = false, error = 'could not mark the flush roof'}
    end
    return out
end

function report()
    local d, done = book(), {}
    for _, e in ipairs(G().GATES.entrances or {}) do
        if e.kind == 'surface' and e.sealed and not e.deep_road then
            local key = spot(e)
            local caps = d.roofs[key]
            if hatch(e) then done[key] = 'hatch'
            elseif caps and #caps > 0 and not pending(caps) and not find(e) then done[key] = 'roofed' end
        end
    end
    return {supported = true, done = done}
end
