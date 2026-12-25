-- ai-patient-water: the thirst of an unconscious patient near death set back.
-- (0.109.1, the owner's yes of 24 Dec) B, 24 Dec: Sigun and Urvad lay unconscious in
-- hospital beds with a GiveWater job each, four wells and free buckets and carriers, and
-- died of thirst at 75000; three more passed 60000 and only lived because they woke.
-- (Inferred: DF's carriers give no water to one who isn't conscious.) So the way left is
-- DFHack's own, as its full-heal does it and ai-insane's water: counters2.thirst_timer
-- set to 0. A direct change of the game's numbers, not a DF job: the brain says so
-- each time, and its switch safety_patient_water_on turns it off.
--
-- Kept narrow, and judged here on the live unit whatever the brain asked: a living sane
-- citizen, unconscious, in a bed, not asleep, a soldier only while resting, thirst at or
-- past THIRST (dehydrated 50000, dead 75000) or hunger past HUNGER (starving 75000).
-- Whoever is conscious is never touched (they are got up or wait for their carrier: ai-thirst).
-- A reading that fails is a no. Only the timer that is due is set, once in RETRY ticks.
--@ module = true

local U = reqscript('ai-util')

SITE_KEY = 'ai-overseer/patient-water'
THIRST = 50000
HUNGER = 65000
WATCH = 25000            -- listed for the brain from this thirst (DF: thirsty)...
WATCH_HUNGER = 50000     -- ...or this hunger
RETRY = 600              -- the same dwarf not again within half a day
KEEP = 403200            -- a dwarf's record kept a year
MAX_ROWS = 12

local function state()
    local st = U.site_get(SITE_KEY, {})
    if type(st.who) ~= 'table' then st.who = {} end
    return st
end

-- The value fn gives, or nil when it throws or gives nothing.
local function read(fn)
    local ok, v = pcall(fn)
    if ok and v ~= nil then return v end
    return nil
end

local function name_of(u) return U.name_of_conv(u, function(s) return read(function() return dfhack.df2utf(s) end) or s end) end

-- May this dwarf's timers be touched, the numbers apart? true, or false and why not.
function fit(u)
    local function no(why) return false, why end
    local dead = read(function() return dfhack.units.isDead(u) end)
    if dead == nil then return no('alive or dead could not be read') end
    if dead then return no('dead') end
    local cit = read(function() return dfhack.units.isCitizen(u) end)      -- (false for the insane: ai-insane has them)
    if cit == nil then return no('citizen or not could not be read') end
    if cit ~= true then return no('no sane citizen of the fort') end
    local unc = read(function() return u.counters.unconscious end)
    if type(unc) ~= 'number' then return no('conscious or not could not be read') end
    if unc <= 0 then return no('conscious') end
    local bed = read(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(u.pos.x, u.pos.y, u.pos.z))
        local t = b ~= nil and df.building_type[b:getType()] or nil
        return t == 'Bed' or t == 'TractionBench'          -- (0.110) whoever is in traction lies on the bench, for weeks
    end)
    if bed == nil then return no('in a bed or not could not be read') end
    if not bed then return no('not in a bed') end
    local job = read(function()
        local j = u.job.current_job
        if not j then return 'none' end
        return df.job_type[j.job_type]
    end)
    if type(job) ~= 'string' then return no('their job could not be read') end
    if job:find('^Sleep') then return no('asleep, not unconscious') end
    local squad = read(function() return u.military.squad_id end)
    if type(squad) ~= 'number' then return no('soldier or not could not be read') end
    if squad ~= -1 and job ~= 'Rest' then return no('a soldier who is not resting') end
    return true
end

local function timers(u)
    local th = read(function() return u.counters2.thirst_timer end)
    local hu = read(function() return u.counters2.hunger_timer end)
    return type(th) == 'number' and th or nil, type(hu) == 'number' and hu or nil
end

local function tried_lately(rec, now)
    local t = type(rec) == 'table' and tonumber(rec.tried) or nil
    return t ~= nil and now - t >= 0 and now - t < RETRY
end

