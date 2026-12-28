--@module = true
-- ai-leash (0.110, split from ai-feat-arrivals): the standing work leash's burrow, who is let out of it,
-- and the full moon's curfew. Both use the "AI near gates" burrow (ai-near-gates). ai-feat-arrivals gives its state
-- and reads (host) and calls sweep, curfew_step and let_go from its look; its actions call leash.
-- (0.110 birds) While agitated wildlife is about (leash `soldiers`): soldiers with no orders are kept in it too,
-- jobs far out are dropped as it is drawn, and a member who can't get home is let out (`stranded`).

local U = reqscript('ai-util')
local utils = require('utils')

HOST = HOST                  -- kept when this file alone is loaded anew
function host(h) HOST = h end

local function state() return HOST.state() end
local function saved() return HOST.saved() end
local function save(d) return HOST.save(d) end
local function is(name, u) return HOST.is(name, u) end
local function short(e) return HOST.short(e) end
local function mod(name) return HOST.mod(name) end
local function outsiders() return HOST.outsiders() end
local function call_in(...) return HOST.call_in(...) end
local function gate_module() return HOST.gate_module() end
local function cavern_levels(S) return HOST.cavern_levels(S) end
local function curfew_phase(p) return HOST.curfew_phase(p) end
local function now_tick() return U.now_tick(nil) end

EXEMPT_CUTTERS, EXEMPT_HAULERS = 4, 4
-- a member of the leash this thirsty or hungry (DF's own marks: 25000 and 50000) and
-- not at it is let out at once; how many in PARCHED_TICKS goes to the brain, which
-- ends a leash that starves people (f_arrivals leash_stop)
LEASH_THIRST, LEASH_HUNGER = 35000, 60000
PARCHED_TICKS = 3 * 1200
LET_BE = 2 * 1200            -- a soldier let out (cut off, or called from the caverns) is not taken in again for this long
STRAND_TICKS = 2 * 1200      -- a member past the burrow this long can't get home (or won't): let out, he finds his own way
OFF_DUTY_MAX = 200
SITE_FROM, SITE_WIDE, SITES_MAX = 12, 15, 4      -- outdoor work this far from a way in; one place; places told
CANCEL_SCAN = 600            -- announcements read back at most for a day's cancelled jobs

function near_state()
    local N = mod('ai-near-gates')
    if not N then return nil end
    local d = U.site_get(N.STATE_KEY, {})
    return N, type(d) == 'table' and d or {}
end

-- --- the leash -------------------------------------------------------------------

local function burrow_of(N)
    local A = mod('ai-society')
    local ok, b = pcall(function() return A.find_burrow(N.BURROW_NAME) end)
    return ok and b or nil
end

local function has_labor(u, name)
    local ok, v = pcall(function() return u.status.labors[df.unit_labor[name]] end)
    return ok and v == true
end

-- Places past the radius the fort has a reason to go to: the trade depot, what
-- is being built or dug, its wells and water zones (nobody goes thirsty for the
-- leash), one of its own wounded lying there, or dead not yet buried. {{x1, y1, x2, y2, z}}
local function lies_wounded(u)
    local ok, yes = pcall(function()
        return u.flags1.on_ground and u.health and u.health.flags.needs_healthcare and not dfhack.units.isDead(u)
    end)
    return ok and yes == true
end

