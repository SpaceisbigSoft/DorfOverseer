-- ai-builder-projects-finish: a project's steps on order: dedicate, retarget, prioritize, unmark; furnish
-- (a well refused), finish (what waits is dropped or kept), engrave.
--
-- (r8) A part of ai-builder, not a script of its own: cut from ai-builder-projects.lua
-- (which had grown to 164 KB) at a section boundary, the code as it stood. ai-builder.lua
-- loads it into its own environment right after the part before it (PARTS), so every
-- name here is reqscript('ai-builder').name and the hub's helpers are in reach.
-- The top-level locals the ai-builder-projects files share come through
-- PROJECTS_PART_LOCALS (the same functions).

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-projects-finish'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local ez = ez

local function find(data, id)
    for _, p in ipairs(data.list) do
        if p.id == id then return p end
    end
end

-- (0.89) The temple location quickfort just made for a project's zone,
-- dedicated to the deity (or religion) a petition asked for. Returns the
-- location id, or false if none was found. Swapped by the tests.
-- (0.110 6.3) The zone is looked for on its whole rectangle: a cruciform hall's corner is rock nobody has seen, which
-- quickfort leaves out of the zone, so all three shrines of the night of 24 Dec answered "failed: false" and serve any god.
local function zones_of_cell(c, a, z)
    local w, h = tostring(c.text):match('%((%d+)x(%d+)%)$')
    local out, seen = {}, {}
    for y = 0, (tonumber(h) or 1) - 1 do
        for x = 0, (tonumber(w) or 1) - 1 do
            for _, b in ipairs(dfhack.buildings.findCivzonesAt({x = a.x + c.x + x, y = a.y + c.y + y, z = z}) or {}) do
                if not seen[b] then seen[b] = true; table.insert(out, b) end
            end
        end
    end
    return out
end

local function temple_at(p, wanted, visit)
    local site = dfhack.world.getCurrentSite()
    local a = anchor_of(p)
    for _, c in ipairs(cells_of(p, 'zone')) do
        for _, z in ipairs(zones_of_cell(c, a, p.z)) do
            if z.location_id and z.location_id >= 0 then
                for _, loc in ipairs(site.buildings) do
                    if loc.id == z.location_id and (not wanted or wanted == loc.id) and df.abstract_building_type[loc:getType()] == 'TEMPLE' then
                        local done = visit(loc, z)
                        if done then return done end
                    end
                end
            end
        end
    end
    return false
end

local function exact_temple_location(p)
    local ids, locations, found = p.petition_zone_ids, p.petition_location_ids, nil
    if not ids or not locations then
        return p.petition_location and temple_at(p, p.petition_location, function(loc) return loc.id end)
    end
    local ambiguous = temple_at(p, p.petition_location, function(loc, z)
        if z.id >= ids.first and z.id < ids.after and loc.id >= locations.first and loc.id < locations.after then
            if found and found ~= loc.id then return true end
            found = loc.id
        end
    end)
    return not ambiguous and found
end

local function next_petition_ids()
    local site = dfhack.world.getCurrentSite()
    return math.tointeger(df.global.building_next_id), site and math.tointeger(site.next_building_id)
end

local function place_exact_temple(data, p, cells)
    if not p.petition_location and not p.petition_zone_ids then
        local readable, existing = pcall(temple_at, p, nil, function(loc) return loc.id end)
        if not readable or existing then return false end
        local read, first, location_first = pcall(next_petition_ids)
        if not (read and first and location_first) then return false end
        local a = anchor_of(p)
        pcall(quickfort_apply, 'zone', cells, p.z, a.x, a.y)
        local checked, after, location_after = pcall(next_petition_ids)
        if not (checked and after and after > first) then return false end
        -- The zone and its temple must both come from this Quickfort call.
        p.petition_zone_ids = {first = first, after = after}
        if location_after and location_after > location_first then
            p.petition_location_ids = {first = location_first, after = location_after}
        end
        save_projects(data, true)
    end
    local checked, owned = pcall(exact_temple_location, p)
    if not checked or type(owned) ~= 'number' then return false end
    p.petition_location = owned
    return true
end

function dedicate_temple(p, pr, wanted)
    local exact = pr.prayer_exact and reqscript('ai-shrine')
    return temple_at(p, wanted, function(loc)
        if exact and exact.dedicated(loc, pr) then return loc.id end
        local kind = df.religious_practice_type[loc.deity_type]
        if kind == 'WORSHIP_HFID' or kind == 'RELIGION_ENID' then return end
        if pr.religion then
            loc.deity_type = df.religious_practice_type.RELIGION_ENID
            loc.deity_data.Religion = pr.religion
        else
            loc.deity_type = df.religious_practice_type.WORSHIP_HFID
            loc.deity_data.Deity = pr.deity_hf
        end
        if not exact or exact.dedicated(loc, pr) then return loc.id end
    end)
end

-- (0.92) A hall still being dug for a petition that something else has
-- answered meanwhile (region2: the player made the metalsmiths' guildhall
-- while the AI dug one) is given to the next petition instead: its params
-- and its zone (placed only once the digging is done) change. target:
-- {profession = 'FARMER'} or {deity_hf = n} or {religion = n}.
function retarget_hall(id, target, dry_run)
    local data = load_projects()
    local p = find(data, id)
    if not p or p.kind ~= 'temple' then return {ok = false, rejected = true, error = 'no such hall project'} end
    if p.phase ~= 'dig' or p.zone_tries or p.petition_location or p.petition_zone_ids then
        return {ok = false, rejected = true, error = 'the hall has already begun furnishing or zoning'}
    end
    if (p.summary or {}).shrine_role then
        return {ok = false, rejected = true, error = 'the shrine or ceremonial temple keeps its purpose'}
    end
    local loc
    if target.profession then
        if not tostring(target.profession):match('^[%u_]+$') then return {ok = false, rejected = true, error = 'bad profession'} end
        loc = 'location=guildhall profession=' .. target.profession:lower()
    elseif target.deity_hf or target.religion then
        loc = 'location=temple'
    else
        return {ok = false, rejected = true, error = 'retarget_hall needs profession, deity_hf or religion'}
    end
    local changed = 0
    for _, c in ipairs(type(p.cells) == 'table' and p.cells.zone or {}) do
        if type(c.text) == 'string' and c.text:find('location=') then
            c.text = c.text:gsub('m{[^}]*}', 'm{' .. loc .. '}', 1)
            changed = changed + 1
        end
    end
    if changed == 0 then return {ok = false, rejected = true, error = 'the hall has no location zone'} end
    local out = {ok = true, project_id = id, zone = loc, dry_run = dry_run or nil}
    if dry_run then return out end
    p.params = type(p.params) == 'table' and p.params or {}
    p.params.profession, p.params.deity_hf, p.params.religion = target.profession, target.deity_hf, target.religion
    p.params.prayer_exact = target.prayer_exact
    if target.profession then p.shrine_claim = nil end
    if type(p.summary) == 'table' then
        p.summary.guildhall = target.profession and target.profession:lower() or nil
        p.summary.deity_hf, p.summary.religion = target.deity_hf, target.religion
    end
    save_projects(data, true)
    return out
