-- ai-lurkers (0.111): who hides among the dwarves, or creeps up to them: what the thieves' rule asks about a
-- thief in sight, and a vampire sent away followed until he is off the map.
--
-- Game of 25 Dec 2026 (0.110, twice). Inod, tavern keeper and vampire, was sent away as DFHack's emigration
-- does; DF said "has abandoned the settlement"; twenty days later he performed in the tavern. No citizen any
-- more, he was in no list of the AI's: no cell, no second try, and the alarm up seven days for "the walking dead".
-- `emigration` leaves the posts of a location with their holder (occupations), so he is freed of them first now;
-- whether that alone lets him go no game has shown, so each step after is looked at in the next report.
--
-- thief_facts(row, u)   onto a thief's row: civ_near (tiles to the nearest civilian: no soldier), squads
--                       {{id, tiles}} (each squad's nearest soldier, 3 tiles a level)
-- office(u)             does he hold a noble's or the fort's office (emigration leaves those too)
-- ready(u)              before he is sent: nil, or why he can't be; his posts and his squad left
-- sent(u)               sent now: followed from here on
-- leaving(name_of)      those sent and still here: {{id, name, ticks (since), step, step_ticks, x, y, z}}
-- kept(id)              was he taken back in, to be locked in a cell (never sent again)
-- step(a, dry)          {unit_id, step}: walk (posts off, told to go again), edge (set down on the nearest tile of
--                       the map's edge he can walk to, as ai-recovery does with a stuck merchant), take_back (a
--                       citizen again, DFHack's makeown: only such a one can be given a cell)
-- (0.112) Game 3, 25 Dec 2026, twice: sent, told again, set down at the edge: he was in the tavern again each time, his
-- posts long off him. DF has no word of why; `flags2.visitor`, which emigration sets, makes a tavern's guest of him, so
-- walk and edge now take it off (a stranger with `forest` alone "just tries to leave": df-structures). `was` says
-- what he carried. Taken back and locked in a jail cell he stood in it to the end, and DF walked out of it all the
-- while (92 of 92 citizens in one walk group, no unlock of ours): a locked door is no wall. So he goes behind rock:
-- wall_in(u)            into a spare walled cell of the werebeasts' (ai-feat-weres: two tiles of rock, a built wall, DF's
--                       walk map parted), never one the cursed may need: its key, or nil and why
-- walled(u)             a vampire whose cell is such a vault: he stays (asked by the weres' watcher and vault_rescue)
-- in_wall(u)            he stands in it now, and it is shut; wall_out(u): let out
-- apart(u)              does DF's walk map part his tile from the fort? true, false, nil: not read
-- Only a vampire this file sent is ever sent on or taken back. Nobody is killed here.
--@ module = true

local U = reqscript('ai-util')

KEY = 'ai-overseer/expelled'
STEPS = {walk = true, edge = true, take_back = true}
FORGET = 403200               -- a year after he went, the record goes

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function now() return U.now_tick(0) end
local function load_state()
    local d = U.site_get(KEY, {})
    d.who = type(d.who) == 'table' and d.who or {}
    return d
end
local function save(d) U.site_put(KEY, d) end
local function gap(p, q) return math.max(math.abs(p.x - q.x), math.abs(p.y - q.y)) + 3 * math.abs(p.z - q.z) end

-- --- the thief ------------------------------------------------------------------------

function thief_facts(row, u)
    local civ, by = nil, {}
    for _, c in ipairs(dfhack.units.getCitizens(true)) do
        local d, sq = gap(c.pos, u.pos), c.military.squad_id
        if sq == -1 then
            civ = math.min(civ or d, d)
        else
            by[sq] = math.min(by[sq] or d, d)
        end
    end
    local list = {}
    for id, d in pairs(by) do table.insert(list, {id = id, tiles = d}) end
    table.sort(list, function(a, b) return a.tiles < b.tiles or a.tiles == b.tiles and a.id < b.id end)
    row.civ_near, row.squads = civ, list
end

-- --- the vampire ------------------------------------------------------------------------

function office(u)
    local list = try(dfhack.units.getNoblePositions, u)
    return type(list) == 'table' and #list > 0
end

-- a location's posts (tavern keeper, performer, doctor...) left by him: how many. As ai-society's vacate_post
local function posts_off(u)
    local n = 0
    for i = #u.occupations - 1, 0, -1 do
        local o = u.occupations[i]
        o.histfig_id, o.unit_id = -1, -1
        u.occupations:erase(i)
        n = n + 1
    end
    return n
end

local function free_him(u)
    local n = try(posts_off, u)
    if (try(function() return u.military.squad_id end) or -1) ~= -1 then pcall(dfhack.military.removeFromSquad, u.id) end
    return n
end

function ready(u)
    if office(u) then return 'he holds an office of the fort, which would go with him: locked in a cell instead' end
    if kept(u.id) then return 'he was sent away once and did not go: locked in a cell instead' end
    free_him(u)
end

function sent(u)
    local d = load_state()
    d.who[tostring(u.id)] = {tick = now()}
    save(d)
end

function kept(id)
    local r = load_state().who[tostring(id)]
    return type(r) == 'table' and r.step == 'take_back'
end

local function here(u) return u ~= nil and dfhack.units.isActive(u) and not dfhack.units.isDead(u) end

function leaving(name_of)
    local d, out, t, changed = load_state(), {}, now(), false
    for uid, r in pairs(d.who) do
        local u = df.unit.find(tonumber(uid))
        if type(r) ~= 'table' or t - (tonumber(r.tick) or 0) > FORGET and not here(u) or u and dfhack.units.isDead(u) then
            d.who[uid], changed = nil, true
        elseif here(u) and not dfhack.units.isCitizen(u, true) then
            table.insert(out, {id = u.id, name = name_of(u), ticks = t - r.tick, step = r.step, no_edge = r.no_edge,
                               step_ticks = r.step_tick and t - r.step_tick or nil, x = u.pos.x, y = u.pos.y, z = u.pos.z})
        end
    end
    if changed then save(d) end
    table.sort(out, function(a, b) return a.id < b.id end)
    return out
end

local function told_to_go(u)
    pcall(function() u.flags1.forest = true end)
    pcall(function() u.flags2.visitor = false end)
    pcall(function() u.animal.leave_countdown = 2 end)
end

local function edge_of(u)
    local R, m = reqscript('ai-recovery'), df.global.world.map
    local p = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    local g = R.edge_group_at(p.x, p.y, p.z)
    if g == 0 then return nil end
    return R.edge_tile_near(m.x_count, m.y_count, 0, m.z_count - 1, R.edge_group_at, p, g, {})
end

function step(a, dry)
    if not STEPS[a.step or ''] then return reject('expel_dwarf: step walk, edge or take_back') end
    local id = math.tointeger(tonumber(a.unit_id))
    local d, u = load_state(), id and df.unit.find(id)
    local r = id and d.who[tostring(id)]
    if type(r) ~= 'table' then return reject('nobody of that id was sent away') end
    if not here(u) then return {ok = false, rejected = true, gone = true, error = 'he is off the map already'} end
    if dfhack.units.isCitizen(u, true) or not dfhack.units.isBloodsucker(u) then return reject('no vampire sent away is here by that id') end
    if u.flags1.caged or u.flags1.chained then return reject('he is held') end
    local out = {ok = true, unit_id = id, step = a.step, dry_run = dry or nil}
    out.was = {x = u.pos.x, y = u.pos.y, z = u.pos.z, forest = try(function() return u.flags1.forest end),
               visitor = try(function() return u.flags2.visitor end), countdown = try(function() return u.animal.leave_countdown end),
               goal = try(function() return df.unit_path_goal[u.path.goal] end)}
    if a.step == 'edge' then
        local spot = edge_of(u)
        if not spot then
            -- (behind shut gates: the step counts as tried, or he would be asked for it for good and never taken back)
            if not dry then r.step, r.step_tick, r.no_edge = 'edge', now(), true; save(d) end
            return reject('no tile of the map\'s edge he can walk to')
        end
        out.spot = {x = spot.x, y = spot.y, z = spot.z}
        if dry then return out end
        free_him(u)
        pcall(function() U.drop_job(u, true) end)
        if try(dfhack.units.teleport, u, xyz2pos(spot.x, spot.y, spot.z)) ~= true then return {ok = false, error = 'the move was refused'} end
        told_to_go(u)
    elseif dry then return out
    elseif a.step == 'walk' then
        out.posts = free_him(u)
        told_to_go(u)
    else
        local ok, err = pcall(function() reqscript('makeown').make_own(u) end)
        pcall(function() u.animal.leave_countdown = 0 end)
        if dfhack.units.isCitizen(u, true) ~= true then
            return {ok = false, error = 'he does not read as a citizen again' .. (ok and '' or ': ' .. tostring(err):sub(1, 120))}
        end
    end
    r.step, r.step_tick = a.step, now()
    save(d)
    return out
end

-- --- behind rock (0.112) ------------------------------------------------------------------

local function V() return reqscript('ai-feat-weres') end

function walled(u)
    if dfhack.units.isBloodsucker(u) ~= true then return false end
    local c = reqscript('ai-killers').state().cells[tostring(u.id)]
    return type(c) == 'table' and c.kind == 'vault'
end

function in_wall(u) return V().holds(u.id, u) == true end

-- a ready one nobody stands in or is on record for; one is left over for each cursed citizen, and one more
function wall_in(u)
    local W = V()
    if W.GAME.halted() or not W.GAME.allowed() then return nil, 'halted, or the walled cells are off' end
    local why = W.not_now(u)
    if why then return nil, why end
    local d, used, free, cursed = W.load_state(), {}, {}, 0
    for uid, r in pairs(d.inside) do
        if uid == tostring(u.id) and W.holds(uid, u) then return r.key end
        used[r.key] = true
    end
    for key, v in pairs(d.vaults) do
        if v.phase == 'ready' and not used[key] and W.key_shut(key) and not W.GAME.occupied(v) then
            table.insert(free, {key = key, far = gap(u.pos, v)})
        end
    end
    for _, c in ipairs(W.GAME.citizens()) do
        if W.cursed(c) and not d.inside[tostring(c.id)] then cursed = cursed + 1 end
    end
    if #free <= (cursed > 0 and cursed + 1 or 0) then return nil, ('no walled cell to spare (%d free, %d cursed)'):format(#free, cursed) end
    table.sort(free, function(a, b) return a.far < b.far or a.far == b.far and a.key < b.key end)
    local ok, err = W.enter(d, tostring(u.id), u, free[1].key, {}, W.GAME.tick(), true)
    if ok and not in_wall(u) then return nil, 'moved, but not shut in' end
    if ok then return free[1].key end
    return nil, err
end

function wall_out(u)
    local W = V()
    local d, uid = W.load_state(), tostring(u.id)
    if not d.inside[uid] then return true end
    local ok = W.let_out(d, uid, 'no longer kept', W.GAME.tick())
    W.save_state(d)
    return ok
end

local function group(p)
    local g = try(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z))
    return g ~= 0 and g or nil
end

function apart(u)
    local own = group(u.pos)
    if not own then return nil end
    local n, most, main = {}, 0, nil
    for _, c in ipairs(dfhack.units.getCitizens(true)) do
        local g = c.id ~= u.id and group(c.pos)
        if g then
            n[g] = (n[g] or 0) + 1
            if n[g] > most then most, main = n[g], g end
        end
    end
    if not main then return nil end
    return own ~= main
end
