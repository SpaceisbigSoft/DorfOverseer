-- (0.105.46, I6) Walks spread over several reports.
--
-- Why: the run check of 12-13 Nov had two report sections the game waited
-- for: industry (563 ms median: the ore veins near the fort, tile by tile)
-- and deep (265 ms: every cavern block's tiles, the deep hazard's blocks).
-- What they read changes slowly (a vein is uncovered a few tiles a day, a
-- cavern seen a little at a time), so one pass over the whole list need not
-- happen inside one report: each report walks a slice (a time and a count
-- budget) and keeps its place here; the section sends the last finished
-- pass's result until the next one is whole.
--
-- run(name, spec) -> result, status, done, total
--   spec.key        what the walk is of (a map key...): another key starts afresh
--   spec.now        the game tick (for ttl)
--   spec.ttl        ticks a finished result is good for (nil: until invalidated;
--                   0: a new pass each time the caller asks with none under way)
--   spec.items()    the list to walk, made when a pass starts
--   spec.init()     a new pass's accumulator
--   spec.visit(acc, item)   one item (a throw counts as an error, the walk goes on)
--   spec.finish(acc, pass)  the result from a whole pass
--   spec.max_items, spec.max_ms   the slice's budget (at least one item a call)
--   spec.whole_first   with no result yet, the first pass is walked whole
--                      (the old cost once per map: a section never sends a
--                      half-walked answer)
-- status: 'cached' (the last result, still good), 'done' (a pass finished
-- now), 'partial' (a pass under way: result is the last finished one, or
-- nil when there is none yet).
--
-- State is kept in this script's globals (DFHack keeps them between runs),
-- dropped when the map unloads. Pure Lua: no game data is read here.
--@module = true

SLICES = SLICES or {}
SLICE_MS = 40            -- a slice's default time budget (os.clock ms)

function reset(name)
    if name == nil then SLICES = {} else SLICES[name] = nil end
end

-- What a walk read is stale (an action changed it): the pass under way is
-- dropped and the next call starts a new one; the last result is still sent
-- until then.
function invalidate(name)
    local s = SLICES[name]
    if s then
        s.stale = true
        s.pass = nil
    end
end

