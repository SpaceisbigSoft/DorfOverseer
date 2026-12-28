-- ai-stair-wall (0.119): an old stair to the surface, held by a hatch alone, shut for good.
--
-- 28 Dec, armies: x133 y127, the founding stair of fort B. No gatehouse fits round its hatch (the wagon road runs beside it),
-- a building destroyer breaks a hatch, and in the seventh battle it did: two breaches, the hole open for 41 days. Two other
-- ways in stood with a drawbridge each. The owner, 28 Dec: "yes walling stairs is fine".
--
-- DFHack's quickfort (build.lua, dig.lua, read 28 Dec) puts no wall and no floor on a stair, and channels a natural down
-- stair, no up/down one. So, as ai-stair-cut does at a well:
--   lid     the hatch is taken off
--   cut     the top step is channelled away: from then on nobody walks in or out here
--   floor   a floor is constructed over the hole. No beast breaks a construction
--   (back)  a danger, or a check that no longer holds, while the step still stands: the mark comes off, a hatch goes on again
--   stair   later, one of the two gates lost: a down stair constructed on that floor (the gate rules give it its hatch)
-- The step lies under the open sky, so miner and mason stand OUTSIDE beside it. They walk home by the two gates: that way is
-- walked here, from every tile round the step, before anything is touched and again before the step goes.
--
--   check(e)       why not (nil: it may), whether that passes by itself, the plan {x, y, z, gates}
--   act(a)         the bridge's stair_wall: {entrance_id, dry_run} | {open = true, x, y, z, why, dry_run}
--   look()         every LOOK ticks while something is under way
--   report()       {op = {x, y, z, stage, why}, walled = {{x, y, z, at, opened}}}
-- Its site data is {op, walled = {["x,y,z"] = {at, gates, opened}}}; none in an old save: nothing under way, nothing walled.
--@ module = true

SITE_KEY = 'ai-overseer/stair-wall'
LOOK = 50
DAY = 1200
STAGE_MAX = 3 * DAY        -- the hatch not off, or the step not cut by then: given up, the hatch stays or goes on again
CUT_NEAR = 60              -- an enemy this near: a step not yet cut is given up, miner at it or not
SEARCH_MAX = 40000         -- tiles walked in one search; more: not known, so no
TIMER = TIMER or {}

