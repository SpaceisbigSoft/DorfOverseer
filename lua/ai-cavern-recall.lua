-- (fb-round workers, 29 Nov) Citizens in the caverns called up when a
-- great beast is about, before the seal locks the ways down.
--
-- F6 (28-29 Nov): in seven of the worst forgotten-beast bursts the first
-- victims were planters, miners and others working in Cavern1, and since
-- 0.105.139 a building destroyer (every forgotten beast) has the seal lock
-- at once "no wait for the dwarves below": D 18:19 shut out a miner, B 19:06
-- a scribe and a diagnoser, with the beast in their layer. Nothing called
-- them up first; the alarm (civ alert) went up only for one in the beast's
-- own layer, and it stops the whole fort.
--
-- This module calls exactly those below up, with a burrow, the "AI cavern
-- recall":
--   * its tiles: the fort's inside (ai-society fill_shelter, the AI
--     shelter's scan: no cavern tile);
--   * its members: every citizen on a cavern tile when the seal is asked
--     (no soldier: the squads' orders hold them; no patient; nobody in
--     another burrow; nobody in a strange mood or held by the killer rule),
--     kept in the save, so the burrow keeps them from going back down
--     (DF gives a burrowed dwarf jobs only inside it) until the seal opens;
--   * released exactly those when the seal opens (ai-threats-seal's open:
--     no great danger and the seal's quiet hold over) or its plan is dropped.
-- The seal itself waits for them (seal_cavern opts.recall, recall_ticks; the
-- seal watcher every 50 ticks) and locks once nobody is below, once the
-- wait is over, or at once when the beast comes within NEAR_TILES of a way
-- down (recall_lock_now): whoever is still below is let back in by their
-- gate once the caverns hold no great danger (the shut_out of 0.105.139).
--
--   call_up(units, dry_run, txt)   members added: {added, names, members, skipped}
--   release(dry_run, why)          {released}
--   sweep(dry_run)                 members gone, dead, in a mood, soldiers or patients let out: {out, left}
--   status(txt)                    {on, members, since, names, below}
--   near_way(beast, ways, tiles)   pure: within `tiles` of a way down (a level counts 3)
--   member_verdict(f)              pure: 'add', 'keep', 'out' or 'skip'
--@module = true

local U = reqscript('ai-util')

BURROW_NAME = 'AI cavern recall'
STATE_KEY = 'ai-overseer/cavern-recall'
NEAR_TILES = 25          -- a beast this near a way down (a level counts 3): the seal locks now
NAMES_MAX = 8            -- names kept on record and said

-- --- pure parts ---------------------------------------------------------------------

-- A citizen's verdict: f = {member (ours, in the save), in_ours, other (in
-- another burrow), soldier, patient, mood (a strange mood), held (a cell)}.
function member_verdict(f)
    f = type(f) == 'table' and f or {}
    if f.member then
        -- (fb-round fix) one who has since fallen into a strange mood goes out too (the mood's
        -- workshop may be anywhere)
        if f.soldier or f.patient or f.other or f.held or f.mood then return 'out' end
        return 'keep'
    end
    if f.in_ours or f.other or f.soldier or f.patient or f.mood or f.held then return 'skip' end
    return 'add'
end

-- Is the beast (pos {x, y, z}) within `tiles` of any way down (a list of
-- {x, y, z}; a level counts 3)? false with no ways or no position.
function near_way(beast, ways, tiles)
    tiles = tonumber(tiles) or NEAR_TILES
    if type(beast) ~= 'table' or not tonumber(beast.x) or not tonumber(beast.y) or not tonumber(beast.z) then
        return false
    end
    for _, w in ipairs(type(ways) == 'table' and ways or {}) do
        if type(w) == 'table' and tonumber(w.x) and tonumber(w.y) and tonumber(w.z) then
            local dxy = math.max(math.abs(beast.x - w.x), math.abs(beast.y - w.y))
            if dxy + 3 * math.abs(beast.z - w.z) <= tiles then return true end
        end
    end
    return false
end

-- --- the game -----------------------------------------------------------------------

local function load_state()
    local d = U.site_get(STATE_KEY, {})
    if type(d) ~= 'table' then d = {} end
    d.members = type(d.members) == 'table' and d.members or {}
    return d
