--@module = true
PART_VERSION = '0.109.0'
-- ai-feat-smooth (0.109.1, brain/features/f_smooth.py): the open smoothing and engraving jobs kept to
-- what the fort's hands can do, and off the floors where something is still to be built.
--
-- The night of 24 Dec: 2,650 to 4,300 smoothing jobs stood open in each fort for one or two free
-- hands, and 60 to 170 buildings (28 beds in C, the oldest for 1,600 days) were held suspended:
-- DFHack's suspendmanager builds nothing on a tile with a smooth-floor or engrave-floor job, so the
-- job isn't lost. DF clears the tile's mark once it has made the job, so ai-builder's stalled_walls,
-- which looks for the mark, found none of them.
--
--   section smoothing    {open, sites, later, ready}: jobs open; those under a building not yet
--                        built; tiles set aside; those of them that could be marked now
--   action smooth_tidy   {cap, all, dry_run}: 1 the jobs and marks under what is not yet built are
--                        set aside, whoever's they are; 2 past `cap` the oldest are set aside too
--                        (MOST a call); 3 under half of `cap`, those set aside are marked again, up
--                        to it. all: every one marked again (the switch is off).
-- Set aside is on record in the save, never lost: a floor is marked again once the bed on it stands.
-- One being worked on, one done first ("do now") and carved fortifications or tracks are left alone.
-- An unsuspended building needs nothing here: suspendmanager lets it go at its next look.

KEY = 'ai-overseer/smooth-later'
KINDS = {SmoothWall = 's', SmoothFloor = 's', DetailWall = 'e', DetailFloor = 'e'}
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
-- a tile's own mark, not yet a job: 's', 'e' or nil
GAME.mark = function(x, y, z)
    local d = dfhack.maps.getTileFlags(xyz2pos(x, y, z))
    return d and d.smooth ~= 0 and (d.smooth == 2 and 'e' or 's') or nil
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

function section()
    local jobs, sites = GAME.jobs(), GAME.sites()
    local out = {open = #jobs, sites = 0, later = 0, ready = 0}
    for _, j in ipairs(jobs) do
        if not j.busy and sites[tkey(j.x, j.y, j.z)] then out.sites = out.sites + 1 end
    end
    for k in pairs(unpack_tiles(U.site_get(KEY, {}))) do
        out.later = out.later + 1
        if not sites[k] then out.ready = out.ready + 1 end
    end
    return out
end

function smooth_tidy(a)
    local cap = math.tointeger(a.cap)
    if not a.all and not (cap and cap >= 1) then return reject('smooth_tidy needs cap, a whole number of 1 or more') end
    local jobs, sites = GAME.jobs(), GAME.sites()
    local later = unpack_tiles(U.site_get(KEY, {}))
    local out = {ok = true, open = #jobs, sites = 0, over = 0, back = 0, dry_run = a.dry_run or nil}
    local drop, unmark, put, open = {}, {}, {}, #jobs
    if not a.all then
        local rest = {}
        for _, j in ipairs(jobs) do
            local k = tkey(j.x, j.y, j.z)
            if j.busy then                                       -- (let him finish)
            elseif sites[k] then
                table.insert(drop, j)
                out.sites = out.sites + 1
            else table.insert(rest, j) end
        end
        for _, t in pairs(sites) do
            local k = GAME.mark(t.x, t.y, t.z)
            if k then table.insert(unmark, {x = t.x, y = t.y, z = t.z, k = k}) end
        end
        out.sites = out.sites + #unmark
        -- the newest stay: a noble's room, an archers' wall, the level just furnished
        table.sort(rest, function(x, y) return x.id < y.id end)
        for i = 1, math.min(MOST, #rest, math.max(0, #jobs - #drop - cap)) do
            table.insert(drop, rest[i])
            out.over = out.over + 1
        end
        open = #jobs - #drop
    end
    local room = a.all and MOST or (open * 2 <= cap and math.min(MOST, cap - open) or 0)
    if room > 0 and out.over == 0 then
        local ready = {}
        for k, t in pairs(later) do if not sites[k] then table.insert(ready, t) end end
        table.sort(ready, function(p, q)                -- (level by level: a room done, not a tile here and there)
            if p.z ~= q.z then return p.z > q.z end
            if p.y ~= q.y then return p.y < q.y end
            return p.x < q.x
        end)
        for i = 1, math.min(room, #ready) do put[i] = ready[i] end
        out.back = #put
    end
    if #drop + #unmark + #put == 0 then return reject('no smoothing to set aside or to mark again') end
    if a.dry_run then return out end
    for _, t in ipairs(put) do later[tkey(t.x, t.y, t.z)] = nil end
    for _, l in ipairs({drop, unmark}) do
        for _, t in ipairs(l) do later[tkey(t.x, t.y, t.z)] = {x = t.x, y = t.y, z = t.z, k = t.k} end
    end
    if U.site_put(KEY, pack(later)) == false then return {ok = false, error = 'could not save what is set aside: nothing changed'} end
    for _, j in ipairs(drop) do
        if GAME.drop(j.job) then GAME.unmark(j.x, j.y, j.z) end
    end
    for _, t in ipairs(unmark) do GAME.unmark(t.x, t.y, t.z) end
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

FEATURE = {
    name = 'smooth',
    actions = {smooth_tidy = smooth_tidy},
    dry_ok = {'smooth_tidy'},
    sections = {smoothing = section},
}
