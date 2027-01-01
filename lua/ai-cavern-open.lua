-- (0.110 5.8) The cavern way opened for good: what kept it shut for years.
--
-- Night of 24 Dec (0.109.0, four forts, six years each): no way was ever opened.
--   * B: 157 one-tile digs, then 39 rounds of "raise the bridge" / "mark the last
--     tile", all ok, none dug. The mark never vanished: DF turns a dig mark into
--     a job in its list and takes the mark off the tile, and the job waits there
--     for a miner (fort A's report: "Dig, no worker (dessource)" with 0 marked).
--     The way counted a job only once a miner held it, so a waiting one read "not
--     marked": marked again each day, and at the last tile the drawbridge raised
--     before the miner had walked down. The daily marks also ran into the loop
--     guard (80 a year: held 28 days), which then slowed every later step.
--     Now a waiting job counts as the mark it is (ai-cavern-dig jobbed), and the
--     gate stays open until the tile is dug or a danger comes.
--   * A: the drawbridge waited 1,800 days behind the way's own shut hatch. A fort
--     level touched the column, so no gate was opened for the builders, but that
--     level was itself cut off. Now a level counts only where the citizens walk.
--   * Before the last tile is dug the rock holds the cavern shut: no beast and no
--     seal keeps the hatch from the way's own builders.
--
--   on()                             the switch (caverns_open_on, sent as `open`)
--   prio(text), fresh(p, held)       a dig text at the first priority; a tile's old waiting job taken off (held: a miner's too)
--   own(d, piece, p)                 the building just placed for the way, on its record before it is linked
--   isolated(d)                      true while nothing but rock parts the undug way from the cavern
--   joined(joins)                    true, false (none the citizens walk) or nil (can't tell)
--   ahead(d, plan, place, spot)      the levers placed while the way is dug
--   dig_watch(d, left, t)            days without a tile dug, and whether every tile is due to be marked anew
--   breaching(d, st, set_pieces, dry_run, sealed)  the last tile being dug: gate kept open, or called off
--@ module = true

STALL_DAYS = 28            -- the way's dig without one tile more: every tile marked anew, the next time after twice as long
STALL_MAX = 4
JOB_WAIT_DAYS = 21         -- the last tile's job waiting this long: marked anew, the next one given twice as long
CALL_OFF_TILES = 20        -- a danger this near the cavern side: the last tile's job is taken back (marked from BREACH_CLEAR on)
FLOOD_MAX = 400            -- tiles of a hole beside the way followed: a bigger one counts as open to the cavern
ISO_TICKS = 300

local function U() return reqscript('ai-util') end
local function CW() return reqscript('ai-cavern-way') end
local function now() local ok, t = pcall(function() return U().abs_tick() end); return ok and t or 0 end

function on()
    local ok, v = pcall(function() return reqscript('ai-cavern-ways').switch('open') end)
    return not (ok and v == false)
end

function prio(text) return on() and (text .. '1') or text end

-- The tile's dig job nobody holds taken off the list, before it is marked anew. How many; and with `held`, how many stayed.
function fresh(p, held)
    if not on() then return 0 end
    local n = 0
    pcall(function()
        local gone = {}
        for _, j in require('utils').listpairs(df.global.world.jobs.list) do
            if j.pos.x == p.x and j.pos.y == p.y and j.pos.z == p.z and reqscript('ai-cavern-dig').is_dig(j)
                    and (held or not dfhack.job.getWorker(j)) then gone[#gone + 1] = j end
        end
        for _, j in ipairs(gone) do
            local okr, off = pcall(dfhack.job.removeJob, j)            -- (false without an error: it stays)
            if okr and off ~= false then n = n + 1 end
        end
        if n > 0 then reqscript('ai-builder').job_tiles(true); reqscript('ai-cavern-dig').forget() end
        n = {n, #gone - n}
    end)
    if type(n) == 'table' then return n[1], n[2] end
    return n, held and 1 or 0           -- (not read: not gone)
end

function joined(joins)
    if type(joins) ~= 'table' or #joins == 0 then return false end
    local ok, g = pcall(function() return CW().main_group() end)
    if not ok or not g or g == 0 then return nil end
    for _, j in ipairs(joins) do
        local okw, w = pcall(dfhack.maps.getWalkableGroup, xyz2pos(j.x, j.y, j.z))
        if okw and w == g then return true end
    end
    return false
end

-- (0.111) The fort's own shut in the way itself: {stair = n, tunnel = n, first}. The gate shut on them: on the stair, before
-- the raised drawbridge, or in the tunnel beyond it. Neither the fort's ground nor the cavern's: nobody counted them.
function shut_in(d, home)
    local out = {stair = 0, tunnel = 0}
    local C, p = CW(), type(d) == 'table' and d.plan
    if type(p) ~= 'table' or not home or home == 0 then return out end
    local at, bs = {}, C.bridge_spot(p)
    for _, c in ipairs(C.plan_cells(p)) do
        if c.part ~= 'top' and c.part ~= 'spur' then
            at[('%d,%d,%d'):format(c.x, c.y, c.z)] = (c.part == 'column' or c.part == 'bottom') and 'stair' or 'tunnel'
        end
    end
    if bs then at[('%d,%d,%d'):format(bs.x, bs.y, bs.z)] = nil end
    local far = dfhack.maps.getWalkableGroup(xyz2pos(p.out.x, p.out.y, p.out.z))
    for _, u in ipairs(U().citizens(false)) do
        local part = at[('%d,%d,%d'):format(u.pos.x, u.pos.y, u.pos.z)]
        local g = part and dfhack.maps.getWalkableGroup(xyz2pos(u.pos.x, u.pos.y, u.pos.z))
        if part and g ~= home and (part == 'stair' or g ~= far) then
            out[part] = out[part] + 1
            local ok, nm = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
            out.first = out.first or (ok and nm) or ('unit ' .. tostring(u.id))
        end
    end
    return out
end

-- (r2) The building just placed: its id on the way's record at once, so that a plan given up takes it down.
function own(d, piece, p)
    pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        if not b then return end
        d.own = type(d.own) == 'table' and d.own or {}
        d.own[piece] = b.id
    end)
end

-- (r2) Is the undug way still walled off from the cavern? A hole beside its stair or tunnel that no citizen
-- walks to (another dig, a pocket) is followed, through doors and hatches too: one that comes to a cavern's
-- tile, or is too big to follow, is a way in, whatever the last tile still is. Unread: no.
local OPEN_OVER = {EMPTY = true, RAMP_TOP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local OPEN_UNDER = {RAMP = true, STAIR_UP = true, STAIR_UPDOWN = true}
ISO = ISO or {}
function isolated(d)
    local p = type(d) == 'table' and d.plan
    if type(p) ~= 'table' then return false end
    local t = now()
    if ISO.started == d.started and ISO.at and t >= ISO.at and t - ISO.at < ISO_TICKS then return ISO.yes end
    local ok, yes = pcall(function()
        local C, B = CW(), reqscript('ai-builder')
        local shape = reqscript('ai-cavern-ways').rock_first(B.tile_info)       -- (nearly all of it is rock)
        local home = C.main_group()
        local ours, seen, queue, head = {}, {}, {}, 1
        local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
        local cells = C.plan_cells(p)
        for _, c in ipairs(cells) do ours[k(c.x, c.y, c.z)] = true end
        local function look(x, y, z)
            if ours[k(x, y, z)] or seen[k(x, y, z)] then return end
            seen[k(x, y, z)] = true
            local n = shape(x, y, z)
            if not n or n.shape == nil or n.shape == 'WALL' then return end
            if n.shape == 'EMPTY' then n = B.tile_info(x, y, z) or n end      -- (whether it is a cavern's air)
            if home ~= 0 and dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) == home then return end
            queue[#queue + 1] = {x, y, z, n}
        end
        for _, c in ipairs(cells) do
            if c.part ~= 'door' and c.part ~= 'top' and c.part ~= 'spur' then
                for dy = -1, 1 do for dx = -1, 1 do look(c.x + dx, c.y + dy, c.z) end end
                if c.part == 'tunnel' or c.part == 'bottom' then      -- (dug into it from over or under it since)
                    for dz, open in pairs({[1] = OPEN_OVER, [-1] = OPEN_UNDER}) do
                        local v = B.tile_info(c.x, c.y, c.z + dz)
                        if v and open[v.shape or ''] then look(c.x, c.y, c.z + dz) end
                    end
                end
            end
        end
        while queue[head] do
            local q = queue[head]
            head = head + 1
            if q[4].feature or head > FLOOD_MAX then return false end
            for dy = -1, 1 do for dx = -1, 1 do look(q[1] + dx, q[2] + dy, q[3]) end end
            -- (0.111) up and down only where there is no floor between: a pocket over the cavern was called open to it
            if OPEN_OVER[q[4].shape or ''] then look(q[1], q[2], q[3] - 1) end
            local over = shape(q[1], q[2], q[3] + 1)
            if over and OPEN_OVER[over.shape or ''] then look(q[1], q[2], q[3] + 1) end
        end
        return true
    end)
    ISO.started, ISO.at, ISO.yes = d.started, t, ok and yes == true
    return ISO.yes
end

-- Both levers beside the stair's top while the miners are at work (a top at the end
-- of its own passage has no floor yet: they are placed in their turn).
function ahead(d, plan, place, spot)
    if not on() then return 0 end
    local n = 0
    for _, k in ipairs({'lever', 'bridge_lever'}) do
        if not d[k] then
            local p = spot(plan.top)
            if not p or not place('build', 'Tl', p) then break end
            d[k], n = p, n + 1
            own(d, k, p)
        end
    end
    return n
end

-- left: the way's tiles still rock. Days since the last one was dug (told true: a mark made anew digs nothing),
-- whether the record changed, whether all are due to be marked anew.
function dig_watch(d, left, t)
    local w = type(d.dig_watch) == 'table' and d.dig_watch or nil
    if not w or w.left ~= left or t < (tonumber(w.since) or 0) then
        -- (what it waited for before stays: a fort whose miners are slow is not marked anew at every tile)
        d.dig_watch = {left = left, since = t, again = w and w.again or nil}
        return 0, true, false
    end
    local n = tonumber(w.again) or 0
    local due = t - (tonumber(w.marked) or w.since) >= STALL_DAYS * 1200 * 2 ^ math.min(n, STALL_MAX)
    return (t - w.since) // 1200, false, due
end

CALL_OFF = {breach_called_off = true, breach_again = true}

function dug_anew(d, t)
    local w = type(d.dig_watch) == 'table' and d.dig_watch or {since = t}
    w.marked, w.again = t, (tonumber(w.again) or 0) + 1
    d.dig_watch = w
end

-- The last tile marked (or its job waiting, or a miner at it). nil: under way, nothing to do.
-- A great beast in the caverns, a seal, a danger near its far side, another way open: the mark and its job
-- taken back (the rock holds), the gate shut once nobody is in the way. The gate shut by the watcher: opened
-- again once it is safe. A job left lying (or held by a miner who never comes): marked anew.
function breaching(d, st, set_pieces, dry_run, sealed)
    if not on() then return nil end
    local C, p = CW(), d.plan
    local off, stage = sealed() and 'the caverns are sealed against a great beast' or nil, 'breach_called_off'
    if not off then
        local ok, why = pcall(function() return reqscript('ai-way-guard').blocked(st) end)
        if not ok then off = 'the great beasts could not be read' else off = why end
    end
    local shut = st.hatch_closed or st.bridge_up
    local near = C.dangers_near(p.out, C.BREACH_CLEAR)
    if not off and near[1] and near[1].d <= CALL_OFF_TILES then
        off = ('%s is %d tile(s) from the cavern side'):format(near[1].name, near[1].d)
    end
    if not off then
        -- (the whole survey only before the gate opens again: a second of the game's time)
        local ok, why = pcall(function() return reqscript('ai-cavern-ways').other_way(d, shut and #near == 0 and not dry_run) end)
        if not ok then off = 'the ways into the cavern could not be checked' else off = why end
    end
    if not off then
        local since = tonumber(d.breach_tick) or tonumber(d.opened_tick) or now()
        local waits = JOB_WAIT_DAYS * 1200 * 2 ^ math.min(math.max((tonumber(d.breach_marks) or 1) - 1, 0), 3)
        if st.door_job == 'held_old' or (st.door_job == 'queued_old' and now() - since >= waits) then
            off, stage = 'its job has waited ' .. (now() - since) // 1200 .. ' days: marked anew', 'breach_again'
        end
    end
    if off then
        if dry_run then return {ok = true, dry_run = true, stage = stage, why = off} end
        local r = reqscript('ai-cavern-plug').unmark(p.door, false)
        if not r.ok then return r end
        if stage == 'breach_called_off' then d.breach_marks = 0 end
        pcall(function() reqscript('ai-cavern-dig').forget() end)
        local okb, by = pcall(function() return C.beyond(d, false) end)
        local closed
        if okb and type(by) == 'table' and (tonumber(by.n) or 0) == 0 then
            closed = set_pieces(st, true, false).ok
            if closed then d.open_for = nil end
        end
        U().site_put(C.SITE_KEY, d, true)
        return {ok = true, stage = stage, why = off, shut = closed or nil}
    end
    if not shut then return nil end
    if #near > 0 then
        return {ok = false, rejected = true, waiting = true, nothing_to_do = true,
                error = ('%s is near the cavern side: the last tile\'s digger waits'):format(near[1].name)}
    end
    if dry_run then return {ok = true, dry_run = true, stage = 'open_for_breach'} end
    local r = set_pieces(st, false, false)
    if not r.ok then
        return {ok = false, rejected = true, waiting = r.waits and true or nil,
                error = r.waits or r.error or 'the gate would not open for the diggers'}
    end
    d.open_for, d.opened_tick = 'build', now()
    U().site_put(C.SITE_KEY, d, true)
    C.watch_start()
    return {ok = true, stage = 'open_for_breach'}
end

-- The bench's facts: ready (built, on its drawbridge), shut, who is beyond.
function bench()
    local C = CW()
    local d = U().site_get(C.SITE_KEY, {})
    if type(d) ~= 'table' or type(d.plan) ~= 'table' then
        local no = type(d) == 'table' and d.refused or nil
        if not no then return {state = 'none'} end
        return {state = 'refused', why = no.why, retry_ticks = math.max(0, C.REFUSED_RETRY - (now() - (tonumber(no.tick) or 0)))}
    end
    local st = C.status(d)
    local held = st.bridge and st.bridge_linked
    -- (0.117) its hatch alone open for the gallery, the Drop's builders or one shut in on the stair: the raised drawbridge shuts it
    local shut = st.closed == true or (held and st.bridge_up) == true
    -- (0.118d) what its doorway waits for, for the bench's void
    local free
    if st.state == 'door' or st.state == 'door_building' then pcall(function() free = C.CAVERN_WAY_LOCALS.free_doors() end) end
    return {state = st.state == 'ready' and not held and 'no drawbridge' or st.state, shut = shut, beyond = C.beyond(d, shut).n, doors_free = free,
            gate = st.gate, open_for = d.open_for}
end
