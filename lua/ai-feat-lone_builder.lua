--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-lone_builder (0.113, brain/features/f_lone_builder.py): one dwarf called to a building nobody comes to build.
--
-- Fort B's shore well stood 97 days with its parts there and no builder (25 Dec 2026). Players say of such jobs in big
-- forts (DF bug 12966): a small burrow round the site, one dwarf in it, and it gets done. So: a burrow of the site and the
-- places its parts lie on, one free dwarf in it alone, for two days at the longest. A burrow has no walls: whoever is let
-- out of it walks where he likes.
--
-- He is let out, looked at every 50 ticks, when: it is built, or another has taken the job; the time is up; the alarm is on
-- or can't be read; a danger is in sight; a gate is shut or shutting; the full moon's curfew; he is thirsty, hungry, tired,
-- hurt, in a mood or drafted; the AI is halted; the game is loaded. He never waits outside for a gate: with one shut nobody is called.
--
--   action lone_builder {id = building, dry_run}    call one;  {stop = true}  let him out
--   section lone_builder {now = {building, kind, unit, name, ticks}, last = {building, kind, why, built, ticks, tick}, calls, built}

local U = reqscript('ai-util')

KEY = 'ai-overseer/lone-builder'
BURROW = 'AI lone builder'
LOOK = 50
LIMIT = 2 * 1200                                      -- the longest call
FRESH = {thirst = 20000, hunger = 35000, sleep = 35000}      -- whoever is called has two days in him (DF's own marks: 25000, 50000, 57600)
WORN = {thirst = 28000, hunger = 50000, sleep = 57600}
PARTS_MAX = 12

S = S or {gen = 0}

local function no(why) return {ok = false, rejected = true, error = why} end

GAME = GAME or {}
GAME.tick = function() return U.abs_tick() end
GAME.halted = function() return reqscript('ai-status').is_halted() end
GAME.alarm = function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end
GAME.dangers = function()
    local list, unread = reqscript('ai-gates').visible_dangers()
    local n = 0
    for _, r in ipairs(list) do if not r.sealed then n = n + 1 end end      -- (a beast behind the caverns' seal is no danger up here)
    return n, unread or 0
end
-- a gate the AI has shut or is shutting, or no way in without a shut piece; nil: the ways in are not known
GAME.shut = function()
    local G = reqscript('ai-gates')
    if not G.GATES.scanned then return nil end
    if next(G.GATES.closed or {}) ~= nil then return true end
    for _, e in ipairs(G.GATES.entrances or {}) do
        local open = e.kind == 'surface'
        for _, g in ipairs(open and e.equipment or {}) do
            local b = df.building.find(g.id)
            if b and G.piece_shut(g, b) ~= false then open = false end
        end
        if open then return false end
    end
    return true
end
GAME.moon = function() return U.site_get('ai-overseer/arrivals', {}).cur ~= nil end
GAME.near = function() return U.site_get(reqscript('ai-near-gates').STATE_KEY, {}), U.site_get('ai-overseer/arrivals', {}) end
GAME.leave_near = function(u) return reqscript('ai-near-gates').forget({u}) end
GAME.back_near = function(u) return reqscript('ai-near-gates').take_back(u) end
GAME.building = function(id) return df.building.find(id) end
GAME.unit = function(id) return df.unit.find(id) end
GAME.units = function() return U.citizens(false, true) end
GAME.group = function(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0 end
GAME.item_pos = function(it) return dfhack.items.getPosition(it) end
GAME.held = function(it) return dfhack.items.getHolderUnit(it) ~= nil end
GAME.worker = function(j) return dfhack.job.getWorker(j) end
GAME.labour = function(j) return reqscript('ai-labor').job_labor(j) end
GAME.burrow = function(make)
    local A = reqscript('ai-society')
    return A.find_burrow(BURROW) or make and A.new_burrow(BURROW) or nil
end
GAME.clear = function(b) return dfhack.burrows.clearTiles(b) end
GAME.tile = function(b, x, y, z) return dfhack.burrows.setAssignedTile(b, xyz2pos(x, y, z), true) end
GAME.join = function(b, u, on) return dfhack.burrows.setAssignedUnit(b, u, on) end
GAME.near_burrow = function()
    return reqscript('ai-society').find_burrow(reqscript('ai-near-gates').BURROW_NAME)
end
GAME.later = function(fn) return dfhack.timeout(LOOK, 'ticks', fn) end
GAME.alive = function(t) return dfhack.timeout_active(t) ~= nil end
GAME.stop = function(t) return dfhack.timeout_active(t, nil) end

local function state()
    local d = U.site_get(KEY, {})
    return type(d) == 'table' and d or {}
end

local function job_of(b)
    for _, j in ipairs(b.jobs) do if df.job_type[j.job_type] == 'ConstructBuilding' then return j end end
end

-- why nobody may be out alone now, or nil (all that can't be read: a danger)
function peril()
    local ok, v = pcall(GAME.halted)
    if not ok or v ~= false then return 'the AI is halted' end
    ok, v = pcall(GAME.alarm)
    if not ok or v ~= false then return 'the alarm is on' end
    local n, unread
    ok, n, unread = pcall(GAME.dangers)
    if not ok or n ~= 0 or unread ~= 0 then return 'a danger is in sight' end
    ok, v = pcall(GAME.shut)
    if not ok or v ~= false then return 'a gate is shut, or the ways in are not known' end
    ok, v = pcall(GAME.moon)
    if not ok or v ~= false then return 'the full moon keeps all near the gates' end
    -- the near-gates burrow without the work leash: something stalks the dwarves outside
    local d, a
    ok, d, a = pcall(GAME.near)
    if not ok or type(d) ~= 'table' then return 'the near-gates burrow could not be read' end
    if d.on == true then
        local l = type(a) == 'table' and type(a.leash) == 'table' and a.leash or {}
        if l.on ~= true or l.birds or l.soldiers or l.radius ~= d.radius then return 'a danger keeps all near the gates' end
    end
    return nil
end

local function timers(u, marks)
    return u.counters2.thirst_timer < marks.thirst and u.counters2.hunger_timer < marks.hunger
        and u.counters2.sleepiness_timer < marks.sleep
end

-- sound, no soldier and nobody's patient
local function sound(u)
    local ok, yes = pcall(function()
        return not dfhack.units.isDead(u) and dfhack.units.isSane(u) and dfhack.units.isAdult(u) and u.mood == -1
            and u.military.squad_id == -1 and not u.flags1.caged and not u.flags1.chained and u.counters.unconscious == 0
            and not (u.health and u.health.flags.needs_healthcare) and not reqscript('ai-threats').were_cursed(u)
    end)
    return ok and yes == true
end

-- free to be called: idle, no office, no post, no crew, in no burrow but the near-gates one
local function free(u, near, lab)
    if not sound(u) then return false end
    local ok, yes = pcall(function()
        if u.job.current_job or #u.social_activities > 0 or u.flags4.only_do_assigned_jobs or #u.occupations > 0
                or not timers(u, FRESH) then return false end
        for _, id in ipairs(u.burrows) do if not near or id ~= near.id then return false end end
        local posts = dfhack.units.getNoblePositions(u)
        if posts and #posts > 0 then return false end
        return not lab or u.status.labors[lab] == true
    end)
    return ok and yes == true
end

-- the site and where its parts lie: {{x1, y1, x2, y2, z}}, and the walk groups that must be one; nil and why not
function places(b, j)
    local boxes, groups = {{b.x1 - 1, b.y1 - 1, b.x2 + 1, b.y2 + 1, b.z}}, {}
    for x = b.x1 - 1, b.x2 + 1 do
        for y = b.y1 - 1, b.y2 + 1 do
            local g = GAME.group(x, y, b.z)
            if g ~= 0 then groups[g] = true end
        end
    end
    local parts = {}
    for _, r in ipairs(j.items) do
        local x, y, z = GAME.item_pos(r.item)
        if not x then return nil, 'the place of one of its parts could not be read' end
        if GAME.held(r.item) then return nil, 'somebody carries one of its parts' end
        table.insert(boxes, {x - 1, y - 1, x + 1, y + 1, z})
        -- (on the site itself DF may give the tile no walk group: a well's hole. It is there already: whoever reaches the site has it)
        local g = GAME.group(x, y, z)
        local there = g == 0 and z == b.z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2
        table.insert(parts, there and 'there' or g)
    end
    if #parts == 0 then return nil, 'its parts are not chosen yet' end
    if #parts > PARTS_MAX then return nil, 'it takes too many parts for one dwarf' end
    return boxes, groups, parts
end

local function pick(b, groups, parts, lab)
    local near, all_, best, far = GAME.near_burrow(), GAME.units(), nil, nil
    local mothers = {}                                -- (of a babe in arms)
    for _, o in ipairs(all_) do
        pcall(function() if dfhack.units.isBaby(o) then mothers[o.relationship_ids.Mother] = true end end)
    end
    for _, u in ipairs(all_) do
        if not mothers[u.id] and free(u, near, lab) then
            local g = GAME.group(u.pos.x, u.pos.y, u.pos.z)
            local all = g ~= 0 and groups[g] == true
            for _, p in ipairs(parts) do all = all and (p == 'there' or p == g) end
            local d = math.max(math.abs(u.pos.x - b.centerx), math.abs(u.pos.y - b.centery)) + 2 * math.abs(u.pos.z - b.z)
            if all and (not far or d < far) then best, far = u, d end
        end
    end
    return best
end

local function held(b)
    local l = {}
    for _, id in ipairs(b.units) do if GAME.unit(id) then table.insert(l, id) end end
    return l
end

-- -> true once nobody is in it any more. Till then its tiles and the call stay on record, and the watch asks again (`over`):
-- a burrow without tiles would hold him with nothing to do and nobody looking
local function let_out(d, why, built)
    local now, n = GAME.tick(), d.now
    local b = GAME.burrow()
    if b then
        for _, id in ipairs(held(b)) do pcall(GAME.join, b, GAME.unit(id), false) end
        if #held(b) > 0 then
            if n then
                n.over = {why = why, built = built or nil}
                U.site_put(KEY, d)
            end
            return false
        end
        pcall(GAME.clear, b)
    end
    if n then
        local u = n.near and GAME.unit(n.unit)
        if u then pcall(GAME.back_near, u) end        -- (whatever held him near the gates holds him again at once)
        d.last = {building = n.building, kind = n.kind, unit = n.unit, why = why, built = built or nil,
                  ticks = math.max(0, now - (tonumber(n.since) or now)), tick = now}
        if built then d.built = (d.built or 0) + 1 end
    end
    d.now = nil
    U.site_put(KEY, d)
    return true
end

-- why the call ends now, and whether it was built; nil: it goes on
function over(n)
    local b = GAME.building(n.building)
    if not b then return 'the building is gone' end
    if b:getBuildStage() >= b:getMaxBuildStage() then return 'built', true end
    local why = peril()
    if why then return why end
    local u = GAME.unit(n.unit)
    if not u or not sound(u) then return 'he is dead, hurt, drafted or in a mood' end
    if not timers(u, WORN) then return 'he is thirsty, hungry or tired' end
    local since = GAME.tick() - (tonumber(n.since) or 0)
    if since < 0 or since >= LIMIT then return 'two days are up' end
    local j = job_of(b)
    if not j or j.flags.suspend then return 'its job is gone or held up' end
    local w = GAME.worker(j)
    if w and w.id ~= u.id then return 'another dwarf has taken it' end
    return nil
end

local function look(gen)
    if S.gen ~= gen then return end
    S.timer = nil
    local d = state()
    if not d.now then return end
    local o = type(d.now.over) == 'table' and d.now.over or nil
    local ok, why, built = true, o and o.why, o and o.built
    if not o then ok, why, built = (dfhack.ai_watched or pcall)(function() return over(d.now) end, 'lone_builder') end
    if (not ok or why) and let_out(d, ok and why or 'it could not be read: ' .. tostring(why):sub(1, 120), ok and built) then return end
    S.timer = GAME.later(function() look(gen) end)
end

local function start()
    if S.timer then pcall(GAME.stop, S.timer) end
    S.gen = S.gen + 1
    local gen = S.gen
    S.timer = GAME.later(function() look(gen) end)
    return S.timer ~= nil
end

-- a call whose watch died (a script reloaded): watched again; one left in the save by a load: ended
function ensure()
    if state().now and not (S.timer and GAME.alive(S.timer)) then start() end
end

function loaded()
    S.gen, S.timer = S.gen + 1, nil
    local d = state()
    if d.now and not let_out(d, 'the game was loaded') then start() end
end

function act(a)
    local d = state()
    if a.stop then
        if not d.now then return no('nobody is called to a building') end
        if not a.dry_run and not let_out(d, 'called off') then return {ok = false, error = 'he could not be let out yet: asked again every 50 ticks'} end
        return {ok = true, stopped = true, dry_run = a.dry_run or nil}
    end
    if d.now then return no('one is called already') end
    local why = peril()
    if why then return no(why) end
    local id = math.tointeger(tonumber(a.id))
    local b = id and GAME.building(id)
    if not b then return no('lone_builder: no such building') end
    local function not_it(w) local r = no(w) r.building = id return r end       -- (this one can't be done now, another may)
    if b:getBuildStage() >= b:getMaxBuildStage() then return not_it('it is built') end
    local j = job_of(b)
    if not j then return not_it('it has no building job') end
    if j.flags.suspend then return not_it('its job is held up') end
    if GAME.worker(j) then return not_it('a dwarf is on it') end
    local boxes, groups, parts = places(b, j)
    if not boxes then return not_it(groups) end
    local okl, lab = pcall(GAME.labour, j)
    local u = pick(b, groups, parts, okl and type(lab) == 'number' and lab >= 0 and lab or nil)
    if not u then return not_it('no free dwarf who could walk to it and to its parts') end
    if a.dry_run then return {ok = true, dry_run = true, unit = u.id} end
    local bw = GAME.burrow(true)
    if not bw then return {ok = false, error = 'the burrow could not be made'} end
    -- on record and watched first: a fault after this leaves nobody in it
    d.now = {building = id, kind = tostring(df.building_type[b:getType()]), unit = u.id, since = GAME.tick()}
    pcall(function()
        local near = GAME.near_burrow()
        for _, i in ipairs(near and u.burrows or {}) do if i == near.id then d.now.near = true end end
    end)
    d.calls = (d.calls or 0) + 1
    if U.site_put(KEY, d) ~= true then return {ok = false, error = 'could not save it with the fort'} end
    local ok, err = pcall(function()
        GAME.clear(bw)
        for _, r in ipairs(boxes) do
            for x = r[1], r[3] do
                for y = r[2], r[4] do
                    local okt, v = pcall(GAME.tile, bw, x, y, r[5])
                    -- (the rim may be rock or the map's edge; the site and the parts' own tiles may not be missing)
                    if (not okt or v == false) and x > r[1] and x < r[3] and y > r[2] and y < r[4] then error('its tiles') end
                end
            end
        end
        if not start() then error('no timer') end
        GAME.leave_near(u)
        GAME.join(bw, u, true)
        if #held(bw) == 0 then error('he was not taken in') end
    end)
    if not ok then
        let_out(d, 'it could not be set up')
        return {ok = false, error = 'it could not be set up: ' .. tostring(err):sub(1, 160)}
    end
    return {ok = true, unit = u.id, name = U.name_of_raw(u, dfhack.df2utf), parts = #parts}
end

function section()
    local d = state()
    local out = {calls = d.calls or 0, built = d.built or 0, last = d.last}
    if d.now then
        local u = GAME.unit(d.now.unit)
        out.now = {building = d.now.building, kind = d.now.kind, unit = d.now.unit, ticks = GAME.tick() - d.now.since,
                   name = u and U.name_of_raw(u, dfhack.df2utf) or nil}
    end
    return out
end

FEATURE = {
    name = 'lone_builder',
    actions = {lone_builder = act},
    dry_ok = {'lone_builder'},
    halted_ok = {},
    sections = {lone_builder = section},
    ensure = ensure,
    on_load = loaded,
    on_unload = function() S.gen, S.timer = S.gen + 1, nil end,
}
