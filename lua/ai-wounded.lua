-- ai-wounded (0.110 2.9): how long the wounded lie before they are in a hospital bed, and the bleeding first.
--
-- B, 23-24 Dec: patients waited on 278 days and 11 dwarves bled to death; nobody could tell whether a bed would have
-- saved them, as no wait was ever measured. Here each citizen DF wants care for is booked from the first
-- look that sees him hurt and out of a hospital until the first that sees him in one:
--           (0.118) list rows: need, job, taken as now; carries: the jobs to carry him so far, carrier: one was seen taken
--   section wounded {waiting, bleeding, list, waits = {{id, name, hours, bled}}, n, mean_hours, worst_hours, died, first}
--           (0.112) lost = {{id, name, hours, bed, bled, blood, thirst, hunger, need, job, taken}}: who died while DF still
--           wanted care for him, in a bed or not, as the last look saw him: hours since he was hurt, the blood left, the
--           timers, the first treatment still asked, whether a job for it stood and whether anybody had taken it
--           (0.118q) and how he ended: cause (DF's word), lived (hours from the first look that saw him hurt to his death), foe
--           (who struck him still stood then), x, y, z, out (out of the alarm's shelter), down (he lay). Fort B, 134249: of eleven
--           lost eight were killed in the fight itself, and nothing in the rows said so
--           list rows of one who waits to be carried, untaken: out, reach = the grown of no squad with the labour who can walk to him
--           (0.118s) asked, fell (list and lost): the hours from that first look until DF was first seen to want a treatment, until
--           he was first seen lying. Asmel bled 19 hours with no job to carry him, a diagnosis asked at the last look alone:
--           nothing said whether he stood till then
--   action wounded_first   the jobs of a bleeding patient (carried in, dressed, stitched, operated) before other work, the
--                          emptiest of blood first (ai-feat-donow, class wounded); then, behind the cells, the gates and
--                          the weapons, whoever waits to be carried and doesn't bleed, and a drink for the thirsty in bed (class fallen)
-- A look is a report (several a day), so a wait is right to a few hours; `n` counts only waits seen from their start.
--@ module = true

local U = reqscript('ai-util')

KEY = 'ai-overseer/wounded'
HOUR = 50
WAITS_MAX, LIST_MAX, LOST_MAX = 30, 12, 30
-- (0.112) DF's own mark of a thirsty dwarf (dead at 75000). Bench, 25 Dec: a soldier in bed from day 1.8 with his
-- GiveWater job seen on day 9 got his drink on day 14, at 42150; 3 of 31 carriers were free.
DRY = 25000
JOBS = {RecoverWounded = 1, DressWound = 2, Suture = 3, Surgery = 4, DiagnosePatient = 5, CleanPatient = 6, ImmobilizeBreak = 7,
        SetBone = 8, GiveWater = 9, GiveWater2 = 9}

local function read(fn)
    local ok, v = pcall(fn)
    if ok then return v end
    return nil
end

function state()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    d.hurt = type(d.hurt) == 'table' and d.hurt or {}
    d.waits = type(d.waits) == 'table' and d.waits or {}
    d.care = type(d.care) == 'table' and d.care or {}
    d.lost = type(d.lost) == 'table' and d.lost or {}
    return d
end

-- does a wound of his bleed now
function bleeds(u)
    return read(function()
        for _, w in ipairs(u.body.wounds) do
            for _, p in ipairs(w.parts) do
                if (tonumber(p.bleeding) or 0) > 0 then return true end
            end
        end
        return false
    end) == true
end

-- the share of his blood left, 1 when it can't be read
function blood(u)
    local v = read(function() return u.body.blood_count / u.body.blood_max end)
    return type(v) == 'number' and v == v and v or 1
end

local function hurt(u)
    return read(function() return u.health ~= nil and u.health.flags.needs_healthcare == true end) == true or bleeds(u)
end

local function zones() return read(function() return (reqscript('ai-health').hospital_zones()) end) or {} end

-- in a hospital's bed or traction bench: walking through its zone, or lying on its floor, is still waiting
local function in_hospital(u, zs)
    return read(function()
        local b = dfhack.buildings.findAtTile(u.pos)
        local t = b and b:getType()
        if t ~= df.building_type.Bed and t ~= df.building_type.TractionBench then return false end
        for _, z in ipairs(dfhack.buildings.findCivzonesAt(u.pos) or {}) do if zs[z.id] then return true end end
        return false
    end) == true
end

local function called(u) return read(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end) or tostring(u.id) end

NEEDS = {'rq_diagnosis', 'rq_immobilize', 'rq_dressing', 'rq_cleaning', 'rq_surgery', 'rq_suture', 'rq_setting',
         'rq_traction', 'rq_crutch'}

-- whom a job is for: its patient, or for a drink any unit it names but its worker
local function patient_of(j, rank)
    local u = read(function() return dfhack.job.getGeneralRef(j, df.general_ref_type.UNIT_PATIENT):getUnit() end)
    if u or rank ~= JOBS.GiveWater then return u end
    return read(function()
        for _, r in ipairs(j.general_refs) do
            local id = read(function() return r.unit_id end)
            if id and r:getType() ~= df.general_ref_type.UNIT_WORKER then return df.unit.find(id) end
        end
    end)
end

-- (0.112) the care jobs that stand, by patient: {[unit id] = {job, taken}}; (0.118s) the one to carry him before any other:
-- beside a drink on its way it was not told, nor counted
local function standing()
    local out, link = {}, read(function() return df.global.world.jobs.list.next end)
    while link do
        local j = link.item
        local name = j and df.job_type[j.job_type] or ''
        if JOBS[name] then
            local u = patient_of(j, JOBS[name])
            if u then
                local taken = read(function() return dfhack.job.getWorker(j) ~= nil end) == true
                local carry, was = name == 'RecoverWounded', out[u.id]
                if not was or carry and not was.id or taken and (carry or not was.id) then out[u.id] = {job = name, taken = taken or nil, id = carry and j.id or nil} end
            end
        end
        link = link.next
    end
    return out
end

local function shut_out(p) return read(function() return reqscript('ai-rescue-out').left_out(p.x, p.y, p.z) end) == true or nil end

-- (0.118q) who could carry him: grown, of no squad, with the labour, in his walk group (as DF's own rescuers)
local function reach(p)
    return read(function()
        local g, n = dfhack.maps.getWalkableGroup(p), 0
        for _, u in ipairs(U.citizens(true)) do
            if u.status.labors[df.unit_labor.RECOVER_WOUNDED] and dfhack.units.isAdult(u) and u.military.squad_id == -1
                and g > 0 and dfhack.maps.getWalkableGroup(u.pos) == g then n = n + 1 end
        end
        return n
    end)
end

-- (0.118q) how he died, by DF's incident, into his row of the lost
local function ended(u, was)
    local inc = read(function() return df.incident.find(u.counters.death_id) end)
    if not inc then return end
    was.cause = read(function() return df.death_type[inc.death_cause] end)
    local t = read(function() return inc.event_year * 403200 + inc.event_time end)
    local from = tonumber(was.at)
    if t and from and t >= from then was.lived = (t - from) // HOUR end
    was.foe = read(function()
        local k = inc.criminal ~= -1 and df.unit.find(inc.criminal)
        return k and k.id ~= u.id and not dfhack.units.isDead(k)
    end) or nil
end

-- everybody DF wants care for, as he is at this look; one of them dead since the last: into `lost`
local function watch(st, now, zs, units)
    local jobs_, care, changed = read(standing) or {}, {}, false
    for _, u in ipairs(units) do
        if hurt(u) then
            local was, j = st.care[tostring(u.id)], jobs_[u.id] or {}
            local rec = {at = type(was) == 'table' and (tonumber(was.at) or now) <= now and was.at or now, seen = now, name = called(u),
                         bed = in_hospital(u, zs) or nil, bled = (bleeds(u) or type(was) == 'table' and was.bled) or nil,
                         blood = math.floor(blood(u) * 100 + 0.5), job = j.job, taken = j.taken,
                         thirst = read(function() return u.counters2.thirst_timer end), hunger = read(function() return u.counters2.hunger_timer end)}
            -- (0.118) how often DF made the job to carry him anew. Monastery, 26 Dec: a job for the one patient put first seven times
            -- in eight days, a new one each time, and he never came to a hospital (there was none); who dropped them no log says
            local old = type(was) == 'table' and was or {}
            rec.carry = j.id or old.carry
            rec.carries = (tonumber(old.carries) or 0) + (j.id and j.id ~= old.carry and 1 or 0)
            rec.x, rec.y, rec.z = u.pos.x, u.pos.y, u.pos.z
            rec.out, rec.down = shut_out(u.pos), read(function() return u.flags1.on_ground == true end) or nil
            rec.carrier = (old.carrier or j.id and j.taken) and true or nil      -- somebody was seen at one of them
            for _, n in ipairs(NEEDS) do
                if not rec.need and read(function() return u.health.flags[n] end) == true then rec.need = n:gsub('^rq_', '') end
            end
            local hours = (now - rec.at) // HOUR
            rec.asked, rec.fell = old.asked or rec.need and hours or nil, old.fell or rec.down and hours or nil
            care[tostring(u.id)] = rec
        end
    end
    for key, was in pairs(st.care) do
        local u = not care[key] and type(was) == 'table' and read(function() return df.unit.find(tonumber(key)) end)
        if u and read(function() return dfhack.units.isDead(u) end) == true then
            ended(u, was)
            was.id, was.hours, was.at, was.seen = tonumber(key), ((tonumber(was.seen) or now) - (tonumber(was.at) or now)) // HOUR, now, nil
            table.insert(st.lost, was)
            while #st.lost > LOST_MAX do table.remove(st.lost, 1) end
            changed = true
        end
    end
    changed = changed or next(care) ~= nil or next(st.care) ~= nil
    st.care = care
    return changed
end

-- one look: the book brought up to now. Returns the rows of those who wait.
function look(st, now)
    local zs, rows, here, changed = zones(), {}, {}, false
    for _, u in ipairs(U.citizens(false, true)) do
        local key = tostring(u.id)
        here[key] = true
        local rec, bled = st.hurt[key], bleeds(u)
        if hurt(u) and not in_hospital(u, zs) then
            if type(rec) ~= 'table' or (tonumber(rec.at) or 0) > now then
                rec = {at = now, name = called(u)}
                st.hurt[key], changed = rec, true
            end
            if bled and not rec.bled then rec.bled, changed = true, true end
            table.insert(rows, {id = u.id, name = rec.name, hours = (now - rec.at) // HOUR, bleeding = bled or nil,
                                blood = math.floor(blood(u) * 100 + 0.5), x = u.pos.x, y = u.pos.y, z = u.pos.z})
        elseif rec then
            if in_hospital(u, zs) then                       -- in its bed now
                table.insert(st.waits, {id = u.id, name = rec.name, hours = (now - (tonumber(rec.at) or now)) // HOUR, bled = rec.bled, at = now})
                while #st.waits > WAITS_MAX do table.remove(st.waits, 1) end
                st.n = (tonumber(st.n) or 0) + 1
                st.sum = (tonumber(st.sum) or 0) + st.waits[#st.waits].hours
            else
                st.healed = (tonumber(st.healed) or 0) + 1   -- well again without a bed
            end
            st.hurt[key], changed = nil, true
        end
    end
    for key in pairs(st.hurt) do
        if not here[key] then
            local u = read(function() return df.unit.find(tonumber(key)) end)
            if u and read(function() return dfhack.units.isDead(u) end) == true then st.died = (tonumber(st.died) or 0) + 1 end
            st.hurt[key], changed = nil, true
        end
    end
    if read(function() return watch(st, now, zs, U.citizens(false, true)) end) then changed = true end
    table.sort(rows, function(a, b)
        if (a.bleeding or false) ~= (b.bleeding or false) then return a.bleeding == true end
        if a.blood ~= b.blood then return a.blood < b.blood end
        return a.id < b.id
    end)
    return rows, changed
end

-- a prisoner of another people: his drink goes before no other work (not known: one of ours)
local function stranger(u)
    return read(function() return dfhack.units.isCitizen(u, true) == false and dfhack.units.isResident(u) == false end) == true
end
local function dry(u) return not stranger(u) and (tonumber(read(function() return u.counters2.thirst_timer end)) or 0) >= DRY end

-- the untaken jobs for the wounded, {job, bled, blood, rank}, the bleeding first
local function jobs(zs)
    local out, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        local r = j and JOBS[df.job_type[j.job_type] or '']
        if r and not j.flags.suspend and read(function() return dfhack.job.getWorker(j) == nil end) ~= false then
            local u = patient_of(j, r)
            if u then
                local bled = bleeds(u)
                if bled or r == 1 or r == JOBS.GiveWater and dry(u) then table.insert(out, {job = j, bled = bled, blood = blood(u), rank = r, u = u}) end
            end
        end
        link = link.next
    end
    table.sort(out, function(a, b)
        if a.bled ~= b.bled then return a.bled end
        if a.blood ~= b.blood then return a.blood < b.blood end
        if a.rank ~= b.rank then return a.rank < b.rank end
        return a.job.id < b.job.id
    end)
    return out
end

function report()
    local st, now = state(), U.now_tick(0)
    local out = {waiting = 0, bleeding = 0, list = {}, first = 0}
    if now <= 0 then return {error = 'the date could not be read'} end
    local rows, changed = look(st, now)
    if changed then U.site_put(KEY, st) end
    out.waiting = #rows
    for i, r in ipairs(rows) do
        if r.bleeding then out.bleeding = out.bleeding + 1 end
        local c = st.care[tostring(r.id)]
        if type(c) == 'table' then r.need, r.job, r.taken, r.carries, r.carrier = c.need, c.job, c.taken, c.carries, c.carrier
            r.out, r.down, r.asked, r.fell = c.out, c.down, c.asked, c.fell
            if i <= LIST_MAX and c.job == 'RecoverWounded' and not c.taken then r.reach = reach(xyz2pos(r.x, r.y, r.z)) end
        end
        if i <= LIST_MAX then table.insert(out.list, r) end
    end
    local okj, js = pcall(jobs)
    -- (one that waits its turn in the ledger was asked for already)
    local held = read(function() return reqscript('ai-feat-donow').held() end) or {}
    for _, j in ipairs(okj and js or {}) do
        if not held[tostring(j.job.id)] and read(function() return j.job.flags.do_now end) ~= true then out.first = out.first + 1 end
    end
    out.waits, out.n, out.died, out.healed = st.waits, tonumber(st.n) or 0, tonumber(st.died) or 0, tonumber(st.healed) or 0
    out.lost = st.lost
    if out.n > 0 then out.mean_hours = (tonumber(st.sum) or 0) // out.n end
    for _, w in ipairs(st.waits) do out.worst_hours = math.max(out.worst_hours or 0, tonumber(w.hours) or 0) end
    return out
end

-- wounded_first{dry_run}
function first(a)
    local list, by = jobs(), {wounded = {}, fallen = {}}
    for _, j in ipairs(list) do table.insert(j.bled and by.wounded or by.fallen, j.job) end
    local units = {}                     -- (0.118) whom it is for and with what: the effect is judged by them
    for i, j in ipairs(list) do
        if i > LIST_MAX then break end
        local water = j.rank == JOBS.GiveWater
        table.insert(units, {id = j.u.id, what = water and 'water' or j.rank == 1 and 'carry' or 'care', bleeding = j.bled or nil,
                             thirst = water and read(function() return j.u.counters2.thirst_timer end) or nil})
    end
    if #list == 0 then return {ok = false, rejected = true, error = 'no untaken job for a bleeding, a fallen or a parched dwarf'} end
    local dry, D = a.dry_run == true or nil, reqscript('ai-feat-donow')
    local ids = {}                       -- (0.118q) each set of patients judged by itself: the ledger had asks for others in one row
    for _, r in ipairs(units) do table.insert(ids, r.id .. ' ' .. r.what) end
    table.sort(ids)
    local out = {ok = true, key = table.concat(ids, ', '), jobs = #list, bleeding = #by.wounded, first = 0, waiting = 0, already = 0, dry_run = dry, units = units}
    for _, class in ipairs({'wounded', 'fallen'}) do
        local w = D.want(class, by[class], {whole = true, dry = dry})
        for _, k in ipairs({'first', 'waiting', 'already'}) do out[k] = out[k] + (w[k] or 0) end
    end
    return out
end
