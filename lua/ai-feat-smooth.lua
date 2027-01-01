--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-smooth (0.109.1, brain/features/f_smooth.py): the open smoothing and engraving jobs kept to
-- what the fort's hands can do, and no floor marked where something is still to be built.
--
-- The night of 24 Dec: 2,650 to 4,300 smoothing jobs stood open in each fort for one or two free
-- hands, many under furniture not yet built, which DFHack's suspendmanager holds back for them.
-- (Marks that lie under a waiting building already: ai-feat-marks.)
--
--   section smoothing    {mode, open, later, ready}: jobs open; tiles set aside; those of them where
--                        nothing waits to be built, to be marked again; good: open and set aside in
--                        rooms people use (0.109.2, by ai-feat-decor's worth)
--   action smooth_tidy   {cap, all, dry_run}: past `cap` the oldest jobs are set aside (MOST a call);
--                        under half of it, those set aside are marked again, up to it. all: every one
--                        marked again, and keep_off off (the switch is off). (0.109.2) The rooms worth
--                        least go first and those worth most come back first; worth = false: by age alone.
--                        (0.110 6.3) forget: what is set aside of the halls is dropped, not marked again, but for what lies
--                        under something unbuilt: halls are asked for one by one (ai-feat-showhalls; section `halls`: how many)
--                        (0.110 3.4) drop = true: stores, workshops and corridors are not kept for later: what is over
--                        the cap or set aside of them is let go (section `spare`: how many of those)
--   keep_off(cells, z, x, y)   ai-builder's cells to smooth or engrave without those under what is not
--                        yet built: these are set aside, marked once it stands
-- Set aside is on record in the save, never lost. One being worked on, one done first ("do now")
-- and carved fortifications or tracks are left alone.

KEY = 'ai-overseer/smooth-later'
KINDS = {SmoothWall = 's', SmoothFloor = 's', DetailWall = 'e', DetailFloor = 'e'}
OFF_KEY = 'ai-overseer/smooth-off'
MOST = 800                         -- set aside, or marked again, in one call

local U = reqscript('ai-util')
local function reject(why) return {ok = false, rejected = true, error = why} end
local function tkey(x, y, z) return x .. ',' .. y .. ',' .. z end

-- --- what is asked of the game (tests replace these) ---------------------------------
GAME = GAME or {}
-- {{id, x, y, z, k = 's'|'e', busy, job}}, busy: worked on, or to be done first
GAME.jobs = function()
    local out, link = {}, df.global.world.jobs.list.next
    local okh, held = pcall(function() return reqscript('ai-feat-donow').held() end)
    held = okh and held or {}
    while link do
        local j = link.item
        link = link.next
        local k = j and KINDS[df.job_type[j.job_type]]
        if k then
            local okw, w = pcall(dfhack.job.getWorker, j)
            table.insert(out, {id = j.id, x = j.pos.x, y = j.pos.y, z = j.pos.z, k = k, job = j,
                               busy = not okw or w ~= nil or j.flags.do_now or held[tostring(j.id)] or false})
        end
    end
    return out
end
-- the tiles under every building not yet built: {'x,y,z' = {x, y, z}}
GAME.sites = function()
    local out = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        local t = b:getType()
        if t ~= df.building_type.Civzone and t ~= df.building_type.Stockpile and b:getBuildStage() < b:getMaxBuildStage() then
            for x = b.x1, b.x2 do for y = b.y1, b.y2 do out[tkey(x, y, b.z)] = {x = x, y = y, z = b.z} end end
        end
    end
    return out
end
GAME.unmark = function(x, y, z)
    local d = dfhack.maps.getTileFlags(xyz2pos(x, y, z))
    if d then d.smooth = 0 end
end
GAME.drop = function(job) return dfhack.job.removeJob(job) ~= false end
-- ai-builder keeps the jobs by tile for a tick: none of them freed
GAME.dropped = function() reqscript('ai-builder').job_tiles(true) end
-- marked again: quickfort passes over what is smooth, engraved, no rock or hidden by now
GAME.put = function(cells, z)
    reqscript('ai-builder').quickfort_apply('dig', cells, z, 0, 0)
end

-- --- the record: {'z|k' = 'y:x1-x2 y:x1-x2 ...'} (thousands of tiles in a save) -----------

function pack(tiles)
    local rows = {}
    for _, t in pairs(tiles) do
        local g = t.z .. '|' .. t.k
        rows[g] = rows[g] or {}
        table.insert(rows[g], t)
    end
    local out = {}
    for g, l in pairs(rows) do
        table.sort(l, function(a, b) if a.y ~= b.y then return a.y < b.y end return a.x < b.x end)
        local runs, y, x1, x2 = {}, nil, nil, nil
        local function flush() if y then table.insert(runs, ('%d:%d-%d'):format(y, x1, x2)) end end
        for _, t in ipairs(l) do
            if t.y == y and t.x <= x2 + 1 then x2 = t.x
            else flush(); y, x1, x2 = t.y, t.x, t.x end
        end
        flush()
        out[g] = table.concat(runs, ' ')
    end
    return out
end

-- {'x,y,z' = {x, y, z, k}}
function unpack_tiles(rec)
    local out = {}
    for g, runs in pairs(type(rec) == 'table' and rec or {}) do
        local z, k = tostring(g):match('^(-?%d+)|([se])$')
        for y, x1, x2 in tostring(z and runs or ''):gmatch('(%d+):(%d+)%-(%d+)') do
            for x = math.tointeger(tonumber(x1)), math.tointeger(tonumber(x2)) do
                local t = {x = x, y = math.tointeger(tonumber(y)), z = math.tointeger(tonumber(z)), k = k}
                out[tkey(t.x, t.y, t.z)] = t
            end
        end
    end
    return out
end

-- ----------------------------------------------------------------------------------------

function is_on() return U.site_get(OFF_KEY, {}).off ~= true end

-- (0.109.2) {'x,y,z' = {x, y, z, k}}: what is set aside is waiting, not done (ai-builder-projects-polish)
function later_tiles() return unpack_tiles(U.site_get(KEY, {})) end

-- how much a tile's room is worth, 1 the most; unread: all alike
local function worth()
    local ok, f, good = pcall(function() local D = reqscript('ai-feat-decor'); return D.ranker(), D.GOOD end)
    if ok and f then return f, good end
    return function() return 0 end
end

local function hall_at()
    local ok, f = pcall(function() return reqscript('ai-feat-showhalls').hall_at() end)
    return ok and f or function() return false end
end

function section()
    local sites, jobs = GAME.sites(), GAME.jobs()
    local rank, good = worth()
    local out = {mode = is_on(), open = #jobs, later = 0, ready = 0, good = good and 0 or nil}
    local hall = hall_at()
    local function count(t) if good and rank(t.x, t.y, t.z) <= good then out.good = out.good + 1 end end
    for _, j in ipairs(jobs) do count(j) end
    for k, t in pairs(later_tiles()) do
        out.later = out.later + 1
        if not sites[k] then
            out.ready = out.ready + 1
            if hall(t.x, t.y, t.z) then out.halls = (out.halls or 0) + 1 end
            if good and rank(t.x, t.y, t.z) > good then out.spare = (out.spare or 0) + 1 end
        end
        count(t)
    end
    return out
end

function keep_off(cells, z, ax, ay, inspect_only)
    local ok, out = pcall(function()
        if not is_on() then return cells end
        local sites, free, held = GAME.sites(), {}, {}
        for _, c in ipairs(cells) do
            local x, y = c.x + (ax or 0), c.y + (ay or 0)
            if (c.text == 's' or c.text == 'e') and sites[tkey(x, y, z)] then table.insert(held, {x = x, y = y, z = z, k = c.text})
            else table.insert(free, c) end
        end
        if #held == 0 then return cells end
        if inspect_only then return free end
        local later = unpack_tiles(U.site_get(KEY, {}))
        for _, t in ipairs(held) do
            local k = tkey(t.x, t.y, t.z)
            if not later[k] then later[k] = t end        -- (one waiting to be smoothed can't be engraved first)
        end
        return U.site_put(KEY, pack(later)) ~= false and free or cells
    end)
    if not ok and inspect_only then return {} end
    return ok and out or cells
end

function smooth_tidy(a)
    local cap = math.tointeger(a.cap)
    if not a.all and not (cap and cap >= 1) then return reject('smooth_tidy needs cap, a whole number of 1 or more') end
    local jobs, later = GAME.jobs(), unpack_tiles(U.site_get(KEY, {}))
    local out = {ok = true, open = #jobs, over = 0, back = 0, dry_run = a.dry_run or nil}
    local drop, put = {}, {}
    local rank = a.worth ~= false and worth() or function() return 0 end
    if not a.all and #jobs > cap then
        local ok, walls = pcall(function() return reqscript('ai-builder').tall_wall_jobs() end)
        walls = ok and walls or {}
        local rest = {}
        for _, j in ipairs(jobs) do
            if not j.busy and not walls[tkey(j.x, j.y, j.z)] then table.insert(rest, j) end
        end
        -- the newest stay: a noble's room, an archers' wall, the level just furnished
        for _, j in ipairs(rest) do j.r = rank(j.x, j.y, j.z) end
        table.sort(rest, function(x, y) if x.r ~= y.r then return x.r > y.r end return x.id < y.id end)
        for i = 1, math.min(MOST, #rest, math.max(0, #jobs - cap)) do drop[i] = rest[i] end
        out.over = #drop
    end
    -- (0.110 3.4) of stores, workshops, corridors: dropped, not kept. The rooms people use come back as before
    local heap, spare = {}, function() return false end
    if a.drop == true and not a.all then
        local r, good = worth()
        if good then spare = function(t) return r(t.x, t.y, t.z) > good end end
        local sites = GAME.sites()
        for k, t in pairs(later) do if not sites[k] and spare(t) then table.insert(heap, k) end end
        out.dropped = #heap
        for _, k in ipairs(heap) do later[k] = nil end
    end
    local gone = {}
    if a.forget and not a.all then
        local sites, hall = GAME.sites(), hall_at()
        for k, t in pairs(later) do if not sites[k] and hall(t.x, t.y, t.z) then table.insert(gone, k) end end
        out.forgot = #gone
        for _, k in ipairs(gone) do later[k] = nil end          -- (`later` is a copy: saved below, not in a dry run)
    end
    local room = a.all and MOST or (#jobs * 2 <= cap and math.min(MOST, cap - #jobs) or 0)
    if room > 0 then
        local sites, ready = GAME.sites(), {}
        for k, t in pairs(later) do if not sites[k] then table.insert(ready, t) end end
        for _, t in ipairs(ready) do t.r = rank(t.x, t.y, t.z) end
        table.sort(ready, function(p, q)                -- (level by level: a room done, not a tile here and there)
            if p.r ~= q.r then return p.r < q.r end
            if p.z ~= q.z then return p.z > q.z end
            if p.y ~= q.y then return p.y < q.y end
            return p.x < q.x
        end)
        for i = 1, math.min(room, #ready) do put[i] = ready[i] end
        out.back = #put
    end
    local switch = is_on() == (a.all == true)
    if #drop + #put + #heap + (out.forgot or 0) == 0 and not switch then return reject('no smoothing to set aside or to mark again') end
    if a.dry_run then return out end
    for _, t in ipairs(put) do later[tkey(t.x, t.y, t.z)] = nil end
    for _, t in ipairs(drop) do
        if spare(t) then out.dropped = out.dropped + 1
        else later[tkey(t.x, t.y, t.z)] = {x = t.x, y = t.y, z = t.z, k = t.k} end
    end
    if U.site_put(KEY, pack(later)) == false then return {ok = false, error = 'could not save what is set aside: nothing changed'} end
    if switch then U.site_put(OFF_KEY, {off = a.all == true or nil}) end
    for _, j in ipairs(drop) do
        if GAME.drop(j.job) then GAME.unmark(j.x, j.y, j.z) end
    end
    if #drop > 0 then pcall(GAME.dropped) end
    local by = {}
    for _, t in ipairs(put) do
        by[t.z] = by[t.z] or {}
        table.insert(by[t.z], {x = t.x, y = t.y, text = t.k})
    end
    for z, cells in pairs(by) do
        local ok, err = pcall(GAME.put, cells, z)
        if not ok then out.put_error = tostring(err):sub(1, 160) end
    end
    out.later = 0
    for _ in pairs(later) do out.later = out.later + 1 end
    return out
end

-- (here for room: ai-feat-weres is full) drink or meals are short: the miners kept to digging (ai-werecells
-- miners_on, brain/dig_keepers.py) have their other work again
function free_miners(a)
    local n = reqscript('ai-werecells').miners_free(a.dry_run == true)
    if n == 0 then return reject('no miner is kept to digging') end
    return {ok = true, freed = n, dry_run = a.dry_run == true or nil}
end

FEATURE = {
    name = 'smooth',
    actions = {smooth_tidy = smooth_tidy, free_miners = free_miners},
    dry_ok = {'smooth_tidy', 'free_miners'},
    sections = {smoothing = section},
}