local function reasons(N, gates, radius, reasons_soldiers)
    local out = {}
    local function add(x1, y1, x2, y2, z)
        if #out >= 40 then return end
        local okf, des = pcall(dfhack.maps.getTileFlags, xyz2pos(x1, y1, z))
        if not (okf and des and (des.outside or des.light)) then return end
        local _, near = N.reach({x = x1, y = y1, z = z}, gates, radius)
        if not near then table.insert(out, {x1 - 2, y1 - 2, x2 + 2, y2 + 2, z}) end
    end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if lies_wounded(u) then add(u.pos.x, u.pos.y, u.pos.x, u.pos.y, u.pos.z) end
    end
    for _, b in ipairs(df.global.world.buildings.all) do
        pcall(function()
            local kind = b:getType()
            if kind == df.building_type.TradeDepot or kind == df.building_type.Well
                    or kind == df.building_type.Civzone and b.type == df.civzone_type.WaterSource
                    or b:getBuildStage() < b:getMaxBuildStage() then
                add(b.x1, b.y1, b.x2, b.y2, b.z)
                -- (0.113) and its parts: one let fall on the way out lay past the burrow, and no member could take the job again
                for _, j in ipairs(b:getBuildStage() < b:getMaxBuildStage() and b.jobs or {}) do
                    for _, r in ipairs(j.items) do
                        local x, y, z = dfhack.items.getPosition(r.item)
                        if x then add(x, y, x, y, z) end
                    end
                end
            end
        end)
    end
    for _, b in ipairs(df.global.world.buildings.all) do      -- (0.109.1) a field with a crop set this season
        pcall(function()
            if b:getType() == df.building_type.FarmPlot and b.plant_id[df.global.cur_year_tick // 100800] >= 0 then
                add(b.x1, b.y1, b.x2, b.y2, b.z)
            end
        end)
    end
    for _, b in ipairs(reasons_soldiers and df.global.world.buildings.all or {}) do   -- (0.110) where they train
        pcall(function()
            if b:getType() == df.building_type.Civzone
                    and (b.type == df.civzone_type.Barracks or b.type == df.civzone_type.ArcheryRange) then
                add(b.x1, b.y1, b.x2, b.y2, b.z)
            end
        end)
    end
    pcall(function()
        for _, job in utils.listpairs(df.global.world.jobs.list) do
            if #out >= 40 then break end
            if df.job_type.attrs[job.job_type].type == df.job_type_class.Digging then
                add(job.pos.x, job.pos.y, job.pos.x, job.pos.y, job.pos.z)
            end
        end
    end)
    for _, it in ipairs(df.global.world.items.other.CORPSE) do
        pcall(function()
            local u = it.flags.on_ground and df.unit.find(it.unit_id)
            if u and dfhack.units.isOwnCiv(u) and not dfhack.units.isAnimal(u) then
                add(it.pos.x, it.pos.y, it.pos.x, it.pos.y, it.pos.z)
            end
        end)
    end
    return out
end

-- (keep: {gates, radius}: tiles within it are left as they are; taken out: only the
-- open surface, never a tile of the inside that lies under the box)
local function each_box_tile(b, boxes, on, keep)
    local sx, sy = dfhack.maps.getTileSize()
    local N = keep and mod('ai-near-gates')
    local n = 0
    for _, r in ipairs(boxes or {}) do
        for y = math.max(0, r[2]), math.min(sy - 1, r[4]) do
            for x = math.max(0, r[1]), math.min(sx - 1, r[3]) do
                local near = false
                if N then local _; _, near = N.reach({x = x, y = y, z = r[5]}, keep[1], keep[2]) end
                if not near and not on then
                    local okf, des = pcall(dfhack.maps.getTileFlags, xyz2pos(x, y, r[5]))
                    near = okf and des and not des.outside and not des.light
                end
                if not near and pcall(dfhack.burrows.setAssignedTile, b, xyz2pos(x, y, r[5]), on) then n = n + 1 end
            end
        end
    end
    return n
end

-- (0.118) The trees marked for one of ours who can't climb down, and the stairs built up to him, that lie past the
-- burrow: with no cutter free no member could take the job (a captain ten days up a tree, marked three times).
local function tree_boxes(b)
    local out = {}
    local function add(x, y, z1, z2)
        for z = z1, z2 do
            local ok, has = pcall(dfhack.burrows.isAssignedTile, b, xyz2pos(x, y, z))
            if ok and not has then table.insert(out, {x - 2, y - 2, x + 2, y + 2, z}) end
        end
    end
    pcall(function() for _, r in ipairs((gate_module()).fell_spots()) do add(r.x, r.y, r.z - 1, r.z + 1) end end)
    pcall(function() for _, r in ipairs(reqscript('ai-tree-stair').report().list) do add(r.x, r.y, r.z, r.z + r.up) end end)
    return out
end

local function gate_points()
    local N = mod('ai-near-gates')
    local _, GT = gate_module()
    return N and GT and N.gate_list(GT.entrances) or {}
end

-- ai-near-gates' burrow holds the dug fort and the boxes round the gates: right for
-- an alarm, but as a standing burrow it would stop every dig (a wall to be dug is
-- not in it) and all cavern work. So the leash's and the curfew's hold everything
-- under the ground (by the map's own flags): what is inside, less what is lit (under
-- trees), and the boxes. Only the open surface past the radius is left out.
-- (0.109.1) By the burrow plugin's own functions and the burrow itself: its command
-- takes any text for a NAME (an id as text found nothing: 108 of 108 leashes failed
-- in the night of 24 Dec). In C++, some 0.2 s for a whole map; the shelter's fill, drawn
-- first and then covered by this, took 1-2 s. N.set's drawer: a number, or nil and why.
local function underground(N, b, gates, radius)
    local okp, P = pcall(require, 'plugins.burrow')
    if not okp or type(P) ~= 'table' or not P.burrow_tiles_add then return nil, "DFHack's burrow plugin is not there" end
    local ok, err = pcall(function()
        P.burrow_tiles_add(b, {'INSIDE'})
        P.burrow_tiles_remove(b, {'LIGHT'})
        local sx, sy, sz = dfhack.maps.getTileSize()
        for _, g in ipairs(gates) do
            P.burrow_tiles_box_add(b, {
                x1 = math.max(0, g.x - radius), x2 = math.min(sx - 1, g.x + radius),
                y1 = math.max(0, g.y - radius), y2 = math.min(sy - 1, g.y + radius),
                z1 = math.max(0, g.z - N.NEAR_Z), z2 = math.min(sz - 1, g.z + N.NEAR_Z)})
        end
    end)
    if not ok then return nil, 'the burrow plugin failed: ' .. short(err) end
    -- seen to be so: a tile of rock well under the gate
    local g = gates[1]
    for dz = 10, 40, 5 do
        local pos = xyz2pos(g.x, g.y, g.z - dz)
        local ok, des = pcall(dfhack.maps.getTileFlags, pos)
        if ok and des and not des.outside and not des.light then
            local oka, has = pcall(dfhack.burrows.isAssignedTile, b, pos)
            if oka and has then return #b.block_x * 256 end      -- (its blocks' tiles, at most)
            return nil, 'the rock under the fort did not join the burrow'
        end
    end
    return nil, 'no rock under the gate could be read'
end

local function drawer(N) return function(b, gates, radius) return underground(N, b, gates, radius) end end

-- Free logs a leashed dwarf may use: in the fort, or within radius of a way in.
function logs_near(radius)
    local N = mod('ai-near-gates')
    local gates = gate_points()
    if not N or #gates == 0 then return nil end
    local n = 0
    for _, it in ipairs(df.global.world.items.other.WOOD) do
        pcall(function()
            if not U.item_free(it) then return end
            local x, y, z = dfhack.items.getPosition(it)
            if not x then return end
            local des = dfhack.maps.getTileFlags(xyz2pos(x, y, z))
            local _, near = N.reach({x = x, y = y, z = z}, gates, radius)
            if near or (des and not des.outside and not des.light) then n = n + it:getStackSize() end
        end)
    end
    return n
end

-- Is the leash what the burrow holds now? (the planner's danger leash redraws it;
-- the brain keeps the two radii apart)
function leash_live(d, nd)
    return d.leash.on == true and nd.on == true and nd.radius == d.leash.radius and (d.leash.sig == nil or d.leash.sig == nd.sig)
end

-- Is the burrow this file's: the leash, or a curfew's own? (never the danger's)
local function burrow_ours(d, nd)
    return leash_live(d, nd) or (d.cur ~= nil and d.cur.mode == 'own')
end

-- Who the moon's ring took in though the list has them free (the wood cutters):
-- unit id (text) -> true. Let go as the members are.
local function ring_guests(d, nd)
    return leash_live(d, nd) and d.cur and type(d.cur.temp) == 'table' and d.cur.temp or {}
end

-- A soldier without orders whom the leash holds (soldiers_step).
function soldier_in(d, nd, b, u)
    if not (leash_live(d, nd) and d.leash.soldiers) then return false end
    local ok, yes = pcall(function()
        if u.military.squad_id < 0 then return false end
        for _, id in ipairs(u.burrows) do if id == b.id then return true end end
        return false
    end)
    return ok and yes == true
end

-- These out of the near-gates burrow and its list, if it is this file's. How many.
function free_from_leash(units)
    local N, nd = near_state()
    if not N or type(nd.members) ~= 'table' then return 0 end
    local d = state().cfg
    if not burrow_ours(d, nd) then return 0 end
    local guests, sent = ring_guests(d, nd), false
    local b, n = burrow_of(N), 0
    local S = state()
    for _, u in ipairs(b and units or {}) do
        local id = tostring(u.id)
        -- (0.110) a soldier the leash took in is on no list: known by the burrow; left alone for a while
        local kept = soldier_in(d, nd, b, u)
        if (nd.members[id] or guests[id] or kept) and pcall(dfhack.burrows.setAssignedUnit, b, u, false) then
            if kept then S.let_be = S.let_be or {}; S.let_be[id] = now_tick() end
            if guests[id] then guests[id], sent = nil, true end
            nd.members[id] = nil
            n = n + 1
        end
    end
    if n > 0 then U.site_put(N.STATE_KEY, nd) end
    if sent then save(d) end
    return n
end

-- Thirsty or hungry past the marks, and not drinking, eating or asleep just now.
local function dry(u)
    local ok, yes = pcall(function()
        if u.counters2.thirst_timer < LEASH_THIRST and u.counters2.hunger_timer < LEASH_HUNGER then return false end
        if not dfhack.units.isSane(u) then return false end
        local job = u.job.current_job
        local name = job and tostring(df.job_type[job.job_type]) or ''
        return not (name:find('Drink', 1, true) or name:find('Eat', 1, true) or name:find('Sleep', 1, true)
                    or name:find('Rest', 1, true))
    end)
    return ok and yes == true
end

-- The last days' let out thirsty or hungry: how many.
function parched(S, now)
    local n = 0
    for id, t in pairs(S.parched or {}) do
        if now - t > PARCHED_TICKS or now < t then S.parched[id] = nil else n = n + 1 end
    end
    return n
end

-- Jobs called off in the last day, but for those an enemy broke off ("Interrupted by
-- ..."). For want of a material ("Needs ...") too: it may lie where nobody may go.
function cancels(now)
    local ok, n = pcall(function()
        local list, n = df.global.world.status.announcements, 0
        for i = #list - 1, math.max(0, #list - CANCEL_SCAN), -1 do
            local r = list[i]
            local t = r.year * 403200 + r.time
            if now - t > 1200 then break end
            if t <= now and r.type == df.announcement_type.CANCEL_JOB and not r.flags.continuation then
                if not tostring(r.text):lower():find('interrupted', 1, true) then
                    n = n + 1 + math.max(0, r.repeat_count or 0)
                end
            end
        end
        return n
    end)
    return ok and n or nil
end

-- (0.110) Soldiers with nothing ordered, kept near while agitated wildlife is about: six of the seventeen the birds
-- killed on 24 Dec were soldiers. Never one with an order (his squad's or his own), wounded, moody or in another
-- burrow; out again within 200 ticks of an order. Not on ai-near-gates' list: its own looks let them out as strays.
function off_duty(u)
    local ok, yes = pcall(function()
        local sq = u.military.squad_id >= 0 and df.squad.find(u.military.squad_id)
        if not sq or #sq.orders > 0 or u.mood >= 0 or not dfhack.units.isSane(u) then return false end
        local place = sq.positions[u.military.squad_position]
        return not place or not place.orders or #place.orders == 0
    end)
    return ok and yes == true
end

-- `on` false: all of them out. How many are in it.
local function soldiers_step(b, on)
    local n, S, now = 0, state(), now_tick()
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local okq, squad = pcall(function() return u.military.squad_id >= 0 end)
        if okq and squad then
            local mine, other = false, false
            for _, id in ipairs(u.burrows or {}) do if id == b.id then mine = true else other = true end end
            local want = on and n < OFF_DUTY_MAX and not other and off_duty(u) and not lies_wounded(u) and not dry(u)
            local let = want and (S.let_be or {})[tostring(u.id)]
            if let and now and now >= let and now - let < LET_BE then want = false end
            if want then
                local okp, sick = pcall(function() return mod('ai-society').is_patient(u) end)
                want = okp and sick ~= true
            end
            if want ~= mine and pcall(dfhack.burrows.setAssignedUnit, b, u, want) then mine = want end
            if mine then n = n + 1 end
        end
    end
    return n
end

-- (0.110) Every look (50 ticks): a soldier given an order is out of the leash at once, so the order is all he has.
function orders_step(S)
    if not (S.cfg.leash.on and S.cfg.leash.soldiers) then return end
    local N, nd = near_state()
    local b = N and leash_live(S.cfg, nd) and burrow_of(N) or nil
    if not b then return end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if soldier_in(S.cfg, nd, b, u) and not off_duty(u) then pcall(dfhack.burrows.setAssignedUnit, b, u, false) end
    end
end

-- The members who have been past the burrow for STRAND_TICKS: cut off, or a job that never ends.
local function stranded(S, b, nd, now)
    local out, past = {}, {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local id = tostring(u.id)
        if nd.members[id] or soldier_in(S.cfg, nd, b, u) then
            local ok, has = pcall(dfhack.burrows.isAssignedTile, b, xyz2pos(u.pos.x, u.pos.y, u.pos.z))
            if ok and not has then
                local since = (S.past or {})[id]
                past[id] = since and since <= now and since or now
                if now - past[id] >= STRAND_TICKS then
                    past[id] = nil
                    table.insert(out, u)
                end
            end
        end
    end
    S.past = past
    if #out > 0 then S.stranded = (S.stranded or 0) + #out end
    return out
end

-- Where civilians work out under the sky, SITE_FROM tiles and more from a way in: {{x, y, z, n, d}}, most first.
function work_sites()
    local out = {}
    for _, o in ipairs(outsiders()) do
        local p = o.u.pos
        local okj, job = pcall(function() return o.u.job.current_job ~= nil end)
        local okw, g = pcall(function() return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end)
        if not o.soldier and o.d and o.d >= SITE_FROM and okj and job and okw and g > 0 then
            local at
            for _, s in ipairs(out) do
                if math.max(math.abs(s.x - p.x), math.abs(s.y - p.y)) <= SITE_WIDE and math.abs(s.z - p.z) <= 5 then at = s break end
            end
            if at then at.n = at.n + 1 else table.insert(out, {x = p.x, y = p.y, z = p.z, n = 1, d = o.d}) end
        end
    end
    table.sort(out, function(a, b)
        if a.n ~= b.n then return a.n > b.n end
        return a.d > b.d
    end)
    while #out > SITES_MAX do table.remove(out) end
    return out
end

-- The other burrows take nobody who is already in one (the hospital's, the calm
-- rooms', the cavern recall), a dwarf in two may go to either (the recreation
-- burrow then keeps nobody), and a mood gathers only inside its burrows. Harmless
-- for the days of a danger, not for a standing leash: so whoever another burrow
-- wants or has, the sick, the raging, the moody, and those in the caverns while a
-- great beast is down there, come out of the leash within 200 ticks. The next look
-- over the leash (days later) takes them back.
function sweep(S)
    local N, nd = near_state()
    if not N or type(nd.members) ~= 'table' or not burrow_ours(S.cfg, nd) then return end
    local guests = ring_guests(S.cfg, nd)
    local L = leash_live(S.cfg, nd) and S.cfg.leash or {}
    if next(nd.members) == nil and next(guests) == nil and not L.soldiers then return end
    local b = burrow_of(N)
    if not b then return end
    if L.soldiers then S.off_duty = soldiers_step(b, true) end
    local A, T = mod('ai-society'), mod('ai-tantrums')
    local out, hurt = {}, tree_boxes(b)
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if lies_wounded(u) then                                  -- where nobody leashed could fetch him: his place joins
            local x, y, z = u.pos.x, u.pos.y, u.pos.z
            local ok, has = pcall(dfhack.burrows.isAssignedTile, b, xyz2pos(x, y, z))
            if ok and not has then table.insert(hurt, {x - 2, y - 2, x + 2, y + 2, z}) end
        end
        if nd.members[tostring(u.id)] or guests[tostring(u.id)] then
            local free = false
            pcall(function()
                free = u.mood >= 0
                for _, id in ipairs(u.burrows) do if id ~= b.id then free = true end end
            end)
            if not free then local ok, v = pcall(function() return A.is_patient(u) end); free = ok and v == true end
            if not free then local ok, v = pcall(function() return T.in_tantrum(u) end); free = ok and v == true end
            if not free and dry(u) then
                free, S.parched = true, S.parched or {}
                S.parched[u.id] = now_tick()
            end
            if free then table.insert(out, u) end
        end
    end
    for _, ep in pairs(S.eps) do
        if ep.place == 'cavern' and ep.great then
            local ok, below = pcall(function() return mod('ai-threats').citizens_in_caverns(cavern_levels(S)) end)
            for _, u in ipairs(ok and below or {}) do table.insert(out, u) end
            break
        end
    end
    if L.guard then
        for _, u in ipairs(stranded(S, b, nd, now_tick())) do table.insert(out, u) end
    end
    if #hurt > 0 then
        each_box_tile(b, hurt, true)
        if leash_live(S.cfg, nd) then                            -- (taken out again by the look over the leash)
            S.cfg.leash.boxes = S.cfg.leash.boxes or {}
            for _, r in ipairs(hurt) do table.insert(S.cfg.leash.boxes, r) end
            save(S.cfg)
        end
    end
    if #out > 0 then S.freed = (S.freed or 0) + free_from_leash(out) end
end

-- The leash (action arrivals_leash): the civilians' work outside kept within
-- `radius` of the gates. wood: the cutters and a few haulers of wood go free.
-- birds: the same burrow for birds that stay (planner_near_gates), told apart in the
-- report: the leash itself is off then.
-- guard (0.110): members who can't get home are let out. soldiers: agitated wildlife is about; those with no orders
-- are taken in, and as the burrow is drawn the jobs past it are dropped (children and idlers go home at once).
function leash(on, radius, wood, dry_run, birds, guard, soldiers)
    local N, nd = near_state()
    if not N then return {ok = false, error = 'ai-near-gates could not be loaded'} end
    local d = saved()
    if d.cur then return {ok = false, rejected = true, waiting = true, error = 'the full moon curfew holds the burrow'} end
    if not on then
        local r = N.set(false, nil, dry_run)
        if not dry_run and r.ok then d.leash = {}; save(d) end
        return r
    end
    local c0 = os.clock()
    local was = leash_live(d, nd)
    local fresh = not was or d.leash.soldiers ~= true or radius < (d.leash.radius or 0)    -- those out now were not called in for this
    local r = N.set(true, radius, dry_run, nil, drawer(N))
    if dry_run or r.rejected then return r end
    local function failed(why)                   -- never a standing burrow that stops the digging
        N.set(false, nil, false)
        d.leash = {failed = why, tick = now_tick()}
        save(d)
        return {ok = false, error = why}
    end
    if not r.ok then return failed(r.error) end
    N, nd = near_state()
    local b = burrow_of(N)
    if not b then return failed('the near-gates burrow was not found') end
    local gates = gate_points()
    if not r.drawn and not was then
        local ok, why = underground(N, b, gates, radius)
        if not ok then return failed(why) end
    end
    local boxes = reasons(N, gates, radius, soldiers)
    if not r.drawn then each_box_tile(b, d.leash.boxes, false, {gates, radius}) end
    for _, r in ipairs(tree_boxes(b)) do table.insert(boxes, r) end
    each_box_tile(b, boxes, true)
    local exempt = {}
    if wood then
        local cut, haul = 0, 0
        nd.members = type(nd.members) == 'table' and nd.members or {}
        local people = dfhack.units.getCitizens(true)
        for pass = 1, 2 do
            for _, u in ipairs(people) do
                local id = tostring(u.id)
                if nd.members[id] and not is('isChild', u) and not is('isBaby', u) then
                    local take = pass == 1 and cut < EXEMPT_CUTTERS and has_labor(u, 'CUTWOOD')
                        or pass == 2 and haul < EXEMPT_HAULERS and has_labor(u, 'HAUL_WOOD')
                    if take and pcall(dfhack.burrows.setAssignedUnit, b, u, false) then
                        nd.members[id] = nil
                        table.insert(exempt, u.id)
                        if pass == 1 then cut = cut + 1 else haul = haul + 1 end
                    end
                end
            end
        end
        U.site_put(N.STATE_KEY, nd)
        r.cutters, r.haulers = cut, haul
    end
    d.leash = {on = true, radius = radius, wood = wood and true or false, exempt = exempt, boxes = boxes,
               birds = birds or nil, guard = guard or nil, soldiers = soldiers or nil, sig = nd.sig, tick = now_tick(), ms = math.floor((os.clock() - c0) * 1000)}
    save(d)
    r.exempt, r.reasons = #exempt, #boxes
    if soldiers then
        r.soldiers = soldiers_step(b, true)
        state().off_duty = r.soldiers
        if fresh then r.called_in = call_in(outsiders(), radius, true) end
    else
        state().off_duty = nil
        soldiers_step(b, false)
    end
    return r
end

-- --- the full moon's curfew ------------------------------------------------------

-- The surface tiles between the two radii round each way in, put in or taken out.
local function ring(N, b, gates, radius, tight, on)
    local sx, sy, sz = dfhack.maps.getTileSize()
    local n = 0
    for _, g in ipairs(gates) do
        for z = math.max(0, g.z - N.NEAR_Z), math.min(sz - 1, g.z + N.NEAR_Z) do
            for y = math.max(0, g.y - radius), math.min(sy - 1, g.y + radius) do
                for x = math.max(0, g.x - radius), math.min(sx - 1, g.x + radius) do
                    local own = math.abs(x - g.x) <= tight and math.abs(y - g.y) <= tight
                    local pos = not own and xyz2pos(x, y, z)
                    local des = pos and dfhack.maps.getTileFlags(pos)
                    if des and (des.outside or des.light) then
                        local _, near = N.reach(pos, gates, tight)
                        if not near then
                            dfhack.burrows.setAssignedTile(b, pos, on)
                            n = n + 1
                        end
                    end
                end
            end
        end
    end
    return n
end

local function curfew_begin(S, d, now)
    local N, nd = near_state()
    if not N then return end
    local c0 = os.clock()
    local cur = {since = now, radius = d.curfew_radius}
    local gates = gate_points()
    if #gates == 0 then return end
    local b = nd.on and burrow_of(N) or nil
    if b and type(nd.radius) == 'number' and nd.radius <= d.curfew_radius then
        cur.mode = 'as it is'                                    -- a danger holds them nearer already
    elseif b then
        cur.mode, cur.from, cur.gates = 'ring', nd.radius, gates
        cur.sig, cur.temp = nd.sig, {}
        ring(N, b, gates, nd.radius, d.curfew_radius, false)
        each_box_tile(b, d.leash.boxes, false, {gates, d.curfew_radius})
    else
        local r = N.set(true, d.curfew_radius, false, nil, drawer(N))
        if not r.ok then
            S.curfew_why = short(r.error)
            if not r.rejected then S.curfew_next = now + 28 * 1108 end
            return
        end
        cur.mode = 'own'
    end
    for _, id in ipairs(b and leash_live(d, nd) and d.leash.exempt or {}) do      -- the free cutters home for the nights
        local u = df.unit.find(id)
        cur.temp = cur.temp or {}
        if u and pcall(dfhack.burrows.setAssignedUnit, b, u, true) then cur.temp[tostring(id)] = true end
    end
    local outs = outsiders()
    cur.outside, cur.called_in = #outs, call_in(outs, d.curfew_radius)
    cur.ms = math.floor((os.clock() - c0) * 1000)
    d.cur, S.curfew_why = cur, nil
    save(d)
end

function curfew_end(S, d, now, why)
    local cur = d.cur
    local N, nd = near_state()
    if not N then return end
    local c0 = os.clock()
    if cur.mode ~= 'own' then
        local b = nd.on and burrow_of(N) or nil
        if b then
            for _, id in ipairs(d.leash.exempt or {}) do
                local u = df.unit.find(id)
                if u and not (nd.members or {})[tostring(id)] then pcall(dfhack.burrows.setAssignedUnit, b, u, false) end
            end
            if cur.mode == 'ring' and nd.sig == cur.sig then
                ring(N, b, cur.gates, cur.from, cur.radius, true)
                each_box_tile(b, d.leash.boxes, true)
            end
        end
    elseif cur.mode == 'own' then
        local danger = false
        for _, ep in pairs(S.eps or {}) do if ep.surface_tick then danger = true end end
        -- (a danger, or a burrow the planner has drawn anew since: the planner's to let go)
        if nd.on and nd.radius == cur.radius and (not danger or why) then N.set(false, nil, false) end
    end
    S.last_curfew = {since = cur.since, till = now, mode = cur.mode, outside = cur.outside,
                     called_in = cur.called_in, all_near = cur.all_near, why = why,
                     ms = (cur.ms or 0) + math.floor((os.clock() - c0) * 1000)}
    d.cur = nil
    save(d)
end

function curfew_step(S, phase, now)
    local d = S.cfg
    if d.cur then
        if not curfew_phase(phase) or now - d.cur.since > 5 * 1108 or now < d.cur.since or not d.curfew then
            curfew_end(S, d, now)
        elseif not d.cur.all_near and S.beats % 4 == 0 then
            local far = 0
            for _, o in ipairs(outsiders()) do
                if not o.soldier and (o.d == nil or o.d > d.cur.radius) then far = far + 1 end
            end
            if far == 0 then d.cur.all_near = now; save(d) end
        end
    elseif d.curfew and curfew_phase(phase) and phase ~= HOST.curfew_last and now >= (S.curfew_next or 0) then
        S.curfew_next = now + 10 * HOST.beat()
        if #dfhack.units.getCitizens(true) >= d.curfew_min then curfew_begin(S, d, now) end
    end
end

-- Halted or the brain away: the curfew ended, the leash let go (never the
-- danger's own burrow, which is another radius).
function let_go(S, why)
    local d = S.cfg
    if d.cur then curfew_end(S, d, S.last, why) end
    if d.leash.on then
        local N, nd = near_state()
        if not N then return end
        if leash_live(d, nd) then
            local ok, r = pcall(N.set, false, nil, false)
            if not ok or type(r) ~= 'table' or not (r.ok or r.nothing_to_do) then   -- still the leash's: tried again at the next look
                S.let_go_failed = short(not ok and r or type(r) == 'table' and r.error or 'no answer')
                return
            end
        end
        S.let_go_failed = nil
        d.leash = {let_go = why}
        save(d)
    end
end
