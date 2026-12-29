-- ai-feat-safety: the AI's kill orders kept off the fort's own insane (the
-- owner's rule: insane dwarves are never killed; (0.109) but a berserk one is, by his word
-- of 23 Dec: ai-berserk, run by the look here). ai-military-duty refuses
-- them when an order is made; a dwarf can go mad under a standing one, so a
-- look every LOOK_TICKS takes them off it. The player's own orders stay. It
-- only ever makes things safer, so it runs while the AI is halted too.
--
-- (0.107.1) The same look finds a dwarf of the fort's gone berserk and shuts them
-- away at once, unhurt: into a ready were vault (ai-feat-weres mad_look), else into
-- a cell room with a door (ai-killers hold_mad). D and F, 5 Dec: two whose moods had
-- failed were struck down by whoever stood near, 66 ticks after, with no order given;
-- the brain's own look comes about a day later. Not while the AI is halted. (0.109) Off:
-- kept for a fort whose berserk are not killed (safety_berserk_kill off, safety_hold_on).
--@module = true
PART_VERSION = '0.110.0'

LOOK_TICKS = 25
CLOSE_TICKS = 3                          -- ...while one is read as berserk once only (ai-berserk unsure)
ROOM_TICKS = 100                         -- a cell room asked for again at most this often
local KEY = 'ai_feat_safety_state'       -- outlives a reload of this file

local function state()
    local S = rawget(_G, KEY)
    if type(S) ~= 'table' then
        S = {gen = 0, orders = 0, units = {}}
        rawset(_G, KEY, S)
    end
    return S
end

-- the insane of the fort's named by a kill order, and the living others
local function split(M, o)
    local mad, rest = {}, {}
    if not df.squad_order_kill_listst:is_instance(o) then return mad, rest end
    for _, id in ipairs(o.units) do
        local u = df.unit.find(id)
        if u and not dfhack.units.isDead(u) then
            table.insert(M.spared(u) and mad or rest, id)
        end
    end
    return mad, rest
end

