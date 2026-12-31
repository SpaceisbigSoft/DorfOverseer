--@module = true
PART_VERSION = '0.110.0'

local function R() return reqscript('ai-scenario-pr7-read') end
local FINISH = {SmoothWall = true, SmoothFloor = true, DetailWall = true, DetailFloor = true}
local NEAR, FAR = 4, 9  -- the quiet finishing cube and a guess for a comparison bed
local FAST = 5          -- a guess for sampling jobs and occupants
local MAX_JOBS = 512    -- a guess for the largest queue prefix to sample

local function jobs()
    local out, node, n = {}, df.global.world.jobs.list.next, 0
    while node and n < MAX_JOBS do
        if node.item and FINISH[df.job_type[node.item.job_type]] then out[#out + 1] = node.item end
        node, n = node.next, n + 1
    end
    return out
end

local function asleep(u)
    local j = u.job.current_job
    local bed = j and R().thing(u.pos)
    return j and j.job_type == df.job_type.Sleep and u.counters.unconscious > 0
        and R().built(bed) and bed:getType() == df.building_type.Bed and j.id or nil
end

local function gap(a, b) return math.max(math.abs(a.x-b.x), math.abs(a.y-b.y), math.abs(a.z-b.z)) end

finish_noise = {beat = FAST, try_later = true}
function finish_noise.anchor()
    local sleepers = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local j = asleep(u)
        if j then sleepers[#sleepers + 1] = {id = u.id, job = j, p = R().unit_pos(u)} end
    end
    for _, j in ipairs(jobs()) do
        local near, far
        if dfhack.job.getWorker(j) then
            for _, bed in ipairs(sleepers) do
                local d = gap(j.pos, bed.p)
                if d <= NEAR then near = near or bed
                elseif d >= FAR and j.pos.z == bed.p.z then far = far or bed end
            end
        end
        if near and far then
            return {near = near, far = far, job = j.id, start = R().now(), finish = 0, near_n = 0, far_n = 0,
                    noisy = 0, thoughts = {}, witness = {near_unit = near.id, far_unit = far.id, job = j.id}}
        end
    end
    return nil, 'no active finish job with a sleeping near bed and a sleeping same-level comparison bed'
end

function finish_noise.read(a, seen)
    local near, far = df.unit.find(a.near.id), df.unit.find(a.far.id)
    if not near or not far or dfhack.units.isDead(near) or dfhack.units.isDead(far) then return nil, 'a comparison sleeper is no longer observable' end
    local active = false
    for _, j in ipairs(jobs()) do
        if j.id == a.job and dfhack.job.getWorker(j) then
            a.finish, active = a.finish + 1, true
            a.last_finish = R().now()
            if j.flags.noise then a.noisy = a.noisy + 1 end
        end
    end
    if active then
        if asleep(near) == a.near.job then a.near_n = a.near_n + 1 end
        if asleep(far) == a.far.job then a.far_n = a.far_n + 1 end
    end
    local soul = near.status.current_soul
    if not soul then return nil, 'the sleeper’s native thoughts are unreadable' end
    for _, em in ipairs(soul.personality.emotions) do
        local tick = em.year * 403200 + em.year_tick
        if em.thought == df.unit_thought_type.SleepNoise and tick > a.start and a.last_finish
                and math.abs(tick - a.last_finish) <= 2 * FAST then a.thoughts[tick] = true end
    end
    -- A wake and a noise thought are separate observations, even when they coincide.
    local function woke(u, bed, before)
        local j = u.job.current_job
        local recent = a.last_finish and R().now() - a.last_finish <= 2 * FAST
        return math.max(before or 0, recent and u.counters.unconscious == 0 and (not j or j.id ~= bed.job) and 1 or 0)
    end
    return {finish_samples = a.finish, noisy_samples = a.noisy, near_bed_samples = a.near_n, far_bed_samples = a.far_n,
            near_wakes = woke(near, a.near, seen.near_wakes), far_wakes = woke(far, a.far, seen.far_wakes), noise_thoughts = R().count(a.thoughts)}
end

local function furniture(zone)
    local out, seen = {}, {}
    for _, p in ipairs(R().mask(zone) or {}) do
        local b = R().thing(p)
        if R().built(b) and not seen[b.id] then
            seen[b.id] = true
            local kind = df.building_type[b:getType()]
            out[kind] = (out[kind] or 0) + 1
        end
    end
    return out
end

local function seats(zone)
    local chairs, tables, open = {}, {}, {}
    for _, p in ipairs(R().mask(zone)) do
        local b = R().thing(p)
        if R().built(b) and b:getType() == df.building_type.Chair then chairs[#chairs + 1] = {p.x, p.y}
        elseif R().built(b) and b:getType() == df.building_type.Table then tables[#tables + 1] = {p.x, p.y}
        elseif not b and R().floor(p) then open[R().key(p.x, p.y)] = true end
    end
    return reqscript('ai-seats').audit(tables, chairs, function(x, y) return open[R().key(x, y)] end).seats
end

meals = {beat = FAST}
function meals.anchor()
    for _, z in ipairs(R().zones('ZONE_DINING_HALL')) do
        local mask = R().fingerprint(z)
        local pairs = mask and z.assigned_unit_id == -1 and seats(z) or 0
        if pairs > 0 then
            return {zone = z.id, mask = mask, pairs = pairs, active = {}, seen = {}, finished = {}, witness = {zone = z.id}}
        end
    end
    return nil, 'no public dining hall with a native built table-and-seat pair'
end

function meals.read(a)
    local z = R().fixed(a)
    if not z then return nil, 'the selected dining hall changed its native floor mask' end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local j, match = u.job.current_job, a.active[u.id]
        if match and R().contains(z, u.pos) then
            for _, eaten in ipairs(u.status.eat_history.food) do
                local t = eaten.year * 403200 + eaten.year_time
                if t > match.since and eaten.item_type == df.item_type.FOOD and not a.finished[match.job] then
                    a.finished[match.job], a.pairs = true, seats(z)
                end
            end
        end
        if match and (not j or match.job ~= j.id) then a.active[u.id] = nil end
        if j and j.job_type == df.job_type.Eat and R().contains(z, u.pos) and not a.seen[j.id] then
            a.seen[j.id], a.active[u.id] = true, {job = j.id, since = R().now()}
        end
    end
    return {zone = a.zone, eat_jobs = R().count(a.seen), meals = R().count(a.finished), built_pairs = a.pairs}
end

local function ballroom(z)
    if not R().box(z) then return nil end
    local open = {}
    for _, p in ipairs(R().mask(z)) do if R().floor(p) and not R().thing(p) then open[R().key(p.x, p.y)] = true end end
    for x = z.x1, z.x2 - 4 do for y = z.y1, z.y2 - 4 do
        local clear = true
        for dx = 0, 4 do for dy = 0, 4 do if not open[R().key(x+dx, y+dy)] then clear = false end end end
        if clear then return {x = x, y = y, z = z.z} end
    end end
end

local function venue(kind, floor)
    local site = dfhack.world.getCurrentSite()
    for _, loc in ipairs(site and site.buildings or {}) do
        if df.abstract_building_type[loc:getType()] == kind and not loc.flags.DOES_NOT_EXIST then
            for _, zid in ipairs(loc:getContents().building_ids) do
                local z = df.building.find(zid)
                local mask = R().fingerprint(z)
                local patch = mask and floor and ballroom(z)
                if mask and (not floor or patch) then
                    return {zone = zid, mask = mask, loc = loc.id, patch = patch, seen = {}, people = {},
                            witness = {venue = loc.id, zone = zid}}
                end
            end
        end
    end
end

local function events(fn)
    for _, a in ipairs(df.global.world.activities.all) do
        for _, ev in ipairs(a.events) do
            if not ev.flags.dismissed then fn(ev, df.activity_event_type[ev:getType()]) end
        end
    end
end

local function mark(a, ev, u)
    a.seen[ev.activity_id .. ':' .. ev.event_id] = true
    a.people[u.id] = true
end

dance = {}
function dance.anchor()
    return venue('INN_TAVERN', true), 'no completed tavern has a clear native five-by-five floor'
end

function dance.read(a)
    local z = R().fixed(a)
    if not z then return nil, 'the selected tavern changed its native floor mask' end
    local p, clear = a.patch, 0
    for dx = 0, 4 do for dy = 0, 4 do
        local q = R().pos(p.x+dx, p.y+dy, p.z)
        if R().floor(q) and not R().thing(q) then clear = clear + 1 end
    end end
    if clear == 25 then
        events(function(ev, kind)
            if kind == 'Performance' and ev.type == df.performance_event_type.DANCE and ev.bld_id == z.id then
                for _, role in ipairs(ev.participant_actions) do
                    local u = role.type == df.performance_participant_type.DANCER and df.unit.find(role.unit_id)
                    if u and u.pos.x >= p.x and u.pos.x <= p.x+4 and u.pos.y >= p.y and u.pos.y <= p.y+4
                            and R().contains(z, u.pos) then mark(a, ev, u) end
                end
            end
        end)
    end
    return {venue = a.loc, dance_floor = clear, dances = R().count(a.seen), dancers = R().count(a.people)}
end

guild = {}
function guild.anchor() return venue('GUILDHALL', false), 'no native guild hall zone with a readable floor mask' end

function guild.read(a)
    local z = R().fixed(a)
    if not z then return nil, 'the selected guild hall changed its native floor mask' end
    local value
    for _, loc in ipairs(dfhack.world.getCurrentSite().buildings) do
        if loc.id == a.loc then value = loc:getContents().location_value; break end
    end
    if not value then return nil, 'the selected native guild location value could not be read' end
    events(function(ev, kind)
        if (kind == 'TeachTopic' or kind == 'SkillDemonstration') and ev.building_id == z.id then
            for _, id in ipairs(ev.participants.units) do
                local u = df.unit.find(id)
                if u and R().contains(z, u.pos) then mark(a, ev, u) end
            end
        end
    end)
    return {venue = a.loc, guild_value = value, demonstrations = R().count(a.seen), participants = R().count(a.people)}
end

rooms = {}
function rooms.anchor()
    for _, z in ipairs(R().zones('ZONE_BEDROOM')) do
        local mask = R().fingerprint(z)
        local p = mask and df.unit.find(z.assigned_unit_id)
        if p and not dfhack.units.isDead(p) then
            return {zone = z.id, mask = mask, unit = p.id, witness = {zone = z.id, unit = p.id}}
        end
    end
    return nil, 'no native bedroom has a live assignee and readable mask'
end

function rooms.read(a, seen)
    local z, u = R().fixed(a), df.unit.find(a.unit)
    if not z or not u or z.assigned_unit_id ~= a.unit then return nil, 'the selected room lost its mask or assigned resident' end
    local things, N = furniture(z), reqscript('ai-noble-demands')
    local value = N.zone_worth(z, N.engravings_on({[z.z] = true}))
    local fits = (things.Bed or 0) > 0 and ((things.Cabinet or 0) + (things.Box or 0) + 1) or 0
    return {zone = z.id, room_value = value, fittings = fits,
            visits = math.max(seen.visits or 0, R().contains(z, u.pos) and 1 or 0)}
end

cells = {}
function cells.anchor()
    for _, z in ipairs(R().zones('ZONE_DUNGEON')) do
        local mask, n = R().fingerprint(z)
        if n == 9 and z.x2-z.x1 == 2 and z.y2-z.y1 == 2 then
            for _, p in ipairs(R().mask(z)) do
                local b = R().thing(p)
                if R().built(b) and b:getType() == df.building_type.Chain and b.assigned then
                    return {zone = z.id, mask = mask, chain = b.id, unit = b.assigned.id,
                            witness = {zone = z.id, restraint = b.id, unit = b.assigned.id}}
                end
            end
        end
    end
    return nil, 'no three-by-three native cell has an assigned built restraint'
end

function cells.read(a, _, T)
    local z, chain = R().fixed(a), df.building.find(a.chain)
    if not z or not R().built(chain) or not chain.assigned or chain.assigned.id ~= a.unit then
        return nil, 'the selected cell lost its mask or assigned restraint'
    end
    local group, approach = T.interior_group(), 0
    if not group or group == 0 then return nil, 'the live care route is unreadable' end
    for _, d in ipairs({{0,1}, {0,-1}, {1,0}, {-1,0}}) do
        local q = R().pos(chain.centerx + d[1], chain.centery + d[2], chain.z)
        if R().contains(z, q) and R().floor(q) and not R().thing(q) and T.group(q) == group then approach = approach + 1 end
    end
    local b = furniture(z)
    local occupied = chain.chained and chain.chained.id == a.unit and R().contains(z, chain.chained.pos)
    return {cell_tiles = 9, occupied = occupied and 1 or 0, fittings = (b.Bed or 0) + (b.Chair or 0) + (b.Table or 0),
            care_approach = approach, chain = a.chain, unit = a.unit}
end