-- The report's section: the unconscious in bed who are thirsty or hungry, the nearest to death first.
function report()
    local st, rows = state(), {}
    for _, u in ipairs(U.citizens(false, true)) do
        local th, hu = timers(u)
        if (th and th >= WATCH or hu and hu >= WATCH_HUNGER) and fit(u) then
            local rec = st.who[tostring(u.id)]
            rec = type(rec) == 'table' and rec or {}
            table.insert(rows, {id = u.id, name = name_of(u), thirst = th, hunger = hu, x = u.pos.x, y = u.pos.y, z = u.pos.z,
                                tried = rec.tried, n = rec.n, error = rec.error})
        end
    end
    table.sort(rows, function(a, b)
        local x, y = math.max(a.thirst or 0, a.hunger or 0), math.max(b.thirst or 0, b.hunger or 0)
        if x ~= y then return x > y end
        return a.id < b.id
    end)
    local n = #rows
    for i = n, MAX_ROWS + 1, -1 do rows[i] = nil end
    return {n = n, list = rows, bar_thirst = THIRST, bar_hunger = HUNGER, retry = RETRY}
end

local function set_zero(u, field)
    local ok, e = pcall(function() u.counters2[field] = 0 end)
    if not ok then return nil, tostring(e):sub(1, 120) end
    if read(function() return u.counters2[field] end) ~= 0 then return nil, field .. ' did not take' end
    return true
end

-- patient_water{units = {ids}}: each judged anew on the live unit; whoever isn't due is left with why.
function water(a)
    local function reject(e) return {ok = false, rejected = true, error = e} end
    if type(a.units) ~= 'table' or #a.units == 0 then return reject('patient_water: units is a list of unit ids') end
    local ids = {}
    for _, id in ipairs(a.units) do
        local n = type(id) == 'number' and math.tointeger(id) or nil
        if not n then return reject('patient_water: units is a list of unit ids') end
        table.insert(ids, n)
    end
    local dry, now, st = a.dry_run == true, U.now_tick(0), state()
    local done, skipped, watered, fed = {}, {}, 0, 0
    if now <= 0 then return reject('the date could not be read') end
    for _, id in ipairs(ids) do
        local u, key = df.unit.find(id), tostring(id)
        local ok, why = false, 'no such unit'
        if u then ok, why = fit(u) end
        local th, hu
        if ok then
            th, hu = timers(u)
            if not th then ok, why = false, 'their thirst could not be read'
            elseif th < THIRST and (hu or 0) < HUNGER then ok, why = false, ('not due (thirst %d, hunger %s)'):format(th, tostring(hu))
            elseif tried_lately(st.who[key], now) then ok, why = false, 'done within the last half day' end
        end
        if not ok then
            table.insert(skipped, {id = id, why = why})
        else
            local row = {id = id, name = name_of(u), thirst_before = th, hunger_before = hu}
            if dry then
                row.watered, row.fed = th >= THIRST or nil, (hu or 0) >= HUNGER or nil
            else
                local e1, e2
                if th >= THIRST then row.watered, e1 = set_zero(u, 'thirst_timer') end
                if (hu or 0) >= HUNGER then row.fed, e2 = set_zero(u, 'hunger_timer') end
                row.error = e1 or e2
                local rec = type(st.who[key]) == 'table' and st.who[key] or {}
                st.who[key] = {tried = now, n = (tonumber(rec.n) or 0) + ((row.watered or row.fed) and 1 or 0), error = row.error}
            end
            if row.watered then watered = watered + 1 end
            if row.fed then fed = fed + 1 end
            table.insert(done, row)
        end
    end
    if not dry and #done > 0 then
        for key, rec in pairs(st.who) do
            if type(rec) ~= 'table' or now - (tonumber(rec.tried) or 0) >= KEEP then st.who[key] = nil end
        end
        U.site_put(SITE_KEY, st)
    end
    local out = {ok = watered + fed > 0, watered = watered, fed = fed, units = done, skipped = skipped, dry_run = dry or nil,
                 how = 'DFHack cheat: counters2.thirst_timer / hunger_timer set to 0 (as full-heal does)'}
    if dry then out.ok = true
    elseif not out.ok then
        out.error = done[1] and done[1].error or skipped[1] and skipped[1].why or 'nobody due'
        out.rejected = #done == 0 or nil
    end
    return out
end
