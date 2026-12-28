-- ai-feat-zoo (0.110, 9.4): a training ground for the animal trainers, training orders for
-- animals long gone taken off the list, and a caged wild beast put on show in a hall.
-- The rules are in brain/planner_zoo.py.
--@module = true
PART_VERSION = '0.110.0'

-- constructBuilding is in library/lua/dfhack/buildings.lua, added to dfhack.buildings only by this
pcall(function() require('dfhack.buildings') end)

local U = reqscript('ai-util')

local SHOWS_MAX = 3
local SHOW_KEY = 'ai-overseer/zoo-shown'       -- the unit ids put on show

local function training_list() return df.global.plotinfo.training.training_assignments end

local function grounds()
    local n = 0
    for _, z in ipairs(df.global.world.buildings.other.ANY_ZONE) do
        if z.type == df.civzone_type.AnimalTraining then n = n + 1 end
    end
    return n
end

-- An order nobody can carry out: the animal is dead, gone from the map, or no longer the fort's.
local function gone(a)
    local u = df.unit.find(a.animal_id)
    if not u then return true end
    return dfhack.units.isDead(u) or not dfhack.units.isActive(u)
end

-- An order that is done: trained for what it asks.
local function done(a)
    local u = df.unit.find(a.animal_id)
    if not u then return false end
    if a.flags.train_war and dfhack.units.isWar(u) or a.flags.train_hunt and dfhack.units.isHunter(u) then return true end
    -- (0.118) DF takes the flag off when the training is done and leaves the order: two dogs trained in a month (games
    -- 7 and 8) counted as "in training" for good. A wild animal's order (tamed, not of a tame kind) stays: it reverts.
    return not a.flags.train_war and not a.flags.train_hunt and (dfhack.units.isWar(u) or dfhack.units.isHunter(u))
        and dfhack.units.isDomesticated(u) or false
end

function tidy(dry)
    local list, n = training_list(), 0
    for i = #list - 1, 0, -1 do
        local a = list[i]
        if gone(a) or done(a) then
            n = n + 1
            if not dry then list:erase(i); a:delete() end
        end
    end
    return n
end

-- (0.118) How many of the orders on the list are for animals that are trained now.
function finished()
    local n = 0
    for _, a in ipairs(training_list()) do if not gone(a) and done(a) then n = n + 1 end end
    return n
end

function training(a)
    local dry = a.dry_run == true
    local ready = finished()
    local out = {ok = true, dry_run = dry or nil, cleared = tidy(dry), trained = ready > 0 and ready or nil}
    if a.zone == true and grounds() == 0 then
        local S, B, r = reqscript('ai-food-store'), reqscript('ai-builder'), nil
        for _, kind in ipairs({'Farmers', 'Butchers', 'Kitchen', 'Still', 'Craftsdwarfs', 'Carpenters', 'Masons'}) do
            for _, b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
                if not r and b.type == df.workshop_type[kind] then
                    local box = {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z}
                    r = S.inside_rect(box, 5, 5, 20) or S.inside_rect(box, 3, 3, 20)
                end
            end
            if r then break end
        end
        if not r then
            out.error = 'no free roofed floor near a workshop for a training ground'
        else
            local cell = {{x = 0, y = 0, text = ('t{name="AI training ground"}(%dx%d)'):format(r.w, r.h)}}
            local good, why = B.qf_try('zone', cell, r.z, r.x, r.y, dry)
            if good and (dry or grounds() > 0) then out.zone = {x = r.x, y = r.y, w = r.w, h = r.h}
            else out.error = 'the game refused the training ground (' .. tostring(why) .. ')' end
        end
    end
    if out.cleared == 0 and not out.zone then
        out.ok, out.error = false, out.error or 'a training ground stands and no order is stale'
        out.rejected = out.error == 'a training ground stands and no order is stale' or nil
    end
    return out
end

-- {unit, cage} of the wild beasts in cages nobody has built: no invader's, none that thinks, no
-- great danger, none being tamed.
local function beasts()
    local out, tamed = {}, {}
    for _, a in ipairs(training_list()) do tamed[a.animal_id] = true end
    for _, u in ipairs(U.units_active()) do
        if u.flags1.caged and not dfhack.units.isDead(u) and dfhack.units.isAnimal(u) and not dfhack.units.isTame(u)
                and not dfhack.units.isInvader(u) and not dfhack.units.isGreatDanger(u) and not tamed[u.id]
                and not dfhack.units.isUndead(u) then
            local cage = dfhack.units.getContainer(u)
            local f = cage and cage.flags
            if cage and df.item_type[cage:getType()] == 'CAGE' and not (f.in_building or f.in_job or f.forbid or f.trader or f.dump) then
                table.insert(out, {unit = u, cage = cage})
            end
        end
    end
    return out
end

local function shown()
    local d = U.site_get(SHOW_KEY, {})
    local out = {}                             -- (0.118s) one dead, gone or out of its cage gives its place to the next
    for _, id in ipairs(type(d) == 'table' and d or {}) do
        local u = df.unit.find(id)
        local cage = u and not dfhack.units.isDead(u) and u.flags1.caged and dfhack.units.getContainer(u)
        -- (0.118u) nor one whose cage lies in the store again, its building called off: three of those and nothing was shown any more
        if cage and (cage.flags.in_building or cage.flags.in_job) then table.insert(out, id) end
    end
    return out