local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
local HOLE = {EMPTY = true, RAMP_TOP = true}
local function U() return reqscript('ai-util') end
local function W() return reqscript('ai-well-safety') end
local function B() return W().builder() end
local function spot(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end

-- == The game (tests put their own in its place) ==
GAME = {}
function GAME.gates() return reqscript('ai-gates') end
function GAME.tick() return U().abs_tick() end
function GAME.book() return U().site_get(SITE_KEY, {}) end
function GAME.save(d) return U().site_put(SITE_KEY, d) ~= false end
function GAME.on_tile(p) return W().building_on(p.x, p.y, p.z) end          -- {id, type, built, b}
function GAME.group(p) return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end
function GAME.dangers()                  -- nil: not read; one shut in the caverns comes up no stair of the surface
    local vis = reqscript('ai-feat-gates').read_dangers()
    local out = vis and {} or nil
    for _, v in ipairs(vis or {}) do if not v.sealed and not v.great_below then out[#out + 1] = v end end
    return out
end
function GAME.alarm() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end
function GAME.halted() local ok, h = pcall(function() return reqscript('ai-status').is_halted() end) return not ok or h ~= false end
function GAME.stones() return reqscript('ai-cavern-feet').free_stones() end
function GAME.miners()
    local n = 0
    for _, m in ipairs(reqscript('ai-labor').miners_now(20)) do if m.pick and not m.squad then n = n + 1 end end
    return n
end
-- everybody alive who is no enemy: {x, y, z, name, own, trader}
function GAME.folk()
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not dfhack.units.isDanger(u) then
            local own = dfhack.units.isCitizen(u, true)
            local trader = u.flags1.merchant or u.flags1.diplomat
            if own or trader or dfhack.units.isVisitor(u) then
                local okn, name = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
                table.insert(out, {x = u.pos.x, y = u.pos.y, z = u.pos.z, name = okn and name or tostring(u.id), own = own, trader = trader})
            end
        end
    end
    return out
end
-- the jobs that dig at a tile, take its building down or build there
function GAME.jobs(p)
    local out = {}
    local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
    for _, j in ipairs(b and b.jobs or {}) do out[#out + 1] = j end
    for _, j in require('utils').listpairs(df.global.world.jobs.list) do
        if (j.job_type == df.job_type.DigChannel or j.job_type == df.job_type.RemoveConstruction)
                and j.pos.x == p.x and j.pos.y == p.y and j.pos.z == p.z then out[#out + 1] = j end
    end
    return out
end
function GAME.worked(j) return dfhack.job.getWorker(j) ~= nil end
function GAME.first(jobs) reqscript('ai-feat-donow').want('guard', jobs) end
function GAME.marked(p) return dfhack.maps.getTileFlags(p.x, p.y, p.z).dig ~= df.tile_dig_designation.No end
function GAME.cut(p, ours)                -- ours: a stair we constructed when we opened it again
    if ours then return dfhack.constructions.designateRemove(xyz2pos(p.x, p.y, p.z)) and true or false end
    return B().stat(B().quickfort_apply('dig', {{x = 0, y = 0, text = 'h1'}}, p.z, p.x, p.y), 'dig_designated') >= 1
end
function GAME.unmark(p)
    dfhack.maps.getTileFlags(p.x, p.y, p.z).dig = df.tile_dig_designation.No
    dfhack.maps.getTileBlock(p.x, p.y, p.z).flags.designated = true
    for _, j in ipairs(GAME.jobs(p)) do dfhack.job.removeJob(j) end
end
function GAME.build(p, text)
    return B().stat(B().quickfort_apply('build', {{x = 0, y = 0, text = text}}, p.z, p.x, p.y), 'build_designated') >= 1
end
-- (DFHack: true = gone at once, false = ordered, a dwarf does it; it throws where nothing stands)
function GAME.down(p) return pcall(function() dfhack.buildings.deconstruct(dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))) end) end
function GAME.keep(p)                     -- the order to take the building down called off
    for _, j in ipairs(GAME.jobs(p)) do if j.job_type == df.job_type.DestroyBuilding then dfhack.job.removeJob(j) end end
end
function GAME.after(n, fn) return dfhack.timeout(n, 'ticks', fn) end
function GAME.told(text, p) pcall(function() reqscript('ai-feat-gates').note('stair_wall', text, {spot = spot(p)}) end) end

local function book()
    local d = GAME.book()
    d = type(d) == 'table' and d or {}
    d.walled = type(d.walled) == 'table' and d.walled or {}
    d.op = type(d.op) == 'table' and math.tointeger(d.op.x) and math.tointeger(d.op.y) and math.tointeger(d.op.z) and d.op or nil
    return d
end

-- == The walk ==

-- The tiles nearest the goal first. from: a tile; h(x, y, z): tiles to go, 0 there; blocked: keys nobody passes; seen_ok: keys
-- known to be there as good. true and the tiles met, false (it is not reached), nil: too far to say.
local function walk(G, from, h, blocked, seen_ok)
    local function open(t) return t and t.walk and not t.hidden and not (t.depth and t.depth >= 4) and not G.treetop(t) end
    local k0 = G.key(from.x, from.y, from.z)
    if blocked[k0] or not open(G.T(from.x, from.y, from.z)) then return false, {} end
    local seen, by, low, left, n = {[k0] = true}, {}, h(from.x, from.y, from.z), 1, 0
    by[low] = {k0}
    while left > 0 do
        while not by[low] or #by[low] == 0 do low = low + 1 end
        local k = table.remove(by[low])
        left, n = left - 1, n + 1
        local x, y, z = G.unkey(k)
        if h(x, y, z) == 0 or seen_ok and seen_ok[k] then return true, seen end
        if n > SEARCH_MAX then return nil, seen end
        G.moves(x, y, z, G.T(x, y, z), function(nx, ny, nz)
            local nk = G.key(nx, ny, nz)
            if seen[nk] or blocked[nk] or not open(G.T(nx, ny, nz)) then return end
            seen[nk] = true
            local d = h(nx, ny, nz)
            by[d] = by[d] or {}
            table.insert(by[d], nk)
            left = left + 1
            if d < low then low = d end
        end)
    end
    return false, seen
end

local function to_box(b)
    return function(x, y, z)
        return math.max(b.x1 - x, x - b.x2, b.y1 - y, y - b.y2, 0) + math.abs(z - b.z)
    end
end
local function to_edge(G)
    local w, h = G.map_size()
    return function(x, y) return math.max(0, math.min(x, y, w - 1 - x, h - 1 - y)) end
end

-- Where the most of ours stand inside: a tile of that walk group (never the stair's own column)
local function home_tile(G, p, folk)
    local n, at, best = {}, {}, nil
    for _, u in ipairs(folk) do
        if u.own and G.GATES.inside[G.key(u.x, u.y, u.z)] and not (u.x == p.x and u.y == p.y) then
            local g = GAME.group(u)
            if g ~= 0 then
                n[g], at[g] = (n[g] or 0) + 1, at[g] or u
                if not best or n[g] > n[best] then best = g end
            end
        end
    end
    return best and at[best], best
end

-- the other ways in with a drawbridge that works: {{e, box}}; `other`: the tiles of every piece of the rest
local function bridged(G, e)
    local out = {}
    for _, o in ipairs(G.GATES.entrances or {}) do
        if o.id ~= e.id and o.kind == 'surface' and o.sealed and not o.split and not (G.GATES.closed or {})[o.id]
                and not (G.GATES.opening or {})[o.id] then
            local box, fine
            for _, list in ipairs({o.equipment or {}, o.outer or {}}) do
                for _, g in ipairs(list) do
                    local b = df.building.find(g.id)
                    if not b or G.piece_shut(g, b) ~= false then box, fine = nil, false break end
                    if g.kind == 'bridge' then
                        local ok, still = pcall(function() local f = b.gate_flags return not f.raised and not f.raising and not f.lowering end)
                        if ok and still and g.lever_id and df.building.find(g.lever_id) and fine ~= false then
                            box = {x1 = b.x1, x2 = b.x2, y1 = b.y1, y2 = b.y2, z = b.z}
                        end
                    end
                end
                if fine == false then break end
            end
            if box and fine ~= false then table.insert(out, {e = o, box = box}) end
        end
    end
    return out
end

-- the tiles that shut a way in when nobody may use it: its pieces, and what lies just outside it
local function bar(G, o, into)
    for k in pairs(o.outs or {}) do into[k] = true end
    for _, list in ipairs({o.equipment or {}, o.outer or {}}) do
        for _, g in ipairs(list) do
            local b = df.building.find(g.id)
            for x = b and b.x1 or 0, b and b.x2 or -1 do for y = b.y1, b.y2 do into[G.key(x, y, b.z)] = true end end
        end
    end
end

-- Without the step p the fort is whole and walks out: through each of two gates alone, from home to the map's edge; and whoever
-- stands on any side of the step walks home. nil, or why not and whether that may pass; the gates' spots
local function whole(G, e, p, folk)
    G.cache, G.edge_cache = {}, {}
    local home, group = home_tile(G, p, folk)
    if not home then return 'nobody of ours stands inside to walk from', true end
    local step = {[G.key(p.x, p.y, p.z)] = true}
    local good, gates, first, why = {}, {}, nil, nil
    for _, o in ipairs(bridged(G, e)) do
        local blocked = {[G.key(p.x, p.y, p.z)] = true}
        for _, x in ipairs(G.GATES.entrances) do if x.id ~= o.e.id and x.id ~= e.id then bar(G, x, blocked) end end
        local at = {x = o.box.x1, y = o.box.y1, z = o.box.z}
        local ok, met = walk(G, home, to_box(o.box), blocked)
        if ok then ok = walk(G, at, to_edge(G), blocked) end
        if ok then
            table.insert(gates, spot(o.e))
            first = first or at
            for k in pairs(met) do good[k] = true end
        else
            why = ('the fort does not walk to the map\'s edge by the gate at x%d y%d alone%s'):format(o.e.x, o.e.y, ok == nil and ' as far as was looked' or '')
        end
    end
    if #gates < 2 then
        return why or ('%d other way(s) in with a working drawbridge, open now: two are wanted'):format(#gates), true
    end
    local box = {x1 = first.x, x2 = first.x, y1 = first.y, y2 = first.y, z = first.z}
    local sides = {{x = p.x, y = p.y, z = p.z - 1}}
    for _, d in ipairs(DIR8) do sides[#sides + 1] = {x = p.x + d[1], y = p.y + d[2], z = p.z} end
    for _, s in ipairs(sides) do
        local t = G.T(s.x, s.y, s.z)
        if t and t.walk and not t.hidden then
            local ok, met = walk(G, s, to_box(box), step, good)
            if not ok then return ('what lies at x%d y%d z%d is reached by this stair alone'):format(s.x, s.y, s.z), false end
            for k in pairs(met) do good[k] = true end
        end
    end
    for _, u in ipairs(folk) do
        local g = u.own and GAME.group(u) or group
        if g ~= group and not G.GATES.inside[G.key(u.x, u.y, u.z)] then return u.name .. ' is outside and cannot walk home now', true end
    end
    return nil, nil, gates
end

-- == May it be? ==

local function unsafe()
    local vis = GAME.dangers()
    if not vis then return 'the dangers could not be read', nil end
    if #vis > 0 then return 'an enemy is on the map', vis end
    if GAME.alarm() then return 'the alarm is up', {} end
    return nil, vis
end

-- where our step is, and whether it is a stair we constructed ourselves
local function step_of(G, p, d)
    local t = G.tile(p.x, p.y, p.z)
    if not t or t.shape ~= 'STAIR_DOWN' then return nil, 'its top step is no plain down stair: neither a wall nor a floor goes there' end
    local ours = t.material == 'CONSTRUCTION'
    if ours and not d.walled[spot(p)] then return nil, 'its top step is a constructed stair, not the AI\'s' end
    return true, nil, ours
end

function check(e, d)
    local G = GAME.gates()
    d = d or book()
    if d.op then return 'another old stair is being shut', true end
    if not G.GATES.scanned or not G.GATES.inside then return 'the ways in are not mapped', true end
    local g = (e.equipment or {})[1]
    if e.kind ~= 'surface' or #(e.equipment or {}) ~= 1 or g.kind ~= 'hatch' or #(e.outer or {}) > 0 or g.well_shaft or g.cavern_way then
        return 'it is no stair held by one hatch alone', false
    end
    if e.gatehouse ~= 'none' then return 'a gatehouse fits there, or stands', false end
    local b = df.building.find(g.id)
    if not b then return 'its hatch is gone', true end
    if not G.piece_is_ai(g.id) then return 'its hatch is not the AI\'s: left as it is', false end
    local p = {x = b.x1, y = b.y1, z = b.z}
    local ok, why = step_of(G, p, d)
    if not ok then return why, false end
    for k in pairs(e.outs or {}) do if k ~= G.key(p.x, p.y, p.z) then return 'it opens on more than the one step', false end end
    if G.GATES.armed or next(G.GATES.closed or {}) then return 'a gate is shut, or watched', true end
    why = unsafe()
    if why then return why, true end
    local folk = GAME.folk()
    for _, u in ipairs(folk) do
        if u.trader then return 'a caravan or an envoy is on the map', true end
        if u.x == p.x and u.y == p.y and (u.z == p.z or u.z == p.z - 1) then return u.name .. ' is on the stair', true end
    end
    if GAME.stones() < 1 then return 'a free stone or block is wanted', true end
    if GAME.miners() < 1 then return 'no miner with a pick is free', true end
    local gates, passes
    why, passes, gates = whole(G, e, p, folk)
    if why then return why, passes end
    return nil, nil, {x = p.x, y = p.y, z = p.z, gates = gates}
end

-- == What is under way ==

local function finish(d, text, p)
    d.op = nil
    GAME.save(d)
    pcall(function() GAME.gates().GATES.rescan = true end)
    GAME.told(text, p)
end

local function first(p) pcall(function() local j = GAME.jobs(p) if #j > 0 then GAME.first(j) end end) end
local function wait(d, why) if d.op.why ~= why then d.op.why = why GAME.save(d) end return true end
local function to(d, stage, t) d.op.stage, d.op.since, d.op.why = stage, t, nil GAME.save(d) end

local function entrance_here(G, p)
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.outs and e.outs[G.key(p.x, p.y, p.z)] or e.x == p.x and e.y == p.y and math.abs(e.z - p.z) <= 1 then return e end
    end
    return {id = -1}
end

-- the mason's plan is held while there is a danger, and let go after
local function hold(p, yes)
    for _, j in ipairs(GAME.jobs(p)) do pcall(function() if j.flags.suspend ~= yes then j.flags.suspend = yes end end) end
end

local function look_at(d)
    local G, p, t = GAME.gates(), d.op, GAME.tick()
    local b, tile = GAME.on_tile(p), G.tile(p.x, p.y, p.z)
    if not tile then return wait(d, 'its tile could not be read') end
    if GAME.halted() then return wait(d, 'the AI is halted') end
    local why, foes = unsafe()
    local late = t < p.since or t - p.since > STAGE_MAX
    if p.stage == 'lid' then
        if b then
            if not why and not late then first(p) return true end
            GAME.keep(p)
            finish(d, ('the old stair at x%d y%d keeps its hatch for now: %s'):format(p.x, p.y, why or 'nobody came to take it off'), p)
            return false
        end
        to(d, 'cut', t)
        late = false
    end
    if p.stage == 'cut' then
        if HOLE[tile.shape] then
            p.bare = t - p.since                    -- (ticks the way stood open with no hatch)
            to(d, 'floor', t)
        elseif tile.shape ~= 'STAIR_DOWN' then
            finish(d, ('the old stair at x%d y%d is no stair any more: left as it is'):format(p.x, p.y), p)
            return false
        else
            local jobs, near = GAME.jobs(p), foes == nil
            for _, f in ipairs(foes or {}) do
                near = near or math.max(math.abs(f.pos.x - p.x), math.abs(f.pos.y - p.y), math.abs(f.pos.z - p.z)) <= CUT_NEAR
            end
            local worked = false
            for _, j in ipairs(jobs) do worked = worked or GAME.worked(j) end
            local stop = why and (near or not worked) and why or late and 'no miner came' or nil
            local marked = #jobs > 0 or GAME.marked(p)
            if not stop and not b and not marked then
                if why then stop = why
                else
                    stop = whole(G, entrance_here(G, p), p, GAME.folk())        -- (looked at again: from here on it shuts)
                    if not stop then
                        local _, _, ours = step_of(G, p, d)
                        local ok, did = pcall(GAME.cut, p, ours)
                        if not (ok and did) then stop = 'the game would not mark the step' end
                    end
                end
            end
            if not stop then first(p) return true end
            pcall(GAME.unmark, p)
            to(d, 'back', t)
            GAME.told(('the old stair at x%d y%d gets its hatch back: %s'):format(p.x, p.y, stop), p)
        end
    end
    if p.stage == 'back' then
        if HOLE[tile.shape] then to(d, 'floor', t)                -- (the miner was quicker)
        elseif b and b.type == 'Hatch' and b.built then
            finish(d, ('the old stair at x%d y%d has its hatch again'):format(p.x, p.y), p)
            return false
        else
            if not b then pcall(GAME.build, p, 'H') end
            first(p)
            return true
        end
    end
    if p.stage == 'floor' then
        if tile.material == 'CONSTRUCTION' and (tile.shape == 'FLOOR' or tile.shape == 'WALL') then
            d.walled[spot(p)] = {at = t, gates = p.gates, bare = p.bare}
            finish(d, ('the old stair at x%d y%d is closed for good: a floor of stone lies over it, and the fort goes in and out by its gates with a drawbridge (%s); it stood without a hatch for %s ticks')
                :format(p.x, p.y, table.concat(p.gates or {}, '; '), tostring(p.bare or '?')), p)
            return false
        end
        if b then
            if why or p.held then hold(p, why ~= nil) p.held = why ~= nil or nil end
        elseif not why and HOLE[tile.shape] then
            if GAME.stones() < 1 then return wait(d, 'a stone or a block is wanted for its floor') end
            local ok, did = pcall(GAME.build, p, 'Cf')
            if not (ok and did) then return wait(d, 'the game would not place its floor: asked again') end
        end
        if not why then first(p) end
        return wait(d, why)
    end
    if p.stage == 'stair' then
        if tile.shape == 'STAIR_DOWN' then
            local w = d.walled[spot(p)] or {}
            w.opened = t
            d.walled[spot(p)] = w
            finish(d, ('the old stair at x%d y%d is open again (%s)'):format(p.x, p.y, tostring(p.reason or 'a gate was lost')), p)
            return false
        end
        if why or late then
            if b then pcall(GAME.down, p) end
            finish(d, ('the old stair at x%d y%d stays closed for now: %s'):format(p.x, p.y, why or 'no mason came'), p)
            return false
        end
        if not b then pcall(GAME.build, p, 'Cd') end
        first(p)
        return true
    end
    return true
end

function look()
    local d = book()
    if not d.op then return false end
    return look_at(d)
end

function watch()
    if TIMER.on or not book().op then return end
    TIMER.on = GAME.after(LOOK, function()
        TIMER.on = nil
        -- (one that fails is looked at again: a step half taken away is never left alone)
        ;(dfhack.ai_watched or pcall)(function() return look() end, 'stair_wall')
        watch()
    end)
end

-- == The bridge ==

local function no(why, waiting) return {ok = false, rejected = true, waiting = waiting or nil, error = why} end

local function open_again(a, d)
    local p = {x = math.tointeger(a.x), y = math.tointeger(a.y), z = math.tointeger(a.z)}
    if not (p.x and p.y and p.z) then return no('stair_wall open needs x, y, z') end
    if d.op then return no('another old stair is being seen to', true) end
    local w = d.walled[spot(p)]
    local t = GAME.gates().tile(p.x, p.y, p.z)
    if not w or w.opened then return no('no stair the AI closed is there') end
    if not t or t.material ~= 'CONSTRUCTION' or t.shape ~= 'FLOOR' then return no('its floor is not there as it was built') end
    local why = unsafe()
    if why then return no(why, true) end
    if GAME.stones() < 1 then return no('a free stone or block is wanted', true) end
    if a.dry_run then return {ok = true, dry_run = true, x = p.x, y = p.y, z = p.z} end
    d.op = {x = p.x, y = p.y, z = p.z, stage = 'stair', since = GAME.tick(), reason = tostring(a.why or ''):sub(1, 120)}
    if not GAME.save(d) then return no('it could not be kept in the save') end
    pcall(look)
    watch()
    return {ok = true, opening = true, x = p.x, y = p.y, z = p.z}
end

function act(a)
    local d = book()
    if a.open == true then return open_again(a, d) end
    local e
    for _, x in ipairs(GAME.gates().GATES.entrances or {}) do if x.id == a.entrance_id then e = x end end
    if not e then return no('no entrance ' .. tostring(a.entrance_id)) end
    if GAME.halted() then return no('the AI is halted', true) end
    local ok, why, passes, plan = pcall(check, e, d)
    if not ok then return no('it could not be looked at: ' .. tostring(why):sub(1, 120), true) end
    if why then return no(why, passes) end
    if a.dry_run then return {ok = true, dry_run = true, x = plan.x, y = plan.y, z = plan.z, gates = plan.gates} end
    -- (in the save before the hatch is touched: a hole nobody knows of would never get its floor)
    d.op = {x = plan.x, y = plan.y, z = plan.z, stage = 'lid', since = GAME.tick(), gates = plan.gates}
    if not GAME.save(d) then return no('it could not be kept in the save') end
    if not GAME.down(plan) then
        d.op = nil
        GAME.save(d)
        return no('the game would not take its hatch off')
    end
    watch()
    return {ok = true, x = plan.x, y = plan.y, z = plan.z, gates = plan.gates}
end

function report()
    local d, out = book(), {walled = {}}
    if d.op then out.op = {x = d.op.x, y = d.op.y, z = d.op.z, stage = d.op.stage, why = d.op.why, since = d.op.since} end
    for k, w in pairs(d.walled) do
        local x, y, z = k:match('^(-?%d+),(-?%d+),(-?%d+)$')
        if x then table.insert(out.walled, {x = tonumber(x), y = tonumber(y), z = tonumber(z), at = w.at, opened = w.opened, bare = w.bare}) end
    end
    return out
end

if dfhack.onStateChange then
    dfhack.onStateChange['ai-stair-wall'] = function(sc) if sc == SC_MAP_UNLOADED then TIMER = {} end end
end
