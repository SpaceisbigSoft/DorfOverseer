-- ai-builder-projects-polish: how the halls are finished: each stage read from the tiles, and polish: idle
-- hands smooth, then engrave, a finished level dug plain.
--
-- (r8) A part of ai-builder, not a script of its own: cut from ai-builder-projects.lua
-- (which had grown to 164 KB) at a section boundary, the code as it stood. ai-builder.lua
-- loads it into its own environment right after the part before it (PARTS), so every
-- name here is reqscript('ai-builder').name and the hub's helpers are in reach.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-projects-polish'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local ez = ez

---------------------------------------------------------------------------
-- (0.109.2) How far a hall's rock is, read from the tiles themselves. DF clears a tile's smooth mark once
-- it has made the job, so "no mark" was read as "smooth": B's barracks were to be engraved with 1 of their 298 tiles
-- smooth (autumn 255); the night of 24 Dec 34 of 53 engraving orders in A, B, C and F took no tile, and each hall
-- counted as engraved for good.
--
-- A tile of natural rock (no soil, nothing built) is smooth, or waits (marked, a job on it, or set aside by
-- ai-feat-smooth), or is lost (rough and nobody asked). A floor under a building is not counted: it can't be
-- worked there and isn't worth it.
---------------------------------------------------------------------------

ROCK = {STONE = true, MINERAL = true, LAVA_STONE = true}

-- {'x,y,z' = 's' | 'e'}: the smoothing and engraving jobs, walked once a tick (words, never the job: it may be freed)
local ROCK_JOBS = {SmoothWall = 's', SmoothFloor = 's', DetailWall = 'e', DetailFloor = 'e'}
local ROCK_SEEN = {}
function rock_jobs(fresh)
    local okt, now = pcall(now_tick)
    if okt and not fresh and ROCK_SEEN.at == now then return ROCK_SEEN.set end
    local set = {}
    pcall(function()
        local link = df.global.world.jobs.list.next
        while link do
            local j = link.item
            local k = j and ROCK_JOBS[df.job_type[j.job_type]]
            if k then set[j.pos.x .. ',' .. j.pos.y .. ',' .. j.pos.z] = k end
            link = link.next
        end
    end)
    ROCK_SEEN.at, ROCK_SEEN.set = okt and now or nil, set
    return set
end