end

local DIGS = {Dig = true, CarveUpwardStaircase = true, CarveDownwardStaircase = true, CarveUpDownStaircase = true,
              CarveRamp = true, DigChannel = true}
local function digs(j)
    local kind = df.job_type and df.job_type[j.job_type]
    return type(kind) ~= 'string' or DIGS[kind] == true      -- (not known: as before)
end

-- (0.104.134) the dig jobs on a level's tiles that nobody holds taken away,
-- and DF makes them again from the designation; (0.104.135) DF drops a tile's
-- dig designation with its job: each such tile is designated again at `level`
-- (a dig priority 1-7, or '' for the default). Returns how many were taken.
-- (R37 1b) one helper for prioritize_project's renewal and free_dig_jobs.
-- (0.107.1) and the staircase down to the level (p.stairs), a well's stairs and
-- gallery: they lie outside the level's own tiles, so neither the raise nor the
-- renewal ever touched them. Night of 23 Dec, six forts: every level under the
-- main stair stood 14 to 55 days at "0 of 212 dug" with one job, the staircase,
-- at priority 4, while each raise answered "210 tiles" (tiles nobody could reach yet).
-- A shaft's step or a gallery tile not designated may be held on purpose: left out.
-- (0.109.5) But DF clears the designation once it has made the job (dig.cpp reads the jobs for it), so each tile that
-- stood as "Dig, no worker" was taken for a held one: 24 Dec, A, B and F: each of the 26 asks for a well or a way in freed 0 and
-- renewed 0, the shafts' own channels among them, which were never looked at. A tile with a dig job counts now,
-- unless the shaft's order holds it back.
function way_tiles(p)
    local out, jobs = {}, nil
    local a, h = anchor_of(p), type(p.held) == 'table' and p.held or nil
    local function being_dug(x, y, z)
        jobs = jobs or job_tiles(true)
        local j = jobs[x .. ',' .. y .. ',' .. z]
        if not j or not digs(j) then return false end
        if h and z == h.z and (x == a.x and y == a.y or h.stair and x == h.stair.x and y == h.stair.y) then return false end
        return not (type(p.up) == 'table' and type(well_up_waits) == 'function' and well_up_waits(p, x, y, z))
    end
    local function add(x, y, z, key, done, held)
        if not (x and y and z) then return end
        local t = tile_info(x, y, z)
        if t and not done(t.shape) and not (held and not t.designated and not being_dug(x, y, z)) then
            table.insert(out, {x = x, y = y, z = z, key = key})
        end
    end
    if type(p.stair) == 'table' then
        for _, c in ipairs(type(p.stairs) == 'table' and p.stairs or {}) do
            local key = c.text == 'u' and 'u' or 'i'
            add(p.stair.x + (c.dx or 0), p.stair.y + (c.dy or 0), c.z, key, function(sh)
                return sh == 'STAIR_UPDOWN' or (key == 'u' and sh == 'STAIR_UP')
            end)
        end
    end
    for _, c in ipairs(type(p.shaft_stairs) == 'table' and p.shaft_stairs or {}) do
        local want = STAIR_SHAPES and STAIR_SHAPES[c.key]
        if want then add(c.x, c.y, c.z, c.key, function(sh) return sh == want or sh == 'STAIR_UPDOWN' end, true) end
    end
    for _, g in ipairs(type(p.gallery) == 'table' and p.gallery or {}) do
        add(g.x, g.y, g.z or p.z, 'd', function(sh) return sh ~= 'WALL' end, true)
    end
    -- (0.109.5) the shaft's channels under the well's own (that one is renew_well_dig's)
    for _, zk in ipairs(type(p.shaft) == 'table' and p.shaft or {}) do
        if zk ~= p.z then
            add(a.x, a.y, zk, 'h', function(sh) return sh ~= 'WALL' and sh ~= 'FLOOR' and sh ~= 'RAMP' end, true)
        end
    end
    -- (0.107.4) a winter cistern's chamber, one level down: with the hole open its stalled dig jobs were in nobody's reach
    for _, c in ipairs(type(p.chamber) == 'table' and p.chamber or {}) do
        add(c.x, c.y, c.z, 'd', function(sh) return sh ~= 'WALL' end)
    end
    return out
end

function renew_dig_jobs(p, level)
    local anchor, at = anchor_of(p), {}
    if p.dig_done ~= 'open' then
        local keys = stair_keys(p)              -- (0.109.2) a stair cell stays a stair
        for x, col in pairs(layouts.tiles_from_dig(cells_of(p, 'dig'))) do
            for y in pairs(col) do
                -- (0.109 review) rock still: on a tile dug out a job is another's (a wall, furniture)
                local t = tile_info(anchor.x + x, anchor.y + y, p.z)
                if t and t.shape == 'WALL' then at[(anchor.x + x) .. ',' .. (anchor.y + y) .. ',' .. p.z] = keys[x .. ',' .. y] or 'd' end
            end
        end
    end
    for _, c in ipairs(way_tiles(p)) do at[c.x .. ',' .. c.y .. ',' .. c.z] = c.key end
    return renew_dig_at(at, level)
end

-- the same for any tiles: {['x,y,z'] = dig key}
function renew_dig_at(at, level)
    local gone, cleared, link = 0, {}, df.global.world.jobs.list.next
    while link do
        local j, nxt = link.item, link.next
        local key = j and digs(j) and at[j.pos.x .. ',' .. j.pos.y .. ',' .. j.pos.z]     -- (0.118) a smoothing there is another's
        if key then
            local okw, w = pcall(dfhack.job.getWorker, j)
            if okw and not w then        -- (R37 1b) an unreadable worker is left alone
                local pos = {x = j.pos.x, y = j.pos.y, z = j.pos.z, key = key}
                if pcall(dfhack.job.removeJob, j) then
                    gone = gone + 1
                    table.insert(cleared, pos)
                end
            end
        end
        link = nxt
    end
    if gone > 0 then pcall(job_tiles, true) end      -- (0.109) the jobs removed are freed: not kept for this moment's other readers
    for _, c in ipairs(cleared) do
        local t = tile_info(c.x, c.y, c.z)
        if t and not t.designated and (c.key ~= 'd' or t.shape == 'WALL') then
            pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = c.key .. tostring(level or '')}}, c.z, c.x, c.y)
        end
    end
    return gone
end

