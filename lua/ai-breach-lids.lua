-- ai-breach-lids (0.119): a LOCKED hatch on a cavern well's shaft counts as shut for the cavern way's last tile, and only for it.
--
-- The owner, 28 Dec 19:33, asked "May a locked hatch on a well shaft count as shut? If not, the way into that cavern is
-- never finished": "yes". (A beast that breaks buildings may break a hatch: known, and accepted.) What a hatch means for
-- the seal, the plugs, the rescue stairs and the lids over stairs is ai-cavern-lids' word as before.
--
-- A well's hatch stands open for the bucket, or shut by its lever with no lock on it: no rule ever locks one. So the
-- breach asks for the lock (the brain, once the fort has other water or drink):
--   begin     every shaft of that cavern shut by its lever, then locked; none before all of them can be
--   the hold  kept so by the wells' watch (every 100 ticks), let go when the tile is dug and the way's own drawbridge is up
--             or the way is ready; when the brain says the fort is short of water; after HOLD_DAYS; when something else
--             opened them TRIES_MAX times; with the switch off (caverns_breach_lids_on, sent as `breachlids`).
--             A miner at the last tile is called off first. Then no new hold for REST_DAYS: no coming and going.
--   a beast   a great beast or a seal lets go of nothing: the breach is off, the hatches stay shut and locked. Where the
--             hold ends for another reason with one about (or not read), they are left shut, marked as shut by the brain:
--             the wells' watch opens none, and the brain's own rule (planner_shaft_guard) says when. Else the watch opens them.
-- Halted: nothing is shut, locked or opened; a hold that has run out is unlocked all the same.
--
--   shut(s, clear)       does this row of ai-cavern-ways well_shafts() count as shut for the breach? (only a hatch of the hold:
--                        one locked by somebody else is taken into it first, and keeps its lock after)
--   beasts_clear()       no seal, and no great beast known in the caverns (not read: false)
--   ask(rows)            {can = true, ids} when these shafts may be locked now; {can = false, why} else
--   begin(ids, dry_run)  the step's answer
--   holds(pid)           the hatch is the hold's: nobody opens it
--   beat(halted), keep(st), let_go(why, now)      now: whatever is under way at the last tile (one dying of thirst)
--@ module = true

KEY = 'ai-overseer/breach-lids'
DAY = 1200
HOLD_DAYS = 14            -- (a guess: the steps from the lock to the raised drawbridge take about a day each, some eight)
REST_DAYS = 28
FAILS_MAX = 12            -- a lever or lock that did not answer, a hold: a day of the watch's looks
TRIES_MAX = 6             -- pulls and locks for one hatch in one hold: two are its own, more were undone by somebody

