--@module = true
-- ai-build-hours (0.115, asked by ai-feat-finished every 300 frames; brain/planner_guard_first.py): where the days of a
-- building go, and what guards the fort asked for in the game itself.
--
-- Games 2 and 4 (fort B, 25 Dec 2026), the pieces with their parts there in seven saved reports: asked first 1 to 3.4 days before,
-- 12 of 12 had a builder; not asked, 3 of 19, up to 24 days old. So few come until it is asked, and the asking waits for the
-- brain's next look at the unfinished (up to 2.3 days apart). How long the builder then takes, and at what, no log could tell: only
-- that it stood 2 to 12 days after the asking, looked for on days 1, 2, 3 and each third one after.
-- Game 6 (0.114, guards asked for apart): of 25 askings 13 stood on the first day, 22 within three, the last on the ninth; but B's
-- were still asked for up to two days after the report first showed them ready.
--
--   look(o)    o.on: the hours kept; o.at_once: a guarding piece with its parts there and nobody at it at two looks READY ticks
--              apart is done first now (ai-feat-donow `guard`), ASKS times at most; never under the alarm. The flag calls nobody from
--              a meal, a drink or his bed: it says which job the next free dwarf takes
--   (0.115) parts     o.parts: while a guarding piece waits for a mechanism, a hatch cover, a trap's ball or a thrower's part, the
--              jobs that make it are done first from the moment they stand at a bench. DF gives such an order one job a bench, and each
--              was a new one that nobody knew was wanted: B's one mechanic's bench made 8 for the traps of game 6 in 26 days, with 24
--              hands that could and stone for 21; in the night's fort A such a job stood 5 to 26 days (24 times), and six orders were
--              given up. Over once none has lacked a part for HOLD ticks. Never in the fort's first YOUNG days
--   report()   {now = {rows}, done = {rows}}: the pieces followed, and the last to stand
--      a row   {id, kind, x, y, z, days, hours = {what = game hours}, takes, left, went = {job = times}, far, asks, tick}
--      hours   parts     a part is short                    alarm   nobody, and the civilians are kept in
--              held      its job is suspended or gone       kept    nobody, and the near-gates burrow keeps them from it
--              nobody    all there, nobody at it, not asked asked   likewise, but asked first
--              fetching  its builder is bringing the parts  going   the parts lie there, he does not stand by yet
--              building  he stands by it
--              a row of kind 'parts' tells such a time as a whole: bench_none (no job at any bench), bench_nobody, bench_worked
--      takes, left   builders who took it, and who let it go unbuilt; went: what those did next; far: tiles from a taker by his
--                    farthest part to the site

local U = reqscript('ai-util')

KEY = 'ai-overseer/build-hours'
DAY, HOUR = 1200, 50
YOUNG = 60
HOLD = 600                    -- none lacked a part so long: that time is over
-- (0.116) ready and nobody at it so long: asked for (600 till then: with looks every 300 ticks or so, three quarters of a day of
-- nothing but waiting; so few come unasked, 3 of 19, that it saved no asking). Two looks still, never the first
READY = 150
ASKS = 4
FOLLOW, WALLS, DONE = 40, 10, 12
SAVE = 1200                   -- the record goes into the save so often, and whenever a piece stands or is asked for
KINDS = {Bridge = true, Floodgate = true, Hatch = true, Lever = true, SiegeEngine = true, WeaponTrap = true, CageTrap = true,
         StoneFallTrap = true}

-- buildingplan's word for a part -> the job that makes it (brain/planner_guard_first.py part_kinds)
MAKES = {['^mechanism'] = 'ConstructMechanisms', ['^hatch'] = 'ConstructHatchCover', ['^trapcomp'] = 'MakeTrapComponent',
         ['^bolt thrower part'] = 'ConstructBoltThrowerParts'}

PART_JOB = {}
for _, t in pairs(MAKES) do PART_JOB[t] = true end

local function F() return reqscript('ai-feat-built') end
local function D() return reqscript('ai-feat-donow') end

