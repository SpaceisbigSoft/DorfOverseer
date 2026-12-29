-- ai-stair-wall (0.119): an old stair to the surface, held by a hatch alone, shut for good.
--
-- 28 Dec, armies: x133 y127, the founding stair of fort B. No gatehouse fits round its hatch (the wagon road runs beside it),
-- a building destroyer breaks a hatch, and in the seventh battle it did: two breaches, the hole open for 41 days. Two other
-- ways in stood with a drawbridge each. The owner, 28 Dec: "yes walling stairs is fine".
--
-- (cross-check, the same day) Built first with the hatch taken off and the top step channelled away, by a miner and a mason who
-- stand outside: hours or a siege long there was no gate at all. Now from the inside, under the hatch, which is never touched:
--   down    on the first level under the hatch that has the fort beside it, the up/down stair is built over with a constructed
--           DOWN stair (a stair's foot: with a floor). Nothing leads up from it to the step above; it leads down as before. One
--           job, and until its last stroke all is as it was. Refused by the game, a danger, a gate lost: the plan comes off
--   shut    the ways in mapped anew without it, the hatch is shut (its lever, else its lock) and stays so: what flies would still
--           come through an open one
--   up      later, one of the two gates lost: an up/down stair over it, from the inside again, and the hatch opened
-- The wiki (Stairs): a floor constructed on a carved up/down stair destroys the stair; DFHack 53.17-r1's constructBuilding asks no
-- more of the tile than that it is no wall (quickfort does, so it is not used). DF finishes a DOWN stair over an up/down one: seen
-- 28 Dec in three games of fort B, each within some 1,100 ticks. An up/down stair over that one (`up`) no game has shown yet.
-- (evening) Every stage ends by itself: STAGE_MAX, or ENDLESS where a danger or a half-made piece is waited for. Only a halt stops the clock.
-- No building destroyer breaks a finished construction (the wiki, for 52.04); since 53.01 trolls with great picks and battering
-- rams get through one, as they do through the rock beside it.
--
--   check(e)       why not (nil: it may), whether that passes by itself, the plan {x, y, z, fz, form, gates}
--   act(a)         the bridge's stair_wall: {entrance_id, dry_run} | {open = true, x, y, z, why, dry_run}
--   look()         every LOOK ticks while something is under way
--   report()       {op = {x, y, z, stage, why}, walled = {{x, y, z, at, opened}}}      (x, y, z: the step under the hatch)
-- Its site data is {op, walled = {["x,y,z"] = {at, fz, form, hatch, lever, gates, opened, lid, mend}}, tried = {["x,y,z"] = tick},
-- stray = {["x,y,z"] = op}}; none in an old save: nothing under way, nothing walled.
-- (review) What a stage gave up on is seen to every CARE ticks until it is so: lid = 'shut' | 'open' (the hatch still to be), mend (the
-- floor the game made is to be a down stair), stray (a plan that would not come off: built after all, it is booked as closed).
--@ module = true

SITE_KEY = 'ai-overseer/stair-wall'
LOOK = 50
DAY = 1200
STAGE_MAX = 3 * DAY        -- not built by then: given up, all is as it was
TRIED = 28 * DAY           -- ...and not tried again for so long
ENDLESS = 28 * DAY         -- what may outlast STAGE_MAX (a siege before the hatch is opened, a floor to be made a stair) ends then
DEEP = 30                  -- levels under the hatch looked at for one with the fort beside it
SEARCH_MAX = 40000         -- tiles walked in one search; more: not known, so no
CARE = 600
TIMER = TIMER or {}

local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
local UPDOWN, DOWN, UP = 'STAIR_UPDOWN', 'STAIR_DOWN', 'STAIR_UP'
local function U() return reqscript('ai-util') end
local function W() return reqscript('ai-well-safety') end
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
-- a construction of this form (df.construction_type) planned there: true
function GAME.build(p, form)
    local b = require('dfhack.buildings').constructBuilding{type = df.building_type.Construction, subtype = df.construction_type[form],
                                                            pos = xyz2pos(p.x, p.y, p.z)}
    return b ~= nil
end
function GAME.down(b) return pcall(dfhack.buildings.deconstruct, b) end
function GAME.first(jobs) reqscript('ai-feat-donow').want('guard', jobs) end
function GAME.site(b) GAME.gates().clear_site(b) end          -- (what is forbidden there keeps the job suspended)
-- the hatch shut or opened, by its lever where it has one: true once it is so
function GAME.lid(op, shut)
    local G, b = GAME.gates(), op.hatch and df.building.find(op.hatch)
    if not b then return true end
    if op.lever then
        if G.door_shut(b) == shut then return true end
        local t = GAME.tick()
        if op.pulled and t >= op.pulled and t - op.pulled < 200 then return false end      -- (a second pull would undo the first)
        op.pulled = t
        G.pull_instant(op.lever)
        return G.door_shut(b) == shut
    end
    G.lock_gate(b, shut)
    return b.door_flags.forbidden == shut
end
function GAME.after(n, fn) return dfhack.timeout(n, 'ticks', fn) end
function GAME.told(text, p) pcall(function() reqscript('ai-feat-gates').note('stair_wall', text, {spot = spot(p)}) end) end

local function book()
    local d = GAME.book()
    d = type(d) == 'table' and d or {}
    d.walled = type(d.walled) == 'table' and d.walled or {}
    d.tried = type(d.tried) == 'table' and d.tried or {}
    d.stray = type(d.stray) == 'table' and d.stray or {}
    d.op = type(d.op) == 'table' and math.tointeger(d.op.x) and math.tointeger(d.op.y) and math.tointeger(d.op.z)
        and math.tointeger(d.op.fz) and d.op or nil
    return d
end

-- == The walk ==

-- The tiles nearest the goal first. from: a tile; h(x, y, z): tiles to go, 0 there; blocked: keys nobody passes; seen_ok: keys
-- known to be there as good. Ice is no way: it is water in spring. true, the tiles met and the tile it ended on, false (it is not reached), nil: too far to say.
local function walk(G, from, h, blocked, seen_ok)
    local function open(t) return t and t.walk and not t.hidden and t.material ~= 'FROZEN_LIQUID' and not (t.depth and t.depth >= 4) and not G.treetop(t) end
    local k0 = G.key(from.x, from.y, from.z)
    if blocked[k0] or not open(G.T(from.x, from.y, from.z)) then return false, {} end
    local seen, by, low, left, n = {[k0] = true}, {}, h(from.x, from.y, from.z), 1, 0
    by[low] = {k0}
    while left > 0 do
        while not by[low] or #by[low] == 0 do low = low + 1 end
        local k = table.remove(by[low])
        left, n = left - 1, n + 1
        local x, y, z = G.unkey(k)
        if h(x, y, z) == 0 or seen_ok and seen_ok[k] then return true, seen, {x = x, y = y, z = z} end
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
        if u.own and (G.GATES.inside or {})[G.key(u.x, u.y, u.z)] and not (u.x == p.x and u.y == p.y) then
            local g = GAME.group(u)
            if g and g ~= 0 then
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
-- (top: the step under the hatch; p: the lowest tile of the stair that no longer hangs together with what is under it)
local function whole(G, e, p, top, folk)
    G.cache, G.edge_cache = {}, {}
    local home, group = home_tile(G, p, folk)
    if not home then return 'nobody of ours stands inside to walk from', true end
    local step = {[G.key(p.x, p.y, p.z)] = true}
    local good, gates, first, why = {}, {}, nil, nil
    for _, o in ipairs(bridged(G, e)) do
        local blocked = {[G.key(p.x, p.y, p.z)] = true}
        for _, x in ipairs(G.GATES.entrances) do if x.id ~= o.e.id and x.id ~= e.id then bar(G, x, blocked) end end
        local ok, met, at = walk(G, home, to_box(o.box), blocked)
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
    for _, d in ipairs(DIR8) do sides[#sides + 1] = {x = top.x + d[1], y = top.y + d[2], z = top.z} end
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

-- The level to build on: the first under the hatch with anything open beside it. {fz, form}, or nil and why not
local function level_of(G, p)
    local t = G.tile(p.x, p.y, p.z)
    if not t or t.shape ~= DOWN and t.shape ~= UPDOWN then return nil, 'no stair lies under its hatch' end
    for z = p.z - 1, p.z - DEEP, -1 do
        t = G.tile(p.x, p.y, z)
        if not t or t.shape ~= UPDOWN and t.shape ~= UP then return nil, 'its stair does not go on down to where the fort is beside it' end
        if t.material == 'CONSTRUCTION' then return nil, 'its stair is a constructed one' end
        local beside, before = false, false
        for _, d in ipairs(DIR8) do
            local x, y = p.x + d[1], p.y + d[2]
            local n = G.tile(x, y, z)
            if n and n.walk and not n.hidden then
                local k = G.key(x, y, z)
                beside = true
                before = before or not G.GATES.inside[k]
                for _, o in ipairs(G.GATES.entrances or {}) do before = before or o.porch and o.porch[k] and true end
            end
        end
        if before then return nil, 'the level under it opens before a gate, not inside' end
        if beside then return {fz = z, form = t.shape == UPDOWN and 'DownStair' or 'Floor'} end
        if t.shape == UP then break end
    end
    return nil, 'nowhere on its way down is the fort beside it'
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
    local tried = tonumber(d.tried[spot(p)])
    if tried and GAME.tick() >= tried and GAME.tick() - tried < TRIED then return 'nobody built it when it was tried, or the game would not', false end
    local lev, why = level_of(G, p)
    if not lev then return why, false end
    for k in pairs(e.outs or {}) do if k ~= G.key(p.x, p.y, p.z) then return 'it opens on more than the one step', false end end
    if G.GATES.armed or next(G.GATES.closed or {}) then return 'a gate is shut, or watched', true end
    why = unsafe()
    if why then return why, true end
    local folk = GAME.folk()
    for _, u in ipairs(folk) do
        if u.trader then return 'a caravan or an envoy is on the map', true end
        if u.x == p.x and u.y == p.y and u.z <= p.z and u.z >= lev.fz then return u.name .. ' is on the stair', true end
    end
    if GAME.stones() < 1 then return 'a free stone or block is wanted', true end
    local gates, passes
    why, passes, gates = whole(G, e, {x = p.x, y = p.y, z = lev.fz + 1}, p, folk)
    if why then return why, passes end
    return nil, nil, {x = p.x, y = p.y, z = p.z, fz = lev.fz, form = lev.form, gates = gates, hatch = g.id, lever = g.lever_driven and g.drive_ai and g.drive_lever or nil}
end

-- == What is under way ==

local function finish(d, text, p)
    d.op = nil
    GAME.save(d)
    pcall(function() GAME.gates().GATES.rescan = true end)
    GAME.told(text, p)
end

local function wait(d, why) if d.op.why ~= why then d.op.why = why GAME.save(d) end return true end

local function entrance_here(G, p)
    for _, e in ipairs(G.GATES.entrances or {}) do
        for _, g in ipairs(e.equipment or {}) do if g.id == p.hatch then return e end end
    end
end

-- the plan on its tile kept going: a dead one taken off (placed again at the next look), a suspended one let go
local function tend(f, form)
    local b = GAME.on_tile(f)
    if not b then return pcall(GAME.build, f, form) end
    if b.type ~= 'Construction' or b.built then return end
    if #b.b.jobs == 0 then GAME.down(b.b) return end
    for _, j in ipairs(b.b.jobs) do
        if j.flags.suspend then pcall(GAME.site, b.b) j.flags.suspend = false end
    end
    pcall(GAME.first, b.b.jobs)
end

-- given up: the plan off its tile first (a build nobody watches any more would shut the way all the same)
local function give_up(d, f, late, text)
    local b = GAME.on_tile(f)
    if b and b.type == 'Construction' then
        GAME.down(b.b)
        if GAME.on_tile(f) then
            pcall(function() for _, j in ipairs(b.b.jobs) do j.flags.suspend = true end end)       -- (nobody builds it meanwhile)
            local t = GAME.tick()
            d.op.giving = tonumber(d.op.giving) or t
            if t >= d.op.giving and t - d.op.giving <= STAGE_MAX then return wait(d, 'its plan is being taken off') end
            text = text .. '; its plan could not be taken off'
            d.stray[spot(d.op)] = d.op
        end
    end
    if late then d.tried[spot(d.op)] = GAME.tick() end
    finish(d, text, d.op)
    return false
end

local BUILT = {DownStair = DOWN, Floor = 'FLOOR', UpDownStair = UPDOWN, UpStair = UP}
local BACK = {DownStair = 'UpDownStair', Floor = 'UpStair'}

local function in_shaft(p)
    for _, u in ipairs(GAME.folk()) do
        if u.x == p.x and u.y == p.y and u.z > p.fz and u.z <= p.z then return u.name end
    end
end

local function stands_there(tile, form) return tile.material == 'CONSTRUCTION' and tile.shape == BUILT[form] end

-- built: booked as closed. plain: the game made a floor where a down stair was asked for
local function closed(d, p, plain)
    d.stray[spot(p)] = nil
    d.walled[spot(p)] = {at = GAME.tick(), fz = p.fz, form = plain and 'Floor' or p.form, back = plain and 'UpDownStair' or nil, mend = plain or nil,
                         hatch = p.hatch, lever = p.lever, gates = p.gates}
    return d.walled[spot(p)]
end

local function look_at(d)
    local G, p, t = GAME.gates(), d.op, GAME.tick()
    local f = {x = p.x, y = p.y, z = p.fz}
    local tile = G.tile(f.x, f.y, f.z)
    local since = tonumber(p.since) or 0
    local late, ages = t < since or t - since > STAGE_MAX, t < since or t - since > ENDLESS
    local where = ('the old stair at x%d y%d'):format(p.x, p.y)
    if not tile then
        if not ages then return wait(d, 'its tile could not be read') end
        d.stray[spot(p)] = p
        finish(d, where .. ' is let be: its tile could not be read', p)
        return false
    end
    local function stands(form) return stands_there(tile, form) end
    if p.stage == 'down' then
        local plain = p.form == 'DownStair' and stands('Floor')
        if stands(p.form) or plain and ages and not GAME.halted() then      -- (a floor nobody made a stair of: shut all the same, and mended on)
            if plain then p.form = 'Floor' pcall(function() local b = GAME.on_tile(f) if b and b.type == 'Construction' and not b.built then GAME.down(b.b) end end) end
            closed(d, p, plain)
            p.stage, p.since, p.why = 'shut', t, nil
            GAME.save(d)
            G.GATES.rescan = true
            GAME.told(('%s is closed for good, from the inside: nothing leads up to its hatch any more, and the fort goes in and out by its gates with a drawbridge (%s)')
                :format(where, table.concat(p.gates or {}, '; ')), p)
            return true
        end
        if GAME.halted() then return wait(d, 'the AI is halted') end
        local why = unsafe()
        local e = entrance_here(G, p)
        if not why and not late and not (G.GATES.scanned and G.GATES.inside) then return wait(d, 'the ways in are being mapped') end
        if plain then     -- (the game made a floor of it: the way down there is mended, whatever comes)
            tend(f, p.form)
            return wait(d, 'the stair down is put on its floor')
        end
        why = why or not e and 'its hatch is no way in any more' or #bridged(G, e) < 2 and 'one of the two other gates is shut or gone' or nil
        if not why and not late and t - (tonumber(p.walked) or since) >= DAY // 2 then      -- (the whole walk, now and then)
            p.walked = t
            GAME.save(d)                         -- (kept: else walked anew at every look)
            why = whole(G, e, {x = p.x, y = p.y, z = p.fz + 1}, p, GAME.folk())
        end
        if why or late then return give_up(d, f, not why, ('%s stays as it was, under its hatch: %s'):format(where, why or 'nobody built it within three days')) end
        p.giving = nil
        tend(f, p.form)
        return wait(d, nil)
    end
    if p.stage == 'shut' then
        if GAME.halted() then return wait(d, 'the AI is halted') end
        if entrance_here(G, p) and not late then
            G.GATES.rescan = true
            return wait(d, 'the ways in are mapped anew')              -- (its rules would open the hatch again)
        end
        local who = in_shaft(p)
        if who and not late then return wait(d, who .. ' is on what is left of the stair') end
        local ok, shut
        if not who then ok, shut = pcall(GAME.lid, p, true) end
        if not (ok and shut) and not late then d.op.why = nil return wait(d, 'its hatch is to be shut') end
        if not (ok and shut) then
            if d.walled[spot(p)] then d.walled[spot(p)].lid = 'shut' end
            finish(d, ('the hatch over %s could not be shut in three days (%s): it stands open over a stair that leads nowhere, and is tried again'):format(where, who and who .. ' is on it' or 'it does not read shut'), p)
            return false
        end
        d.op = nil
        GAME.save(d)
        return false
    end
    if p.stage == 'up' then
        if stands(p.form) then
            local w = d.walled[spot(p)] or {}
            w.lid = 'open'                       -- (opened: once its hatch is)
            d.walled[spot(p)] = w
            p.stage, p.since, p.why, p.pulled = 'open', t, nil, nil
            GAME.save(d)
            GAME.told(('%s is built up again, its hatch is opened next (%s)'):format(where, tostring(p.reason or 'a gate was lost')), p)
            return true
        end
        if GAME.halted() then return wait(d, 'the AI is halted') end
        local why = unsafe()
        if why or late then return give_up(d, f, false, ('%s stays closed for now: %s'):format(where, why or 'no mason came')) end
        p.giving = nil
        tend(f, p.form)
        return wait(d, nil)
    end
    if p.stage == 'open' then                -- (its hatch, in a quiet hour: from then on the gates' rules work it)
        if GAME.halted() then return wait(d, 'the AI is halted') end
        local why = unsafe()
        if why and not ages then return wait(d, why) end
        local ok, open
        if not why then
            p.calm = tonumber(p.calm) or t                   -- (its days run from the first quiet hour, not through a siege)
            ok, open = pcall(GAME.lid, p, false)
        end
        if not (ok and open) and not why and t >= p.calm and t - p.calm <= STAGE_MAX then d.op.why = nil return wait(d, 'its hatch is to be opened') end
        if not (ok and open) then
            finish(d, ('the hatch over %s could not be opened (%s): it is tried again'):format(where, why or 'it does not read open'), p)
            return false
        end
        local w = d.walled[spot(p)]
        if w then w.opened, w.lid = t, nil end
        G.GATES.rescan = true
    end
    d.op = nil                               -- (or a stage nobody knows)
    GAME.save(d)
    return false
end

-- == What a stage gave up on ==

local function caring(d)
    for _, w in pairs(d.walled) do if (w.lid or w.mend) and not w.opened then return true end end
    return next(d.stray) ~= nil
end

local function care_for(d, k, w, p)
    local G, t = GAME.gates(), GAME.tick()
    local where = ('the old stair at x%d y%d'):format(p.x, p.y)
    local f = {x = p.x, y = p.y, z = w.fz}
    if w.mend then
        local tile = G.tile(f.x, f.y, f.z)
        if tile and stands_there(tile, 'DownStair') then
            w.form, w.back, w.mend = 'DownStair', nil, nil
            G.GATES.rescan = true
            GAME.told(('the way down under %s is mended'):format(where), p)
        elseif tile and stands_there(tile, 'Floor') then tend(f, 'DownStair')
        elseif tile then w.mend = nil end
    end
    if w.lid == 'open' then
        if unsafe() then return end
        local ok, open = pcall(GAME.lid, w, false)
        if ok and open then
            w.opened, w.lid = t, nil
            G.GATES.rescan = true
            GAME.told(('the hatch over %s is open'):format(where), p)
        end
    elseif w.lid == 'shut' and not in_shaft({x = p.x, y = p.y, z = p.z, fz = w.fz})
            and not (entrance_here(G, w) and t >= w.at and t - w.at <= STAGE_MAX) then           -- (not mapped anew yet: its rules would open it)
        local ok, shut = pcall(GAME.lid, w, true)
        if ok and shut then
            w.lid = nil
            GAME.told(('the hatch over %s is shut'):format(where), p)
        end
    end
end

-- a plan that would not come off: gone, or built after all
local function stray(d, k, p)
    local G, f = GAME.gates(), {x = p.x, y = p.y, z = p.fz}
    local tile, b = G.tile(f.x, f.y, f.z), GAME.on_tile(f)
    if not tile then return end
    local plain = p.stage == 'down' and p.form == 'DownStair' and stands_there(tile, 'Floor')
    if stands_there(tile, p.form) or plain then
        d.stray[k] = nil
        if p.stage ~= 'down' then return end                -- (up again under a shut hatch: open_again opens it when it is asked for)
        closed(d, p, plain).lid = 'shut'
        G.GATES.rescan = true
        GAME.told(('the old stair at x%d y%d was built over after all: it is closed for good, its hatch is shut next'):format(p.x, p.y), p)
    elseif b and b.type == 'Construction' and not b.built then GAME.down(b.b)
    else d.stray[k] = nil end
end

local function care(d)
    local t = GAME.tick()
    if not caring(d) or GAME.halted() or TIMER.cared and t >= TIMER.cared and t - TIMER.cared < CARE then return end
    TIMER.cared = t
    local here, keys = d.op and spot(d.op), {}
    for k in pairs(d.stray) do if k ~= here then keys[#keys + 1] = k end end
    for _, k in ipairs(keys) do stray(d, k, d.stray[k]) end
    for k, w in pairs(d.walled) do
        local x, y, z = k:match('^(-?%d+),(-?%d+),(-?%d+)$')
        if x and k ~= here and not w.opened and (w.lid or w.mend) and math.tointeger(w.fz) then
            care_for(d, k, w, {x = math.tointeger(tonumber(x)), y = math.tointeger(tonumber(y)), z = math.tointeger(tonumber(z))})
        end
    end
    GAME.save(d)
end

function look()
    local d = book()
    care(d)
    if not d.op then return false end
    return look_at(d)
end

function watch()
    if TIMER.on then return end
    local d = book()
    if not d.op and not caring(d) then return end
    TIMER.on = GAME.after(d.op and LOOK or CARE, function()
        TIMER.on = nil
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
    if not w or w.opened or not math.tointeger(w.fz) or not BACK[w.form] then return no('no stair the AI closed is there') end
    local t = GAME.gates().tile(p.x, p.y, w.fz)
    local form = w.back or BACK[w.form]
    local up = t and stands_there(t, form)               -- (built up before: its hatch alone is left)
    if t and not up and not stands_there(t, w.form) then             -- (broken through or taken away: closed no more, not asked for again)
        if not a.dry_run then
            w.opened, w.lid, w.mend = GAME.tick(), nil, nil
            GAME.save(d)
            GAME.gates().GATES.rescan = true
        end
        return no('it is not there as it was built')
    end
    if not t then return no('its tile could not be read', true) end
    local why = unsafe()
    if why then return no(why, true) end
    if not up and GAME.stones() < 1 then return no('a free stone or block is wanted', true) end
    if a.dry_run then return {ok = true, dry_run = true, x = p.x, y = p.y, z = p.z} end
    if w.mend then                                       -- (the down stair put on it: no longer wanted)
        local b = GAME.on_tile({x = p.x, y = p.y, z = w.fz})
        if b and b.type == 'Construction' and not b.built then GAME.down(b.b) end
    end
    w.lid, w.pulled, d.stray[spot(p)] = nil, nil, nil
    d.op = {x = p.x, y = p.y, z = p.z, fz = w.fz, form = form, hatch = w.hatch, lever = w.lever, stage = 'up', since = GAME.tick(), reason = tostring(a.why or ''):sub(1, 120)}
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
    if a.dry_run then return {ok = true, dry_run = true, x = plan.x, y = plan.y, z = plan.z, fz = plan.fz, gates = plan.gates} end
    d.op = {x = plan.x, y = plan.y, z = plan.z, fz = plan.fz, form = plan.form, hatch = plan.hatch, lever = plan.lever, stage = 'down',
            since = GAME.tick(), gates = plan.gates}
    if not GAME.save(d) then return no('it could not be kept in the save') end
    pcall(look)
    watch()
    return {ok = true, x = plan.x, y = plan.y, z = plan.z, fz = plan.fz, gates = plan.gates}
end

function report()
    local d, out = book(), {walled = {}}
    if d.op then out.op = {x = d.op.x, y = d.op.y, z = d.op.z, stage = d.op.stage, why = d.op.why, since = d.op.since} end
    for k, w in pairs(d.walled) do
        local x, y, z = k:match('^(-?%d+),(-?%d+),(-?%d+)$')
        if x then table.insert(out.walled, {x = tonumber(x), y = tonumber(y), z = tonumber(z), at = w.at, opened = w.opened, lid = w.lid}) end
    end
    return out
end

if dfhack.onStateChange then
    dfhack.onStateChange['ai-stair-wall'] = function(sc) if sc == SC_MAP_UNLOADED then TIMER = {} end end
end
