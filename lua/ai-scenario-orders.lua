-- ai-scenario-orders (0.109.1): the bench's group `orders` in the game (brain/scenario_orders.py): five questions
-- of DF itself or of a rule of the AI's, staged and measured here tick by tick, judged there.
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before it
-- comes here; no action of the bridge names it.
--
-- stage(op, args, dry):
--   own_order   {}             a squad ordered REACH tiles west, one member of it REACH tiles east by an order of
--                              his own, in one tick; read at 300 and 600 ticks; then the sides swapped
--   do_now      {rounds = 5, busy}  one stone carver alone allowed in two shops of three waiting jobs each, the LAST
--                              job of the farther shop flagged do_now or not, in turn: which is taken first, until
--                              so many rounds of each had a taker. busy: his other labours are left to him
--               {arms = 'place'}   (scenario shop_front) four arms instead, of that same job: 'plain'; 'place', first in its
--                              shop's list (ai-shop-first); 'place_flag', and flagged; 'rivals', and the near shop's jobs
--                              suspended. `posted`: which jobs stood on DF's job board (posting_index) before one was taken
--   irritation  {jump = true}  plotinfo.outdoor_irritation read every 5 ticks beside each tree felled, plant
--                              gathered and fish caught; last of all over the new year (the date set to its eve)
--   birds       {count = 6, race}   the map's own threats taken off first (told in `removed`), then agitated giant birds set down 30-60 tiles from the citizens outside; every 10 ticks: the
--                              alarm, the squads ordered on them, each new wound, who gave it, the bird in the air or not
--   leash       {}             nothing staged: every 100 ticks who works outside the leash's burrow, digging, hauling
-- facts(): what was measured so far (the bench asks with every look).
--
-- The first three run WITHOUT the overseer (its orders would be in the way): the game is kept unpaused
-- here at each facts(). Each measures itself by dfhack.timeout, so the bench's own looks may be seconds apart.
--@ module = true

local U = reqscript('ai-util')

YEAR = 403200
REACH, NEAR = 30, 6              -- own_order: tiles to each side; so near a target counts as gone there
READS = {300, 600}
ROUND_MAX = 1200                 -- do_now: ticks a round waits for a job to be taken
DONOW_MAX = 10 * 1200            -- ... no round is begun after this
EVE = 300                        -- irritation: ticks before the new year the date is set to
ACT_MAX = 9 * 1200               -- ... how long the three acts are waited for
BIRDS = {'GIANT_WREN', 'GIANT_SPARROW', 'GIANT_CARDINAL', 'GIANT_RAVEN', 'GIANT_CROW', 'GIANT_EAGLE', 'GIANT_VULTURE'}
SETTLE = 600                     -- leash: ticks after it went on in which those far out may still finish
STAY = 1200                      -- ... so long outside it with no way in is stranded
ROWS_MAX = 60

