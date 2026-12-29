-- ai-feat-alarm: what became of the enemies that raised the civilian alarm,
-- and the indoor food and drink work the alarm's burrow leaves out.
--
-- The alarm stayed up 600 real seconds after its enemy was dead (5 Dec: 28-52
-- game days, 30 times). The report's threats rows can't say why an enemy is
-- no longer listed (dead, caged, gone, or only out of sight), so the brain
-- names the ids (alarm_watch) and the section alarm_foes answers for each:
--   dead     DF calls it dead
--   caged    alive and caged or chained
--   left     off the map (flags1.inactive, not still to come; or taken from the
--            game's lists right after it was seen at the map's edge: ai-last-seen)
--   here     alive and on the map, seen or hidden
--   unknown  not found, or a flag could not be read: never "gone"
-- and `lurk`: hostile creatures on the upper levels the player can't see.
-- lurk_unread: the list could not be read whole (the brain then waits).
--
-- alarm_work_in puts into the AI shelter's burrow the indoor stills, kitchens
-- and stockpiles that fill_shelter left out only for standing near an open
-- entrance; never a tile under the sky (evil weather, and the way there), nor one with a live enemy within `clear` tiles of it, never while the shelter
-- is picked away from a danger. The next refresh of the shelter drops them.
-- With `smithy` (a soldier has no weapon) the forges, smelters and wood furnaces too (0.109).
--@ module = true

PART_VERSION = '0.110.0'

WATCH = WATCH or {}              -- the ids asked for (kept across commands)
WATCH_MAX = 40
WORK_TILES = 1500                -- tiles added a call at most
WORK_CLEAR = 40                  -- no live enemy this near a tile (a level counts 3)

local function is(fn, u)
    local ok, v = pcall(fn, u)
    if not ok or type(v) ~= 'boolean' then return nil end      -- no answer is not "no"
    return v
end

-- caged or chained; nil when either flag is unread
local function contained(u)
    local caged = is(function(x) return x.flags1.caged end, u)
    local chained = is(function(x) return x.flags1.chained end, u)
    if caged == nil or chained == nil then return nil end
    return caged or chained
end

-- one enemy's state; anything unread is 'unknown'
function fate(id)
    local ok, u = pcall(df.unit.find, id)
    if not ok then return 'unknown' end
    if not u then
        -- (0.106.3) DF drops a unit nobody's history knows once it has walked off
        local okg, why = pcall(function() return reqscript('ai-last-seen').gone(id) end)
        return okg and why or 'unknown'
    end
    local dead = is(dfhack.units.isDead, u)
    if dead == nil then return 'unknown' end
    if dead then return 'dead' end
    local held = contained(u)
    local gone = is(function(x) return x.flags1.inactive end, u)
    local coming = is(function(x) return x.flags1.incoming end, u)
    if held == nil or gone == nil or coming == nil or coming then return 'unknown' end
    if gone then return 'left' end
    return held and 'caged' or 'here'
end

local function units()
    return reqscript('ai-util').report_units()
end

-- a live, free, dangerous creature on the map (a citizen gone berserk or
-- changed too); nil when it can't be told
local function live_enemy(u)
    local active, dead = is(dfhack.units.isActive, u), is(dfhack.units.isDead, u)
    if active == false or dead then return false end
    local danger = is(dfhack.units.isDanger, u)
    if danger == false then return false end
    local held = contained(u)
    if held then return false end
    if active == nil or dead == nil or danger == nil or held == nil then return nil end
    return true
end

-- the layer's name; nil when it can't be told
function layer_of(u)
    local ok, l = pcall(function()
        local B = reqscript('ai-bridge')
        return B.REPORT_PART_LOCALS.layer_at({x = u.pos.x, y = u.pos.y, z = u.pos.z}, B.get_layers())
    end)
    return ok and l or nil
end

function foes()
    local out = {watch = {}, n = 0}
    for _, id in ipairs(WATCH) do
        out.watch[tostring(id)] = fate(id)
        out.n = out.n + 1
    end
    pcall(function() out.held = reqscript('ai-held-watch').sig() end)      -- (0.119 n5)
    out.lurk = 0          -- (0.111) looked for with nobody watched too: with the alarm down the gates' lift took "not looked" for none
    local ok = pcall(function()
        for _, u in ipairs(units()) do
            local hidden = is(dfhack.units.isHidden, u)
            if hidden ~= false then
                local e = live_enemy(u)
                if e == nil or (e and hidden == nil) then
                    out.lurk_unread = true
                elseif e then
                    local l = layer_of(u)
                    if l == nil or l == 'upper_levels' then out.lurk = out.lurk + 1 end
                end
            end
        end
    end)
    if not ok then out.lurk_unread = true end
    return out
end

