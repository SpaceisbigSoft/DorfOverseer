-- ai-feat-bees (0.111, 9.3): a hive or two by the way in, their colonies, honey, wax and mead.
--
-- DF: a hive makes honeycomb only on or beside a tile under the sky. A beekeeper fetches the
-- nearest colony (a wild one, or one from a hive ready to split) to every empty hive that asks
-- for one, wherever on the map it hangs, so a hive asks only while a wild colony is known near a
-- way in (REACH, the arrivals' leash). Six months later there is a honeycomb; taking it needs an
-- empty jug and ends the colony, so it is taken only while a second hive or a wild colony is
-- left to fill the hive again. The rules are in brain/planner_bees.py.
--@module = true
PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

REACH = 40            -- a wild colony this near a way in is fetched
SPOT_FROM, SPOT_TO = 4, 16   -- a hive stands this far from the way in
APART = 2             -- ... and this far from another

KEY = 'ai-overseer/hives'     -- {[building id] = true}: the AI's own; a hive you set up is never told anything

local function gates()
    local N, G = reqscript('ai-near-gates'), reqscript('ai-gates').GATES
    return type(G) == 'table' and G.scanned and N.gate_list(G.entrances) or {}
end

local function near(p, list, radius)
    local _, inside = reqscript('ai-near-gates').reach(p, list, radius)
    return inside == true
end

local function bee(race)
    local raw = df.creature_raw.find(race)
    return raw ~= nil and tostring(raw.creature_id):find('HONEY_BEE', 1, true) ~= nil
end

-- wild colonies of honey bees: near a way in where the dwarves walk, and all there are
function wild(list)
    local B, close, all = reqscript('ai-builder'), 0, 0
    local groups = B.citizen_groups()
    for _, v in ipairs(df.global.world.event.vermin_colonies) do
        if v.flags.is_colony and not v.flags.already_deleting and v.amount > 0 and bee(v.race) then
            all = all + 1
            if #list > 0 and near(v.pos, list, REACH) then
                local ok = false
                for dx = -1, 1 do for dy = -1, 1 do
                    local g = B.walk_group(v.pos.x + dx, v.pos.y + dy, v.pos.z)
                    if g and groups[g] then ok = true end
                end end
                if ok then close = close + 1 end
            end
        end
    end
    return close, all
end

local function hives()
    local out = {}
    for _, b in ipairs(U.buildings_of(df.building_type.Hive)) do table.insert(out, b) end
    return out
end

-- DF counts the timers up only while a colony lives in the hive
local function settled(b) return b.split_timer > 0 or b.activity_timer > 0 end

COMB_TICKS = 201600       -- half a year with a colony: a comb is there (none lying in it yet: DF makes no job)
local function honeycomb_in(b)
    if b.activity_timer >= COMB_TICKS then return true end
    for _, c in ipairs(b.contained_items) do
        local it = c.item
        if df.item_type[it:getType()] == 'TOOL' and it.subtype and it.subtype.id == 'ITEM_TOOL_HONEYCOMB' then return true end
    end
    return false
end

local function free(it)
    local f = it.flags
    return not (f.forbid or f.dump or f.in_job or f.trader or f.removed or f.garbage_collect or f.in_building or f.rotten)
end

local function stock()
    local out, other = {hive_items = 0, jugs = 0, honeycomb = 0, honey = 0, wax = 0, mead = 0}, df.global.world.items.other
    for _, it in ipairs(other.TOOL) do
        if free(it) and it.subtype then
            local id = it.subtype.id
            if id == 'ITEM_TOOL_HIVE' then out.hive_items = out.hive_items + 1
            elseif id == 'ITEM_TOOL_JUG' and #dfhack.items.getContainedItems(it) == 0 then out.jugs = out.jugs + 1
            elseif id == 'ITEM_TOOL_HONEYCOMB' then out.honeycomb = out.honeycomb + 1 end
        end
    end
    for key, row in pairs({honey = {'LIQUID_MISC', ':HONEY$'}, wax = {'GLOB', ':WAX$'}, mead = {'DRINK', ':MEAD$'}}) do
        for _, it in ipairs(other[row[1]]) do
            if free(it) then
                local mi = dfhack.matinfo.decode(it)
                if mi and mi:getToken():find(row[2]) then out[key] = out[key] + it:getStackSize() end
            end
        end
    end
    return out
end

-- what each hive should ask for now
local function wants(close, jugs, safe, live)
    local list, full, own = hives(), 0, U.site_get(KEY, {})
    local ready = 0
    for _, b in ipairs(list) do
        if settled(b) and (live == nil or live.home[b.id]) then full = full + 1 end
        if b.hive_flags.ready_split then ready = ready + 1 end
    end
    local rows = {}
    for _, b in ipairs(list) do
        local has = settled(b)
        local split = ready > (b.hive_flags.ready_split and 1 or 0)
        local record = own[tostring(b.id)]
        local is_own = record == true or type(record) == 'table'
        local home = live == nil or live.home[b.id] == true
        local source = live == nil or live.source == true
        local replacement = full > 1 or close > 0
        local gather = safe and home and has and jugs > 0 and replacement and honeycomb_in(b)
        if gather then jugs = jugs - 1 full = full - 1 end
        table.insert(rows, {b = b, has = has, own = is_own, install = safe and home and source and not has and (close > 0 or split),
                            gather = gather, stop_install = not (safe and home and source),
                            stop_gather = not (safe and home and has and replacement)})
    end
    return rows
end

local function differs(r)
    return r.own and ((r.b.hive_flags.do_install == true) ~= (r.install == true) or (r.b.hive_flags.do_gather == true) ~= (r.gather == true))
end

local function live_context()
    local S = reqscript('ai-sheltered-hives')
    local ok, ctx = pcall(S.context)
    return S, ok and ctx or nil
end

local function live_rows(safe)
    local S, ctx
    if safe then S, ctx = live_context() else S = reqscript('ai-sheltered-hives') end
    local close, live = 0, {home = {}, source = false}
    if ctx then
        local ok, result, routes = pcall(function()
            local wild_pos, owned, homes = {}, U.site_get(KEY, {}), {}
            local event = df.global.world.event
            for _, v in ipairs(event and event.vermin_colonies or {}) do
                if v.flags.is_colony and not v.flags.already_deleting and v.amount > 0 and bee(v.race) then
                    wild_pos[#wild_pos + 1] = v.pos
                end
            end
            local near, sources = S.colonies(ctx, wild_pos, REACH)
            for _, b in ipairs(hives()) do
                local meta = owned[tostring(b.id)]
                local saved = type(meta) == 'table' and meta.shelter or nil
                homes[b.id] = b:getBuildStage() == b:getMaxBuildStage()
                    and S.access(ctx, xyz2pos(b.centerx, b.centery, b.z), REACH, saved)
                if b.hive_flags.ready_split and not homes[b.id] then sources = false end
            end
            return near, {home = homes, source = sources}
        end)
        if ok then close, live = result, routes end
    end
    return wants(live.source and close or 0, stock().jugs, safe, live), S, live.source and close or 0
end

local CACHE = {}

local function sheltered_tend(a)
    local rows, S = live_rows(a.safe == true)
    local out = {ok = true, dry_run = a.dry_run or nil, changed = 0, install = 0, gather = 0, cancelled = 0}
    local owned, updated = U.site_get(KEY, {}), false
    for _, r in ipairs(rows) do
        if r.own then
            if a.recall_only then
                r.install = not r.stop_install and r.b.hive_flags.do_install == true
                r.gather = not r.stop_gather and r.b.hive_flags.do_gather == true
            end
            local changed = differs(r)
            local jobs = S.jobs(r.b, r.stop_install, r.stop_gather, false)
            if r.install then out.install = out.install + 1 end
            if r.gather then out.gather = out.gather + 1 end
            if changed or jobs > 0 then
                out.changed = out.changed + 1
                if not a.dry_run then
                    r.b.hive_flags.do_install, r.b.hive_flags.do_gather = r.install == true, r.gather == true
                    local key = tostring(r.b.id)
                    if (r.install or r.gather) and owned[key] == true then owned[key], updated = {}, true end
                    local _, removed = S.jobs(r.b, r.stop_install, r.stop_gather, true)
                    out.cancelled = out.cancelled + removed
                end
            end
        end
    end
    if updated then U.site_put(KEY, owned) end
    if not a.dry_run and out.changed > 0 then CACHE = {} end
    if out.changed == 0 then return {ok = false, rejected = true, error = 'every hive asks for the right thing already'} end
    return out
end

-- {safe = bool}: outdoors is safe now; else no hive asks for anybody
function tend(a)
    if a.sheltered == true then return sheltered_tend(a) end
    local close = wild(gates())
    local out = {ok = true, dry_run = a.dry_run or nil, changed = 0, install = 0, gather = 0}
    for _, r in ipairs(wants(close, stock().jugs, a.safe == true)) do
        if r.install then out.install = out.install + 1 end
        if r.gather then out.gather = out.gather + 1 end
        if differs(r) then
            out.changed = out.changed + 1
            if a.dry_run ~= true then
                r.b.hive_flags.do_install, r.b.hive_flags.do_gather = r.install == true, r.gather == true
            end
        end
    end
    if out.changed == 0 then return {ok = false, rejected = true, error = 'every hive asks for the right thing already'} end
    return out
end

-- A free tile under the sky near a way in, open all round, so that it blocks no path.
function spot()
    local B, list = reqscript('ai-builder'), gates()
    if #list == 0 then return nil, 'no surface way in known yet (the gate scan)' end
    local groups, taken = B.citizen_groups(), hives()
    local function open(x, y, z)
        local t = B.tile_info(x, y, z)
        return t and t.shape == 'FLOOR' and t.outside and not (t.building or t.liquid or t.designated or t.hidden) or false
    end
    local best
    for _, g in ipairs(list) do
        for x = g.x - SPOT_TO, g.x + SPOT_TO do for y = g.y - SPOT_TO, g.y + SPOT_TO do
            local d = math.max(math.abs(x - g.x), math.abs(y - g.y))
            if d >= SPOT_FROM and not near({x = x, y = y, z = g.z}, list, SPOT_FROM - 1) and (not best or d < best.d) and open(x, y, g.z)
                    and groups[B.walk_group(x, y, g.z)] and not B.tile_taken(x, y, g.z) then
                local ok = true
                for dx = -1, 1 do for dy = -1, 1 do ok = ok and open(x + dx, y + dy, g.z) end end
                for _, b in ipairs(taken) do
                    if b.z == g.z and math.abs(b.centerx - x) < APART and math.abs(b.centery - y) < APART then ok = false end
                end
                if ok then best = {x = x, y = y, z = g.z, d = d} end
            end
        end end
    end
    return best, not best and 'no open ground under the sky near a way in' or nil
end

function place(a)
    if stock().hive_items == 0 then return {ok = false, rejected = true, error = 'no hive in store'} end
    if #hives() >= (tonumber(a.max) or 2) then return {ok = false, rejected = true, error = 'the hives stand already'} end
    local B = reqscript('ai-builder')
    local cells = {{x = 0, y = 0, text = '~h'}}
    local p, why
    if a.sheltered == true then
        local S, ctx = live_context()
        if not ctx then return {ok = false, rejected = true, error = 'no safe return through an open fort gate'} end
        local ok
        ok, p, why = pcall(S.spot, ctx, hives(), APART, REACH, function(q)
            return B.qf_try('build', cells, q.z, q.x, q.y, true)
        end)
        if not ok then return {ok = false, rejected = true, error = 'the sheltered hive ground could not be read'} end
        if not p and #ctx.shelters == 0 then
            p, why = spot()
            if p and not S.unclaimed(B, {}, xyz2pos(p.x, p.y, p.z)) then
                p, why = nil, 'the hive site belongs to another work'
            elseif p and not S.access(ctx, xyz2pos(p.x, p.y, p.z), REACH) then
                p, why = nil, 'no safe return from the hive site'
            elseif p and not B.qf_try('build', cells, p.z, p.x, p.y, true) then
                p, why = nil, 'quickfort refused the hive site'
            end
        end
    else
        p, why = spot()
    end
    if not p then return {ok = false, rejected = true, error = why} end
    if not (p.shelter and a.dry_run == true) and not B.qf_try('build', cells, p.z, p.x, p.y, a.dry_run == true) then
        return {ok = false, error = ('the game would not place a hive at x%d y%d'):format(p.x, p.y)}
    end
    if a.dry_run ~= true then
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        if b and b:getType() == df.building_type.Hive then       -- asks for nobody until bees_tend says so
            b.hive_flags.do_install, b.hive_flags.do_gather = false, false
            local own = U.site_get(KEY, {})
            own[tostring(b.id)] = a.sheltered == true and {shelter = p.shelter} or true
            U.site_put(KEY, own)
        end
    end
    return {ok = true, dry_run = a.dry_run or nil, x = p.x, y = p.y, z = p.z, from_gate = p.d, shelter = p.shelter}
end

-- Called when a surface gate closes or the AI sounds the civilian alarm.
function recall_sheltered()
    local owned = U.site_get(KEY, {})
    local active = false
    for _, entry in pairs(owned) do if type(entry) == 'table' then active = true; break end end
    if not active then return end
    for _, b in ipairs(hives()) do
        if type(owned[tostring(b.id)]) == 'table' then
            b.hive_flags.do_install, b.hive_flags.do_gather = false, false
            reqscript('ai-sheltered-hives').jobs(b, true, true, true)
            CACHE = {}
        end
    end
end

function shelter_report()
    local out = {tend = 0, recall = 0, stop = 0, hives = 0}
    local rows, S, close = live_rows(true)
    out.wild_near = close
    for _, r in ipairs(rows) do
        if r.own then
            local pending = S.jobs(r.b, true, true, false)
            local unsafe = S.jobs(r.b, r.stop_install, r.stop_gather, false)
            if differs(r) or unsafe > 0 then out.tend = out.tend + 1 end
            if unsafe > 0 or r.stop_install and r.b.hive_flags.do_install or r.stop_gather and r.b.hive_flags.do_gather then
                out.stop = out.stop + 1
            end
            if r.b.hive_flags.do_install or r.b.hive_flags.do_gather or pending > 0 then out.recall = out.recall + 1 end
            out.hives = out.hives + 1
        end
    end
    return out
end

function report()
    local now = U.now_tick(0)
    if CACHE.out and now >= CACHE.t and now - CACHE.t < 1200 then return CACHE.out end
    local out, list = stock(), gates()
    out.wild_near, out.wild = wild(list)
    out.gates = #list
    out.hives, out.colonies, out.tend_safe, out.tend_shut = 0, 0, 0, 0
    for _, r in ipairs(wants(out.wild_near, out.jugs, true)) do
        out.hives = out.hives + 1
        if r.has then out.colonies = out.colonies + 1 end
        if differs(r) then out.tend_safe = out.tend_safe + 1 end
        if r.own and (r.b.hive_flags.do_install or r.b.hive_flags.do_gather) then out.tend_shut = out.tend_shut + 1 end
    end
    CACHE = {out = out, t = now}
    return out
end

local function acting(f)
    return function(a) local r = f(a); if a.dry_run ~= true then CACHE = {} end return r end
end

FEATURE = {name = 'bees', actions = {bees_place = acting(place), bees_tend = acting(tend)},
           dry_ok = {'bees_place', 'bees_tend'}, sections = {bees_watch = report}}