-- what a reading needs besides the tiles; levels {z = true}: their engravings too (one walk of the map's)
local function rock_context(levels, fresh)
    local ctx = {jobs = rock_jobs(fresh), later = {}, engraved = {}}
    -- (thousands of tiles in a save: decoded once a tick)
    if fresh or ROCK_SEEN.at == nil or ROCK_SEEN.later_at ~= ROCK_SEEN.at then
        ROCK_SEEN.later = {}
        pcall(function() ROCK_SEEN.later = reqscript('ai-feat-smooth').later_tiles() end)
        ROCK_SEEN.later_at = ROCK_SEEN.at
    end
    ctx.later = ROCK_SEEN.later
    if levels then pcall(function() ctx.engraved = reqscript('ai-noble-demands').engravings_on(levels) end) end
    return ctx
end

-- cells {{x, y, e = engraved too}} -> the counts, and the tiles nobody asked for: `rough`, `plain` (smooth, to engrave)
function rock_count(cells, z, a, ctx)
    local m = {tiles = 0, smooth = 0, waiting = 0, marked = 0, to_engrave = 0, engraved = 0, engraving = 0, rough = {}, plain = {}}
    for _, c in ipairs(cells) do
        local x, y = a.x + c.x, a.y + c.y
        local t = tile_info(x, y, z)
        local floor = t and t.shape == 'FLOOR'
        if t and (floor or t.shape == 'WALL') and ROCK[t.material] and not t.hidden and not t.designated
                and (t.smoothed or not (floor and t.building)) then
            local k = x .. ',' .. y .. ',' .. z
            local asked = t.smoothing or ctx.jobs[k] or ctx.later[k]
            m.tiles = m.tiles + 1
            if t.smoothed then
                m.smooth = m.smooth + 1
                if c.e and (ctx.engraved[k] or not (floor and t.building)) then
                    m.to_engrave = m.to_engrave + 1
                    if ctx.engraved[k] then m.engraved = m.engraved + 1
                    elseif asked and not t.marked then m.engraving = m.engraving + 1
                    elseif not t.marked then table.insert(m.plain, {x = c.x, y = c.y, text = 'e'}) end
                end
            else
                if c.e then m.to_engrave = m.to_engrave + 1 end
                if t.smoothing and t.marked then m.marked = m.marked + 1       -- marker mode: never done
                elseif asked then m.waiting = m.waiting + 1
                else table.insert(m.rough, {x = c.x, y = c.y, text = 's'}) end
            end
        end
    end
    return m
end

-- The rock its style asks for: what is to be smoothed, and of it what is to be engraved.
local function style_cells(p)
    local out, at = {}, {}
    for _, ph in ipairs({'smooth', 'engrave'}) do
        for _, c in ipairs(cells_of(p, ph)) do
            local k = c.x .. ',' .. c.y
            if not at[k] then at[k] = {x = c.x, y = c.y}; table.insert(out, at[k]) end
            if ph == 'engrave' then at[k].e = true end
        end
    end
    return out
end

-- Smoothing progress of a level's style: `smooth_waiting` counts what is marked, has a job or is set aside.
DECOR_REDO = 3            -- times what is rough and unasked is marked again, and times a late level is engraved in part
function decor_progress(p, fresh)
    local a = anchor_of(p)
    local cells = style_cells(p)
    local m = rock_count(cells, p.z, a, rock_context(fresh and {[p.z] = true} or nil, fresh))
    local since = tick_of(p.decorate_started)
    local days = since and math.max(0, (now_tick() - since) // 1200) or 0
    return {smooth_total = m.tiles, smooth_waiting = m.waiting, smooth_done = m.smooth, smooth_marked = m.marked,
            smooth_lost = #m.rough,
            engrave_total = #cells_of(p, 'engrave'), days_waiting = days,
            timed_out = p.phase == 'decorate' and days >= DECOR_TIMEOUT_DAYS}, m
end

-- marks on the map, but for what lies under something not yet built (ai-feat-smooth keeps that for later):
-- how many took or were kept
local function mark_rock(p, cells)
    local a, n = anchor_of(p), #cells
    pcall(function() cells = reqscript('ai-feat-smooth').keep_off(cells, p.z, a.x, a.y) end)
    if #cells == 0 then return n end
    local ok, s = pcall(quickfort_apply, 'dig', cells, p.z, a.x, a.y)
    return n - #cells + (ok and stat(s, 'dig_designated') or 0)
end

-- Smoothing finished -> engrave the halls. What was asked for and dropped is marked again first; past
-- DECOR_TIMEOUT_DAYS what is smooth is engraved and the rest goes on waiting (DECOR_REDO times).
function engrave_project(id)
    local data = load_projects()
    local p
    for _, q in ipairs(data.list) do if q.id == id then p = q end end
    if not p or p.phase ~= 'decorate' then
        return {ok = false, rejected = true, error = 'not a project waiting to be engraved'}
    end
    local d, m = decor_progress(p, true)
    if d.smooth_waiting > 0 and not d.timed_out then
        return {ok = false, rejected = true, error = ('%d tiles still being smoothed'):format(d.smooth_waiting)}
    end
    local out = {ok = true, project_id = id, engraved = 0}
    local redo, now = math.tointeger(p.decor_redo) or 0, now_tick()
    if #m.rough > 0 and redo < DECOR_REDO and not d.timed_out then
        out.step, out.designated = 'smooth', mark_rock(p, m.rough)
        p.decor_redo = out.designated > 0 and redo + 1 or DECOR_REDO
        save_projects(data, true)
        return out
    end
    if #m.plain > 0 then out.engraved = mark_rock(p, m.plain) end
    local tries = math.tointeger(p.decor_tries) or 0
    if d.smooth_waiting > 0 and tries + 1 < DECOR_REDO then
        p.decor_tries, p.decorate_started = tries + 1, {year = now // 403200, tick = now % 403200}
        out.left = d.smooth_waiting
    else
        p.phase = 'done'
    end
    save_projects(data, true)
    return out
end

---------------------------------------------------------------------------
-- Polish: idle hands smooth, then engrave, a finished level dug plain (a
-- young fort builds plain; region2 then stood 40% idle for a year with
-- every level rough). Smoothing and engraving make the rooms nicer to live
-- in and add to the fort's wealth (migrants follow wealth). One level at a
-- time, the rooms dwarves use most first; (0.109.2) engraved once its rock
-- is smooth, not two weeks after it was asked for. What an older version
-- took for engraved and isn't is found and done.
---------------------------------------------------------------------------

-- (0.109.2) by worth: the nobles' own (they demand it), the halls every dwarf eats, prays and drinks in, the
-- bedrooms. A kind not here (stores, farms, workshops, tombs, cells, wells) is never polished, a corridor neither.
POLISH_ORDER = {suites = 1, dining = 2, temple = 3, tavern = 4, bedrooms = 5, hospital = 6, library = 7,
                barracks = 8, memorial = 9, jail = 10, archery = 11, garden = 12}
POLISH_LATE = 56 * 1200         -- smoothing asked for this long ago holds no other hall up
POLISH_TRIES = 3                -- a step asked for so often in one hall and still not done...
POLISH_REST = 84 * 1200         -- ...rests this long

-- A hall's rock: a room kind's own floors and the natural walls round them, its corridor left out; of any
-- other level what its style asked for.
local function hall_cells(p)
    if not POLISH_ORDER[p.kind] then return style_cells(p) end
    local own, a, out, seen = layouts.tiles_from_dig(cells_of(p, 'dig')), anchor_of(p), {}, {}
    local function has(x, y) return own[x] ~= nil and own[x][y] == true end
    local way = {}
    for _, l in ipairs(type(p.links) == 'table' and p.links or {}) do
        if type(l) == 'table' and l.x and l.y then way[l.x .. ',' .. l.y] = true end
    end
    for x, col in pairs(own) do
        for y in pairs(col) do
            if not way[x .. ',' .. y] then
                table.insert(out, {x = x, y = y, e = true})
                for dx = -1, 1 do
                    for dy = -1, 1 do
                        local k = (x + dx) .. ',' .. (y + dy)
                        if not has(x + dx, y + dy) and not seen[k] then
                            seen[k] = true
                            local t = tile_info(a.x + x + dx, a.y + y + dy, p.z)
                            if t and t.shape == 'WALL' and natural_wall(t) then
                                table.insert(out, {x = x + dx, y = y + dy, e = true})
                            end
                        end
                    end
                end
            end
        end
    end
    return out
end

-- Pure: what a hall wants next: 'smooth', 'engrave', 'wait' (being smoothed), 'engraving', 'finished' or
-- 'left' (asked for POLISH_TRIES times; it rests). m: its last reading; pol: what was asked of it.
function hall_step(m, pol, now)
    pol = type(pol) == 'table' and pol or {}
    -- (0.118v) each step by its own day: engraving a hall smoothed late made its smoothing new again, and all others waited 56 days more
    local function day(k) return tonumber(pol[k .. '_at']) or tonumber(pol.at) end
    local function worn(k) return (math.tointeger(pol[k .. '_n']) or 0) >= POLISH_TRIES and now - (day(k) or 0) < POLISH_REST end
    local late = day('smooth') ~= nil and now - day('smooth') >= POLISH_LATE
    if m.waiting > 0 and not late then return 'wait' end
    if m.rough > 0 and m.waiting == 0 and not worn('smooth') then return 'smooth' end
    if m.plain > 0 and not worn('engrave') and m.engraving == 0 then return 'engrave' end
    if m.engraving > 0 then return 'engraving' end
    return m.rough + m.waiting + m.plain + m.marked == 0 and 'finished' or 'left'
end

-- The halls' last readings by project id (kept in memory): read again after HALL_DAYS, no more than about
-- HALL_TILES tiles a report (one hall at least), the one never read or read longest ago first.
HALLS, HALL_DAYS, HALL_TILES = HALLS or {}, 3, 600

local function hall_kept(p) local h = HALLS[p.id]; return h and h.z == p.z and h.kind == p.kind and h or nil end
local function is_hall(p)
    return (p.phase == 'done' or p.phase == 'decorate') and (POLISH_ORDER[p.kind] ~= nil or #cells_of(p, 'smooth') > 0)
end

-- What it is worth, an estimate as ai-noble-demands' (DFHack has no call for DF's own figure): the furniture
-- standing in it and its engravings.
local function hall_value(p, cells, engraved)
    local ND, a, v = reqscript('ai-noble-demands'), anchor_of(p), 0
    local own = layouts.tiles_from_dig(cells_of(p, 'dig'))
    for _, b in ipairs((buildings_on(p.z))) do
        local cx, cy = (b.x1 + b.x2) // 2 - a.x, (b.y1 + b.y2) // 2 - a.y
        if own[cx] and own[cx][cy] then
            pcall(function()
                for _, ci in ipairs(b.contained_items) do v = v + math.max(0, dfhack.items.getValue(ci.item) or 0) end
            end)
        end
    end
    for _, c in ipairs(cells) do
        local e = engraved[(a.x + c.x) .. ',' .. (a.y + c.y) .. ',' .. p.z]
        if e then v = v + ND.engraving_value(e.q) end
    end
    return math.floor(v)
end

local function hall_read(p, ctx, now)
    local cells = hall_cells(p)
    local m = rock_count(cells, p.z, anchor_of(p), ctx)
    local h = {id = p.id, kind = p.kind, z = p.z, at = now, tiles = m.tiles, smooth = m.smooth, waiting = m.waiting,
               marked = m.marked, to_engrave = m.to_engrave, engraved = m.engraved, engraving = m.engraving,
               rough = #m.rough, plain = #m.plain}
    local okv, v = pcall(hall_value, p, cells, ctx.engraved)
    h.value = okv and v or nil
    HALLS[p.id] = h
    return h, m, #cells
end

function halls_refresh(list, now)
    local due, there = {}, {}
    for _, p in ipairs(list) do
        if is_hall(p) then
            there[p.id] = true
            local h = hall_kept(p)
            if not h or now < h.at or now - h.at >= HALL_DAYS * 1200 then table.insert(due, {p = p, at = h and h.at or -1}) end
        end
    end
    for id in pairs(HALLS) do if not there[id] then HALLS[id] = nil end end
    if #due == 0 then return 0 end
    table.sort(due, function(x, y) if x.at ~= y.at then return x.at < y.at end return (x.p.id or 0) < (y.p.id or 0) end)
    local pick, tiles = {}, 0
    for _, d in ipairs(due) do
        -- (its tiles before they are read: the cells dug or asked for)
        local n = 0
        for _, c in ipairs(cells_of(d.p, POLISH_ORDER[d.p.kind] and 'dig' or 'smooth')) do
            local w, h = tostring(c.text):match('^d%((%d+)x(%d+)%)$')
            n = n + (w and tonumber(w) * tonumber(h) or 1)
        end
        if #pick > 0 and tiles + n > HALL_TILES then break end
        table.insert(pick, d.p)
        tiles = tiles + n
    end
    local levels = {}
    for _, p in ipairs(pick) do levels[p.z] = true end
    local ctx = rock_context(levels)
    for _, p in ipairs(pick) do pcall(hall_read, p, ctx, now) end
    return #pick
end

-- Pure: the next project to polish and what to do: (project, 'smooth' |
-- 'engrave') or nil (and why). projects: the registry's list; now: game tick; halls: the readings by id.
function polish_pick(projects, now, halls)
    halls = halls or HALLS
    local best, best_rank, what, unread
    for _, p in ipairs(projects) do
        local rank = POLISH_ORDER[p.kind]
        if p.phase == 'done' and rank then
            local h = halls[p.id]
            local step = h and hall_step(h, p.polish, now)
            if not h then unread = true end
            -- (its own style's smoothing, never asked for here, holds no other up)
            if step == 'wait' and type(p.polish) == 'table' then return nil, 'a level is being smoothed' end
            if (step == 'smooth' or step == 'engrave') and (not best_rank or rank < best_rank) then
                best, best_rank, what = p, rank, step
            end
        end
    end
    if not best and unread then return nil, 'the halls are still being read' end
    return best, what
end

function polish_next(dry_run)
    OFFSET = elevation_offset()
    local data = load_projects()
    local now = now_tick()
    halls_refresh(data.list, now)
    -- (a reading may be days old: the one picked is read again before anything is marked)
    local p, what, m
    for _ = 1, 4 do
        p, what = polish_pick(data.list, now)
        if not p then break end
        local h
        h, m = hall_read(p, rock_context({[p.z] = true}, true), now)
        if hall_step(h, p.polish, now) == what then break end
        m = nil
    end
    if not p or not m then
        return {ok = false, rejected = true, waiting = (p or what ~= nil) and true or nil,
                error = not p and (what or 'every finished level is polished') or 'the halls have changed: another look next time'}
    end
    local cells = what == 'smooth' and m.rough or m.plain
    local out = {ok = true, project_id = p.id, kind = p.kind, step = what, elevation = ez(p.z), tiles = #cells,
                 dry_run = dry_run or nil}
    if dry_run then return out end
    local n = mark_rock(p, cells)
    local old, k = type(p.polish) == 'table' and p.polish or {}, what .. '_n'
    local tried = math.tointeger(old[k]) or 0
    if tried >= POLISH_TRIES then tried = 0 end          -- (it has rested)
    p.polish = {step = what == 'smooth' and 'smooth' or 'engraved', at = now, smooth_n = old.smooth_n, engrave_n = old.engrave_n,
                smooth_at = old.smooth_at or old.step == 'smooth' and old.at or nil, engrave_at = old.engrave_at}
    p.polish[what .. '_at'] = now
    p.polish[k] = n > 0 and tried + 1 or POLISH_TRIES
    save_projects(data, true)
    HALLS[p.id] = nil
    out.designated = n
    if n == 0 then
        -- nothing took (built floors, already done): left alone for a season
        out.note = 'nothing there could be ' .. (what == 'smooth' and 'smoothed' or 'engraved')
    end
    return out
end

-- Report section `halls`: how far each hall is finished and what it is worth (the readings, nothing read here).
function halls_report()
    local out = {list = {}, finished = 0, unread = 0, tiles = 0, smooth = 0, to_engrave = 0, engraved = 0, value = 0}
    local now = now_tick()
    for _, p in ipairs(projects_read_only().list) do
        if is_hall(p) then
            local h = hall_kept(p)
            if h then
                local step = hall_step(h, p.polish, now)
                table.insert(out.list, {id = p.id, kind = p.kind, elevation = p.z + elevation_offset(), state = step,
                    tiles = h.tiles, smooth = h.tiles > 0 and h.smooth * 100 // h.tiles or 100,
                    engraved = h.to_engrave > 0 and h.engraved * 100 // h.to_engrave or nil,
                    value = h.value, days = (now - h.at) // 1200})
                if step == 'finished' then out.finished = out.finished + 1 end
                for _, k in ipairs({'tiles', 'smooth', 'to_engrave', 'engraved', 'value'}) do out[k] = out[k] + (h[k] or 0) end
            else
                out.unread = out.unread + 1
            end
        end
    end
    return out
end
