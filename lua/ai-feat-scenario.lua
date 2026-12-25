-- (0.105.152 f106) The scenario bench's half in the game (brain/scenario_bench.py):
-- a danger staged on a MARKED TEST COPY, and the facts of how it went.
--
--   ai-feat-scenario {"op":"goblins","run":"<run id>","args":{"count":5}}
--
-- Run as a command of its own, never through the bridge's ACTIONS: neither
-- the planner nor the strategist can name a staging as an action. Every op
-- but `check` (which only reads) refuses unless, in that same call, the save
-- loaded is a copy the bench made: its folder holds ai-scenario.json naming
-- that very folder and the run id asked with (a real save has no such file, and
-- the file copied into another folder names the wrong one), and its site data
-- carries a run mark (ai-overseer/run, brain/scenario_mark.py). The staging ops
-- refuse while the AI is halted too. Each staging op
-- reads back that the thing exists before it says ok; "dry":true says what it
-- would do and changes nothing.
--
-- Staging: STAGE below. Reading: check, watch, fate. guard: DF's own autosave off in
-- memory for this game (it writes over the other saves' "autosave N").
--@ module = true
PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

RUN_KEY = 'ai-overseer/run'
COPY_FILE = 'ai-scenario.json'         -- brain/scenario_mark.py writes it into each copy it makes
STAGED_KEY = 'ai-overseer/scenario'
SURFACE_MIN, SURFACE_MAX = 30, 90      -- tiles from the depot: the surface dangers
EDGE_KEEP = {30, 15}                   -- ...and from the map's edge: the first that has a spot (one 5 from it walked off)
MOOD_TYPES = {fey = 'Fey', secretive = 'Secretive', possessed = 'Possessed', fell = 'Fell', macabre = 'Macabre'}
MOOD_SKILLS = {}
for w in ([[miner carpenter engraver mason stonecutter stonecarver tanner weaver clothier weaponsmith
            armorsmith metalsmith gemcutter gemsetter woodcrafter stonecrafter metalcrafter glassmaker
            leatherworker bonecarver bowyer mechanic]]):gmatch('%a+') do MOOD_SKILLS[w] = true end

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end

local function reject(why, more)
    local r = {ok = false, rejected = true, error = why}
    for k, v in pairs(more or {}) do r[k] = v end
    return r
end

local function plain_name(u)
    -- (plain letters only: the console between the game and Python can't carry the rest)
    local n = try(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end) or ('unit ' .. tostring(u.id))
    return (tostring(n):gsub('[\128-\255]+', '?'))
end

-- --- the mark --------------------------------------------------------------

-- the run id in the save's site data (it goes with a copy of a marked copy too)
function site_mark()
    local ok, d = pcall(dfhack.persistent.getSiteData, RUN_KEY, {})
    return ok and type(d) == 'table' and type(d.id) == 'string' and d.id ~= '' and d.id or nil
end

-- the run id of the copy whose folder is loaded now, or nil: bound to the folder
function run_mark()
    if not site_mark() then return nil end
    return try(function()
        local f = io.open(dfhack.getSavePath() .. '/' .. COPY_FILE, 'r')
        if not f then return nil end
        local text = f:read('*a')
        f:close()
        local d = require('json').decode(text)
        if d.copy ~= df.global.world.cur_savegame.save_dir then return nil end
        return type(d.run_id) == 'string' and d.run_id ~= '' and d.run_id or nil
    end)
end

-- why this fort may not be staged on, or nil
function unmarked(run)
    if not dfhack.isMapLoaded() then return 'no fort is loaded' end
    local m = run_mark()
    if not m then return 'this fort carries no scenario mark: nothing is staged on it' end
    if type(run) ~= 'string' or run == '' then return 'no run id given' end
    if m ~= run then return ('this fort is marked as run %s, not %s'):format(m, run) end
end

local function halted()
    -- (unknown is unsafe: a halt that can't be read counts as halted)
    local ok, h = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or h ~= false
end

-- --- reading ---------------------------------------------------------------

local function outside(p)
    local f = try(dfhack.maps.getTileFlags, p.x, p.y, p.z)
    if not f then return nil end
    return f.outside == true
end

local function group(p) return try(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z)) end   -- (nil: not read)

local function gates() return try(function() return reqscript('ai-gates') end) end

local function interior_group()
    local G = gates()
    local i = G and try(function() return G.fort_interior() end)
    return type(i) == 'table' and i.group or nil
end

local function were_cursed(u)
    return try(function() return reqscript('ai-threats').were_cursed(u) end)
end

-- in the beast's form now (ai-threats' own test)
local function changed(u)
    return try(function() return u.enemy.normal_race ~= -1 and u.enemy.normal_race ~= u.race end)
end

local function piece_shut(g)
    local b = df.building.find(g.id)
    if not b then return nil end
    if g.kind == 'bridge' then return try(function() return b.gate_flags.raised end) end
    if g.lever_driven then return try(function() return b.door_flags.closed end) end
    return try(function() return b.door_flags.forbidden end)
end

-- each entrance with a gate: {id, kind, shut = true|false|nil (not read)}
local function entrances()
    local G = gates()
    local GT = G and G.GATES
    if type(GT) ~= 'table' or not GT.scanned then return nil end
    local out = {}
    for _, e in ipairs(GT.entrances or {}) do
        if #(e.equipment or {}) > 0 then
            local shut = true
            for _, g in ipairs(e.equipment) do
                local s = piece_shut(g)
                if s == nil then shut = nil break end
                if s == false then shut = false end
            end
            for _, g in ipairs(e.outer or {}) do if piece_shut(g) == true then shut = true end end
            local row = {id = e.id, kind = e.kind, shut = shut}
            if shut == nil then row.unread = true end
            table.insert(out, row)
        end
    end
    return out
end

local function last_seen() return try(reqscript, 'ai-last-seen') end

-- (0.107.1) how a staged beast is kept here: the way, the times it was set back, its goals and flags
local function stay_facts(id) return try(function() return reqscript('ai-beast-stay').facts(id) end) end

-- what DF's own berserk dwarf and a staged one can be held side by side by
local function standing(u)
    local un = dfhack.units
    local ok, was = pcall(function() return reqscript('ai-berserk').was_own(u) end)
    return {member = try(un.isOwnGroup, u), former = ok and was == true, civ = try(un.isOwnCiv, u), sane = try(un.isSane, u),
            offices = try(function() return #un.getNoblePositions(u) end) or 0, danger = try(un.isDanger, u),
            has_mood = try(function() return u.flags1.has_mood end), visiting = try(un.isVisiting, u)}
end

local function unit_row(id, ig)
    local u = df.unit.find(id)
    if not u then
        -- (0.106.3) DF drops a stranger that walked off: ai-last-seen saw it at the edge
        local L = last_seen()
        local why = L and try(L.gone, id)
        return {id = id, found = false, dead = why == 'dead' or nil, left = why == 'left' or nil, last = L and try(L.last, id), stay = stay_facts(id)}
    end
    local dead = try(dfhack.units.isDead, u)
    local row = {id = id, found = true, dead = dead, active = try(dfhack.units.isActive, u),
                 name = plain_name(u), hidden = try(dfhack.units.isHidden, u), danger = try(dfhack.units.isDanger, u),
                 held = try(function() return u.flags1.caged or u.flags1.chained end),
                 citizen = try(dfhack.units.isCitizen, u), cursed = were_cursed(u), changed = changed(u)}
    pcall(function() row.pos = {x = u.pos.x, y = u.pos.y, z = u.pos.z} end)
    if not dead and row.pos then
        row.outside = outside(row.pos)
        local g = group(row.pos)
        if g and g > 0 and ig and ig > 0 then row.reach = g == ig end      -- (else unknown)
    end
    row.stay = stay_facts(id)
    pcall(function()
        row.has_mood = u.flags1.has_mood
        row.mood = u.mood >= 0 and tostring(df.mood_type[u.mood]) or 'None'
        row.sane = dfhack.units.isSane(u)
    end)
    if row.sane == false then row.standing = standing(u) end
    return row
end

-- (0.106.4) when the alarm first sounded after a staging, by the game's clock: the bench
-- looks only every few seconds (300 ticks and more at full speed) and called one late
ALARM = ALARM or {}
ALARM_LOOK, ALARM_LOOKS = 20, 1200         -- ticks between looks; how many (20 days)
local function alarm_on() return try(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end) end
local function mark_alarm()
    local token = {}
    ALARM = {token = token}
    if alarm_on() ~= false then return end                  -- up already, or unread: no first moment to give
    local left = ALARM_LOOKS
    local function look()
        if ALARM.token ~= token or ALARM.year then return end
        if alarm_on() then ALARM.year, ALARM.tick = df.global.cur_year, df.global.cur_year_tick return end
        left = left - 1
        if left > 0 then pcall(dfhack.timeout, ALARM_LOOK, 'ticks', look) end
    end
    pcall(dfhack.timeout, ALARM_LOOK, 'ticks', look)
end

-- (0.107.1) more facts, for the second set of rules (brain/scenario_rules.py); each
-- one nil when it can't be read, never 0 or "none"

-- units (not stacks) of these item lists the fort can use: DF's own lists and flags
STOCK = {drink = {'DRINK'}, food = {'FOOD', 'MEAT', 'FISH', 'CHEESE', 'PLANT'}}
local function usable(it)
    local f = it.flags
    return not (f.forbid or f.dump or f.garbage_collect or f.removed or f.trader or f.rotten or f.hostile or f.in_building)
end
local function stock(kind)
    return try(function()
        local n = 0
        for _, name in ipairs(STOCK[kind]) do
            for _, it in ipairs(df.global.world.items.other[name]) do
                if usable(it) then n = n + it:getStackSize() end
            end
        end
        return n
    end)
end

-- which of these units a kill order of the fort's squads names
local function ordered(units)
    return try(function()
        local want, out = {}, {}
        for _, id in ipairs(units or {}) do want[id] = true end
        for _, sid in ipairs(U.fort_entity().squads) do
            for _, o in ipairs(df.squad.find(sid).orders) do
                if df.squad_order_kill_listst:is_instance(o) then
                    for _, id in ipairs(o.units) do if want[id] then table.insert(out, id) end end
                end
            end
        end
        return out
    end)
end

local function depot_built()
    for _, b in ipairs(df.global.world.buildings.other.TRADE_DEPOT) do
        if b:getBuildStage() >= b:getMaxBuildStage() then return b end
    end
end

-- the home civilisation's caravan: {state = 'None'|'Approaching'|'AtDepot'|'Leaving'|'Stuck',
-- time_left, depot_goods = the fort's own goods standing in the depot}
local function caravan_now()
    return try(function()
        local civ, best = df.global.plotinfo.civ_id, nil
        local rank = {None = 0, Stuck = 1, Leaving = 2, Approaching = 3, AtDepot = 4}
        for _, c in ipairs(df.global.plotinfo.caravans) do
            if c.entity == civ and not c.flags.tribute then
                local s = tostring(df.caravan_state.T_trade_state[c.trade_state])
                if not best or (rank[s] or 0) > (rank[best.state] or 0) then best = {state = s, time_left = c.time_remaining} end
            end
        end
        best = best or {state = 'None'}
        local dep = depot_built()
        if dep then
            best.depot_goods = 0
            for _, ci in ipairs(dep.contained_items) do
                if ci.use_mode == df.building_item_role_type.TEMP and not ci.item.flags.trader then
                    best.depot_goods = best.depot_goods + 1
                end
            end
        end
        return best
    end)
end

-- (0.109) the bait room, and who of these is in it (nil: not read)
local function bait_facts(units) return try(function() return reqscript('ai-bait').bench(units) end) end
local function ambush_facts(units) return try(function() return reqscript('ai-ambush').bench(units) end) end

-- (0.111) below the ground and not on the fort's own walk area: a cavern's beast behind the seals, which `tidy` leaves too
local function walled_off(u, ig)
    if not ig or ig <= 0 or outside(u.pos) ~= false then return false end
    local g = group(u.pos)
    return g ~= nil and g > 0 and g ~= ig
end

-- the facts of this moment. units: the staged ones to follow (ids)
function watch(units)
    local ig = interior_group()
    local G = gates()
    local GT = G and G.GATES
    local inside = type(GT) == 'table' and GT.scanned and GT.inside or nil
    local out = {ok = true, year = df.global.cur_year, tick = df.global.cur_year_tick,
                 paused = df.global.pause_state, halted = halted(),
                 phase = try(function() return df.global.world.world_data.moon_phase end),
                 alarm = alarm_on(), alarm_at = ALARM.year and {year = ALARM.year, tick = ALARM.tick} or nil,
                 artifacts = try(function() return #df.global.world.artifacts.all end),
                 citizens = {}, soldiers = {}, outside = {}, cursed = {}, changed = {}, staged = {}, dangers = {},
                 entrances = entrances()}
    if inside then out.beyond = {} end
    out.stock = {drink = stock('drink'), food = stock('food')}      -- (0.107.1)
    out.caravan, out.ordered = caravan_now(), ordered(units)
    out.bait = bait_facts(units)                                     -- (0.109)
    out.ambush = ambush_facts(units)
    out.defence_works = try(function() return reqscript('ai-defence-works').bench() end)       -- (0.111)
    out.drop = try(function() return reqscript('ai-feat-drop').bench(units) end)               -- (0.110)
    out.choke = try(function() return reqscript('ai-choke').report() end)
    for k, v in pairs(try(function() return reqscript('ai-scenario-scenes').bench() end) or {}) do out[k] = v end      -- (0.111)
    out.cavern_way = try(function() return reqscript('ai-cavern-open').bench() end)
    out.hunt = try(function()                                        -- (0.109) ai-berserk's own log and rows
        local r = reqscript('ai-berserk').report()
        if #r.log > 0 or #r.rows > 0 then return {log = r.log, rows = r.rows, loose = r.loose} end
    end)
    if ig and ig > 0 then out.cut_off = {} end
    local mine, unread = {}, false
    for _, id in ipairs(units or {}) do
        mine[id] = true
        table.insert(out.staged, unit_row(id, ig))
    end
    for _, u in ipairs(dfhack.units.getCitizens(true, true)) do      -- (no residents; the insane too)
        table.insert(out.citizens, u.id)
        if try(function() return u.military.squad_id ~= -1 end) then table.insert(out.soldiers, u.id) end
        local p = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
        local at = outside(p)
        local sky = at ~= false                          -- (unread: not inside)
        unread = unread or at == nil
        if sky then table.insert(out.outside, u.id) end
        -- (0.107.1) outside, on ground with no way in now
        if at and out.cut_off then
            local g = group(p)
            if g and g > 0 and g ~= ig then table.insert(out.cut_off, u.id) end
        end
        -- below the ground, past the fort's own gates: a cavern, a dig broken through
        if inside and not sky and not inside[G.key(p.x, p.y, p.z)] then table.insert(out.beyond, u.id) end
        local ch = changed(u)
        if ch then table.insert(out.changed, u.id) end
        if ch or were_cursed(u) then table.insert(out.cursed, u.id) end
    end
    if unread then out.beyond = nil end           -- (who is below can't be told)
    -- a changed citizen may stop reading as a citizen: found among the active
    local listed = {}
    for _, id in ipairs(out.citizens) do listed[id] = true end
    for _, u in ipairs(df.global.world.units.active) do
        if not listed[u.id] and not try(dfhack.units.isDead, u) then
            if changed(u) and try(dfhack.units.isOwnCiv, u) and try(dfhack.units.isOwnGroup, u) then
                table.insert(out.citizens, u.id)
                table.insert(out.changed, u.id)
                table.insert(out.cursed, u.id)
            elseif not mine[u.id] and try(dfhack.units.isActive, u) and try(dfhack.units.isDanger, u)
                    and not try(function() return u.flags1.caged or u.flags1.chained end)
                    and not try(dfhack.units.isHidden, u) and not walled_off(u, ig) and #out.dangers < 10 then
                table.insert(out.dangers, {id = u.id, name = plain_name(u)})
            end
        end
    end
    return out
end

-- what became of citizens no longer listed: dead (cause, killer), gone, or not found
function fate(ids)
    local rows, away = {}, nil
    for _, id in ipairs(ids or {}) do
        local u = df.unit.find(id)
        local row = {id = id, found = u ~= nil}
        if u then
            row.name, row.dead = plain_name(u), try(dfhack.units.isDead, u)
            row.active, row.citizen = try(dfhack.units.isActive, u), try(dfhack.units.isCitizen, u)
            row.changed = changed(u)
            pcall(function()
                local inc = df.incident.find(u.counters.death_id)
                if not inc then return end
                row.cause = df.death_type[inc.death_cause]
                row.killer_id = inc.criminal ~= -1 and inc.criminal or nil
                row.death_year, row.death_tick = inc.event_year, inc.event_time      -- (0.109)
                local k = row.killer_id and df.unit.find(row.killer_id)
                if k then row.killer = plain_name(k) end
            end)
        end
        if not row.dead and row.active ~= false then
            -- (0.110) on a mission: no longer among the units
            away = away or try(function() return reqscript('ai-scenario-how').away_units() end) or {}
            if away[id] then row.away, row.name = true, row.name or away[id] end
        end
        table.insert(rows, row)
    end
    return {ok = true, rows = rows}
end

function check(run)
    local loaded = dfhack.isMapLoaded()
    return {ok = true, loaded = loaded, mark = loaded and run_mark() or nil,
            site_mark = loaded and site_mark() or nil, version = PART_VERSION,
            save_dir = try(function() return df.global.world.cur_savegame.save_dir end),
            df_path = try(dfhack.getDFPath), refused = unmarked(run)}
end

-- --- staging ----------------------------------------------------------------

-- DF's autosave off in this game's memory (it is on again at the next start)
local function guard(_, dry)
    local f = df.global.d_init.feature
    local was = f.autosave
    if dry then return {ok = true, dry_run = true, was = tostring(df.d_init_autosave[was])} end
    f.autosave = df.d_init_autosave.NONE
    if df.global.d_init.feature.autosave ~= df.d_init_autosave.NONE then
        return {ok = false, error = 'the autosave setting did not take'}
    end
    return {ok = true, was = tostring(df.d_init_autosave[was])}
end

-- the units read back: alive, on the map, among the active ones
local function read_back(ids)
    local good, active = {}, {}
    for _, u in ipairs(df.global.world.units.active) do active[u.id] = true end
    for _, id in ipairs(ids or {}) do
        local u = df.unit.find(id)
        if u and active[id] and dfhack.units.isActive(u) and not dfhack.units.isDead(u)
                and dfhack.maps.isValidTilePos(u.pos.x, u.pos.y, u.pos.z) then
            table.insert(good, id)
        end
    end
    return good
end

local function count_of(v, default, max)
    local n = math.tointeger(tonumber(v or default))
    if not n or n < 1 or n > max then return nil end
    return n
end

-- (0.106.2) What each staged goblin gets (ai-spawn's native route makes the items
-- by dfhack.items.createItem and puts them on by moveToInventory; the weapon is
-- swapped for one its civilisation makes).
GOBLIN_GEAR = {'ITEM_WEAPON_SWORD_SHORT:INORGANIC:IRON', 'ITEM_ARMOR_MAIL_SHIRT:INORGANIC:IRON'}

-- (0.106.3) at the map's edge, as DF's raids come: a tile that walks to the depot
-- (with no depot: to the fort's way in), midway between the nearest and the farthest
local function edge_place()
    local dep
    for _, b in ipairs(df.global.world.buildings.other.TRADE_DEPOT) do dep = b break end
    local at = reqscript('ai-siege').edge_spot(dep and {x = dep.centerx, y = dep.centery, z = dep.z} or nil, true)
    if not at then return nil, 'no tile at the edge of the map with a way to the ' .. (dep and 'depot' or 'fort') end
    return at
end

local function raid(a, dry, near)
    local n = count_of(a.count, 5, 10)
    if not n then return reject('goblins: count 1-10') end
    if a.race ~= nil and not tostring(a.race):match('^[A-Z_]+$') then return reject('goblins: a bad race') end
    local spot, why = a.spot, nil                -- (0.111: the scenes name one)
    if not near and not spot then
        spot, why = edge_place()
        if not spot then return reject(why) end
    end
    local r = reqscript('ai-military').spawn_test_threat(n, a.race or 'GOBLIN', dry,
                                                            a.equip ~= false and GOBLIN_GEAR or nil, spot)
    if not r.ok or dry then return r end
    r.units = read_back(r.units)
    if #r.units == 0 then return {ok = false, error = 'set down, but none is on the map when read back'} end
    r.placed = #r.units
    -- (best effort: goblins without their gear are goblins all the same, and it is told)
    local info = type(r.spawn_info) == 'table' and r.spawn_info or {}
    r.equipped, r.armed, r.equip_error = info.equipped == true, info.armed, info.equip_error
    return r
end

local function goblins(a, dry) return raid(a, dry, false) end
local function ambush(a, dry) return raid(a, dry, true) end

-- (0.106.2) The Underworld's demons are on every map with adamantine, unseen
-- and shut in ("Llama Brute", region4): no danger to a scenario. A hidden great
-- beast elsewhere (a cavern's) is one for the cavern scenario alone.
local function shut_below(u)
    return try(function()
        local gid = dfhack.maps.getTileBlock(u.pos.x, u.pos.y, u.pos.z).global_feature
        local W = reqscript('ai-water')
        return W.feature_kind(gid, W.layer_names())
    end) == 'underworld'                       -- (not read: a danger)
end

local function danger_about(great_only)
    local d, ig = dfhack.units, interior_group()
    for _, u in ipairs(df.global.world.units.active) do
        if d.isActive(u) and not d.isDead(u) and not u.flags1.caged and not u.flags1.chained
                and (d.isGreatDanger(u) or (not great_only and d.isDanger(u)))
                and not (d.isHidden(u) and (not great_only or shut_below(u))) and (great_only or not walled_off(u, ig)) then
            return u
        end
    end
end

-- the beast set down at pos, and made to stay and attack (ai-beast-stay: flags1.marauder
-- alone did not hold a Cyclops, 23 Dec)
local function put_beast(race, pos, more)
    local ids, why, info = reqscript('ai-spawn').spawn_units{race = race, count = 1, pos = pos, spread = 1,
                                                             civ_id = -1, flags = {}}
    local good = read_back(ids)
    if #good == 0 then
        return {ok = false, race = race, error = ('no beast on the map: ' .. tostring(why or 'gone when read back')):sub(1, 400)}
    end
    local u = df.unit.find(good[1])
    local called, ok, way = pcall(function() return reqscript('ai-beast-stay').stay(good[1], pos) end)
    if called and ok then more.stay = way
    else
        more.stay_error = tostring(called and way or ok):sub(1, 200)
        pcall(function() u.flags1.marauder = true end)
    end
    more.marauder = try(function() return u.flags1.marauder end) == true
    if not try(dfhack.units.isDanger, u) then
        -- it is there: never "nothing placed", but a unit nobody fears is no test
        return {ok = false, race = race, units = good, error = 'placed, but the game does not call it a danger'}
    end
    more.ok, more.race, more.units, more.name, more.spot = true, race, good, plain_name(u), pos
    more.route = type(info) == 'table' and info.route or nil
    return more
end

local function creature(id)
    for i, c in ipairs(df.global.world.raws.creatures.all) do
        if c.creature_id == id then return i, c end
    end
end

local function beast_cavern(a, dry)
    local BI = reqscript('ai-beast-invite')
    local g = danger_about(true)
    if g then return reject('a great danger is already about (' .. plain_name(g) .. ')') end
    local race
    for _, r in ipairs(BI.beast_races()) do
        if a.race == nil and (a.flier == nil or a.flier == r.flier) and (not a.quiet or reqscript('ai-scenario-hurry').quiet(r)) or a.race == r.id then race = r break end
    end
    if not race then return reject('no such FORGOTTEN_BEAST in this world\'s raws') end
    local pos, why = BI.spot(reqscript('ai-spawn').standable)
    if not pos then return reject(why) end
    if dry then return {ok = true, dry_run = true, race = race.id, spot = pos, flier = race.flier} end
    return put_beast(race.id, pos, {flier = race.flier})
end

-- open ground under the sky, far from the depot and from the map's edge, with a way to it
function surface_spot()
    local dep
    for _, b in ipairs(df.global.world.buildings.other.TRADE_DEPOT) do dep = b break end
    if not dep then return nil, 'no trade depot to aim at' end
    local SP = reqscript('ai-spawn')
    local target = xyz2pos(dep.centerx, dep.centery, dep.z)
    local L = last_seen()
    for _, keep in ipairs(EDGE_KEEP) do
        for r = SURFACE_MAX, SURFACE_MIN, -5 do
            for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {-1, 1}, {1, -1}, {-1, -1}}) do
                local x, y = dep.centerx + d[1] * r, dep.centery + d[2] * r
                local edge = L and L.edge_distance(x, y)
                for dz = 0, edge and edge >= keep and 6 or -1 do
                    for _, z in ipairs(dz == 0 and {dep.z} or {dep.z + dz, dep.z - dz}) do
                        if SP.standable(x, y, z, true) and dfhack.maps.canWalkBetween(xyz2pos(x, y, z), target) then
                            return {x = x, y = y, z = z}
                        end
                    end
                end
            end
        end
    end
    return nil, ('no open ground %d-%d tiles from the depot, %d from the map\'s edge, with a path to it')
        :format(SURFACE_MIN, SURFACE_MAX, EDGE_KEEP[#EDGE_KEEP])
end

SURFACE_RACES = {'CYCLOPS', 'ETTIN', 'MINOTAUR', 'GIANT'}

-- (0.109) What the raws say of a race's castes: {avoids = one of them never springs a trap, breaks = the
-- least building-breaking level among them}; {} when not read
local function race_facts(id)
    local _, c = creature(id)
    return try(function()
        local out = {avoids = false, flies = false}
        for _, cs in ipairs(c.caste) do
            out.avoids = out.avoids or cs.flags.TRAPAVOID == true
            out.breaks = math.min(out.breaks or 9, cs.misc.buildingdestroyer)
            out.flies = out.flies or cs.flags.FLIER == true
        end
        return out
    end) or {}
end

-- (0.109) Near an opening: NEAR_MIN..NEAR_MAX tiles from a way in that stands open (near =
-- 'gate'), or from the stair of the bait room or the ambush (near = 'bait', 'ambush'), on open ground, the far end first, and
-- on that opening's own walk area: it can walk in from where it stands.
NEAR_MIN, NEAR_MAX = 15, 25
local function near_spot(what)
    local aims, g = {}, nil
    if what == 'bait' or what == 'ambush' then
        local b = (what == 'bait' and bait_facts or ambush_facts)({})
        if not b or b.state ~= 'ready' then return nil, 'the ' .. (what == 'bait' and 'bait room' or what) .. ' is not ready' .. (b and b.stage and ' (' .. b.stage .. ')' or '') end
        aims, g = {b.stair}, group(b.stair)
    else
        g = interior_group()
        local G = gates()
        -- (beside a gate already shut, the open one may be far off; one nothing shuts is no test of a gate)
        local open = {}
        for _, e in ipairs(entrances() or {}) do open[e.id] = e.shut == false end
        for _, e in ipairs(G and G.GATES and G.GATES.scanned and G.GATES.entrances or {}) do
            if e.kind ~= 'cavern' and e.x and open[e.id] and e.sealed ~= false then table.insert(aims, {x = e.x, y = e.y, z = e.z}) end
        end
    end
    if #aims == 0 or not g or g <= 0 then return nil, 'no opening to set it down by (no gate stands open, or not read)' end
    local SP, L = reqscript('ai-spawn'), last_seen()
    for r = NEAR_MAX, NEAR_MIN, -1 do
        for _, a in ipairs(aims) do
            for dx = -r, r do
                for dy = -r, r, (math.abs(dx) == r) and 1 or 2 * r do
                    local x, y = a.x + dx, a.y + dy
                    if L and (L.edge_distance(x, y) or 0) >= EDGE_KEEP[#EDGE_KEEP] then
                        for _, dz in ipairs({0, 1, -1, 2, -2}) do
                            local p = {x = x, y = y, z = a.z + dz}
                            if SP.standable(x, y, p.z, true) and group(p) == g then return p end
                        end
                    end
                end
            end
        end
    end
    return nil, ('no open ground %d-%d tiles from it with a way in (every gate shut?)'):format(NEAR_MIN, NEAR_MAX)
end

-- (0.109) for the ambush: this world's own titans and forgotten beasts that walk, then the usual ones
local function untrappable()
    local out = {}
    for _, kind in ipairs({'^TITAN_', '^FORGOTTEN_BEAST_'}) do
        for _, c in ipairs(df.global.world.raws.creatures.all) do
            local f = c.creature_id:match(kind) and race_facts(c.creature_id) or {}
            if f.avoids and f.flies == false and (f.breaks or 0) >= 2 then table.insert(out, c.creature_id) end
        end
    end
    for _, id in ipairs(SURFACE_RACES) do table.insert(out, id) end
    return out
end

local function beast_surface(a, dry)
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    if a.near ~= nil and a.near ~= 'gate' and a.near ~= 'bait' and a.near ~= 'ambush' then
        return reject('beast_surface: near is gate, bait or ambush')
    end
    local race, facts, found
    for _, id in ipairs(a.race and {a.race} or a.near == 'ambush' and untrappable() or SURFACE_RACES) do
        if creature(id) then
            found, facts = true, race_facts(id)
            -- (the bait room is for one that breaks furniture and springs traps: any other is no test of it)
            if (a.near ~= 'bait' or facts.avoids == false) and ((a.near ~= 'bait' and a.near ~= 'ambush') or (facts.breaks or 0) >= 2) then
                race = id
                break
            end
        end
    end
    if not found then return reject('no such creature in this world\'s raws') end
    if not race then
        return reject(a.near == 'ambush' and 'none of these breaks furniture by the raws: no test of the ambush'
            or 'none of these breaks furniture and springs traps by the raws: no test of the bait room')
    end
    local pos, why
    if a.near then pos, why = near_spot(a.near) else pos, why = surface_spot() end
    if not pos then return reject(why) end
    if dry then return {ok = true, dry_run = true, race = race, spot = pos, near = a.near} end
    local r = put_beast(race, pos, {near = a.near, avoids_traps = facts.avoids, breaks = facts.breaks})
    if r.ok and a.near == 'bait' then pcall(function() reqscript('ai-bait').follow_catch(r.units[1]) end) end
    return r
end

-- the world's werebeast curses: syndromes of class WERECURSE (as ai-threats reads it)
function curses()
    local out = {}
    for _, s in ipairs(df.global.world.raws.mat_table.syndromes.all) do
        for _, c in ipairs(s.syn_class) do
            local v = c
            if type(c) ~= 'string' then v = try(function() return c.value end) end
            if tostring(v) == 'WERECURSE' then table.insert(out, s) break end
        end
    end
    return out
end

local function curse_unit(u, syn)
    local SU = require('syndrome-util')
    SU.infectWithSyndrome(u, syn, SU.ResetPolicy.DoNothing)
    return were_cursed(u) == true
end

local function pick_curse(u, SU)
    for _, s in ipairs(curses()) do
        if SU.isValidTarget(u, s) then return s end
    end
end

local function were_attach(a, dry)
    local n = count_of(a.count, 3, 10)
    if not n then return reject('were_attach: count 1-10') end
    local SU = require('syndrome-util')
    if #curses() == 0 then return reject('no WERECURSE syndrome in this world') end
    local pick = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if #pick < n and dfhack.units.isAdult(u) and not were_cursed(u) and not changed(u)
                and not dfhack.units.isBloodsucker(u) and pick_curse(u, SU) then
            table.insert(pick, u)
        end
    end
    if #pick < n then return reject(('only %d citizen(s) can take the curse, %d asked'):format(#pick, n)) end
    local ids = {}
    for _, u in ipairs(pick) do table.insert(ids, u.id) end
    if dry then return {ok = true, dry_run = true, units = ids} end
    local good, syn = {}, nil
    for _, u in ipairs(pick) do
        syn = pick_curse(u, SU)
        if curse_unit(u, syn) then table.insert(good, u.id) end
    end
    if #good < n then
        return {ok = false, units = good, error = ('the curse reads back on %d of %d'):format(#good, n)}
    end
    return {ok = true, units = good, syndrome = syn.id}
end

local function were_visitor(a, dry)
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local race = a.race or 'HUMAN'
    if not creature(race) then return reject('no creature ' .. tostring(race)) end
    if #curses() == 0 then return reject('no WERECURSE syndrome in this world') end
    local pos, why = surface_spot()
    if not pos then return reject(why) end
    if dry then return {ok = true, dry_run = true, race = race, spot = pos} end
    local ids, whyn = reqscript('ai-spawn').spawn_units{race = race, count = 1, pos = pos, spread = 1,
                                                        civ_id = -1, flags = {}}
    local good = read_back(ids)
    if #good == 0 then return {ok = false, error = ('no outsider on the map: ' .. tostring(whyn)):sub(1, 400)} end
    local u = df.unit.find(good[1])
    local syn = pick_curse(u, require('syndrome-util'))
    if not syn or not curse_unit(u, syn) then
        return {ok = false, units = good, error = 'the outsider is there, but the curse does not read back on it'}
    end
    return {ok = true, units = good, name = plain_name(u), race = race, spot = pos, syndrome = syn.id}
end

-- (0.106.2) Every one of these entrances shut at once by its own levers, or the first that would not be; then
-- those shut here are opened again.
local function shut_all(G, list)
    local tried, bad = {}, nil
    local was = G.GATES.pull_now
    G.GATES.pull_now = true
    for _, e in ipairs(list) do
        table.insert(tried, e)
        pcall(G.set_entrance, e, true)
        -- (rising counts: a bridge takes some ticks)
        local shut = #(e.equipment or {}) > 0
        local function is_shut(g)
            local b = df.building.find(g.id)
            return b and (G.piece_shut and try(G.piece_shut, g, b) or piece_shut(g)) == true
        end
        for _, g in ipairs(e.equipment or {}) do if not is_shut(g) then shut = false end end
        for _, g in ipairs(e.outer or {}) do if is_shut(g) then shut = true end end
        if not shut then bad = e break end
    end
    if bad then for _, e in ipairs(tried) do pcall(G.set_entrance, e, false) end end
    G.GATES.pull_now = was
    return bad
end

local function open_all_of(G, list)
    local was = G.GATES.pull_now
    G.GATES.pull_now = true
    for _, e in ipairs(list) do pcall(G.set_entrance, e, false) end
    G.GATES.pull_now = was
    pcall(G.gates_persist)
end

-- citizens put outside, and every surface gate shut behind them
local function strand(a, dry)
    local n = count_of(a.count, 3, 10)
    if not n then return reject('strand: count 1-10') end
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local G = gates()
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    local shut, kinds = {}, {}
    for _, e in ipairs(entrances() or {}) do
        kinds[e.id] = e
    end
    for _, e in ipairs(G.GATES.entrances or {}) do
        local row = kinds[e.id]
        if e.kind ~= 'cavern' then
            if not row then return reject(('entrance %s has no gate: nobody can be shut out'):format(tostring(e.id))) end
            if e.sealed == false then
                return reject(('the gates of entrance %s do not shut it off: nobody can be shut out'):format(tostring(e.id)))
            end
            if row.shut ~= false then return reject(('entrance %s is shut already, or not read'):format(tostring(e.id))) end
            table.insert(shut, e)
        end
    end
    if #shut == 0 then return reject('no gate to shut') end
    local pos, why = surface_spot()
    if not pos then return reject(why) end
    local pick, tiles = {}, reqscript('ai-spawn').spawn_tiles(pos, 3)
    -- (0.106.2) those inside first; in a small fort at work outside, those out already too
    for _, out in ipairs({false, true}) do
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            if #pick < n and dfhack.units.isAdult(u) and u.military.squad_id == -1 and not u.flags1.has_mood
                    and not u.flags1.caged and not u.flags1.chained and outside(u.pos) == out then
                table.insert(pick, u)
            end
        end
    end
    if #pick < n or #tiles < n then
        return reject(('%d citizen(s) free to go out and %d tile(s) for %d'):format(#pick, #tiles, n))
    end
    local ids, eids = {}, {}
    for _, u in ipairs(pick) do table.insert(ids, u.id) end
    for _, e in ipairs(shut) do table.insert(eids, e.id) end
    if dry then return {ok = true, dry_run = true, units = ids, entrances = eids, spot = pos} end
    -- the gates first: one that will not shut (a dwarf on the bridge) leaves everybody
    -- where they are, and the bench asks again
    local bad = shut_all(G, shut)
    if bad then
        pcall(G.gates_persist)
        return reject(('entrance %s did not shut (somebody on it, or no lever for it): nobody was put out'):format(tostring(bad.id)))
    end
    for i, u in ipairs(pick) do
        local t = tiles[i]
        if not try(dfhack.units.teleport, u, xyz2pos(t.x, t.y, t.z)) or outside(u.pos) ~= true then
            open_all_of(G, shut)
            return {ok = false, units = ids, error = ('%s could not be put outside'):format(plain_name(u))}
        end
    end
    pcall(G.gates_persist)
    -- (a bridge takes some ticks to rise: the bench waits to see every one shut)
    return {ok = true, units = ids, entrances = eids, spot = pos}
end

-- (the sane only, as DFHack's strangemood asks: one gone mad may keep the flag)
local function moody()
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if u.flags1.has_mood then return u end
    end
end

-- (0.106.2) The job taken off them: true when they have none. A drink, a sleep or a haul
-- is cancelled whole: a copy's fort. (0.109: ai-util's: a dig's tile is marked again)
local function drop_job(u)
    pcall(U.drop_job, u)
    return not u.job.current_job
end

-- DF's own strange mood on this one (DFHack's strangemood): true when it began; else what
-- was said, and whether nobody else need be asked
local function begin_mood(who, kind, skill)
    if not drop_job(who) then return false, plain_name(who) .. ' keeps his job' end
    local args = {'strangemood', '--force', '--id', tostring(who.id), '--type', kind}
    if skill then table.insert(args, '--skill') table.insert(args, skill) end
    local out, rv = dfhack.run_command_silent(table.unpack(args))
    if who.flags1.has_mood then return true end
    local said = tostring(out):gsub('%s+$', ''):sub(1, 200)
    -- (moods off in this game's settings: true of everybody)
    return false, said, rv == CR_OK or said:find('not enabled') or said:find('disabled')
end

local function mood(a, dry)
    local kind = a.kind or 'fey'
    if not MOOD_TYPES[kind] then return reject('mood: kind fey, secretive, possessed, fell or macabre') end
    if a.skill ~= nil and not MOOD_SKILLS[a.skill] then return reject('mood: no skill ' .. tostring(a.skill)) end
    local m = moody()
    if m then return reject(plain_name(m) .. ' is in a mood already') end
    if dry then return {ok = true, dry_run = true, kind = kind, skill = a.skill} end
    -- (0.106.2) strangemood takes nobody at work, nobody twice, and not every
    -- profession: each grown civilian in turn, those without a job first
    local free, busy = {}, {}
    for _, c in ipairs(dfhack.units.getCitizens(true)) do
        if dfhack.units.isAdult(c) and c.military.squad_id == -1 and not c.flags1.had_mood then
            table.insert(c.job.current_job and busy or free, c)
        end
    end
    for _, c in ipairs(busy) do table.insert(free, c) end
    if #free == 0 then return reject('no grown civilian who never had a mood') end
    local before = try(function() return #df.global.world.artifacts.all end)
    local last
    for _, who in ipairs(free) do
        local began, said, stop = begin_mood(who, kind, a.skill)
        if began then
            return {ok = true, units = {who.id}, name = plain_name(who), kind = tostring(df.mood_type[who.mood]),
                    skill = a.skill, artifacts = before}
        end
        last = said
        if stop then break end
    end
    return reject('no mood began: ' .. tostring(last))
end

-- (0.107.1) The drink taken down to per_head for each citizen: gone, not forbidden (a rule of the AI's could free that).
local function thirst(a, dry)
    local per = count_of(a.per_head, 1, 20)
    if not per then return reject('thirst: per_head 1-20') end
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local had = stock('drink')
    if not had then return reject('the drink could not be counted') end
    local want = per * #dfhack.units.getCitizens(true, true)
    if had <= want then return reject(('only %d drinks here already, %d wanted: nothing to take away'):format(had, want)) end
    if dry then return {ok = true, dry_run = true, what = 'drink', had = had, left = want} end
    local list, left, stuck = {}, had, 0
    -- (removing one changes DF's list: gathered first)
    for _, it in ipairs(df.global.world.items.other.DRINK) do if usable(it) then table.insert(list, it) end end
    for _, it in ipairs(list) do
        if left <= want then break end
        local n = it:getStackSize()
        if left - n >= want then
            if try(dfhack.items.remove, it) == true then left = left - n else stuck = stuck + 1 end
        elseif pcall(function() it:setStackSize(n - (left - want)) end) then
            left = want
        end
    end
    local now = stock('drink')
    if not now or now > want then
        return {ok = false, error = ('%s drinks read back, %d wanted (%d stack(s) would not go)'):format(tostring(now), want, stuck)}
    end
    return {ok = true, what = 'drink', units = {}, had = had, left = now, food = stock('food')}
end

MAD_MOODS = {berserk = 'Berserk', raving = 'Raving'}
MOOD_LEFT = 10                  -- ticks left of the mood that is to fail

-- (0.107.1) A citizen inside goes mad: a civilian in no mood, their job dropped. Two ways:
--   way = 'mood'  (0.109.1) DF's own strange mood with its clock run down to `left`: DF drives him mad itself.
--                 Which madness is DF's choice: void when it was not the berserk kind (4 of 5, 24 Dec);
--   way = 'set'   the default: unit.mood written; a berserk one's membership and offices are ended by
--                 hand, as DF does (24 Dec: he stayed a member, why the bench passed and three forts failed).
-- (as DFHack's makeown entity_link: the new link in the old one's place; no event, a throwaway copy)
local function end_membership(u)
    local LT, group, n = df.histfig_entity_link_type, df.global.plotinfo.group_id, 0
    local links = df.historical_figure.find(u.hist_figure_id).entity_links
    for i = 0, #links - 1 do
        local old = links[i]
        if old.entity_id == group and old:getType() == LT.MEMBER then
            local new = df.histfig_entity_link_former_memberst:new()
            new.entity_id, new.link_strength = group, old.link_strength
            links[i] = new
            old:delete()
            n = n + 1
        end
    end
    return n > 0 and not dfhack.units.isOwnGroup(u)
end

-- ...and his offices: DF's "bookkeeper" was a plain miner once berserk (24 Dec 15:44). As DFHack's removeFromSquad does it
local function end_offices(u)
    local group, n = df.global.plotinfo.group_id, 0
    local hf = df.historical_figure.find(u.hist_figure_id)
    for _, a in ipairs(df.historical_entity.find(group).positions.assignments) do
        if a.histfig == hf.id then
            a.histfig, a.histfig2 = -1, -1
            for i = #hf.entity_links - 1, 0, -1 do
                local old = hf.entity_links[i]
                if old.entity_id == group and old:getType() == df.histfig_entity_link_type.POSITION and old.assignment_id == a.id then
                    local new = df.histfig_entity_link_former_positionst:new()
                    new.entity_id, new.assignment_id, new.link_strength = group, a.id, old.link_strength
                    new.start_year, new.end_year = old.start_year, df.global.cur_year
                    hf.entity_links[i] = new
                    old:delete()
                end
            end
            n = n + 1
        end
    end
    return n
end

local function berserk(a, dry)
    local kind = a.kind or 'berserk'
    local mood_name = MAD_MOODS[kind]
    if not mood_name then return reject('berserk: kind berserk or raving') end
    local way = a.way or 'set'
    if way ~= 'set' and (way ~= 'mood' or kind ~= 'berserk') then return reject('berserk: way mood (kind berserk only) or set') end
    local strange, left = a.mood or 'fell', count_of(a.left, MOOD_LEFT, 50000)
    if not MOOD_TYPES[strange] or not left then return reject('berserk: mood fey, secretive, possessed, fell or macabre; left 1-50000') end
    local m = way == 'mood' and moody()
    if m then return reject(plain_name(m) .. ' is in a mood already') end
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local ig = interior_group()
    if not ig or ig <= 0 then return reject('where the inside of the fort is is not known yet') end
    -- (0.109) the one farthest from anybody else: a dwarf goes mad after a failed mood, alone at a
    -- bench, not in the stair. 23 Dec 22:51: the first civilian of the list stood beside another,
    -- dead 30 ticks after; no watch nor soldier could have come between
    local fit = {}
    local all = dfhack.units.getCitizens(true)
    for _, u in ipairs(all) do
        if dfhack.units.isAdult(u) and u.military.squad_id == -1 and u.mood == df.mood_type.None
                and dfhack.units.isSane(u) and not u.flags1.has_mood and not u.flags1.caged and not u.flags1.chained
                and not were_cursed(u) and outside(u.pos) == false and group(u.pos) == ig then
            local near = way == 'mood' and u.flags1.had_mood and -1 or 1000         -- (nobody has two)
            for _, o in ipairs(all) do
                if o.id ~= u.id then
                    near = math.min(near, math.max(math.abs(o.pos.x - u.pos.x), math.abs(o.pos.y - u.pos.y)) + 5 * math.abs(o.pos.z - u.pos.z))
                end
            end
            if near >= 0 then table.insert(fit, {u = u, room = near, i = #fit}) end
        end
    end
    table.sort(fit, function(x, y) return x.room > y.room or x.room == y.room and x.i < y.i end)
    local pick, room = fit[1] and fit[1].u, fit[1] and fit[1].room
    if not pick then return reject('no grown civilian inside who is sane and in no mood') end
    if dry then return {ok = true, dry_run = true, units = {pick.id}, kind = mood_name, way = way} end
    if way == 'mood' then
        local last
        for _, r in ipairs(fit) do
            local began, said, stop = begin_mood(r.u, strange)
            if began then
                r.u.job.mood_timeout = left
                if r.u.job.mood_timeout ~= left then return {ok = false, units = {r.u.id}, error = 'the clock of the mood did not take'} end
                return {ok = true, units = {r.u.id}, name = plain_name(r.u), kind = mood_name, room = r.room, way = way, mood = strange, left = left}
            end
            last = said
            if stop then break end
        end
        return reject('no mood began: ' .. tostring(last))
    end
    drop_job(pick)
    pick.mood = df.mood_type[mood_name]
    if pick.mood ~= df.mood_type[mood_name] or dfhack.units.isSane(pick) ~= false then
        return {ok = false, units = {pick.id}, error = 'the mood was set, but the dwarf still reads as sane'}
    end
    return {ok = true, units = {pick.id}, name = plain_name(pick), kind = mood_name, room = room, way = way,
            former = kind == 'berserk' and try(end_membership, pick) == true or nil,          -- (nil: a member still)
            offices = kind == 'berserk' and try(end_offices, pick) or nil}
end

RAID_MAX = 30                   -- ai-spawn's SPAWN_MAX
RAID_FLAGS = {'marauder', 'active_invader', 'invader_origin'}      -- as ai-military-duty's spawn_test_threat

-- (0.107.1) A large raid on foot from the map's edge (spawn_test_threat makes ten at most: asked dry for its civilisation).
local function raid20(a, dry)
    local n = count_of(a.count, 20, RAID_MAX)
    if not n then return reject('raid20: count 1-' .. RAID_MAX) end
    local spot, why = edge_place()
    if not spot then return reject(why) end
    local t = reqscript('ai-military').spawn_test_threat(1, 'GOBLIN', true, nil, spot)
    if not t.ok then return t end
    local SP = reqscript('ai-spawn')
    local room = #SP.spawn_tiles(spot, 5)
    if room < n then return reject(('only %d open tiles at the edge for %d goblins'):format(room, n)) end
    if dry then return {ok = true, dry_run = true, spot = spot, count = n, civ = t.civ} end
    local ids, whyn, info = SP.spawn_units{race = 'GOBLIN', count = n, pos = spot, spread = 5, civ_id = t.civ or -1,
                                           flags = RAID_FLAGS, equip = GOBLIN_GEAR}
    local good = read_back(ids)
    if #good < n then
        return {ok = false, units = good, error = ('%d of %d goblins are on the map when read back: %s'):format(#good, n, tostring(whyn or 'gone')):sub(1, 400)}
    end
    info = type(info) == 'table' and info or {}
    return {ok = true, units = good, placed = #good, spot = spot, race = 'GOBLIN', civ = t.civ, route = info.route,
            equipped = info.equipped == true, armed = info.armed, equip_error = info.equip_error}
end

-- (0.107.1) The home civilisation's caravan, by DFHack's own `force Caravan player`: an
-- event put among DF's timed events; the merchants come in some days.
local function caravan(_, dry)
    if not depot_built() then return reject('no trade depot is built') end
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local now = caravan_now()
    if not now then return reject('the caravans could not be read') end
    if now.state ~= 'None' then return reject('a caravan of the home civilisation is here already (' .. now.state .. ')') end
    local civ = df.global.plotinfo.civ_id
    if not df.historical_entity.find(civ) then return reject('the fort has no home civilisation to send one') end
    local function waiting()
        local n = 0
        for _, e in ipairs(df.global.timed_events) do
            if e.type == df.timed_event_type.Caravan and e.entity and e.entity.id == civ then n = n + 1 end
        end
        return n
    end
    local before = waiting()
    if dry then return {ok = true, dry_run = true, what = 'caravan', waiting = before} end
    local out = dfhack.run_command_silent('force', 'Caravan', 'player')
    if waiting() <= before then
        return {ok = false, error = 'no caravan among the coming events: ' .. tostring(out):gsub('%s+$', ''):sub(1, 200)}
    end
    return {ok = true, what = 'caravan', units = {}}
end

-- (0.109) The group `firsts`: raw goods made at a grown civilian's feet inside (lua/ai-scenario-firsts.lua).
local function goods(a, dry)
    return reqscript('ai-scenario-firsts').goods(a, dry, function()
        local ig = interior_group()
        for _, u in ipairs(ig and ig > 0 and dfhack.units.getCitizens(true) or {}) do
            if dfhack.units.isAdult(u) and outside(u.pos) == false and group(u.pos) == ig then return u end
        end
    end)
end

STAGE = {goods = goods, thirst = thirst, berserk = berserk, raid20 = raid20, caravan = caravan,       -- (0.107.1)
         goblins = goblins, ambush = ambush, beast_cavern = beast_cavern, beast_surface = beast_surface, were_attach = were_attach,
         were_visitor = were_visitor, strand = strand, mood = mood}

-- (0.109.1) The group `orders` (lua/ai-scenario-orders.lua)
for _, op in ipairs({'own_order', 'do_now', 'irritation', 'birds', 'leash'}) do
    STAGE[op] = function(a, dry) return reqscript('ai-scenario-orders').stage(op, a, dry) end
end

-- (0.109.2) A real siege, DF's own army (lua/ai-scenario-siege.lua)
STAGE.siege = function(a, dry)
    local g = danger_about(false)
    local r = g and reject('there is already a threat on the map (' .. plain_name(g) .. ')')
        or reqscript('ai-scenario-siege').stage(a, dry, {entrances = entrances, ordered = ordered, alarm_on = alarm_on, mark = run_mark})
    if a.hold and r.error and not r.error:find('hold=', 1, true) then r.error = ('siege hold=%s: %s'):format(tostring(a.hold), r.error) end
    return r
end

-- (0.110) six more dangers, and what a long game needs between two (lua/ai-scenario-dangers.lua)
TOOLS = {danger_about = danger_about, plain_name = plain_name, interior_group = interior_group, outside = outside, group = group,
         were_cursed = were_cursed, edge_place = edge_place, read_back = read_back, surface_spot = surface_spot, drop_job = drop_job,
         gates = gates, near_spot = near_spot, goblins = goblins, put_beast = put_beast, shut_all = shut_all, open_all_of = open_all_of, entrances = entrances, alarm_on = alarm_on}
for _, op in ipairs({'vampire', 'walking_dead', 'surface_fire', 'thief', 'patient', 'bodies', 'tidy', 'save', 'gates'}) do
    STAGE[op] = function(a, dry) return reqscript('ai-scenario-dangers').stage(op, a, dry, TOOLS) end
end
TOOLS.shut_below = shut_below
STAGE.hurry = function(a, dry) return reqscript('ai-scenario-hurry').stage(a, dry, TOOLS) end      -- (0.111) the caverns' works finished at once
-- (0.111) lua/ai-scenario-scenes.lua
for _, op in ipairs({'shut_out', 'breach', 'refuge', 'line', 'held', 'reserve', 'reserve_after'}) do
    STAGE[op] = function(a, dry) return reqscript('ai-scenario-scenes').stage(op, a, dry, TOOLS) end
end
STAGE.works = function(a, dry) return reqscript('ai-scenario-works').stage(a, dry, TOOLS) end        -- (0.111)
STAGE.siege_resume = function(a)
    return reqscript('ai-scenario-siege').resume(a.siege, {entrances = entrances, ordered = ordered, alarm_on = alarm_on, mark = run_mark})
end

-- one request {op, run, args, dry, units, ids}. Never throws.
function handle(q)
    if type(q) ~= 'table' or type(q.op) ~= 'string' then return reject('a request needs op') end
    if q.op == 'check' then return check(q.run) end
    local why = unmarked(q.run)
    if why then return reject(why, {unmarked = true}) end
    local a, dry = type(q.args) == 'table' and q.args or {}, q.dry == true
    local fn = STAGE[q.op]
    local ok, r
    if q.op == 'watch' then
        ok, r = pcall(watch, q.units)
        if ok and q.orders then r.orders = try(function() return reqscript('ai-scenario-orders').facts() end) end      -- (0.109.1)
        if ok and q.siege then r.siege = try(function() return reqscript('ai-scenario-siege').facts() end) end
        if ok and q.dangers then r.dangers_told = try(function() return reqscript('ai-scenario-dangers').facts() end) end
        if ok and q.scenes then r.scene = try(function() return reqscript('ai-scenario-scenes').facts() end) end
        if ok and q.works then r.works_told = try(function() return reqscript('ai-scenario-works').facts() end) end
        if ok and q.how then r.how = try(function() return reqscript('ai-scenario-how').facts() end) end
        if ok and q.firsts then r.names = try(function() return reqscript('ai-scenario-firsts').names() end) end
    elseif q.op == 'fate' then ok, r = pcall(fate, q.ids)
    elseif q.op == 'guard' then ok, r = pcall(guard, a, dry)
    elseif not fn then return reject('unknown op ' .. q.op)
    elseif halted() then return reject('the AI is halted (or its switch can\'t be read): nothing is staged')
    else
        ok, r = pcall(fn, a, dry)
        -- (0.106.3) followed from its first tick, whatever else is asked
        if ok and not dry and type(r.units) == 'table' then
            pcall(function() reqscript('ai-last-seen').follow(r.units) end)
        end
        if ok and r.ok and not dry then
            -- (for the report section: the bench's own JSON is the record)
            pcall(mark_alarm)
            if q.how then                           -- (0.110) how it is met, counted from here
                pcall(function()
                    reqscript('ai-scenario-how').begin(r.what == 'siege' and reqscript('ai-scenario-siege').ids or r.units or {}, TOOLS)
                end)
            end
            r.year, r.tick = df.global.cur_year, df.global.cur_year_tick        -- (0.109) the deadlines run from here
            r.recorded = pcall(U.site_put, STAGED_KEY, {op = q.op, units = r.units, tick = try(U.abs_tick)})
        end
    end
    if not ok then return {ok = false, error = q.op .. ': ' .. tostring(r):sub(1, 400)} end
    r.op = q.op
    return r
end

FEATURE = {
    name = 'scenario',
    actions = {},        -- none, on purpose (see the top)
    sections = {
        -- {} on every fort but a marked copy
        scenario = function()
            local m = run_mark()
            if not m then return {} end
            return {run_id = m, staged = U.site_get(STAGED_KEY, nil)}
        end,
    },
}

if dfhack_flags.module then return end

local json = require('json')
local okj, q = pcall(json.decode, table.concat({...}, ' '))
-- (through reqscript, so ai-util and the gates' state are the bridge's own)
print(json.encode(okj and reqscript('ai-feat-scenario').handle(q) or reject('one JSON request expected'),
                  {pretty = false}))
