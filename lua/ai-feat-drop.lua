--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-drop: the Drop's action and section (all the work: ai-drop.lua).
-- drop {step = 'build' | 'arm' | 'keep' | 'disarm', shaft, bait}. Disarming also works while halted.

local function D() return reqscript('ai-drop') end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

-- == The bait animal in the game (called by ai-drop) ==

local function pen_of(u)
    return try(function()
        local r = dfhack.units.getGeneralRef(u, df.general_ref_type.BUILDING_CIVZONE_ASSIGNED)
        return r and df.building.find(r.building_id)
    end)
end

local function unpen(u, z)
    pcall(function()
        for i = #z.assigned_units - 1, 0, -1 do if z.assigned_units[i] == u.id then z.assigned_units:erase(i) end end
        for i = #u.general_refs - 1, 0, -1 do
            local r = u.general_refs[i]
            if r:getType() == df.general_ref_type.BUILDING_CIVZONE_ASSIGNED and r.building_id == z.id then
                u.general_refs:erase(i)
                r:delete()
            end
        end
    end)
end

local function pen(u, z)
    require('utils').insert_sorted(z.assigned_units, u.id)
    local ref = df.general_ref_building_civzone_assignedst:new()
    ref.building_id = z.id
    u.general_refs:insert('#', ref)
end

-- An animal nobody would miss: grown, tame, no dwarf's pet, not trained, no milk
-- or wool beast (a grazer starves down there), one of the most numerous kind.
function find_animal()
    local D, by, best = dfhack.units, {}, nil
    for _, u in ipairs(df.global.world.units.active) do
        local ok, good = pcall(function()
            return D.isAlive(u) and D.isTame(u) and D.isOwnCiv(u) and D.isAnimal(u) and D.isAdult(u)
                and not D.isPet(u) and not D.isGrazer(u) and not D.isWar(u) and not D.isHunter(u)
                and not D.isMarkedForSlaughter(u) and not u.flags1.caged and not u.flags1.chained
                and not u.flags1.rider and not u.flags1.ridden
        end)
        if ok and good then
            by[u.race] = by[u.race] or {}
            table.insert(by[u.race], u)
        end
    end
    for _, l in pairs(by) do if #l >= 3 and (not best or #l > #best) then best = l end end
    if not best then return nil end
    for _, u in ipairs(best) do if D.isMale(u) then return u.id end end
    return best[1].id
end

-- The animal set on the bait's tile in a pen of its own, so it stays: {id, from, pen} or nil and why
function set_animal(id, p, zone_name, build)
    local u = df.unit.find(id)
    if not u then return nil, 'the animal is gone' end
    local back = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    local zone
    for _, z in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(p.x, p.y, p.z)) or {}) do
        if z.name == zone_name then zone = z end
    end
    if not zone then
        build(('n{name="%s"}(1x1)'):format(zone_name), p, 'zone')
        for _, z in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(p.x, p.y, p.z)) or {}) do
            if z.name == zone_name then zone = z end
        end
    end
    if not zone then return nil, 'the game would not make its pen' end
    local old = pen_of(u)
    if not dfhack.units.teleport(u, xyz2pos(p.x, p.y, p.z)) then return nil, 'the animal could not be moved' end
    if old and old.id ~= zone.id then unpen(u, old) end
    if not old or old.id ~= zone.id then pen(u, zone) end
    return {id = id, from = back, pen = old and old.id ~= zone.id and old.id or nil}
end
-- (0.118) out of whatever pen it has: a chained one left in a pen is led back and forth (DFHack zone.cpp)
function leave_pens(u)
    for _ = 1, 5 do local z = pen_of(u); if not z then return end; unpen(u, z) end
end
-- (0.118 prey) the way's door kept open while the Drop is armed, so that the animal behind it is in sight from the
-- cavern. DF opens a door for who walks through and shuts it when its timer is out (building_doorst close_timer,
-- flag closed): both are held here at every look of the watcher. Let go: shut again at once, unless someone stands in it
DOOR_TICKS = 100
function hold_door(id, open)
    local b = df.building.find(id)
    if open then
        if b.door_flags.forbidden then return false end
        reqscript('ai-util').shut_door(b, false, 'the Drop\'s bait in sight')
        b.close_timer = DOOR_TICKS
        return true
    end
    b.close_timer = 0
    if #dfhack.units.getUnitsInBox(b.x1, b.y1, b.z, b.x1, b.y1, b.z) > 0 then return false end
    reqscript('ai-util').shut_door(b, true, 'the Drop stood down')
    return true
end
function return_animal(b)
    local u = df.unit.find(b.id)
    if not u or dfhack.units.isDead(u) then return false end
    local z = pen_of(u)
    if not dfhack.units.teleport(u, xyz2pos(b.from.x, b.from.y, b.from.z)) then return false end
    if z then unpen(u, z) end
    local old = b.pen and df.building.find(b.pen)
    if old then pcall(pen, u, old) end
    return true
end

-- (0.110) the bench's facts: ready only with a bait and nobody at work in it; the armed one's name for it is
-- 'armed'. Which of these units are in the way's tunnel (nil: not read).
function bench(units)
    local r, d = D().report(), D().GAME.load()
    if r.state == 'ready' and (not r.bait or r.hatch_open or r.table_open) then r.state, r.stage = 'building', 'bait' end
    if type(d.site) == 'table' then
        local at = {}
        for _, c in ipairs(D().parts(d.site).tunnel) do at[c.x .. ',' .. c.y .. ',' .. c.z] = true end
        r.inside = {}
        for _, id in ipairs(units or {}) do
            local u = df.unit.find(id)
            if u and at[u.pos.x .. ',' .. u.pos.y .. ',' .. u.pos.z] then table.insert(r.inside, id) end
        end
        r.near = try(function() return reqscript('ai-beast-stay').approach(units, D().parts(d.site).kill[1], D().parts(d.site).bait) end)      -- (0.118)
        for _, row in ipairs(r.near or {}) do row.saw = try(function() return reqscript('ai-scenario-prey').saw(row.id) end) end      -- (0.119)
        if d.armed and d.armed.door then r.door_shut = try(function() return df.building.find(d.armed.door).door_flags.closed end) end
        r.bait_id = d.armed and type(d.armed.bait) == 'table' and d.armed.bait.id or nil
    end
    return r
end

-- == The feature ==

local function act_drop(a)
    local dry = a.dry_run == true
    if a.step == 'build' then return D().step(a, dry) end
    if a.step == 'arm' then return D().arm(dry) end
    if a.step == 'keep' then return dry and {ok = true, dry_run = true} or D().keep() end
    return {ok = false, rejected = true, error = 'drop: step is build, arm or keep'}
end

FEATURE = {
    name = 'drop',
    actions = {drop = act_drop, drop_disarm = function(a) return D().disarm(a.why, a.dry_run == true) end},
    dry_ok = {'drop', 'drop_disarm'},
    halted_ok = {'drop_disarm'},
    sections = {drop = function() return D().report() end},
    pulse = {'drop'},
    on_load = function() D().resume() end,
    on_unload = function() D().watch_stop() end,
}