end

local function society()
    local ok, S = pcall(reqscript, 'ai-society')
    return ok and S or nil
end

local function find_burrow()
    local S = society()
    if S and S.find_burrow then
        local ok, b = pcall(S.find_burrow, BURROW_NAME)
        if ok then return b end
    end
    return nil
end

local function soldier(u)
    local ok, sq = pcall(function() return u.military.squad_id end)
    return ok and type(sq) == 'number' and sq >= 0
end

local function patient(u)
    local S = society()
    local f = S and S.is_patient
    if not f then
        local ok, B = pcall(reqscript, 'ai-society-burrows')
        f = ok and B and B.is_patient or nil
    end
    if not f then return false end
    local ok, v = pcall(f, u)
    return ok and v == true
end

-- (0.109.1) "AI near gates" (the work leash, the danger's) is no other burrow: whoever
-- it holds is called up like anyone, and taken out of it (the leash holds the caverns too).
-- Counted as one, the seal read "nobody to call up" and locked them in.
local NEAR = 'AI near gates'
local function near_burrow()
    local ok, b = pcall(function() return society().find_burrow(NEAR) end)
    return ok and b or nil
end

local function burrows_of(u, bid, near)
    local mine, other = false, false
    local ok = pcall(function()
        for _, id in ipairs(u.burrows or {}) do
            if id == bid then mine = true elseif not near or id ~= near.id then other = true end
        end
    end)
    if not ok then return false, true end
    return mine, other
end

local function name_of(u, txt) return U.name_of_then(u, txt) end   -- ai-util's (test_r6_c1)

local function now()
    local ok, t = pcall(U.abs_tick)
    return ok and t or nil
end

-- the burrow, made and drawn (the fort's inside) when missing or empty of tiles
local function burrow_ready(dry_run)
    local b = find_burrow()
    if dry_run then return b, b == nil end
    local S = society()
    if not (S and S.new_burrow and S.fill_shelter) then return nil, false, 'ai-society could not be loaded' end
    local drawn, made = false, false
    if not b then b = S.new_burrow(BURROW_NAME); made = true end
    -- drawn once a recall (release clears the tiles: the next recall draws them afresh);
    -- (fb-round fix) a burrow made now (the player deleted it mid-recall) is drawn again too
    local cur = load_state()
    if made or not ((tonumber(cur.tiles) or 0) > 0 and cur.on == true) then
        pcall(dfhack.burrows.clearTiles, b)
        local ok, n = pcall(S.fill_shelter, b)
        local d = load_state()
        d.tiles = (ok and type(n) == 'number') and n or 0
        U.site_put(STATE_KEY, d)
        drawn = true
        if d.tiles == 0 then return nil, drawn, 'the recall burrow came out with no tiles' end
    end
    return b, drawn
end

-- Call these units (citizens on cavern tiles) up: each becomes a member of
-- the recall burrow. units: a list of df units.
function call_up(units, dry_run, txt)
    units = type(units) == 'table' and units or {}
    if #units == 0 then return {ok = true, added = 0, members = 0, recallable = 0} end
    local b, drawn, err = burrow_ready(dry_run)
    if not b and not dry_run then return {ok = false, error = err or 'no recall burrow'} end
    local d = load_state()
    local bid, near = b and b.id or -1, near_burrow()
    local added, skipped, names, recallable = 0, 0, {}, 0
    for _, u in ipairs(units) do
        local id = tostring(u.id)
        local mine, other = burrows_of(u, bid, near)
        local okk, held = pcall(function() return reqscript('ai-killers').is_held(u) end)
        local okm, mood = pcall(function() return u.mood end)
        local v = member_verdict({member = d.members[id] == true, in_ours = mine, other = other,
                                  soldier = soldier(u), patient = patient(u),
                                  mood = okm and type(mood) == 'number' and mood >= 0,
                                  held = okk and held == true})
        -- (0.118) on the list, but out of the burrow behind its back (the player deleted it: made anew): in again, or nothing calls him
        if v == 'keep' and b and not mine and not dry_run and not pcall(dfhack.burrows.setAssignedUnit, b, u, true) then v = 'lost' end
        if v == 'add' or v == 'keep' then
            recallable = recallable + 1
            if near and not dry_run then
                pcall(dfhack.burrows.setAssignedUnit, near, u, false)
                pcall(function() reqscript('ai-near-gates').forget({u}) end)
            end
        end
        if v == 'add' then
            if dry_run or pcall(dfhack.burrows.setAssignedUnit, b, u, true) then
                if not dry_run then d.members[id] = true end
                added = added + 1
                if #names < NAMES_MAX then local okn, nm = pcall(name_of, u, txt); table.insert(names, okn and nm or tostring(u.id)) end
            end
        elseif v == 'keep' then
            if #names < NAMES_MAX then local okn, nm = pcall(name_of, u, txt); table.insert(names, okn and nm or tostring(u.id)) end
        elseif v == 'out' then
            if not dry_run then pcall(dfhack.burrows.setAssignedUnit, b, u, false); d.members[id] = nil end
            skipped = skipped + 1
        else
            skipped = skipped + 1
        end
    end
    local n = 0
    for _ in pairs(d.members) do n = n + 1 end
    if not dry_run and n > 0 then
        if not d.on then d.since = now() end
        d.on = true
        d.names = names
        U.site_put(STATE_KEY, d)
    end
    -- recallable: those of `units` the burrow holds now (added or kept); the others (soldiers,
    -- patients, moods, cells) don't hold the seal's wait
    return {ok = true, added = added, names = names, members = n, skipped = skipped > 0 and skipped or nil,
            recallable = recallable,
            drawn = drawn or nil, since = d.since, dry_run = dry_run or nil}
end

-- Let every member out (the seal opened, or its plan dropped).
function release(dry_run, why)
    local d = load_state()
    if not d.on and next(d.members) == nil then return {ok = true, released = 0, nothing_to_do = true} end
    local b = find_burrow()
    local n = 0
    for id in pairs(d.members) do
        local u = df.unit.find(tonumber(id) or -1)
        if u and b and not dry_run then pcall(dfhack.burrows.setAssignedUnit, b, u, false) end
        n = n + 1
    end
    if not dry_run then
        if b then pcall(dfhack.burrows.clearTiles, b) end
        U.site_put(STATE_KEY, {on = false, members = {}, last = {released = n, why = why, tick = now()}})
    end
    return {ok = true, released = n, why = why, dry_run = dry_run or nil}
end

-- (fb-round fix, verifier 141) the members looked over: one gone or dead,
-- or now in a strange mood, a squad, a hospital bed or a cell, is let out;
-- none left: the whole recall released (its tiles cleared).
function sweep(dry_run)
    local d = load_state()
    if not d.on and next(d.members) == nil then return {ok = true, out = 0, left = 0, nothing_to_do = true} end
    local b = find_burrow()
    local out, left = 0, 0
    for id in pairs(d.members) do
        local u = df.unit.find(tonumber(id) or -1)
        local gone = not u
        if u and not gone then
            local okd, dead = pcall(function() return dfhack.units.isDead(u) end)
            gone = okd and dead == true
        end
        local v = 'keep'
        if not gone then
            local okk, held = pcall(function() return reqscript('ai-killers').is_held(u) end)
            local okm, mood = pcall(function() return u.mood end)
            v = member_verdict({member = true, soldier = soldier(u), patient = patient(u),
                                mood = okm and type(mood) == 'number' and mood >= 0,
                                held = okk and held == true})
        end
        if gone or v == 'out' then
            if not dry_run then
                if u and b then pcall(dfhack.burrows.setAssignedUnit, b, u, false) end
                d.members[id] = nil
            end
            out = out + 1
        else
            left = left + 1
        end
    end
    if not dry_run then
        if left == 0 then
            U.site_put(STATE_KEY, d)
            return {ok = true, out = out, left = 0, released = release(false, 'nobody left to hold').released}
        end
        if out > 0 then U.site_put(STATE_KEY, d) end
    end
    return {ok = true, out = out, left = left, dry_run = dry_run or nil}
end

function status()
    local d = load_state()
    local n = 0
    for _ in pairs(d.members) do n = n + 1 end
    return {on = d.on == true, members = n, since = d.since, names = d.names, last = d.last}
end

function is_member(u)
    local ok, yes = pcall(function() return load_state().members[tostring(u.id)] == true end)
    return ok and yes == true
end