function watch(a)
    if type(a.ids) ~= 'table' or #a.ids > WATCH_MAX then
        return {ok = false, rejected = true, error = ('alarm_watch needs ids, %d at most'):format(WATCH_MAX)}
    end
    local ids = {}
    for _, v in ipairs(a.ids) do
        local n = math.tointeger(tonumber(v))
        if not n or n < 0 then return {ok = false, rejected = true, error = 'alarm_watch: an id is not a unit id'} end
        table.insert(ids, n)
    end
    local held, why
    if a.held ~= nil then
        held, why = reqscript('ai-held-watch').read(a.held)
        if not held then return {ok = false, rejected = true, error = 'alarm_watch: ' .. why} end
    end
    if not a.dry_run then
        WATCH = ids
        pcall(function() reqscript('ai-held-watch').set(held and ids, held) end)
        pcall(function() reqscript('ai-last-seen').follow(ids) end)
    end
    local w = {}
    for _, id in ipairs(ids) do w[tostring(id)] = fate(id) end
    return {ok = true, watching = #ids, watch = w, dry_run = a.dry_run or nil}
end

-- every live enemy's place, hidden ones too; nil when the list is not whole
local function enemy_spots()
    local out = {}
    local ok = pcall(function()
        for _, u in ipairs(units()) do
            local e = live_enemy(u)
            if e == nil then error('unread') end
            if e then table.insert(out, {x = u.pos.x, y = u.pos.y, z = u.pos.z}) end
        end
    end)
    return ok and out or nil
end

local function shelter()
    local S = reqscript('ai-society')
    local b = S.find_burrow(S.SHELTER_NAME)
    if not b then return nil end
    local idx = df.global.plotinfo.alerts.civ_alert_idx
    if type(idx) ~= 'number' or idx == 0 then return nil end
    for _, id in ipairs(df.global.plotinfo.alerts.list[idx].burrows) do
        if id == b.id then return b end
    end
    return nil
end

function work_in(a)
    local clear = math.max(12, math.min(200, tonumber(a.clear) or WORK_CLEAR))
    local okb, b = pcall(shelter)
    if not okb or not b then
        return {ok = false, rejected = true, error = 'the alarm is not up, or its burrow is not the AI shelter'}
    end
    local okp, picked = pcall(function() return reqscript('ai-shelter-plan').pick_levels() end)
    if not okp then return {ok = false, error = 'the shelter plan could not be read'} end
    if picked then return {ok = false, rejected = true, error = 'the shelter is drawn away from a danger'} end
    local spots = enemy_spots()
    if not spots then return {ok = false, error = 'the creatures on the map could not be read'} end
    local groups, any = {}, false
    for _, u in ipairs(reqscript('ai-util').report_citizens()) do
        local okg, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(u.pos.x, u.pos.y, u.pos.z))
        if okg and type(g) == 'number' and g ~= 0 then groups[g] = true; any = true end
    end
    if not any then return {ok = false, error = "the citizens' ground could not be read"} end

    local r = {ok = true, added = 0, already = 0, near_enemy = 0, outside = 0, stills = 0, kitchens = 0, piles = 0,
               dry_run = a.dry_run or nil}
    local function safe(x, y, z)
        for _, p in ipairs(spots) do
            if math.max(math.abs(p.x - x), math.abs(p.y - y)) + 3 * math.abs(p.z - z) <= clear then return false end
        end
        return true
    end
    -- one tile; true when it is in the burrow afterwards
    local function put(x, y, z)
        if r.added >= WORK_TILES then return false end
        local pos = xyz2pos(x, y, z)
        local okf, d = pcall(dfhack.maps.getTileFlags, pos)
        if not okf or not d or d.hidden then return false end
        if d.outside ~= false then r.outside = r.outside + 1; return false end
        local oki, inside = pcall(dfhack.burrows.isAssignedTile, b, pos)
        if oki and inside then r.already = r.already + 1; return true end
        if not safe(x, y, z) then r.near_enemy = r.near_enemy + 1; return false end
        if not a.dry_run and not pcall(dfhack.burrows.setAssignedTile, b, pos, true) then return false end
        r.added = r.added + 1
        return true
    end
    local function walkable(x, y, z)
        local okg, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z))
        return okg and groups[g] == true
    end
    local function building(bl, pad)
        local n = 0
        for x = bl.x1 - pad, bl.x2 + pad do
            for y = bl.y1 - pad, bl.y2 + pad do
                local mine = pad > 0 or dfhack.buildings.containsTile(bl, x, y)
                if mine and walkable(x, y, bl.z) and put(x, y, bl.z) then n = n + 1 end
            end
        end
        return n > 0
    end
    -- the Deep mine's depot hall is open to the wagons: the piles in it stay out
    -- (0.109) the hall itself, not its whole level: most forts have one now, a level or three down
    local hall
    pcall(function() hall = reqscript('ai-builder').deep_depot_data().hall end)
    local function in_hall(bl)
        return type(hall) == 'table' and bl.z == hall.z and bl.x1 <= hall.x2 and bl.x2 >= hall.x1
            and bl.y1 <= hall.y2 and bl.y2 >= hall.y1
    end
    local okw, werr = pcall(function()
        for _, bl in ipairs(df.global.world.buildings.all) do
            local t = bl:getType()
            if t == df.building_type.Workshop then
                local what = df.workshop_type[bl.type]
                if (what == 'Still' or what == 'Kitchen') and building(bl, 1) then
                    local k = what == 'Still' and 'stills' or 'kitchens'
                    r[k] = r[k] + 1
                elseif a.smithy == true and (what == 'MetalsmithsForge' or what == 'MagmaForge') and building(bl, 1) then
                    r.forges = (r.forges or 0) + 1
                end
            elseif a.smithy == true and t == df.building_type.Furnace then
                -- (their bars and their charcoal)
                local what = df.furnace_type[bl.type]
                if what == 'Smelter' or what == 'MagmaSmelter' or what == 'WoodFurnace' then building(bl, 1) end
            elseif t == df.building_type.Stockpile and not in_hall(bl) and building(bl, 0) then
                r.piles = r.piles + 1
            end
        end
    end)
    if not okw then r.ok, r.error = false, 'the buildings: ' .. tostring(werr):sub(1, 120) end
    return r
end

FEATURE = {
    name = 'alarm',
    actions = {alarm_watch = watch, alarm_work_in = work_in},
    dry_ok = {'alarm_watch', 'alarm_work_in'},
    sections = {alarm_foes = function() return foes() end},
    pulse = {'alarm_foes'},
    on_unload = function()
        WATCH = {}
        pcall(function() reqscript('ai-held-watch').set() end)
        pcall(function() reqscript('ai-last-seen').clear() end)
    end,
}
