-- ai-lying-clear (0.116): one of ours lying on a gate's drawbridge, out cold, hurt or asleep, while an enemy comes.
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
-- (0.116 r2) The refuge's bridge (ai-defence-works look) and the cavern way's (ai-cavern-way) too: in_way, refuge, cavern.
-- (0.116 r3) The second line's bridge likewise: line. And one who lies BESIDE a bridge steps on none: beside.
-- Nobody is set down where the fort's own can't walk, nor in a cell (free_floor, cells).
-- (0.116 r4) Nor within CLEAR tiles of an enemy; and nobody is moved at all while the bridge could not rise all the same:
-- it moves, somebody else is on it or at it, or one of those lying there has no place to go (held, places).
-- Off: gates_lying_on.
--@ module = true

STILL = 2                -- looks on the same tile before one not out cold counts as lying (100 ticks and more)
REACH, LEVELS = 10, 3    -- how far from him his new place may be
CLEAR = 6                -- tiles from an enemy one is set down at least (a level counts 3): further in rather than beside one
POCKET = 1500            -- tiles before the gate walked at most (ai-gates-scan's own bound): more, and the sides can't be told

STILL_TICKS = 100        -- the inner bridges, looked at every 25 ticks or so: this long on the same tile

LIES = LIES or {}        -- [unit id] = {x, y, z, n = looks, at, woken}
INNER = INNER or {}      -- [bridge id] = {[unit id] = {x, y, z, since, at, woken}}
TOLD = TOLD or {}        -- [unit id] = the tile he was said to lie on with no place to carry him to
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

-- He sleeps, and may be woken: his Sleep job told that it is done
local function wake(u, r, t, b, what)
    local j = sleep_job(u)
    if not j or not out(u) or r.woken then return end
    local bar = try(function() return reqscript('ai-berserk-wake').bar(u) or false end)
    if bar ~= false and bar ~= 'a child' then return end
    r.woken = t
    j.completion_timer = 0
    N.woken = N.woken + 1
    note(('%s sleeps on the %s at %d,%d,%d with a danger coming: woken'):format(name(u), what, b.x1, b.y1, b.z), {unit = u.id})
end

-- One look: who is on the bridges a danger comes near to (dists: [entrance id] = tiles), and those asleep woken.
function look(G, near)
    if not on() then LIES = {} return end
    local t, seen = U.abs_tick(), {}
    for _, e in ipairs(G.GATES.entrances or {}) do
        local close = near(e) <= G.WIDE
        if close or G.GATES.closed and G.GATES.closed[e.id] then      -- (r2: one shut for an army farther off is pulled again too)
            bridges(e, function(_, b)
                for _, u in ipairs(ours_on(G, b)) do
                    local r, p = LIES[u.id], u.pos
                    if not r or r.x ~= p.x or r.y ~= p.y or r.z ~= p.z then r = {x = p.x, y = p.y, z = p.z, n = 0} end
                    if r.at ~= t then r.n, r.at = r.n + 1, t end
                    seen[u.id] = r
                    if close then wake(u, r, t, b, 'drawbridge') end
                end
            end)
        end
    end
    LIES = seen
end

-- Does something else shut this way in behind the bridge? first: the gate is being shut at this very look
-- enemy: one is within IMMINENT of the bridge (nil: not read)
function backed(G, e, outer, first, enemy)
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
    -- (the guard locks it by itself with an enemy within IMMINENT; r4: with one that near only a door seen locked counts)
    return try(function()
        local d = reqscript('ai-builder').deep_depot_data()
        local b = d.joined and d.door and dfhack.buildings.findAtTile(xyz2pos(d.door.x, d.door.y, d.door.z))
        return b and b:getType() == df.building_type.Door and b:getBuildStage() >= b:getMaxBuildStage()
            and (enemy == false or b.door_flags.forbidden == true)
    end) == true
end

-- (r2) The boxes nobody is carried into: the cells of the cursed and the killers, the vaults (one dug and not walled yet has
-- no lock to part it from the fort), the were cells
local function cells()
    local out_ = {}
    local function box(z) if z and z.x1 then table.insert(out_, {x1 = z.x1, x2 = z.x2, y1 = z.y1, y2 = z.y2, z = z.z}) end end
    local T = try(reqscript, 'ai-threats')
    for _, read in ipairs({function() return T.load_state().cells end, function() return reqscript('ai-killers').state().cells end}) do
        for _, c in pairs(try(read) or {}) do try(function() box(T.zone_by_id(c.zone)) end) end
    end
    for _, v in pairs(try(function() return reqscript('ai-feat-weres').load_state().vaults end) or {}) do
        for _, p in ipairs({v, v.door}) do box({x1 = p.x, x2 = p.x, y1 = p.y, y2 = p.y, z = v.z}) end
    end
    for _, c in ipairs(try(function() return reqscript('ai-werecells').cells() end) or {}) do box(c) end
    return out_
end

-- (r4) far(x, y, z): no enemy in sight within CLEAR of the tile. Nil when the dangers can't be read: then nobody is moved
local function clear_of(G)
    local ok, list = pcall(function() return (G.visible_dangers()) end)
    if not ok or type(list) ~= 'table' then return nil end
    return function(x, y, z)
        for _, v in ipairs(list) do
            local p = not v.sealed and v.pos
            if p and math.max(math.abs(p.x - x), math.abs(p.y - y)) + 3 * math.abs(p.z - z) < CLEAR then return false end
        end
        return true
    end
end

-- (r4) Could the bridge not rise though those in `lie` were gone? (it moves; somebody else on it, beside it or on his way)
local function held(G, b, lie)
    local ok, yes = pcall(function()
        return b.gate_flags.raising or b.gate_flags.lowering or (G.bridge_hold(b, true, lie)) end)
    return not ok or yes == true
end

-- (r4) A tile for each of them, or nil and the first person who has none (an animal keeps nobody there). place(u, taken): taken[at's key], given away already
local function places(lie, place)
    local at, taken = {}, {}
    for id, u in pairs(lie) do
        at[id] = try(place, u, taken)
        if at[id] then taken[('%d,%d,%d'):format(at[id].x, at[id].y, at[id].z)] = true
        elseif not animal(u) then return nil, u end
    end
    return at
end

-- (r2) Free floor a dwarf may be set down on: dry, seen, empty, and in walk group `group` (the ground he must get on from)
local function free_floor(at, group, taken)
    if taken and taken[('%d,%d,%d'):format(at.x, at.y, at.z)] then return false end
    return try(function()
        local des, occ = dfhack.maps.getTileFlags(at)
        return des.flow_size == 0 and not des.hidden and not occ.unit and not occ.unit_grounded and occ.building == 0
            and dfhack.maps.getWalkableGroup(at) == group
    end) == true
end

-- The nearest free floor of the fort's side of this entrance, or nil
function place_for(G, e, u, taken)
    local inside, far = G.GATES.inside, clear_of(G)
    -- (r2) a room walled or locked off keeps its place in `inside`: its walk group tells it from the fort's own ground
    local home = try(function() return G.fort_interior().group end)
    if not inside or not far or not home or home == 0 then return nil end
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
    local p, shut, best, best_d = u.pos, cells(), nil, nil
    for z = p.z - LEVELS, p.z + LEVELS do
        for x = p.x - REACH, p.x + REACH do
            for y = p.y - REACH, p.y + REACH do
                local k, d = G.key(x, y, z), math.max(math.abs(x - p.x), math.abs(y - p.y)) + 2 * math.abs(z - p.z)
                if inside[k] and not before[k] and not blocked[k] and (not best_d or d < best_d) then
                    local at, free = xyz2pos(x, y, z), far(x, y, z)
                    for _, b in ipairs(boxes) do
                        if math.abs(b.z - z) <= 1 and x >= b.x1 - 1 and x <= b.x2 + 1 and y >= b.y1 - 1 and y <= b.y2 + 1 then free = false end
                    end
                    for _, c in ipairs(shut) do
                        if c.z == z and x >= c.x1 and x <= c.x2 and y >= c.y1 and y <= c.y2 then free = false end
                    end
                    if free and free_floor(at, home, taken) then best, best_d = at, d end
                end
            end
        end
    end
    return best
end

local function set_down(u, at)
    return at ~= nil and try(function()
        pcall(U.drop_job, u, true)
        if dfhack.units.teleport(u, at) == false then return false end
        pcall(function() reqscript('ai-threats').drop_path(u) end)
        return u.pos.x == at.x and u.pos.y == at.y and u.pos.z == at.z
    end) == true
end
local function told(u, from, text)            -- once for each tile he lies on
    if TOLD[u.id] == from then return end
    TOLD[u.id], N.no_place = from, N.no_place + 1
    note(text:format(name(u), from), {unit = u.id})
end

-- The gate of this entrance is to be shut: whoever lies on a bridge of it that nothing else makes good is moved off.
function clear(G, e, first)
    if not on() then return 0 end
    local n = 0
    bridges(e, function(_, b, outer)
        local list, lie = ours_on(G, b), {}
        if #list == 0 then return end
        local enemy = G.bridge_watch(b).enemy
        if backed(G, e, outer, first, enemy) then return end
        for _, u in ipairs(list) do
            local r = LIES[u.id] or {n = 1}
            local lies = out(u) or r.n >= STILL and (try(function() return u.flags1.on_ground end) == true or animal(u))
            -- (one asleep has a look's time to wake, but not with the enemy at the gate)
            if lies and (enemy == true or not sleep_job(u) or r.n >= STILL) then lie[u.id] = u end
        end
        if not next(lie) or held(G, b, lie) then return end
        local at, stuck = places(lie, function(u, taken) return place_for(G, e, u, taken) end)
        for id, u in pairs(at and lie or {stuck}) do
            local from, to = ('%d,%d,%d'):format(u.pos.x, u.pos.y, u.pos.z), at and at[id]
            if set_down(u, to) then
                n, N.moved, LIES[id] = n + 1, N.moved + 1, nil
                note(('%s lay on the drawbridge at %s with a danger coming, and nothing else shuts that gate: carried in to %d,%d,%d')
                    :format(name(u), from, to.x, to.y, to.z), {unit = id})
            else
                told(u, from, '%s lies on the drawbridge at %s and holds it open: no free floor inside, clear of any enemy, to carry them to')
            end
        end
    end)
    return n
end

-- == (r2) The bridges inside: the refuge's and the cavern way's ==

-- One look at such a bridge with a danger about: a sleeper woken. {[unit id] = u}: those who lie there (out cold and not
-- just asleep, or STILL_TICKS on the same tile). b: DF's building
function in_way(b, what)
    local lie = {}
    if not on() then INNER[b.id] = nil return lie end
    local t, seen, had = U.abs_tick(), {}, INNER[b.id] or {}
    for _, u in ipairs(ours_on(reqscript('ai-gates'), b)) do
        local r, p = had[u.id], u.pos
        if not r or r.x ~= p.x or r.y ~= p.y or r.z ~= p.z or t < r.since or t - r.at > 20 * STILL_TICKS then
            r = {x = p.x, y = p.y, z = p.z, since = t}
        end
        r.at, seen[u.id] = t, r
        wake(u, r, t, b, what)
        local down = out(u) or try(function() return u.flags1.on_ground end) == true or animal(u)
        if out(u) and not sleep_job(u) or down and t - r.since >= STILL_TICKS then lie[u.id] = u end
    end
    INNER[b.id] = next(seen) and seen or nil
    return lie
end

local function carry(b, lie, what, place)
    local n = 0
    local at, stuck = places(lie, place)
    for id, u in pairs(at and lie or {stuck}) do
        local from, to = ('%d,%d,%d'):format(u.pos.x, u.pos.y, u.pos.z), at and at[id]
        if set_down(u, to) then
            n, N.moved = n + 1, N.moved + 1
            if INNER[b.id] then INNER[b.id][id] = nil end
            note(('%s lay on the %s at %s with a danger coming: carried in to %d,%d,%d'):format(name(u), what, from, to.x, to.y, to.z), {unit = id})
        else told(u, from, '%s lies on the ' .. what .. ' at %s and holds it open: no free floor, clear of any enemy, to carry them to') end
    end
    return n
end

local function nearest(p, box, good)
    local best, best_d
    for x = box.x1, box.x2 do
        for y = box.y1, box.y2 do
            local d = math.max(math.abs(x - p.x), math.abs(y - p.y))
            if (not best_d or d < best_d) and good(x, y) then best, best_d = xyz2pos(x, y, box.z), d end
        end
    end
    return best
end

-- The refuge's bridge is to go up, and they alone keep it down (the caller asked): whoever lies on it into the hall behind it (its ground joined to the bridge's now)
function refuge(b, lie, hall)
    local clear_ = clear_of(reqscript('ai-gates'))
    return carry(b, lie, 'refuge\'s bridge', function(u, taken)
        local g = dfhack.maps.getWalkableGroup(u.pos)
        if not clear_ or not g or g == 0 then return nil end
        return nearest(u.pos, hall, function(x, y)
            local far = math.max(b.x1 - x, x - b.x2, b.y1 - y, y - b.y2) >= 2
            return far and clear_(x, y, hall.z) and free_floor(xyz2pos(x, y, hall.z), g, taken)
        end)
    end)
end

-- (r3) The second line's bridge is to go up: whoever lies on it to the nearest floor behind it, on the fort's own ground (home:
-- its walk group), never before the line (front: {['x,y,z'] = true}) nor out of the gates' map of the inside
function line(b, front, home)
    local lie = in_way(b, 'second line\'s bridge')
    local G = reqscript('ai-gates')
    if not next(lie) or held(G, b, lie) then return 0 end
    local shut, far = cells(), clear_of(G)
    local inside = G.GATES and G.GATES.inside
    return carry(b, lie, 'second line\'s bridge', function(u, taken)
        if not far or not inside or not home or home == 0 then return nil end
        local p = u.pos
        return nearest(p, {x1 = p.x - REACH, x2 = p.x + REACH, y1 = p.y - REACH, y2 = p.y + REACH, z = b.z}, function(x, y)
            if math.max(b.x1 - x, x - b.x2, b.y1 - y, y - b.y2) < 2 or not inside[G.key(x, y, b.z)] or front[('%d,%d,%d'):format(x, y, b.z)] then return false end
            for _, c in ipairs(shut) do if c.z == b.z and x >= c.x1 and x <= c.x2 and y >= c.y1 and y <= c.y2 then return false end end
            return far(x, y, b.z) and free_floor(xyz2pos(x, y, b.z), home, taken)
        end)
    end)
end

-- (r3) Does he, beside a bridge, lie there and go nowhere? Out cold or asleep, or down with no way in mind. A raise flings only
-- who is on the bridge's tiles; the rule to wait for those beside it is for one who may step on it (ai-gates-watch bridge_watch).
-- Until 0.116 he kept a gate open till the enemy was within 12 tiles of the bridge, and a pull takes some 100 ticks and more
function beside(u)
    if not on() then return false end
    return out(u) or try(function() return u.flags1.on_ground and #u.path.path.x == 0 end) == true
end

-- The cavern way's bridge is to go up for a danger: whoever lies on it to the floor round the way's hatch, above both its
-- gates. home: the walk group most citizens stand in; own(x, y, z): the way's own tiles
function cavern(b, top, home, own)
    if not on() or not home or home == 0 then return 0 end
    local lie = in_way(b, 'cavern way\'s bridge')
    local G = reqscript('ai-gates')
    if not next(lie) or held(G, b, lie) then return 0 end
    local shut, far = cells(), clear_of(G)
    return carry(b, lie, 'cavern way\'s bridge', function(_, taken)
        if not far then return nil end
        return nearest(top, {x1 = top.x - 4, x2 = top.x + 4, y1 = top.y - 4, y2 = top.y + 4, z = top.z}, function(x, y)
            for _, c in ipairs(shut) do if c.z == top.z and x >= c.x1 and x <= c.x2 and y >= c.y1 and y <= c.y2 then return false end end
            local at = xyz2pos(x, y, top.z)
            return not own(x, y, top.z) and far(x, y, top.z) and free_floor(at, home, taken) and dfhack.maps.getTileFlags(at).outside ~= true
        end)
    end)
end

if dfhack.onStateChange then
    dfhack.onStateChange['ai-lying-clear'] = function(sc) if sc == SC_MAP_UNLOADED then LIES, INNER, TOLD = {}, {}, {} end end
end