-- Dig finished -> place doors, furniture, workshops, stockpiles and zones.
-- (0.104.110) Dig jobs on a stalled level let go of their workers, so other
-- miners take them (a dwarf who took a job and then lay in the hospital for
-- years held it all along). Returns {ok, freed}.
-- (R37 1b) and the jobs nobody holds are taken away and their tiles
-- designated again (renew_dig_jobs, at the level's raised priority or its
-- own): F's were_cells level sat 47 days on "Dig, no worker" jobs and this
-- answered "freed 0" every time. The caller asks only after its stall
-- (dig_stall_days with nothing dug). Returns {ok, freed, renewed}: workers
-- let go and jobs renewed, counted apart. A channel level (dig_done 'open')
-- is never renewed: its tiles are floors a plain 'd' can't designate again.
function free_dig_jobs(id)
    local data = load_projects()
    local p = find(data, id)
    if not p then return {ok = false, rejected = true, error = 'no such AI project'} end
    if p.phase ~= 'dig' then return {ok = false, rejected = true, error = 'project is not being dug'} end
    local renewed = 0
    do
        local level = p.dig_pri or (type(p.params) == 'table' and p.params.pri) or ''
        local okr, gone = pcall(renew_dig_jobs, p, level)      -- (0.107.1) of a channel level only the way to it
        renewed = okr and gone or 0
    end
    local anchor, tiles = anchor_of(p), {}
    for x, col in pairs(layouts.tiles_from_dig(cells_of(p, 'dig'))) do
        for y in pairs(col) do tiles[(anchor.x + x) .. ',' .. (anchor.y + y) .. ',' .. p.z] = true end
    end
    for _, c in ipairs(way_tiles(p)) do tiles[c.x .. ',' .. c.y .. ',' .. c.z] = true end
    local freed, held = 0, {}
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        -- (0.109.1) a dig alone: one asleep, at a drink or carrying a patient over a tile dug out was cancelled whole
        if j and digs(j) and tiles[j.pos.x .. ',' .. j.pos.y .. ',' .. j.pos.z] then
            local okw, w = pcall(dfhack.job.getWorker, j)
            if okw and w then table.insert(held, {j = j, w = w}) end
        end
        link = link.next
    end
    -- (0.109) removeWorker answers false for a dig (no building): it was counted as freed, and its miner kept it.
    -- Now cancelled whole, its tile marked again (ai-util drop_job)
    for _, h in ipairs(held) do
        local ok, let = pcall(dfhack.job.removeWorker, h.j, 0)
        if ok and let == false then
            ok, let = pcall(function() return h.w.job.current_job.id == h.j.id and util_module().drop_job(h.w) end)
        end
        if ok and let ~= false then freed = freed + 1 end
    end
    if freed > 0 then pcall(job_tiles, true) end
    return {ok = true, freed = freed, renewed = renewed}
end

-- (0.104.128) the tiles of an open level still to dig raised to priority `pri`
-- (0.109 review) lower (yield_dig): down to it, and only what is marked for digging now (a
-- tile DF or the player took off is not marked again)
-- (0.109.5) hurry: the ruler's level at the urgent priority, while the fort itself needs one of its kind; lower with
-- 4-7 puts his back (brain/ruler_hurry)
function prioritize_project(id, pri, dry_run, lower, hurry)
    local asked = math.tointeger(pri)
    pri = math.max(1, math.min(3, math.tointeger(pri) or URGENT_DIG_PRIORITY))
    local data = load_projects()
    local p = find(data, id)
    if not p then return {ok = false, rejected = true, error = 'no such AI project'} end
    if p.phase ~= 'dig' then return {ok = false, rejected = true, error = 'project is not being dug'} end
    -- (0.109) the ruler's level: DF's ordinary priority at most, never before the fort's
    if is_ruler(p) then pri = hurry == true and URGENT_DIG_PRIORITY or lower and math.max(4, math.min(7, asked or 4)) or 4 end
    -- (0.105.30 live fixes) a channel level (a well's hole, dig_done 'open'):
    -- its tile is a floor to channel, which this (WALL tiles, 'd') can't raise
    -- and would turn into a plain dig; the brain no longer asks for wells
    -- (0.119) but a cavern well's stairs, gallery and shaft (way_tiles: never a level held back): the War-hold's stood 299 days at 4
    local shaft = p.dig_done == 'open'
    if shaft and type(p.shaft_stairs) ~= 'table' then
        return {ok = false, rejected = true, error = 'a channel (a well\'s hole) is not raised: nothing to dig in rock'}
    end
    -- (0.104.134) the dig jobs DF made before at the old priority keep it: those
    -- nobody holds are taken away, and DF makes them again from the raised
    -- designation (Teacheroar's hospital: raised to 2, still 0 of 175 dug 18
    -- days on, its one job "no worker"); (0.104.135) each tile designated
    -- again at the new priority. (R37 1b) renew_dig_jobs, shared with free_dig_jobs.
    local function renew_jobs(level) return renew_dig_jobs(p, level) end
    -- (0.118c) the hall it hangs on, another level's, before it (ai-builder-floors-keep); never for the ruler's
    local function hall_first(level) return not lower and level < 4 and type(hall_way_first) == 'function' and hall_way_first(p, level) or 0 end
    if not lower and p.dig_pri and p.dig_pri <= pri then          -- done before: its old jobs renewed
        if dry_run then return {ok = true, dry_run = true, already = true, priority = p.dig_pri} end
        local okr, gone = pcall(renew_jobs, p.dig_pri)
        local nhall = hall_first(p.dig_pri)
        return {ok = true, already = true, priority = p.dig_pri, tiles = 0, renewed = okr and gone or 0, hall = nhall > 0 and nhall or nil}
    end
    local anchor, cells, keys = anchor_of(p), {}, stair_keys(p)
    for x, col in pairs(shaft and {} or layouts.tiles_from_dig(cells_of(p, 'dig'))) do
        for y in pairs(col) do
            local t = tile_info(anchor.x + x, anchor.y + y, p.z)
            if t and t.shape == 'WALL' and (not lower or t.designated and not t.marked) then
                table.insert(cells, {x = x, y = y, text = (keys[x .. ',' .. y] or 'd') .. pri})
            end
        end
    end
    local way = {}                           -- (0.107.1) the staircase down to it first of all
    for _, c in ipairs(way_tiles(p)) do
        local t = lower and tile_info(c.x, c.y, c.z)
        if not lower or t and t.designated and not t.marked then table.insert(way, c) end
    end
    if lower and #cells == 0 and #way == 0 then
        p.dig_pri = pri
        if shaft and type(p.params) == 'table' then p.params.pri = pri end
        save_projects(data, true)
    end
    if #cells == 0 and #way == 0 then return {ok = false, rejected = true, error = 'nothing left to dig'} end
    if dry_run then return {ok = true, dry_run = true, tiles = #cells, way = #way, priority = pri} end
    local n, nway = 0, 0
    if #cells > 0 then n = stat(quickfort_apply('dig', cells, p.z, anchor.x, anchor.y), 'dig_designated') end
    for _, c in ipairs(way) do
        local okq, st = pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = c.key .. pri}}, c.z, c.x, c.y)
        nway = nway + (okq and stat(st, 'dig_designated') or 0)
    end
    n = n + nway
    if n == 0 then return {ok = false, error = 'the game took none of the tiles at the new priority'} end
    p.dig_pri = pri
    if shaft then p.params = type(p.params) == 'table' and p.params or {}; p.params.pri = pri end      -- (its levels still to be marked take it)
    save_projects(data, true)
    local okr, gone = pcall(renew_jobs, pri)
    local nhall = hall_first(pri)
    return {ok = true, tiles = n, way = nway > 0 and nway or nil, hall = nhall > 0 and nhall or nil, priority = pri, renewed = okr and gone or 0}
