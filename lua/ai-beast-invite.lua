-- (0.105.142) The Rules' "Invite a forgotten beast (test)": one of the world's
-- own forgotten beasts (a FORGOTTEN_BEAST_<n> creature of the raws) set down
-- in the cavern beyond the AI cavern way, 8-20 tiles from its far end and on
-- the same walk area, so the cavern seal, the recall, the squads' cuts and
-- (round 2) the killing ground can be checked on a beast that comes on cue.
-- The player's yes, 29 Nov 20:47 ("just spwan one"), fort F; off by default,
-- no preset carries it, and the switch turns itself off once a beast is placed.
-- Made by ai-spawn (create-unit, else dfhack.units.create): no civ, no
-- historical figure. (0.107.1) ai-beast-stay makes it stay and attack (a beast
-- of the bench made the same way walked off the map); where that fails, one that
-- DFHack does not call a danger is made a marauder. The answer says which.
-- Never while the AI is halted, nor while a great danger is already about.
--@ module = true

local U = reqscript('ai-util')

SITE_KEY = 'ai-overseer/beast-invite'
WAY_KEY = 'ai-overseer/cavern-way'
NEAR_MIN, NEAR_MAX = 8, 20     -- tiles from the cavern way's far end

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end

-- The world's forgotten beasts by raw: {id = 'FORGOTTEN_BEAST_7', flier = bool}.
-- Non-fliers first (a flier skips the tiles a crush bridge covers); then by id.
function beast_races()
    local out = {}
    pcall(function()
        for i, c in ipairs(df.global.world.raws.creatures.all) do
            local id = c.creature_id
            if type(id) == 'string' and id:match('^FORGOTTEN_BEAST_%d+$') then
                local flier = false
                pcall(function()
                    for _, cs in ipairs(c.caste) do
                        if cs.flags.FLIER then flier = true end
                    end
                end)
                table.insert(out, {id = id, index = i, flier = flier, n = tonumber(id:match('%d+$'))})
            end
        end
    end)
    table.sort(out, function(a, b)
        if a.flier ~= b.flier then return not a.flier end
        return a.n < b.n
    end)
    return out
end

-- a great danger already on the map (alive, not caged)
local function great_about()
    local found
    pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            if not dfhack.units.isDead(u) and not u.flags1.caged and not u.flags1.chained
                    and dfhack.units.isGreatDanger(u) then
                found = u
                return
            end
        end
    end)
    return found
end

local function group(x, y, z)
    return try(function() return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end) or 0
end

