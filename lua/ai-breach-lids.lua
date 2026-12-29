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
--             or the way is ready; for a great beast below; when the brain says the fort is short of water; after HOLD_DAYS;
--             when something else opened them TRIES_MAX times. Let go: unlocked, and the wells' watch opens them again.
--             Then no new hold for REST_DAYS: no coming and going.
-- Halted: nothing is shut, locked or opened; a hold that has run out is unlocked all the same.
--
--   shut(s, clear)       does this row of ai-cavern-ways well_shafts() count as shut for the breach?
--   beasts_clear()       no great beast known in the caverns (not read: false)
--   ask(rows)            {can = true, ids} when these shafts may be locked now; {can = false, why} else
--   begin(ids, dry_run)  the step's answer
--   holds(pid)           the hatch is the hold's: nobody opens it
--   beat(halted), keep(st, sealed), let_go(why)
--@ module = true

KEY = 'ai-overseer/breach-lids'
DAY = 1200
HOLD_DAYS = 14            -- (a guess: the steps from the lock to the raised drawbridge take about a day each, some eight)
REST_DAYS = 28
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
    beast = function() return reqscript('ai-way-guard').blocked(nil, reqscript('ai-lure').great_beasts(), {}) end,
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

function shut(s, clear)
    return clear == true and s.state == 'closed' and s.locked == true
end

function holds(pid)
    local d = book()
    return d.wells[tostring(pid)] ~= nil or d.letting[tostring(pid)] ~= nil
end

function ask(rows)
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
        if s.locked then return no('a great beast is known below') end        -- (locked, and yet not shut: see shut())
        ids[#ids + 1] = s.project_id
    end
    if #ids == 0 then return no('no hatch to lock') end
    return {can = true, ids = ids}
end

-- One look: what is held shut and locked, what is let go unlocked.
function beat(halted)
    local d = book()
    if not busy(d) then return end
    local t, changed, over = GAME.now(), false, nil
    local since = tonumber(d.since) or t
    if next(d.wells) and (t < since or t - since >= HOLD_DAYS * DAY) then
        over = ('%d days were not enough'):format(HOLD_DAYS)
    end
    if not over and not halted then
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
                    GAME.lock(h.b, true)
                    d.wells[id], changed = tries + 1, true
                elseif not GAME.below(math.tointeger(tonumber(id))) then
                    GAME.pull(g.lever.id)                    -- (locked at the next look, once it reads shut)
                    d.wells[id], changed = tries + 1, true
                end
            end
        end
    end
    if over then return let_go(over) end
    for id in pairs(d.letting) do
        local g = GAME.gate(math.tointeger(tonumber(id)))
        local h = g and g.hatch
        if h and h.forbidden then GAME.lock(h.b, false) end
        g = h and GAME.gate(math.tointeger(tonumber(id)))
        if not (g and g.hatch and g.hatch.forbidden) then d.letting[id], changed = nil, true end
    end
    if changed then GAME.save(d) end
end

function let_go(why)
    local d = book()
    if not next(d.wells) then return false end
    for id in pairs(d.wells) do d.letting[id] = true end
    d.wells, d.since, d.ended, d.why = {}, nil, GAME.now(), tostring(why):sub(1, 80)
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
    for _, id in ipairs(ids) do d.wells[tostring(id)] = 0 end
    d.since, d.ended, d.why = GAME.now(), nil, nil
    GAME.save(d)                          -- (on record before anything is touched: a save made now lets them go too)
    beat(false)
    return {ok = true, stage = 'lock_hatches', wells = ids}
end

-- The way's report: its state st says whether the hold is still wanted.
local WANTED = {breach = true, breaching = true, door = true, door_building = true}
function keep(st, sealed)
    if not next(book().wells) then return end
    if not WANTED[st.state or ''] then return let_go('the way stands at ' .. tostring(st.state)) end
    if st.breached and st.bridge_up and st.bridge_risen ~= false then return let_go('the last tile is dug and its drawbridge is up') end
    if sealed or not beasts_clear() then return let_go('a great beast below') end
end
