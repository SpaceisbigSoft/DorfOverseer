-- ai-scenario-siege (0.109.2): a REAL siege for the bench's scenario `siege` (brain/scenario_siegerun.py):
-- an army of DF's own, sent or led to the fort, never invaders set down by us. What walks onto the
-- map, with which diggers, engineers, rams and trolls, is the game's own making.
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own
-- before it comes here; no action of the bridge names it.
--
-- stage(a, dry, tools):
--   1. the copy's difficulty made Custom: attacks not banned (the bit `sieges` is Bay 12's
--      ALL_ENTITY_ATTACKS_BANNED), every attack a siege (siege_frequency 100), no raids owed first, the
--      invaders' digging, building, breaking and freeing on, the first three levels passed by this fort.
--      Their own costs and speeds of digging are left as the save has them. All old values are told (`was`)
--   2. the civilisation is at war with the fort's (both sides' diplomacy)
--   3. way = 'event' (default): DF's own timed event EvaluateAttackAndSendImmediateArmy with that
--      civilisation, each of CIVS_MAX in turn for WAIT days: goblins on the fort's landmass first (they
--      bring trolls and diggers), then by distance, elves last
--      way = 'march': an army DF already has on the road to invade some other site, of a goblin
--      civilisation, is given the fort's site as its goal and set MARCH_FROM world tiles off. Only
--      numbers in objects DF made are changed: nothing is created (DFHack's army-controller-sanity
--      plugin names what must agree: army.controller_id with its controller, and that is left alone)
--   civ = <id>: that one alone; min_citizens (60): a younger fort is refused
--   dig_days = n (0.110, the siege ground): the invaders dig down after so many days (the save's own: see `was`)
--   hold = 'inside': the variant that lets a breach happen (see "the hold" below); off unless asked
-- facts(): what came, tick by tick (the bench asks with every look): state 'waiting' | 'army' | 'here' |
--   'over' | 'no_army', tried, sieges, raids, invaders (ever, alive, at most), roles, races, plans (what
--   their paths go through, by DF's own record), digs, breach {tick, gates, race, role, cleared, ordered},
--   breach_log (each breach on its own clock), unread (ticks up to now in which the inside was not known; `inside` is then the last known).
--
-- KNOWN since the first run (24 Dec 2026): for that event DF sent 50 goblins and dwarves of a civilisation
-- whose nearest site by land is 36 tiles off, on the map on day 5.25. Not known: whether a led army arrives.
--@ module = true

local U = reqscript('ai-util')

BEAT = 100                  -- ticks between looks
WAIT = 3 * 1200             -- an army looked for this long before the next civilisation is asked
CIVS_MAX = 4
OVER = 600                  -- no invader alive on the map this long: the siege is over
MARCH_FROM = 2              -- world tiles from the fort
BLOCKS = 48                 -- an army's coordinates in a world tile (as ai-siege-invite's ARMY_SCALE)
MIN_CITIZENS = 60

HOLD_IN = 5                 -- (hold) so many invaders inside at once: the gates are the AI's again
HOLD_GATES = 1200           -- (hold) or so long after the first of them
HOLD_MAX = 14 * 1200        -- (hold) nobody inside so long after the first invader on the map: all is let go

S = S or nil                -- the run under way (kept from one command to the next)

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end

-- --- the civilisations ---------------------------------------------------------------

-- Pure: the civs to ask, best first. rows: ai-siege-odds' (id, race, nearest_land, ...): only those with a
-- site on the fort's landmass; goblins first (diggers and trolls), elves last, then the nearest.
function rank(rows, only)
    local out = {}
    for _, r in ipairs(rows or {}) do
        if (only == nil or r.id == only) and type(r.nearest_land) == 'number' then
            table.insert(out, {id = r.id, name = r.name, race = r.race, relation = r.relation, reach = r.nearest_land})
        end
    end
    local function class(r) return r.race == 'GOBLIN' and 1 or r.race == 'ELF' and 3 or 2 end
    table.sort(out, function(x, y)
        if class(x) ~= class(y) then return class(x) < class(y) end
        if x.reach ~= y.reach then return x.reach < y.reach end
        return x.id < y.id
    end)
    while #out > CIVS_MAX do table.remove(out) end
    return out
end

-- one side's word on the other set to TotalWar; kept sorted by group_id, as DF has it
local function set_war(ent, other)
    local st = ent.relations.diplomacy.state
    for _, s in ipairs(st) do
        if s.group_id == other then
            s.relation = df.diplomacy_state_type.TotalWar
            return
        end
    end
    local at = 0
    for i, s in ipairs(st) do if s.group_id < other then at = i + 1 end end
    st:insert(at, {new = df.diplomacy_statest, group_id = other, relation = df.diplomacy_state_type.TotalWar,
                   war_event_collection = -1})
end

local function war_with(id)
    local mine, theirs = df.historical_entity.find(df.global.plotinfo.civ_id), df.historical_entity.find(id)
    if not mine or not theirs then return false end
    set_war(mine, id)
    set_war(theirs, mine.id)
    local a, b = false, false
    for _, s in ipairs(mine.relations.diplomacy.state) do a = a or s.group_id == id and s.relation == df.diplomacy_state_type.TotalWar end
    for _, s in ipairs(theirs.relations.diplomacy.state) do b = b or s.group_id == mine.id and s.relation == df.diplomacy_state_type.TotalWar end
    return a and b
end

-- --- the difficulty -------------------------------------------------------------------

local BANS = {'sieges', 'no_digging_invaders', 'no_deconstructing_invaders', 'no_building_invaders', 'no_freeing_invaders'}

-- the settings read back: nil and why when one did not take
local function set_difficulty(was, dig_days)
    local d = df.global.plotinfo.main.custom_difficulty
    was.preset, was.frequency = tonumber(d.difficulty_enemies), d.siege_frequency
    was.raids_before, was.raids_between = d.min_raids_before_siege, d.min_raids_between_sieges
    was.bans = {}
    for _, k in ipairs(BANS) do if d.flags[k] then table.insert(was.bans, k) end end
    was.dig = {speed = d.invader_dig_speed, sideways = d.invader_dig_path_weight_horizontal,
               down = d.invader_dig_path_weight_vertical, down_after_days = d.invader_vertical_dig_day_delay,
               build = d.invader_construct_path_weight, break_ = d.invader_deconstruct_path_weight}
    -- (0.114) what a place where theirs died or were caught costs them from then on: no page tells it (tools/siege_ways.py)
    was.dig.deaths = try(function()
        local l = {}
        for i = 0, #d.invader_death_path_weight - 1 do l[i + 1] = d.invader_death_path_weight[i] end
        return l
    end)
    d.difficulty_enemies = df.setting_difficulty_enemies_type.Custom
    d.siege_frequency, d.min_raids_before_siege, d.min_raids_between_sieges = 100, 0, 0
    for _, k in ipairs(BANS) do d.flags[k] = false end
    if dig_days then d.invader_vertical_dig_day_delay = dig_days end
    local wealth = df.global.plotinfo.tasks.wealth
    local have = {enemy_pop_trigger = #dfhack.units.getCitizens(true, true), enemy_prod_trigger = wealth.total,
                  enemy_trade_trigger = wealth.exported}
    for k, n in pairs(have) do
        was[k] = {}
        for i = 0, 2 do                          -- (levels 1-3: a siege needs the third)
            was[k][i + 1] = d[k][i]
            if d[k][i] <= 0 or d[k][i] > n then d[k][i] = math.max(1, n) end
        end
    end
    if d.siege_frequency ~= 100 or d.min_raids_before_siege ~= 0 or d.min_raids_between_sieges ~= 0 then return nil, 'the difficulty did not take' end
    for _, k in ipairs(BANS) do if d.flags[k] ~= false then return nil, 'the difficulty\'s ' .. k .. ' did not take' end end
    return true
end

-- --- the two ways ---------------------------------------------------------------------

local function fort_site() return dfhack.world.getCurrentSite() end

-- DF's own event for this civilisation, as DFHack's `force` queues one (which names none for this type)
local function send(run, civ)
    local v = df.timed_event_type.EvaluateAttackAndSendImmediateArmy
    local ent = df.historical_entity.find(civ.id)
    local tr = {id = civ.id, name = civ.name, race = civ.race, reach = civ.reach, tick = now(), at_war = war_with(civ.id)}
    table.insert(run.tried, tr)
    df.global.timed_events:insert('#', {new = true, type = v, season = df.global.cur_season,
                                        season_ticks = df.global.cur_season_tick, entity = ent, feature_ind = -1})
    local last = df.global.timed_events[#df.global.timed_events - 1]
    tr.queued = last ~= nil and last.type == v and last.entity ~= nil and last.entity.id == civ.id
    run.asked = tr.tick
    return tr.queued
end

-- the top civilisation of an entity (its PARENT link), as ai-missions' site_owner has it
local function civ_of(id)
    local e = df.historical_entity.find(id)
    if not e then return nil end
    if e.type == df.historical_entity_type.Civilization then return e end
    for _, l in ipairs(e.entity_links) do
        if l.type == df.entity_entity_link_type.PARENT then
            local p = df.historical_entity.find(l.target)
            if p and p.type == df.historical_entity_type.Civilization then return p end
        end
    end
end

-- an army of a snatching civilisation on its way to invade a site: the largest. {army, ctl, civ, n}
local function marching(only, least, most)
    local best
    for _, a in ipairs(df.global.world.armies.all) do
        pcall(function()
            local c = a.controller
            if not c or c.id ~= a.controller_id or c.goal ~= df.army_controller_goal_type.SITE_INVASION or a.flags.player then return end
            local g = c.data.goal_site_invasion
            if not g or g.flag.RETURNING_HOME then return end
            local civ = civ_of(c.entity_id)
            if not civ or not civ.entity_raw.flags.BABYSNATCHER or only and civ.id ~= only then return end
            local n = #a.members
            for _, q in ipairs(a.squads) do n = n + q.count end
            if n >= least and n <= most and (not best or n > best.n) then
                best = {army = a, ctl = c, civ = civ, n = n}
            end
        end)
    end
    return best
end

-- a world tile MARCH_FROM off on the fort's own landmass, or nil
local function start_tile(site)
    local M = reqscript('ai-missions')
    local land = M.landmass_at(site.pos.x, site.pos.y)
    if not land then return nil end
    local r = MARCH_FROM
    for _, d in ipairs({{r, 0}, {-r, 0}, {0, r}, {0, -r}, {r, r}, {-r, r}, {r, -r}, {-r, -r}}) do
        local x, y = site.pos.x + d[1], site.pos.y + d[2]
        if M.landmass_at(x, y) == land then return {x = x, y = y} end
    end
end

local function lead(run, m, t)
    local site, a, c = fort_site(), m.army, m.ctl
    local old = c.site_id
    -- (the orders above it name the same goal: a parent still aimed elsewhere might call it back)
    for _, id in ipairs({c.parent_id, c.master_id}) do
        local p = id and id >= 0 and df.army_controller.find(id)
        if p and p.site_id == old then p.site_id = site.id end
    end
    c.site_id = site.id
    local g = c.data.goal_site_invasion
    g.invasion_intent, g.invasion_stage = df.invasion_intent_type.OBLITERATION, df.invasion_stage_type.TRAVEL
    g.arrive_year, g.arrive_season_count = -1, -1
    local bx, by = t.x * BLOCKS + BLOCKS // 2, t.y * BLOCKS + BLOCKS // 2
    a.pos.x, a.pos.y, a.last_pos.x, a.last_pos.y = bx, by, bx, by
    for _, k in ipairs({'block_path_x', 'block_path_y', 'path_x', 'path_y'}) do a[k]:resize(0) end
    local tr = {id = m.civ.id, name = try(dfhack.translation.translateName, m.civ.name, true), race = 'GOBLIN', tick = now(),
                army = a.id, size = m.n, from = old, at_war = war_with(m.civ.id), queued = c.site_id == site.id and a.pos.x == bx}
    local cr = try(function() return df.creature_raw.find(m.civ.race).creature_id end)
    tr.race = cr or tr.race
    table.insert(run.tried, tr)
    run.asked = tr.tick
    return tr.queued
end

-- --- the hold (hold = 'inside') ---------------------------------------------------------
--
-- In the first run the squads met the army outside and beat it there, and with them kept in, the gates
-- would have shut: neither alone lets anybody in. So both, and only until somebody is inside:
--   * a kill order that names an invader of this siege is refused (ai-military's orders). At the first
--     look (BEAT) with an invader inside that ends for good, wherever the invader ordered on stands
--   * the surface gates' pieces are left as they are by the gate watcher, as the lure's are
--     (ai-gates' lure_holds): until HOLD_IN are inside at once, or HOLD_GATES after the first
-- All else is the AI's own throughout: alarm, shelter, stations inside, archers at the fortifications, traps.
--
-- No file of the bridge knows of this: two functions of two loaded modules are swapped in this game's
-- memory, by a staging that only a marked copy gets, and put back at the hold's end. Nothing is saved.
-- Each asks live() first, so a hold whose run is not this fort's, or whose looks have stopped, holds nothing.

local function live(run)
    if S ~= run or not run.hold or dfhack.isMapLoaded() ~= true then return false end
    if not run.mark or try(run.tools.mark) ~= run.mark then return false end
    local since = now() - run.looked
    return since >= 0 and since <= 3 * BEAT and run.state ~= 'over' and run.state ~= 'no_army'
end

local function of_this_siege(run, id)
    local u = df.unit.find(id)
    if not u or u.invasion_id < run.first_id then return false end
    for _, v in ipairs(df.global.plotinfo.invasions.list) do
        if v.id == u.invasion_id then return v.civ_id >= 0 end
    end
    return false
end

-- one half let go for good: 'squads' or 'gates'
local function let_go(run, half, why)
    local h = run.hold
    if h[half .. '_ended'] then return end
    h[half .. '_ended'], h[half .. '_why'] = now(), why
    if run.undo then pcall(run.undo[half]) end
end

local function hold_on(run)
    local M, G = reqscript('ai-military'), reqscript('ai-gates')
    local h, orders, holds = run.hold, M.orders, G.lure_holds
    local function mine_orders(squad_id, kill, clear, stay_at)
        if live(run) and not h.squads_ended and not clear then
            for _, id in ipairs(kill or {}) do
                if of_this_siege(run, id) then
                    h.refused = h.refused + 1
                    return {ok = false, rejected = true, error = 'the bench holds the squads in until an invader is inside (siege, hold=inside)'}
                end
            end
        end
        return orders(squad_id, kill, clear, stay_at)
    end
    local function mine_holds()
        local was = holds()
        if not live(run) or h.gates_ended then return was end
        local out = {}
        for id, v in pairs(was) do out[id] = v end
        for _, e in ipairs(G.GATES.entrances or {}) do
            if e.kind == 'surface' then for id in pairs(G.entrance_gate_ids(e)) do out[id] = true end end
        end
        return out
    end
    run.undo = {squads = function() if M.orders == mine_orders then M.orders = orders end end,
                gates = function() if G.lure_holds == mine_holds then G.lure_holds = holds end end}
    M.orders, G.lure_holds = mine_orders, mine_holds
    return M.orders == mine_orders and G.lure_holds == mine_holds
end

-- after each look: is it time to let go?
local function mind_hold(run)
    local h, t = run.hold, now()
    if not h then return end
    local b = run.breach
    if b then
        let_go(run, 'squads', 'inside')
        if #(run.within or {}) >= HOLD_IN or t - b.tick >= HOLD_GATES then let_go(run, 'gates', 'inside') end
    end
    local why = (run.state == 'over' or run.state == 'no_army') and run.state
        or run.arrived and t - run.arrived >= HOLD_MAX and 'time' or nil
    if why then
        let_go(run, 'squads', why)
        let_go(run, 'gates', why)
    end
end

-- a surface way in that stands open now: without one there is nothing to keep open
local function way_open(tools)
    local rows = tools.entrances and tools.entrances()
    if not rows then return nil end
    local gated = {}
    for _, e in ipairs(rows) do
        gated[e.id] = true
        if e.kind == 'surface' and e.shut == false then return true end
    end
    for _, e in ipairs(reqscript('ai-gates').GATES.entrances or {}) do
        if e.kind == 'surface' and not gated[e.id] then return true end       -- (a way in with no gate)
    end
    return false
end

-- --- the look -------------------------------------------------------------------------

local function names(enum, v) return tostring(enum[v] or v) end

-- armies or their controllers of a tried civilisation bound for the fort
-- (0.118) but those bound for it before this one was asked for: what is left of an army beaten or taken off keeps its
-- orders, and "an army on its way" for 56 days was the next civilisation's end
local function bound_now()
    local site, out = fort_site(), {}
    for _, c in ipairs(df.global.world.army_controllers.all) do if c.site_id == site.id then out[c.id] = true end end
    return out
end
local function coming(run)
    local site, mine, n = fort_site(), {}, 0
    for _, t in ipairs(run.tried) do mine[t.id] = true end
    local function ours(c)
        if not c or run.old and run.old[c.id] or c.site_id ~= site.id or c.goal ~= df.army_controller_goal_type.SITE_INVASION then return false end
        local civ = civ_of(c.entity_id)
        return civ ~= nil and mine[civ.id] == true
    end
    for _, a in ipairs(df.global.world.armies.all) do if ours(a.controller) then n = n + 1 end end
    for _, c in ipairs(df.global.world.army_controllers.all) do if ours(c) then n = n + 1 end end
    return n
end

-- every gated way in shut; nil when not read, false with a way in that has no gate or stands open
local function all_shut(run)
    local rows = run.tools.entrances and run.tools.entrances()
    if not rows or #rows == 0 then return nil end
    for _, e in ipairs(rows) do
        if e.kind ~= 'cavern' and e.shut ~= true then
            if e.shut == nil then return nil end
            return false
        end
    end
    return true
end

-- (0.114) THE MEASURE for "how long until they are in, and through what": each tile DF lists as cut, when first seen and
-- when its wall was gone; and where the ways they plan first meet something shut. {x, y, z, at, built, open_at, last}
CUTS_MAX, PLANS_MAX = 40, 12
local function shape_at(p)
    local tt = dfhack.maps.getTileType(p.x, p.y, p.z)
    local a = tt and df.tiletype.attrs[tt]
    return a and df.tiletype_shape[a.shape], a and df.tiletype_material[a.material]
end
-- (gate_flags.closed, not a bridge's `raised`; one that lies flat stops only who goes down or up through it)
local BARS = {Floodgate = 'floodgate', GrateWall = 'wall grate', BarsVertical = 'bars', GrateFloor = 'floor grate', BarsFloor = 'floor bars'}
local FLAT = {GrateFloor = true, BarsFloor = true, Hatch = true}
local function through(path, i, p)
    for _, k in ipairs({i - 1, i + 1}) do
        if k >= 0 and k < #path.x and path.x[k] == p.x and path.y[k] == p.y and path.z[k] == p.z - 1 then return true end
    end
    return false
end
local function first_shut(path)
    for i = 0, #path.x - 1 do
        local p = {x = path.x[i], y = path.y[i], z = path.z[i]}
        local shape, stuff = shape_at(p)
        if shape == 'WALL' then return p, stuff == 'CONSTRUCTION' and 'built wall' or 'rock' end
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        local kind = b and df.building_type[b:getType()]
        if kind == 'Bridge' and b.gate_flags.raised then return p, 'raised bridge' end
        if FLAT[kind] and not through(path, i, p) then kind = nil end
        if BARS[kind or 0] and b.gate_flags.closed then return p, BARS[kind] end
        -- (a door stands closed whenever nobody is in it: only a lock or a lever stops them)
        if (kind == 'Door' or kind == 'Hatch') and b.door_flags.closed and (b.door_flags.forbidden or b.door_flags.operated_by_mechanisms) then
            return p, kind:lower()
        end
    end
end
function note_cuts(run, v, t)
    run.cuts, run.meets = run.cuts or {}, run.meets or {}
    local by = {}
    for _, c in ipairs(run.cuts) do by[c.x .. ',' .. c.y .. ',' .. c.z] = c end
    for i = 0, math.min(v.next_dig_progress_ind, 300) - 1 do
        local p = {x = v.dig_progress_x[i], y = v.dig_progress_y[i], z = v.dig_progress_z[i]}
        local k = p.x .. ',' .. p.y .. ',' .. p.z
        if p.x >= 0 and not by[k] and #run.cuts < CUTS_MAX then
            local shape, stuff = shape_at(p)
            by[k] = {x = p.x, y = p.y, z = p.z, at = t, built = stuff == 'CONSTRUCTION' or nil}
            table.insert(run.cuts, by[k])
        end
        if by[k] and v.dig_progress[i] ~= by[k].last then by[k].last, by[k].last_at = v.dig_progress[i], t end
    end
    for _, c in ipairs(run.cuts) do
        local shape = not c.open_at and shape_at(c)           -- (nil: not read, and no hole)
        if shape and shape ~= 'WALL' then c.open_at = t end
    end
    for _, plan in ipairs(v.plan) do
        local p, what = first_shut(plan.path)
        local k = what and what .. (' x%d y%d z%d'):format(p.x, p.y, p.z)
        local n = 0
        for _ in pairs(run.meets) do n = n + 1 end
        if k and (run.meets[k] or n < PLANS_MAX) and not run.meets[k] then run.meets[k] = t end
    end
    run.caged = math.max(run.caged or 0, v.next_cage_spring_ind or 0)
end

-- (0.119) Each breach on a clock of its own. 28 Dec, army 13 of the groups: answered on day 7.47, all cleared, one man in again on
-- day 13.8, and "not answered within 3 days" was reckoned from day 6.8.
--   breach_log   the last LOG_MAX of them: {n, tick, id, last (somebody seen inside), most, ordered, cleared, unread}. A new one
--                begins when nobody was inside for PART ticks: in and out of a doorway is the same breach, on the same clock
--   unread       ticks of it, till it was answered, in which nobody could tell who was inside (known = false): neither
--                cleared nor "not answered" is said of those
PART, LOG_MAX = 600, 12
local function breach_clock(run, t, within, known, first)
    local log = run.breach_log
    local c = log[#log]
    if not known then
        if c and not c.cleared and not c.ordered then c.unread = (c.unread or 0) + BEAT end
        return
    end
    if #within == 0 then
        if c and not c.cleared then c.cleared = t end
        return
    end
    if not c or c.cleared and t - c.last > PART then
        run.breaches = (run.breaches or 0) + 1
        c = {n = run.breaches, tick = t, id = first.id, x = first.pos.x, y = first.pos.y, z = first.pos.z}
        table.insert(log, c)
        while #log > LOG_MAX do table.remove(log, 1) end
    end
    c.cleared, c.last, c.most = nil, t, math.max(c.most or 0, #within)
    if not c.ordered and run.tools.ordered then
        local on = run.tools.ordered(within)
        if on == nil then c.unread = (c.unread or 0) + BEAT       -- (the squads' orders could not be read)
        elseif #on > 0 then c.ordered = t end
    end
end

local function look(run)
    local t = now()
    -- DF's own record of the attacks made since the staging, by a civilisation
    local live, talk = {}, false
    run.sieges, run.raids = 0, 0
    for _, v in ipairs(df.global.plotinfo.invasions.list) do
        if v.id >= run.first_id and v.civ_id >= 0 then
            live[v.id] = v
            if v.flags.siege then run.sieges = run.sieges + 1 else run.raids = run.raids + 1 end
            talk = talk or try(function() return v.flags.want_parley end) == true
            run.digs = math.max(run.digs or 0, v.next_dig_progress_ind)
            pcall(note_cuts, run, v, t)
            for _, p in ipairs(v.plan) do
                for _, k in ipairs({'path_has_liquid', 'path_has_construction', 'path_has_gap', 'path_has_natural_wall'}) do
                    if p.flag[k] then run.plans[k] = true end
                end
            end
        end
    end
    -- (0.109.4) an army that asks for a parley stands at the map's edge and waits (24 Dec 2026: 14 days)
    run.parley = talk and (run.parley or t) or nil
    local G = reqscript('ai-gates')
    -- (0.119) a gate found broken asks for a new map: till that is made the old one holds, as in ai-breach-watch. 28 Dec, army 13 of
    -- the groups: 16 inside by a broken hatch with four squads on them, and read as nobody inside for a day
    local GT = G.GATES
    local inside = GT and GT.inside or nil              -- (whoever asked for the new map: the AI's own test, ai-breach-watch)
    if not inside then run.inside_unread = true end
    local ids, within, first, shown = {}, {}, nil, false
    for _, u in ipairs(df.global.world.units.active) do
        if live[u.invasion_id] then
            if not run.seen[u.id] then
                run.seen[u.id] = true
                run.total = run.total + 1
                local role = names(df.army_controller_section_role_type, u.invasion_role)
                local race = try(function() return df.creature_raw.find(u.race).creature_id end) or '?'
                run.roles[role], run.races[race] = (run.roles[role] or 0) + 1, (run.races[race] or 0) + 1
            end
            if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not u.flags1.caged and not u.flags1.chained then
                table.insert(ids, u.id)
                shown = shown or live[u.invasion_id].flags.siege and try(dfhack.units.isHidden, u) ~= true
                local okw, way = pcall(function() return reqscript('ai-siege-way').between(u.pos.x, u.pos.y, u.pos.z) end)      -- (0.114)
                -- (0.119) nor in the tunnel before a gate held shut: 28 Dec, army 7, "breached on day 6.75" was a goblin at x140,
                -- two tiles before the raised bridge; the first inside came by the stair on day 11.46
                if inside and inside[G.key(u.pos.x, u.pos.y, u.pos.z)] and not (okw and way) and not (G.before_shut and G.before_shut(u.pos)) then
                    table.insert(within, u.id)
                    first = first or u
                end
            end
        end
    end
    -- (0.110) how long together the inside was not known while they were here, at the longest
    local known = inside ~= nil or #ids == 0            -- (none of them on the map: none inside)
    if not known then                                    -- those last seen inside, as far as they live: no word on the others
        local was = {}
        for _, id in ipairs(run.within or {}) do was[id] = true end
        for _, id in ipairs(ids) do if was[id] then table.insert(within, id) end end
    end
    run.unread = #ids > 0 and not inside and (run.unread or 0) + BEAT or 0
    run.unread_for = math.max(run.unread_for or 0, run.unread)
    run.alive, run.most, run.within, run.ids = #ids, math.max(run.most or 0, #ids), within, ids
    if #ids > 0 then
        run.arrived, run.last_seen = run.arrived or t, t
        -- (0.118) of ambushers nobody has found yet the fort can't know: its alarm is wanted from here on
        -- (a siege's own: a raid before it starts no clock, and an alarm that was over by then answers nothing)
        if shown and not run.shown_at then
            run.shown_at = t
            if run.tools.alarm_on and run.tools.alarm_on() ~= true then run.alarm_at = nil end
        end
        if run.sieges > 0 then run.siege_at = run.siege_at or t end
        if not run.alarm_at and run.tools.alarm_on and run.tools.alarm_on() == true then run.alarm_at = t end
        run.state = 'here'
    end
    breach_clock(run, t, within, known, first)
    if first and not run.breach then
        run.breach = {tick = t, id = first.id, race = try(function() return df.creature_raw.find(first.race).creature_id end),
                      role = names(df.army_controller_section_role_type, first.invasion_role), shut = all_shut(run),
                      x = first.pos.x, y = first.pos.y, z = first.pos.z}
    end
    local b = run.breach
    if b then
        -- (ordered: the first order of all; cleared: nobody inside now. Each breach's own answer is in breach_log)
        b.most = math.max(b.most or 0, #within)
        -- (0.109.4) did the AI look while somebody was inside? brain_tick is the date of its last report
        -- (ai-gates' brain_seen): one built between two looks that both found an invader inside. The first
        -- real breach was over in 96 ticks, between two reports: that is no failing to see
        local seen = G.GATES.brain_tick
        if not known then                               -- (no part of the stretch, and no look of the AI's counts in it)
            run.in_since, run.in_at = run.in_since and run.in_since + BEAT, nil
        elseif #within > 0 then
            if run.in_at and type(seen) == 'number' and seen >= run.in_at and seen <= t then b.looked = b.looked or seen end
            run.in_since, run.in_at = run.in_since or t, t
            b.longest = math.max(b.longest or 0, t - run.in_since)
        else
            run.in_since, run.in_at = nil, nil
        end
        -- (0.109.4) the game's own watch wrote it down (ai-breach-watch): seen, whatever the brain's looks
        b.watched = b.watched or try(function() return reqscript('ai-breach-watch').since(b.tick - 2 * BEAT).tick end)
        local c = run.breach_log[#run.breach_log]
        b.ordered = b.ordered or c and c.ordered
        if not known then b.cleared = nil
        elseif #within == 0 then b.cleared = b.cleared or t elseif b.cleared then b.cleared = nil end   -- (in again)
    end
    if run.arrived then
        if #ids == 0 and t - run.last_seen >= OVER then run.state = 'over' end
        return
    end
    if coming(run) > 0 then
        run.state, run.army_at = 'army', run.army_at or t
        return
    end
    -- (an army that was seen may leave DF's lists as it enters the map: not asked again for a while)
    if t - math.max(run.asked, run.army_at or 0) < WAIT then return end
    run.tried[#run.tried].outcome = run.army_at and 'an army that never came' or 'no army'
    if run.way == 'event' and #run.left > 0 then
        run.army_at = nil
        send(run, table.remove(run.left, 1))
        run.state = 'waiting'
    else
        run.state = 'no_army'
    end
end

local function every(run)
    local function beat()
        if S ~= run or run.state == 'over' or run.state == 'no_army' then return end
        run.looked = now()
        local ok, err = pcall(look, run)
        if ok then ok, err = pcall(mind_hold, run) end
        if not ok then
            run.errors, run.error = (run.errors or 0) + 1, tostring(err):sub(1, 300)
            if run.errors >= 20 then
                if run.hold then
                    let_go(run, 'squads', 'errors')
                    let_go(run, 'gates', 'errors')
                end
                return
            end
        end
        dfhack.timeout(BEAT, 'ticks', beat)
    end
    dfhack.timeout(BEAT, 'ticks', beat)
end

function facts()
    local r = S
    if not r then return nil end
    return {state = r.state, way = r.way, since = r.tick, tried = r.tried, left = #r.left, sieges = r.sieges, raids = r.raids,
            army_at = r.army_at, arrived = r.arrived, shown_at = r.shown_at, shown_told = true, siege_at = r.siege_at, last_seen = r.last_seen, alarm_at = r.alarm_at,
            total = r.total, alive = r.alive, most = r.most, roles = r.roles, races = r.races, plans = r.plans, digs = r.digs, cuts = r.cuts, meets = r.meets, caged = r.caged,
            inside = r.within and #r.within or 0, inside_unread = r.inside_unread, unread = r.unread, breach = r.breach,
            breach_log = #r.breach_log > 0 and r.breach_log or nil, hold = r.hold, parley = r.parley,
            first_id = r.first_id, breaches = r.breaches, unread_for = r.unread_for, errors = r.errors, error = r.error}
end

-- somebody of this invasion alive on the map
function anybody_of(id)
    for _, u in ipairs(df.global.world.units.active) do
        -- (0.118: not one in a cage: the first a cage trap caught would have had every army after refused)
        if u.invasion_id == id and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not u.flags1.caged and not u.flags1.chained then return true end
    end
    return false
end

-- (0.110) for the bench between two dangers: the run under way is over, whatever stands, and the hold let go
function end_run()
    local r = S
    if not r or r.state == 'over' or r.state == 'no_army' then return end
    if r.hold then
        let_go(r, 'squads', 'over')
        let_go(r, 'gates', 'over')
    end
    r.state = 'over'
end

-- (0.110) the besiegers seen so far, for ai-scenario-how
function ids()
    local out = {}
    for id in pairs(S and S.seen or {}) do if not (S.counted and S.counted[id]) then table.insert(out, id) end end
    return out
end

-- (0.110) the same siege after a save and a load: `f` is what facts() last told before it. No hold.
-- (0.118) counted: the ids of those ai-scenario-how had counted as ended by then: told twice else, their corpses lie there
function resume(f, tools, counted)
    if type(f) ~= 'table' or type(f.first_id) ~= 'number' or type(f.arrived) ~= 'number' then return reject('siege_resume: no siege to go on with') end
    local run = {way = f.way, tools = tools or {}, tick = f.since or now(), first_id = f.first_id, tried = f.tried or {{}}, left = {}, state = 'here',
                 seen = {}, total = f.total or 0, alive = 0, most = f.most, roles = f.roles or {}, races = f.races or {}, plans = f.plans or {},
                 sieges = f.sieges or 0, raids = f.raids or 0, digs = f.digs, arrived = f.arrived, siege_at = f.siege_at, last_seen = now(), alarm_at = f.alarm_at,
                 breach = f.breach, breaches = f.breaches, breach_log = f.breach_log or {}, looked = now(), asked = f.since or now()}
    local here = {}                     -- DF's own record of these attacks, as look() takes it
    for _, v in ipairs(df.global.plotinfo.invasions.list) do here[v.id] = v.id >= f.first_id and v.civ_id >= 0 or nil end
    for _, u in ipairs(df.global.world.units.active) do
        if here[u.invasion_id] then
            run.seen[u.id] = true                                             -- (counted before the save)
            if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not u.flags1.caged and not u.flags1.chained then run.alive = run.alive + 1 end
        end
    end
    if run.alive == 0 then return {ok = false, alive = 0, error = 'none of the army is on the map after the load'} end
    run.unread, run.inside_unread = f.unread, f.inside_unread
    -- (0.119) told by an older copy, without the log: the breach goes on from its own day. Of a later one that copy had no day:
    -- the time till now is counted as unread, so that it ends in "not known" and never in a pass by a fresh clock
    local b = f.breach
    if #run.breach_log == 0 and type(b) == 'table' and type(b.tick) == 'number' then
        local again = (f.breaches or 1) > 1 and not b.cleared
        run.breaches = f.breaches or 1
        run.breach_log[1] = {n = run.breaches, tick = b.tick, id = b.id, x = b.x, y = b.y, z = b.z, most = b.most, last = b.cleared or now(),
                             cleared = b.cleared, ordered = not again and b.ordered or nil, unread = again and math.max(0, now() - b.tick) or nil}
    end
    run.unread_for, run.cuts, run.meets, run.caged, run.shown_at, run.counted = f.unread_for, f.cuts, f.meets, f.caged, f.shown_at, {}
    for _, id in ipairs(counted or {}) do run.counted[id] = true end
    S = run
    every(run)
    return {ok = true, what = 'siege', units = {}, resumed = true, alive = run.alive}
end

function stage(a, dry, tools)
    local way = a.way or 'event'
    if way ~= 'event' and way ~= 'march' then return reject('siege: way event or march') end
    local least = math.tointeger(tonumber(a.min_citizens or MIN_CITIZENS))
    if not least or least < 1 then return reject('siege: min_citizens is a number') end
    local only = a.civ ~= nil and math.tointeger(tonumber(a.civ)) or nil
    if a.civ ~= nil and not only then return reject('siege: civ is an id') end
    local dig_days = a.dig_days ~= nil and math.tointeger(tonumber(a.dig_days)) or nil
    if a.dig_days ~= nil and (not dig_days or dig_days < 0) then return reject('siege: dig_days is a number') end
    if a.hold ~= nil and a.hold ~= 'inside' then return reject('siege: hold is inside, or left out') end
    if S and S.state ~= 'over' and S.state ~= 'no_army' then return reject('a siege is staged already') end
    local n = #dfhack.units.getCitizens(true, true)
    if n < least then return {ok = false, error = ('only %d citizens: a siege is for a grown fort (%d)'):format(n, least)} end
    if #df.global.plotinfo.invasions.list > 0 then
        for _, v in ipairs(df.global.plotinfo.invasions.list) do
            -- (0.110) an army the bench took off the map may stay marked as active: after a run of ours, who is here decides
            -- (0.118: a run before a save and a load too: the staging's own note is in the save, S is not)
            if v.flags.active and v.civ_id >= 0 and (not (S or tools and tools.staged and try(tools.staged)) or anybody_of(v.id)) then return reject('an attack is under way already') end
        end
    end
    if not fort_site() then return {ok = false, error = 'no site'} end
    local list, m, t = {}, nil, nil
    if way == 'event' then
        list = rank(reqscript('ai-siege-odds').survey().civs, only)
        if #list == 0 then return {ok = false, error = 'no civilisation holds a site on the fort\'s landmass: no army can walk here'} end
    else
        local lo = math.tointeger(tonumber(a.min_size or 1))
        local hi = math.tointeger(tonumber(a.max_size or math.maxinteger))
        if not lo or not hi or lo < 1 or hi < lo then return reject('siege: bad march size range') end
        m = marching(only, lo, hi)
        if not m then
            return {ok = false, error = (a.min_size or a.max_size)
                and ('no marching goblin army of %d–%d'):format(lo, hi)
                or 'no goblin army is on its way to invade a site now'}
        end
        t = start_tile(fort_site())
        if not t then return {ok = false, error = 'no land beside the fort to lead the army to'} end
    end
    local mark = a.hold and tools and tools.mark and try(tools.mark) or nil
    if a.hold then
        if not mark then return {ok = false, error = 'siege hold=inside: no scenario mark could be read: nothing is held'} end
        if not way_open(tools) then
            return reject('siege hold=inside: no surface way in reads open now: nobody could get in')
        end
    end
    if dry then
        return {ok = true, dry_run = true, what = 'siege', way = way, hold = a.hold, civs = list, army = m and {id = m.army.id, size = m.n, civ = m.civ.id}}
    end
    local was = {}
    local took, why = set_difficulty(was, dig_days)
    if not took then return {ok = false, error = why, was = was} end
    local run = {way = way, tools = tools or {}, tick = now(), first_id = df.global.plotinfo.invasions.next_id, tried = {}, left = list,
                 state = 'waiting', seen = {}, total = 0, alive = 0, roles = {}, races = {}, plans = {}, breach_log = {}, sieges = 0, raids = 0,
                 old = try(bound_now), looked = now(), mark = mark, hold = a.hold and {what = a.hold, refused = 0} or nil}
    local good
    if way == 'event' then good = send(run, table.remove(list, 1)) else good = lead(run, m, t) end
    local tr = run.tried[1]
    if not good then return {ok = false, error = 'the army event or the army\'s goal did not read back', was = was, tried = run.tried} end
    S = run
    if run.hold and try(hold_on, run) ~= true then
        let_go(run, 'squads', 'errors')
        let_go(run, 'gates', 'errors')
        S = nil
        return {ok = false, error = 'siege hold=inside: the hold did not take', was = was, tried = run.tried}
    end
    every(run)
    return {ok = true, what = 'siege', units = {}, name = tr.name, way = way, civ = tr.id, race = tr.race, reach = tr.reach,
            at_war = tr.at_war, army = tr.army, size = tr.size, hold = a.hold, was = was}
end
