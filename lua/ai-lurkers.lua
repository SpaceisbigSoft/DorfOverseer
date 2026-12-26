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
-- sent(u)               sent now: followed from here on (book: only the record, before the order; unbook: it came to nothing)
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
-- (0.115) The owner, 25 Dec: one who won't leave is walled in for good, with no job. Till now only where a werebeast's
-- cell was to spare at that hour. So a cell of his own is dug from the moment he is known (cells_for, counted by the
-- watcher in ai-feat-weres beside the cursed's; spare again if he goes), and the watcher moves him in as soon as it is
-- ready (ai-killers to_walls). `mad = 'vampire'` on the watcher's record: no moon, no time limit, no rescue, no brain
-- that forgot him lets him out; only: no vampire any more, or DF has him hunger or thirst (then never walled in again).
-- walls_on()            the brain's switch lurkers_wall_on, kept with the watcher's record
-- cells_for(d)          the vampires of ours with no wall of their own yet: a list
-- walled_ids()          {id = true}: behind a wall for good: no worker, no patient, not cut off, nobody waits for them
-- apart(u)              does DF's walk map part his tile from the fort? true, false, nil: not read
-- Only one this file sent is ever sent on or taken back. Nobody is killed here.
--
-- (0.113) What the logs say of leaving: five orders in all of them. Fort A, 24 Dec: Zuglar, a migrant vampire 500 ticks
-- on the map, two tiles from its edge, sent with these same flags, `visitor` too: no word of him and no alarm for the
-- undead in the year after, so he went. Inod, four times: an old dweller, never. The flags are the same: what differs
-- is what he is busy with. DFHack's own younger tool (`emigration nobles`, 2025) lets go the job and ends the
-- `social_activities` too, which `emigration` does not. That is taken over here; that it was the hold is likely, not proven.
-- (a step's `hold` false, the first order's `follow` false: the old way, none of this)
-- free(u)               let go of all that keeps him: posts, squad, job, company, whom he follows
-- hold(u, spot)         told to go, then looked at every BEAT ticks for a day: company or work that took him again is ended
--                       again; the countdown DF does not count is set to 0; no way to the edge chosen by DF itself: its
--                       station is set to HeadForEdge; set down at the edge and gone from it: set back, BACK_MAX times.
--                       What he did is kept: `trace` {t, st (DF's station), goal, act, edge (tiles to the edge), did}
-- everyone sent is followed, a vampire or not; one no vampire is taken back as a citizen in the end, and not sent again
-- tally(name_of)        {sent, went, kept, list = the last who went: {id, name, days, step}, kept_ticks (since the last one kept)}
-- Game 4, 25 Dec: sent at 18:40:37 the moment he was cursed; by the next step DF's BLOODSUCKER flag was off him (his name
-- had lost the word too), and every step was refused as "no vampire": for 20 days, no edge, no cell. Who was sent is known
-- by the record alone now, and a step that can't be done counts as tried: the next one is asked for.
-- cursed(u)             a vampire by DF's flag or by a syndrome he carries (ai-killers' curse_kind)
-- One thing at a time (0.113, second look), so that a game tells which one makes him walk. TRIES, each for a part of the
-- day of its step, each added to those before, `try` in the row, `by` in the tally of who went (the one at work then):
--   the order   flags (forest, no guest, the countdown 2: DFHack's emigration), company (ended again and again), countdown (0)
--   walk        station (HeadForEdge set by us), no_civ (civ_id -1, as the old exile.lua of 2013 did)
--   edge        edge (set down there, his civilisation given back), edge_no_civ
-- One who comes nearer is left at what he is at. His civilisation comes back with the next step and when he is taken back.
-- `child`: has he a living child anywhere (DF's own Expel refuses such a parent, bug 10848: ours asks nobody).
-- sent_out(u)           sent and not back: no squad is ever set on him (ai-military-duty kill_target_ok)
-- family(u)             has he a child in the fort (DF's own Expel takes the family along, emigration tears it apart)
--@ module = true

local U = reqscript('ai-util')

KEY = 'ai-overseer/expelled'
STEPS = {walk = true, edge = true, take_back = true}
BACK_SOON = 2400              -- (0.113) here again so soon after he went: he had not gone. Later: a new visit, none of ours
FORGET = 403200               -- a year after he went, the record goes

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function V() return reqscript('ai-feat-weres') end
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

-- what he does in company (a performance, a prayer, a talk): its DF name or nil
local function company(u)
    return try(function()
        for _, id in ipairs(u.social_activities) do
            local a = df.activity_entry.find(id)
            if a and #a.events > 0 then return df.activity_event_type[a.events[0]:getType()] end
        end
    end)
end

-- as emigrate-nobles does: the first event of each marked ended; and his job let go
local function loosen(u)
    local n = 0
    pcall(function()
        for _, id in ipairs(u.social_activities) do
            local a = df.activity_entry.find(id)
            if a and #a.events > 0 and not a.events[0].flags.dismissed then
                a.events[0].flags.dismissed = true
                n = n + 1
            end
        end
    end)
    local job = try(function() return U.drop_job(u, true) end) == true
    pcall(function() u.following = nil end)
    pcall(function() u.relationship_ids.GroupLeader = -1 end)
    return n, job
end

function free(u)
    local n = free_him(u)
    loosen(u)
    return n
end

function family(u)
    for _, c in ipairs(try(dfhack.units.getCitizens, true) or {}) do
        if (try(dfhack.units.isChild, c) or try(dfhack.units.isBaby, c))
                and (try(function() return c.relationship_ids.Mother end) == u.id or try(function() return c.relationship_ids.Father end) == u.id) then
            return true
        end
    end
    return false
end

function ready(u)
    if office(u) then return 'he holds an office of the fort, which would go with him: locked in a cell instead' end
    if kept(u.id) then return 'he was sent away once and did not go: locked in a cell instead' end
    free_him(u)
end

-- on record, before he is let go of: false when it could not be saved (then he is not sent)
function book(u, follow, name)
    local d = load_state()
    d.who[tostring(u.id)] = {tick = now(), name = name}
    if follow then d.who[tostring(u.id)].any, d.who[tostring(u.id)].child = not cursed(u), child(u) end
    return U.site_put(KEY, d) ~= false
end

-- DF did not take the order: he was never sent
function unbook(u)
    local d = load_state()
    d.who[tostring(u.id)] = nil
    return U.site_put(KEY, d) ~= false
end

function sent(u, follow, name)
    book(u, follow, name)
    if follow then hold(u) end
end

function kept(id)
    local r = load_state().who[tostring(id)]
    if type(r) ~= 'table' then return false end
    if r.step == 'take_back' then return true end
    local u = df.unit.find(id)               -- (0.113) sent, and one of the fort again without our doing: DF took him back
    return u ~= nil and r.any ~= nil and dfhack.units.isCitizen(u, true) == true
end

function cursed(u)
    return dfhack.units.isBloodsucker(u) == true or try(function() return reqscript('ai-killers').curse_kind(u) end) == 'vampire'
end

-- gone, and that is over: whoever he is when he comes back, he is not on his way out for us (never taken back in either)
local function over(r, t) return r.went ~= nil and t - r.went >= BACK_SOON end

-- (0.115) a vampire who had gone is here once more, a guest now: taken back in, for his wall (never a trader or an enemy)
local comes_back
-- Game 6 (0.114, twice): Kol and Inod stood at the map's edge on day 2, DF's curse flag and their word gone from them, the same
-- tile a day on, their countdown not counted: they HAD gone. DF takes one who leaves off world.units.active, his unit is still
-- found, `inactive` not set yet. So both were "taken back in" off the map: citizens on paper, in no list of the AI's, called
-- missing by DF weeks later, and the bench judged them by the tile they had left from. true, false; nil: the list was not read
local function on_map(u)
    return try(function()
        if u.flags1.left == true then return false end
        for _, o in ipairs(df.global.world.units.active) do if o.id == u.id then return true end end
        return false
    end)
end
local function here(u) return u ~= nil and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and on_map(u) ~= false end

comes_back = function(u, r, t)
    if not over(r, t) or r.any ~= false or not walls_on() or dfhack.units.isCitizen(u, true) or not cursed(u) then return false end
    return try(function()
        return not (dfhack.units.isHidden(u) or dfhack.units.isMerchant(u) or dfhack.units.isDiplomat(u) or dfhack.units.isInvader(u)
                    or u.flags1.caged or u.flags1.chained)
    end) == true
end

function leaving(name_of)
    local d, out, t, changed = load_state(), {}, now(), false
    for uid, r in pairs(d.who) do
        local u = df.unit.find(tonumber(uid))
        if type(r) ~= 'table' or t - (tonumber(r.tick) or 0) > FORGET and not here(u) or u and dfhack.units.isDead(u) then
            d.who[uid], changed = nil, true
        elseif not here(u) then
            -- (0.113) alive and off the map, or DF has forgotten him: he went
            if not r.went and r.step ~= 'take_back' then r.went, changed = t, true end
        elseif comes_back(u, r, t) then
            table.insert(out, {id = u.id, name = name_of(u), back = true, ticks = t - r.went, x = u.pos.x, y = u.pos.y, z = u.pos.z})
        elseif not over(r, t) and not dfhack.units.isCitizen(u, true) then
            if r.went then r.went, changed = nil, true end
            table.insert(out, look_of(u, r, {id = u.id, name = name_of(u), ticks = t - r.tick, step = r.step, no_edge = r.no_edge,
                               step_ticks = r.step_tick and t - r.step_tick or nil, x = u.pos.x, y = u.pos.y, z = u.pos.z}))
        end
    end
    if changed then save(d) end
    table.sort(out, function(a, b) return a.id < b.id end)
    return out
end

function tally(name_of)
    local out, t, last = {sent = 0, went = 0, kept = 0, list = {}}, now(), nil
    for uid, r in pairs(load_state().who) do
        if type(r) == 'table' then
            out.sent = out.sent + 1
            if r.step == 'take_back' then
                out.kept = out.kept + 1
                if r.any and r.step_tick then last = math.max(last or 0, r.step_tick) end
            elseif r.went then
                out.went = out.went + 1
                table.insert(out.list, {id = tonumber(uid), name = r.name, days = (r.went - (r.tick or r.went)) // 1200, step = r.step, by = r.try, child = r.child or nil, at = r.went})
            end
        end
    end
    out.kept_ticks = last and t - last or nil
    table.sort(out.list, function(a, b) return a.at > b.at or a.at == b.at and a.id < b.id end)
    while #out.list > 5 do table.remove(out.list) end
    return out
end

local function told_to_go(u)
    pcall(function() u.flags1.forest = true end)
    pcall(function() u.flags2.visitor = false end)
    pcall(function() u.animal.leave_countdown = 2 end)
end

-- --- held to it (0.113) ---------------------------------------------------------------------

BEAT, HOLD, AGAIN, BACK_MAX, AWAY, TRACE = 10, 1200, 50, 5, 6, 12
TRIES = {order = {{'flags', 400}, {'company', 400}, {'countdown', 400}}, walk = {{'station', 600}, {'no_civ', 600}},
         edge = {{'edge', 600}, {'edge_no_civ', 600}}}
WORDS = {flags = 1, company = 2, countdown = 3, station = 4, no_civ = 5, edge = 6, edge_no_civ = 7}
COMES = 8                      -- tiles nearer the edge within one try: he is on his way
HELD = HELD or {}              -- [unit id] = {since, last, n, spot, back, trace}; gone with the map, not saved

local function halted()
    local ok, h = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or h ~= false
end

local function edge_far(u) return try(function() return reqscript('ai-last-seen').edge_distance(u.pos.x, u.pos.y) end) end
local function station(u) return try(function() return df.unit_station_type[u.idle_area_type] end) end

local function seen(u)
    return {st = station(u), goal = try(function() return df.unit_path_goal[u.path.goal] end),
            act = company(u) or try(function() return u.job.current_job and df.job_type[u.job.current_job.job_type] end) or nil, edge = edge_far(u)}
end

function look_of(u, r, row)
    local s, h = seen(u), HELD[u.id]
    row.any = r.any or nil     -- (no vampire: one the Growth slider sent)
    row.st, row.goal, row.act, row.edge = s.st, s.goal, s.act, s.edge
    -- (the station may be ours: he is on his way only if he came nearer since the last report)
    if h and s.edge then
        row.heading = h.far ~= nil and (s.st == 'HeadForEdge' and s.edge < h.far or h.far - s.edge >= 20) or nil
        h.far = math.min(h.far or s.edge, s.edge)
    end
    if h then row.try = h.what or nil end
    row.child = r.child or nil
    if h then row.trace, row.set_back, row.ended = h.trace, h.back > 0 and h.back or nil, h.ended > 0 and h.ended or nil end
    return row
end

local function note(h, t, s, did)
    local mark = tostring(s.st) .. '|' .. tostring(s.goal) .. '|' .. tostring(s.act)
    if mark == h.mark and not did then return end
    h.mark = mark
    if #h.trace >= TRACE then table.remove(h.trace, 2) end      -- (the first look stays)
    table.insert(h.trace, {t = t - h.since, st = s.st, goal = s.goal, act = s.act, edge = s.edge, did = did, try = h.what})
end

-- a living child of his, in the fort or out in the world: true, false, nil (not read)
function child(u)
    return try(function()
        for _, l in ipairs(df.historical_figure.find(u.hist_figure_id).histfig_links) do
            if df.histfig_hf_link_type[l:getType()] == 'CHILD' then
                local c = df.historical_figure.find(l.target_hf)
                if c and c.died_year == -1 then return true end
            end
        end
        return false
    end)
end

function sent_out(u)
    local r = load_state().who[tostring(u.id)]
    return type(r) == 'table' and r.any ~= nil and r.step ~= 'take_back' and not over(r, now()) and not dfhack.units.isCitizen(u, true)
end

-- his civilisation taken off (kept on the record), or given back
local function civ(u, off)
    local d = load_state()
    local r = d.who[tostring(u.id)]
    if type(r) ~= 'table' then return false end
    if off and u.civ_id ~= -1 then
        r.civ = u.civ_id
        save(d)
        u.civ_id = -1
        return true
    elseif not off and r.civ and u.civ_id == -1 then
        u.civ_id = r.civ
        return true
    end
    return false
end

-- which try is it now: the next when the last has had its time, unless he comes nearer
local function try_now(u, h, s, t)
    local list = TRIES[h.kind]
    if h.at > 0 and s.edge and h.from and h.from - s.edge >= COMES then
        h.since_try, h.from = t, s.edge
        return
    end
    local cur = list[h.at]
    if cur and t - h.since_try < cur[2] or not list[h.at + 1] then return end
    local nxt = list[h.at + 1][1]
    if nxt == 'no_civ' or nxt == 'edge_no_civ' then
        if h.no_civ == false then return end
        civ(u, true)
    end
    h.at, h.since_try, h.from, h.what = h.at + 1, t, s.edge, nxt
    local d = load_state()
    local r = d.who[tostring(u.id)]
    if type(r) == 'table' then r.try = nxt save(d) end
    return nxt
end

local function to_station(u, spot)
    return pcall(function()
        u.idle_area.x, u.idle_area.y, u.idle_area.z = spot.x, spot.y, spot.z
        u.idle_area_threshold = 0
        u.idle_area_type = df.unit_station_type.HeadForEdge
    end)
end

-- one look: true while he is to be looked at again
local function beat(id, h, t)
    local u, r = df.unit.find(id), load_state().who[tostring(id)]
    if t < h.last or type(r) ~= 'table' or r.step == 'take_back' or t - h.since > (h.at > 0 and t - h.since_try < 400 and 3 * HOLD or HOLD) or not here(u) then return false end
    h.last, h.n = t, h.n + 1
    if dfhack.units.isCitizen(u, true) or u.flags1.caged or u.flags1.chained then return false end
    local s, did = seen(u), nil
    if halted() then return true end
    local new = try_now(u, h, s, t)
    local n_try = WORDS[h.what] or 1
    if try(function() return u.flags1.forest end) ~= true or try(function() return u.flags2.visitor end) then
        told_to_go(u)
        did = 'flags set again'
    elseif n_try >= 3 and (try(function() return u.animal.leave_countdown end) or 0) > 0 then
        pcall(function() u.animal.leave_countdown = 0 end)
        did = 'countdown to 0'
    elseif h.spot and h.back < BACK_MAX and (s.edge or 0) > AWAY then
        loosen(u)
        if try(dfhack.units.teleport, u, xyz2pos(h.spot.x, h.spot.y, h.spot.z)) == true then h.back, did = h.back + 1, 'set back at the edge' end
    elseif n_try >= 2 and s.act and (not h.ended_at or t - h.ended_at >= AGAIN) then
        local n, job = loosen(u)
        h.ended_at = t
        if n > 0 or job then h.ended, did = h.ended + 1, s.act .. ' ended' end
    elseif n_try >= 4 and s.st ~= 'HeadForEdge' and (not h.sent_at or t - h.sent_at >= AGAIN) then
        h.way = h.way or h.spot or edge_of(u)
        h.sent_at = t
        if h.way and to_station(u, h.way) then did = 'station HeadForEdge set' end
    end
    note(h, t, s, new and ('now: ' .. new .. (did and ', ' .. did or '')) or did)
    return true
end

local TOKEN
local function arm()
    local token = {}
    TOKEN = token
    pcall(dfhack.timeout, BEAT, 'ticks', function()
        if TOKEN ~= token then return end
        local more = false
        for id, h in pairs(HELD) do
            if not h.over then
                local ok, yes = (dfhack.ai_watched or pcall)(function() return beat(id, h, now()) end, 'sent_away')
                if ok and yes then more = true else h.over = true end
            end
        end
        if more then arm() end
    end)
end

function hold(u, spot, kind, no_civ)
    local old = HELD[u.id]
    civ(u, false)
    told_to_go(u)
    local h = {since = now(), last = now(), n = 0, spot = spot, back = 0, ended = 0, trace = {}, kind = kind or 'order', at = 0, no_civ = no_civ}
    try_now(u, h, seen(u), h.since)
    note(h, h.since, seen(u), old and 'told again' or 'told')
    h.far = edge_far(u)
    HELD[u.id] = h
    arm()
end

function edge_of(u)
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
    if dfhack.units.isCitizen(u, true) then return reject('he is one of the fort again') end
    local back = a.step == 'take_back' and comes_back(u, r, now())
    if not back and over(r, now()) then return reject('he went, and is here on another visit') end
    if a.hold == false and not dfhack.units.isBloodsucker(u) then return reject('no vampire sent away is here by that id') end
    if u.flags1.caged or u.flags1.chained then return reject('he is held') end
    if a.hold ~= false and r.step == 'take_back' and a.step ~= 'take_back' then return reject('he was taken back once: not sent on again') end
    local out = {ok = true, unit_id = id, step = a.step, dry_run = dry or nil}
    out.was = {x = u.pos.x, y = u.pos.y, z = u.pos.z, forest = try(function() return u.flags1.forest end),
               visitor = try(function() return u.flags2.visitor end), countdown = try(function() return u.animal.leave_countdown end),
               goal = try(function() return df.unit_path_goal[u.path.goal] end)}
    if not dry then civ(u, false) end        -- (his civilisation back whatever comes of the step: it stayed off when the edge failed)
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
        if try(dfhack.units.teleport, u, xyz2pos(spot.x, spot.y, spot.z)) ~= true then
            if a.hold ~= false then r.step, r.step_tick, r.no_edge = 'edge', now(), true; save(d) end      -- (tried)
            return {ok = false, error = 'the move was refused'}
        end
        if a.hold ~= false then loosen(u) hold(u, out.spot, 'edge', a.no_civ) else told_to_go(u) end
    elseif dry then return out
    elseif a.step == 'walk' then
        out.posts = free_him(u)
        if a.hold ~= false then loosen(u) hold(u, nil, 'walk', a.no_civ) else told_to_go(u) end
    else
        local ok, err = pcall(function() reqscript('makeown').make_own(u) end)
        pcall(function() u.animal.leave_countdown = 0 end)
        if dfhack.units.isCitizen(u, true) ~= true then
            return {ok = false, error = 'he does not read as a citizen again' .. (ok and '' or ': ' .. tostring(err):sub(1, 120))}
        end
    end
    if a.step == 'take_back' then out.vampire = cursed(u) end       -- (no longer one: a plain dwarf again, no cell for him)
    d = load_state()                     -- (the hold wrote its try)
    r = d.who[tostring(id)] or r
    r.step, r.step_tick = a.step, now()
    if back then r.went = nil end
    save(d)
    return out
end

-- --- behind rock (0.112) ------------------------------------------------------------------

THIRSTY, HUNGRY = 40000, 60000
function needs_food(u)
    return try(function() return u.counters2.thirst_timer > THIRSTY or u.counters2.hunger_timer > HUNGRY end) == true
end

function walls_on() return try(function() return V().load_state().no_walls end) ~= true end

-- (0.115) he hungered behind a wall once: to DF he is no vampire, a cell with a door and food for him
function hungered(id) return try(function() return load_state().hungered[tostring(id)] end) ~= nil end

local function ours(uid)                 -- on the watcher's record as walled in for good
    local r = try(function() return V().load_state().inside[uid] end)
    return type(r) == 'table' and r.mad == 'vampire'
end

function walled(u)
    -- (0.113) one who thirsts or hungers is no vampire to DF, whatever he carries: never left behind rock without food
    if cursed(u) ~= true then return false end
    local uid = tostring(u.id)
    if needs_food(u) then
        if ours(uid) and not hungered(uid) then
            local d = load_state()
            d.hungered = type(d.hungered) == 'table' and d.hungered or {}
            d.hungered[uid] = now()
            save(d)
        end
        return false
    end
    if ours(uid) then return true end
    local c = reqscript('ai-killers').state().cells[uid]
    return type(c) == 'table' and c.kind == 'vault'
end

function walled_ids()
    local out = {}
    for uid, r in pairs(try(function() return V().load_state().inside end) or {}) do
        if type(r) == 'table' and r.mad == 'vampire' then out[tonumber(uid) or uid] = true end
    end
    return out
end

-- every vampire the AI knows among the fort's own, and those sent away and still about
function cells_for(d)
    local ids, out = {}, {}
    for uid, s in pairs(try(function() return reqscript('ai-killers').state().seen end) or {}) do
        if type(s) == 'table' and s.confidence == 'certain' then ids[uid] = true end
    end
    local st = load_state()
    for uid, r in pairs(st.who) do
        if type(r) == 'table' and r.any == false and not over(r, now()) then ids[uid] = true end
    end
    for uid in pairs(ids) do
        local u, r = df.unit.find(tonumber(uid)), d.inside[uid]
        if here(u) and not (type(r) == 'table' and r.mad) and cursed(u) and not hungered(uid) and not needs_food(u)
                and try(dfhack.units.isChild, u) ~= true and try(dfhack.units.isBaby, u) ~= true then table.insert(out, u) end
    end
    return out
end

-- somebody else on his tile (anyone, a beast too)
function company_in(u)
    for _, o in ipairs(df.global.world.units.active) do
        if o.id ~= u.id and o.pos.x == u.pos.x and o.pos.y == u.pos.y and o.pos.z == u.pos.z and not dfhack.units.isDead(o) then return o end
    end
end

function in_wall(u) return V().held_now(u.id, u) end            -- (nil: unread)

-- (0.115) In a walled cell already, for the moon or as one berserk: his for good only alone in it, his record made over.
function for_good(d, uid, u, r)
    local W = V()
    local v = d.vaults[r.key]
    if r.out or v.phase == 'open' then return nil, 'his wall is coming down' end
    if not W.others_out(d, r.key, uid) then
        W.save_state(d)
        return nil, 'somebody else is in it with him'
    end
    if r.mad ~= 'vampire' then
        d.inside[uid] = {key = r.key, tick = r.tick, babies = {}, mad = 'vampire'}
        if W.save_state(d) ~= true then return nil, 'the walled cell\'s record could not be saved' end
        if walls_on() then free(u) end
    end
    return r.key
end

-- a ready one nobody stands in or is on record for; as many are left over as the cursed may need (ai-feat-weres for_cursed)
function wall_in(u)
    local W = V()
    if W.GAME.halted() or not W.GAME.allowed() then return nil, 'halted, or the walled cells are off' end
    local why = W.not_now(u) or (needs_food(u) or hungered(u.id)) and 'he hungers or thirsts: no vampire to DF' or nil
    if why then return nil, why end
    local d, used, spare, sick = W.load_state(), {}, {}, 0
    for uid, r in pairs(d.inside) do
        if uid == tostring(u.id) then
            local held = W.held_now(uid, u)
            if held == nil then return nil, 'his walled cell could not be read' end
            if held then return for_good(d, uid, u, r) end
        end
        used[r.key] = true
    end
    for key, v in pairs(d.vaults) do
        if v.phase == 'ready' and not used[key] and W.key_shut(key) and not W.GAME.occupied(v) then
            table.insert(spare, {key = key, far = gap(u.pos, v)})
        end
    end
    for _, c in ipairs(W.GAME.citizens()) do
        if W.cursed(c) and not d.inside[tostring(c.id)] then sick = sick + 1 end
    end
    if #spare <= W.for_cursed(d, sick) then return nil, ('no walled cell to spare (%d free, %d cursed)'):format(#spare, sick) end
    table.sort(spare, function(a, b) return a.far < b.far or a.far == b.far and a.key < b.key end)
    local ok, err = W.enter(d, tostring(u.id), u, spare[1].key, {}, W.GAME.tick(), 'vampire')
    if ok and in_wall(u) ~= true then
        wall_out(u)                    -- (off the record too: he would count as walled in, unwatched)
        return nil, 'moved, but not shut in'
    end
    -- (0.115) looked at again with him in it: nobody is ever shut in with him
    if ok and company_in(u) then
        wall_out(u)
        d = W.load_state()
        W.others_out(d, spare[1].key, tostring(u.id))      -- (and the other one: the wall comes down if they can't be moved)
        W.save_state(d)
        return nil, 'somebody else stood in it'
    end
    if ok and walls_on() then free(u) end           -- (his posts, his squad, his job)
    if ok then return spare[1].key end
    return nil, err
end

function wall_out(u)
    local W = V()
    local d, uid = W.load_state(), tostring(u.id)
    if not d.inside[uid] then return true end
    local r = d.inside[uid]
    if r.mad == true and W.GAME.still_mad(u) then return false end      -- (0.115) berserk, and no vampire to DF: kept as any berserk
    if r.mad == 'vampire' and in_wall(u) and try(function() return u.mood == df.mood_type.Berserk end) then
        r.mad = true                                                     -- (berserk since, behind his wall: kept as any berserk)
        W.save_state(d)
        return false
    end
    local ok = W.let_out(d, uid, 'no longer kept', W.GAME.tick())
    if not ok then r.out = 'no longer kept' end                          -- (the move refused: tried again each beat, watch_inside)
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