end

-- A tile of a meeting hall with free floor all round, so that nobody's way is shut.
local function spot(from)
    local B = reqscript('ai-builder')
    local function free(x, y, z)
        local t = B.tile_info(x, y, z)
        return t and t.shape == 'FLOOR' and not (t.hidden or t.liquid or t.building or t.designated or t.outside)
    end
    for _, z in ipairs(df.global.world.buildings.other.ANY_ZONE) do
        if z.type == df.civzone_type.MeetingHall then
            for y = z.y1 + 1, z.y2 - 1 do
                for x = z.x1 + 1, z.x2 - 1 do
                    local good = dfhack.buildings.containsTile(z, x, y) and dfhack.maps.canWalkBetween(from, xyz2pos(x, y, z.z))
                    for dy = -1, 1 do for dx = -1, 1 do good = good and free(x + dx, y + dy, z.z) end end
                    if good then return xyz2pos(x, y, z.z) end
                end
            end
        end
    end
    return nil
end

function show(a)
    local list, ids = beasts(), shown()
    if #ids >= SHOWS_MAX then return {ok = false, rejected = true, error = 'three beasts are on show already'} end
    if #list == 0 then return {ok = false, rejected = true, error = 'no caged wild beast to show'} end
    table.sort(list, function(p, q) return p.unit.id < q.unit.id end)
    local why = 'no free floor in a meeting hall the cage can be carried to'
    for _, r in ipairs(list) do
        local at = spot(xyz2pos(dfhack.items.getPosition(r.cage)))
        if at then
            local out = {ok = true, unit_id = r.unit.id, beast = dfhack.units.getRaceReadableName(r.unit), x = at.x, y = at.y}
            if a.dry_run == true then out.dry_run = true return out end
            local ok, b, err = pcall(dfhack.buildings.constructBuilding,
                                     {type = df.building_type.Cage, pos = at, items = {r.cage}})
            if ok and b then
                local again = false                    -- (its first cage never came up)
                for _, id in ipairs(ids) do again = again or id == r.unit.id end
                if not again then table.insert(ids, r.unit.id) end
                U.site_put(SHOW_KEY, ids)
                return out
            end
            why = tostring(ok and err or b):sub(1, 120)
        end
    end
    return {ok = false, error = why}
end

-- (0.112) What each order on the trainers' list waits on, six at most: two dogs stood on it for six years and
-- nothing said why. Reads only; what a version lacks is left out.
local function yes(f) local ok, v = pcall(f) return ok and v and true or nil end

function waiting()
    local out = {}
    for _, a in ipairs(training_list()) do
        if #out >= 6 then break end
        local u = df.unit.find(a.animal_id)
        local r = {id = a.animal_id, gone = not u or nil,
                   war = yes(function() return a.flags.train_war end), hunt = yes(function() return a.flags.train_hunt end),
                   any = yes(function() return a.flags.any_trainer end)}
        if u then
            r.dead = yes(function() return dfhack.units.isDead(u) or not dfhack.units.isActive(u) end)
            r.pet = yes(function() return u.relationship_ids.PetOwner >= 0 end)
            r.caged = yes(function() return u.flags1.caged end)
            r.chained = yes(function() return u.flags1.chained end)
            r.young = yes(function() return not dfhack.units.isAdult(u) end)
            r.wild = yes(function() return not dfhack.units.isTame(u) end)
            r.done = yes(function() return done(a) end)
            r.pen = yes(function() return dfhack.units.getGeneralRef(u, df.general_ref_type.BUILDING_CIVZONE_ASSIGNED) end)
        end
        table.insert(out, r)
    end
    return #out > 0 and out or nil
end

local CACHE = {}
function report()
    local now = U.now_tick(0)
    if CACHE.out and now >= CACHE.t and now - CACHE.t < 1200 then return CACHE.out end
    local out = {grounds = grounds(), stale = tidy(true), trained = finished(), orders = #training_list(), beasts = #beasts(), shown = 0, shown_tame = 0}
    for _, id in ipairs(shown()) do
        local u = df.unit.find(id)
        local cage = u and not dfhack.units.isDead(u) and u.flags1.caged and dfhack.units.getContainer(u)
        if cage and cage.flags.in_building then out.shown = out.shown + 1 end
        if cage and cage.flags.in_building and dfhack.units.isTame(u) then out.shown_tame = out.shown_tame + 1 end   -- (0.118q)
    end
    out.asked = #shown()
    local okw, who = pcall(waiting)
    out.who = okw and who or nil
    CACHE = {out = out, t = now}
    return out
end

local function acting(f)
    return function(a) local r = f(a); if a.dry_run ~= true then CACHE = {} end return r end
end

FEATURE = {
    name = 'zoo',
    actions = {zoo_training = acting(training), zoo_show = acting(show)},
    dry_ok = {'zoo_training', 'zoo_show'},
    sections = {zoo_watch = report},
}
