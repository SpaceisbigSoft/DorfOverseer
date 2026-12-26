--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-finished (0.110 3.4, brain/features/f_finished.py): a level is finished when the map says so.
--
-- The night of 24 Dec closed 162 of 323 levels with 1,242 pieces unbuilt, "fully built" or not, and nobody
-- answered for a piece any more once its level was off the list. Here each unfinished building is given its level,
-- open or closed, and each closed level what it still lacks; what the piece waits for is ai-feat-built's to say.
--
--   section finished   {mode} alone while finished_on is off, else {mode, pieces = {[id] = {level, kind, closed, sure}}, levels = {{id, kind, e, left, kinds, zone}}, closed, whole}
--                      sure: the level's own drawing has it (only such a one is ever taken off);
--                      levels: the closed ones that are not finished; zone = false: its room has no zone;
--                      closed: how many closed levels are on record, whole: of them with nothing left
--                      (0.115) at_once: as told; hours: where each piece's days go (ai-build-hours)
--   action finished_mode {on, at_once, parts}   the config's finished_on: a level's own furniture may be placed again (ai-feat-built replan);
--                      (0.115) finished_guard_at_once_on: what guards the fort is asked for in the game (ai-build-hours);
--                      finished_guard_parts_on: likewise the jobs that make its parts
--   action pieces_first {ids, any, turn}   furniture of a level whose parts are there and that nobody builds: its job done first;
--                      (0.111) any: what stands on no level too (a lever, a gate's piece, a shop on free floor), never a wall
--   action pieces_drop  {ids}   a piece the level's own drawing has and no dwarf can get to, looked at again here,
--                      taken off (never a door, a lever, a well ...); (0.111) spent: one a dwarf can get to, of the kinds a
--                      room does without (SPARE), whose parts never came

KEY = 'ai-overseer/finished'
IDS_MAX = 12
ZONED = {bedrooms = true, dining = true, temple = true, tavern = true, library = true, hospital = true, tombs = true,
         barracks = true, jail = true, archery = true, suites = true}

SPARE = {Statue = true, Cabinet = true, Box = true, Armorstand = true, Weaponrack = true, Bookcase = true}

local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function F() return reqscript('ai-feat-built') end
local function reject(why) return {ok = false, rejected = true, error = why} end

GAME = GAME or {}
GAME.buildings = function() return df.global.world.buildings.all end
GAME.find = function(id) return df.building.find(id) end
GAME.zone = function(b) return b:getType() == df.building_type.Civzone end
GAME.worker = function(j) return dfhack.job.getWorker(j) end
GAME.job = function(b)
    for _, j in ipairs(b.jobs) do if df.job_type[j.job_type] == 'ConstructBuilding' then return j end end
end
GAME.drop = function(b) return dfhack.buildings.deconstruct(b) end

function is_on() return U.site_get(KEY, {}).on == true end
local function at_once() return U.site_get(KEY, {}).at_once == true end
local function parts() return U.site_get(KEY, {}).parts == true end

-- a test of every level on record: f(b) -> {id, kind, closed} or nil. Closed ones long ago are known by
-- their outline alone; pieces between levels (gates, traps, walls) are nobody's here
local SEEN = {}                    -- one reading a tick: asked for every unfinished building
function levels_test()
    local now = U.abs_tick()
    if SEEN.at == now and SEEN.test then return SEEN.test, SEEN.rows end
    local data, rows = B().projects_read_only(), {}
    for _, p in ipairs(data.list) do
        if p.phase ~= 'cancelled' and p.phase ~= 'dig' and type(p.area) == 'table' then
            local ok, mine = pcall(B().own_build_test, p)
            table.insert(rows, {a = p.area, mine = ok and mine or nil, id = p.id, kind = p.kind, closed = p.phase == 'done' or p.phase == 'decorate'})
        end
    end
    for _, a in ipairs(type(data.old_areas) == 'table' and data.old_areas or {}) do
        table.insert(rows, {a = a, kind = a.well and 'well' or 'old level', closed = true, old = true})
    end
    local by_z = {}                  -- (2.7) hundreds of levels on record, a few on any one z
    for _, r in ipairs(rows) do
        local z = r.a.z or '?'
        by_z[z] = by_z[z] or {}
        table.insert(by_z[z], r)
    end
    rows.by_z = by_z
    local function test(b)
        for _, r in ipairs(by_z[b.z] or {}) do
            local a = r.a
            if b.z == a.z and b.x1 >= a.x1 and b.x2 <= a.x2 and b.y1 >= a.y1 and b.y2 <= a.y2 and (not r.mine or r.mine(b)) then
                return r
            end
        end
    end
    SEEN = {at = now, test = test, rows = rows}
    return test, rows
end

local SKIP = {Construction = true, Stockpile = true, Civzone = true}

-- a piece of a level the AI built (its record still there, or its outline). sure: to be taken off or placed again:
-- only one the level's own drawing has; an outline alone may hold the player's furniture
function level_piece(b, sure)
    if not is_on() then return false end
    local ok, r = pcall(function()
        if SKIP[F().kind_of(b)] then return nil end
        return (levels_test())(b)
    end)
    return ok and r ~= nil and r.kind ~= 'well' and (not sure or r.mine ~= nil)
end

LAST = LAST or nil                 -- read again once half a game day has passed (every building is walked)
function section()
    if not is_on() then return {mode = false} end
    local now = U.abs_tick()
    if not LAST or now < LAST.tick or now - LAST.tick >= 600 then LAST = {tick = now, out = read()} end
    LAST.out.at_once, LAST.out.parts = at_once(), parts()
    local ok, h = pcall(function() return reqscript('ai-build-hours').report() end)      -- (0.115)
    LAST.out.hours = ok and h or {error = tostring(h):sub(1, 120)}
    return LAST.out
end

function read()
    local test, rows = levels_test()
    local out = {mode = is_on(), pieces = {}, levels = {}, closed = 0, whole = 0}
    local left, zoned = {}, {}
    for _, b in ipairs(GAME.buildings()) do
        if GAME.zone(b) then
            for _, r in ipairs((rows.by_z or {})[b.z] or {}) do
                local a = r.a
                if b.z == a.z and b.x1 <= a.x2 and b.x2 >= a.x1 and b.y1 <= a.y2 and b.y2 >= a.y1 then zoned[r] = true end
            end
        elseif F().unfinished(b) and not SKIP[F().kind_of(b)] then
            local r = test(b)
            if r then
                out.pieces[tostring(b.id)] = {level = r.id, kind = r.kind, closed = r.closed or nil, sure = r.mine and true or nil}
                left[r] = left[r] or {n = 0, kinds = {}}
                left[r].n = left[r].n + 1
                local k = F().kind_of(b)
                left[r].kinds[k] = (left[r].kinds[k] or 0) + 1
            end
        end
    end
    local off = 0
    pcall(function() off = B().elevation_offset() end)
    for _, r in ipairs(rows) do
        if r.closed and not r.old then
            local none = ZONED[r.kind] and not zoned[r]
            out.closed = out.closed + 1
            if left[r] or none then
                table.insert(out.levels, {id = r.id, kind = r.kind, e = r.a.z + off, left = left[r] and left[r].n or 0,
                                          kinds = left[r] and left[r].kinds or nil, zone = not none})
            else out.whole = out.whole + 1 end
        end
    end
    return out
end

local function each(a, fn, sure, any)
    if type(a.ids) ~= 'table' or #a.ids == 0 then return nil, 'it needs ids' end
    local got, why = {}, nil
    for i, id in ipairs(a.ids) do
        if i > IDS_MAX then break end
        id = math.tointeger(tonumber(id))
        local b = id and GAME.find(id) or nil
        local no
        if not b then no = 'no such building'
        elseif not F().unfinished(b) then no = 'it is built'
        elseif not level_piece(b, sure) and not (any and is_on() and not SKIP[F().kind_of(b)]) then no = sure and 'no level of the AI is known to have placed it' or 'no level of the AI has it'
        else no = fn(b, got) end
        why = why or no
    end
    return got, why
end

function pieces_first(a)
    local got, why = each(a, function(b, out)
        local j = GAME.job(b)
        if not j then return 'it has no building job' end
        if j.flags.suspend then return 'its job is held up' end
        if GAME.worker(j) then return 'a dwarf is on it' end
        table.insert(out, {id = b.id, job = j})
    end, nil, a.any == true)
    if not got then return reject('pieces_first: ' .. why) end
    if #got == 0 then return reject(why or 'nothing to hurry') end
    local D = reqscript('ai-feat-donow')
    if not D.is_on() then return reject('the list of jobs done first is switched off: nobody would take the flags off again') end
    local jobs, ids = {}, {}
    for i, g in ipairs(got) do jobs[i], ids[i] = g.job, g.id end
    -- (0.117) turn: one that found no place among those done first, with a place before the orders'
    if a.turn == true then jobs, ids = {jobs[1]}, {ids[1]} end
    local r = D.want(a.guard == true and 'guard' or a.turn == true and 'pieceturn' or 'pieces', jobs, {dry = a.dry_run == true, whole = true})
    -- on: those that have their place now. (26 Dec, six new forts: of 630 asked for 310 only waited, and all counted as tried)
    local on = {}
    for i, j in ipairs(jobs) do if j.flags.do_now then table.insert(on, ids[i]) end end
    return {ok = true, ids = ids, on = on, first = r.first, waiting = r.waiting, already = r.already, dry_run = a.dry_run or nil}
end

function pieces_drop(a)
    local got, why = each(a, function(b, out)
        if (B().KEEP_KINDS or {})[F().kind_of(b)] then return 'such a piece is never taken off' end
        local j = GAME.job(b)
        if j and GAME.worker(j) or b:getBuildStage() ~= 0 then return 'it is begun' end
        if a.spent == true then
            if not SPARE[F().kind_of(b)] then return 'a room does not do without such a piece' end
        elseif not F().out_of_reach(b) then return 'a dwarf can get to it now, or it can\'t be told' end
        local id = b.id                  -- (one not begun is gone at once: `b` is not to be read after)
        if a.dry_run then table.insert(out, id) return end
        local ok, done = pcall(GAME.drop, b)
        if not ok or done == false or GAME.find(id) then return 'the game did not take it off' end
        table.insert(out, id)
    end, true)
    LAST = nil
    if not got then return reject('pieces_drop: ' .. why) end
    if #got == 0 then return reject(why or 'nothing to take off') end
    return {ok = true, dropped = got, dry_run = a.dry_run or nil}
end

function mode(a)
    if type(a.on) ~= 'boolean' then return reject('finished_mode needs on') end
    if not a.dry_run and U.site_put(KEY, {on = a.on, at_once = a.on and a.at_once == true or nil, parts = a.on and a.parts == true or nil}) ~= true then return {ok = false, error = 'could not save it with the fort'} end
    if not a.dry_run then
        LAST, SEEN = nil, {}
        -- what goes first for a level goes first no more
        if not a.on then
            for _, c in ipairs({'guard', 'parts', 'pieceturn', 'pieces'}) do pcall(function() reqscript('ai-feat-donow').want(c, {}, {whole = true}) end) end
        end
    end
    return {ok = true, on = a.on, dry_run = a.dry_run or nil}
end

FEATURE = {
    name = 'finished',
    actions = {finished_mode = mode, pieces_first = pieces_first, pieces_drop = pieces_drop},
    dry_ok = {'finished_mode', 'pieces_first', 'pieces_drop'},
    sections = {finished = section},
    ensure = function() reqscript('ai-build-hours').look({on = is_on(), at_once = at_once(), parts = parts()}) end,      -- (0.115)
    on_load = function() reqscript('ai-build-hours').forget() end,
    on_unload = function() reqscript('ai-build-hours').forget() end,
}
