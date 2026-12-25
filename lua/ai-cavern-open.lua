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
--   prio(text), fresh(p)             a dig text at the first priority; a tile's old waiting job taken off
--   joined(joins)                    true, false (none the citizens walk) or nil (can't tell)
--   ahead(d, plan, place, spot)      the levers placed while the way is dug
--   dig_watch(d, left, t)            days without a tile dug
--   breaching(d, st, set_pieces, dry_run, sealed)  the last tile being dug: gate kept open, or called off
--@ module = true

STALL_DAYS = 28            -- the way's dig without one tile more: every tile marked anew

local function U() return reqscript('ai-util') end
local function CW() return reqscript('ai-cavern-way') end
local function now() local ok, t = pcall(function() return U().abs_tick() end); return ok and t or 0 end

function on()
    local ok, v = pcall(function() return reqscript('ai-cavern-ways').switch('open') end)
    return not (ok and v == false)
end

function prio(text) return on() and (text .. '1') or text end

-- The tile's dig job nobody holds taken off the list, before it is marked anew.
function fresh(p)
    if not on() then return 0 end
    local n = 0
    pcall(function()
        local gone = {}
        for _, j in require('utils').listpairs(df.global.world.jobs.list) do
            if j.pos.x == p.x and j.pos.y == p.y and j.pos.z == p.z and reqscript('ai-cavern-dig').is_dig(j)
                    and not dfhack.job.getWorker(j) then gone[#gone + 1] = j end
        end
        for _, j in ipairs(gone) do if pcall(dfhack.job.removeJob, j) then n = n + 1 end end
        if n > 0 then reqscript('ai-builder').job_tiles(true); reqscript('ai-cavern-dig').forget() end
    end)
    return n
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
        end
    end
    return n
end

-- left: the way's tiles still rock. Days since the last one was dug.
function dig_watch(d, left, t)
    local w = type(d.dig_watch) == 'table' and d.dig_watch or nil
    if not w or w.left ~= left or t < (tonumber(w.since) or 0) then
        d.dig_watch = {left = left, since = t}
        return 0, true
    end
    return (t - w.since) // 1200, false
end

-- The last tile marked (or its job waiting, or a miner at it). nil: under way, nothing to do.
-- A great beast in the caverns or a seal: the mark taken back (the rock holds), the gate
-- shut once nobody is in the way. The gate shut by the watcher: opened again once it is safe.
function breaching(d, st, set_pieces, dry_run, sealed)
    if not on() then return nil end
    local C, p = CW(), d.plan
    local off = sealed() and 'the caverns are sealed against a great beast' or nil
    if not off then
        local ok, why = pcall(function() return reqscript('ai-way-guard').blocked(st) end)
        if not ok then off = 'the great beasts could not be read' else off = why end
    end
    if off then
        if dry_run then return {ok = true, dry_run = true, stage = 'breach_called_off', why = off} end
        local r = reqscript('ai-cavern-plug').unmark(p.door, false)
        if not r.ok then return r end
        d.breach_marks = 0
        pcall(function() reqscript('ai-cavern-dig').forget() end)
        local okb, by = pcall(function() return C.beyond(d, false) end)
        local shut
        if okb and type(by) == 'table' and (tonumber(by.n) or 0) == 0 then
            shut = set_pieces(st, true, false).ok
            if shut then d.open_for = nil end
        end
        U().site_put(C.SITE_KEY, d)
        return {ok = true, stage = 'breach_called_off', why = off, shut = shut or nil}
    end
    if not (st.hatch_closed or st.bridge_up) then return nil end
    local near = C.dangers_near(p.out, C.BREACH_CLEAR)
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
    U().site_put(C.SITE_KEY, d)
    C.watch_start()
    return {ok = true, stage = 'open_for_breach'}
end

-- The bench's facts: ready (built, on its drawbridge), shut, who is beyond.
function bench()
    local C = CW()
    local d = U().site_get(C.SITE_KEY, {})
    if type(d) ~= 'table' or type(d.plan) ~= 'table' then return {state = 'none', why = type(d) == 'table' and d.refused and d.refused.why or nil} end
    local st = C.status(d)
    local held = st.bridge and st.bridge_linked
    return {state = st.state == 'ready' and not held and 'no drawbridge' or st.state, shut = st.closed == true,
            beyond = C.beyond(d, st.closed == true).n}
end
