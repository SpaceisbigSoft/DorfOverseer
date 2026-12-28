-- ai-cavern-news (0.116): has a new way between the fort and a cavern opened since the last survey?
--
-- ai-cavern-ways walks every block of the cavern's levels, and that is dear (some ten reports of 60 ms). So its survey is
-- kept a week, and 28 days while a well's shaft says "not shut" anyway: a second way opened meanwhile went unnamed that long.
-- Between two surveys this looks, at each report and for a few ms:
--   * joined: can one now walk from the fort (where most citizens stand) into one of the cavern's larger walk areas, and
--     could not before? Two tiles of each are asked their walk group. That is a new way whatever opened it (dug, mined out,
--     a wall taken down or fallen in, water gone, a door broken), but not where it is, nor one behind a locked door or a
--     flier's hole, nor a second way beside one that joins them already;
--   * the blocks with something of the fort's side in them (floor, stair, constructed wall, flooded tunnel) and those a dig
--     from there would come out in, and the blocks of the dig and take-down jobs of now: which of their tiles can be
--     walked; at every third look, and beside a job of now or just gone, which are no rock too (a wall gone in deep
--     water or over a drop). A block that changed is walked again alone, with the survey's own eyes, and a way found
--     there is named at once; a block where the fort is new brings its neighbours along, so a tunnel is followed;
--   * a pocket beside the cavern the fort did not reach at the survey: does it now?
-- Only `joined`, with no such way found, asks for a whole survey sooner, HOLD after the last one ended; one that
-- found nothing new doubles the hold (up to REST: a door that opens and shuts all day), one that did sets it back.
-- It opens and shuts nothing. No DFHack event is used: DFHack's own job and building events go through all jobs and all
-- buildings at each beat, and a dug tile has none.
--
--   begin(main)                   the watch of a new pass, filled by the walk (ring, caves)
--   ring(W, bx, by, z, x0..y1, p, still)   the fort's side of a block: it and the blocks a dig from it may come out in
--   ready(S, p, was, t)           the pass is whole
--   look(d, S, t)                 a report's look; true: survey now
--   words(S)                      what it did, for the report
--@ module = true

LOOK_S = 0.005             -- a report's blocks (the rest next time: a round of 300 takes some reports)
HOLD = 3 * 1200            -- from a survey's end to one a sign asks for
HOLD_MAX = 28 * 1200
BLOCKS_MAX = 900
ROCK_EVERY = 3             -- a block's looks from one at its rock to the next (it costs as much again)
CAVES_MAX = 12             -- the cavern's largest walk areas
local DIG_JOBS = {'Dig', 'DigChannel', 'CarveRamp', 'CarveUpwardStaircase', 'CarveDownwardStaircase', 'CarveUpDownStaircase',
                  'RemoveStairs', 'RemoveConstruction', 'DestroyBuilding'}

local function WAYS() return reqscript('ai-cavern-ways') end
local function bkey(bx, by, z) return (z * 4096 + by) * 4096 + bx end

function begin(main)
    return {main = main, caves = {}, counting = true, by = {}, list = {}, due = {}, n = 0, at = 0, looks = 0, walked = 0, found = 0,
            unread = {}}               -- unread: {[block] = true}, changed and not read whole since (no "shut" while one stands)
end

