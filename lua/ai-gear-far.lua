-- ai-gear-far (0.109.1): no soldier fetches gear far outside while there is danger out there.
--
-- B, 24 Dec 08:42-08:53 (0.109.0): DF forbids a bolt once it is shot; the AI let 109 of them go again
-- wherever they lay (disposal_unforbid), handed them one by one to the crossbow squad (assign_bolts:
-- "5 stacks, 5 bolts"), and six seconds before the alarm did so again. A marksdwarf went for them
-- ("PickupEquipment, GrabUniform to x230 y85, 25 pieces"), 100 to 160 tiles out among giant cardinals.
--
-- What the squads' lists name and lies loose above ground, FAR tiles or more from every gate, comes off them
-- (bolts, weapons, armour, quivers) while the alarm is up or a danger is in reach of the piece itself: a
-- killer bird (ai-killer-birds) or another flier within FLIER tiles, one on foot within FOOT. It is forbidden,
-- so that DF does not give it out again, and whoever is on his way to it is stopped. Another weapon in store
-- takes the place of one taken so. CALM ticks after the last danger near it a piece is let go again, for the
-- haulers. A piece its soldier stands beside is left to him; one forbidden before is not let go here.
-- Inferred, not seen: that DF drops the walk with the job, and hands no forbidden piece out.
--
--   start()          from ai-feat-gear's ensure and load: one look, then every LOOK ticks while needed
--   tester(now)      a test for one tile: above ground, not in the fort, FAR tiles from every gate? now: only
--                    with a danger in reach of it (assign_weapons, unforbid_spares, unforbid_items); else in
--                    peace too (free_bolts: a bolt out there waits for a hauler)
-- Off: gear_far_on.
--@module = true

local U = reqscript('ai-util')

FAR = 25             -- tiles from the nearest gate
BESIDE = 10          -- a piece of armour or a weapon this near its own soldier stays his
LOOK = 200           -- ticks between two looks
CALM = 1200          -- no alarm and no danger near a piece this long: over for that piece
FLIER, FOOT = 60, 40 -- tiles from the piece: a flier, one on foot...
WIDER = 1.25         -- ...and so much farther before a piece held counts as clear
KEY = 'ai-overseer/gear-far'       -- site data: {ids = {[item id] = tick of the last danger near it}}
OFF_KEY = 'ai-overseer/gear-far-off'       -- site data: {far = true, rescue = true}: what the config switches off

WATCH = WATCH or {taken = 0, freed = 0, stopped = 0, errors = 0}

local function gates() return reqscript('ai-gates') end
local function gear() return reqscript('ai-military-gear') end

function on() return U.site_get(OFF_KEY, {}).far ~= true end

local function halted()
    local ok, h = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or h ~= false
end

function far_from_gates(G, x, y, z)
    if not G.GATES.inside or G.GATES.inside[G.key(x, y, z)] then return false end
    local des = dfhack.maps.getTileFlags(x, y, z)
    if not des or des.subterranean then return false end
    local any = false
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.kind ~= 'cavern' and e.x and e.y then
            any = true
            if math.max(math.abs(e.x - x), math.abs(e.y - y)) < FAR then return false end
        end
    end
    return any
end

-- What is about now: {alarm, birds, others}. The birds one by one; the other dangers as the gates read them.
local function threats()
    local ok, idx = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx end)
    local KB = reqscript('ai-killer-birds')
    local D = {alarm = ok and type(idx) == 'number' and idx ~= 0, near = KB.near, birds = KB.birds(), others = {}}
    local bird = {}
    for _, b in ipairs(D.birds) do bird[b.id] = true end
    for _, d in ipairs((gates().visible_dangers())) do
        if not d.sealed and not bird[d.id] then
            local okf, walks = pcall(function() return df.unit.find(d.id).enemy.caste_flags.FLIER == false end)
            table.insert(D.others, {pos = d.pos, reach = okf and walks and FOOT or FLIER})
        end
    end
    return D
end

-- Is a tile in reach of the alarm or one of them? held: a piece kept back already.
local function threatened(D, x, y, held)
    if D.alarm then return true end
    local more = held and WIDER or 1
    if D.near({x = x, y = y}, FLIER * more, nil, D.birds) then return true end
    for _, d in ipairs(D.others) do
        if math.max(math.abs(d.pos.x - x), math.abs(d.pos.y - y)) <= d.reach * more then return true end
    end
    return false
end

-- The test for others, made once for a walk over many items: fn(x, y, z) -> is that far out? Never with
-- the switch off; now: only where a danger is in reach, or a piece is held back still.
function tester(now)
    local G = on() and gates()
    local D, held = G and now and threats(), {}
    for id in pairs(D and U.site_get(KEY, {}).ids or {}) do
        pcall(function() held[G.key(dfhack.items.getPosition(df.item.find(tonumber(id))))] = true end)
    end
    return function(x, y, z)
        if not G or not x then return false end
        local ok, yes = pcall(function()
            return far_from_gates(G, x, y, z) and (not D or held[G.key(x, y, z)] or threatened(D, x, y))
        end)
        return ok and yes == true
    end