end

-- (0.109) Every level raised above priority `pri` put back to it (ai-werecells
-- others_wait), its unworked jobs renewed at it. A channel (a well's hole) stays, a cavern well's shaft doesn't.
function yield_dig(pri)
    local ids, out = {}, {}
    for _, p in ipairs(load_projects().list) do
        if p.phase == 'dig' and (p.dig_done ~= 'open' or type(p.shaft_stairs) == 'table') and tonumber(p.dig_pri) and p.dig_pri < pri then
            table.insert(ids, p.id)
        end
    end
    for _, id in ipairs(ids) do
        local ok, r = pcall(prioritize_project, id, pri, false, true)
        if ok and r.ok then
            table.insert(out, id)
            local p = find(load_projects(), id)      -- (0.118) and another level's hall that was raised with it
            if p and type(hall_way_first) == 'function' then pcall(hall_way_first, p, pri, true) end
        end
    end
    return out
end

-- (0.105.35) A tile's marker-only (blueprint) dig designation made a real
-- one, so the dwarves dig it: only where a dig designation stands under the
-- marker (nothing new is designated). True when it was changed.
function make_dig_real(x, y, z)
    local des, occ = dfhack.maps.getTileFlags(x, y, z)
    if not des or not occ or not occ.dig_marked or des.dig == df.tile_dig_designation.No then return false end
    occ.dig_marked = false
    local blk = dfhack.maps.getTileBlock(x, y, z)
    if blk then blk.flags.designated = true end      -- DF looks for new dig jobs in this block
    return true
end

-- (0.105.35) An AI level whose dig tiles are marker-only designations (DF's
-- blueprint mode, or quickfort's marker setting): nobody digs them. Each one
-- of the project's own tiles made a real designation; the dry run counts them.
function unmark_project_dig(id, dry_run)
    local data = load_projects()
    local p = find(data, id)
    if not p then return {ok = false, rejected = true, error = 'no such AI project'} end
    if p.phase ~= 'dig' then return {ok = false, rejected = true, error = 'project is not being dug'} end
    local anchor, spots = anchor_of(p), {}
    for x, col in pairs(layouts.tiles_from_dig(cells_of(p, 'dig'))) do
        for y in pairs(col) do table.insert(spots, {anchor.x + x, anchor.y + y, p.z}) end
    end
    if type(p.stair) == 'table' then
        for _, c in ipairs(p.stairs or {}) do table.insert(spots, {p.stair.x + (c.dx or 0), p.stair.y + (c.dy or 0), c.z}) end
    end
    -- (0.105.36 D3) and the tiles dig_progress keeps: a cavern well's shaft
    -- (at the anchor), a way in's or well's shaft stairs, a gallery out to it
    for _, zk in ipairs(type(p.shaft) == 'table' and p.shaft or {}) do table.insert(spots, {anchor.x, anchor.y, zk}) end
    for _, c in ipairs(type(p.shaft_stairs) == 'table' and p.shaft_stairs or {}) do
        table.insert(spots, {c.x, c.y, c.z})
    end
    for _, g in ipairs(type(p.gallery) == 'table' and p.gallery or {}) do table.insert(spots, {g.x, g.y, g.z or p.z}) end
    for _, c in ipairs(type(p.chamber) == 'table' and p.chamber or {}) do table.insert(spots, {c.x, c.y, c.z}) end   -- (r2 h2)
    local marked = {}
    for _, q in ipairs(spots) do
        local t = tile_info(q[1], q[2], q[3])
        if t and t.marked and not stage_held(p, q[1], q[2], q[3]) then table.insert(marked, q) end      -- (0.120) one held for another plan stays
    end
    -- (0.118) as a lost step: a way in from outside is not opened on while the gates are watched
    if #marked > 0 and way_in_shut(p) then return {ok = false, rejected = true, waiting = true, error = 'the gate watcher is armed: the way in stays marked only until the alarm is over'} end
    if #marked == 0 then return {ok = false, rejected = true, error = 'none of its tiles is a marker designation'} end
    if dry_run then return {ok = true, dry_run = true, tiles = #marked} end
    local n = 0
    for _, q in ipairs(marked) do
        local ok, done = pcall(make_dig_real, q[1], q[2], q[3])
        if ok and done then n = n + 1 end
    end
    -- (0.105.36 D3) tried: a way in's marker tile left after this counts as
    -- a missing step (next_step), so the way in can end
    p.unmark_tried = true
    p.unmark_failed = n == 0 or nil        -- (0.118) an ordinary level's marks count as rock then (rock_left)
    save_projects(data, true)
    if n == 0 then return {ok = false, error = 'none of the marker designations could be made real'} end
    return {ok = true, tiles = n, marked = #marked}
end

-- (0.104.110) a level 90%+ dug whose last tiles haven't moved for weeks
-- (Teacheroar's tomb level: 235 of 240 for three game years, holding one of
-- the two building slots) is furnished without them when the brain says so
STALLED_SHARE = 0.9

-- (0.105.24) The game wouldn't place the well over the dug hole. Was: the
-- project cancelled for good at the first refusal, with no word on why (C,
-- F, 3 Nov). Now the refusal says what the game shows there (the tile and
-- the two below by DF's tiletype names, its four sides, a building on it,
-- quickfort's counts: `diagnosis`, kept in the project as `well_diag`), and
-- it is tried again before it is given up:
--   1. no floor on any side (quickfort's well test): a landing dug beside the
--      shaft's top (well_landing), the project back to digging, then furnished;
--   2. otherwise again a day later (WELL_RETRY_DAYS), WELL_REFUSALS_MAX times
--      in all; then cancelled, the last diagnosis in the error.
-- A refusal that will be tried again comes back with `retry` (the brain
-- doesn't take it for "no well can be placed").
WELL_REFUSALS_MAX = 3
WELL_RETRY_DAYS = 1

function well_refused(data, p, results, qf_build)
    local a = anchor_of(p)
    -- the well there after all (placed, the count read wrong): furnished
    local okb, here = pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(a.x, a.y, p.z))
        return b ~= nil and b:getType() == df.building_type.Well
    end)
    if okb and here then
        p.phase = 'furnish'
        p.furnish_started = {year = now_tick() // 403200, tick = now_tick() % 403200}
        save_projects(data, true)
        return {ok = true, project_id = p.id, placed = results, note = 'the well stands there already'}
    end
    local okd, diag = pcall(well_diagnosis, a.x, a.y, p.z)
    diag = okd and diag or {text = 'unreadable: ' .. tostring(diag):sub(1, 100)}
    diag.quickfort = qf_build
    diag.build = results.build
    p.well_refusals = (tonumber(p.well_refusals) or 0) + 1
    p.well_diag = diag
    local where = ('x%d y%d z%d'):format(a.x, a.y, ez(p.z))
    -- 1. no floor beside it: a landing dug (once)
    local stair = type(p.shaft_stairs) == 'table' and p.shaft_stairs[1] or nil
    if not well_floor_beside(a.x, a.y, p.z, nil, stair) and not p.landing then
        local galls = {}
        for _, g in ipairs(type(p.gallery) == 'table' and p.gallery or {}) do galls[g.x .. ',' .. g.y] = true end
        local land, lwhy = well_landing(a.x, a.y, p.z, stair, galls)
        local pri = type(p.params) == 'table' and p.params.pri or ''
        if land then
            local okq, s = pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd' .. (pri or '')}}, p.z, land.x, land.y)
            if okq and stat(s, 'dig_designated') == 1 then
                p.landing = {x = land.x, y = land.y}
                p.gallery = type(p.gallery) == 'table' and p.gallery or {}
                table.insert(p.gallery, {x = land.x, y = land.y})
                save_projects(data, true)
                return {ok = false, retry = true, project_id = p.id, placed = results, diagnosis = diag,
                        landing = p.landing,
                        error = ('the game would not put the well over the hole at %s yet: no floor beside it (%s); '
                            .. 'a floor is dug beside it at x%d y%d, then the well again'):format(where, diag.text, land.x, land.y)}
            end
            diag.landing_refused = true
        else
            diag.no_landing = lwhy
        end
    end
    -- 2. again a day later, WELL_REFUSALS_MAX times in all
    if p.well_refusals < WELL_REFUSALS_MAX then
        p.well_retry_at = now_tick() + WELL_RETRY_DAYS * 1200
        save_projects(data, true)
        return {ok = false, retry = true, project_id = p.id, placed = results, diagnosis = diag,
                refusals = p.well_refusals,
                error = ('the game would not put the well over the hole at %s (%d of %d tries; %s): tried again in a day')
                    :format(where, p.well_refusals, WELL_REFUSALS_MAX, diag.text)}
    end
    -- given up (a new well would only dig another hole). (0.105.33 B4) Marked
    -- refused: the brain tries again later, and well_spots_unreached keeps a
    -- new well off this spot (a revived cavern well may still take it up)
    p.phase = 'cancelled'
    p.refused = true
    p.cancelled_year = df.global.cur_year
    p.cancelled_tick = now_tick()   -- (0.105.47) a cavern well's cooldown counts from here (ai-well-safety)
    save_projects(data, true)
    return {ok = false, project_id = p.id, placed = results, diagnosis = diag, refusals = p.well_refusals,
            error = ('the game would not place the well over the hole at %s (%d tries; %s)'):format(
                where, p.well_refusals, diag.text)}
end

-- (0.118 q-ore) A workshops level's shops, each as soon as its own room is dug, while the rest of the level is still rock.
-- Eight new forts of 26 and 27 Dec: the level with the furnaces and the forge took 35 to 212 days from the ask to its last
-- tile (median 66), beside the beds and the halls; a Deep mine's had 172 of 198 tiles on day 154 and the last on
-- day 268. Nothing is dug sooner for it, no slot is taken.
-- A shop is ready when its 3x3 is dug floor with nothing on it, no tile of the level in the ring round it is rock (nobody
-- has to come through), and a dwarf can walk there. EARLY_TRIES times, then it waits for the level's own furnishing.
EARLY_TRIES = 2
function early_shops(p)
    local ready = {}
    if type(p) ~= 'table' or p.kind ~= 'workshops' or p.phase ~= 'dig' then return ready end
    local names, a = {}, anchor_of(p)
    for name, key in pairs(layouts.WORKSHOPS) do names[key] = name end
    local own, groups = layouts.tiles_from_dig(cells_of(p, 'dig')), nil
    for _, c in ipairs(cells_of(p, 'build')) do
        local name = names[c.text]
        local tries = type(p.early) == 'table' and tonumber(p.early[c.x .. ',' .. c.y]) or 0
        local ok = name ~= nil and tries < EARLY_TRIES
        for dx = -2, 2 do
            for dy = -2, 2 do
                if ok then
                    local x, y = c.x + dx, c.y + dy
                    local mine = own[x] ~= nil and own[x][y] == true
                    local foot = math.abs(dx) < 2 and math.abs(dy) < 2
                    if foot or mine then
                        local t = tile_info(a.x + x, a.y + y, p.z)
                        if not t or t.shape == 'WALL' or t.designated then ok = false
                        elseif foot and (t.shape ~= 'FLOOR' or t.building or t.liquid or t.hidden) then ok = false end
                    end
                end
            end
        end
        if ok then
            if not groups then
                groups = {}
                for _, cp in ipairs(citizen_positions()) do
                    local g = walk_group(cp.x, cp.y, cp.z)
                    if g and g ~= 0 then groups[g] = true end
                end
            end
            local g = walk_group(a.x + c.x, a.y + c.y, p.z)
            if g and groups[g] then table.insert(ready, {cell = c, name = name}) end
        end
    end
    return ready
end

function furnish_early(id, buildingplan_on, dry_run)
    OFFSET = elevation_offset()
    local data = load_projects()
    local p = find(data, id)
    if not p or p.kind ~= 'workshops' or p.phase ~= 'dig' then
        return {ok = false, rejected = true, error = 'not a workshops level being dug'}
    end
    if not buildingplan_on then
        return {ok = false, rejected = true, error = 'buildingplan is off: furniture without materials would vanish'}
    end
    local a, placed = anchor_of(p), {}
    for _, r in ipairs(early_shops(p)) do
        if dry_run then
            table.insert(placed, r.name)
        else
            local ok, s = pcall(quickfort_apply, 'build', {r.cell}, p.z, a.x, a.y)
            p.early = type(p.early) == 'table' and p.early or {}
            local k = r.cell.x .. ',' .. r.cell.y
            p.early[k] = (tonumber(p.early[k]) or 0) + 1
            if ok and stat(s, 'build_designated') == 1 then table.insert(placed, r.name) end
        end
    end
    if not dry_run then save_projects(data, true) end
    if #placed == 0 then return {ok = false, rejected = true, error = 'none of its shops can be placed yet'} end
    return {ok = true, dry_run = dry_run or nil, project_id = id, early = placed}
end

HOSPITAL_ZONE_TRIES = 3
function furnish_project(id, buildingplan_on, stalled, fill_now)
    OFFSET = elevation_offset()
    local data = load_projects()
    local p = find(data, id)
    if not p then return {ok = false, rejected = true, error = 'no such AI project'} end
    if p.phase ~= 'dig' then
        return {ok = false, rejected = true, error = ('project is already %s'):format(p.phase)}
    end
    -- (0.105.33, L4) a way in has nothing to furnish: finished when every step is dug
    if p.kind == 'way_in' then
        return {ok = false, rejected = true, error = 'a way in is finished when every step is dug, never furnished'}
    end
    pcall(job_tiles, true)      -- (0.109) as projects_report
    local prog = dig_progress(p)
    local rock = rock_left(p, prog)                                      -- (0.118) as next_step
    local accept_rock = rock ~= nil and rock * 5 <= prog.total and prog.shaft_open ~= false    -- (0.104.13) never over a closed shaft
    if stalled and prog.dug >= STALLED_SHARE * prog.total and prog.shaft_open ~= false then
        accept_rock = true
    end
    if p.ward_from or p.ward_layout or p.shrine_claim or p.cottage_court then accept_rock = false end  -- all the lanes must be open
    if prog.dug < prog.total and not accept_rock then
        return {ok = false, rejected = true,
                error = ('digging not finished (%d of %d tiles)'):format(prog.dug, prog.total)}
    end
    if not buildingplan_on then
        return {ok = false, rejected = true,
                error = 'buildingplan is off: furniture without materials would vanish'}
    end
    if p.cottage_court then
        local ok, ready = pcall(function()
            return reqscript('ai-cottage-court').ready(reqscript('ai-builder'), p, data)
        end)
        if not (ok and ready) then
            local now = df.global.cur_year * 403200 + df.global.cur_year_tick
            local since = tonumber(p.cottage_wait)
            if not since or since > now then
                since = now
                p.cottage_wait = now
                save_projects(data, true)
            end
            if now - since >= 7 * 1200 then
                local cancelled = cancel_project(id)
                if cancelled.ok then
                    return {ok = false, rejected = true, project_id = id,
                            error = 'the cottage court had no dry way home for seven days and was cancelled'}
                end
                return cancelled
            end
            return {ok = false, retry = true, project_id = id,
                    error = 'the whole cottage court needs a dry, open way home'}
        end
        p.cottage_wait = nil
    end
    local wait = stage_handover(p)              -- (0.120, package 1) dry, and reached, before anybody lives in it
    if wait then return wait end
    -- (item28) a winter cistern: the well over it and its pond zone (which fills
    -- it) only once nobody stands in the chamber (B: its miner was sealed in)
    if p.kind == 'well' and type(p.chamber) == 'table' then
        local okw, who = pcall(filled_well_occupant, p)
        if not okw then      -- (0.107.4) not known is not empty: no water on a miner nobody could look for
            return {ok = false, rejected = true, occupied_unknown = true,
                    error = 'could not read whether a dwarf is still in the winter cistern\'s chamber: '
                        .. 'the pond zone and the well over it wait'}
        end
        if who then
            return {ok = false, rejected = true, occupied = true,
                    error = ('a dwarf is still in the winter cistern\'s chamber (x%d y%d elevation %d): '
                        .. 'the well and its pond zone wait until they are out'):format(who.x, who.y, ez(who.z))}
        end
    end
    -- (0.107.2 y2) a winter cistern filled before its well is built: first the pond
    -- zone alone, then the well once it holds enough (ai-builder-wells-place)
    local filled_zone = false
    if p.kind == 'well' and p.fill_first == true and type(filled_well_filling) == 'function' then
        local f = filled_well_filling(p)
        if not f then
            local okz, sz = pcall(quickfort_apply, 'zone', cells_of(p, 'zone'), p.z, anchor_of(p).x, anchor_of(p).y)
            if okz and stat(sz, 'zone_designated') >= 1 then
                local n = filled_well_keep_filling(p)
                p.filling = {year = now_tick() // 403200, tick = now_tick() % 403200}
                if not save_projects(data) then return {ok = false, error = 'could not save the project with the fort'} end
                return {ok = true, project_id = p.id, filling = true, pond = n}
            end
            p.fill_first = nil               -- no zone on the hole: the well and its zone together, as before
        elseif not filled_well_ready(f, fill_now) then
            return {ok = false, rejected = true, filling = f,
                    error = ('the winter cistern is filling (%d/7 after %d days): its well waits'):format(f.depth, f.days)}
        else
            filled_zone = true
        end
    end
    local results, qf_build = {}, nil
    local wards = (p.ward_from or p.ward_layout) and reqscript('ai-wards')
    local shrine = p.shrine_claim and reqscript('ai-shrine')
    local pr = type(p.params) == 'table' and p.params or {}
    local exact = p.kind == 'temple' and pr.prayer_exact == true and pr.religion ~= nil
    if p.ward_location then
        local ok, parent = pcall(wards.parent, p)
        if not ok then return {ok = false, retry = true, project_id = id, error = 'the first ward could not be read'} end
        if not parent then
            cancel_project(id)
            return {ok = false, rejected = true, project_id = id, error = 'the first ward is gone, so its bay was cancelled'}
        end
    end
    local modes = filled_zone and {'build', 'place'} or {'build', 'place', 'zone'}
    if p.zone_tries then modes = {'zone'} end      -- (0.107.4) its furniture is placed: only the zone again
    for _, mode in ipairs(modes) do
        local cells = cells_of(p, mode)
        if #cells > 0 then
            local ok, s
            if mode == 'zone' and exact and not shrine then
                ok = place_exact_temple(data, p, cells)
                results.zone = ok and 1 or 0
            elseif mode == 'zone' and ((wards and wards.placed_zone(p)) or (shrine and shrine.zone(p))) then
                ok, results.zone = true, 1
            else
                local dance_first = mode == 'zone' and p.dance_floor and tonumber(df.global.building_next_id)
                ok, s = pcall(quickfort_apply, mode, cells, p.z, anchor_of(p).x, anchor_of(p).y)
                results[mode] = ok and stat(s, mode .. '_designated') or ('failed: ' .. tostring(s))
                if dance_first then pcall(function()
                    reqscript('ai-working-halls').bind_dance(p, dance_first, tonumber(df.global.building_next_id))
                end) end
            end
            -- (0.105.24) quickfort's own counts for a well (which of its tests said no)
            if mode == 'build' and p.kind == 'well' and ok and type(s) == 'table' then
                qf_build = {}
                for k, v in pairs(s) do
                    local okv, n = pcall(function() return v.value end)
                    if okv and type(n) == 'number' and n ~= 0 then qf_build[tostring(k)] = n end
                end
            end
        end
    end
    -- smoothing (a dig-mode designation) goes on at the same time, but only
    -- on the level's own tiles and on rock that is still untouched rock (the
    -- player may have dug next to the level since it was started)
    local own = layouts.tiles_from_dig(cells_of(p, 'dig'))
    local a = anchor_of(p)
    local smooth = {}
    for _, c in ipairs(cells_of(p, 'smooth')) do
        if (own[c.x] and own[c.x][c.y]) or natural_wall(tile_info(a.x + c.x, a.y + c.y, p.z)) then
            table.insert(smooth, c)
        end
    end
    pcall(function() smooth = reqscript('ai-feat-smooth').keep_off(smooth, p.z, a.x, a.y) end)   -- (0.109.1) not under what was just placed
    if #smooth > 0 then
        local ok, s = pcall(quickfort_apply, 'dig', smooth, p.z, anchor_of(p).x, anchor_of(p).y)
        results.smooth = ok and stat(s, 'dig_designated') or ('failed: ' .. tostring(s))
    end
    -- (0.89) a temple asked for by a petition: its new location dedicated
    -- (D0, G6) and a landmark's level zoned as a temple (params.zone)
    if not shrine and (p.kind == 'temple' or (p.kind == 'landmark' and pr.zone == 'temple'))
            and (pr.deity_hf or pr.religion) and results.zone and results.zone ~= 0 then
        local okd, ded = pcall(dedicate_temple, p, pr, exact and p.petition_location or nil)
        results.dedicated = okd and ded or ('failed: ' .. tostring(ded))
    end
    if exact and not shrine and type(results.dedicated) ~= 'number' then
        p.zone_tries = (tonumber(p.zone_tries) or 0) + 1
        if p.zone_tries >= HOSPITAL_ZONE_TRIES and cancel_project(id).ok then
            return {ok = false, rejected = true, project_id = id, error = 'the petition temple could not be dedicated and was cancelled'}
        end
        save_projects(data, true)
        return {ok = false, retry = true, project_id = id, error = 'the petition temple waits for its exact dedication'}
    end
    if shrine then
        local ok, ready = pcall(function()
            local loc = shrine.zone(p)
            if not loc then return false end
            if not shrine.dedicated(loc, pr) then
                results.dedicated = dedicate_temple(p, pr, loc.id)
            end
            return shrine.dedicated(loc, pr)
        end)
        if not (ok and ready) then
            p.zone_tries = (tonumber(p.zone_tries) or 0) + 1
            if p.zone_tries >= HOSPITAL_ZONE_TRIES and cancel_project(id).ok then
                return {ok = false, rejected = true, project_id = id, error = 'the prayer room could not be zoned and was cancelled'}
            end
            save_projects(data, true)
            return {ok = false, retry = true, project_id = id, error = 'the prayer room waits for its zone and dedication'}
        end
    end
    if p.kind == 'well' and results.build ~= 1 then
        return well_refused(data, p, results, qf_build)
    end
    -- (r2 h2) a winter cistern's pond zone: kept filling
    if p.kind == 'well' and type(p.chamber) == 'table' and type(filled_well_keep_filling) == 'function' then
        local okf, n = pcall(filled_well_keep_filling, p)
        results.pond = okf and n or ('failed: ' .. tostring(n))
    end
    -- (0.105.47, I7b) a tomb level's tombs take the fort's dead from the start
    -- (automatic burial was found off on free tombs twice in B)
    if p.kind == 'tombs' then
        pcall(function() results.burial = reqscript('ai-welfare').open_tombs(own_areas(p)).opened end)
    end
    -- (0.107.4) a hospital whose zone the game did not take is a room with beds and no
    -- hospital: nothing asked for the zone again, and the brain dug a second hospital
    -- level. The zone alone again on the next asks, HOSPITAL_ZONE_TRIES in all.
    if p.ward_location then
        local ok, joined = pcall(function() return wards.join(p, wards.placed_zone(p)) end)
        if not (ok and joined) then
            p.zone_tries = (tonumber(p.zone_tries) or 0) + 1
            if p.zone_tries >= HOSPITAL_ZONE_TRIES then
                local cancelled = cancel_project(id)
                if cancelled.ok then
                    return {ok = false, rejected = true, project_id = id, placed = results,
                            error = 'the bay could not join the first ward and the project was cancelled'}
                end
            end
            save_projects(data, true)
            return {ok = false, retry = true, project_id = id, placed = results, error = 'the bay has not joined the first ward'}
        end
    end
    if p.kind == 'hospital' and #cells_of(p, 'zone') > 0 and (tonumber(results.zone) or 0) < 1
            and (tonumber(p.zone_tries) or 0) + 1 < HOSPITAL_ZONE_TRIES then
        p.zone_tries = (tonumber(p.zone_tries) or 0) + 1
        save_projects(data, true)
        return {ok = false, retry = true, project_id = id, placed = results,
                error = ('the game did not take the hospital\'s zone (try %d of %d): asked again')
                    :format(p.zone_tries, HOSPITAL_ZONE_TRIES)}
    end
    p.phase = 'furnish'
    p.furnish_started = {year = now_tick() // 403200, tick = now_tick() % 403200}
    local saved = save_projects(data, true)
    return {ok = true, project_id = id, placed = results,
            warning = (not saved) and 'not recorded' or nil}
end

-- Furnishing finished (everything built, or nothing to build, e.g. a storage
-- level) -> done. Reports never change anything, so the overseer asks.
-- (0.104.12) decor_only: finished while only statues wait (they stay planned
-- and go up when there's stone; the slot goes to the next level). Enxah's
-- suites held a building slot 257 days for 4 statues with no stone to carve.
DECOR_ONLY = {Statue = true}
-- (0.105.51) give_up: a workshops level whose only missing pieces are
-- workshops (or furnaces) that waited on and on for their piece (R3: every
-- fort held 2-5 of its 5 slots with Millstones waiting >1000 days for a
-- millstone nobody made): the waiting ones are taken off (a planned one
-- holds what it already has, a mechanism) and the level finished
GIVE_UP_KINDS = {Workshop = true, Furnace = true}

-- (y2 W3) never taken off a level whatever the brain asks (the brain's
-- planner_slots.KEEP_KINDS): a well and its lid, and a way's pieces, which
-- often belong to another module (a shaft gate's lever, a cistern's floodgate)
KEEP_KINDS = {Well = true, Hatch = true, Trap = true, Lever = true, Floodgate = true, Door = true, Bridge = true,
              GrateWall = true, GrateFloor = true, BarsVertical = true, BarsFloor = true, Weapon = true,
              Support = true, SiegeEngine = true, AnimalTrap = true, GearAssembly = true, AxleHorizontal = true,
              AxleVertical = true, ScrewPump = true, WaterWheel = true, Windmill = true, Rollers = true}

-- (y2 W3) A test of whether building b is one the level placed itself: a floor
-- level's own room tiles (own_tile_test), else one of its own build cells
-- (cells.build, from its anchor) under b. nil when the level has no build cells
-- (an older record: everything in its area counts, as before).
function own_build_test(p)
    local mine = own_tile_test(p)
    if mine then return mine end
    local a = anchor_of(p)
    local cells = cells_of(p, 'build')
    if type(a) ~= 'table' or #cells == 0 then return nil end
    local pts = {}
    for _, c in ipairs(cells) do
        if type(c) == 'table' and math.tointeger(c.x) and math.tointeger(c.y) then
            table.insert(pts, {x = a.x + c.x, y = a.y + c.y})
        end
    end
    return function(b)
        for _, q in ipairs(pts) do
            if q.x >= b.x1 and q.x <= b.x2 and q.y >= b.y1 and q.y <= b.y2 then return true end
        end
        return false
    end
end

-- (R2 h3) kinds: the building kinds to take off (GIVE_UP_KINDS when nil): a parked
-- level's pieces nothing in the fort can make, or that never came in a year
-- (y2 W3) only pieces the level placed itself (own_build_test), never a KEEP_KINDS one
function drop_waiting_shops(p, kinds)
    local a, n = p.area, 0
    local list = {}
    local mine = own_build_test(p)      -- (layout B: its room tiles; else its own build cells)
    kinds = kinds or GIVE_UP_KINDS
    for _, b in ipairs(df.global.world.buildings.all) do
        local name = df.building_type[b:getType()] or ''
        if b.z == a.z and b.x1 >= a.x1 and b.x2 <= a.x2 and b.y1 >= a.y1 and b.y2 <= a.y2
                and (not mine or mine(b))
                and not b.flags.exists and kinds[name] and not KEEP_KINDS[name]
                and is_planned(b) then
            table.insert(list, b)
        end
    end
    for _, b in ipairs(list) do
        if pcall(dfhack.buildings.deconstruct, b) then n = n + 1 end
    end
    return n
end

-- (r2h7) leave_planned: the stuck sweep's give-up of a level furnishing for
-- months with pieces of any kind waiting: finished, its slot freed, the waiting
-- pieces left planned (with give_up too, the waiting workshops taken off first).
-- Not a well level. (R2 h3) drop: with give_up, building kinds (e.g. {'Bed','Box'})
-- that may be taken off besides the workshops (say which: `dropped_kinds`)
function finish_project(id, decor_only, stalled, give_up, drop, leave_planned)
    local data = load_projects()
    local p = find(data, id)
    -- (merge32) a dug way in finishes from its dig (nothing to furnish)
    if p and p.kind == 'way_in' and p.phase == 'dig' then
        p.phase = 'done'
        save_projects(data, true)
        if p.stair_work then pcall(stair_work_ended, p) end      -- (0.120 p2b)
        if p.hall_link then pcall(hall_link_ended, p) end        -- (0.120 p6) ai-builder-halllinks
        return {ok = true, project_id = id, phase = 'done'}
    end
    if not p or p.phase ~= 'furnish' then
        return {ok = false, rejected = true, error = 'not a project being furnished'}
    end
    local f = furnish_progress(p)
    local kinds = GIVE_UP_KINDS
    local dropped_kinds
    if give_up and type(drop) == 'table' then
        kinds = {}
        for k in pairs(GIVE_UP_KINDS) do kinds[k] = true end
        for _, k in ipairs(drop) do
            -- (y2 W3) a KEEP_KINDS piece is never taken off: it stays waiting (refused below)
            if type(k) == 'string' and df.building_type[k] ~= nil and not KEEP_KINDS[k] then kinds[k] = true end
        end
    end
    local left, only_shops = false, true
    for name, n in pairs(f.waiting or {}) do
        if n > 0 and not (decor_only and DECOR_ONLY[name]) then left = true end
        if n > 0 and not kinds[name] then only_shops = false end
        if n > 0 and kinds[name] then
            dropped_kinds = dropped_kinds or {}
            table.insert(dropped_kinds, name)
        end
    end
    local dropped, kept
    if leave_planned and left and not (give_up and only_shops) then
        if p.kind == 'well' then
            return {ok = false, rejected = true, error = 'a well level is not given up while its well waits (the well rule orders its parts)'}
        end
        if give_up then
            local okd, n = pcall(drop_waiting_shops, p, kinds)
            dropped = okd and n or 0
        end
        kept = math.max(0, f.placed - f.done - (dropped or 0))
        -- falls through to finish
    elseif give_up and left and only_shops then
        local okd, n = pcall(drop_waiting_shops, p, kinds)
        dropped = okd and n or 0
        if dropped_kinds then table.sort(dropped_kinds) end
        -- falls through to finish
    elseif give_up then
        return {ok = false, rejected = true,
                error = left and (kinds == GIVE_UP_KINDS and 'pieces other than workshops still waiting'
                                  or 'pieces other than those named still waiting')
                        or 'no workshop waiting to give up'}
    -- (0.104.141) stalled: everything placed, nothing missing, buildings DF
    -- never finished (a 20-bed hospital at 30 of 31 for 134 days): finished,
    -- the slot freed; DF goes on building what is placed
    elseif stalled and not left and f.placed > 0 then
        -- falls through to finish
    elseif f.done < f.placed and (left or not decor_only) then
        return {ok = false, rejected = true, error = ('%d buildings still waiting'):format(f.placed - f.done)}
    end
    -- Engraving still to come: the project frees its slot but stays on the
    -- list until the walls are smooth enough to engrave.
    if p.dance_floor and not p.dance_floor.zone then
        pcall(function() reqscript('ai-working-halls').bind_dance(p) end)
    end
    p.phase = #cells_of(p, 'engrave') > 0 and 'decorate' or 'done'
    if p.phase == 'decorate' then p.decorate_started = {year = now_tick() // 403200, tick = now_tick() % 403200} end
    save_projects(data, true)
    -- (0.105.47, I7b) and again once its coffins stand: every tomb takes the fort's dead
    local burial
    if p.kind == 'tombs' then
        pcall(function() burial = reqscript('ai-welfare').open_tombs(own_areas(p)).opened end)
    end
    -- (layout B) a floor level's pile rooms are booked for their shops (ai-builder-floorpiles.lua)
    if p.floor and type(floor_book_piles) == 'function' then pcall(floor_book_piles, p) end
    return {ok = true, project_id = id, phase = p.phase, burial = burial, dropped = dropped,
            dropped_kinds = dropped and dropped_kinds or nil,
            left_planned = kept}   -- (r2h7)
end

-- (r8) handed on to the ai-builder-projects files after this one (ai-builder-projects-founding)
PROJECTS_PART_LOCALS = {find = find}
