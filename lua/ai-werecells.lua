-- ai-werecells: the werebeast cells behind drawbridges (0.105.115 item24).
--
-- A werebeast changed at the full moon is a building destroyer (level 2,
-- the DF wiki): it breaks doors, hatches and furniture, so a cell held by
-- a locked door holds it only until it reaches the door. Walls hold, and a
-- raised drawbridge is a wall no building destroyer can break. The
-- were_cells level (ai-layouts-kinds were_cells) digs 2x2 cells off a
-- corridor, each with a 1-tile drawbridge on its doorway, a lever on the
-- corridor tile in front of it and (R37 item3) a cage trap beside the
-- lever (no bed since R37 item2); its saved cells (cells.were) name each
-- cell's box, bridge, lever and cage traps (wereN(2x2), werebridgeN,
-- wereleverN, werecageN: none in an older level). A cell is ready without
-- its cage traps: they only catch what comes out as it turns back.
--
--   cells(data)          every cell of those levels: {key, project, i, x1..y2, z, bridge, lever}
--   cell_state(c)        its bridge and lever now: built, linked, raised, moving, link_job
--   ready(c)             a cell moon_cell may use: built, linked, lowered, still, and
--                        (R29 W8) sealed: no way out but its bridge (sealed(c));
--                        cell_state's joined: raised, yet DF's walk map joins it to the lever
--   find(key) / zone_of(c)  a cell by its key; the cell as a box for moon_cell's zone code
--   set_raised(c, up, dry_run)  the lever pulled once (ai-gates pull_instant: DFHack's
--                        `lever pull --instant`, no dwarf) toward the state asked;
--                        never while anyone is on the bridge tile (raising flings
--                        them, lowering destroys what lies under it) nor (R32 a)
--                        while one of the fort's own is next to it or about to
--                        cross it (own_near)
--   link(dry_run)        the action were_cells: each built lever not yet linked is
--                        linked to its bridge (ai-gates link_lever: a mechanic's job)
--   report(held)         the threats section's were.were_cells (R37 item3: cage_traps,
--                        cage_traps_built when the level has any)
--   piece_ids()          the bridges and levers, for ai-threats' claimed_doors
--
-- Tests replace building_at, occupied, own_near, pull, lever_links and projects.
--@ module = true

LEVER_NAME = 'AI were cell lever'
BRIDGE_NAME = 'AI were cell'
REPORT_ROWS = 12

-- (0.105.48 r2) constructBuilding is in library/lua/dfhack/buildings.lua, added to
-- dfhack.buildings only by this require (without it, only after buildingplan loaded it)
pcall(function() require('dfhack.buildings') end)

local function gates() return reqscript('ai-gates') end

-- the AI's levels (read only)
function projects()
    return reqscript('ai-builder').projects_read_only()
end

local function parse(text)
    local i, w, h = text:match('^were(%d+)%((%d+)x(%d+)%)$')
    if i then return 'room', tonumber(i), tonumber(w), tonumber(h) end
    i = text:match('^werebridge(%d+)$')
    if i then return 'bridge', tonumber(i) end
    i = text:match('^werelever(%d+)$')
    if i then return 'lever', tonumber(i) end
    i = text:match('^werecage(%d+)$')          -- (R37 item3)
    if i then return 'cage', tonumber(i) end
    return nil
end

function cells(data)
    local out = {}
    pcall(function()
        data = data or projects()
        for _, p in ipairs(type(data) == 'table' and type(data.list) == 'table' and data.list or {}) do
            local a = type(p) == 'table' and (p.anchor or p.stair) or nil
            if a and p.kind == 'were_cells' and p.phase ~= 'cancelled' and type(p.cells) == 'table'
                    and type(p.cells.were) == 'table' then
                local ax, ay, z = tonumber(a.x), tonumber(a.y), tonumber(p.z)
                local by = {}
                for _, c in ipairs(ax and ay and z and p.cells.were or {}) do
                    local what, i, w, h = parse(tostring(c.text))
                    if what and tonumber(c.x) and tonumber(c.y) then
                        local r = by[i] or {project = p.id, i = i, z = z, phase = p.phase}
                        by[i] = r
                        local x, y = ax + c.x, ay + c.y
                        if what == 'room' then
                            r.x1, r.y1, r.x2, r.y2 = x, y, x + w - 1, y + h - 1
                        elseif what == 'cage' then
                            r.cages = r.cages or {}
                            table.insert(r.cages, {x = x, y = y, z = z})
                        else
                            r[what] = {x = x, y = y, z = z}
                        end
                    end
                end
                for i, r in pairs(by) do
                    if r.x1 and r.bridge and r.lever then
                        r.key = ('were:%s:%d'):format(tostring(p.id), i)
                        table.insert(out, r)
                    end
                end
            end
        end
    end)
    table.sort(out, function(a, b) return a.key < b.key end)
    return out
end

-- (R37 item6) The were_cells levels still being dug or furnished (not
-- cancelled, not done): F, 5 Dec, the urgent cells sat at 0 of 32 tiles for
-- 47 days while the civilian alarm kept the miners in the shelter, and six
-- cursed dwarves changed. ai-society puts their tiles in the AI shelter.
function open_levels(data)
    local out = {}
    pcall(function()
        data = data or projects()
        for _, p in ipairs(type(data) == 'table' and type(data.list) == 'table' and data.list or {}) do
            if type(p) == 'table' and p.kind == 'were_cells' and (p.phase == 'dig' or p.phase == 'furnish') then
                table.insert(out, p)
            end
        end
    end)
    return out
end

SHELTER_CELL_MAX = 32          -- one cell's w or h at most (a bad record never floods the burrow)

-- (R37 item6) A were_cells level's own tiles, each once: its dig cells (the
-- level and the corridor to it), its build cells (bridges, levers, beds),
-- its links and the stair it is dug from. {x, y, z}
function level_tiles(p)
    local out, seen = {}, {}
    pcall(function()
        local a = p.anchor or p.stair
        local ax, ay, z = tonumber(a and a.x), tonumber(a and a.y), tonumber(p.z)
        local function put(x, y, zz)
            local k = x .. ',' .. y .. ',' .. zz
            if not seen[k] then
                seen[k] = true
                table.insert(out, {x = x, y = y, z = zz})
            end
        end
        local cells = type(p.cells) == 'table' and p.cells or {}
        if ax and ay and z then
            for _, phase in ipairs({'dig', 'build'}) do
                for _, c in ipairs(type(cells[phase]) == 'table' and cells[phase] or {}) do
                    local cx, cy = tonumber(c.x), tonumber(c.y)
                    if cx and cy then
                        local w, h = tostring(c.text):match('%((%d+)x(%d+)%)')
                        w = math.max(1, math.min(SHELTER_CELL_MAX, tonumber(w) or 1))
                        h = math.max(1, math.min(SHELTER_CELL_MAX, tonumber(h) or 1))
                        for dx = 0, w - 1 do
                            for dy = 0, h - 1 do put(ax + cx + dx, ay + cy + dy, z) end
                        end
                    end
                end
            end
            for _, l in ipairs(type(p.links) == 'table' and p.links or {}) do
                if tonumber(l.x) and tonumber(l.y) then put(ax + tonumber(l.x), ay + tonumber(l.y), z) end
            end
        end
        local st = p.stair
        local sx, sy = tonumber(type(st) == 'table' and st.x), tonumber(type(st) == 'table' and st.y)
        for _, c in ipairs(sx and sy and type(p.stairs) == 'table' and p.stairs or {}) do
            if tonumber(c.z) then put(sx, sy, tonumber(c.z)) end
        end
    end)
    return out
