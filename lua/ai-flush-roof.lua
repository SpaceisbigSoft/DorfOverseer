--@ module = true
PART_VERSION = '0.110.0'

local KEY = 'ai-overseer/flush-roofs'
local DIRS = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}}
local REACH = 3 -- a guess for how far from the gate a cap still belongs to it
local RETRIES = 3 -- a guess for how many Quickfort refusals to give one tile
local REST_DAYS = 28 -- a guess for how long to rest a refused tile
local function B() return reqscript('ai-builder') end
local function U() return reqscript('ai-util') end
local function G() return reqscript('ai-gates') end
local DRY_FRONT = 'the dry front claims part of the flush roof or its bank'
local function dry_front()
    local ok, claims = pcall(reqscript, 'ai-dry-front-claims')
    return ok and claims.blocker() or nil
end
local function on_dry_front(p, reserved)
    if not reserved then return false end
    for z = p.clear_z, p.z do
        if reserved(p.x, p.y, z) then return true end
    end
    local b = p.support
    return reserved(b.x, b.y, p.z) or reserved(b.x, b.y, p.z - 1)
end
local function book()
    local d = U().site_get(KEY, {})
    d.roofs = d.roofs or {}
    d.refused = d.refused or {}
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

local function recess(x, y, z, read)
    local lower = read(x, y, z - 1)
    if lower and lower.shape == 'STAIR_DOWN' then return z - 1, lower end
    if lower and lower.shape == 'RAMP_TOP' then
        local ramp = read(x, y, z - 2)
        if ramp and ramp.shape == 'RAMP' then return z - 2, lower, ramp end
    end
end

-- A one-tile cap beside standing ground. A down stair under it never
-- walks up to the cap. A ramp keeps its top on the level below the cap.
function plan_cap(c, read, claimed, is_exit, pending, support_taken)
    local x, y, z = c.x, c.y, c.z
    local t = read(x, y, z)
    if not (sound(t) and t.shape == 'EMPTY' and t.outside and (pending or not t.building)) then return end
    local clear_z, lower, ramp = recess(x, y, z, read)
    if not (clear_z and sound(lower) and (not ramp or sound(ramp) and not ramp.building)) then return end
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

local function roof_blocker(roofs, bank, except)
    if not next(roofs) then return end
    return function(x, y, z)
        for key, caps in pairs(roofs) do
            if key ~= except then
                for _, p in ipairs(caps) do
                    if x == p.x and y == p.y and z <= p.z and z >= p.clear_z then return 'the flush roof' end
                    if bank and x == p.support.x and y == p.support.y and (z == p.z or z == p.z - 1) then
                        return 'the flush roof bank'
                    end
                end
            end
        end
    end
end

function blocker() return roof_blocker(book().roofs) end

-- For jobs that would change the ground, keep the bank as well as the cap.
function ground_blocker() return roof_blocker(book().roofs, true) end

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

