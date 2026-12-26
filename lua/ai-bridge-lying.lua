-- ai-bridge-lying (0.116): one of ours lying on a gate's drawbridge, out cold, hurt or asleep, while an enemy comes.
--
-- The gate must not fling him (ai-gates-watch bridge_hold), and he does not get up: it stood open for as long as he
-- lay there. What is done, in this order:
--   asleep, a danger within WIDE of the entrance    woken as ai-berserk-wake wakes a soldier (his Sleep job told that it is
--                                                   done; four of eight were up within 25 ticks). One hurt or ill is let lie
--   another barrier shuts the way behind him        nothing: a gatehouse's hatch behind its bridge, the depot passage's door
--                                                   (ai-feat-depot guard). Neither counts with one about that breaks doors
--   else, once the gate is to be shut               set down on the nearest free floor of the fort's side, two tiles or more
--                                                   from the bridge (DFHack's units.teleport, as the moon cells move their own).
--                                                   A rescuer would need some hundred ticks, the enemy has as few
-- An animal likewise (one that only stands there too); with an enemy within 12 it holds no gate anyhow (0.115).
-- Never a caravan's, one carried or carrying, caged, chained, or still on his way over.
-- Called by the gate watcher's look only (ai-gates-watch-look check), so every CHECK_TICKS while the gates are armed.
-- Off: gates_lying_on.
--@ module = true

STILL = 2                -- looks on the same tile before one not out cold counts as lying (100 ticks and more)
REACH, LEVELS = 10, 3    -- how far from him his new place may be
POCKET = 1500            -- tiles before the gate walked at most (ai-gates-scan's own bound): more, and the sides can't be told

LIES = LIES or {}        -- [unit id] = {x, y, z, n = looks, at, woken}
N = N or {woken = 0, moved = 0, no_place = 0}

local U = reqscript('ai-util')
local function try(f, ...) local ok, v = pcall(f, ...) if ok then return v end end
local function feat() return try(reqscript, 'ai-feat-gates') end
function on() local F = feat() return F ~= nil and F.SWITCH.on ~= false and F.SWITCH.lying ~= false end
local function note(text, extra) local F = feat() if F and F.note then pcall(F.note, 'bridge_lying', text, extra) end end
local function name(u) return try(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end) or tostring(u.id) end
local function out(u) return (try(function() return u.counters.unconscious end) or 0) > 0 end
local function animal(u) return try(dfhack.units.isAnimal, u) == true end
local function sleep_job(u)
    local j = try(function() return u.job.current_job end)
    return j and j.job_type == df.job_type.Sleep and j or nil
end

-- the fort's own on the bridge's tiles that may be moved at all
local function ours_on(G, b)
    local list, civ = {}, try(function() return df.global.plotinfo.civ_id end)
    for _, u in ipairs(df.global.world.units.active) do
        pcall(function()
            local p, f = u.pos, u.flags1
            if p.z ~= b.z or p.x < b.x1 or p.x > b.x2 or p.y < b.y1 or p.y > b.y2 then return end
            if dfhack.units.isDead(u) or dfhack.units.isDanger(u) or dfhack.units.isInvader(u) or G.trader_unit(u) then return end
            if f.caged or f.chained or f.rider or f.ridden or f.projectile then return end
            if dfhack.units.isCitizen(u, true) or civ and u.civ_id == civ then table.insert(list, u) end
        end)
    end
    return list
end

local function bridges(e, fn)
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local b = g.kind == 'bridge' and g.lever_id and not g.well_shaft and df.building.find(g.id)
            if b and try(function() return b.gate_flags.raised end) == false then fn(g, b, list == e.outer) end
        end
    end
end

-- One look: who is on the bridges a danger comes near to (dists: [entrance id] = tiles), and those asleep woken.
function look(G, near)
    if not on() then LIES = {} return end
    local t, seen = U.abs_tick(), {}
    for _, e in ipairs(G.GATES.entrances or {}) do
        if near(e) <= G.WIDE then
            bridges(e, function(_, b)
                for _, u in ipairs(ours_on(G, b)) do
                    local r, p = LIES[u.id], u.pos
                    if not r or r.x ~= p.x or r.y ~= p.y or r.z ~= p.z then r = {x = p.x, y = p.y, z = p.z, n = 0} end
                    if r.at ~= t then r.n, r.at = r.n + 1, t end
                    seen[u.id] = r
                    local j = sleep_job(u)
                    if j and out(u) and not r.woken then
                        local bar = try(function() return reqscript('ai-berserk-wake').bar(u) or false end)
                        if bar == false or bar == 'a child' then
                            r.woken = t
                            j.completion_timer = 0
                            N.woken = N.woken + 1
                            note(('%s sleeps on the drawbridge at %d,%d,%d with a danger coming: woken'):format(name(u), b.x1, b.y1, b.z), {unit = u.id})
                        end
                    end
                end
            end)
        end
    end
    LIES = seen
end

-- Does something else shut this way in behind the bridge? first: the gate is being shut at this very look
function backed(G, e, outer, first)
    if G.smasher_at(e) then return false end
    if outer then
        local n = 0
        for _, g in ipairs(e.equipment or {}) do
            local b = g.kind ~= 'bridge' and df.building.find(g.id)
            if not b or not first and G.piece_shut(g, b) ~= true then return false end
            n = n + 1
        end
        return n > 0
    end
    if not e.deep_road then return false end
    return try(function()                 -- (the guard locks it by itself with an enemy within IMMINENT)
        local d = reqscript('ai-builder').deep_depot_data()
        local b = d.joined and d.door and dfhack.buildings.findAtTile(xyz2pos(d.door.x, d.door.y, d.door.z))
        return b and b:getType() == df.building_type.Door and b:getBuildStage() >= b:getMaxBuildStage()
    end) == true
end

-- The nearest free floor of the fort's side of this entrance, or nil
function place_for(G, e, u)
    local inside = G.GATES.inside
    if not inside then return nil end
    local blocked, boxes = {}, {}
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local b = df.building.find(g.id)
            if b then
                table.insert(boxes, b)
                for x = b.x1, b.x2 do for y = b.y1, b.y2 do blocked[G.key(x, y, b.z)] = true end end
            end
        end
    end
    -- what of the inside lies before the gate: walked from the entrance's own line, the gate's pieces taken as shut
    local starts = {}
    for _, k in ipairs(e.inside_list or {}) do
        local x, y, z = G.unkey(k)
        table.insert(starts, {x = x, y = y, z = z})
    end
    local most = G.MAX_TILES
    G.cache, G.edge_cache, G.MAX_TILES = {}, {}, POCKET
    local ok, before, n = pcall(G.explore, starts, blocked)
    G.MAX_TILES = most
    if not ok or n >= POCKET then return nil end
    local p, best, best_d = u.pos, nil, nil
    for z = p.z - LEVELS, p.z + LEVELS do
        for x = p.x - REACH, p.x + REACH do
            for y = p.y - REACH, p.y + REACH do
                local k, d = G.key(x, y, z), math.max(math.abs(x - p.x), math.abs(y - p.y)) + 2 * math.abs(z - p.z)
                if inside[k] and not before[k] and not blocked[k] and (not best_d or d < best_d) then
                    local at, free = xyz2pos(x, y, z), true
                    for _, b in ipairs(boxes) do
                        if math.abs(b.z - z) <= 1 and x >= b.x1 - 1 and x <= b.x2 + 1 and y >= b.y1 - 1 and y <= b.y2 + 1 then free = false end
                    end
                    if free and try(function()
                        local des, occ = dfhack.maps.getTileFlags(at)
                        return des.flow_size == 0 and not des.hidden and not occ.unit and not occ.unit_grounded and occ.building == 0
                            and dfhack.maps.getWalkableGroup(at) ~= 0
                    end) then best, best_d = at, d end
                end
            end
        end
    end
    return best
end

-- The gate of this entrance is to be shut: whoever lies on a bridge of it that nothing else makes good is moved off.
function clear(G, e, first)
    if not on() then return 0 end
    local n = 0
    bridges(e, function(_, b, outer)
        local list = ours_on(G, b)
        if #list == 0 or backed(G, e, outer, first) then return end
        local enemy = G.bridge_watch(b).enemy == true
        for _, u in ipairs(list) do
            local r = LIES[u.id] or {n = 1}
            local lies = out(u) or r.n >= STILL and (try(function() return u.flags1.on_ground end) == true or animal(u))
            -- (one asleep has a look's time to wake, but not with the enemy at the gate)
            if lies and (enemy or not sleep_job(u) or r.n >= STILL) then
                local from = ('%d,%d,%d'):format(u.pos.x, u.pos.y, u.pos.z)
                local at = place_for(G, e, u)
                local done = at and try(function()
                    pcall(U.drop_job, u, true)
                    if dfhack.units.teleport(u, at) == false then return false end
                    pcall(function() reqscript('ai-threats').drop_path(u) end)
                    return u.pos.x == at.x and u.pos.y == at.y and u.pos.z == at.z
                end)
                if done then
                    n, N.moved, LIES[u.id] = n + 1, N.moved + 1, nil
                    note(('%s lay on the drawbridge at %s with a danger coming, and nothing else shuts that gate: carried in to %d,%d,%d')
                        :format(name(u), from, at.x, at.y, at.z), {unit = u.id})
                elseif not r.told then
                    r.told, N.no_place = true, N.no_place + 1
                    note(('%s lies on the drawbridge at %s and holds it open: no free floor inside to carry them to'):format(name(u), from), {unit = u.id})
                end
            end
        end
    end)
    return n
end

if dfhack.onStateChange then
    dfhack.onStateChange['ai-bridge-lying'] = function(sc) if sc == SC_MAP_UNLOADED then LIES = {} end end
end
