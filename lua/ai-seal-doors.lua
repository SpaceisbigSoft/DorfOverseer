-- ai-seal-doors (0.109.5): a door of the cavern seal found open is written down, with what can tell who opened it.
--
-- A, 24 Dec 2026: door 1267, a cavern well's gallery door, was found unlocked under the standing seal ten
-- times in two hours, a forgotten beast below. The seal locked it again each time and the journal had only
-- the seal's own answer. No load lay between (the case mended in 0.109.4), and every unlock of the AI's
-- goes through ai-util's lock_door, which refuses one on a sealed door. So who opened it could not be told.
--
-- look()    at the moment it is found open, before it is locked again: the AI's own last write to its lock,
--           DF's marks on it, who stands within NEAR tiles and at what work
-- note()    once the seal has tried to lock it: kept, `shut` as it reads then
-- report()  the threats section's `seal_doors`: the last KEEP, `shut` read afresh for one still under the seal
-- Reads only, and only when a door is found open: nothing is locked, unlocked or watched here.
--@module = true

local U = reqscript('ai-util')

KEEP = 10
NEAR = 3
AGAIN = 1200                 -- the same door within a day: the same row, counted
ROWS = ROWS or {}

if dfhack and dfhack.onStateChange then
    pcall(function()
        dfhack.onStateChange['ai-seal-doors'] = function(sc)
            if sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then ROWS = {} end
        end
    end)
end

local function get(fn, ...)
    local ok, v = pcall(fn, ...)
    if ok then return v end
end

local function near(b)
    local out = {}
    pcall(function()
        for _, u in ipairs(dfhack.units.getUnitsInBox(b.centerx - NEAR, b.centery - NEAR, b.z - 1,
                                                      b.centerx + NEAR, b.centery + NEAR, b.z + 1)) do
            if #out >= 5 then break end
            -- (0.110) DFHack calls a ghost dead, and it was left out: but a ghost walks through a locked door and leaves it open
            local ghost = get(dfhack.units.isGhost, u) == true or nil
            if ghost or not dfhack.units.isDead(u) then
                table.insert(out, {id = u.id, ghost = ghost, own = get(dfhack.units.isCitizen, u, true) and true or nil, name = get(U.name_of, u), x = u.pos.x, y = u.pos.y, z = u.pos.z,
                                   job = get(function() return df.job_type[u.job.current_job.job_type] end)})
            end
        end
    end)
    return out
end

-- b: the building (nil: it is gone). why: the seal's word ('found open', 'lost', 'would not lock').
function look(b, id, why)
    local t = U.abs_tick()
    local r = {id = id, why = why, tick = t, n = 1}
    local last = get(U.door_last, id)
    if last then r.last = {locked = last.locked, why = last.why, ago = t - last.tick} end
    if b then
        r.x, r.y, r.z = get(function() return b.centerx end), get(function() return b.centery end), get(function() return b.z end)
        r.built = get(function() return b:getBuildStage() >= b:getMaxBuildStage() end)
        r.intruder = get(function() return b.door_flags.used_by_intruder end) or nil
        r.invaders = get(function() return b.door_flags.taken_by_invaders end) or nil
        r.near = near(b)
        r.item = get(function()                  -- (0.110) an item in the doorway: DF locks no door on one
            for _, it in ipairs(dfhack.maps.getTileBlock(r.x, r.y, r.z).items) do
                local i = df.item.find(it)
                if i and i.flags.on_ground and i.pos.x == r.x and i.pos.y == r.y and i.pos.z == r.z then
                    return dfhack.items.getDescription(i, 0)
                end
            end
        end)
    end
    return r
end

function note(r, shut)
    r.shut = shut
    for _, o in ipairs(ROWS) do
        if o.id == r.id and o.why == r.why and r.tick >= o.tick and r.tick - o.tick < AGAIN then
            o.n, o.again, o.shut = o.n + 1, r.tick, shut
            if #(o.near or {}) == 0 then o.near = r.near end
            return o
        end
    end
    table.insert(ROWS, r)
    while #ROWS > KEEP do table.remove(ROWS, 1) end
    return r
end

function report()
    for _, r in ipairs(ROWS) do
        if r.why ~= 'lost' then
            local b = df.building.find(r.id)
            -- (no longer the seal's, or gone: nothing to shut. One that never locked is on no record: while it is tried)
            local tried = r.why == 'would not lock' and U.abs_tick() - (r.again or r.tick) < AGAIN
            if b and (tried or U.seal_door_held(b)) then r.shut = b.door_flags.forbidden == true else r.shut = nil end
        end
    end
    return {list = ROWS}
end