-- where it goes: 8-20 tiles from the way's far end, on its walk area, a tile
-- the spawner can stand a unit on; the nearest such ring first. (0.118g) lo, hi: other tiles than 8-20
-- near (0.118, the bench): 'drop', one with the Drop's bait in its sight before any other; (0.119) none 8-20 off: the farthest nearer
-- one that has it (28 Dec: a beast 8 tiles beside a one-wide tunnel's line saw nothing). The fourth answer: does it see it
function spot(standable, lo, hi, near)
    lo, hi = lo or NEAR_MIN, hi or NEAR_MAX
    local want = near and try(function() return reqscript('ai-scenario-prey').in_sight(near) end)
    local first
    local d = U.site_get(WAY_KEY, {})
    local plan = type(d) == 'table' and d.plan or nil
    local out = type(plan) == 'table' and plan.out or nil
    if type(out) ~= 'table' or not tonumber(out.x) then
        return nil, 'no AI cavern way planned in this fort: no cavern spot to set a beast down'
    end
    local g = group(out.x, out.y, out.z)
    if g == 0 then return nil, ('the cavern way\'s far end x%d y%d z%d is not walkable'):format(out.x, out.y, out.z) end
    for r = lo, hi do
        for dx = -r, r do
            for _, dy in ipairs({-r, r}) do
                for _, p in ipairs({{out.x + dx, out.y + dy}, {out.x + dy, out.y + dx}}) do
                    local x, y = p[1], p[2]
                    if standable(x, y, out.z, false) and group(x, y, out.z) == g then
                        local at = {x = x, y = y, z = out.z}
                        if not want or want(at) then return at, nil, out, want and true or nil end
                        first = first or at
                    end
                end
            end
        end
    end
    for r = want and lo - 1 or 0, 1, -1 do
        for dx = -r, r do
            for dy = -r, r, math.abs(dx) == r and 1 or 2 * r do
                local at = {x = out.x + dx, y = out.y + dy, z = out.z}
                if standable(at.x, at.y, at.z, false) and group(at.x, at.y, at.z) == g and want(at) then return at, nil, out, true end
            end
        end
    end
    if first and want then return first, nil, out, false end
    if first then return first, nil, out end
    return nil, ('no standable cavern tile %d-%d tiles from the way\'s far end (x%d y%d z%d)'):format(
        lo, hi, out.x, out.y, out.z)
end

local function switch_off()
    pcall(function()
        local S = reqscript('ai-overseer-settings')
        local s = S.load_settings()
        if s.invite_beast then s.invite_beast = false; S.save_settings(s) end
    end)
end

function invite_beast(dry)
    local okh, halted = pcall(function() return reqscript('ai-status').is_halted() end)
    if okh and halted then
        return {ok = false, rejected = true, error = 'the AI is halted (the switch in the game): no test beast'}
    end
    local on = false
    pcall(function() on = reqscript('ai-overseer-settings').load_settings().invite_beast == true end)
    if not on and not dry then
        return {ok = false, rejected = true, error = 'the Rules\' "Invite a forgotten beast (test)" is off'}
    end
    local g = great_about()
    if g then
        local nm = try(function() return dfhack.df2utf(dfhack.units.getReadableName(g)) end) or ('unit ' .. g.id)
        return {ok = false, rejected = true, error = 'a great danger is already about (' .. nm .. '): no test beast now'}
    end
    local races = beast_races()
    if #races == 0 then return {ok = false, rejected = true, error = 'no FORGOTTEN_BEAST creature in this world\'s raws'} end
    local okm, SP = pcall(reqscript, 'ai-spawn')
    if not okm or type(SP) ~= 'table' or not SP.spawn_units then
        return {ok = false, error = 'no ai-spawn module: ' .. tostring(SP):sub(1, 120)}
    end
    local pos, why, far = spot(SP.standable)
    if not pos then return {ok = false, rejected = true, error = why} end
    local race = races[1]
    if dry then
        return {ok = true, dry_run = true, race = race.id, flier = race.flier or nil, spot = pos, way_out = far,
                choices = #races}
    end
    local made, whyn, info = SP.spawn_units{race = race.id, count = 1, pos = pos, spread = 1, civ_id = -1, flags = {}}
    info = type(info) == 'table' and info or {}
    local brief = SP.brief and SP.brief(info) or {route = info.route}
    if not made or #made == 0 then
        return {ok = false, error = ('no beast placed: ' .. tostring(whyn or 'no unit')):sub(1, 600), race = race.id,
                spawn_info = brief}
    end
    local u = df.unit.find(made[1])
    local danger = u and try(dfhack.units.isDanger, u) or false
    local great = u and try(dfhack.units.isGreatDanger, u) or false
    local marauder, stays, why_not = nil, nil, nil
    if u then
        local called, ok, way = pcall(function() return reqscript('ai-beast-stay').stay(made[1], pos) end)
        if called and ok then stays = way else why_not = tostring(called and way or ok):sub(1, 200) end
        danger = try(dfhack.units.isDanger, u) or false
    end
    if u and not danger then
        pcall(function() u.flags1.marauder = true end)
        marauder = true
        danger = try(dfhack.units.isDanger, u) or false
    end
    local name = u and try(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end) or race.id
    local rec = {tick = try(U.abs_tick) or 0, race = race.id, unit = made[1], name = name, pos = pos,
                 danger = danger, great = great, marauder = marauder, stay = stays, route = info.route}
    U.site_put(SITE_KEY, rec)
    switch_off()
    return {ok = true, race = race.id, flier = race.flier or nil, unit = made[1], name = name, spot = pos,
            way_out = far, danger = danger, great = great, marauder = marauder, stay = stays, stay_error = why_not,
            route = info.route,
            spawn_info = brief}
end