function status(name)
    local s = SLICES[name]
    if not s then return nil end
    return {key = s.key, passes = s.passes or 0, last_tick = s.last_tick, stale = s.stale or nil,
            under_way = s.pass and {done = s.pass.i - 1, total = #s.pass.list, slices = s.pass.slices} or nil}
end

function run(name, spec)
    local s = SLICES[name]
    if s and s.key ~= spec.key then s = nil end
    if not s then
        s = {key = spec.key}
        SLICES[name] = s
    end
    local now = spec.now
    if not s.pass then
        local ttl = spec.ttl
        local good = s.last ~= nil and not s.stale and ttl ~= 0
            and (ttl == nil or (type(now) == 'number' and type(s.last_tick) == 'number'
                                and now >= s.last_tick and now - s.last_tick < ttl))
        if good then return s.last, 'cached', 0, 0 end
        s.pass = {list = spec.items() or {}, i = 1, acc = spec.init(), started = now, slices = 0}
        s.stale = nil
    end
    local p = s.pass
    local whole = spec.whole_first and s.last == nil
    local max_n = spec.max_items or math.huge
    local max_ms = spec.max_ms or SLICE_MS
    local clock = os.clock
    local t0 = clock()
    local n = 0
    local list, visit, acc = p.list, spec.visit, p.acc
    p.slices = p.slices + 1
    while p.i <= #list do
        if not whole and n > 0 and (n >= max_n or (clock() - t0) * 1000 >= max_ms) then break end
        local ok, err = pcall(visit, acc, list[p.i])
        if not ok then
            p.errors = (p.errors or 0) + 1
            p.err = p.err or tostring(err)
        end
        p.i = p.i + 1
        n = n + 1
    end
    if p.i > #list then
        local r = spec.finish and spec.finish(acc, p) or acc
        s.last, s.last_tick, s.pass = r, now, nil
        s.passes = (s.passes or 0) + 1
        s.last_slices, s.last_errors = p.slices, p.errors
        return r, 'done', #list, #list
    end
    return s.last, 'partial', p.i - 1, #list
end

-- == (0.109 w2) A search spread over several calls ==
--
-- run() above walks a list. A search that goes deep (a site, a way through the rock, a trial of the water) is
-- a coroutine instead, as the staircase's survey is: hunt() gives it HUNT_MS of a call and frame_ms() of
-- each frame between two calls, so the game never stands still for it, and its answer is the one it would
-- have given in one go (no deadline cuts it short).
--
-- hunt(name, spec) -> 'done', the search's own results... | 'looking', seconds | 'changed' | 'late'
--   spec.fn(breath)   the search; calls breath() inside its loops (breath(true): that round was a long one).
--                     breath() is true when it has just come back from a pause: what the game renumbers
--                     meanwhile (walking areas) is to be asked again. No pause inside a pcall or a sort.
--                     Without hunts (HUNT_ON false) it is called whole, with nil: its old deadlines hold
--   spec.key          what is looked for: another key begins afresh
--   spec.now          the game tick: a search begun after it (an older save), or HUNT_DAYS before, is dropped
--   spec.enter/leave  before and after each slice: this search's own globals put in place and taken out
--   spec.check(...)   the results of a search that paused, against the ground as it is now; false: it is
--                     begun again, HUNT_AGAIN times, then 'changed'
-- 'late': HUNT_MOST_S of work and no answer: given up. 'done', 'changed' and 'late' end the search: the next
-- call begins a new one. It reads only.
HUNT_ON = true
HUNT_MS = 120
HUNT_FRAME_MS = 12        -- of a frame at most
-- (0.109 pauses) At 100 FPS a frame is 10 ms: 12 ms of each would halve the game's speed for as long as a search
-- lasts. A search takes HUNT_SHARE of what the game itself needed for the frame (its own time and its wait for the
-- cap: from the end of the last slice to this one), HUNT_FRAME_MIN_MS at least and HUNT_FRAME_MS at most: a fifth
-- slower at the worst. A paused game takes the whole HUNT_FRAME_MS. After HUNT_GENTLE_FRAMES (half of
-- HUNT_DAYS) too, so that a long search still gets its HUNT_MOST_S before it is dropped as too old: the
-- share changes when an answer comes, never which.
HUNT_GENTLE_ON = true
HUNT_SHARE = 0.25
HUNT_FRAME_MIN_MS = 2
HUNT_GENTLE_FRAMES = 7 * 1200
HUNT_MOST_S = 120
HUNT_DAYS = 14
HUNT_AGAIN = 2
HUNTS = HUNTS or {}
-- (0.117 speed) each search's seconds of work since the map was loaded, in calls and frames together (perf.jsonl `hunts`):
-- game 7's cistern search had 120 s of the frames, and no timer showed it
HUNT_SPENT = HUNT_SPENT or {}

local function hunt_begin(h)
    h.done, h.used, h.slices, h.frames = nil, 0, 0, 0
    local n = 0
    local function breath(long)
        n = n + 1
        if not long and n < 16 then return false end
        n = 0
        if os.clock() < h.stop then return false end
        coroutine.yield()
        return true
    end
    h.co = coroutine.create(function() return h.fn(breath) end)
end

local function hunt_slice(h, ms)
    local t0 = os.clock()
    h.stop, h.slices = t0 + ms / 1000, h.slices + 1
    if h.enter then h.enter() end
    local r = table.pack(coroutine.resume(h.co))
    if h.leave then h.leave() end
    local took = os.clock() - t0
    h.used = h.used + took
    if h.name then HUNT_SPENT[h.name] = (HUNT_SPENT[h.name] or 0) + took end
    if coroutine.status(h.co) == 'dead' then h.done = r
    elseif h.used > HUNT_MOST_S then h.late = true end
    return h.done ~= nil or h.late == true
end

-- ms of this frame for search h; gap: ms since the last slice ended (nil: not known)
function frame_ms(h, gap, paused)
    if not HUNT_GENTLE_ON or paused or (h.frames or 0) > HUNT_GENTLE_FRAMES then return HUNT_FRAME_MS end
    return math.max(HUNT_FRAME_MIN_MS, math.min(HUNT_FRAME_MS, (gap or 0) * HUNT_SHARE))
end

local function game_paused()
    local ok, p = pcall(function() return df.global.pause_state end)
    return ok and p == true
end

-- between calls: one search a frame, in turn, until none is under way
HUNT_TIMER = HUNT_TIMER or nil
local beat_end = nil          -- os.clock at the end of the last frame's slice
local function hunt_beat()
    HUNT_TIMER = nil
    local gap = beat_end and (os.clock() - beat_end) * 1000
    beat_end = nil
    if dfhack.isMapLoaded and not dfhack.isMapLoaded() then HUNTS = {} return end
    local next_, left = nil, 0
    for _, h in pairs(HUNTS) do
        if not h.done and not h.late then
            left = left + 1
            h.frames = (h.frames or 0) + 1
            if not next_ or (h.turn or 0) < (next_.turn or 0) then next_ = h end
        end
    end
    if not next_ then return end
    next_.turn = (next_.turn or 0) + 1
    if hunt_slice(next_, frame_ms(next_, gap, game_paused())) then left = left - 1 end
    if left > 0 then
        beat_end = os.clock()
        HUNT_TIMER = dfhack.timeout(1, 'frames', hunt_beat)
    end
end

function hunt(name, spec)
    if not HUNT_ON then
        if spec.enter then spec.enter() end
        local r = table.pack(pcall(spec.fn))
        if spec.leave then spec.leave() end
        if not r[1] then error(r[2], 0) end
        return 'done', table.unpack(r, 2, r.n)
    end
    local h, now = HUNTS[name], tonumber(spec.now) or 0
    if h and (h.key ~= spec.key or now < h.at or now - h.at > HUNT_DAYS * 1200) then h = nil end
    if not h then
        h = {name = name, key = spec.key, at = now, fn = spec.fn, enter = spec.enter, leave = spec.leave, again = 0}
        HUNTS[name] = h
        hunt_begin(h)
    end
    if not h.done and not h.late then hunt_slice(h, HUNT_MS) end
    if h.done then
        local r = h.done
        if not r[1] then HUNTS[name] = nil; error(r[2], 0) end
        if h.slices == 1 or not spec.check or spec.check(table.unpack(r, 2, r.n)) then
            HUNTS[name] = nil
            return 'done', table.unpack(r, 2, r.n)
        end
        h.again = h.again + 1
        if h.again > HUNT_AGAIN then HUNTS[name] = nil return 'changed' end
        h.fn, h.enter, h.leave, h.at = spec.fn, spec.enter, spec.leave, now
        hunt_begin(h)
    elseif h.late then
        HUNTS[name] = nil
        return 'late'
    end
    if not HUNT_TIMER and dfhack and dfhack.timeout then HUNT_TIMER = dfhack.timeout(1, 'frames', hunt_beat) end
    return 'looking', h.used
end

-- Does the ground at `cells` and round them (up and down too) still look as the search saw it? seen(x, y, z):
-- the tile it read, or nil (never looked at); read(x, y, z): the tile now.
local GROUND = {'shape', 'liquid', 'magma', 'aquifer', 'feature', 'outside', 'building', 'designated'}
function same_ground(cells, seen, read)
    local done = {}
    for _, c in ipairs(cells) do
        for dx = -1, 1 do for dy = -1, 1 do for dz = -1, 1 do
            local x, y, z = c.x + dx, c.y + dy, c.z + dz
            local k = x + y * 4096 + z * 16777216
            local was = not done[k] and seen(x, y, z)
            done[k] = true
            if was then
                local t = read(x, y, z)
                if not t then return false end
                for _, f in ipairs(GROUND) do if (was[f] or false) ~= (t[f] or false) then return false end end
            end
        end end end
    end
    return true
end

-- (a new map: every walk starts afresh)
if dfhack and dfhack.onStateChange then
    pcall(function()
        dfhack.onStateChange['ai-slices'] = function(sc)
            if sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then SLICES, HUNTS, HUNT_TIMER, HUNT_SPENT = {}, {}, nil, {} end
        end
    end)
end
