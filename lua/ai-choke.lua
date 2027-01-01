-- ai-choke (0.110 5.9): crossbows at the cavern way's choke. A gallery beside its tunnel, on the fort's side of
-- the raised drawbridge, with fortifications onto the tiles behind the bridge.
--
--   seen from above, i = tiles along the tunnel from the stair (i 0), one side of it
--   side 3        .  .  G  G  G  G        G: the gallery (the squad's place)
--   side 2        P  P  G  G  G  G        P: the passage off the stair's foot
--   side 1        P  #  F  F  F  F  #     F: rock smoothed and carved into a fortification
--   side 0   stair  B1  t  t  t  t  t ... door | cavern
--
-- With B1 up no creature gets from the tunnel to the gallery: a fortification is rock to it (it is no building to
-- break). Bolts go through it, and so do breath, webs and dust: the squad is let down only for a beast that has
-- none of them (GAME.breathes: any interaction of its caste, or one that can't be read, is one).
-- The squad goes down by the way's own hatch, opened for it alone, B1 staying up (as for the Drop's builders);
-- the hatch is let down again when nobody is on the stair or in the gallery. The Drop wants whole rock beside
-- the tunnel: a way has the one or the other.
--
-- Not known until a game shows it: whether the beast comes to those tiles at all, whether the squad shoots from
-- there, and what bolts do to it. Off by default (caverns_choke_on).
-- (0.118d) 27 Dec: it does come. With two shooters in the gallery a forgotten beast broke the way's door and stood in the tunnel
-- 1300 ticks after it was set down; it left with three wounds, some 300 ticks later. Whether bolts can kill it is still open.
--
--   plan_site(read, forbid, way)   pure: {x, y, z, dx, dy, side} or nil and why
--   todo(read, s, jobs)            pure: {stage, cells, wait}
--   step(a, dry) open(dry) shut(why, dry)   the actions; report() the section's part
--   holds()                        true while the hatch is open for the gallery and B1 is up (the way's watcher)
--@ module = true

SITE_KEY = 'ai-overseer/choke'
LONG, SHORT = 4, 3             -- fortifications, and gallery tiles in a row; in a tunnel of 8 (0.111: fort B's) one less
BEYOND = 3                     -- tunnel tiles left between the last of them and the door
NEAR = 25                      -- a danger this near the door: the squad goes down
DAY = 1200
REFUSED_RETRY = 28 * DAY
HOLD = 7 * DAY                 -- (0.118d) the squad stays this long after the beast was last that near, while it is still in the cavern
OPEN_MAX = 3 * DAY             -- not asked for again in this time: the hatch is let down
BEAT = 100
local HARD = {STONE = true, MINERAL = true, LAVA_STONE = true}
local NATURAL = {STONE = true, MINERAL = true, LAVA_STONE = true, SOIL = true}
local NB = {{-1, -1}, {0, -1}, {1, -1}, {-1, 0}, {1, 0}, {-1, 1}, {0, 1}, {1, 1}}

local function U() return reqscript('ai-util') end
local function B() return reqscript('ai-builder') end
local function CW() return reqscript('ai-cavern-way') end
local function key(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

-- == The site (pure) ==

function cell(s, i, a)          -- i along the tunnel, a to the gallery's side
    return {x = s.x + s.dx * i - s.dy * a * s.side, y = s.y + s.dy * i + s.dx * a * s.side, z = s.z}
end

function parts(s)
    local p, long = {passage = {cell(s, 0, 1), cell(s, 0, 2), cell(s, 1, 2)}, gallery = {}, slits = {}}, s.long or LONG
    for a = 2, 3 do for i = 2, 1 + long do table.insert(p.gallery, cell(s, i, a)) end end
    for i = 2, 1 + long do table.insert(p.slits, cell(s, i, 1)) end
    p.post = cell(s, 3, 2)
    return p
end

local function not_rock(t, kinds)
    if not t then return 'a tile that can\'t be read' end
    if t.shape ~= 'WALL' or not (kinds or NATURAL)[t.material] then return kinds and 'no hard rock to carve' or 'not solid natural rock' end
    if t.liquid or t.magma or t.aquifer or t.warm then return 'water, magma or warm stone' end
    if t.feature then return 'the cavern\'s own wall' end
    if t.outside then return 'open to the sky' end
    if t.designated or t.building then return 'a dig mark or a building' end
end

local function fault(read, forbid, s)
    local p, ours = parts(s), {}
    for _, l in ipairs({p.passage, p.gallery, p.slits}) do for _, c in ipairs(l) do ours[key(c.x, c.y, c.z)] = true end end
    for i = 0, 2 + (s.long or LONG) do local c = cell(s, i, 0); ours[key(c.x, c.y, c.z)] = true end        -- the way's own stair and tunnel
    for n, l in ipairs({p.passage, p.gallery, p.slits}) do
        for _, c in ipairs(l) do
            local why = not_rock(read(c.x, c.y, c.z), n == 3 and HARD or nil)
            for _, dz in ipairs({-1, 1}) do why = why or not_rock(read(c.x, c.y, c.z + dz)) end
            for _, b in ipairs(NB) do
                local x, y = c.x + b[1], c.y + b[2]
                if not ours[key(x, y, c.z)] then why = why or not_rock(read(x, y, c.z)) end
            end
            why = why or (forbid and forbid(c.x, c.y, c.z)) or nil
            if why then return ('%s at x%d y%d'):format(tostring(why), c.x, c.y) end
        end
    end
end

function plan_site(read, forbid, way)
    if type(way) ~= 'table' or type(way.top) ~= 'table' or type(way.tunnel) ~= 'table' or type(way.dir) ~= 'table'
            or not tonumber(way.bottom_z) then return nil, 'no cavern way' end
    local long = #way.tunnel >= 1 + LONG + BEYOND + 1 and LONG or SHORT
    if #way.tunnel < 1 + long + BEYOND + 1 then return nil, ('the way\'s tunnel is only %d tiles long'):format(#way.tunnel) end
    local why
    for _, side in ipairs({1, -1}) do
        local s = {x = way.top.x, y = way.top.y, z = way.bottom_z, dx = way.dir[1], dy = way.dir[2], side = side, long = long}
        local bad = fault(read, forbid, s)
        if not bad then return s end
        why = why or bad
    end
    return nil, why
end

-- What is next by what stands. jobs: {["x,y,z"] = true}, a job on the list there.
function todo(read, s, jobs)
    local p = parts(s)
    local function left(cells, done, busy)
        local out, wait = {}, false
        for _, c in ipairs(cells) do
            local t = read(c.x, c.y, c.z)
            if not t then return nil end
            if not done(t) then
                if busy(t) or jobs[key(c.x, c.y, c.z)] then wait = true else table.insert(out, c) end
            end
        end
        return out, wait
    end
    -- an opening that is a floor lets a beast through: never a gallery to stand in
    for _, c in ipairs(p.slits) do
        local t = read(c.x, c.y, c.z)
        if t and t.shape ~= 'FORTIFICATION' and t.shape ~= 'WALL' then return {stage = 'spoilt', wait = true} end
    end
    local rooms = {}
    for _, l in ipairs({p.passage, p.gallery}) do for _, c in ipairs(l) do table.insert(rooms, c) end end
    local function dug(t) return t.shape ~= 'WALL' end
    local function smoothing(t) return t.smoothing or t.designated end
    for _, w in ipairs({{'dig', rooms, dug, function(t) return t.designated end},
                        {'smooth', p.slits, function(t) return t.smoothed or t.shape == 'FORTIFICATION' end, smoothing},
                        {'carve', p.slits, function(t) return t.shape == 'FORTIFICATION' end, smoothing}}) do
        local cells, wait = left(w[2], w[3], w[4])
        if not cells then return {stage = 'unread', wait = true} end
        if #cells > 0 then return {stage = w[1], cells = cells} end
        if wait then return {stage = w[1], wait = true} end
    end
    return {stage = 'ready'}
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.tick() return U().abs_tick() end
function GAME.halted() return reqscript('ai-status').is_halted() == true end
function GAME.load() local d = U().site_get(SITE_KEY, {}); return type(d) == 'table' and d or {} end
function GAME.save(d) U().site_put(SITE_KEY, d) end
function GAME.read(x, y, z)
    local t = B().tile_info(x, y, z)
    pcall(function() reqscript('ai-cavern-dig').jobbed(t, x, y, z) end)
    return t
end
function GAME.forbid(x, y, z)
    local ok, why = pcall(function() return U().dig_forbidden(x, y, z) end)
    return not ok and 'the dig guard could not be asked' or why
end
function GAME.jobs(cells)
    local at, out = B().job_tiles(true), {}
    for _, c in ipairs(cells) do if at[key(c.x, c.y, c.z)] then out[key(c.x, c.y, c.z)] = true end end
    return out
end
-- (0.110) the jobs that wait on these walls go before the fort's other smoothing (F: one waited three years)
function GAME.first(cells)
    local at, jobs = B().job_tiles(true), {}
    for _, c in ipairs(cells) do table.insert(jobs, at[key(c.x, c.y, c.z)]) end
    if #jobs > 0 then reqscript('ai-feat-donow').want('posts', jobs, {dry = false}) end
end
function GAME.mark(cells, text)
    local a, rel = cells[1], {}
    for _, c in ipairs(cells) do table.insert(rel, {x = c.x - a.x, y = c.y - a.y, text = text}) end
    return (B().qf_try('dig', rel, a.z, a.x, a.y, false, 1, false))
end
function GAME.way() return U().site_get(CW().SITE_KEY, {}) end
function GAME.status(way) return CW().status(way) end
function GAME.barrier(way) return reqscript('ai-drop').GAME.barrier(way) end
function GAME.drop() return type(reqscript('ai-drop').GAME.load().site) == 'table' end
function GAME.dangers(p, r) return CW().dangers_near(p, r) end
function GAME.pull(way) return reqscript('ai-gates').pull_instant(way.lever_id) end
-- how many of the fort's stand on these tiles ({["x,y,z"] = true}); an error: not read
function GAME.folk(at)
    local n = 0
    for _, u in ipairs(U().citizens(false)) do if at[key(u.pos.x, u.pos.y, u.pos.z)] then n = n + 1 end end
    return n
end
-- (0.117) soldiers who shoot, on the gallery's own tiles
function GAME.gunners(at)
    local n, M = 0, reqscript('ai-feat-muster')
    for _, u in ipairs(U().citizens(false)) do
        if u.military.squad_id ~= -1 and at[key(u.pos.x, u.pos.y, u.pos.z)] and M.soldier_state(u).ranged == true then n = n + 1 end
    end
    return n
end
-- can it hurt through a fortification? nil: not read
function GAME.breathes(id)
    local u = df.unit.find(id)
    local c = u and df.creature_raw.find(u.race).caste[u.caste]
    if not c then return nil end
    return #c.body_info.interactions > 0 or c.flags.IMMOLATE == true
end

-- (0.118d) the beast the squad went down for, still alive and no higher than the way's cavern: {id, name, d, x, y, z}
function GAME.below(id, way)
    local u = df.unit.find(id)
    if not u or not dfhack.units.isActive(u) or dfhack.units.isDead(u) or u.flags1.caged then return nil end
    local q, p = u.pos, way.plan.door
    if q.z > (tonumber(way.z_top) or way.plan.bottom_z) then return nil end
    return {id = id, name = dfhack.df2utf(dfhack.units.getReadableName(u)), x = q.x, y = q.y, z = q.z,
            d = math.max(math.abs(q.x - p.x), math.abs(q.y - p.y), math.abs(q.z - p.z))}
end
-- its wounds, and those the fort's own gave it
function GAME.wounds(id)
    local n, ours = 0, 0
    for _, w in ipairs(df.unit.find(id).body.wounds) do
        n = n + 1
        local by = df.unit.find(w.attacker_unit_id)
        if by and dfhack.units.isCitizen(by, true) then ours = ours + 1 end
    end
    return n, ours
end

-- == What is so now ==

local function where(s, way)
    local at = {}
    for z = s.z, way.plan.top.z - 1 do at[key(s.x, s.y, z)] = true end
    local p = parts(s)
    for _, l in ipairs({p.passage, p.gallery}) do for _, c in ipairs(l) do at[key(c.x, c.y, c.z)] = true end end
    return at
end

local function ready_way(d)
    local way = GAME.way()
    if type(way) ~= 'table' or type(way.plan) ~= 'table' then return nil, 'no cavern way' end
    if d.site and d.way ~= way.started then return nil, 'the cavern way is another one now' end
    local st = GAME.status(way)
    -- (a beast breaks the door at the far end: the drawbridge is what the gallery stands behind)
    local whole = st.state == 'ready' or d.site and (st.state == 'door' or st.state == 'door_building')
    if not whole or not (st.bridge and st.bridge.built and st.bridge_linked) then
        return nil, 'the cavern way and its drawbridge are not ready (' .. tostring(st.state) .. ')'
    end
    return way, st
end

-- the great beast to shoot at, or nil; and why the squad must not go down, or nil
-- (0.118d) The one the squad is down for stays the target when it walks off: 27 Dec, both runs, the squad was called up (or sent
-- after it) the first cycle it was more than NEAR from the door, some two days in, and nobody was there when it came back.
local function target(way, d)
    local list = try(GAME.dangers, way.plan.door, NEAR)
    if type(list) ~= 'table' then return nil, 'the dangers by the way could not be read' end
    local best, bad
    for _, x in ipairs(list) do
        if not x.great then bad = bad or ('%s is with it'):format(tostring(x.name))
        elseif try(GAME.breathes, x.id) ~= false then
            bad = bad or ('%s may breathe, spit or web through the openings'):format(tostring(x.name))
        end
        if x.great and not best then best = {id = x.id, name = x.name, d = x.d} end
    end
    local f = not best and d and d.hatch and d.hatch.why == 'fight' and d.fight
    -- (0.118q) looked at again: never one that breathes, whatever is written down
    if f and GAME.tick() - (tonumber(f.near) or 0) < HOLD and try(GAME.breathes, f.id) == false then
        local x = try(GAME.below, f.id, way)
        if x then best = {id = x.id, name = x.name, d = x.d, held = true} end
    end
    return best, bad
end

-- (0.118d) what the gallery saw, a look each BEAT: a visit lasts some 300 ticks, and the brain's looks lie up to a day apart
function tally(d, way, x)
    if not x then return end
    local T = WATCH.tally
    if not T or T.id ~= x.id then
        T = {id = x.id, looks = 0, manned = 0, most = 0, tunnel = 0, front = 0, both = 0}
        WATCH.tally = T
    end
    local at, s, p = {}, d.site, parts(d.site)
    for _, c in ipairs(p.gallery) do at[key(c.x, c.y, c.z)] = true end
    local men, b = try(GAME.gunners, at) or 0, try(GAME.below, x.id, way)
    T.looks, T.most = T.looks + 1, math.max(T.most, men)
    if men > 0 then T.manned = T.manned + 1 end
    if b then
        T.d = b.d
        T.nearest = math.min(T.nearest or b.d, b.d)
        for i = 1, #way.plan.tunnel do
            local c = cell(s, i, 0)
            if c.x == b.x and c.y == b.y and c.z == b.z then
                T.tunnel = T.tunnel + 1
                if i >= 2 and i <= 1 + (s.long or LONG) then          -- (straight before an opening)
                    T.front = T.front + 1
                    if men > 0 then T.both = T.both + 1 end
                end
            end
        end
        local ok, n, ours = pcall(GAME.wounds, x.id)
        if ok then T.wounds, T.ours = n, ours end
    end
end

local function wait(why, extra)
    local r = {ok = false, rejected = true, waiting = true, nothing_to_do = true, error = why}
    for k, v in pairs(extra or {}) do r[k] = v end
    return r
end

local function up(way) return try(GAME.barrier, way) == true end

-- the hatch let down again: never on anybody still below it
local function let_down(d, way, st)
    if not d.hatch then return true end
    if type(way) ~= 'table' or type(way.plan) ~= 'table' or not d.site then d.hatch = nil; return true end
    if d.way ~= way.started then d.hatch = nil; return true end      -- (0.117: another way's hatch is not ours to pull)
    if st.hatch_closed or (way.open_for and not up(way)) then d.hatch = nil; return true end      -- (shut, or the way's own job's now)
    if try(GAME.folk, where(d.site, way)) ~= 0 then return false end
    if not GAME.pull(way) then return false end
    d.hatch = nil
    return true
end

local function let_in(d, way, st, why)
    if not up(way) then return wait('the way\'s drawbridge is not proven up: its hatch stays shut') end
    if st.gate == 'pulling' then return wait('the way\'s gate is being pulled') end
    if st.hatch_closed then
        if not GAME.pull(way) then return {ok = false, error = 'the way\'s hatch would not open for the gallery'} end
    elseif not d.hatch then
        return wait('the way is open for its own work')
    end
    d.hatch = {tick = GAME.tick(), why = why}
    GAME.save(d)
    watch_start()
end

-- == The actions ==

local TEXT = {dig = 'd', smooth = 's', carve = 'F'}

function step(_, dry)
    local d, t = GAME.load(), GAME.tick()
    local way, st = ready_way(d)
    if not way then
        if d.site and st == 'the cavern way is another one now' and not dry then GAME.save({}) end
        return wait(st)
    end
    if not d.site then
        if try(GAME.drop) ~= false then return wait('the Drop has its place in this tunnel') end
        if d.refused and d.refused.way == way.started and t - d.refused.tick >= 0 and t - d.refused.tick < REFUSED_RETRY then
            return {ok = false, rejected = true, refused = true, error = 'no place for it: ' .. tostring(d.refused.why)}
        end
        local s, why = plan_site(GAME.read, GAME.forbid, way.plan)
        if not s then
            if not dry then GAME.save({refused = {why = why, tick = t, way = way.started}}) end
            return {ok = false, rejected = true, refused = true, error = 'no place for it: ' .. tostring(why)}
        end
        if not dry then GAME.save({site = s, way = way.started, started = t}) end
        return {ok = true, dry_run = dry or nil, stage = 'site'}
    end
    local p = parts(d.site)
    local job = todo(GAME.read, d.site, try(GAME.jobs, p.slits) or {})
    if job.stage == 'ready' then
        if d.hatch and d.hatch.why == 'build' and not dry then let_down(d, way, st); GAME.save(d) end
        return {ok = false, rejected = true, nothing_to_do = true, error = 'it is built'}
    end
    if job.stage == 'spoilt' or job.stage == 'unread' then return wait('its openings are ' .. job.stage) end
    local near = try(GAME.dangers, way.plan.door, NEAR)
    if type(near) ~= 'table' or #near > 0 then return wait('a danger is near the way: the gallery\'s builders wait') end
    if dry then return {ok = true, dry_run = true, stage = job.stage} end
    local no = let_in(d, way, st, 'build')
    if no then return no end
    if job.wait and job.stage ~= 'dig' then try(GAME.first, p.slits) end
    if job.wait then return wait('its ' .. job.stage .. ' is under way', {stage = job.stage}) end
    if not GAME.mark(job.cells, TEXT[job.stage]) then
        return {ok = false, stage = job.stage, error = 'the game would not take its ' .. job.stage}
    end
    return {ok = true, stage = job.stage, marked = #job.cells}
end

function open(dry)
    local d = GAME.load()
    if try(GAME.halted) ~= false then return {ok = false, rejected = true, error = 'the AI is halted'} end
    local way, st = ready_way(d)
    if not way then return wait(st) end
    if not d.site or todo(GAME.read, d.site, {}).stage ~= 'ready' then return wait('the gallery is not built') end
    local x, bad = target(way, d)
    if bad or not x then return wait(bad or 'no great beast is near the way') end
    if not up(way) then return wait('the way\'s drawbridge is not proven up: its hatch stays shut') end
    if dry then return {ok = true, dry_run = true, target = x} end
    if not x.held then d.fight = {id = x.id, near = GAME.tick()} end
    local no = let_in(d, way, st, 'fight')
    if no then return no end
    return {ok = true, stage = 'open', target = x, post = parts(d.site).post}
end

function shut(why, dry)
    local d = GAME.load()
    if not d.hatch then return {ok = false, rejected = true, nothing_to_do = true, error = 'its hatch is shut'} end
    local way = GAME.way()
    local st = type(way) == 'table' and type(way.plan) == 'table' and GAME.status(way) or {}
    if dry then return {ok = true, dry_run = true} end
    if not let_down(d, way, st) then return wait('somebody is still below the way\'s hatch') end
    GAME.save(d)
    return {ok = true, stage = 'shut', why = why}
end

function act(a)
    local dry = a.dry_run == true
    if a.step == 'build' then return step(a, dry) end
    if a.step == 'open' then return open(dry) end
    if a.step == 'shut' then return shut(a.why, dry) end
    return {ok = false, rejected = true, error = 'cavern_choke: step is build, open or shut'}
end

-- == The watcher: the hatch let down by itself ==

WATCH = WATCH or {}
function beat()
    local d = GAME.load()
    if not d.hatch then return false end
    local way = GAME.way()
    if type(way) ~= 'table' or type(way.plan) ~= 'table' then return true end      -- (0.118p: unread is not shut)
    local over = GAME.tick() - (tonumber(d.hatch.tick) or 0) >= OPEN_MAX or not up(way)
    if not over then
        local list = try(GAME.dangers, way.plan.door, NEAR)
        if d.hatch.why == 'build' then over = type(list) ~= 'table' or #list > 0
        else
            local x, bad = target(way, d)
            over = x == nil or bad ~= nil
            pcall(tally, d, way, x)
            if x and not bad and not x.held and (not d.fight or d.fight.id ~= x.id or GAME.tick() - d.fight.near >= DAY // 4) then
                d.fight = {id = x.id, near = GAME.tick()}
                GAME.save(d)
            end
        end
    end
    if over and let_down(d, way, GAME.status(way)) then GAME.save(d); return false end
    return true
end

function watch_start()
    if WATCH.timer and try(dfhack.timeout_active, WATCH.timer) then return end
    local function tick()
        WATCH.timer = nil
        local ok, more = (dfhack.ai_watched or pcall)(function() return beat() end, 'cavern_gallery')
        if not ok or more then WATCH.timer = dfhack.timeout(BEAT, 'ticks', tick) end
    end
    WATCH.timer = try(dfhack.timeout, BEAT, 'ticks', tick)
end

function holds()
    local d = GAME.load()
    if not d.hatch or not d.site then return false end
    local way = GAME.way()
    return type(way) == 'table' and d.way == way.started and up(way)
end

-- What the brain reads: {state, stage, wait, why, target, unsafe, hatch, inside, post, barrier}
function report()
    local d = GAME.load()
    if d.refused then
        return {state = 'refused', why = d.refused.why, retry_ticks = math.max(0, REFUSED_RETRY - (GAME.tick() - d.refused.tick))}
    end
    if not d.site then return {state = 'none'} end
    if d.hatch then watch_start() end                       -- (a reload)
    local way, st = ready_way(d)
    local p = parts(d.site)
    if not way then      -- (a squad down there is still called up, the hatch still let down behind it)
        local w = GAME.way()
        if st == 'the cavern way is another one now' and not d.hatch then return {state = 'none'} end       -- (step forgets the old site)
        return {state = 'waiting', why = st, barrier = type(w) == 'table' and up(w) or nil, hatch = d.hatch and true or nil, hatch_for = d.hatch and d.hatch.why or nil, post = p.post,
                inside = type(w) == 'table' and type(w.plan) == 'table' and try(GAME.folk, where(d.site, w)) or nil}
    end
    local job = todo(GAME.read, d.site, try(GAME.jobs, p.slits) or {})
    local out = {state = job.stage == 'ready' and 'ready' or 'building', stage = job.stage, wait = job.wait, post = p.post,
                 hatch = d.hatch and true or nil, hatch_for = d.hatch and d.hatch.why or nil, barrier = up(way),
                 asked_ticks = d.hatch and GAME.tick() - (tonumber(d.hatch.tick) or 0) or nil,
                 inside = try(GAME.folk, where(d.site, way))}
    if job.stage == 'ready' then out.target, out.unsafe = target(way, d) end
    out.fight = WATCH.tally
    if d.hatch and d.hatch.why == 'fight' then
        local at = {}
        for _, c in ipairs(p.gallery) do at[key(c.x, c.y, c.z)] = true end
        out.manned = try(GAME.gunners, at)
    end
    return out
end