end

-- (R37 item6) a cursed (or changed) citizen alive: ai-threats' were list in
-- short. Unreadable: false (nothing added).
function curse_known()
    local okT, TH = pcall(reqscript, 'ai-threats')
    local cursed = okT and type(TH) == 'table' and type(TH.were_cursed) == 'function' and TH.were_cursed or nil
    local okc, list = pcall(function() return reqscript('ai-util').citizens(false, true) end)
    if not okc or type(list) ~= 'table' then return false end
    for _, u in ipairs(list) do
        local ok, yes = pcall(function()
            if dfhack.units.isDead(u) then return false end
            if u.enemy.normal_race ~= -1 and u.enemy.normal_race ~= u.race then return true end
            if cursed and cursed(u) then return true end
            return dfhack.units.isNightCreature(u) and not dfhack.units.isBloodsucker(u)
        end)
        if ok and yes == true then return true end
    end
    return false
end

local function sky_open(x, y, z)
    local ok, out = pcall(function() return dfhack.maps.getTileFlags(xyz2pos(x, y, z)).outside end)
    return ok and out == true
end

SHELTER_MAX_TILES = 2000       -- tiles looked at a call at most

-- (R37 item6) {levels, tiles, added, already, excluded, urgent, cursed,
-- dry_run}: the open were_cells levels' tiles (level_tiles) put in burrow b
-- (the AI shelter; ai-society calls it), but only while a cursed citizen is
-- known or one of the levels is urgent (levels = 0: nothing to do), and
-- never a tile the shelter leaves out: in the margin of (or on the stair
-- of) an entrance not shut (ai-society shelter_near_entrance, fill_shelter's
-- rule; open: its open_entrances, nil: read now), or open to the sky.
function add_to_shelter(b, open, dry_run)
    local r = {levels = 0, tiles = 0, added = 0, already = 0, excluded = 0, dry_run = dry_run or nil}
    if not b then return r end
    local levels = open_levels()
    local okv, vaults = pcall(function() return reqscript('ai-feat-weres').open_tiles() end)   -- (0.106 weres)
    vaults = okv and type(vaults) == 'table' and vaults or {}
    if #levels + #vaults == 0 then return r end
    local urgent = false
    for _, p in ipairs(levels) do if p.urgent == true then urgent = true end end
    local cursed = curse_known() == true
    if not urgent and not cursed then return r end
    r.levels, r.urgent, r.cursed = #levels + #vaults, urgent or nil, cursed or nil
    r.vaults = #vaults > 0 and #vaults or nil
    local okS, S = pcall(reqscript, 'ai-society')
    S = okS and type(S) == 'table' and S or {}
    if open == nil then
        local oko, list = pcall(S.open_entrances)
        open = oko and type(list) == 'table' and list or {}
    end
    local sets = {}
    for _, p in ipairs(levels) do table.insert(sets, level_tiles(p)) end
    for _, v in ipairs(vaults) do table.insert(sets, v) end
    for _, set in ipairs(sets) do
        for _, t in ipairs(set) do
            if r.tiles >= SHELTER_MAX_TILES then break end
            r.tiles = r.tiles + 1
            local okn, near = pcall(S.shelter_near_entrance, open, t.x, t.y, t.z)
            if not okn or near or sky_open(t.x, t.y, t.z) then      -- (the margin unread: left out)
                r.excluded = r.excluded + 1
            else
                local oki, inside = pcall(dfhack.burrows.isAssignedTile, b, xyz2pos(t.x, t.y, t.z))
                if oki and inside == true then
                    r.already = r.already + 1
                elseif dry_run then
                    r.added = r.added + 1
                elseif pcall(dfhack.burrows.setAssignedTile, b, xyz2pos(t.x, t.y, t.z), true) then
                    r.added = r.added + 1
                end
            end
        end
    end
    return r
end

function find(key, list)
    for _, c in ipairs(list or cells()) do
        if c.key == key then return c end
    end
    return nil
end

-- the cell as a box moon_cell's zone code reads (in_zone, burrow tiles, cell_spot)
function zone_of(c)
    return {id = c.key, x1 = c.x1, y1 = c.y1, x2 = c.x2, y2 = c.y2, z = c.z, were = true}
end

-- the bridge or lever standing on a tile, or nil
function building_at(pos, kind)
    local out
    pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(pos.x, pos.y, pos.z))
        if not b then return end
        local t = b:getType()
        if kind == 'bridge' and t == df.building_type.Bridge then out = b end
        if kind == 'lever' and t == df.building_type.Trap and b.trap_type == df.trap_type.Lever then out = b end
        -- (R37 item3) a cage trap (a df without the name finds none)
        local ct = df.trap_type.CageTrap
        if kind == 'cage' and ct ~= nil and t == df.building_type.Trap and b.trap_type == ct then out = b end
    end)
    return out
end

local function built(b)
    local ok, yes = pcall(function() return b:getBuildStage() >= b:getMaxBuildStage() end)
    return ok and yes or false
end

function lever_links()
    local ok, l = pcall(function() return gates().lever_links() end)
    return ok and type(l) == 'table' and l or {}
end

function cell_state(c, links)
    local st = {key = c.key, built = false, linked = false, raised = false, moving = false}
    local br, lv = building_at(c.bridge, 'bridge'), building_at(c.lever, 'lever')
    st.bridge_id, st.lever_id = br and br.id or nil, lv and lv.id or nil
    st.built = (br and lv and built(br) and built(lv)) and true or false
    if br then
        pcall(function()
            local f = br.gate_flags
            st.raised = ((f.raised and not f.lowering) or f.raising) and true or false
            st.moving = (f.raising or f.lowering) and true or false
        end)
    end
    if st.raised and not st.moving then
        local okj, j = pcall(joined, c)
        if okj and j then st.joined = true end      -- (R29 W8) raised, yet DF walks out
    end
    if br and lv then
        for _, l in ipairs((links or lever_links())[br.id] or {}) do
            if l == lv.id then st.linked = true end
        end
        pcall(function()
            for _, j in ipairs(lv.jobs) do
                if j.job_type == df.job_type.LinkBuildingToTrigger then st.link_job = true end
            end
        end)
    end
    return st
end