local function U() return reqscript('ai-util') end
GAME = {
    now = function() return U().abs_tick() end,
    book = function() return U().site_get(KEY, {}) end,
    save = function(d) return U().site_put(KEY, d, true) end,
    -- the well's shaft gate now: {state, lever, hatch = {built, closed, forbidden, b}}, or nil: no such well
    gate = function(pid)
        local B = reqscript('ai-builder')
        for _, p in ipairs(B.load_projects().list or {}) do
            if p.id == pid then return B.shaft_gate_state(p) end
        end
    end,
    pull = function(lever_id) return (reqscript('ai-builder').pull(lever_id, true)) end,
    call_off = function(lever_id) reqscript('ai-builder').cancel_lever_pulls(lever_id) end,       -- a dwarf on his way to pull it
    lock = function(b, on) return select(2, U().lock_door(b, on, 'well')) end,
    -- who stands in the shaft, on its hatch or under it
    below = function(pid) return reqscript('ai-well-safety').gate_block(pid, true, false) end,
    beast = function()
        if reqscript('ai-cavern-way').CAVERN_WAY_LOCALS.sealed() then return 'the caverns are sealed' end
        return reqscript('ai-way-guard').blocked(nil, reqscript('ai-lure').great_beasts(), {})
    end,
    on = function() return reqscript('ai-cavern-ways').switch('breachlids') end,
    watch = function() return reqscript('ai-builder').shaft_watch_start() end,
    -- fn(shaft_gate, the watch's own row) for these wells ({[id as text] = ...}), saved
    mark = function(ids, fn)
        local B = reqscript('ai-builder')
        local data, any = B.load_projects(), false
        for _, p in ipairs(data.list or {}) do
            if ids[tostring(p.id)] ~= nil and type(p.shaft_gate) == 'table' and p.phase ~= 'cancelled' then
                fn(p.shaft_gate, type(B.SHAFT_WATCH) == 'table' and (B.SHAFT_WATCH.gates or {})[p.id] or {})
                any = true
            end
        end
        if any then B.save_projects(data, true) end
    end,
    -- the last tile's mark and job taken back; true: nobody digs it (any more)
    call_off_dig = function()
        local C = reqscript('ai-cavern-way')
        local L = C.CAVERN_WAY_LOCALS
        local d = L.load()
        if type(d.plan) ~= 'table' then return true end
        local st = C.status(d)
        if st.state ~= 'breaching' then return true end
        -- (its own calling off: the gate shut as well; it asks other_way, which reads a hatch let go as open)
        if L.open_on() then pcall(function() L.O().breaching(d, st, L.set_pieces, false, L.sealed) end) end
        if C.status(d).state == 'breaching' then reqscript('ai-cavern-plug').unmark(d.plan.door, false) end
        return C.status(d).state ~= 'breaching'
    end,
}

local function book()
    local d = GAME.book()
    d = type(d) == 'table' and d or {}
    d.wells = type(d.wells) == 'table' and d.wells or {}              -- {[project id as text] = tries}
    d.letting = type(d.letting) == 'table' and d.letting or {}        -- let go, not read unlocked yet
    return d
end

local function busy(d) return next(d.wells) ~= nil or next(d.letting) ~= nil end

function beasts_clear()
    local ok, why = pcall(GAME.beast)
    return ok and why == nil
end

function on()
    local ok, v = pcall(GAME.on)
    return ok and v == true
end

function shut(s, clear)
    return clear == true and s.state == 'closed' and s.locked == true and book().wells[tostring(s.project_id)] ~= nil
end

function holds(pid)
    local d = book()
    return d.wells[tostring(pid)] ~= nil or d.letting[tostring(pid)] ~= nil
end

function ask(rows)
    if not on() then return nil end
    local d, t, ids = book(), GAME.now(), {}
    local function no(why) return {can = false, why = why} end
    if next(d.wells) then return no('it is being shut and locked for the last tile') end
    if next(d.letting) then return no('the lock of the last try is coming off') end
    local rest = tonumber(d.ended) and d.ended + REST_DAYS * DAY - t or 0
    if rest > 0 and rest <= REST_DAYS * DAY then
        return no(('it was locked for the last tile and let go (%s): again in %d day(s)'):format(tostring(d.why), (rest + DAY - 1) // DAY))
    end
    for _, s in ipairs(rows) do
        if (s.state ~= 'open' and s.state ~= 'closed') or not s.built then
            return no(('well %s has no hatch built and linked on its shaft (%s)'):format(tostring(s.project_id), tostring(s.state)))
        end
        ids[#ids + 1] = s.project_id
    end
    if #ids == 0 then return no('no hatch to lock') end
    if not beasts_clear() then return no('a great beast is known below, or could not be looked for') end
    return {can = true, ids = ids}
end

-- One look: what is held shut and locked, what is let go unlocked.
function beat(halted)
    local d = book()
    if not busy(d) then return end
    local t, changed, over = GAME.now(), false, nil
    local since = tonumber(d.since) or t
    if next(d.wells) and not on() then over = 'switched off'
    elseif next(d.wells) and (t < since or t - since >= HOLD_DAYS * DAY) then
        over = ('%d days were not enough'):format(HOLD_DAYS)
    end
    if not over and not halted then
        -- (0.119) only what was done counts as done and undone; a lever or a lock that does not answer is counted apart
        local function did(id, tries, ok)
            changed = true
            if ok then d.wells[id] = tries + 1 return end
            d.fails = (tonumber(d.fails) or 0) + 1
            if d.fails >= FAILS_MAX then over = 'its lever or lock does not work' end
        end
        for id, tries in pairs(d.wells) do
            local g = GAME.gate(math.tointeger(tonumber(id)))
            local h = g and g.hatch
            if not h or not h.built or (g.state ~= 'open' and g.state ~= 'closed' and g.state ~= 'pulling') then
                over = 'a shaft has no hatch on a lever any more'
                break
            end
            if not (g.state == 'closed' and h.forbidden) then
                if tries >= TRIES_MAX then over = 'something else opens its hatch' break end
                if h.closed then
                    if g.state == 'pulling' then GAME.call_off(g.lever.id) end
                    did(id, tries, GAME.lock(h.b, true) == true)
                elseif not GAME.below(math.tointeger(tonumber(id))) then
                    did(id, tries, GAME.pull(g.lever.id) == true)      -- (at once, no dwarf; locked at the next look, once it reads shut)
                end
            end
        end
    end
    if over then return let_go(over) end
    if not next(d.letting) then
        if changed then GAME.save(d) end
        return
    end
    -- (a miner at the last tile digs it on the strength of these locks)
    local okd, idle = pcall(GAME.call_off_dig)
    if not (okd and idle) and not d.now then return end
    for id in pairs(d.letting) do
        local g = GAME.gate(math.tointeger(tonumber(id)))
        local h = g and g.hatch
        local theirs = type(d.theirs) == 'table' and d.theirs[id]
        if h and h.forbidden and not theirs then GAME.lock(h.b, false) end
        g = h and GAME.gate(math.tointeger(tonumber(id)))
        if theirs or not (g and g.hatch and g.hatch.forbidden) then d.letting[id], changed = nil, true end
    end
    if changed then GAME.save(d) end
end

function let_go(why, now)
    local d = book()
    if not next(d.wells) then
        if next(d.letting) then      -- (an unlock that failed, or waits for the miner: tried again)
            if now then d.now = true; GAME.save(d) end
            beat(true)
        end
        return false
    end
    -- a beast about: left shut, for the brain's rule to open
    if not beasts_clear() then GAME.mark(d.wells, function(sg) sg.brain_shut, sg.auto_shut = true, nil end) end
    for id in pairs(d.wells) do d.letting[id] = true end
    d.wells, d.since, d.ended, d.why, d.now = {}, nil, GAME.now(), tostring(why):sub(1, 80), now and true or nil
    GAME.save(d)
    beat(true)
    return true
end

function begin(ids, dry_run)
    local function wait(why)
        return {ok = false, rejected = true, waiting = true, nothing_to_do = true, error = 'the last tile into the cavern waits: ' .. why}
    end
    for _, id in ipairs(ids) do
        local who = GAME.below(id)
        if who then return wait(('%s is in the shaft of well %s or below it: its hatch is not locked yet'):format(tostring(who), tostring(id))) end
    end
    if dry_run then return {ok = true, dry_run = true, stage = 'lock_hatches', wells = ids} end
    local d = book()
    if busy(d) then return wait('the wells\' hatches are being locked') end
    local t, opened = GAME.now(), {}
    d.theirs, d.fails = {}, nil
    for _, id in ipairs(ids) do
        local k, g = tostring(id), GAME.gate(id)
        d.wells[k] = 0
        if g and g.hatch and g.hatch.forbidden then d.theirs[k] = true end
        if g and g.state == 'open' then opened[k] = true end
    end
    d.since, d.ended, d.why, d.now = t, nil, nil, nil
    GAME.save(d)                          -- (on record before anything is touched: a save made now lets them go too)
    -- (shut since now, as any other: a danger seen under it meanwhile keeps it shut its while after, ai-builder shaft_hold)
    GAME.mark(opened, function(sg, row) sg.shut_at, row.shut_at = t, nil end)
    beat(false)
    pcall(GAME.watch)
    return {ok = true, stage = 'lock_hatches', wells = ids}
end

-- The way's report: its state st says whether the hold is still wanted.
local WANTED = {breach = true, breaching = true, door = true, door_building = true}
function keep(st)
    if not next(book().wells) then return end
    if not WANTED[st.state or ''] then return let_go('the way stands at ' .. tostring(st.state)) end
    if st.breached and st.bridge_up and st.bridge_risen ~= false then return let_go('the last tile is dug and its drawbridge is up') end
end