GAME = GAME or {}
GAME.tick = function() return U.abs_tick() end
GAME.halted = function() return reqscript('ai-status').is_halted() == true end
GAME.alarm = function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end
GAME.age = function() return df.global.plotinfo.fortress_age * 10 // DAY end      -- days (the game counts it in tens of ticks)
-- every building job of the fort: {{b = building, j = job}}, and the jobs that make parts: {job type = {jobs}}
GAME.jobs = function()
    local out, made, link = {}, {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and j.job_type == df.job_type.ConstructBuilding then
            local b = dfhack.job.getHolder(j)
            if b then table.insert(out, {b = b, j = j}) end
        elseif j then
            local t = df.job_type[j.job_type]
            if PART_JOB[t] then made[t] = made[t] or {} table.insert(made[t], j) end
        end
        link = link.next
    end
    return out, made
end
GAME.wants = function(b) return F().wants_of(b, require('plugins.buildingplan')) end
GAME.kind = function(b) return F().kind_of(b) == 'Trap' and F().trap_of(b) or F().kind_of(b) end
-- a door is the furniture of a hundred rooms: only one the gates' record has and no level's drawing
GAME.gate_door = function(b) return F().own(b) and not F().level_piece(b) end
GAME.planned = function(b) return require('plugins.buildingplan').isPlannedBuilding(b) == true end
GAME.cut_off = function(b) return F().out_of_reach(b) end
GAME.worker = function(j) return dfhack.job.getWorker(j) end
GAME.unit = function(id) return df.unit.find(id) end
GAME.item_pos = function(it) return dfhack.items.getPosition(it) end
GAME.hold = function() return F().hold() end
GAME.kept = function(b, j, burrow) return F().kept_from(b, j, burrow) end
GAME.building = function(id) return df.building.find(id) end
GAME.wall_stands = function(r) return dfhack.constructions.findAtTile(xyz2pos(r.x, r.y, r.z)) ~= nil end
GAME.doing = function(u) return u.job.current_job and df.job_type[u.job.current_job.job_type] or 'none' end

S = S or nil                  -- the record, as last read or changed
SAVED = SAVED or 0

local function state()
    if S then return S end
    S = U.site_get(KEY, {})
    S = type(S) == 'table' and S or {}
    S.seen = type(S.seen) == 'table' and S.seen or {}
    S.done = type(S.done) == 'table' and S.done or {}
    return S
end

function forget() S, SAVED = nil, 0 end

local function by_site(b, x, y, z)
    return x ~= nil and z == b.z and x >= b.x1 - 1 and x <= b.x2 + 1 and y >= b.y1 - 1 and y <= b.y2 + 1
end

local function apart(ax, ay, az, bx, by, bz) return math.max(math.abs(ax - bx), math.abs(ay - by)) + math.abs(az - bz) end

-- what the piece waits for now; w: its builder. c: {alarm, burrow, held = {job id = true}}
function phase(b, j, w, c)
    if GAME.planned(b) then return 'parts' end
    if w then
        for _, r in ipairs(j.items) do
            if not by_site(b, GAME.item_pos(r.item)) then return 'fetching' end
        end
        return by_site(b, w.pos.x, w.pos.y, w.pos.z) and 'building' or 'going'
    end
    if j.flags.suspend then return 'held' end
    if c.alarm then return 'alarm' end
    if c.burrow and GAME.kept(b, j, c.burrow) then return 'kept' end
    return c.held[tostring(j.id)] and 'asked' or 'nobody'
end

local function way(b, j, w)
    local far = 0
    for _, r in ipairs(j.items) do
        local x, y, z = GAME.item_pos(r.item)
        if x then far = math.max(far, apart(w.pos.x, w.pos.y, w.pos.z, x, y, z) + apart(x, y, z, b.centerx, b.centery, b.z)) end
    end
    return far
end

-- who is at it: one who let it go is asked what he does instead
local function hands(r, b, j, w)
    if r.by == (w and w.id) then return end
    if r.by then
        r.left = (r.left or 0) + 1
        local ok, what = pcall(function() local u = GAME.unit(r.by) return u and GAME.doing(u) or 'gone' end)
        r.went = r.went or {}
        what = ok and what or 'unread'
        r.went[what] = (r.went[what] or 0) + 1
    end
    r.by = w and w.id or nil
    if w then
        r.takes = (r.takes or 0) + 1
        local ok, far = pcall(way, b, j, w)
        r.far = ok and math.max(r.far or 0, far) or r.far
    end
end

local function stands(r)
    local b = GAME.building(r.id)
    if b then return b:getBuildStage() >= b:getMaxBuildStage(), b end
    if r.kind == 'Construction' then return GAME.wall_stands(r) == true end
    return false
end

-- the parts this piece still wants, by the job that makes them
function lacks(b, lack)
    for _, w in ipairs(GAME.wants(b)) do
        for word, t in pairs(MAKES) do
            if w.left > 0 and w.thing:find(word) then lack[t] = (lack[t] or 0) + w.left end
        end
    end
end

-- The jobs that make what the guarding pieces lack, before other work; the time they lacked it, kept as one row. True: it is over
function parts(d, lack, made, now, past)
    local n, best, jobs = d.need, 'bench_none', {}
    if next(lack) and not n then
        if GAME.age() < YOUNG then return end
        n = {id = 0, kind = 'parts', x = 0, y = 0, z = 0, t = now, h = {}}
        d.need = n
    end
    if not n then return end
    for t, k in pairs(lack) do
        table.sort(made[t] or {}, function(p, q) return p.id < q.id end)
        local n_first = 0                      -- (0.115: a held-up job takes no place of the next one's)
        for _, j in ipairs(made[t] or {}) do
            local w = GAME.worker(j)
            if n_first < k and not j.flags.suspend then n_first = n_first + 1; table.insert(jobs, j) end
            best = (w or best == 'bench_worked') and 'bench_worked' or 'bench_nobody'
        end
    end
    -- (none short for one look: a trap taken off and placed again; the marks stay till it is sure)
    if next(lack) then n.none = nil else n.none = n.none or now end
    local over = n.none and now - n.none >= HOLD
    if not n.none then n.h[best] = (n.h[best] or 0) + (n.t < now and past or 0) end
    if (over or not n.none) and not GAME.halted() and D().is_on() then D().want('parts', jobs, {whole = true}) end
    if not over then return end
    n.tick, n.none, d.need = n.none, nil, nil
    table.insert(d.done, n)
    while #d.done > DONE do table.remove(d.done, 1) end
    return true
end

function look(o)
    if not o.on then
        if S or next(U.site_get(KEY, {})) then S = nil; U.site_put(KEY, {}) end
        return
    end
    local d, now = state(), GAME.tick()
    local past = d.at and now - d.at or 0
    if past < 0 then d.seen, past = {}, 0 end                       -- (an older save)
    if d.at == now then return end                                  -- (paused)
    if past > DAY then past = 0 end                                 -- (nobody looked: those hours are not known)
    d.at = now
    local c = {alarm = GAME.alarm() == true, held = D().held(), burrow = select(2, pcall(GAME.hold))}
    if type(c.burrow) == 'string' then c.burrow = nil end           -- (its reading failed: an error's text)
    local there, n, walls, ask, changed = {}, 0, 0, {}, false
    for _ in pairs(d.seen) do n = n + 1 end
    local lack, jobs, made = {}, GAME.jobs()
    for _, e in ipairs(jobs) do
        local ok, err = pcall(function()
            local b, j = e.b, e.j
            local k = tostring(b.id)
            local r = d.seen[k]
            if not r then
                local kind = GAME.kind(b)
                local guard = KINDS[kind] or kind == 'Door' and GAME.gate_door(b) or false
                if kind == 'Construction' then walls = walls + 1 end
                if n >= FOLLOW or not (guard or kind == 'Well' or kind == 'Construction' and walls <= WALLS) then return end
                r = {id = b.id, kind = kind, guard = guard or nil, x = b.centerx, y = b.centery, z = b.z, t = now, h = {}}
                d.seen[k], n = r, n + 1
            elseif r.kind == 'Construction' then walls = walls + 1 end
            there[k] = true
            local w = GAME.worker(j)
            hands(r, b, j, w)
            local p = phase(b, j, w, c)
            r.h[p] = (r.h[p] or 0) + (r.t < now and past or 0)
            if p == 'parts' and r.guard and o.parts then lacks(b, lack) end
            if p ~= 'nobody' then r.free = nil
            else
                r.free = r.free or now
                if o.at_once and r.guard and now - r.free >= READY and (r.asks or 0) < ASKS then
                    if GAME.cut_off(b) then r.free = now else table.insert(ask, {r = r, j = j}) end
                end
            end
        end)
        if not ok then d.err = tostring(err):sub(1, 120) end
    end
    for k, r in pairs(d.seen) do
        if not there[k] then
            local ok, yes, b = pcall(stands, r)
            if ok and not yes and b then r.h.held, r.by = (r.h.held or 0) + past, nil              -- (no job at all)
            else
                d.seen[k], changed = nil, true
                if ok and yes then
                    r.tick, r.free, r.by = now, nil, nil
                    table.insert(d.done, r)
                    while #d.done > DONE do table.remove(d.done, 1) end
                end
            end
        end
    end
    if o.parts or d.need then changed = parts(d, o.parts and lack or {}, made or {}, now, past) or changed end
    if #ask > 0 and not GAME.halted() and D().is_on() then
        table.sort(ask, function(p, q) return p.r.free < q.r.free or p.r.free == q.r.free and p.r.id < q.r.id end)
        local jobs = {}
        for i, a in ipairs(ask) do
            if i > DONE then break end
            jobs[i], a.r.asks, a.r.free, changed = a.j, (a.r.asks or 0) + 1, nil, true
        end
        D().want('guard', jobs)
    end
    if changed or now - SAVED >= SAVE or now < SAVED then
        SAVED = now
        U.site_put(KEY, d)
    end
end

local function row(r, now)
    local h = {}
    for p, t in pairs(r.h) do if t >= HOUR then h[p] = t // HOUR end end
    return {id = r.id, kind = r.kind, x = r.x, y = r.y, z = r.z, days = ((r.tick or now) - r.t) // DAY, hours = next(h) and h or nil,
            takes = r.takes, left = r.left, went = r.went, far = r.far, asks = r.asks, tick = r.tick}
end

function report()
    local d, now, out = state(), GAME.tick(), {now = {}, done = {}}
    for _, r in pairs(d.seen) do table.insert(out.now, row(r, now)) end
    table.sort(out.now, function(p, q) return p.days > q.days or p.days == q.days and p.id < q.id end)
    while #out.now > DONE do table.remove(out.now) end
    for _, r in ipairs(d.done) do table.insert(out.done, row(r, now)) end
    out.error = d.err
    return out
end