local function find(e, data, prior)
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
    local key = spot(e)
    local caps = data.roofs[key] or {}
    local other_roof = roof_blocker(data.roofs, true, key)
    local reserved = dry_front()
    -- claims that can't be read: no cap placed and none called finished
    local deck_ok, deck = pcall(function() return reqscript('ai-fire-deck').work_blocker() end)
    local works_ok, works = pcall(function() return reqscript('ai-defence-works').boxes() end)
    if not (deck_ok and works_ok and type(works) == 'table') then return end
    local function worked(x, y, z)
        if deck and deck(x, y, z) then return true end
        for _, b in ipairs(works) do
            if z == b.z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 then return true end
        end
    end
    local function claimed(x, y, z)
        return wagon.claimed(x, y, z) or road[gid(x, y, z)] or worked(x, y, z)
            or yard and yard(x, y, z) or other_roof and other_roof(x, y, z)
            or reserved and reserved(x, y, z)
    end
    local function is_exit(x, y, z) return exits[gid(x, y, z)] end
    local function support_taken(x, y, z)
        return worked(x, y, z) or worked(x, y, z - 1) or yard and (yard(x, y, z) or yard(x, y, z - 1))
            or reserved and (reserved(x, y, z) or reserved(x, y, z - 1))
    end
    local function aperture(x, y, z)
        if is_exit(x, y, z) or (e.porch or {})[gid(x, y, z - 1)] or (e.porch or {})[gid(x, y, z - 2)] then return end
        local t = read(x, y, z)
        if not (t and t.shape == 'EMPTY' and t.outside) then return end
        local clear_z = recess(x, y, z, read)
        return clear_z and g.GATES.inside[gid(x, y, clear_z)]
    end
    local function match(c)
        local refusal = data.refused[tostring(gid(c.x, c.y, c.z))]
        if refusal and refusal.until_tick and U().abs_tick() < refusal.until_tick then return end
        local p = plan_cap(c, read, claimed, is_exit, prior, support_taken)
        if p and (prior or not B().tile_taken(c.x, c.y, c.z)) then return p end
    end
    if prior then
        if aperture(prior.x, prior.y, prior.z) then return match(prior) end
        return
    end

    -- Start at the nearest opening. Later passes follow its edge from the
    -- saved caps, so another hole near the gate does not become part of it.
    local queue, seen = {}, {}
    local function add(x, y, z)
        if math.max(math.abs(x - e.x), math.abs(y - e.y)) > REACH then return end
        local k = gid(x, y, z)
        if not seen[k] then
            seen[k] = true
            queue[#queue + 1] = {x = x, y = y, z = z}
        end
    end
    local function seed()
        for z = e.z, e.z + 2 do
            for dist = 0, REACH do
                for x = e.x - dist, e.x + dist do
                    for y = e.y - dist, e.y + dist do
                        if math.max(math.abs(x - e.x), math.abs(y - e.y)) == dist and aperture(x, y, z) then
                            add(x, y, z)
                            return
                        end
                    end
                end
            end
        end
    end
    if #caps == 0 then seed() end
    for _, p in ipairs(caps) do
        for _, d in ipairs(DIRS) do add(p.x + d[1], p.y + d[2], p.z) end
    end
    local uncovered, i = false, 1
    while i <= #queue do
        local c = queue[i]
        i = i + 1
        if aperture(c.x, c.y, c.z) then
            uncovered = true
            local p = match(c)
            if p then return p, uncovered end
            for _, d in ipairs(DIRS) do add(c.x + d[1], c.y + d[2], c.z) end
        end
    end
    return nil, uncovered
end

local function roof_built(p)
    local t = read(p.x, p.y, p.z)
    return t and t.shape == 'FLOOR' and t.material == 'CONSTRUCTION'
end

local function pending(caps)
    for i, p in ipairs(caps) do
        if not roof_built(p) then return p, i end
    end
end

local function building_kind(p, t)
    if not (t and t.building) then return end
    local ok, kind = pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        if not b then return end
        if b:getType() == df.building_type.Construction and b.type == df.construction_type.Floor then return 'roof' end
        return 'other'
    end)
    if ok then return kind end
end

local NO_CAP = 'no supported ground-level cap off the old gated route and wagon road'
local LOST_BANK = 'the roof lost its original support'

local function known_shape(t) return t and not t.hidden and t.shape end

-- A dry refusal can mean the map or a route is unread. Release for a
-- change to the actual ground only when the tile can be read.
local function check_prior(e, data, prior)
    if on_dry_front(prior, dry_front()) then return nil, DRY_FRONT end
    local t = read(prior.x, prior.y, prior.z)
    local kind = building_kind(prior, t)
    if kind == 'roof' then return nil, 'waiting' end
    if kind == 'other' then return nil, 'a different building stands where the roof goes', true end
    if not known_shape(t) or t.building then return nil, NO_CAP end
    if t.shape ~= 'EMPTY' then return nil, 'the flush roof tile has changed', true end
    local sx, sy, z = prior.support.x, prior.support.y, prior.z
    local floor = known_shape(read(sx, sy, z))
    local wall = known_shape(read(sx, sy, z - 1))
    if floor and floor ~= 'FLOOR' or wall and wall ~= 'WALL' then return nil, LOST_BANK, true end
    if building_kind({x = sx, y = sy, z = z}, read(sx, sy, z)) then return nil, LOST_BANK, true end
    local p = find(e, data, prior)
    if p and (p.support.x ~= sx or p.support.y ~= sy) then return nil, LOST_BANK end
    return p, NO_CAP
