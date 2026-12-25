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
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.Hive then table.insert(out, b) end
    end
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
local function wants(close, jugs, safe)
    local list, full, own = hives(), 0, U.site_get(KEY, {})
    for _, b in ipairs(list) do if settled(b) then full = full + 1 end end
    local rows = {}
    for _, b in ipairs(list) do
        local has = settled(b)
        local split = false                       -- a full hive can fill an empty one
        for _, o in ipairs(list) do if o ~= b and o.hive_flags.ready_split then split = true end end
        local gather = safe and has and jugs > 0 and (full > 1 or close > 0) and honeycomb_in(b)
        if gather then jugs = jugs - 1 full = full - 1 end
        table.insert(rows, {b = b, has = has, own = own[tostring(b.id)] == true, install = safe and not has and (close > 0 or split), gather = gather})
    end
    return rows
end

local function differs(r)
    return r.own and ((r.b.hive_flags.do_install == true) ~= (r.install == true) or (r.b.hive_flags.do_gather == true) ~= (r.gather == true))
end

-- {safe = bool}: outdoors is safe now; else no hive asks for anybody
function tend(a)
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
    local p, why = spot()
    if not p then return {ok = false, rejected = true, error = why} end
    local B = reqscript('ai-builder')
    if not B.qf_try('build', {{x = 0, y = 0, text = '~h'}}, p.z, p.x, p.y, a.dry_run == true) then
        return {ok = false, error = ('the game would not place a hive at x%d y%d'):format(p.x, p.y)}
    end
    if a.dry_run ~= true then
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        if b and b:getType() == df.building_type.Hive then       -- asks for nobody until bees_tend says so
            b.hive_flags.do_install, b.hive_flags.do_gather = false, false
            local own = U.site_get(KEY, {})
            own[tostring(b.id)] = true
            U.site_put(KEY, own)
        end
    end
    return {ok = true, dry_run = a.dry_run or nil, x = p.x, y = p.y, z = p.z, from_gate = p.d}
end

local CACHE = {}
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
