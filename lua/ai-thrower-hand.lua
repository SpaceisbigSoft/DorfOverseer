--@module = true
-- The alarm leaves out the engine's job tile. Lend it and its operator's floor
-- to the shelter while the fire watch owns the engine.
local U = reqscript('ai-util')

KEY = 'ai-overseer/thrower-hand'
OFF_KEY = 'ai-overseer/thrower-hand-off'       -- {off = true}
NEAR, LEVELS = 16, 3

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end

GAME = {}

function GAME.enabled() return U.site_get(OFF_KEY, {}).off ~= true end
function GAME.load() return U.site_get(KEY, {}) end
function GAME.save(d) return U.site_put(KEY, d) end
function GAME.burrow(id) return df.burrow.find(id) end

function GAME.shelter()
    local alerts = df.global.plotinfo.alerts
    local idx = alerts.civ_alert_idx
    if idx == 0 then return end
    local S = reqscript('ai-society')
    local b = S.find_burrow(S.SHELTER_NAME)
    if b then
        for _, id in ipairs(alerts.list[idx].burrows) do
            if id == b.id then return b end
        end
    end
end

function GAME.assigned(b, t)
    local p = xyz2pos(t.x, t.y, t.z)
    return dfhack.maps.isValidTilePos(p) and dfhack.burrows.isAssignedTile(b, p)
end

function GAME.set(b, t, want)
    dfhack.burrows.setAssignedTile(b, xyz2pos(t.x, t.y, t.z), want)
    return GAME.assigned(b, t) == want
end

function GAME.home()
    local G = reqscript('ai-gates')
    local home = G.GATES.scanned and G.GATES.inside and G.fort_interior()
    return home and {gates = G, group = home.group} or nil
end

function GAME.tile_group(home, t)
    local G = home.gates
    local p = xyz2pos(t.x, t.y, t.z)
    if not dfhack.maps.isValidTilePos(p) then return end
    local k = G.key(t.x, t.y, t.z)
    if not G.GATES.inside[k] then return end
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.porch and e.porch[k] then return end
    end
    if G.before_shut and G.before_shut(t) then return end
    local f = dfhack.maps.getTileFlags(t.x, t.y, t.z)
    if f and f.outside == false and f.hidden == false then
        return dfhack.maps.getWalkableGroup(p)
    end
end