S = S or nil                     -- the run under way (kept from one command to the next)

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function now() return df.global.cur_year * YEAR + df.global.cur_year_tick end
local function frame() return df.global.world.frame_counter end
local function group(p) return try(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z)) end
local function at(p) return {x = p.x, y = p.y, z = p.z} end
local function apart(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end
local function add(list, row) if #list < ROWS_MAX then table.insert(list, row) else S.more = (S.more or 0) + 1 end end

-- fn() every n ticks until it says true or the run is another; an error ends it, and is told
local function every(n, run, fn)
    local function beat()
        if S ~= run or run.done then return end
        local ok, over = pcall(fn)
        if not ok then run.error, run.done = tostring(over):sub(1, 300), true return end
        if over then run.done = true return end
        dfhack.timeout(n, 'ticks', beat)
    end
    dfhack.timeout(n, 'ticks', beat)
end

local function begin(op, alone)
    S = {op = op, alone = alone or nil, frame = frame(), tick = now()}
    return S
end
local function since(run) return frame() - run.frame end

-- a grown, sane, unhurt citizen free to be used
local function fit(u)
    return dfhack.units.isActive(u) and not dfhack.units.isDead(u) and dfhack.units.isAdult(u) and dfhack.units.isSane(u)
        and u.mood == -1 and not u.flags1.caged and not u.flags1.chained
        and not (u.health and u.health.flags.needs_healthcare)
end

-- no thirst, hunger or sleep in the middle of a measurement (a copy's fort)
local function refresh(u)
    pcall(function()
        u.counters2.thirst_timer, u.counters2.hunger_timer, u.counters2.sleepiness_timer = 0, 0, 0
    end)
end

local function drop_job(u) pcall(U.drop_job, u) end

-- every job of the fort (removed ones are not on this list)
local function each_job(f)
    local link = df.global.world.jobs.list.next
    while link do
        local next = link.next
        if link.item then f(link.item) end
        link = next
    end
end

-- --- own_order -----------------------------------------------------------------------

local function walk_spot(x, y, z, g)
    local SP = reqscript('ai-spawn')
    for _, dz in ipairs({0, 1, -1, 2, -2, 3, -3}) do
        if SP.standable(x, y, z + dz, true) then
            local p = {x = x, y = y, z = z + dz}
            if (group(p) or 0) > 0 and (not g or group(p) == g) then return p end
        end
    end
end

-- open ground with open ground REACH tiles west and east of it, all one walk area: {mid, west, east}
local function open_line(near)
    local sx, sy = dfhack.maps.getTileSize()
    for r = 0, 90, 5 do
        for dx = -r, r, 5 do
            for dy = -r, r, (math.abs(dx) == r or r == 0) and 5 or 2 * r do
                local x, y = near.x + dx, near.y + dy
                if x - REACH > 5 and x + REACH < sx - 5 and y > 5 and y < sy - 5 then
                    local m = walk_spot(x, y, near.z)
                    local w = m and walk_spot(x - REACH, y, m.z, group(m))
                    local e = w and walk_spot(x + REACH, y, m.z, group(m))
                    if e then return {mid = m, west = w, east = e} end
                end
            end
        end
    end
end

local function free_squad()
    local MU = reqscript('ai-feat-muster')
    local best
    for _, sid in ipairs(U.fort_entity().squads) do
        local sq = df.squad.find(sid)
        if sq and #sq.orders == 0 then
            local rows, own = {}, false
            for i, pos in ipairs(sq.positions) do
                own = own or #pos.orders > 0
                local u = MU.occupant(pos)
                if u and fit(u) then table.insert(rows, {pos = pos, unit = u, i = i}) end
            end
            if not own and #rows >= 3 and (not best or #rows > #best.rows) then best = {sq = sq, rows = rows} end
        end
    end
    return best
end

local function move_order(p)
    local o = df.squad_order_movest:new()
    o.pos.x, o.pos.y, o.pos.z = p.x, p.y, p.z
    o.point_id = -1
    o.year, o.year_tick = df.global.cur_year, df.global.cur_year_tick
    return o
end

-- (one not found on the list is never freed: it may still be pointed to)
local function take_off(list, o)
    for j = #list - 1, 0, -1 do
        if list[j] == o then
            list:erase(j)
            o:delete()
            return true
        end
    end
    error('an order given here is no longer on its list')
end

-- where he is bound or stands: 'own', 'squad', or nil. A path to a target counts, so does standing by it.
local function side(p, own, squad)
    if apart(p, own) <= NEAR then return 'own' end
    if apart(p, squad) <= NEAR then return 'squad' end
end

local function own_order(_, dry)
    local d
    for _, b in ipairs(df.global.world.buildings.other.TRADE_DEPOT) do d = b break end
    local q = free_squad()
    if not q then return reject('no squad of three fit soldiers here without an order') end
    local first = q.rows[1].unit
    local line = open_line(d and {x = d.centerx, y = d.centery, z = d.z} or at(first.pos))
    if not line then return reject(('no open ground with open ground %d tiles west and east of it'):format(REACH)) end
    if dry then return {ok = true, dry_run = true, what = 'own_order', squad = q.sq.id, spot = line.mid} end
    local run = begin('own_order', true)
    run.squad, run.unit, run.line, run.rounds = q.sq.id, first.id, line, {}
    local n, orders, from
    local function round()
        n = n and n + 1 or 1
        local tiles = reqscript('ai-spawn').spawn_tiles(line.mid, 4)
        for i, r in ipairs(q.rows) do
            local t = tiles[i] or line.mid
            drop_job(r.unit)
            refresh(r.unit)
            dfhack.units.teleport(r.unit, xyz2pos(t.x, t.y, t.z))
        end
        local own, theirs = n == 1 and line.east or line.west, n == 1 and line.west or line.east
        orders = {squad = move_order(theirs), own = move_order(own)}
        q.sq.orders:insert('#', orders.squad)
        q.rows[1].pos.orders:insert('#', orders.own)
        from = frame()
        table.insert(run.rounds, {own = n == 1 and 'east' or 'west', reads = {}, target = {own = own, squad = theirs}})
    end
    local function read()
        local r = run.rounds[n]
        local row = {ticks = frame() - from, squad_order = #q.sq.orders, own_order = #q.rows[1].pos.orders, others = {own = 0, squad = 0, none = 0}}
        for i, m in ipairs(q.rows) do
            local u = m.unit
            local dest, pos = at(u.path.dest), at(u.pos)
            local to, by = side(dest, r.target.own, r.target.squad), side(pos, r.target.own, r.target.squad)
            local s = by or to
            if i == 1 then
                row.dest, row.pos, row.goal = dest, pos, tostring(df.unit_path_goal[u.path.goal])
                row.dest_side, row.pos_side, row.side = to, by, s
            else
                row.others[s or 'none'] = row.others[s or 'none'] + 1
            end
        end
        table.insert(r.reads, row)
        return #r.reads
    end
    round()
    every(10, run, function()
        local r = run.rounds[n]
        for _, m in ipairs(q.rows) do refresh(m.unit) end
        if frame() - from >= READS[#r.reads + 1] and read() == #READS then
            take_off(q.sq.orders, orders.squad)
            take_off(q.rows[1].pos.orders, orders.own)
            if n == 2 then return true end
            round()
        end
    end)
    return {ok = true, what = 'own_order', units = {}, name = 'squad ' .. q.sq.id, spot = line.mid}
end

-- --- do_now --------------------------------------------------------------------------

SHOP_JOBS = 3
LABORS = {'STONE_CARVER', 'STONECUTTER'}

local function boulders()
    local n = 0
    for _, it in ipairs(df.global.world.items.other.BOULDER) do if U.item_free(it) then n = n + 1 end end
    return n
end

-- as a player's "add job" in the shop (ai-bridge-orders-jobs, bench_job)
local function shop_job(b)
    local job = dfhack.job.createLinked()
    job.job_type = df.job_type.ConstructTable
    job.mat_type = -1
    local ji = df.job_item:new()
    ji.mat_type, ji.mat_index, ji.quantity = -1, -1, 1
    ji.item_type = df.item_type.BOULDER
    ji.vector_id = df.job_item_vector_id.BOULDER
    ji.flags3.hard = true
    job.job_items.elements:insert('#', ji)
    dfhack.job.assignToWorkshop(job, b)
    return job.id
end

local function empty_shop(b)
    for i = #b.jobs - 1, 0, -1 do pcall(dfhack.job.removeJob, b.jobs[i]) end
    return #b.jobs == 0
end

local function centre(b) return {x = b.centerx, y = b.centery, z = b.z} end

-- the two finished mason's shops the farthest apart on one walk area, and who works there
local function shops_and_worker()
    local shops = {}
    for _, b in ipairs(df.global.world.buildings.other.WORKSHOP_MASON) do
        if b:getBuildStage() >= b:getMaxBuildStage() and (group(centre(b)) or 0) > 0 then table.insert(shops, b) end
    end
    local pair, far
    for i, a in ipairs(shops) do
        for j = i + 1, #shops do
            local b = shops[j]
            local d = apart(centre(a), centre(b)) + 3 * math.abs(a.z - b.z)
            if group(centre(a)) == group(centre(b)) and (not far or d > far) then pair, far = {a, b}, d end
        end
    end
    if not pair then return nil, 'no two finished stoneworker\'s shops on one walk area' end
    local who
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if fit(u) and u.military.squad_id == -1 and group(u.pos) == group(centre(pair[1])) then
            if u.status.labors[df.unit_labor.STONE_CARVER] then who = u break end
            who = who or u
        end
    end
    if not who then return nil, 'no grown civilian there who could work' end
    return {near = pair[1], far = pair[2], who = who, apart = far}
end

-- Only the shops' labours, and no hauling or other odd job (DF's own lock for a specialist): 24 Dec he was off on 1-4
-- other jobs in each of the four rounds in which nobody took one, and took one within 100 ticks whenever he was free
local function shop_only(u)
    for l in ipairs(u.status.labors) do u.status.labors[l] = false end
    for _, l in ipairs(LABORS) do u.status.labors[df.unit_labor[l]] = true end
    u.flags4.only_do_assigned_jobs = true
end

ARMS = {flag = {'flagged', 'plain'}, place = {'plain', 'place', 'place_flag', 'rivals'}}

local function do_now(a, dry)
    local arms = ARMS[a.arms or 'flag']
    if not arms then return {ok = false, error = 'do_now: arms flag or place'} end
    local rounds = math.tointeger(tonumber(a.rounds or 5))
    if not rounds or rounds < 1 or rounds > 10 then return {ok = false, error = 'do_now: rounds 1-10'} end
    local q, why = shops_and_worker()
    if not q then return {ok = false, error = why} end
    local stone = boulders()
    if stone < 2 * SHOP_JOBS then return {ok = false, error = ('only %d free boulders for %d jobs'):format(stone, 2 * SHOP_JOBS)} end
    if dry then return {ok = true, dry_run = true, what = 'do_now', units = {q.who.id}} end
    for _, b in ipairs({q.near, q.far}) do
        b.profile.permitted_workers:resize(0)
        b.profile.permitted_workers:insert('#', q.who.id)
    end
    local run = begin('do_now', true)
    run.unit, run.apart, run.want, run.rounds, run.busy = q.who.id, q.apart, rounds, {}, a.busy == true or nil
    local jobs, from, r, others
    local took, turn = {}, 0
    for _, k in ipairs(arms) do took[k] = 0 end
    local function all_taken()
        for _, k in ipairs(arms) do if took[k] < rounds then return false end end
        return true
    end
    local c = centre(q.near)
    local function set_there()
        return dfhack.units.teleport(q.who, xyz2pos(c.x, c.y, c.z))
    end
    local function round()
        if not empty_shop(q.near) or not empty_shop(q.far) then error('the shops\' old jobs would not go') end
        if run.busy then for _, l in ipairs(LABORS) do q.who.status.labors[df.unit_labor[l]] = true end
        else shop_only(q.who) end
        drop_job(q.who)
        refresh(q.who)
        if not set_there() then error('the worker could not be set at the near shop') end
        jobs, others = {}, {}
        for i = 1, SHOP_JOBS do jobs[shop_job(q.near)] = 'near ' .. i end
        for i = 1, SHOP_JOBS do jobs[shop_job(q.far)] = 'far ' .. i end
        -- in turn, so neither kind has the fresher fort; one round without a taker is played again
        repeat turn = turn % #arms + 1 until took[arms[turn]] < rounds
        local arm, last = arms[turn], q.far.jobs[SHOP_JOBS - 1]
        r = {arm = arm, flagged = arm == 'flagged' or arm == 'place_flag' or arm == 'rivals', others = 0, posted = {}}
        if r.flagged then last.flags.do_now = true end
        if (arm == 'place' or arm == 'place_flag' or arm == 'rivals') and reqscript('ai-shop-first').front({last}) ~= 1 then
            error('the job could not be moved to the front of its shop')
        end
        if arm == 'rivals' then for _, j in ipairs(q.near.jobs) do j.flags.suspend = true end end
        table.insert(run.rounds, r)
        from = frame()
    end
    round()
    every(10, run, function()
        local left = 0
        for _, b in ipairs({q.near, q.far}) do
            for _, j in ipairs(b.jobs) do
                if jobs[j.id] then
                    left = left + 1
                    if (try(function() return j.posting_index end) or -1) >= 0 then r.posted[jobs[j.id]] = true end
                    local w = dfhack.job.getWorker(j)
                    if w and not r.took then r.took, r.by = jobs[j.id], w.id end
                end
            end
        end
        r.ticks = frame() - from
        refresh(q.who)
        local has = q.who.job.current_job
        if has and not jobs[has.id] and not others[has.id] then
            others[has.id], r.others = true, r.others + 1
            r.other_jobs = r.other_jobs or {}
            if #r.other_jobs < 8 then table.insert(r.other_jobs, tostring(df.job_type[has.job_type])) end
        end
        -- (idle he strolls off to a hall, and the nearer shop is another: two of the six on 24 Dec took "far 1")
        if not has and not r.took and apart(q.who.pos, c) > 3 then set_there() end
        if not r.took and left < 2 * SHOP_JOBS then r.lost = 2 * SHOP_JOBS - left end       -- (called off by the game)
        if r.took or r.lost or r.ticks >= ROUND_MAX then
            if r.took then took[r.arm] = took[r.arm] + 1 end
            if all_taken() or #run.rounds >= 2 * #arms * rounds or since(run) >= DONOW_MAX then return true end
            round()
        end
    end)
    return {ok = true, what = 'do_now', units = {}, worker = q.who.id, name = 'worker ' .. q.who.id, apart = q.apart, stone = stone}
end

-- --- irritation ----------------------------------------------------------------------

local ACTS = {FellTree = 'tree', GatherPlants = 'plant', Fish = 'fish'}

local function counter() return df.global.plotinfo.outdoor_irritation end

local function difficulty()
    return try(function()
        local d = df.global.plotinfo.main.custom_difficulty
        return {min = d.wild_irritate_min, sens = d.wild_sens, decay = d.wild_irritate_decay}
    end)
end

-- the nearest of these plants under the sky, on walk area g (a tree: beside it), that can be marked
local function mark_one(lists, from, g)
    local best, dist
    for _, name in ipairs(lists) do
        for _, p in ipairs(df.global.world.plants[name]) do
            local d = apart(p.pos, from) + 3 * math.abs(p.pos.z - from.z)
            if (not dist or d < dist) and d <= 120 and dfhack.designations.canMarkPlant(p) then
                local f = dfhack.maps.getTileFlags(p.pos.x, p.pos.y, p.pos.z)
                local tree = name:find('tree', 1, true) ~= nil
                local near = (not tree or p.tree_info ~= nil) and f and not f.hidden and (group(p.pos) == g)
                if not near and tree and p.tree_info ~= nil and f and not f.hidden then
                    for dx = -2, 2 do for dy = -2, 2 do near = near or group({x = p.pos.x + dx, y = p.pos.y + dy, z = p.pos.z}) == g end end
                end
                if near then best, dist = p, d end
            end
        end
    end
    if best and dfhack.designations.markPlant(best) then return {x = best.pos.x, y = best.pos.y, z = best.pos.z, away = dist} end
end

local function give(labor, n)
    local had, list = 0, {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if fit(u) and u.military.squad_id == -1 then
            if u.status.labors[df.unit_labor[labor]] then had = had + 1 else table.insert(list, u) end
        end
    end
    for i = 1, math.min(#list, n - had) do list[i].status.labors[df.unit_labor[labor]] = true end
    return had
end

local function irritation(a, dry)
    if type(counter()) ~= 'number' then return {ok = false, error = 'plotinfo.outdoor_irritation could not be read'} end
    local who
    for _, u in ipairs(dfhack.units.getCitizens(true)) do if fit(u) and (group(u.pos) or 0) > 0 then who = u break end end
    if not who then return {ok = false, error = 'no citizen to measure from'} end
    if dry then return {ok = true, dry_run = true, what = 'irritation', counter = counter()} end
    local run = begin('irritation', true)
    run.start, run.rows, run.settings, run.seen = counter(), {}, difficulty(), {tree = 0, plant = 0, fish = 0}
    run.jobs_ended = {plant = 0, fish = 0}
    run.had = {cutters = give('CUTWOOD', 2), pickers = give('HERBALIST', 2), fishers = give('FISH', 3)}
    local g = group(who.pos)
    -- three of each: a job called off, or two at one look, spoils one row, not the run
    run.marked = {trees = {}, plants = {}}
    for _ = 1, 3 do
        table.insert(run.marked.trees, (mark_one({'tree_dry', 'tree_wet'}, who.pos, g)))
        table.insert(run.marked.plants, (mark_one({'shrub_dry', 'shrub_wet'}, who.pos, g)))
    end
    local g_plot, last = df.global.plotinfo, counter()
    local felled, jobs = g_plot.trees_removed, {}
    local things = df.global.world.items.other
    local got = #things.FISH_RAW
    local standing = {}
    for _, p in ipairs(run.marked.plants) do standing[p] = true end
    local turn
    every(5, run, function()
        local c = counter()
        if turn then                                             -- over the new year
            if df.global.cur_year > turn.year or df.global.cur_year_tick < EVE and frame() - turn.frame > EVE then
                if not turn.at then turn.at = frame() end
                if frame() - turn.at < 100 then return end
                run.newyear = {before = turn.before, after = c, year = df.global.cur_year}
                return true
            end
            turn.before = c
            if frame() - turn.frame > 4 * EVE then run.newyear = {before = turn.before, unread = 'the year did not turn'} return true end
            return
        end
        local still, ended = {}, {}
        each_job(function(j)
            local k = ACTS[df.job_type[j.job_type] or '']
            if k and dfhack.job.getWorker(j) then still[j.id] = k end
        end)
        for id, k in pairs(jobs) do if not still[id] then ended[k] = (ended[k] or 0) + 1 end end
        jobs = still
        local has, picked = #things.FISH_RAW, 0
        -- (a job gone may have been called off: the thing itself must be there. A gathered shrub is gone from its
        -- tile, whatever it yields: a poor hand gets nothing, and the store of plants falls beside it)
        for p in pairs(standing) do
            local tt = dfhack.maps.getTileType(p.x, p.y, p.z)
            if not tt or df.tiletype_shape[df.tiletype.attrs[tt].shape] ~= 'SHRUB' then standing[p], picked = nil, picked + 1 end
        end
        run.jobs_ended.plant, run.jobs_ended.fish = run.jobs_ended.plant + (ended.plant or 0), run.jobs_ended.fish + (ended.fish or 0)
        local did = {tree = math.max(0, g_plot.trees_removed - felled),
                     plant = ended.plant and picked or 0, fish = ended.fish and has > got and 1 or 0}
        if c ~= last or did.tree + did.plant + did.fish > 0 then
            add(run.rows, {ticks = since(run), before = last, after = c, tree = did.tree, plant = did.plant, fish = did.fish})
            for k, n in pairs(did) do run.seen[k] = run.seen[k] + n end
        end
        last, felled, got = c, g_plot.trees_removed, has
        if run.seen.tree > 0 and run.seen.plant > 0 and run.seen.fish > 0 or since(run) >= ACT_MAX then
            run.acts_over = true
            local left = YEAR - df.global.cur_year_tick
            if a.jump == false and left > 5 * 1200 then return true end
            if a.jump ~= false and left > EVE then
                -- last of all, and only on a copy that is thrown away: nothing after this is judged
                df.global.cur_season = 3
                df.global.cur_season_tick = (YEAR // 4 - EVE) // 10
                df.global.cur_year_tick = YEAR - EVE
                run.jumped = true
            end
            turn = {year = df.global.cur_year, frame = frame(), before = c}
        end
    end)
    return {ok = true, what = 'irritation', units = {}, counter = run.start}
end

-- --- birds ---------------------------------------------------------------------------

-- an agitated bird (or bat) of the map's own: one more of the danger, not another
local FLIES = {}
local function flier(u)
    local k = u.race .. '/' .. u.caste
    if FLIES[k] == nil then
        FLIES[k] = try(function() return df.global.world.raws.creatures.all[u.race].caste[u.caste].flags.FLIER end) == true
    end
    return FLIES[k]
end

local function flying_race(id)
    for _, c in ipairs(df.global.world.raws.creatures.all) do
        if c.creature_id == id then
            for _, k in ipairs(c.caste) do if k.flags.FLIER then return true end end
            return false
        end
    end
end

-- over open space (nobody on foot stands below or beside at its height), or not; nil: not read
local function in_air(u)
    return try(function()
        local tt = dfhack.maps.getTileType(u.pos.x, u.pos.y, u.pos.z)
        local shape = df.tiletype_shape[df.tiletype.attrs[tt].shape]
        return shape == 'EMPTY' or shape == 'RAMP_TOP'
    end)
end

CLEAR_TRIES = 3          -- birds: so often the map's own threats are taken off; wild animals still there then don't stop it
QUIET_WAIT = 2 * 1200    -- ... and so long, at most, the alarm is waited down
READY = READY or nil     -- {frame, tries, removed} from the first asking on

-- Those on the map now who would be taken for the staged danger, or for a second one: {unit, wild}. Not the hidden,
-- not our own, a guest or a captive; and one under the ground stays when no way leads from it to `g`, the fort's walk area
local function threats(g)
    local d, out, below = dfhack.units, {}, {}
    for _, u in ipairs(df.global.world.units.active) do
        if d.isActive(u) and not d.isDead(u) and d.isDanger(u) and not d.isHidden(u) and not u.flags1.caged and not u.flags1.chained
                and not d.isCitizen(u) and not d.isOwnCiv(u) and not d.isTame(u) and not d.isMerchant(u) and not d.isDiplomat(u) then
            local f = dfhack.maps.getTileFlags(u.pos.x, u.pos.y, u.pos.z)
            local wild = not d.isInvader(u) and not d.isGreatDanger(u) and (d.isAgitated(u) or d.isWildlife(u))
            if f and not f.outside and f.subterranean ~= false and group(u.pos) ~= g then table.insert(below, u.id)      -- (0.116: under a tree is not below)
            else table.insert(out, {unit = u, wild = wild}) end
        end
    end
    return out, below
end

-- Off the map without a corpse, its goods with it: DFHack's own `exterminate -m disintegrate`. The game does it
-- in the next ticks, so it is seen at the next asking.
local function vanish(u)
    local E = reqscript('exterminate')
    E.killUnit(u, E.killMethod.DISINTEGRATE)
end

-- true when the map is quiet enough to stage on; else why not yet
local function made_ready()
    local d
    for _, b in ipairs(df.global.world.buildings.other.TRADE_DEPOT) do d = b break end
    if not d then return nil, 'no trade depot to aim at' end
    if not READY then
        READY = {frame = frame(), tries = 0, removed = {}, told = {}, anger = df.global.plotinfo.outdoor_irritation}
        -- An angry country sends the next flock as soon as one is gone (24 Dec: cardinals for the raven, deer for
        -- the falcon): the counter, on this copy, back to nothing before any is taken off
        df.global.plotinfo.outdoor_irritation = 0
    end
    local list, below = threats(group({x = d.centerx, y = d.centery, z = d.z}))
    READY.below, READY.left = #below, nil
    if #list > 0 then
        local tame, names = true, {}
        for _, r in ipairs(list) do
            tame = tame and r.wild
            table.insert(names, (tostring(dfhack.units.getReadableName(r.unit)):gsub('[\128-\255]+', '?')))
        end
        if READY.tries < CLEAR_TRIES or not tame then
            READY.tries = READY.tries + 1
            for i, r in ipairs(list) do
                if not READY.told[r.unit.id] and #READY.removed < 20 then
                    READY.told[r.unit.id] = true
                    table.insert(READY.removed, {id = r.unit.id, name = names[i], wild = r.wild})
                end
                pcall(vanish, r.unit)
            end
            return nil, ('the map\'s own threats are being taken off: %s'):format(table.concat(names, ', '):sub(1, 160))
        end
        READY.left = names                       -- (wild animals that will not go: staged all the same)
    end
    return true
end

local function weapon_kind(u)
    local st = try(function() return reqscript('ai-feat-muster').soldier_state(u) end)
    if not st then return 'unread' end
    return not st.held and 'none' or st.ranged and st.bolts > 0 and 'ranged' or st.ranged and 'ranged, no bolts' or 'melee'
end

OUT_MIN = 5                      -- birds: so many civilians outside
COME_NEAR, COME_FAR = 30, 60     -- ... set down so far from the nearest of those outside; the danger's own marks too
LOOK_ROW = 100                   -- ... ticks between two rows of `looks`

local function gap(p, q) return math.max(apart(p, q), math.abs(p.z - q.z)) end

-- (0.113) the civilians: the alarm is theirs, and its watch (ai-birds-watch) looks at them. Until then the birds
-- could come down by a squad on a post, or be a danger by the nearness of one
local function people_out()
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local f = u.military.squad_id == -1 and dfhack.maps.getTileFlags(u.pos.x, u.pos.y, u.pos.z)
        if f and f.outside then table.insert(out, u) end
    end
    return out
end

-- Open ground COME_NEAR..COME_FAR tiles from the nearest of these, by the one with the most of them round him
local function by_the_people(outs)
    local SP, L = reqscript('ai-spawn'), try(reqscript, 'ai-last-seen')
    local rows = {}
    for i, u in ipairs(outs) do
        local n = 0
        for _, o in ipairs(outs) do if gap(u.pos, o.pos) <= COME_NEAR then n = n + 1 end end
        table.insert(rows, {u = u, n = n, i = i})
    end
    table.sort(rows, function(x, y) return x.n > y.n or x.n == y.n and x.i < y.i end)
    for k = 1, math.min(#rows, 5) do
        local at0 = rows[k].u.pos
        for _, r in ipairs({35, 40, 45, 50, 55}) do
            for dx = -r, r, 5 do
                for dy = -r, r, (math.abs(dx) == r) and 5 or 2 * r do
                    local x, y = at0.x + dx, at0.y + dy
                    if not L or (try(L.edge_distance, x, y) or 0) >= 10 then
                        for h = 0, 20 do
                            local p = {x = x, y = y, z = at0.z + (h % 2 == 0 and h // 2 or -(h + 1) // 2)}
                            if SP.standable(p.x, p.y, p.z, true) then
                                local near
                                for _, o in ipairs(outs) do local g = gap(p, o.pos) if not near or g < near then near = g end end
                                if near >= COME_NEAR and near <= COME_FAR then p.away = near return p end
                                break
                            end
                        end
                    end
                end
            end
        end
    end
end

-- the squads under an order, each with what it names: '189 kill:25004,25005; 204 move:90,240,173'
local function posts()
    local M, out = reqscript('ai-military'), {}
    for _, sid in ipairs(U.fort_entity().squads) do
        for _, o in ipairs(try(function() return df.squad.find(sid).orders end) or {}) do
            table.insert(out, sid .. ' ' .. (try(M.order_sig, o) or 'another order'):sub(1, 60))
        end
    end
    return #out, table.concat(out, '; '):sub(1, 400)
end

local function birds(a, dry)
    local n = math.tointeger(tonumber(a.count or 6))
    if not n or n < 1 or n > 10 then return reject('birds: count 1-10') end
    local race
    for _, id in ipairs(a.race and {a.race} or BIRDS) do if flying_race(id) then race = id break end end
    if not race then return {ok = false, error = 'no such giant bird that flies in this world\'s raws'} end
    if not dry then
        local ready, not_yet = made_ready()
        if not ready then return reject(not_yet) end
    end
    local outs = people_out()
    local out = #outs
    local pos = out > 0 and by_the_people(outs) or nil
    if dry then return {ok = true, dry_run = true, race = race, spot = pos, outside = out} end
    -- (the raven's alarm of 24 Dec has to go down first: with it up nobody is out, and none can go up)
    local up = df.global.plotinfo.alerts.civ_alert_idx ~= 0
    if up and frame() - READY.frame < QUIET_WAIT then return reject('the alarm is still up') end
    if out < OUT_MIN then return reject(('only %d civilians are outside'):format(out)) end
    if not pos then return reject(('no open ground %d-%d tiles from those outside'):format(COME_NEAR, COME_FAR)) end
    local ids, whyn = reqscript('ai-spawn').spawn_units{race = race, count = n, pos = pos, spread = 3, civ_id = -1, flags = {}}
    local good = {}
    for _, id in ipairs(ids or {}) do
        local u = df.unit.find(id)
        -- (the game's own mark of agitated wildlife: dfhack.units.isAgitated reads just this bit, and
        -- gui/sandbox makes its hostile animals by it)
        if u then
            u.flags4.agitated_wilderness_creature = true
            if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and dfhack.units.isAgitated(u) and dfhack.units.isDanger(u) then
                table.insert(good, id)
            end
        end
    end
    if #good < n then
        return {ok = false, units = good, error = ('%d of %d birds are there and agitated: %s'):format(#good, n, tostring(whyn or 'read back')):sub(1, 300)}
    end
    local run = begin('birds')
    run.race, run.outside, run.alarm, run.squads, run.wounds, run.birds = race, out, {}, {}, {}, {}
    run.removed, run.not_removed, run.below, run.irritation_was, run.alarm_was_up = READY.removed, READY.left, READY.below, READY.anger, up
    run.away, run.looks, run.guests, run.flock = pos.away, {}, {}, {}
    run.closest, run.bitten, run.goals = nil, {}, {}
    run.up, run.ticks, run.hits = 0, 0, {melee_air = 0, melee_ground = 0, ranged_air = 0, ranged_ground = 0, other = 0}
    local seen, air, was, last, look = {}, {}, nil, frame(), 0
    local old_wounds = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        for _, w in ipairs(u.body.wounds or {}) do old_wounds[u.id .. '/' .. w.id] = true end
    end
    for _, id in ipairs(good) do
        seen[id], run.birds[tostring(id)] = {}, 'about'
        table.insert(run.flock, id)
    end
    local crew, known, said, rowed = {}, {}, nil, 0
    for _, u in ipairs(dfhack.units.getCitizens(true, true)) do table.insert(crew, u.id) end
    every(10, run, function()
        local step = frame() - last
        last = frame()
        run.ticks, look = run.ticks + step, look + 1
        local whole = look % 5 == 0
        local people, outs = whole and dfhack.units.getCitizens(true) or {}, whole and people_out() or {}
        for _, u in ipairs(whole and df.global.world.units.active or {}) do      -- the country's own, come meanwhile
            if not known[u.id] and not seen[u.id] and dfhack.units.isAgitated(u) and dfhack.units.isActive(u) and not dfhack.units.isDead(u) then
                known[u.id] = true
                local f = flier(u)
                if #run.guests < 40 then
                    table.insert(run.guests, {id = u.id, bird = f, ticks = since(run),
                                              name = (tostring(dfhack.units.getReadableName(u)):gsub('[\128-\255]+', '?'))})
                end
                if f and #run.flock < 40 then seen[u.id], run.birds[tostring(u.id)] = {}, 'about' table.insert(run.flock, u.id) end
            end
        end
        local nearest, within = nil, 0
        for _, c in ipairs(people) do            -- does a bird go for anybody at all?
            for _, w in ipairs(c.body.wounds or {}) do
                local k = c.id .. '/' .. w.id
                if not old_wounds[k] then
                    old_wounds[k] = true
                    if seen[w.attacker_unit_id] then add(run.bitten, {ticks = since(run), who = c.id, bird = w.attacker_unit_id}) end
                end
            end
        end
        local alive, shown = 0, 0
        for _, id in ipairs(run.flock) do
            local u = df.unit.find(id)
            local dead = u and dfhack.units.isDead(u)
            local here = u and not dead and dfhack.units.isActive(u)
            local fly = u and in_air(u)
            if here then
                alive = alive + 1
                if not dfhack.units.isHidden(u) then shown = shown + 1 end
                -- (it never turns home by itself within the test: the game's countdown to leaving kept up)
                pcall(function() if u.animal.leave_countdown < 20000 then u.animal.leave_countdown = 99999 end end)
                if whole then
                    local goal = tostring(df.unit_path_goal[u.path.goal])
                    run.goals[goal] = (run.goals[goal] or 0) + 1
                    local d
                    for _, c in ipairs(outs) do d = math.min(d or 9999, gap(u.pos, c.pos)) end
                    if d then
                        nearest = math.min(nearest or 9999, d)
                        if d <= COME_FAR and not dfhack.units.isHidden(u) then within = within + 1 end
                    end
                end
            end
            for _, w in ipairs(u and u.body.wounds or {}) do
                if not seen[id][w.id] then
                    seen[id][w.id] = true
                    local by = w.attacker_unit_id ~= -1 and df.unit.find(w.attacker_unit_id) or nil
                    local kind = by and weapon_kind(by) or 'nobody'
                    -- (in the air at this look and the one before: else it is not known)
                    local where = fly == true and air[id] == true and 'air' or fly == false and air[id] == false and 'ground' or 'unsure'
                    -- a soldier's only; a crossbow without bolts, a bare hand: struck, not shot
                    local key = by and by.military.squad_id ~= -1 and (kind == 'ranged' and kind or kind ~= 'unread' and 'melee' or '') .. '_' .. where or ''
                    if run.hits[key] then run.hits[key] = run.hits[key] + 1 else run.hits.other = run.hits.other + 1 end
                    add(run.wounds, {ticks = since(run), bird = id, by = by and by.id, squad = by and by.military.squad_id, weapon = kind,
                                     where = where, high = by and u.pos.z - by.pos.z})
                end
            end
            if u then air[id] = fly end
            run.birds[tostring(id)] = here and 'about' or dead and 'dead' or run.birds[tostring(id)] == 'dead' and 'dead' or 'gone'
        end
        if whole then
            run.near, run.within = nearest, within
            if nearest then run.closest = math.min(run.closest or 9999, nearest) end
            -- (the clock of the alarm: by then the fort has something to answer)
            if not run.danger and (nearest and nearest <= COME_NEAR or #run.bitten > 0 or within >= 3) then
                run.danger, run.danger_tick = since(run), now()
                run.danger_why = nearest and nearest <= COME_NEAR and 'one within 30' or #run.bitten > 0 and 'a bite' or 'three within 60'
            end
        end
        run.alive, run.shown, run.last_alive = alive, shown, alive > 0 and since(run) or run.last_alive
        local on = df.global.plotinfo.alerts.civ_alert_idx ~= 0
        if on then run.up = run.up + step end
        if on ~= was then add(run.alarm, {ticks = since(run), on = on, alive = alive, shown = shown, near = run.near}) end
        was = on
        if since(run) - rowed >= LOOK_ROW and #run.looks < 120 then
            rowed = since(run)
            local lost = 0
            for _, id in ipairs(crew) do
                local c = df.unit.find(id)
                if c and dfhack.units.isDead(c) then lost = lost + 1 end
            end
            local nd = try(function() return U.site_get(reqscript('ai-near-gates').STATE_KEY, {}) end) or {}
            local n_out, text = posts()
            table.insert(run.looks, {t = rowed, near = run.near, within = run.within, alive = alive, alarm = on, burrow = nd.on == true,
                                     radius = nd.on == true and nd.radius or nil, squads = n_out, posts = text ~= said and text or nil, dead = lost})
            said = text
        end
        for _, sid in ipairs(U.fort_entity().squads) do
            local sq, hit = df.squad.find(sid), false
            for _, o in ipairs(sq and sq.orders or {}) do
                if df.squad_order_kill_listst:is_instance(o) then
                    for _, id in ipairs(o.units) do hit = hit or seen[id] ~= nil end
                end
            end
            if hit then
                local r = run.squads[tostring(sid)]
                if not r then
                    r = {from = since(run), ticks = 0, weapons = {}}
                    for _, p in ipairs(sq.positions) do
                        local u = reqscript('ai-feat-muster').occupant(p)
                        if u then local k = weapon_kind(u) r.weapons[k] = (r.weapons[k] or 0) + 1 end
                    end
                    run.squads[tostring(sid)] = r
                end
                r.ticks = r.ticks + step
            end
        end
    end)
    return {ok = true, units = good, placed = #good, race = race, name = race, spot = pos, outside = out}
end

-- --- leash ---------------------------------------------------------------------------

local function leash_burrow()
    return try(function() return reqscript('ai-society').find_burrow(reqscript('ai-near-gates').BURROW_NAME) end)
end

local function leash_look(run)
    local N, A = reqscript('ai-near-gates'), reqscript('ai-feat-arrivals')
    local nd, d = U.site_get(N.STATE_KEY, {}), U.site_get(A.SITE_KEY, {})
    local l = type(d.leash) == 'table' and d.leash or {}
    run.looks = run.looks + 1
    if l.failed and run.failed ~= l.failed then run.failed = tostring(l.failed):sub(1, 200) end
    local dug = try(function() return df.global.plotinfo.tasks.excavated_tiles end)
    run.dug_start, run.dug = run.dug_start or dug, dug
    local b = l.on == true and nd.on == true and nd.radius == l.radius and leash_burrow() or nil
    if not b then
        run.off = run.off + (run.on_at and 1 or 0)
        run.far = {}
        return
    end
    if not run.on_at then run.on_at, run.dug_on = since(run), dug end
    run.on, run.radius = run.on + 1, l.radius
    if l.ms and l.tick ~= run.call_tick then
        run.call_tick, run.calls = l.tick, run.calls + 1
        run.ms, run.ms_max = l.ms, math.max(run.ms_max or 0, l.ms)
    end
    local function within(p) return dfhack.burrows.isAssignedTile(b, xyz2pos(p.x, p.y, p.z)) end
    -- the fort's own walk area: where most of the leashed inside it stand
    local members, inside, count = {}, nil, {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if nd.members and nd.members[tostring(u.id)] and dfhack.units.isActive(u) then
            table.insert(members, u)
            local g = within(u.pos) and group(u.pos) or 0
            if g > 0 then
                count[g] = (count[g] or 0) + 1
                if not inside or count[g] > count[inside] then inside = g end
            end
        end
    end
    run.members = #members
    local settled, far = since(run) - run.on_at >= SETTLE, {}
    for _, u in ipairs(members) do
        run.member_looks = run.member_looks + (settled and 1 or 0)
        if not within(u.pos) then
            local id = tostring(u.id)
            local g = group(u.pos)
            local f = run.far[id] or {since = since(run)}
            f.cut = g and g > 0 and inside and g ~= inside and (f.cut or since(run)) or nil
            far[id] = f
            run.far_max = math.max(run.far_max, since(run) - f.since)
            if f.cut and since(run) - f.cut >= STAY and not run.told[id] then
                run.told[id] = true
                add(run.stranded, {id = u.id, ticks = since(run), pos = at(u.pos)})
            end
        end
    end
    run.far = far
    local w = {dig = 0, dig_waiting = 0, haul = 0, out_waiting = 0}
    local mine = {}
    for _, u in ipairs(members) do mine[u.id] = true end
    each_job(function(j)
        local class = tostring(df.job_type_class[df.job_type.attrs[j.job_type].type])
        local who = dfhack.job.getWorker(j)
        if class == 'Digging' then w[who and 'dig' or 'dig_waiting'] = w[who and 'dig' or 'dig_waiting'] + 1 end
        if class == 'Hauling' and who then w.haul = w.haul + 1 end
        local p = j.pos
        if p.x >= 0 and not within(p) then
            if not who then w.out_waiting = w.out_waiting + 1
            elseif settled and mine[who.id] then
                run.worked_out = run.worked_out + 1
                local k = tostring(df.job_type[j.job_type])
                run.out_kinds[k] = (run.out_kinds[k] or 0) + 1
            end
        end
    end)
    run.dig_looks = run.dig_looks + (w.dig > 0 and 1 or 0)
    run.dig_wanted = run.dig_wanted + ((w.dig > 0 or w.dig_waiting > 0) and 1 or 0)
    run.haul_looks = run.haul_looks + (w.haul > 0 and 1 or 0)
    run.out_waiting = math.max(run.out_waiting, w.out_waiting)
    run.now = w
end

local function leash(_, dry)
    if dry then return {ok = true, dry_run = true, what = 'leash'} end
    local run = begin('leash')
    for _, k in ipairs({'looks', 'on', 'off', 'calls', 'member_looks', 'worked_out', 'dig_looks', 'dig_wanted', 'haul_looks',
                        'out_waiting', 'far_max'}) do run[k] = 0 end
    run.far, run.told, run.stranded, run.out_kinds = {}, {}, {}, {}
    every(100, run, function() leash_look(run) end)
    return {ok = true, what = 'leash', units = {}}
end

-- --- the bench's side ------------------------------------------------------------------

OPS = {own_order = own_order, do_now = do_now, irritation = irritation, birds = birds, leash = leash}
ALONE = {own_order = true, do_now = true, irritation = true}

function stage(op, a, dry)
    local r = OPS[op](a, dry)
    -- (alone nobody moves the game on: asking the same again would never help)
    if ALONE[op] then r.rejected = nil end
    return r
end

-- The game going on by itself when no overseer is there to do it: as act_unpause with unstick. run: the record of the scene
-- under way ((0.116) ai-scenario-scenes' too, for the hatches)
function go_on(run)
    local was = df.global.pause_state
    if not was and run.moved ~= frame() then run.moved = frame() return end
    if try(function() return df.global.plotinfo.main.autosave_request end) == true then return end
    pcall(function()
        local list = df.global.world.status.popups
        while #list > 0 do
            local p = list[#list - 1]
            list:erase(#list - 1)
            pcall(function() p:delete() end)
        end
    end)
    df.global.pause_state = false
    run.unpaused = (run.unpaused or 0) + 1
end

HIDE = {frame = true, moved = true, told = true, far = true, tick = true, call_tick = true}

-- the run's own numbers, or nil with none begun on this map
function facts()
    if not S or S.tick > now() then return nil end
    if S.alone and not S.done then go_on(S) end
    local out = {ran = since(S)}
    for k, v in pairs(S) do if not HIDE[k] then out[k] = v end end
    return out
end
