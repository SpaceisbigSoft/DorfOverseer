-- (item16) The cavern way's dig: a cell quickfort refuses counts blocked.
--
-- Fort B (0.105.150): "the dig at elevation 34: quickfort would not mark it"
-- every 14-20 minutes, the same level each time: ai-cavern-way's dig step
-- asks quickfort for a level's cells together and gave up on the whole level
-- when it would not mark them all. Here a refused level is tried cell by
-- cell: the cells it takes are marked (the dig goes on), the ones it refuses
-- are kept blocked (the way's search keeps off them: forbid()); after
-- MAX_REFUSALS refused digs of one plan it is given up (no way: looked for
-- again at once, after RESITES_MAX of them the way's REFUSED_RETRY, away from
-- the blocked cells), its lever or hatch taken down.
--
--   blocked(x, y, z)                    why the way's search keeps off this tile, or nil
--   jobbed(t, x, y, z)                  (inbox2) the tile read: designated too while a miner is at it
--   refused(d, cells, z, dry_run, t, off)  the dig step's answer for a level quickfort refused
--@ module = true

SITE_KEY = 'ai-overseer/cavern-dig'
MAX_REFUSALS = 3            -- refused digs of one plan: then it is given up and the way looked for again
BLOCKED_MAX = 64            -- blocked tiles kept (the oldest go)
RESITES_MAX = 3             -- (0.106) plans given up in a row that are looked for again at once; then the way's REFUSED_RETRY

local function U() return reqscript('ai-util') end
local function B() return reqscript('ai-builder') end
local function CW() return reqscript('ai-cavern-way') end

local function load() local s = U().site_get(SITE_KEY, {}); return type(s) == 'table' and s or {} end
local CACHE, CACHE_AT = nil, nil      -- blocked() is asked for every tile of the way's search: read once a second
local function save(s) U().site_put(SITE_KEY, s); CACHE = nil end
local function key(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

function blocked(x, y, z)
    local c = os.clock()
    if not CACHE or not CACHE_AT or c - CACHE_AT > 1 or c < CACHE_AT then CACHE, CACHE_AT = load(), c end
    local s = CACHE
    if type(s.blocked) == 'table' and s.blocked[key(x, y, z)] then
        return 'quickfort refused to mark it for the way\'s dig'
    end
    return nil
end

local function block(s, x, y, z)
    s.blocked = type(s.blocked) == 'table' and s.blocked or {}
    s.order = type(s.order) == 'table' and s.order or {}
    local k = key(x, y, z)
    if not s.blocked[k] then
        s.blocked[k] = true
        table.insert(s.order, k)
        while #s.order > BLOCKED_MAX do s.blocked[table.remove(s.order, 1)] = nil end
    end
end

-- (inbox2) DF takes a tile's dig mark off once a miner takes its job: the way read "not marked"
-- and was marked again at every report, one tile at a time (5 Dec: 369 marks in five forts, D 164
-- in two hours; C's last tile 54 times), each a step of the cycle's few. A tile with a dig job
-- somebody holds counts as marked, JOB_DAYS from when it was first seen (then as before: a miner
-- who lies in the hospital with it).
JOB_DAYS = 3
local DIG = {'Dig', 'DigChannel', 'CarveUpwardStaircase', 'CarveDownwardStaircase', 'CarveUpDownStaircase', 'CarveRamp'}
local JOBS, JOBS_AT, JOBS_TICK, SEEN = nil, nil, nil, {}

-- (0.110) a job no miner holds yet is the mark all the same: DF takes the mark off the tile when it
-- puts the job on its list ("Dig, no worker (dessource)"), and it waits there for a miner. Read as
-- "not marked" it was marked again every day (B: 157 times) and the breach called lost (39 times).
QUEUE_DAYS = 21                     -- waiting longer than this: marked anew
local function queue_on() local ok, v = pcall(function() return reqscript('ai-cavern-open').on() end); return ok and v == true end

-- (0.110) a job was taken off or put on in this very moment: read again
function forget() JOBS = nil end

function is_dig(j)
    for _, k in ipairs(DIG) do if df.job_type[k] and j.job_type == df.job_type[k] then return true end end
    return false
end

local function dig_jobs()
    local c = os.clock()
    local now = U().abs_tick()
    if JOBS and JOBS_AT and JOBS_TICK == now and c >= JOBS_AT and c - JOBS_AT < 0.2 then return JOBS end
    local out, seen, types = {}, {}, {}
    local queue = queue_on()
    for _, k in ipairs(DIG) do if df.job_type[k] then types[df.job_type[k]] = true end end
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        local held = j and types[j.job_type] and dfhack.job.getWorker(j)
        if held or (queue and j and types[j.job_type]) then
            local k = key(j.pos.x, j.pos.y, j.pos.z)
            local id = j.id .. ':' .. k .. (held and '' or ':waits')
            local since = SEEN[id]
            if not since or since > now then since = now end
            seen[id] = since
            -- (0.110 r2) with `open` on a waiting job is the mark however old (marked anew, its wait began again: a
            -- miner slower than QUEUE_DAYS never came); one past its time is said to be old, never forgotten: it can be dug
            local old = now - since >= (held and JOB_DAYS or QUEUE_DAYS) * 1200
            if not old then out[k] = held and 'held' or 'queued'
            elseif queue then out[k] = held and 'held_old' or 'queued_old' end
        end
        link = link.next
    end
    JOBS, JOBS_AT, JOBS_TICK, SEEN = out, c, now, seen
    return out
end

function jobbed(t, x, y, z)
    if type(t) ~= 'table' or t.designated then return t end
    local ok, jobs = pcall(dig_jobs)
    local how = ok and jobs[key(x, y, z)]
    if how then
        t.job, t.queued = how, how:match('^queued') and true or nil
        if how ~= 'held_old' then t.designated = true end
    end
    return t
end

-- (0.106) the way's last tile still natural rock (else it is an open way: the plug's, never dropped)
function unbreached(d)
    local p = d.plan.door
    local t = p and B().tile_info(p.x, p.y, p.z)
    return t ~= nil and t.shape == 'WALL'
end

-- nobody on the way below its top (its hatch goes: they would walk out, but a digger is at work)
function nobody_on(d)
    local ok, by = pcall(function() return CW().beyond(d, false) end)
    return ok and type(by) == 'table' and (tonumber(by.n) or 0) == 0
end

-- the plan's own pieces (levers, hatch, drawbridge) marked to come down: only a
-- building whose id is on the way's record (kept at its link); one never linked,
-- or another in its place (the player's), stays. How many came down.
function take_down(d)
    local n = 0
    local own = type(d.own) == 'table' and d.own or {}           -- (0.110 r2) placed by the way, not linked yet
    local ids = {d.lever_id or own.lever or false, d.bridge_lever_id or own.bridge_lever or false,
                 d.hatch_id or own.hatch or false, d.bridge_id or own.bridge or false}
    local spots = {d.lever or false, d.bridge_lever or false, d.plan.top}
    pcall(function() spots[4] = CW().bridge_spot(d.plan) end)
    local want = {'Trap', 'Trap', 'Hatch', 'Bridge'}
    for i = 1, 4 do
        local p = spots[i]
        if type(p) == 'table' then
            pcall(function()
                local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
                if b and ids[i] and b.id == ids[i] and df.building_type[b:getType()] == want[i] then
                    dfhack.buildings.deconstruct(b)
                    n = n + 1
                end
            end)
        end
    end
    return n
end

-- d: the way's record (d.plan, d.started); cells: the level's cells as offsets
-- from the stair's top {x, y, text}; z: the level; off: the elevation offset
function refused(d, cells, z, dry_run, t, off)
    off = tonumber(off) or 0
    local top = d.plan.top
    local good, bad = {}, {}
    for _, c in ipairs(cells) do
        local ok = B().qf_try('dig', {c}, z, top.x, top.y, true, 1, false)
        table.insert(ok and good or bad, c)
    end
    local res = {ok = false, error = ('the dig at elevation %d: quickfort would not mark %d of its %d cell(s)')
        :format(z + off, #bad, #cells), refused_cells = #bad}
    if dry_run then res.dry_run = true; return res end
    local s = load()
    if s.plan ~= d.started then s.plan, s.refusals = d.started, 0 end
    s.refusals = (tonumber(s.refusals) or 0) + 1
    for _, c in ipairs(bad) do
        local x, y = top.x + c.x, top.y + c.y
        block(s, x, y, z)
        if c.text == 'j' then block(s, x, y, z - 1) end    -- the stair's top: its column refused too
    end
    res.refusals = s.refusals
    -- (0.106 caverns) B 5 Dec: 15 refusals of one level in 2.5 h. Its lever stood, and a plan with a
    -- lever was never given up. Now it is (its pieces taken down) while the rock still holds the
    -- cavern shut and nobody is on it; a cell that is rock no more can never take its mark: at once.
    local resite, piece = false, d.lever ~= nil or d.bridge_lever ~= nil
    pcall(function() resite = reqscript('ai-cavern-ways').switch('resite') end)
    local hopeless = false
    for _, c in ipairs(resite and bad or {}) do
        local ti = B().tile_info(top.x + c.x, top.y + c.y, z)
        if ti and c.text ~= 'j' and ti.shape ~= 'WALL' then hopeless = true end
    end
    local free = not piece
    if resite and piece then free = unbreached(d) and nobody_on(d) end
    if (s.refusals >= MAX_REFUSALS or hopeless) and free then
        -- the plan given up: the way's marks taken off, and the jobs DF made of them (r2: the mark is gone from the tile
        -- then, and a miner would dig on with nobody watching), before a piece of it comes down
        local okm = pcall(function()
            for _, c in ipairs(CW().plan_cells(d.plan)) do
                local f = dfhack.maps.getTileFlags(c.x, c.y, c.z)
                if f and f.dig ~= df.tile_dig_designation.No then
                    f.dig = df.tile_dig_designation.No
                    local blk = dfhack.maps.getTileBlock(c.x, c.y, c.z)
                    if blk then blk.flags.designated = true end
                end
            end
        end)
        if queue_on() then
            local left = 0
            for _, c in ipairs(CW().plan_cells(d.plan)) do
                local _, stayed = reqscript('ai-cavern-open').fresh(c, true)
                left = left + (stayed or 0)
            end
            if left > 0 or not okm then
                save(s)
                res.error = res.error .. '; its dig marks or jobs would not come off: not given up yet'
                return res
            end
        end
        if piece then res.taken_down = take_down(d) end
        s.resites = (tonumber(s.resites) or 0) + 1
        local again = resite and s.resites <= RESITES_MAX
        if not again then s.resites = 0 end
        save(s)
        local why = ('quickfort refused its dig %d times (elevation %d)'):format(s.refusals, z + off)
        U().site_put(CW().SITE_KEY, again and {} or {refused = {why = why, tick = t}})
        res.rejected, res.refused, res.given_up, res.resited = true, true, true, again or nil
        res.error = res.error .. ': the way is given up and looked for again ' .. (again and 'now' or 'later')
            .. ', away from the refused tiles'
        return res
    end
    if #good > 0 and B().qf_try('dig', good, z, top.x, top.y, false, #good, false) then
        res.ok, res.stage, res.marked = true, 'dig', #good
        res.note = res.error .. ' (blocked; the rest marked)'
        res.error = nil
    end
    save(s)
    return res
end