function GAME.positions()
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local p = u.pos
        out[#out + 1] = {x = p.x, y = p.y, z = p.z}
    end
    return out
end

function GAME.geometry(b)
    local o, v = df.siegeengine_orientation, b.facing
    local dx = v == o.East and 1 or v == o.West and -1 or 0
    local dy = v == o.South and 1 or v == o.North and -1 or 0
    if dx == 0 and dy == 0 then return end
    return {x = b.centerx, y = b.centery, z = b.z, dx = dx, dy = dy,
            x1 = b.x1, x2 = b.x2, y1 = b.y1, y2 = b.y2}
end

function GAME.worker(b)
    for _, j in ipairs(b.jobs) do
        local name = tostring(df.job_type[j.job_type])
        if name:find('^Fire') or name:find('^Operate') then
            local u = dfhack.job.getWorker(j)
            if u and u.job.current_job and u.job.current_job.id == j.id then
                local p = u.pos
                return {id = u.id, job = name, x = p.x, y = p.y, z = p.z}
            end
        end
    end
end

local function key(t) return t.x .. ',' .. t.y .. ',' .. t.z end

local function tiles(e)
    local out = {}
    for x = e.x1 - 1, e.x2 + 1 do
        for y = e.y1 - 1, e.y2 + 1 do
            local front = e.dx == 1 and x > e.x2 or e.dx == -1 and x < e.x1
                       or e.dy == 1 and y > e.y2 or e.dy == -1 and y < e.y1
            if not front then
                out[#out + 1] = {x = x, y = y, z = e.z,
                    foot = x >= e.x1 and x <= e.x2 and y >= e.y1 and y <= e.y2}
            end
        end
    end
    return out
end

function operator(b)
    local e, w = try(GAME.geometry, b), try(GAME.worker, b)
    if not e or not w then return end
    -- There is no route length in the job read. Count the fewest possible steps.
    local steps = math.huge
    for _, t in ipairs(tiles(e)) do
        steps = math.min(steps, math.max(math.abs(t.x - w.x), math.abs(t.y - w.y), math.abs(t.z - w.z)))
    end
    return {id = w.id, job = w.job, steps = steps, at = steps == 0}
end

local function shelter_tile(b, home, own, p)
    return not own[key(p)] and try(GAME.assigned, b, p) == true
        and try(GAME.tile_group, home, p) == home.group
end

local function near_shelter(b, home, own, e)
    -- The shelter can be empty on this level even when its floor is in reach.
    for dz = -LEVELS, LEVELS do
        for dx = -NEAR, NEAR do
            for dy = -NEAR, NEAR do
                if shelter_tile(b, home, own, {x = e.x + dx, y = e.y + dy, z = e.z + dz}) then return true end
            end
        end
    end
    return false
end

local function room(home, e)
    local out, access = {}, false
    for _, t in ipairs(tiles(e)) do
        local g = try(GAME.tile_group, home, t)
        if g == home.group then access = true end
        -- The frame can have no walk group. Its job still uses that tile.
        if g == home.group or g == 0 and t.foot then
            out[key(t)] = {x = t.x, y = t.y, z = t.z}
        end
    end
    return access and out or nil
end

local function wanted(b, shooting, own)
    local out, home = {}, try(GAME.home)
    if not home or type(home.group) ~= 'number' or home.group <= 0 then
        return out, 'the fort walk group could not be read'
    end
    local from_shelter = false
    for _, p in ipairs(try(GAME.positions) or {}) do
        if shelter_tile(b, home, own, p) then from_shelter = true break end
    end
    for _, engine in pairs(shooting) do
        local e = try(GAME.geometry, engine)
        local patch = e and room(home, e)
        if patch then
            from_shelter = from_shelter or near_shelter(b, home, own, e)
            if from_shelter then for k, p in pairs(patch) do out[k] = p end end
        end
    end
    return out, next(out) == nil and 'no way from the shelter to a firing engine was found' or nil
end

local function record(id, tiles)
    return {burrow = next(tiles) and id or nil, tiles = tiles}
end

local function trim(d, b, want)
    local same = b and b.id == d.burrow
    local old = same and b or d.burrow and GAME.burrow(d.burrow)
    local left, changed, stuck = {}, false, false
    for k, p in pairs(d.tiles or {}) do
        if same and want[k] then
            left[k] = p
        elseif old and try(GAME.set, old, p, false) ~= true then
            left[k], stuck = p, true
        else
            changed = true
        end
    end
    if changed and GAME.save(record(d.burrow, left)) ~= true then
        return nil, 'the returned shelter tiles could not be saved'
    end
    if stuck then return nil, 'a shelter tile could not be returned' end
    return left
end

local function draw(b, own, want)
    local changed = false
    for k, p in pairs(want) do
        if not own[k] and try(GAME.assigned, b, p) == false then
            own[k], changed = p, true
        end
    end
    -- A save with extra tiles must already say which ones to take back.
    if changed and GAME.save(record(b.id, own)) ~= true then
        return false, 'the operator shelter tiles could not be saved'
    end
    local complete = true
    for _, p in pairs(own) do
        if try(GAME.assigned, b, p) ~= true and try(GAME.set, b, p, true) ~= true then
            complete = false
        end
    end
    return complete, not complete and 'an operator shelter tile could not be drawn' or nil
end

local function sync_tiles(shooting)
    local d = GAME.load()
    if type(d) ~= 'table' then return false, 'the saved operator shelter could not be read' end
    local b, why
    if next(shooting) then
        if try(GAME.enabled) == true then b = try(GAME.shelter)
        else why = 'the operator shelter switch is off or unread' end
    end
    local want = {}
    if b then want, why = wanted(b, shooting, d.burrow == b.id and d.tiles or {}) end
    local own, error = trim(d, b, want)
    if not own then return false, error end
    if not b then return true, why end
    local ok, no = draw(b, own, want)
    return ok, no or why
end

function sync(shooting)
    local ok, done, why = pcall(sync_tiles, shooting)
    if ok then return done, why end
    return false, 'the operator shelter could not be read or changed'
end