-- a block and the box of it (lx0..lx1, ly0..ly1) to be watched. {bx, by, z, mark, x0, x1, y0, y1}; mark false: to be
-- walked at the next look, for the box is new and the walk may have gone by before a change
local function add(W, bx, by, z, x0, x1, y0, y1)
    local k = bkey(bx, by, z)
    local b = W.by[k]
    if b then b.hot = 2 end                              -- (its rock looked at now and, the job done, once more)
    if not b then
        if W.n >= BLOCKS_MAX then W.full = true return end
        b = {bx, by, z, false, x0, x1, y0, y1, turn = k % ROCK_EVERY}
        W.n = W.n + 1
        W.by[k], W.list[W.n] = b, b
    elseif x0 >= b[5] and x1 <= b[6] and y0 >= b[7] and y1 <= b[8] then return
    else
        b[4], b[5], b[6], b[7], b[8] = false, math.min(b[5], x0), math.max(b[6], x1), math.min(b[7], y0), math.max(b[8], y1)
    end
    if not b.none and not b.due then b.due = true; W.due[#W.due + 1] = b end
end

-- the fort's side of a block lies in x0..x1, y0..y1 of it: a dig from there comes out at most a tile outside, a level up or down
function ring(W, bx, by, z, x0, x1, y0, y1, p, still)
    x0, x1, y0, y1 = x0 - 1, x1 + 1, y0 - 1, y1 + 1
    for dx = x0 < 0 and -1 or 0, x1 > 15 and 1 or 0 do
        for dy = y0 < 0 and -1 or 0, y1 > 15 and 1 or 0 do
            for k = z - 1, z + 1 do
                local i, j = bx + dx, by + dy
                if i >= 0 and j >= 0 and i < p.nx and j < p.ny and k >= p.z1 and k <= p.z2 and not still(i, j, k) then
                    add(W, i, j, k, math.max(0, x0 - dx * 16), math.min(15, x1 - dx * 16), math.max(0, y0 - dy * 16), math.min(15, y1 - dy * 16))
                end
            end
        end
    end
end

-- A slice of the pass is over and the game has stood still since it began: the marks of the blocks walked in it, or to be
-- walked yet, are true ones. (from: the slice's first block; one walked in an earlier slice stays due)
function settle(W, bx, by, z)
    local from, keep = bkey(bx, by, z), {}
    for _, b in ipairs(W.due) do
        if bkey(b[1], b[2], b[3]) >= from then b[4], b.rock, b.due = mark_of(b), rock_of(b), nil
        else keep[#keep + 1] = b end
    end
    W.due = keep
end

-- == Reading (tests replace these) ==

function group(x, y, z)
    local g = dfhack.maps.getWalkableGroup(xyz2pos(x, y, z))
    return g and g ~= 0 and g or nil
end

-- which tiles of a block's box can be walked, as one number
function mark_of(b)
    local m = dfhack.maps.getTileBlock(b[1] * 16, b[2] * 16, b[3])
    if not m then return 0 end
    local h, w = 1, m.walkable
    for lx = b[5], b[6] do
        local row = w[lx]
        for ly = b[7], b[8] do
            if row[ly] ~= 0 then h = h * 1000003 + lx * 16 + ly + 1 end
        end
    end
    return h
end

-- which are no rock: a wall gone in deep water or over open air leaves a tile that can't be walked either
function rock_of(b)
    local m = dfhack.maps.getTileBlock(b[1] * 16, b[2] * 16, b[3])
    if not m then return 0 end
    local h, tts, Y = 1, m.tiletype, WAYS()
    local open = Y.NO_ROCK
    for lx = b[5], b[6] do
        local row = tts[lx]
        for ly = b[7], b[8] do
            local tt = row[ly]
            local v = open[tt]
            if v == nil then v = Y.no_rock(tt) end
            if v then h = h * 1000003 + lx * 16 + ly + 1 end
        end
    end
    return h
end

local KIND = nil
function each_dig(fn)
    if not KIND then
        KIND = {}
        for _, n in ipairs(DIG_JOBS) do local v = df.job_type[n]; if v then KIND[v] = true end end
    end
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        link = link.next
        if j and KIND[j.job_type] then local p = j.pos; fn(p.x, p.y, p.z) end
    end
end

-- == The look ==

function ready(S, p, was, t)
    local W, D = p.news, S.done
    local top = {}
    for g, c in pairs(W.caves) do c.joined = g == W.main; top[#top + 1] = c end
    table.sort(top, function(a, b)
        if a.n ~= b.n then return a.n > b.n end
        return bkey(a.x, a.y, a.z) < bkey(b.x, b.y, b.z)
    end)
    while #top > CAVES_MAX do top[#top] = nil end
    W.caves, W.counting, D.ended = top, nil, t
    if p.sign and was then
        local has, new = {}, false
        for _, c in ipairs(was.contacts) do has[bkey(c.x, c.y, c.z)] = true end
        for _, c in ipairs(D.contacts) do new = new or not has[bkey(c.x, c.y, c.z)] end
        S.hold = new and HOLD or math.min((S.hold or HOLD) * 2, HOLD_MAX)
    end
end

-- (0.116e) the blocks walked in this look are to be walked again: a tile of them was not read, or the look broke off
local function again(W)
    for _, b in ipairs(W.seen or {}) do b[4], b.none, W.unread[bkey(b[1], b[2], b[3])] = false, nil, true end
end

local function look_now(d, S, t)
    local D, W = S.done, S.done.watch
    local Y = WAYS()
    local groups, n, main = Y.fort_groups()
    if n == 0 then return end
    D.groups, D.groups_at = groups, t                                    -- (DF numbers its walk areas anew: the survey's own numbers grow old)
    local found, had = 0, #D.contacts
    for i = #D.pockets, 1, -1 do
        local c = D.pockets[i]
        local g = group(c.x, c.y, c.z)
        if g and groups[g] then table.remove(D.pockets, i); found = found + Y.add_ways(D, {c}) end
    end
    local joined
    for _, c in ipairs(W.caves) do
        local j = main ~= nil and (group(c.x, c.y, c.z) == main or c.x2 ~= nil and group(c.x2, c.y2, c.z2) == main)
        if j and not c.joined then joined = c end
        c.joined = j
    end
    if joined and not S.sign then S.sign = {joined = true, x = joined.x, y = joined.y, z = joined.z, tick = t} end
    -- the blocks: those of the jobs of now first, then in turn
    local function never() return false end
    each_dig(function(x, y, z)
        if z >= D.z1 - 1 and z <= D.z2 + 1 then
            local lx, ly = x % 16, y % 16
            ring(W, x // 16, y // 16, z, lx, lx, ly, ly, D, never)
        end
    end)
    local t0, block, finish, seen = os.clock(), nil, nil, {}
    W.seen = seen
    local function one(b)
        if b.none then return end
        W.looks = W.looks + 1
        if b[4] and mark_of(b) == b[4] then
            b.turn, b.hot = b.turn + 1, (b.hot or 0) - 1
            if b.turn < ROCK_EVERY and b.hot < 0 then return end
            b.turn = 0
            if rock_of(b) == b.rock then return end
        end
        W.walked = W.walked + 1
        if not block then block, finish = Y.part(d, S, groups) end
        seen[#seen + 1] = b
        local whole, none = block(b[1], b[2], b[3])
        b.none = none                                    -- (DF gives no cavern to it or a block beside it, ever)
        b[4], b.rock = whole and mark_of(b), rock_of(b)
        W.unread[bkey(b[1], b[2], b[3])] = not whole or nil
    end
    local function over() return os.clock() - t0 >= LOOK_S end
    local function dues()                                -- a tunnel just seen is followed at once
        while #W.due > 0 do
            local b = table.remove(W.due)
            one(b)                                       -- (its own box may grow in it: seen whole just now, not due again)
            b.due = nil
            if over() then return true end
        end
    end
    if not dues() then
        for _ = 1, W.n do
            W.at = W.at % W.n + 1
            one(W.list[W.at])
            if W.at == W.n then W.round = t end
            if over() or dues() then break end
        end
    end
    if finish then
        local n, whole = finish()
        found = found + n
        if not whole then again(W) end
    end
    if found > 0 then
        W.found = W.found + found
        S.hold = nil
        -- named: nothing more to ask a whole survey for. (r4) One that explains the join: walked from the fort, no drop, no water
        for i = had + 1, #D.contacts do
            local c = D.contacts[i]
            if not c.air and main and group(c.x, c.y, c.z) == main then S.sign = nil end
        end
    end
end

function look(d, S, t)
    local W = S.done.watch
    if W.tick ~= t then
        W.tick = t
        local ok, err = pcall(look_now, d, S, t)
        W.error = not ok and tostring(err):sub(1, 120) or nil
        if not ok then again(W) end
        W.seen = nil
    end
    return S.sign ~= nil and t - (S.done.ended or S.done.at) >= (S.hold or HOLD)
end

function words(S)
    local W = S.done.watch
    return {blocks = W.n, looks = W.looks, walked = W.walked, found = W.found, full = W.full, error = W.error, round = W.round,
            sign = S.sign and S.sign.tick or nil, hold_days = S.hold and S.hold // 1200 or nil}
end