-- (R29 W8) F, 25 Nov 17:21-17:27: Besmar locked behind a raised bridge,
-- found turned nine levels down. Is the cell shut on every side but its
-- bridge? Every tile round its box on its level (diagonals too: DF walks
-- diagonally) a wall; its own tiles floor (no stair, ramp or hole); above
-- each of them and above the bridge a roof (no open space, ramp top or
-- down stair: a climber or a stair goes up). (A weremole digs nothing: no
-- creature of DF tunnels; a changed were breaks buildings, not walls, and
-- a raised bridge is a wall it cannot break.) true, false and why, or nil
-- when the tiles can't be read. Tests replace shape_at.
local OPEN_ABOVE = {EMPTY = true, RAMP_TOP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
function sealed(c)
    if type(c) ~= 'table' or not (c.x1 and c.y1 and c.x2 and c.y2 and c.z) then return nil end
    local z = c.z
    local br = c.bridge or {}
    local function inside(x, y) return x >= c.x1 and x <= c.x2 and y >= c.y1 and y <= c.y2 end
    for y = c.y1 - 1, c.y2 + 1 do
        for x = c.x1 - 1, c.x2 + 1 do
            local s = shape_at(x, y, z)
            if s == nil then return nil end
            if inside(x, y) then
                if s ~= 'FLOOR' then return false, ('the cell\'s own tile %d,%d,%d is %s, not floor'):format(x, y, z, s) end
                local up = shape_at(x, y, z + 1)
                if up == nil then return nil end
                if OPEN_ABOVE[up] then return false, ('open above the cell at %d,%d,%d (%s)'):format(x, y, z + 1, up) end
            elseif not (x == br.x and y == br.y) and s ~= 'WALL' then
                return false, ('the cell\'s side %d,%d,%d is %s, not wall'):format(x, y, z, s)
            end
        end
    end
    if br.x and br.y then
        local up = shape_at(br.x, br.y, z + 1)
        if up and OPEN_ABOVE[up] then return false, ('open above the bridge at %d,%d,%d (%s)'):format(br.x, br.y, z + 1, up) end
    end
    return true
end

-- (R29 W8) raised and still: does DF still walk from inside the cell to the
-- lever's tile in front of it? true (joined: the raise holds nothing), false,
-- nil (can't tell). Tests replace walk_group.
function walk_group(x, y, z)
    local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end)
    g = ok and tonumber(g) or 0
    return g ~= 0 and g or nil
end
function joined(c)
    local out
    for y = c.y1, c.y2 do
        for x = c.x1, c.x2 do
            local g = walk_group(x, y, c.z)
            if g and out == nil then
                local gl = c.lever and walk_group(c.lever.x, c.lever.y, c.lever.z)
                if gl then out = (g == gl) end
            end
        end
    end
    return out
end

function ready(c, links)
    local st = cell_state(c, links)
    -- (R29 W8) a cell with a way out besides its bridge is never ready (can't tell: as before)
    local okq, shut, why = pcall(sealed, c)
    if okq and shut == false then st.open = why end
    return st.built and st.linked and not st.raised and not st.moving and not st.open and true or false, st
end

-- anyone (any living unit) on the tile; can't tell: yes
function occupied(pos)
    local ok, yes = pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            if u.pos.x == pos.x and u.pos.y == pos.y and u.pos.z == pos.z and not dfhack.units.isDead(u) then
                return true
            end
        end
        return false
    end)
    return not ok or yes
end

function pull(lever_id)
    local ok, done = pcall(function() return gates().pull_instant(lever_id) end)
    return ok and done or false
end

-- (R32 a) E, 26 Nov 04:08, 07:01, 09:14: three passers-by (an administrator,
-- a stonecrafter, a fisherdwarf) killed by the were cells' bridges seconds
-- after moon_cell moved them, the bridge tile empty when it looked. DFHack's
-- `lever pull --instant` only skips the dwarf's job: it hands the linked
-- bridge the lever's state (setTriggerState) and DF moves it over the next
-- ticks, so the bridge comes up or down a moment after the check; a unit
-- moving onto the tile is still on the tile it left (pos changes on
-- arrival). So a bridge waits while one of the fort's own (a citizen, a
-- tame animal, a peaceful guest of the fort's civ: ai-gates-watch
-- own_on_bridge's test) is on its tile, on any tile next to it but the
-- cell's own (the werebeast inside), or has the tile in its path's next
-- PATH_STEPS steps (or as the path's end). nil, or why it waits; can't
-- tell: it waits. Tests replace this (or units.active, isCitizen, isDanger).
PATH_STEPS = 6
local function own_unit(u, civ)
    local okc, cit = pcall(dfhack.units.isCitizen, u, true)
    if not ((okc and cit) or (civ ~= nil and u.civ_id == civ)) then return false end
    local okd, danger = pcall(dfhack.units.isDanger, u)
    return not (okd and danger)
end

function own_near(c)
    local b = c.bridge
    local function inside(x, y) return c.x1 and x >= c.x1 and x <= c.x2 and y >= c.y1 and y <= c.y2 end
    local function on(p) return p and p.x == b.x and p.y == b.y and p.z == b.z end
    local ok, why = pcall(function()
        local okv, civ = pcall(function() return df.global.plotinfo.civ_id end)
        civ = okv and civ or nil
        for _, u in ipairs(df.global.world.units.active) do
            if not dfhack.units.isDead(u) and own_unit(u, civ) then
                local p = u.pos
                local dx, dy = math.abs(p.x - b.x), math.abs(p.y - b.y)
                if p.z == b.z and dx <= 1 and dy <= 1 and not inside(p.x, p.y) then
                    return ('unit %s is %s'):format(tostring(u.id),
                        (dx == 0 and dy == 0) and 'on the cell\'s bridge tile' or 'next to the cell\'s bridge')
                end
                local okp, crosses = pcall(function()
                    local pp = u.path.path
                    local n = 0
                    for i, x in ipairs(pp.x) do
                        if n >= PATH_STEPS then break end
                        n = n + 1
                        if on({x = x, y = pp.y[i], z = pp.z[i]}) then return true end
                    end
                    return on(u.path.dest)
                end)
                if okp and crosses then
                    return ('unit %s is on its way over the cell\'s bridge'):format(tostring(u.id))
                end
            end
        end
        return nil
    end)
    if not ok then return 'the units near the bridge could not be read' end
    return why
end

-- The bridge raised (up) or lowered: true, or false and why. (R32 a) At
-- most one pull per call: an instant pull hands the bridge the lever's
-- state, so a lever out of step with its bridge leaves it as it was, and
-- the next call (the tiles looked at again) pulls again; a second pull in
-- the same call could send a bridge already on its way straight back down,
-- onto whoever stepped on it. Never while anyone is on the bridge tile or
-- one of the fort's own is near it (own_near). A bridge still on its way
-- to the state asked: true, 'raising' / 'lowering' (not yet a wall).
function set_raised(c, up, dry_run)
    up = up and true or false
    local st = cell_state(c)
    if not st.bridge_id then return false, 'no drawbridge on the cell\'s doorway' end
    if not st.lever_id then return false, 'no lever in front of the cell' end
    if not st.built then return false, 'the cell\'s bridge or lever is not built yet' end
    if not st.linked then return false, 'the cell\'s lever is not linked to its bridge yet' end
    if st.raised == up then return true, st.moving and (up and 'raising' or 'lowering') or 'already' end
    if st.moving then return false, 'the bridge is moving' end
    local harm = up and 'raising would fling them' or 'lowering would crush them'
    if occupied(c.bridge) then
        return false, 'someone is on the cell\'s bridge tile (' .. harm .. ')'
    end
    local near = own_near(c)
    if near then return false, near .. ' (' .. harm .. '): it waits' end
    if dry_run then return true, 'dry run' end
    if not pull(st.lever_id) then return false, 'the lever pull was refused' end
    local now = cell_state(c)
    if now.raised == up then
        return true, now.moving and (up and 'raising' or 'lowering') or (up and 'raised' or 'lowered')
    end
    return false, 'the pull left the bridge as it was (its lever out of step): the next call pulls again'
end

-- The action: each built lever linked to its own bridge (one link job each,
-- at most `max`), named so the player sees what it works.
function link(dry_run, max)
    max = math.tointeger(max) or 8
    local out = {ok = true, linked = {}, waiting = {}, dry_run = dry_run or nil}
    local links = lever_links()
    local G = gates()
    for _, c in ipairs(cells()) do
        local st = cell_state(c, links)
        if st.built and not st.linked and not st.link_job and #out.linked < max then
            local ok, r = pcall(G.link_lever, st.lever_id, st.bridge_id, dry_run == true)
            if ok and type(r) == 'table' and r.ok then
                table.insert(out.linked, c.key)
                if not dry_run then
                    pcall(G.name_at, c.lever, LEVER_NAME)
                    pcall(G.name_at, c.bridge, BRIDGE_NAME)
                end
            else
                -- (0.105.119 item30) how many free mechanisms the link found, and the held ones apart
                if ok and type(r) == 'table' and r.free_mechanisms then
                    out.free_mechanisms = r.free_mechanisms
                    out.held_mechanisms = r.held_mechanisms
                    out.out_of_reach = r.out_of_reach
                    out.mechanisms_needed = (out.mechanisms_needed or 0) + (r.mechanisms_needed or 2)
                end
                out.errors = out.errors or {}
                table.insert(out.errors, c.key .. ': ' .. tostring(ok and type(r) == 'table' and r.error or r):sub(1, 120))
            end
        elseif st.link_job then
            table.insert(out.waiting, c.key)
        end
    end
    if #out.linked == 0 then
        out.ok, out.rejected = false, true
        out.error = out.errors and out.errors[1]
            or (#out.waiting > 0 and 'the link jobs are waiting for a mechanic' or 'no cell lever waits for its link')
        out.nothing_to_do = (not out.errors and #out.waiting == 0) or nil
    end
    return out
end

-- The report: how many cells, built, linked, ready (lowered, built, linked)
-- and free (ready and no moon cell holds them); unlinked: built levers with
-- no link and no link job (the brain sends were_cells). held: moon_cell's
-- record ({uid = {zone = key}}). (R37 item1) n counts the layout's cells,
-- built or not; coming: those not built whose level is still being dug or
-- furnished (the brain's "enough" is built + coming); no cell at all: n = 0
-- (the brain digs the first level before anyone is cursed); the AI's
-- levels unreadable: nil (the brain starts nothing on it).
function report(held)
    local okp, data = pcall(projects)
    if not okp or type(data) ~= 'table' or type(data.list) ~= 'table' then return nil end
    local list = cells(data)
    if #list == 0 then
        return {n = 0, built = 0, linked = 0, ready = 0, free = 0, raised = 0, unlinked = 0, coming = 0, rows = {}}
    end
    local used = {}
    for uid, c in pairs(type(held) == 'table' and held or {}) do
        if type(c) == 'table' and type(c.zone) == 'string' then used[c.zone] = tonumber(uid) or uid end
    end
    local links = lever_links()
    local out = {n = #list, built = 0, linked = 0, ready = 0, free = 0, raised = 0, unlinked = 0, coming = 0, rows = {}}
    for _, c in ipairs(list) do
        local ok, st = ready(c, links)
        if st.open then out.open = (out.open or 0) + 1 end           -- (R29 W8) a way out besides the bridge
        if st.joined then out.joined = (out.joined or 0) + 1 end     -- (R29 W8) raised, yet DF walks out
        out.built = out.built + (st.built and 1 or 0)
        if not st.built and (c.phase == 'dig' or c.phase == 'furnish') then out.coming = out.coming + 1 end   -- (R37 item1)
        out.linked = out.linked + (st.linked and 1 or 0)
        out.raised = out.raised + (st.raised and 1 or 0)
        out.ready = out.ready + (ok and 1 or 0)
        out.free = out.free + ((ok and not used[c.key]) and 1 or 0)
        if st.built and not st.linked and not st.link_job then out.unlinked = out.unlinked + 1 end
        -- (R37 item3) the cell's cage traps: planned, and built (one mechanism each)
        for _, t in ipairs(type(c.cages) == 'table' and c.cages or {}) do
            out.cage_traps = (out.cage_traps or 0) + 1
            local okb, b = pcall(building_at, t, 'cage')
            if okb and b and built(b) then out.cage_traps_built = (out.cage_traps_built or 0) + 1 end
        end
        if #out.rows < REPORT_ROWS then
            table.insert(out.rows, {key = c.key, built = st.built or nil, linked = st.linked or nil,
                                    raised = st.raised or nil, link_job = st.link_job or nil,
                                    open = st.open, joined = st.joined,         -- (R29 W8)
                                    unit_id = used[c.key], x = c.x1, y = c.y1, z = c.z})
        end
    end
    return out
end

-- the bridges and levers of every cell: {building id = true}
function piece_ids()
    local out = {}
    for _, c in ipairs(cells()) do
        local br, lv = building_at(c.bridge, 'bridge'), building_at(c.lever, 'lever')
        if br then out[br.id] = true end
        if lv then out[lv.id] = true end
    end
    return out
end

-- (0.105.119 item31) Side cells: a 1-tile room dug off a corridor, with a
-- door on its doorway, for a cursed dwarf when the fort has no jail, free
-- bedroom, office or tomb to lock (A, 25 Nov 16:27-16:44: 39 moon_cell
-- calls found no cell while the were cells' levers waited for mechanisms).
-- The corridor floor F, the doorway D = F + d and the room R = F + 2d; every
-- neighbour of R but D (diagonals too: DF walks diagonally) and D's sides
-- are natural rock, so the door is the only way out. Dug through
-- ai-builder's quickfort_apply (the dig guard sees it); once both tiles
-- are dug a door is placed (any door the haulers bring); built, the cell
-- is a room like any other (side_zone: its box, the door on its edge).
--   side_site(pos, taken)  the nearest such place within SIDE_RADIUS on pos's level, or nil
--   side_dig(site, dry_run)  its two tiles designated: how many
--   side_step(rec, dry_run)  'digging', 'door' (placed or building), 'ready'
-- Tests replace shape_at, walk_at, door_at, dig and place_door.
SIDE_RADIUS = 12
SIDE_MAX = 8
local DIRS = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

function shape_at(x, y, z)
    local s, natural
    pcall(function()
        local tt = dfhack.maps.getTileType(x, y, z)
        local a = tt and df.tiletype.attrs[tt]
        if not a then return end
        s = df.tiletype_shape[a.shape]
        local m = df.tiletype_material[a.material]
        natural = m == 'STONE' or m == 'SOIL' or m == 'MINERAL' or m == 'LAVA_STONE'
    end)
    return s, natural
end

function walk_at(x, y, z)
    local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end)
    return ok and (tonumber(g) or 0) ~= 0
end

local function rock(x, y, z)
    local s, n = shape_at(x, y, z)
    return s == 'WALL' and n and true or false
end

function side_key(r) return ('dig:%d,%d,%d'):format(r.x, r.y, r.z) end

-- (0.106 cross round) the rooms of every vault and side cell on record, dug or not: a
-- new one's room at least 3 tiles from each (a room only marked for digging still
-- reads as rock: two side by side became one, and the first wall shut it badly)
local function side_planned()
    local out = {}
    pcall(function()
        for _, v in pairs(reqscript('ai-util').site_get(VAULT_KEY, {}).vaults or {}) do table.insert(out, v) end
    end)
    pcall(function() for _, r in pairs(reqscript('ai-threats').load_state().digs) do table.insert(out, r) end end)
    return out
end

-- skip(x, y, z): a place not wanted (0.106.2)
function side_site(pos, taken, skip)
    taken = taken or {}
    local planned = side_planned()
    local best, bd
    local z = pos.z
    for dy = -SIDE_RADIUS, SIDE_RADIUS do
        for dx = -SIDE_RADIUS, SIDE_RADIUS do
            local fx, fy = pos.x + dx, pos.y + dy
            local dd = math.abs(dx) + math.abs(dy)
            if (not bd or dd < bd) and shape_at(fx, fy, z) == 'FLOOR' and walk_at(fx, fy, z) then
                for _, d in ipairs(DIRS) do
                    local px, py = d[2], d[1]
                    local Dx, Dy, Rx, Ry = fx + d[1], fy + d[2], fx + 2 * d[1], fy + 2 * d[2]
                    local ok = rock(Dx, Dy, z) and rock(Dx + px, Dy + py, z) and rock(Dx - px, Dy - py, z)
                    for oy = -1, 1 do
                        for ox = -1, 1 do
                            local x, y = Rx + ox, Ry + oy
                            if ok and not (x == Dx and y == Dy) then ok = rock(x, y, z) end
                        end
                    end
                    for _, o in ipairs(ok and planned or {}) do
                        if o.z == z and math.abs(o.x - Rx) <= 2 and math.abs(o.y - Ry) <= 2 then ok = false end
                    end
                    local r = {x = Rx, y = Ry, z = z}
                    if ok and not taken[side_key(r)] and (not bd or dd < bd) and not (skip and skip(Rx, Ry, z)) then
                        r.door = {x = Dx, y = Dy, z = z}
                        best, bd = r, dd
                    end
                end
            end
        end
    end
    return best
end

function dig(cells, z)
    local ok, stats = pcall(function() return reqscript('ai-builder').quickfort_apply('dig', cells, z, 0, 0) end)
    if not ok or type(stats) ~= 'table' then return 0 end
    local okv, n = pcall(function()
        local v = stats.dig_designated
        return type(v) == 'table' and v.value or v
    end)
    return okv and tonumber(n) or 0
end

-- (0.109) Someone cursed and a vault still to be dug: every AI level raised to priority 1
-- goes back to 2, behind the vaults' own 1. The bench, 23 Dec 20:12: a tavern of 61 tiles
-- raised to 1 two days before the curse (0.107.1's rule for a level begun and left); DF's
-- miners take the nearest of one priority, so thirteen vaults of 2 tiles each stood undug
-- for five days, no cell held at the moon, 3 dead (0.106.2, the tavern at 2: all three
-- walled in after four). The ids put back; the brain raises them again later.
function others_wait(n)
    if n > 0 then pcall(miners_on) end
    return n > 0 and reqscript('ai-builder').yield_dig(2) or {}
end

-- (0.109) Two miners kept to digging while a cursed dwarf's vault is still rock. The bench,
-- 23 Dec 22:38: twelve vaults marked at 1, everything else behind them, and not one tile dug
-- in five days: the fort's four miners haul, smelt and smooth as all eleven do, nobody was
-- idle, and no level had a tile dug for weeks. Then the alarm kept them from that other work, and
-- thirty tiles of vault were dug in four days. DF's own mark "only do assigned work" does the
-- same for two of them. On record, and taken off as soon as nothing is left to dig.
MINERS_KEY, MINERS_N = 'ai-overseer/vault-miners', 2

local function walled_in(u) return reqscript('ai-lurkers').walled_ids()[u.id] == true end      -- (0.115) a vampire, for good

local function miner_fit(u)
    local ok, yes = pcall(function()
        return u.status.labors[df.unit_labor.MINE] and u.mood == -1 and u.military.squad_id == -1 and dfhack.units.isAdult(u)
            and not u.flags1.caged and not u.flags1.chained and not reqscript('ai-threats').were_cursed(u)
            and not (u.health and u.health.flags.needs_healthcare)
    end)
    if not (ok and yes == true) then return false end
    local okw, w = pcall(walled_in, u)                          -- (last: it reads a record of the save)
    return not (okw and w)
end

-- (0.109.1) The mark ends only what "everybody does": a miner who is also one of the planters', haulers' or
-- fishers' selected kept all that (night of 24 Dec, forts A, C, F: the kept at PlantSeeds, HarvestPlants and
-- StoreItemInBarrel, levels at 0 tiles for 36-130 days). So his other labours are off as well, the sick aside.
-- Off again at each look (another rule may have worked them out anew); given back from the work details.
MINER_KEEPS = {MINE = true, DIAGNOSE = true, SURGERY = true, BONE_SETTING = true, SUTURING = true, DRESSING_WOUNDS = true,
               FEED_WATER_CIVILIANS = true, RECOVER_WOUNDED = true}
local function mine_only(u)
    if not dfhack.units.setAutomaticProfessions then return end      -- (nothing would give them back)
    pcall(function()
        local off = {}
        for l, has in ipairs(u.status.labors) do
            local name = type(l) == 'string' and l or df.unit_labor[l]
            if has and name and not MINER_KEEPS[name] then table.insert(off, l) end
        end
        for _, l in ipairs(off) do u.status.labors[l] = false end
    end)
end

-- (0.109) the mark alone changes nothing: DF works the labours out anew only when told to (as ai-feat-homes, autolabor)
local function assigned_only(u, on)
    u.flags4.only_do_assigned_jobs = on
    if dfhack.units.setAutomaticProfessions then pcall(dfhack.units.setAutomaticProfessions, u) end
    if on then mine_only(u) end
end

-- (0.109.1) Labours the fort lives by: their last holder outside the squads is never kept to digging.
VITAL_LABORS = {'BREWER', 'PLANT', 'COOK'}
MINER_KEEP_TICKS, MINER_REST_TICKS = 14 * 1200, 14 * 1200     -- one is kept so long at most, then has as long a rest from it

local function holds(u, name)
    local ok, on = pcall(function() return df.unit_labor[name] ~= nil and u.status.labors[df.unit_labor[name]] == true end)
    return ok and on
end

-- does anyone else, able to work and in no squad, hold it?
local function others_hold(u, name, all)
    for _, o in ipairs(all) do
        if o.id ~= u.id and holds(o, name) and select(2, pcall(walled_in, o)) ~= true then
            local ok, can = pcall(function()
                return o.mood == -1 and o.military.squad_id == -1 and dfhack.units.isAdult(o) and not o.flags1.caged
                    and not o.flags1.chained and not (o.health and o.health.flags.needs_healthcare)
            end)
            if ok and can then return true end
        end
    end
    return false
end

-- the vital labours among `names` (nil: those he holds), and whether each has another holder
local function vital(u, names, all)
    local had, spare = {}, true
    for _, name in ipairs(names or VITAL_LABORS) do
        if names or holds(u, name) then
            table.insert(had, name)
            if not others_hold(u, name, all) then spare = false end
        end
    end
    return had, spare
end

-- only his digging (and the sick): one marked by somebody else who has other work besides digs no more than before
local function digs_only(u)
    local ok, yes = pcall(function()
        for l, has in ipairs(u.status.labors) do
            local name = type(l) == 'string' and l or df.unit_labor[l]
            if has and name and not MINER_KEEPS[name] then return false end
        end
        return true
    end)
    return ok and yes
end

local function let_go(u, own)
    assigned_only(u, false)
    for _, name in ipairs(own or {}) do pcall(function() u.status.labors[df.unit_labor[name]] = true end) end
end

-- (0.109 x3) want, till: the same for a level that stands still (act_prioritize_dig): `want` miners
-- until tick `till`. The same bench, 45 days: a tavern at 1, a hospital, a barracks, every tile in
-- reach, 4 miners with 4 picks, and no tile dug but in the 10 days the alarm stopped the other
-- work (17 vaults then). Returns how many are kept to digging now.
-- (0.109.1) the record: {ids, till, at = {id = since}, had = {id = {his vital labours}}, own = {id = {ai-util own_labors}}, rest = {id = not again before},
-- hold = nobody before (miners_free)}
-- (0.110 1.9) nil unless a standing crew has the record (ai-feat-dig_crew): then it alone looks after it
local function crew(rec)
    if type(rec.crew) ~= 'table' then return nil end
    return reqscript('ai-feat-dig_crew')
end

function miners_on(want, till)
    local Ut = reqscript('ai-util')
    local C = crew(Ut.site_get(MINERS_KEY, {}))
    if C then return C.refresh() end
    local rec, now = Ut.site_get(MINERS_KEY, {}), VAULT_DO.tick()
    local n, have, all = 0, {}, Ut.citizens(false, true)
    want = want or MINERS_N
    rec.ids, rec.at, rec.had, rec.rest, rec.own = rec.ids or {}, rec.at or {}, rec.had or {}, rec.rest or {}, rec.own or {}
    local held = tonumber(rec.hold) and now < rec.hold and rec.hold - now <= MINER_REST_TICKS
    if not held then rec.hold = nil end
    for k, t in pairs(rec.rest) do if now >= t or t - now > MINER_REST_TICKS then rec.rest[k] = nil end end
    if till then rec.till = math.max(till, tonumber(rec.till) or 0) end
    -- (0.109 clash) one drafted, hurt, cursed or no miner any more is let go here: marked, he does no other work.
    -- (0.109.1) and one kept his time, or now the last who could brew, plant or cook
    local keep, gone = {}, {}
    for _, id in ipairs(rec.ids) do
        local u, k = df.unit.find(id), tostring(id)
        rec.at[k] = tonumber(rec.at[k]) or now
        local over = now - rec.at[k] >= MINER_KEEP_TICKS
        if u and miner_fit(u) and not over and not held and select(2, vital(u, rec.had[k] or {}, all)) then
            have[id] = true
            table.insert(keep, id)
            if u.flags4.only_do_assigned_jobs then n = n + 1 end
        else
            if u then table.insert(gone, {u = u, own = rec.own[k]}) end
            if over then rec.rest[k] = now + MINER_REST_TICKS end
            rec.at[k], rec.had[k], rec.own[k] = nil, nil, nil
        end
    end
    local changed = #keep < #rec.ids
    rec.ids = keep
    if (till or changed) and Ut.site_put(MINERS_KEY, rec) ~= true then return changed and n or 0 end
    for _, g in ipairs(gone) do let_go(g.u, g.own) end
    for _, u in ipairs(all) do
        if have[u.id] and u.flags4.only_do_assigned_jobs then mine_only(u) end
    end
    if held then return n end
    for _, u in ipairs(all) do
        if n >= want then break end
        local k = tostring(u.id)
        if miner_fit(u) then
            if u.flags4.only_do_assigned_jobs then
                -- (somebody's own mark: he digs already, not ours to lift; 0.109.1: not one on lighter days with work of his own)
                if not have[u.id] and digs_only(u) then n = n + 1 end
            elseif have[u.id] or not rec.rest[k] then
                local had, spare = vital(u, have[u.id] and rec.had[k] or nil, all)
                if spare then
                    if not have[u.id] then table.insert(rec.ids, u.id); rec.at[k], rec.own[k] = now, Ut.own_labors(u) end
                    rec.had[k] = had
                    if Ut.site_put(MINERS_KEY, rec) ~= true then return n end    -- (no record, no mark)
                    assigned_only(u, true)
                    have[u.id], n = true, n + 1
                end
            end
        end
    end
    return n
end

local function let_all_go(rec, hold)
    local Ut = reqscript('ai-util')
    for _, id in ipairs(rec.ids or {}) do
        local u = df.unit.find(id)
        if u then let_go(u, (rec.own or {})[tostring(id)]) end
    end
    Ut.site_put(MINERS_KEY, {ids = {}, rest = rec.rest, hold = hold or rec.hold, back = rec.back})
end

-- (0.109.1) Drink or meals are short: every hand back to its own work, and nobody kept for HOLD ticks (asked again
-- while they are). How many were let go.
MINERS_HOLD = 3 * 1200
function miners_free(dry_run)
    local rec = reqscript('ai-util').site_get(MINERS_KEY, {})
    local n = #(rec.ids or {})
    local C = crew(rec)
    if C then return dry_run and n or C.let_all_go(VAULT_DO.tick() + MINERS_HOLD) end
    if not dry_run and n > 0 then let_all_go(rec, VAULT_DO.tick() + MINERS_HOLD) end
    return n
end

-- all: whatever a level still wants (the AI halted)
function miners_back(all)
    local rec = reqscript('ai-util').site_get(MINERS_KEY, {})
    local C = crew(rec)
    if C then if all then C.let_all_go() else C.refresh() end return end
    if #(rec.ids or {}) == 0 then return end
    if not all and tonumber(rec.till) and VAULT_DO.tick() < rec.till then
        local ok, open = pcall(function()
            for _, p in ipairs(reqscript('ai-builder').load_projects().list) do
                if p.phase == 'dig' then return true end
            end
            return false
        end)
        if not ok or open then miners_on(0) return end          -- (a level still being dug, or it can't be told: till then; those no miners any more go now)
    end
    let_all_go(rec)
end

-- (0.109) The dig and wall jobs on these tiles ({'x,y,z' = n}) set to "do now" (DF's DO_ME_NOW, as
-- DFHack's prioritize does), so they go before the hauling and smelting that keep everybody busy: a wall
-- is any dwarf's work, which the miners kept to digging don't help. How many wait, how many are worked on.
-- (0.109) at's numbers: the most pressing first (ai-feat-donow marks as many as there is room for, and
-- takes the flag off those no longer among them).
function jobs_first(at)
    local wait, worked, rows, link = 0, 0, {}, next(at) and df.global.world.jobs.list.next or nil
    while link do
        local j = link.item
        link = link.next
        if j and (j.job_type == df.job_type.Dig or j.job_type == df.job_type.ConstructBuilding)
                and at[j.pos.x .. ',' .. j.pos.y .. ',' .. j.pos.z] then
            table.insert(rows, {j = j, o = at[j.pos.x .. ',' .. j.pos.y .. ',' .. j.pos.z], n = #rows})
            local ok, w = pcall(dfhack.job.getWorker, j)
            if ok and w then worked = worked + 1 else wait = wait + 1 end
        end
    end
    table.sort(rows, function(a, b) if a.o ~= b.o then return a.o < b.o end return a.n < b.n end)
    local jobs = {}
    for i, r in ipairs(rows) do jobs[i] = r.j end
    reqscript('ai-feat-donow').want('cells', jobs, {whole = true})
    return wait, worked
end

-- Someone cursed: the jobs of the n vaults nearest to ready done first (dug before undug, then the
-- oldest; one undug for `late` ticks last, it may be out of reach). Not of every one begun: a few
-- whole vaults hold, many half dug don't. {wait, worked}, or nil with nothing to hurry.
function hurry(vaults, n, t, late)
    local rows, at = {}, {}
    for key, v in pairs(vaults) do
        if v.phase == 'dig' or v.phase == 'wall' then
            local age = t - (v.tick or t)
            table.insert(rows, {v = v, key = key, age = age, rank = v.phase == 'wall' and 0 or age < late and 1 or 2})
        end
    end
    table.sort(rows, function(a, b)
        if a.rank ~= b.rank then return a.rank < b.rank end
        if a.age ~= b.age then return a.age > b.age end
        return a.key < b.key
    end)
    for i = 1, math.min(#rows, n) do
        local v = rows[i].v
        at[v.door.x .. ',' .. v.door.y .. ',' .. v.z] = i
        at[v.x .. ',' .. v.y .. ',' .. v.z] = i
    end
    local wait, worked = jobs_first(at)          -- (none: those marked before come off)
    if next(at) == nil then return nil end
    return {wait = wait, worked = worked}
end

-- a vault marked at priority 2 before anybody was cursed: its unworked jobs made again at 1
function renew_dig(v)
    local at = {}
    for _, p in ipairs({v.door, v}) do
        if shape_at(p.x, p.y, v.z) == 'WALL' then at[p.x .. ',' .. p.y .. ',' .. v.z] = 'd' end
    end
    return reqscript('ai-builder').renew_dig_at(at, 1)
end

function side_dig(site, dry_run)
    if dry_run then return 2 end
    return dig({{x = site.door.x, y = site.door.y, text = 'd'}, {x = site.x, y = site.y, text = 'd'}}, site.z)
end

function door_at(pos)
    local out
    pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(pos.x, pos.y, pos.z))
        if b and b:getType() == df.building_type.Door then out = b end
    end)
    return out
end

function place_door(pos)
    local ok, b = pcall(dfhack.buildings.constructBuilding,
                        {type = df.building_type.Door, pos = xyz2pos(pos.x, pos.y, pos.z)})
    return ok and b ~= nil
end

function side_step(rec, dry_run, now)
    local D = rec.door
    if shape_at(D.x, D.y, D.z) ~= 'FLOOR' or shape_at(rec.x, rec.y, rec.z) ~= 'FLOOR' then
        -- still rock: designated again a day on (a dig cancelled, or the guard's refusal lifted)
        if not dry_run and now and now - (tonumber(rec.dug) or 0) >= 1200 then
            rec.dug = now
            side_dig(rec, false)
        end
        return 'digging'
    end
    local b = door_at(D)
    if not b then
        if not dry_run then place_door(D) end
        return 'door'
    end
    return built(b) and 'ready' or 'door'
end

function side_zone(key, rec)
    return {id = key, x1 = rec.x, y1 = rec.y, x2 = rec.x, y2 = rec.y, z = rec.z, side = true}
end

-- (0.106 cross round) The let-out of last resort for the walled-in (ai-feat-weres'
-- vaults), from the save's record alone. ai-bridge-features' own frame timer
-- calls it on every loaded fort, so a watcher whose timer failed, whose file
-- did not load after an update, or which is gone, seals nobody in for good. While
-- the watcher's beats come (its last one under VAULT_FRESH ticks ago) this
-- does nothing, but for someone over VAULT_FRESH ticks past the limit. The watcher's
-- own rules: out when the danger is known to be over (phase 2 to 25) or
-- on the sixth day; never in beast form; an unread moon lets nobody out before the
-- limit. A move refused: the wall marked for removal, both tried again next time.
-- Whoever stands in a walled vault unrecorded: the cursed (or one who can't be
-- read) is put on record, so the limit runs; anyone else is out at once.
-- Returns how many came out. Tests replace VAULT_DO.
VAULT_KEY = 'ai-overseer/were-vault'
VAULT_STAY, VAULT_FRESH, VAULT_REMOVE_AGAIN = 7200, 1200, 1200
VAULT_DO = {
    tick = function() return df.global.cur_year * 403200 + df.global.cur_year_tick end,
    phase = function()
        local okf, f = pcall(function() return math.floor(df.global.cur_year_tick * 364 / 403200) % 28 end)
        local okr, r = pcall(function() return df.global.world.world_data.moon_phase end)
        f, r = okf and f or nil, okr and tonumber(r) or nil
        if f and r and (f - r) % 28 > 1 and (f - r) % 28 < 27 then return r end    -- far apart: DF's own number
        return f or r
    end,
    unit = function(id) return df.unit.find(id) end,
    citizens = function() return dfhack.units.getCitizens(false, true) end,
    teleport = function(u, p) return dfhack.units.teleport(u, xyz2pos(p.x, p.y, p.z)) end,
    remove = function(p) return dfhack.constructions.designateRemove(xyz2pos(p.x, p.y, p.z)) end,
}

local function vault_changed(u)
    local ok, yes = pcall(function() return u.enemy.normal_race ~= -1 and u.enemy.normal_race ~= u.race end)
    return ok and yes == true
end

local function vault_at(u, v) return u.pos.x == v.x and u.pos.y == v.y and u.pos.z == v.z end

-- u out of v onto the corridor, or the wall marked for removal: true when u is out
local function vault_move(u, v, t)
    local spot
    for r = 0, 3 do
        for dy = -r, r do
            for dx = -r, r do
                local x, y = v.out.x + dx, v.out.y + dy
                if not spot and not vault_at({pos = {x = x, y = y, z = v.z}}, v) and not (x == v.door.x and y == v.door.y)
                        and shape_at(x, y, v.z) == 'FLOOR' and walk_group(x, y, v.z) then spot = {x = x, y = y, z = v.z} end
            end
        end
    end
    if spot then
        pcall(function() reqscript('ai-util').drop_job(u, true) end)
        pcall(VAULT_DO.teleport, u, spot)
        if vault_at(u, spot) then
            pcall(function() reqscript('ai-threats').drop_path(u) end)
            return true
        end
    end
    if shape_at(v.door.x, v.door.y, v.z) == 'WALL' and not (tonumber(v.removing) and t - v.removing < VAULT_REMOVE_AGAIN) then
        local ok, done = pcall(VAULT_DO.remove, {x = v.door.x, y = v.door.y, z = v.z})
        if ok and done then v.phase, v.removing = 'open', t end
    end
    return false
end

-- (0.107.1) the fort's own gone berserk, living (ai-feat-weres mad_look)
function mad_own()
    local out, B = {}, df.mood_type.Berserk
    for _, u in ipairs(df.global.world.units.active) do
        if u.mood == B and not dfhack.units.isDead(u) and u.civ_id == df.global.plotinfo.civ_id
                and (dfhack.units.isOwnGroup(u) or dfhack.units.isCitizen(u, true)
                     or reqscript('ai-berserk').was_own(u)) then table.insert(out, u) end
    end
    return out
end

function vault_rescue()
    local U = reqscript('ai-util')
    local d = U.site_get(VAULT_KEY, {})
    if type(d.vaults) ~= 'table' or next(d.vaults) == nil then return 0 end
    d.inside = type(d.inside) == 'table' and d.inside or {}
    local t = VAULT_DO.tick()
    local S = rawget(_G, 'ai_weres_watch')
    local last = type(S) == 'table' and tonumber(S.last) or nil
    local fresh = last ~= nil and t >= last and t - last <= VAULT_FRESH
    local okp, p = pcall(VAULT_DO.phase)
    local over = okp and p ~= nil and p >= 2 and p < 26
    local n, dirty, known = 0, false, {}
    for uid, r in pairs(d.inside) do
        local v, u = d.vaults[r.key], VAULT_DO.unit(tonumber(uid))
        for _, id in ipairs(type(r.babies) == 'table' and r.babies or {}) do known[id] = true end
        known[tonumber(uid)] = true
        local tick = tonumber(r.tick)
        if not tick or tick > t then tick, r.tick, dirty = t, t, true end        -- (unread, or a clock gone back: from now)
        local gone = not u or dfhack.units.isDead(u)
        local stay = t - tick
        local mad = r.mad and not gone and u.mood == df.mood_type.Berserk     -- (0.107.1) stays (ai-feat-weres)
        if r.mad and not gone and not mad then local ok, yes = pcall(function() return reqscript('ai-lurkers').walled(u) end); mad = ok and yes or not ok and r.mad == 'vampire' end -- (0.112)
        if v and not mad and not (u and not gone and vault_changed(u)) and
                (stay >= VAULT_STAY + VAULT_FRESH or not fresh and (gone or over or stay >= VAULT_STAY)) then
            local out = true
            if not gone and vault_at(u, v) then out = vault_move(u, v, t) end
            for _, id in ipairs(type(r.babies) == 'table' and r.babies or {}) do
                local b = VAULT_DO.unit(id)
                if b and not dfhack.units.isDead(b) and vault_at(b, v) and not vault_move(b, v, t) then out = false end
            end
            if gone and not v.removing then
                if select(2, pcall(VAULT_DO.remove, {x = v.door.x, y = v.door.y, z = v.z})) == true then v.phase, v.removing = 'open', t
                elseif shape_at(v.door.x, v.door.y, v.z) == 'WALL' then out = false end      -- (0.118) his record stays till his wall is to come down
            end
            if out then d.inside[uid], n = nil, n + 1 end
            dirty = true
        end
    end
    if not fresh then
        local okc, list = pcall(VAULT_DO.citizens)
        for _, u in ipairs(okc and list or {}) do
            for key, v in pairs(d.vaults) do
                if not known[u.id] and vault_at(u, v) and shape_at(v.door.x, v.door.y, v.z) == 'WALL' then
                    local okw, cursed = pcall(function() return #u.syndromes.active >= 0 and reqscript('ai-threats').were_cursed(u) end)
                    local okv, vamp = pcall(function()             -- (0.115) a walled vampire whose record went
                        local c = reqscript('ai-killers').state().cells[tostring(u.id)]
                        return type(c) == 'table' and c.kind == 'vault' and c.zone == key and reqscript('ai-lurkers').walled(u)
                    end)
                    if okv and vamp then
                        d.inside[tostring(u.id)] = {key = key, tick = t, babies = {}, mad = 'vampire'}
                    elseif vault_changed(u) or ((not okw or cursed) and not over) then
                        d.inside[tostring(u.id)] = {key = key, tick = t, babies = {}}
                    elseif vault_move(u, v, t) then
                        n = n + 1
                    end
                    dirty = true
                end
            end
        end
    end
    if dirty then U.site_put(VAULT_KEY, d) end
    if not fresh then pcall(function()               -- the cells' record the other rules read
        local th = reqscript('ai-threats')
        local td, cut = th.load_state(), false
        for uid, c in pairs(td.cells) do
            if type(c) == 'table' and c.kind == 'vault' and not d.inside[uid] then td.cells[uid], cut = nil, true end
        end
        if cut then U.site_put(th.STATE_KEY, td) end
    end) end
    return n
end