-- Every AI kill order naming one: off the squad and its soldiers, given again
-- without them when others are left on it.
function sweep(dry)
    local M = reqscript('ai-military')
    local fort = reqscript('ai-util').fort_entity()
    local out = {ok = true, orders = 0, units = {}, dry_run = dry or nil}
    if not fort then return out end
    for _, sid in ipairs(fort.squads) do
        local sq = M.fort_squad(sid)
        local rest, hit = {}, false
        for _, o in ipairs(sq and sq.orders or {}) do
            if M.ai_order(o, sid) then
                local mad, others = split(M, o)
                if #mad > 0 then
                    hit = true
                    out.orders = out.orders + 1
                    for _, id in ipairs(mad) do table.insert(out.units, id) end
                    for _, id in ipairs(others) do table.insert(rest, id) end
                end
            end
        end
        if hit and not dry then
            M.drop_orders(sq, function(o) return M.ai_order(o, sid) and #(split(M, o)) > 0 end)
            if #rest > 0 then
                -- made here, not by M.orders: that clears the squad's other AI orders (a post) too
                local o = df.squad_order_kill_listst:new()
                for _, id in ipairs(rest) do o.units:insert('#', id) end
                o.title = M.AI_ORDER_TITLE
                pcall(function() o.year = df.global.cur_year; o.year_tick = df.global.cur_year_tick end)
                sq.orders:insert('#', o)
            end
        end
    end
    if out.orders > 0 and not dry then
        local S = state()
        S.orders = S.orders + out.orders
        S.units, S.year, S.tick = out.units, df.global.cur_year, df.global.cur_year_tick
        pcall(function()
            dfhack.printerr(('ai-feat-safety: %d kill order(s) naming the insane taken off'):format(out.orders))
        end)
    end
    return out
end

-- Whoever is berserk shut away: S.mad = {{id, name, held = 'vault'|'cell', why}}.
function mad_look()
    local S = state()
    if not S.mad_go then S.mad = nil return end      -- (off until the brain says on: the owner's choice)
    local V = reqscript('ai-feat-weres')
    local got = V.mad_look()
    if next(got) == nil then S.mad = nil return end
    local rows = {}
    local halted = reqscript('ai-status').is_halted() == true
    local now = df.global.cur_year * 403200 + df.global.cur_year_tick
    for id, how in pairs(got) do
        local row = {id = id, held = how == true and 'vault' or nil, why = how ~= true and how or nil}
        local u = df.unit.find(id)
        pcall(function() row.name = dfhack.df2utf(dfhack.units.getReadableName(u)) end)
        if how ~= true and u and not halted then
            S.room = S.room or {}
            local last = S.room[id]
            if last and now >= last.at and now - last.at < ROOM_TICKS then
                row.held, row.why = last.held, last.why
            else
                local ok, yes, why = pcall(function() return reqscript('ai-killers').hold_mad(u) end)
                if ok and yes then row.held, row.why = 'cell', nil
                else row.why = tostring(how) .. '; ' .. tostring(ok and why or yes):sub(1, 120) end
                S.room[id] = {at = now, held = row.held, why = row.why}
            end
        end
        table.insert(rows, row)
    end
    table.sort(rows, function(a, b) return a.id < b.id end)
    S.mad = rows
end

local function look(gen)
    local S = state()
    if S.gen ~= gen or not dfhack.isMapLoaded() then return end       -- a newer load, or unloaded
    local ok, err = (dfhack.ai_watched or pcall)(function() return sweep(false) end, 'insane_orders')
    local okm, errm = (dfhack.ai_watched or pcall)(function() return mad_look() end, 'mad')
    local okb, errb = (dfhack.ai_watched or pcall)(function()
        local okh, h = pcall(function() return reqscript('ai-status').is_halted() end)
        reqscript('ai-berserk').look(not okh or h == true)         -- (can't tell: as halted)
    end, 'berserk')
    S.error = not ok and tostring(err):sub(1, 160) or not okm and tostring(errm):sub(1, 160)
        or not okb and tostring(errb):sub(1, 160) or nil
    -- (0.109) one just read as berserk is read again at once: the first dead was 30 ticks after
    local okc, close = pcall(function() return reqscript('ai-berserk').unsure() end)
    S.timer = dfhack.timeout(okc and close and CLOSE_TICKS or LOOK_TICKS, 'ticks', function() look(gen) end)
end

function start()
    local S = state()
    if S.timer then pcall(dfhack.timeout_active, S.timer, nil) end
    S.gen = S.gen + 1
    look(S.gen)
end

function stop(reason)
    local S = state()
    -- (0.109.1) this file gone, the map still there: posts, doors and the drafted let go while somebody can
    if reason == 'removed' then pcall(function() reqscript('ai-berserk').look(true) end) end
    S.gen = S.gen + 1
    if S.timer then pcall(dfhack.timeout_active, S.timer, nil); S.timer = nil end
    S.orders, S.units, S.year, S.tick, S.error = 0, {}, nil, nil, nil      -- the next fort's own
    S.mad, S.room, S.mad_go = nil, nil, nil
    pcall(function() reqscript('ai-berserk').reset() end)
end

local function berserk_report()
    local ok, r = pcall(function() return reqscript('ai-berserk').report() end)
    return ok and r or nil
end

function report()
    local S = state()
    return {orders = S.orders, units = S.units, year = S.year, tick = S.tick, watching = S.timer ~= nil, error = S.error,
            mad = S.mad, mad_on = S.mad_go == true, berserk = berserk_report()}
end

-- berserk_kill{on, together, near, wake, coming}: one of the fort's own gone berserk killed by the soldiers, or spared as before;
-- (0.109.1) together: they gather first and go at one time, or each squad as soon as it can
function act_kill(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'berserk_kill needs on = true or false'} end
    if a.dry_run ~= true then
        reqscript('ai-berserk').set(a.on)
        if type(a.together) == 'boolean' then reqscript('ai-berserk').set_together(a.together) end
        if type(a.near) == 'boolean' then pcall(function() reqscript('ai-berserk-near').set(a.near) end) end      -- (0.109.2)
        if type(a.wake) == 'boolean' then pcall(function() reqscript('ai-berserk-wake').set(a.wake) end) end      -- (0.109.4)
        if type(a.coming) == 'boolean' then pcall(function() reqscript('ai-berserk-coming').set(a.coming) end) end
    end
    return {ok = true, on = a.on, dry_run = a.dry_run or nil}
end

-- mood_guard{on}: soldiers near a strange mood about to fail (ai-mood-guard), or not
function act_guard(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'mood_guard needs on = true or false'} end
    if a.dry_run ~= true then reqscript('ai-mood-guard').set(a.on) end
    return {ok = true, on = a.on, dry_run = a.dry_run or nil}
end

-- berserk_hold{on}: whoever goes berserk shut away at once, or not
function act_hold(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'berserk_hold needs on = true or false'} end
    if a.dry_run ~= true then state().mad_go = a.on == true or nil end
    return {ok = true, on = a.on, dry_run = a.dry_run or nil}
end

FEATURE = {
    name = 'safety',
    actions = {berserk_hold = act_hold, berserk_kill = act_kill, mood_guard = act_guard,
               patient_water = function(a) return reqscript('ai-patient-water').water(a) end,
               held_thirst = function(a) return reqscript('ai-held-thirst').act(a) end},      -- (0.119 n5)
    dry_ok = {'berserk_hold', 'berserk_kill', 'mood_guard', 'patient_water', 'held_thirst'},
    sections = {insane_spared = function() return report() end,
                patient_water = function() return reqscript('ai-patient-water').report() end,
                held_thirst = function() return reqscript('ai-held-thirst').report() end},
    pulse = {'insane_spared', 'patient_water', 'held_thirst'},
    on_load = start,
    on_unload = stop,
}