end

-- the item of this id when it lies loose far outside, a danger in reach of it
local function lies_out(G, D, id)
    local it = id and id ~= -1 and df.item.find(id)
    if not it or not it.flags.on_ground then return nil end
    local x, y, z = dfhack.items.getPosition(it)
    if x and far_from_gates(G, x, y, z) and threatened(D, x, y) then return it, x, y, z end
    return nil
end

local function erase(v, id)
    local n = 0
    for i = #v - 1, 0, -1 do if v[i] == id then v:erase(i) n = n + 1 end end
    return n
end

-- DF asked to look at every kind of gear again (as ai-military-draft does after a release): a place emptied
-- here is filled from the store, and after the calm from what was let go.
local FLAGS = {'weapon', 'armor', 'shoes', 'shield', 'helm', 'gloves', 'ammo', 'pants', 'backpack', 'quiver', 'flask'}
local function ask_again()
    for _, f in ipairs(FLAGS) do pcall(function() df.global.plotinfo.equipment.update[f] = true end) end
    for _, sid in ipairs(U.fort_entity().squads) do
        for _, f in ipairs(FLAGS) do pcall(function() df.squad.find(sid).ammo.update[f] = true end) end
    end
end

-- One look at the squads: every id on their lists that lies out taken off. Returns the rows
-- {it, weapon} and how many soldiers were stopped.
local function strip(G, D)
    local rows, seen, stopped = {}, {}, 0
    local eq = gear().equipment_lists()
    local L = gear().GEAR_PART_LOCALS
    local function out(id, u)
        if seen[id] ~= nil then return seen[id] end
        local it, x, y, z = lies_out(G, D, id)
        local kind = it and df.item_type[it:getType()]
        if it and u and kind ~= 'AMMO' then
            local ux, uy, uz = dfhack.units.getPosition(u)
            if ux and math.max(math.abs(ux - x), math.abs(uy - y)) <= BESIDE and math.abs(uz - z) <= 2 then return false end
        end
        seen[id] = it ~= nil
        if it then
            table.insert(rows, {it = it, id = id, weapon = kind == 'WEAPON'})
            if eq then
                pcall(function()
                    L.vec_remove(eq.items_assigned[kind], id)
                    L.vec_add(eq.items_unassigned[kind], id)
                end)
            end
            if gear().AW_LEDGER then gear().AW_LEDGER[id] = nil end
        end
        return seen[id]
    end
    local function each(v, u, fn)
        for i = #v - 1, 0, -1 do if out(v[i], u) then fn(i) end end
    end
    for _, sid in ipairs(U.fort_entity().squads) do
        local sq = df.squad.find(sid)
        for _, pos in ipairs(sq and sq.positions or {}) do
            pcall(function()
                local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
                local u = hf and df.unit.find(hf.unit_id) or nil
                -- his walk there first: the piece is the job's until then
                local j = u and u.job.current_job
                if j and df.job_type[j.job_type] == 'PickupEquipment' then
                    local ok, id = pcall(function() return j.items[0].item.id end)
                    local d = u.path.dest
                    if ok and out(id, u) or not ok and d.x >= 0 and far_from_gates(G, d.x, d.y, d.z) and threatened(D, d.x, d.y) then
                        if U.drop_job(u, true) then stopped = stopped + 1 end
                    end
                end
                for cat = 0, df.uniform_category._last_item do
                    for _, spec in ipairs(pos.equipment.uniform[cat]) do
                        each(spec.assigned, u, function(i) spec.assigned:erase(i) end)
                    end
                end
                local v = pos.equipment.assigned_items
                each(v, u, function(i) v:erase(i) end)
                for _, f in ipairs({'quiver', 'backpack', 'flask'}) do
                    if out(pos.equipment[f], u) then pos.equipment[f] = -1 end
                end
                if u then
                    local pick, n = u.uniform.uniform_pickup, 0
                    each(pick, u, function(i) pick:erase(i) n = n + 1 end)
                    if n > 0 then u.uniform.pickup_flags.update = true end     -- (DF makes his list anew)
                end
            end)
        end
        pcall(function()
            for _, a in ipairs(sq.ammo.ammunition) do
                each(a.assigned, nil, function(i) a.assigned:erase(i) end)
            end
            local v, w = sq.ammo.ammo_items, sq.ammo.ammo_units
            each(v, nil, function(i) v:erase(i) if i < #w then w:erase(i) end end)     -- (pairs)
        end)
    end
    if #rows > 0 then ask_again() end
    return rows, stopped
end

local function note(text)
    pcall(function() reqscript('ai-feat-gates').note('gear_far', text) end)
end

-- The pieces of `mark` whose test says so let go again; the record written anew.
local function release(mark, over)
    local n, changed = 0, false
    for id, at in pairs(mark.ids or {}) do
        if over(id, at) then
            mark.ids[id], changed = nil, true
            pcall(function()
                local it = df.item.find(tonumber(id))
                if it and it.flags.forbid then it.flags.forbid = false n = n + 1 end
            end)
        end
    end
    if n > 0 then pcall(ask_again) end
    if changed then U.site_put(KEY, next(mark.ids) ~= nil and {ids = mark.ids} or {}) end
    WATCH.freed = WATCH.freed + n
    if n > 0 then note(('calm: %d piece(s) of gear and ammunition lying far outside let go for the haulers'):format(n)) end
    return n
end

-- One pass; returns whether to look again.
function look()
    local mark = U.site_get(KEY, {})
    mark.ids = mark.ids or {}
    if not on() then
        release(mark, function() return true end)
        return false
    end
    local G, D, now = gates(), threats(), U.abs_tick()
    local fresh, about = next(mark.ids) == nil, D.alarm or #D.birds + #D.others > 0
    local changed = false
    if about then
        for id, at in pairs(mark.ids) do
            pcall(function()
                local x, y = dfhack.items.getPosition(df.item.find(tonumber(id)))
                if x and threatened(D, x, y, true) then mark.ids[id], changed = now, true end
            end)
        end
    end
    if about and G.GATES.inside and not halted() then
        local rows, stopped = strip(G, D)
        local weapons = 0
        for _, r in ipairs(rows) do
            if r.weapon then weapons = weapons + 1 end
            if not r.it.flags.forbid then
                r.it.flags.forbid = true
                mark.ids[tostring(r.id)], changed = now, true
            end
        end
        if changed then U.site_put(KEY, {ids = mark.ids}) changed = false end
        WATCH.taken, WATCH.stopped = WATCH.taken + #rows, WATCH.stopped + stopped
        if weapons > 0 then pcall(function() gear().assign_weapons(false, weapons) end) end
        if #rows > 0 and (fresh or weapons > 0 or stopped > 0) then
            note(('danger outside: %d piece(s) lying %d tiles or more from the gates taken off the soldiers (%d weapon(s)); %d stopped on the way')
                :format(#rows, FAR, weapons, stopped))
        end
    end
    if changed then U.site_put(KEY, {ids = mark.ids}) end
    release(mark, function(_, at)
        local age = type(at) == 'number' and now - at
        return not age or age < 0 or age >= CALM
    end)
    return about or next(mark.ids) ~= nil
end

local function beat_of(token)
    local beat
    beat = function()
        if WATCH.token ~= token then return end        -- a newer one runs
        WATCH.timer = nil
        local ok, more = (dfhack.ai_watched or pcall)(function() return look() end, 'gear_far')
        local okr, wait = (dfhack.ai_watched or pcall)(function() return reqscript('ai-rescue-out').look() end, 'rescue_out')
        if not ok then WATCH.error = tostring(more):sub(1, 200) elseif not okr then WATCH.error = tostring(wait):sub(1, 200) end
        if not (ok and okr) then WATCH.errors = WATCH.errors + 1 end
        if ok and not more and okr and not wait then WATCH.token = nil return end
        WATCH.timer = dfhack.timeout(LOOK, 'ticks', beat)
    end
    return beat
end

function start()
    if WATCH.token and WATCH.timer then
        local ok, runs = pcall(dfhack.timeout_active, WATCH.timer)
        if not ok or runs then return end
    end
    WATCH.token = {}
    beat_of(WATCH.token)()
end

function stop() WATCH.token, WATCH.timer = nil, nil end

-- the action gear_far_mode {far, rescue}: the config's switches
function mode(a)
    if type(a.far) ~= 'boolean' or type(a.rescue) ~= 'boolean' then
        return {ok = false, rejected = true, error = 'gear_far_mode needs far and rescue: true or false'}
    end
    if a.dry_run then return {ok = true, dry_run = true} end
    local ok, err = U.site_put(OFF_KEY, {far = not a.far or nil, rescue = not a.rescue or nil})
    if not ok then return {ok = false, error = 'not saved: ' .. tostring(err)} end
    start()
    return {ok = true, far = a.far, rescue = a.rescue}
end

function report()
    local mark, n = U.site_get(KEY, {}), 0
    for _ in pairs(mark.ids or {}) do n = n + 1 end
    return {far = on(), rescue = U.site_get(OFF_KEY, {}).rescue ~= true, held = n, taken = WATCH.taken, freed = WATCH.freed,
            stopped = WATCH.stopped, watching = WATCH.token ~= nil, errors = WATCH.errors, error = WATCH.error,
            rescued = reqscript('ai-rescue-out').WATCH}
end