end

local function tile_key(p) return tostring(gid(p.x, p.y, p.z)) end

local function refused(d, p)
    local key = tile_key(p)
    local old = d.refused[key]
    local n = old and not old.until_tick and old.n + 1 or 1
    local gave_up = n >= RETRIES
    d.refused[key] = {n = n, until_tick = gave_up and U().abs_tick() + REST_DAYS * U().TICKS_PER_DAY or nil}
    return gave_up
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
    local prior, index = pending(caps)
    local function release()
        table.remove(caps, index)
        if #caps == 0 then d.roofs[key] = nil end
    end
    local p, error_msg, drop
    if prior then
        p, error_msg, drop = check_prior(e, d, prior)
        if error_msg == 'waiting' then return {ok = true, waiting = true, stage = 'roof', dry_run = a.dry_run or nil} end
    else
        local uncovered
        p, uncovered = find(e, d)
        if not p and #caps > 0 and uncovered == false then return {ok = true, stage = 'roofed', dry_run = a.dry_run or nil} end
        error_msg = NO_CAP
    end
    if not p then
        if drop and not a.dry_run then
            release()
            d.refused[tile_key(prior)] = nil
            if not U().site_put(KEY, d) then return {ok = false, error = 'could not release the flush roof'} end
        end
        return {ok = false, error = error_msg}
    end
    local function refusal(message)
        if not a.dry_run then
            local gave_up = refused(d, p)
            if gave_up and index then
                local t = read(p.x, p.y, p.z)
                if known_shape(t) == 'EMPTY' and not t.building then release() end
            end
            if not U().site_put(KEY, d) then return {ok = false, error = 'could not save the flush roof refusal'} end
        end
        return {ok = false, error = message}
    end
    local cells = {{x = 0, y = 0, text = 'Cf'}}
    if on_dry_front(p, dry_front()) then return {ok = false, error = DRY_FRONT} end
    local fits = B().qf_try('build', cells, p.z, p.x, p.y, true, 1, false)
    if on_dry_front(p, dry_front()) then return {ok = false, error = DRY_FRONT} end
    if not fits then return refusal('quickfort refused the flush roof') end
    local out = {ok = true, stage = 'roof', x = p.x, y = p.y, z = p.z, dry_run = a.dry_run or nil}
    if a.dry_run then return out end
    if not prior then
        caps[#caps + 1] = p
        index = #caps
        d.roofs[key] = caps
        if not U().site_put(KEY, d) then return {ok = false, error = 'could not reserve the flush roof'} end
    elseif prior.clear_z ~= p.clear_z then           -- the way under it changed: its claim goes along first
        caps[index] = p
        if not U().site_put(KEY, d) then return {ok = false, error = 'could not reserve the flush roof'} end
    end
    if on_dry_front(p, dry_front()) then return {ok = false, error = DRY_FRONT} end
    if not B().qf_try('build', cells, p.z, p.x, p.y, false, 1, false) then
        return refusal('could not mark the flush roof')
    end
    if d.refused[tile_key(p)] then
        d.refused[tile_key(p)] = nil
        U().site_put(KEY, d)
    end
    return out
end

function report()
    local g = G()
    local d, done, ready = book(), {}, {}
    for _, e in ipairs(g.GATES.entrances or {}) do
        if e.kind == 'surface' and e.sealed and not e.deep_road and g.GATES.inside then
            local key = spot(e)
            local caps = d.roofs[key] or {}
            local prior = pending(caps)
            if hatch(e) then done[key] = 'hatch'
            elseif prior then
                local p, _, drop = check_prior(e, d, prior)
                if p or drop then ready[key] = true end
            else
                local p, uncovered = find(e, d)
                if p then ready[key] = true
                elseif #caps > 0 and uncovered == false then done[key] = 'roofed' end
            end
        end
    end
    return {supported = true, done = done, ready = ready}
end
