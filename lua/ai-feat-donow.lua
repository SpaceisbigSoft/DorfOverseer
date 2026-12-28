--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-donow (0.109): the one place that sets DF's "do now" on a job (job.flags.do_now, DO_ME_NOW).
--
-- The flag is one bit, no rank: DF gives such a job out before those without it, and DFHack's
-- `prioritize` warns that with too many of them every other job is left lying, the very thing the
-- flag is for. Seven rules set it, each with its own count or none, and nobody ever took it off:
-- in a fort of 11 all the brews, three cells, the axes and two orders could be "first" at once.
-- So a rule asks here, want(class, jobs), and here is kept:
--
--   a ledger   job id -> its class, when asked, until when; in the save, as the flags are
--   a ceiling  half the dwarves who can take work for what keeps the fort alive (rank 1-4), a
--              quarter for the rest, those included; asked beyond it waits its turn
--   an order   CLASSES' ranks; one marked STALE_DAYS that nobody took goes behind all that aren't
--   an end     the job gone, its class's reason gone (`still`), no longer among those asked for
--              (`whole`), or its lease run out: the flag comes off. The rule asks again if it must
--
-- A flag the player (or DFHack) set is never counted, taken off or put back. A dig level's
-- priority (prioritize_dig, d1..d7) is not this flag: it orders the miners' tiles among themselves.
--
--   section do_now       {on, waiting, cap, cap_rest, workers, classes = {class = {on, waiting}}, others, off}
--   action donow_mode    {on, place, rivals}: the config's orders_donow_on (off: as before, every flag asked for is set),
--                        orders_first_place_on (a marked shop job also stands first in its shop's list: ai-shop-first)
--                        and orders_first_rivals_on (other shops' jobs for the same hands suspended for half a day)
-- `ensure` settles it every DOG_FRAMES (ai-bridge-features), so no bridge call is needed for an end.

KEY = 'ai-overseer/do-now'
DAY = 1200
CLASSES = {                       -- rank: 1 first; days: the lease from the last time it was asked for
    water   = {rank = 1, days = 3},      -- the brews while drink is short
    wounded = {rank = 1.5, days = 1},    -- (0.110) a bleeding dwarf carried in and tended (ai-wounded)
    cells   = {rank = 2, days = 2},      -- the walled cells of the were-cursed (asked at every look)
    holes   = {rank = 2.5, days = 2},    -- (0.113) the wall in a hole the enemy dug (ai-defence-breach)
    gates   = {rank = 3, days = 2},      -- the pull of a gate's lever
    levers  = {rank = 4.1, days = 14},   -- (0.118) an AI lever's link, the pull of a work's lever that a dwarf must make; (0.119) a piece the whole work waits for (work_piece)
    weapons = {rank = 4, days = 3},      -- the soldiers' weapons, armour and shields in a danger
    fallen  = {rank = 4.5, days = 1},    -- (0.110) one who can't walk and doesn't bleed, carried in (ai-wounded)
    guard   = {rank = 4.2, days = 14},   -- (0.114) a gate's piece, a lever, a trap, a siege engine with its parts there (ai-feat-finished guard)
    parts   = {rank = 4.3, days = 3},    -- (0.115) the mechanism, cover or thrower part such a piece waits for, at its bench (ai-build-hours)
    moods   = {rank = 5, days = 7},      -- what a strange mood waits for
    shops   = {rank = 5, days = 14},     -- a workshop for the moods
    ponds   = {rank = 4.4, days = 1},    -- (0.115) the bucket that fills a winter cistern (ai-feat-water)
    food    = {rank = 5.5, days = 7},    -- (0.109.1) meals and drink while short (f_orders): before the walls
    dead    = {rank = 6, days = 14},     -- a memorial's slab
    bodies  = {rank = 6, days = 2},      -- (0.110) the dead and rotten food indoors, out to the dump (ai-bodies)
    pieces  = {rank = 7, days = 14},     -- (0.110) a level's furniture with its parts there that nobody comes to build
    pieceturn = {rank = 6.5, days = 3},  -- (0.117) one of those that found no such place, once in three days: before the orders
    posts   = {rank = 6, days = 14},     -- (0.109.1) the archers' fortifications: one tile among thousands to be smoothed
    orders  = {rank = 7, days = 14},     -- a needed order's job that stood at its bench
    library = {rank = 8, days = 14, spare = true},     -- (0.109.1) only places nobody else wants; none while the ledger is off: paper and books carried to the library (ai-paper library_first)
    stance  = {rank = 9, days = 3, spare = true},      -- (0.110 7.4) the ruler's season: his own small orders (ai-feat-ruler-stance)
    halls   = {rank = 9, days = 1, spare = true},      -- (0.118) the next tiles of the hall in hand, one a dwarf of its crew (ai-feat-showhalls)
    renewal = {rank = 9, days = 3, spare = true},      -- (0.110 9.1) an old field or shop taken down at last (ai-feat-renewal)
    refuge  = {rank = 6, days = 2},      -- (0.112) the refuge's drink and meals (ai-defence-audit fill)
    traps   = {rank = 8, days = 3, spare = true},      -- (0.112) a sprung trap loaded or cleaned at last (ai-defence-audit)
    digs    = {rank = 8, days = 3, spare = true},      -- (0.114) two tiles of a dig nobody touched for weeks (ai-dig-stale)
    digturn = {rank = 6.5, days = 3},    -- (0.116) one tile of a dig that found no such place, once in three days: before the orders
    mansion = {rank = 8, days = 3, spare = true},      -- (0.118) the bed, door, table or chair of a home being made larger that nobody touched for a week (ai-feat-mansions)
    stores  = {rank = 8, days = 14, spare = true},     -- (0.109.2) likewise: what a hospital, tavern, temple or display was promised (ai-carry)
}
PIECES = {pieces = true, pieceturn = true}
VITAL = 4                         -- ranks up to this one may take the whole ceiling
VITAL_MAX, REST_MAX = 20, 10
WORKERS_UNREAD = 8
STALE_DAYS = 3
AGAIN_TICKS = 600                 -- one taken off for another isn't put back sooner (never for the vital)

local U = reqscript('ai-util')

local function reject(why) return {ok = false, rejected = true, error = why} end

-- --- what is asked of the game (tests replace these) ---------------------------------
GAME = GAME or {}
GAME.tick = function() return U.abs_tick() end
GAME.halted = function() return reqscript('ai-status').is_halted() == true end
GAME.worker = function(j) return dfhack.job.getWorker(j) end
-- every job of the fort by its id
GAME.jobs = function()
    local by, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j then by[tostring(j.id)] = j end
        link = link.next
    end
    return by
end
-- the grown, sane, unhurt dwarves of no squad: who can take a job
GAME.workers = function()
    local n = 0
    for _, u in ipairs(U.citizens(true)) do
        local ok, can = pcall(function()
            return dfhack.units.isAdult(u) and u.mood == -1 and u.military.squad_id == -1
                and not u.flags1.caged and not u.flags1.chained
                and not (u.health and u.health.flags.needs_healthcare)
        end)
        if not ok or can then n = n + 1 end
    end
    return n
end
GAME.moody = function()
    for _, u in ipairs(U.citizens(true, true)) do
        if u.mood >= 0 and u.mood <= df.mood_type.Fell then return true end
    end
    return false
end

-- a class's reason that can be read here: false when it has passed (an error, nil: it stands)
STILL = {moods = function() return GAME.moody() end}

-- --- the ledger ----------------------------------------------------------------------

local function load_state()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    d.jobs = type(d.jobs) == 'table' and d.jobs or {}
    return d
end

local function empty(d) return next(d.jobs) == nil and next(d.rivals or {}) == nil end

local function rank(e) return (CLASSES[e.c] or CLASSES.orders).rank end

-- {the vital's ceiling, the rest's}, from the workers counted at most once a day (sooner when half are gone)
local function ceilings(d, t)
    local ok, n = pcall(GAME.workers)
    n = ok and tonumber(n) or d.workers or WORKERS_UNREAD
    if not d.workers or not d.counted or t < d.counted or t - d.counted >= DAY or n * 2 <= d.workers then
        d.workers, d.counted = n, t
    end
    local function part(k, most) return math.max(1, math.min(most, math.ceil(d.workers / k))) end
    return part(2, VITAL_MAX), part(4, REST_MAX)
end

MOVED = MOVED or 0                -- jobs moved to the front of their shop's list, since the script was loaded
OFF = OFF or {}                   -- why -> how many flags came off, since the script was loaded
OTHERS = OTHERS or nil            -- flags in the fort that are not ours, at the last look

-- The flags as the ledger says. by: job id -> job, or nil (read here). Returns false when the
-- jobs can't be read or the record not saved: then nothing new is marked.
local function settle_state(d, t, extra)
    local okj, by = pcall(GAME.jobs)
    if not okj then return false end
    for id, j in pairs(extra or {}) do by[id] = by[id] or j end
    local halted = select(2, pcall(GAME.halted)) == true
    local passed, take_off, rows = {}, {}, {}
    local function drop(id, e, why)
        if e.on and by[id] then take_off[id] = why end
        d.jobs[id] = nil
    end
    for _, id in ipairs((function() local l = {} for id in pairs(d.jobs) do table.insert(l, id) end return l end)()) do
        local e, j = d.jobs[id], by[id]
        if passed[e.c] == nil then
            local ok, v = pcall(STILL[e.c] or function() return true end)
            passed[e.c] = ok and v == false
        end
        if not j then drop(id, e)
        elseif halted then drop(id, e, 'halted')
        elseif passed[e.c] then drop(id, e, 'reason passed')
        elseif t >= e.till or t < e.at then drop(id, e, 'lease over')
        else
            if e.on and not j.flags.do_now then e.on, e.hands = nil, true end   -- (the player took it off: his word)
            local okw, w = pcall(GAME.worker, j)
            local worked = okw and w ~= nil and w ~= false
            if worked then e.stale, e.since = nil, e.on and t or nil
            elseif e.on and t - (e.since or t) >= STALE_DAYS * DAY then e.stale = true end
            if not e.hands and not j.flags.suspend then
                table.insert(rows, {id = id, e = e, n = tonumber(id) or 0, r = rank(e)})
            elseif e.on then e.on, e.since = nil, nil; take_off[id] = 'suspended' end
        end
    end
    table.sort(rows, function(a, b)
        local x, y = a.e, b.e
        -- (0.109.1) before `stale`: a new three every other day are never stale, and took a mood's places
        local p, q = (CLASSES[x.c] or {}).spare or false, (CLASSES[y.c] or {}).spare or false
        if p ~= q then return q end
        if (x.stale or false) ~= (y.stale or false) then return not x.stale end
        if a.r ~= b.r then return a.r < b.r end
        -- (0.110) among the bleeding (alone at their rank) the emptiest of blood first, whoever was marked before
        if x.c == 'wounded' and y.c == 'wounded' and (x.o or 0) ~= (y.o or 0) then return (x.o or 0) < (y.o or 0) end
        if (x.on or false) ~= (y.on or false) then return x.on == true end
        if (x.o or 0) ~= (y.o or 0) then return (x.o or 0) < (y.o or 0) end
        return a.n < b.n
    end)
    local n, put_on = 0, {}
    if #rows > 0 then
        local vital, rest = ceilings(d, t)
        -- (0.115) a row of traps took every place of the rest, the short meals and drink behind it: half of them, while such wait
        local guards, share, fed, hungry = 0, rest, false, false
        for _, w in ipairs(rows) do
            local e = w.e
            if e.c == 'food' then
                share = math.max(1, rest // 2)
                hungry = hungry or not e.stale and (e.on or not e.off_at or t - e.off_at >= AGAIN_TICKS)
            end
        end
        -- (0.118y) One of the rest's places is kept for a level's furniture while some waits. 26 and 27 Dec, 25 forts: a piece done first
        -- stood within one or two days (545 looked for); of 1,860 asked for 700 got a place, behind the orders' jobs and the
        -- cisterns' buckets, and one a turn in three days made a level of 24 pieces last two months. Never the last place; of two
        -- places none while a life hangs on what waits (food, a mood, one who can't walk)
        local kept, pressed = 0, hungry
        for _, w in ipairs(rows) do
            local e = w.e
            if PIECES[e.c] and not e.stale and (e.on or not e.off_at or t - e.off_at >= AGAIN_TICKS) then kept = kept + 1 end
            if (e.c == 'moods' or e.c == 'fallen') and not e.stale then pressed = true end
        end
        kept = rest >= (pressed and 3 or 2) and math.min(kept, math.max(1, rest // 4)) or 0
        for _, w in ipairs(rows) do
            local e = w.e
            local room = n < (w.r <= VITAL and vital or PIECES[e.c] and rest or rest - kept)
            if room and not e.on and w.r > VITAL and e.off_at and t - e.off_at < AGAIN_TICKS then room = false end
            if room and e.c == 'food' then fed = true end
            if room and (e.c == 'guard' or e.c == 'parts') then           -- (last: one still resting takes no place of the half)
                -- (and the last free place is the food's, whatever went before both, unless nobody would have it)
                room = guards < share and (fed or not hungry or n + 1 < rest)
                if room then guards = guards + 1 end
            end
            if room then
                n = n + 1
                if PIECES[e.c] and kept > 0 then kept = kept - 1 end
                if not e.on then e.on, e.since, put_on[w.id] = true, t, e end
            elseif e.on then
                e.on, e.since, e.off_at = nil, nil, t
                take_off[w.id] = 'others first'
            end
        end
    end
    -- a shop's job is taken from the front of its list only: ai-shop-first (orders_first_place_on)
    local marked, hold, free = {}, {}, {}
    for _, w in ipairs(rows) do
        w.j = by[w.id]
        if w.e.on then table.insert(marked, w) end
    end
    local oks, SF = pcall(reqscript, 'ai-shop-first')
    SF = oks and SF.front and SF or nil
    if SF then
        local okr, h, f = pcall(SF.rivals, d, t, by, marked, d.place ~= false and d.rivals_on == true)
        if okr then hold, free = h, f end
    end
    if U.site_put(KEY, d) == false then return false end      -- (no record, no change: tried again at the next look)
    for _, j in ipairs(hold) do j.flags.suspend = true end
    for _, j in ipairs(free) do j.flags.suspend = false end
    for id, why in pairs(take_off) do
        by[id].flags.do_now = false
        OFF[why] = (OFF[why] or 0) + 1
    end
    for id in pairs(put_on) do by[id].flags.do_now = true end
    if SF and d.place ~= false then
        local jobs = {}
        for _, w in ipairs(marked) do table.insert(jobs, w.j) end
        MOVED = MOVED + SF.front(jobs)
    end
    OTHERS = 0
    for id, j in pairs(by) do
        if j.flags and j.flags.do_now and not (d.jobs[id] and d.jobs[id].on) then OTHERS = OTHERS + 1 end
    end
    return true
end

-- The ledger looked over: ends found, waiting ones moved up. Safe at any time.
function settle()
    local d = load_state()
    if empty(d) then return true end
    return settle_state(d, GAME.tick())
end

-- These jobs before other work, for `class`, the most pressing first in the list.
-- o.whole: they are all the class wants now (any other of it comes off); o.dry: nothing is changed.
-- {first = marked now (dry: to be asked for), waiting = asked for and waiting its turn, already}
function want(class, jobs, o)
    local C = CLASSES[class] or error('ai-feat-donow: no class ' .. tostring(class))
    o = o or {}
    local d, t = load_state(), GAME.tick()
    local out, fresh, extra, named = {first = 0, waiting = 0, already = 0}, {}, {}, {}
    if d.off and C.spare then return out end               -- (no record: nobody would take the flags off)
    for i, j in ipairs(jobs) do
        local id = j.id ~= nil and tostring(j.id) or nil
        local e = id and d.jobs[id]
        if e then
            named[id] = true
            out.already = out.already + 1
            if C.rank < rank(e) then e.c = class end
            if e.c == class then e.till, e.o = math.max(e.till, t + C.days * DAY), i end
        elseif j.flags.do_now then out.already = out.already + 1          -- (the player's own, or DFHack's)
        elseif d.off or not id then
            out.first = out.first + 1
            if not o.dry then j.flags.do_now = true end
        else
            named[id], extra[id] = true, j
            table.insert(fresh, id)
            d.jobs[id] = {c = class, at = t, till = t + C.days * DAY, o = i}
        end
    end
    if o.dry then out.first = out.first + #fresh return out end
    local over = false
    if o.whole then
        for id, e in pairs(d.jobs) do
            if e.c == class and not named[id] then e.till, over = t, true end
        end
    end
    if not over and #fresh == 0 and next(named) == nil then return out end
    if not settle_state(d, t, extra) then return out end
    for _, id in ipairs(fresh) do
        local e = d.jobs[id]
        if e and e.on then out.first = out.first + 1 else out.waiting = out.waiting + 1 end
    end
    return out
end

-- The pull a dwarf is to make at this lever (a gate's), before other work.
function lever(id)
    local lv, jobs = df.building.find(id), {}
    for _, j in ipairs(lv and lv.jobs or {}) do
        if j.job_type == df.job_type.PullLever then table.insert(jobs, j) end
    end
    return want('gates', jobs)
end

-- (0.118) What waits at an AI work's lever, a mechanic's link or a dwarf's pull, before other work. The ninth game, fort B (some 550
-- open jobs, one or two free hands): a reserve's link waited 139 days, a magma gate's pull 28, a pump's 24, each with nothing first.
function lever_work(id)
    local lv, jobs = df.building.find(id), {}
    for _, j in ipairs(lv and lv.jobs or {}) do
        if j.job_type == df.job_type.PullLever or j.job_type == df.job_type.LinkBuildingToTrigger then table.insert(jobs, j) end
    end
    return want('levers', jobs)
end

-- (0.119) A piece of an AI work that every further step waits for (the reserve's well, stair, wall and floor), built before other work.
-- 28 Dec, fort B: its well took 27 days, 250 hours of them with nobody at it; the night before a floor over its stair 10, 227 hours so.
function work_piece(id)
    local b, jobs = df.building.find(id), {}
    for _, j in ipairs(b and b.jobs or {}) do
        if j.job_type == df.job_type.ConstructBuilding then table.insert(jobs, j) end
    end
    return want('levers', jobs)
end

-- (0.118) What the lever's first waiting job looks like, for the answer of a work that waits on it (the ninth game's logs could not say
-- whether nobody could get there or nobody was free): {id, kind, taken, first, posted, reach = citizens who can walk to the lever,
-- target = those who can walk to what is linked, both = those who can walk to the two (0.118o: 5 and 3 may be other people), of =
-- citizens}; nil: no job there.
function lever_look(id)
    local ok, out = pcall(function()
        local lv = df.building.find(id)
        for _, j in ipairs(lv and lv.jobs or {}) do
            local link = j.job_type == df.job_type.LinkBuildingToTrigger
            if link or j.job_type == df.job_type.PullLever then
                local r = {id = j.id, kind = link and 'link' or 'pull', taken = GAME.worker(j) ~= nil, first = j.flags.do_now == true,
                           posted = j.posting_index ~= nil and j.posting_index >= 0}
                pcall(function()
                    local by, n = {}, 0
                    local function group(x, y, z) return dfhack.maps.getWalkableGroup({x = x, y = y, z = z}) end
                    for _, u in ipairs(U.citizens(true)) do
                        local g = group(u.pos.x, u.pos.y, u.pos.z)
                        n = n + 1
                        if g > 0 then by[g] = (by[g] or 0) + 1 end
                    end
                    local function reach(b)            -- (a shut floodgate's own tile is nobody's: those beside it)
                        local most, gs = 0, {}
                        for x = b.centerx - 1, b.centerx + 1 do for y = b.centery - 1, b.centery + 1 do
                            local g = group(x, y, b.z)
                            gs[g] = by[g]
                            most = math.max(most, by[g] or 0)
                        end end
                        return most, gs
                    end
                    local here
                    r.of, r.reach, here = n, reach(lv)
                    for _, ref in ipairs(link and j.general_refs or {}) do
                        if ref:getType() == df.general_ref_type.BUILDING_TRIGGERTARGET then
                            local there
                            r.target, there = reach(ref:getBuilding())
                            r.both = 0
                            for g, k in pairs(there) do if here[g] then r.both = math.max(r.both, k) end end
                        end
                    end
                end)
                return r
            end
        end
    end)
    return ok and out or nil
end

-- {job id = true}: asked for, marked or waiting its turn (a report's "first": not to be asked again)
function held()
    local out = {}
    for id in pairs(load_state().jobs) do out[id] = true end
    return out
end

-- {job id = true}: suspended here for a while so that another shop's job is taken: not anybody's to resume
function resting()
    local out = {}
    for id in pairs(load_state().rivals or {}) do out[id] = true end
    return out
end

function is_on() return not load_state().off end

function report()
    local d = load_state()
    local out = {mode = not d.off, place = d.place ~= false, rivals = d.rivals_on == true, moved = MOVED, on = 0, waiting = 0, classes = {}, off = next(OFF) and OFF or nil}
    for _, e in pairs(d.jobs) do
        local c = out.classes[e.c] or {on = 0, waiting = 0}
        out.classes[e.c] = c
        local k = e.on and 'on' or 'waiting'
        c[k], out[k] = c[k] + 1, out[k] + 1
    end
    for _ in pairs(d.rivals or {}) do out.resting = (out.resting or 0) + 1 end
    if not empty(d) then
        out.workers, out.others = d.workers, OTHERS
        out.cap, out.cap_rest = ceilings(d, GAME.tick())
    end
    return out
end

-- the config's orders_donow_on. Off: ours come off first, so none is left that nobody keeps
function mode(a)
    if type(a.on) ~= 'boolean' then return reject('donow_mode needs on: true or false') end
    local d = load_state()
    local place, rivals = d.place ~= false, d.rivals_on == true
    if type(a.place) == 'boolean' then place = a.place end
    if type(a.rivals) == 'boolean' then rivals = a.rivals end
    if (not d.off) == a.on and place == (d.place ~= false) and rivals == (d.rivals_on == true) then
        return reject('the bridge is set so already')
    end
    if a.dry_run then return {ok = true, dry_run = true, on = a.on} end
    if (not d.off) ~= a.on then for _, e in pairs(d.jobs) do e.till = 0 end end
    d.off, d.place, d.rivals_on = not a.on or nil, place, rivals or nil
    if not settle_state(d, GAME.tick()) then return {ok = false, error = 'the jobs could not be read, or the setting not saved'} end
    return {ok = true, on = a.on}
end

FEATURE = {
    name = 'donow',
    actions = {donow_mode = mode, stock_look = function(a) return reqscript('ai-stock-word').stock_look(a) end,
               stone_way = function(a) return reqscript('ai-stone-way').dig(a) end,     -- (0.111)
               melt_spare = function(a) return reqscript('ai-spare-melt').melt_spare(a) end},
    dry_ok = {'donow_mode', 'stock_look', 'stone_way', 'melt_spare'},
    halted_ok = {'stock_look'},
    sections = {do_now = function() return report() end, stock_word = function() return reqscript('ai-stock-word').report() end},
    on_load = function() pcall(function() reqscript('ai-stock-word').forget() end) end,
    pulse = {},
    ensure = settle,
}
