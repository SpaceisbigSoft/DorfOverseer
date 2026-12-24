-- ai-gear-far (0.109.1): no soldier fetches gear far outside while there is danger out there.
--
-- B, 24 Dec 08:42-08:53 (0.109.0): DF forbids a bolt once it is shot; the AI let 109 of them go again
-- wherever they lay (disposal_unforbid), handed them one by one to the crossbow squad (assign_bolts:
-- "5 stacks, 5 bolts"), and six seconds before the alarm did so again. A marksdwarf went for them
-- ("PickupEquipment, GrabUniform to x230 y85, 25 pieces"), 100 to 160 tiles out among giant cardinals.
--
-- While the alarm is up, or a dangerous flier is over the surface: what the squads' lists name and lies
-- loose above ground, FAR tiles or more from every gate, comes off them (bolts, weapons, armour, quivers),
-- is forbidden so that DF does not give it out again, and whoever is on his way to it is stopped. Another
-- weapon in store takes the place of one taken so. Calm for CALM ticks: what was forbidden here is let go
-- again, for the haulers. A piece its soldier stands beside is left to him; one forbidden before is not
-- let go here. Inferred, not seen: that DF drops the walk with the job, and hands no forbidden piece out.
--
--   start()          from ai-feat-gear's ensure and load: one look, then every LOOK ticks while needed
--   tester(now)      a test for one tile: above ground, not in the fort, FAR tiles from every gate? now: only
--                    while there is danger (assign_weapons, unforbid_spares, unforbid_items); else in peace
--                    too (free_bolts: a bolt out there waits for a hauler)
-- Off: gear_far_on.
--@module = true

local U = reqscript('ai-util')

FAR = 25             -- tiles from the nearest gate
BESIDE = 10          -- a piece of armour or a weapon this near its own soldier stays his
LOOK = 200           -- ticks between two looks
CALM = 1200          -- no alarm and no flier this long: over
KEY = 'ai-overseer/gear-far'       -- site data: {seen = tick, ids = {[item id] = true}}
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

-- the alarm, or a dangerous flier above ground
function danger()
    local ok, idx = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx end)
    if ok and type(idx) == 'number' and idx ~= 0 then return true end
    for _, d in ipairs((gates().visible_dangers())) do
        local okf, yes = pcall(function()
            local des = dfhack.maps.getTileFlags(d.pos.x, d.pos.y, d.pos.z)
            return df.unit.find(d.id).enemy.caste_flags.FLIER and des and not des.subterranean
        end)
        if okf and yes then return true end
    end
    return false
end

local function recent(mark)
    local age = mark.seen and U.abs_tick() - mark.seen
    return age ~= nil and age >= 0 and age < CALM
end

-- The test for others, made once for a walk over many items: fn(x, y, z) -> is that far out? Never with
-- the switch off; now: only while there is danger.
function tester(now)
    local G = on() and (not now or recent(U.site_get(KEY, {}))) and gates()
    return function(x, y, z)
        if not G or not x then return false end
        local ok, yes = pcall(far_from_gates, G, x, y, z)
        return ok and yes == true
    end
end

-- the item of this id when it lies loose far outside
local function lies_out(G, id)
    local it = id and id ~= -1 and df.item.find(id)
    if not it or not it.flags.on_ground then return nil end
    local x, y, z = dfhack.items.getPosition(it)
    if x and far_from_gates(G, x, y, z) then return it, x, y, z end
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
local function strip(G)
    local rows, seen, stopped = {}, {}, 0
    local eq = gear().equipment_lists()
    local L = gear().GEAR_PART_LOCALS
    local function out(id, u)
        if seen[id] ~= nil then return seen[id] end
        local it, x, y, z = lies_out(G, id)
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
                    if ok and out(id, u) or not ok and d.x >= 0 and far_from_gates(G, d.x, d.y, d.z) then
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

-- What was forbidden here let go again.
local function release(mark)
    local n = 0
    for id in pairs(mark.ids or {}) do
        pcall(function()
            local it = df.item.find(tonumber(id))
            if it and it.flags.forbid then it.flags.forbid = false n = n + 1 end
        end)
    end
    if n > 0 then pcall(ask_again) end
    U.site_put(KEY, {})
    WATCH.freed = WATCH.freed + n
    if n > 0 then note(('calm: %d piece(s) of gear and ammunition lying far outside let go for the haulers'):format(n)) end
    return n
end

-- One pass; returns whether to look again.
function look()
    local mark = U.site_get(KEY, {})
    local held = next(mark) ~= nil
    if not on() then
        if held then release(mark) end
        return false
    end
    local G = gates()
    if danger() then
        if halted() then return true end
        local fresh = not recent(mark)
        mark.seen, mark.ids = U.abs_tick(), mark.ids or {}
        local rows, stopped = {}, 0
        if G.GATES.inside then rows, stopped = strip(G) end
        local weapons, n = 0, 0
        for _, r in ipairs(rows) do
            n = n + 1
            if r.weapon then weapons = weapons + 1 end
            if not r.it.flags.forbid then
                r.it.flags.forbid = true
                mark.ids[tostring(r.id)] = true
            end
        end
        U.site_put(KEY, mark)
        WATCH.taken, WATCH.stopped = WATCH.taken + n, WATCH.stopped + stopped
        if weapons > 0 then pcall(function() gear().assign_weapons(false, weapons) end) end
        if n > 0 and (fresh or weapons > 0 or stopped > 0) then
            note(('danger outside: %d piece(s) lying %d tiles or more from the gates taken off the soldiers (%d weapon(s)); %d stopped on the way')
                :format(n, FAR, weapons, stopped))
        end
        return true
    end
    if not held then return false end
    if recent(mark) then return true end
    release(mark)
    return false
end

local function beat_of(token)
    local beat
    beat = function()
        if WATCH.token ~= token then return end        -- a newer one runs
        WATCH.timer = nil
        local ok, more = pcall(look)
        local okr, wait = pcall(function() return reqscript('ai-rescue-out').look() end)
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
