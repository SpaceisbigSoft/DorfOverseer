-- ai-gates-save: the watcher's state kept with the save, and citizens stranded outside.
--
-- (13e) A part of ai-gates, not a script of its own: ai-gates.lua loads it
-- into its own environment, so every name here is reqscript('ai-gates').name
-- and the helpers defined there (tile, building_at, key, ...) are in reach.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-gates-save'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, key, unkey, pull, DAY_TICKS = U, key, unkey, pull, DAY_TICKS   -- (13e) the hub's and earlier parts' locals

-- (v35 fix) The tiles where the AI planned a gate piece (a door, hatch,
-- wall, bridge), kept with the save ({"x,y,z", ...}): free_gate_jobs resumes
-- the suspended jobs of these only, never of what the player planned.
GATE_PLANNED_KEY = 'ai-overseer/gate_planned'
GATE_PLANNED_MAX = 400

-- (0.105.36, D2) a record is "x,y,z@building id" (the building the AI's
-- plan made there), or "x,y,z" (v35's, or the building unread): set maps
-- the tile to that id, or to true.
function gate_planned_records()
    local d = U.site_get(GATE_PLANNED_KEY, {})
    local list = type(d) == 'table' and type(d.tiles) == 'table' and d.tiles or {}
    local set = {}
    for _, k in ipairs(list) do
        local tile, id = tostring(k):match('^([%-%d]+,[%-%d]+,[%-%d]+)@(%d+)$')
        if tile then set[tile] = tonumber(id) else set[tostring(k)] = true end
    end
    return set, list
end

-- (0.105.36, D2) Is this planned building still unbuilt? nil if unread.
local function still_planned(b)
    local ok, yes = pcall(function() return b:getBuildStage() < b:getMaxBuildStage() end)
    if ok then return yes end
    return nil
end

-- (0.105.36, D2) Records whose building is gone or built forgotten (a
-- later building of the player's on that tile is theirs). One unread kept.
function prune_gate_planned(list)
    if not list then local _; _, list = gate_planned_records() end
    local out = {}
    for _, k in ipairs(list) do
        local tile, id = tostring(k):match('^([%-%d]+,[%-%d]+,[%-%d]+)@(%d+)$')
        local b, read = nil, false
        if tile then
            local okb, bb = pcall(df.building.find, tonumber(id))
            if okb then b, read = bb, true end
        else
            local x, y, z = tostring(k):match('^([%-%d]+),([%-%d]+),([%-%d]+)$')
            if x then
                local okb, bb = pcall(dfhack.buildings.findAtTile, xyz2pos(tonumber(x), tonumber(y), tonumber(z)))
                if okb then b, read = bb, true end
            end
        end
        if not read or (b and still_planned(b) ~= false) then
            table.insert(out, k)
        elseif b then
            pcall(name_built_gate, b)
        end
    end
    return out
end

-- (0.105.48 round 2, A5 #15) The scan names only the AI's own gates "AI
-- gate...": a door, hatch or bridge the AI planned, built and its record
-- forgotten here, keeps the AI's mark by its name (renamed by the next scan).
NAME_KINDS = {Door = true, Hatch = true, Bridge = true}
function name_built_gate(b)
    local okt, kind = pcall(function() return df.building_type[b:getType()] end)
    if not (okt and NAME_KINDS[kind]) then return false end
    if tostring(b.name or '') ~= '' then return false end
    b.name = 'AI gate (built)'
    return true
end

-- (0.105.36 fix) Since when the AI keeps its records: the first building id
-- after it began (kept with the save). A gate piece planned with no record
-- and an id below it predates the records (the AI's own, at an entrance it
-- fortified); one at or above it, unrecorded, is the player's. Read (and,
-- with write, kept) on the first look: the lowest of the next building id
-- and the buildings already recorded. nil when none can be read.
GATE_PLANNED_SINCE_KEY = 'ai-overseer/gate_planned_since'
function gate_planned_since(write)
    local d = U.site_get(GATE_PLANNED_SINCE_KEY, {})
    if type(d) == 'table' and math.tointeger(d.id) then return math.tointeger(d.id) end
    local okn, nxt = pcall(function() return df.global.building_next_id end)
    local since = okn and math.tointeger(nxt) or nil
    local okr, set = pcall(gate_planned_records)
    for tile, v in pairs(okr and set or {}) do
        local id = math.tointeger(v)
        if not id then
            local x, y, z = tostring(tile):match('^([%-%d]+),([%-%d]+),([%-%d]+)$')
            if x then
                local okb, b = pcall(dfhack.buildings.findAtTile, xyz2pos(tonumber(x), tonumber(y), tonumber(z)))
                id = okb and b and math.tointeger(b.id) or nil
            end
        end
        if id and (not since or id < since) then since = id end
    end
    if write and since then U.site_put(GATE_PLANNED_SINCE_KEY, {id = since}) end
    return since
end

function note_gate_planned(pos)
    if not (pos and pos.x and pos.y and pos.z) then return end
    pcall(gate_planned_since, true)       -- (0.105.36 fix) before this record joins them
    local k = ('%d,%d,%d'):format(pos.x, pos.y, pos.z)
    -- (0.105.36, D2) with the id of the building planned there
    local okb, b = pcall(dfhack.buildings.findAtTile, xyz2pos(pos.x, pos.y, pos.z))
    local id = okb and b and tonumber(b.id) or nil
    local set, list = gate_planned_records()
    if set[k] ~= nil and (set[k] == true or set[k] == id) then return end
    local okp, kept = pcall(prune_gate_planned, list)
    local out = {}
    for _, v in ipairs(okp and kept or list) do
        if tostring(v) ~= k and not tostring(v):match('^' .. k:gsub('%-', '%%-') .. '@') then table.insert(out, v) end
    end
    table.insert(out, id and (k .. '@' .. id) or k)
    while #out > GATE_PLANNED_MAX do table.remove(out, 1) end
    U.site_put(GATE_PLANNED_KEY, {tiles = out})
end

-- (v35 fix) Is any tile of this planned building one the AI planned?
-- (0.105.36, D2) a record with an id: only that building
function ai_planned_building(b)
    local okr, set = pcall(gate_planned_records)
    if not okr or not b or b.x1 == nil or b.z == nil then return false end
    for x = b.x1, b.x2 or b.x1 do
        for y = b.y1, b.y2 or b.y1 do
            local v = set[('%d,%d,%d'):format(x, y, b.z)]
            if v == true or (v ~= nil and v == b.id) then return true end
        end
    end
    return false
end


---------------------------------------------------------------------------
-- (0.105.0) The watcher's state kept with the save. GATES lives only in
-- Lua memory and is cleared when the map unloads: a drawbridge the watcher
-- raised before a reload (or a crash and the reviver's load) was never
-- lowered by open_all, which knew nothing of it. What the watcher holds
-- (armed, and each closed entrance's gates by building id: entrance ids are
-- list places and change) goes into the site data whenever it changes, and
-- comes back after a load: the watcher re-armed once the entrances are
-- scanned again, closed gates matched to their entrances; before the scan,
-- open_all opens the saved gates directly.
-- Kept in its own functions: wrappers round arm, open_all, check and summary.
---------------------------------------------------------------------------
GATES_SAVE_KEY = 'ai-overseer/gates'
-- (apart from GATES, which a scan rebuilds): read back yet, what was read, what was last written
GATES_SAVE = GATES_SAVE or {}

local function saved_read()
    return U.site_get(GATES_SAVE_KEY, {})
end

-- Alternate links are only used to detect jobs, including jobs on a player's lever.
local function alternate_lever_ids(g)
    if g.kind ~= 'bridge' then return nil end
    local ids = {}
    for _, l in ipairs(g.levers or {}) do
        if l.id ~= g.lever_id then table.insert(ids, l.id) end
    end
    if #ids == 0 then return nil end
    table.sort(ids)
    return ids
end

-- What the watcher holds now, by building id.
function gates_snapshot()
    local gates = {}
    for _, e in ipairs(GATES.entrances or {}) do
        -- (0.105.33 fix) one being opened (the dwarf's pull is on its way and
        -- survives the reload) is not saved as a plain close (it was raised
        -- again once lowered); (0.105.36, D2) it is saved with `opening`, so
        -- after a reload it is still the AI's and its opening goes on (left
        -- out, a bridge still up read as the player's gate: never lowered)
        if GATES.closed and GATES.closed[e.id] then
            local opening = (GATES.opening and GATES.opening[e.id]) and true or nil
            -- (0.105.36 fix) only the pieces the AI shut: the player's stay theirs after a reload
            for _, g in ipairs(e.equipment or {}) do
                if ai_piece(e, g) then table.insert(gates, {id = g.id, kind = g.kind, lever_id = g.lever_id,
                                     lever_ids = alternate_lever_ids(g),
                                     drive_lever = g.lever_driven and g.drive_lever or nil,     -- (0.105.23)
                                     opening = opening}) end
            end
            for _, g in ipairs(e.outer or {}) do         -- (0.105.23) the gatehouse's bridge
                if ai_piece(e, g) then
                    table.insert(gates, {id = g.id, kind = g.kind, lever_id = g.lever_id,
                                         lever_ids = alternate_lever_ids(g), opening = opening})
                end
            end
        end
    end
    -- (0.105.32) where a stuck gate was taken down (no lever-driven piece there for a year)
    -- (0.105.33) the most dangers seen at once since armed (a restored lockdown keeps its rule)
    return {armed = GATES.armed == true, gates = gates, stuck_removed = stuck_removed_live(),
            peak = GATES.armed and type(GATES.peak) == 'number' and GATES.peak or nil}
end

local function same_snapshot(a, b)
    if (a.armed == true) ~= (b.armed == true) then return false end
    if a.peak ~= b.peak then return false end         -- (0.105.33)
    local sa, sb = a.stuck_removed or {}, b.stuck_removed or {}
    for k, v in pairs(sa) do if sb[k] ~= v then return false end end
    for k, v in pairs(sb) do if sa[k] ~= v then return false end end
    local ga, gb = a.gates or {}, b.gates or {}
    if #ga ~= #gb then return false end
    for i = 1, #ga do
        if ga[i].id ~= gb[i].id or ga[i].lever_id ~= gb[i].lever_id then return false end
        local la, lb = ga[i].lever_ids or {}, gb[i].lever_ids or {}
        if #la ~= #lb then return false end
        for j = 1, #la do if la[j] ~= lb[j] then return false end end
        if (ga[i].opening == true) ~= (gb[i].opening == true) then return false end   -- (0.105.36)
    end
    return true
end

-- Into the save when it changed. Not before the saved state was read back
-- (a fresh GATES after a reload must not write over what the save holds).
function gates_persist()
    -- (nor while the saved state waits for a scan to be matched up)
    if not GATES_SAVE.restored or GATES_SAVE.saved then return false end
    local snap = gates_snapshot()
    if GATES_SAVE.persisted and same_snapshot(snap, GATES_SAVE.persisted) then return false end
    local ok = U.site_put(GATES_SAVE_KEY, snap)
    if ok then GATES_SAVE.persisted = snap end
    return ok
end

-- A lever whose jobs can't be read counts as pulled: a second pull would undo the first.
local function saved_pull_pending(g, links)
    for _, ids in ipairs({{g.lever_id}, links[g.id] or {}, g.lever_ids or {}}) do
        for _, lid in ipairs(ids) do
            local pending, read = lever_pull_pending(lid)
            if pending or not read then return true end
        end
    end
    return false
end

-- Open the saved gates straight from their building ids (no scan needed).
-- Returns opened, still waiting.
function open_saved_gates(saved)
    local opened, waiting = 0, 0
    local ok_links, links = pcall(lever_links)    -- older saves only kept the preferred lever
    links = ok_links and links or {}
    local held = seal_holds()            -- (0.105.26 seal fix) the cavern seal's stay shut
    for _, g in ipairs(saved.gates or {}) do
        local b = df.building.find(g.id)
        if b and seal_has(held, g) then
            waiting = waiting + 1
        elseif b then
            if g.kind == 'bridge' then
                local ok, raised, moving = pcall(function()
                    local f = b.gate_flags
                    return f.raised, f.raising or f.lowering
                end)
                local pending = saved_pull_pending(g, links)
                if not ok or raised or moving or pending then
                    if ok and raised and not moving and not pending and g.lever_id and #b.jobs == 0
                            and travel_lever_ok(g.lever_id, b.id, 'pull')
                            and not bridge_occupied(b) and not bridge_hold(b, false) and pull(g.lever_id) then
                        opened = opened + 1
                    end
                    waiting = waiting + 1
                end
            else
                local ok = pcall(function()
                    -- (0.105.47) DF's walk groups follow the unlock (ai-util lock_door)
                    if lock_gate(b, false) then opened = opened + 1 end
                end)
                if not ok then waiting = waiting + 1 end
                -- (0.105.23) a hatch on a lever: its lever opens it (at once)
                if ok and g.drive_lever and door_shut(b) then
                    if pull_instant(g.drive_lever) then
                        opened = opened + 1
                        pcall(note_split_after_open, g, b)      -- (0.105.32)
                    else
                        waiting = waiting + 1
                    end
                end
            end
        end
    end
    return opened, waiting
end

-- After a load: the saved state read back once; once the entrances are
-- scanned, the watcher re-armed and the closed gates matched up. hold
-- (0.105.152, restore_lockdown): a saved lockdown armed as it was, no
-- entrance opened on the way (one being opened when saved: shut, the
-- watcher's looks open it).
function gates_restore(hold)
    if not GATES_SAVE.restored then
        GATES_SAVE.restored = true
        local saved = saved_read()
        GATES_SAVE.persisted = saved
        -- (0.105.32) the stuck gates taken down, kept whatever else was saved
        GATES.stuck_removed = type(saved.stuck_removed) == 'table' and copy_stuck(saved.stuck_removed) or nil
        -- (nothing closed and not armed: nothing to bring back)
        if saved.armed or next(saved.gates or {}) ~= nil then GATES_SAVE.saved = saved end
    end
    local saved = GATES_SAVE.saved
    if not saved or not GATES.scanned or not GATES.entrances then return nil end
    GATES_SAVE.saved = nil
    local ids, op = {}, {}
    for _, g in ipairs(saved.gates or {}) do
        ids[g.id] = true
        if g.opening and hold ~= true then op[g.id] = true end       -- (0.105.36, D2) being opened when saved
    end
    local closed, opening = {}, {}
    for _, e in ipairs(GATES.entrances) do
        for id in pairs(entrance_gate_ids(e)) do       -- (0.105.33) the outer drawbridge too
            if ids[id] then closed[e.id] = true end
            if op[id] then opening[e.id] = true end
        end
    end
    -- (0.105.36 fix) the saved gates are the pieces the AI shut (a save from
    -- before saved every piece of a closed entrance: all of them, as then)
    GATES.mine = type(GATES.mine) == 'table' and GATES.mine or {}
    for id in pairs(ids) do GATES.mine[id] = true end
    if saved.armed and not GATES.armed then
        -- (0.105.33) the closed entrances (and the peak) in place before the first look
        pcall(GATES_ORIG.arm, {closed = closed, opening = opening, peak = saved.peak,
                                    hold = hold == true or nil})
    end
    GATES.closed = GATES.closed or {}
    GATES.opening = GATES.opening or {}
    -- (0.105.47, J16) not an entrance the re-validation just opened (its danger gone)
    local lifted = GATES.lifted_now or {}
    GATES.lifted_now = nil
    for id in pairs(closed) do if not lifted[id] then GATES.closed[id] = true end end
    -- (0.105.36, D2) still the AI's, and opened (not pulled back shut as a lost close)
    for id in pairs(opening) do if GATES.closed[id] then GATES.opening[id] = true end end
    if not GATES.armed and next(GATES.closed) ~= nil then
        GATES.open_keep = true         -- (0.119: ai-gate-were)
        pcall(GATES_ORIG.open_all)     -- (waiting gates: its reopen timer tries again)
    end
    GATES_SAVE.restored_from_save = {armed = saved.armed == true, gates = #(saved.gates or {})}
    return GATES_SAVE.restored_from_save
end

-- (0.105.152) The AI stopping with a danger about (or the dangers unread):
-- a saved lockdown still in force armed again, so the watcher goes on
-- looking, with nothing opened. A saved state that is not armed is left in
-- the save: bringing it back opens its gates (gates_restore's last step).
function restore_lockdown()
    local saved = GATES_SAVE.saved
    if not GATES_SAVE.restored then saved = saved_read() end
    if type(saved) ~= 'table' or saved.armed ~= true then return nil end
    return gates_restore(true)
end

---------------------------------------------------------------------------
-- (0.105.26) Citizens stranded outside. E (3-5 Nov): 8 citizens were shut
-- out after a surface fire and died there; nothing saw it. A citizen is
-- stranded when they stand outside the map of the inside (or on a cut
-- entrance's porch) and can't walk back in: their walk group isn't the
-- fort's interior (the founding stair under its lid, else a meeting hall,
-- else where most citizens inside stand), or every way in from where they
-- stand is shut. Why, when it can be told: a gate the watcher holds shut
-- ("lockdown"), another gate shut ("gate_shut": a raised bridge, a locked
-- door, a lever's hatch), or no way at all ("no_path": a collapse, a fire's
-- ruin, a channel). How long each has been out is counted from the first
-- report that saw them out (a reload starts the count again).
---------------------------------------------------------------------------

STRANDED_SINCE = STRANDED_SINCE or {}      -- unit id -> abs tick first seen outside
-- (0.109.1) A citizen on no walkable ground: since when, and where. Those "cut off
-- outside" at z170 in A, B, C and F (24 Dec, over 100 stairs refused, the orchard's
-- trees felled under them) were picking fruit off a stepladder: a spot in the open air
-- beside the crown, another tree each time, "out" for as long as they had been outdoors.
OFF_GROUND = OFF_GROUND or {}              -- unit id -> {since, x, y, z}
PICK_STUCK = 3 * 1200                      -- a fruit picker on the same tile this long is stuck after all
STRANDED_MAX = 20                          -- rows reported at most
STRANDED_OUTS = 40                         -- each entrance's outside tiles read for their walk groups

local function wgroup(x, y, z)
    local ok, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z))
    return ok and type(g) == 'number' and g or 0
end

-- The fort's interior: {what, x, y, z, group}, or nil.
function fort_interior()
    for _, e in ipairs(GATES.entrances or {}) do
        if e.lid then
            local okh, h = pcall(lid_hatch, e)
            if okh and h then
                local g = wgroup(h.x, h.y, h.z - 1)
                if g ~= 0 then return {what = 'founding stair', x = h.x, y = h.y, z = h.z - 1, group = g} end
            end
        end
    end
    local okz, zones = pcall(function() return df.global.world.buildings.other.ZONE_MEETING_HALL end)
    for _, zn in ipairs(okz and zones or {}) do
        local okp, x, y, z = pcall(function() return zn.centerx, zn.centery, zn.z end)
        -- (r9, audit A3 9) a meeting area under the sky (the garden court's)
        -- is outside the gates: never the fort's interior
        local okd, des = pcall(function() return okp and x and dfhack.maps.getTileFlags(x, y, z) end)
        if okd and des and des.outside then okp = false end
        if okp and x then
            local g = wgroup(x, y, z)
            if g ~= 0 then return {what = 'meeting hall', x = x, y = y, z = z, group = g} end
        end
    end
    if GATES.inside then
        local count, best, bg = {}, 0, nil
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            if GATES.inside[key(u.pos.x, u.pos.y, u.pos.z)] then
                local g = wgroup(u.pos.x, u.pos.y, u.pos.z)
                if g ~= 0 then
                    count[g] = (count[g] or 0) + 1
                    if count[g] > best then best, bg = count[g], g end
                end
            end
        end
        if bg then return {what = 'citizens inside', group = bg} end
    end
end

-- Is one gate shut now? A lever's door or hatch by DF's `closed`, a bridge
-- raised, any other door or hatch locked.
local function gate_shut_now(g)
    local okb, b = pcall(df.building.find, g.id)
    if not okb or not b then return false end
    if g.kind == 'bridge' then
        local ok, r = pcall(function() return b.gate_flags.raised end)
        return ok and r or false
    end
    if g.lever_driven then return door_shut(b) == true end
    local ok, f = pcall(function() return b.door_flags.forbidden end)
    return ok and f or false
end

-- One entrance: shut (and by the AI's watcher?), and the walk groups of its
-- outside tiles (where a citizen stands who would come in by it).
local function entrance_ways(e)
    local groups, n = {}, 0
    for k in pairs(e.outs or {}) do
        local x, y, z = unkey(k)
        local g = wgroup(x, y, z)
        if g ~= 0 then groups[g] = true end
        n = n + 1
        if n >= STRANDED_OUTS then break end
    end
    local shut, by_ai = false, false
    if GATES.closed and GATES.closed[e.id] then
        shut, by_ai = true, true
    elseif #(e.equipment or {}) > 0 then
        -- shut when every gate it needs is shut (each one seals it alone? no:
        -- the scan keeps only the ones it needs, so any one open lets them in)
        shut = true
        for _, g in ipairs(e.equipment) do
            if not gate_shut_now(g) then shut = false end
        end
    end
    -- (0.105.48, K2) a gatehouse's raised drawbridge (e.outer) stands in front
    -- of the hatch: it shuts the way alone (read as no path, a way was dug in
    -- while the bridge stayed up)
    -- (0.106.3) beyond: the walk groups round the raised bridge. The tiles just
    -- outside the hatch are then the pocket behind it, so a citizen before the
    -- bridge read as "no path" and no gate was opened for them (23 Dec, a test fort)
    local beyond = {}
    for _, g in ipairs(e.outer or {}) do
        if gate_shut_now(g) then
            shut = true
            pcall(function()
                local b = df.building.find(g.id)
                for x = b.x1 - 1, b.x2 + 1 do
                    for y = b.y1 - 1, b.y2 + 1 do
                        if x < b.x1 or x > b.x2 or y < b.y1 or y > b.y2 then
                            local wg = wgroup(x, y, b.z)
                            if wg ~= 0 then beyond[wg] = true end
                        end
                    end
                end
            end)
        end
    end
    -- (0.111) unbooked, but a piece the AI shut is what shuts it still: the AI's to open (it read as the player's: a way was dug)
    if shut and not by_ai and own_shut(e) then by_ai = true end
    return {e = e, groups = groups, beyond = beyond, shut = shut, by_ai = by_ai}
end

local function readable(u)
    local ok, n = pcall(dfhack.units.getReadableName, u)
    if not ok then return 'unit ' .. tostring(u.id) end
    if dfhack.df2utf then
        local okc, c = pcall(dfhack.df2utf, n)
        if okc and c then n = c end
    end
    return n
end

local function on_cavern_tile(p)
    local ok, des = pcall(dfhack.maps.getTileFlags, p.x, p.y, p.z)
    return ok and des and (des.feature_global or des.feature_local) and true or false
end

-- Pure: why a citizen outside can't come in, from their walk group, the
-- interior's, and the ways in. nil: not stranded. Returns cause, way, and
-- (gate_stuck) the piece. (0.105.32) splits: {{e, piece}, ...}, the gates
-- that read open with DF's walk map split at them: a citizen in a split's
-- outside group is held out by that gate ("gate_stuck"), not by no path.
function stranded_cause(g, interior_group, ways, splits)
    if g ~= 0 and g ~= interior_group then
        for _, sp in ipairs(splits or {}) do
            if sp.piece.outside_group == g then return 'gate_stuck', {e = sp.e}, sp.piece end
        end
    end
    local mine, open_way = {}, false
    for _, w in ipairs(ways) do
        if g ~= 0 and (w.groups[g] or (g ~= interior_group and w.beyond and w.beyond[g])) then
            table.insert(mine, w)
            if not w.shut then open_way = true end
        end
    end
    local cut_off = interior_group ~= nil and g ~= 0 and g ~= interior_group
    if #mine > 0 and not open_way then
        -- every way in from where they stand is shut
        local w = mine[1]
        for _, m in ipairs(mine) do if m.by_ai then w = m break end end
        return w.by_ai and (GATES.armed and 'lockdown' or 'gate_shut') or 'gate_shut', w
    end
    if cut_off then return 'no_path', nil end
    return nil
end

-- Ticks a citizen has been on no walkable ground, in a row as the looks saw it. A fruit
-- picker (DFHack's warn-stranded lets them be too): 0, until PICK_STUCK on one tile.
function off_ground(u, now)
    local p, r = u.pos, OFF_GROUND[u.id]
    if not r or r.since > now then
        r = {since = now, x = p.x, y = p.y, z = p.z}
        OFF_GROUND[u.id] = r
    end
    local ok, picks = pcall(function()
        local j = u.job.current_job
        return j ~= nil and j.job_type == df.job_type.GatherPlants
    end)
    if ok and picks then
        if r.x ~= p.x or r.y ~= p.y or r.z ~= p.z then r.since = now end
        r.x, r.y, r.z = p.x, p.y, p.z
        if now - r.since < PICK_STUCK then return 0, true end
    end
    return now - r.since
end

-- (0.114) In a crown or on a ladder beside one, no ground: a branch can be a walk group of its own, and the
-- picker on it read as cut off "since he went out" (B, game 3: an orchard tree marked four times for two pickers).
CROWN = {BRANCH = true, TRUNK_BRANCH = true, TWIG = true, EMPTY = true, RAMP_TOP = true}
local function in_crown(p)
    local ok, yes = pcall(function()
        local t = tile(p.x, p.y, p.z)
        return t.material == 'TREE' or CROWN[t.shape] == true
    end)
    return ok and yes or false
end

-- (0.114) On a mission and still getting on: a traveller climbs to the map's edge where nobody can walk (game 4: a
-- messenger "lost" in the caverns, a tree marked for him, a stair asked; he was off the map two days later).
WAYFARERS = WAYFARERS or {}                -- unit id -> {x, y, z, tick}: where he last got on from
WAYFARER_TILES = 3
WAYFARER_DAYS = 10                         -- cut off longer than this: a rescue like anybody's

function under_way(u, now)
    local ok, set = pcall(function() return reqscript('ai-missions').travellers() end)
    if not ok or type(set) ~= 'table' or not set[u.id] then WAYFARERS[u.id] = nil return false, false end
    local p, r = u.pos, WAYFARERS[u.id]
    if not r or r.tick > now or math.max(math.abs(r.x - p.x), math.abs(r.y - p.y), math.abs(r.z - p.z)) > WAYFARER_TILES then
        r = {x = p.x, y = p.y, z = p.z, tick = now}
        WAYFARERS[u.id] = r
    end
    return now - r.tick < DAY_TICKS and now - (STRANDED_SINCE[u.id] or now) < WAYFARER_DAYS * DAY_TICKS, true
end

-- {interior, list = [{id, name, x, y, z, out_ticks, out_days, cause,
-- in_cavern?, entrance?, by_ai?, danger_near?, gate_danger?, stuck_gate?}],
-- total} or nil without a map of the inside.
function stranded_citizens()
    if not GATES.scanned or not GATES.inside then return nil end
    local now = U.abs_tick()
    -- (0.105.32) the split gates, read now unless the report just did
    if GATES.splits_at ~= now then pcall(gate_splits) end
    local splits = {}
    for _, e in ipairs(GATES.entrances or {}) do
        for _, piece in ipairs(e.split or {}) do table.insert(splits, {e = e, piece = piece}) end
    end
    local interior = fort_interior()
    local ways = {}
    for _, e in ipairs(GATES.entrances or {}) do
        local ok, w = pcall(entrance_ways, e)
        if ok and w then table.insert(ways, w) end
    end
    local porches = {}
    for _, e in ipairs(GATES.entrances or {}) do if e.porch then table.insert(porches, e.porch) end end
    local okv, vis, unread = pcall(visible_dangers)
    vis = okv and vis or {}
    -- (0.109.1) every danger there is is shut in the caverns (and none the watcher saw is out of sight)
    local below = #vis > 0 and unread == 0 and not (GATES.armed and (type(GATES.peak) ~= 'number' or #vis < GATES.peak))
    for _, d in ipairs(vis) do if not d.sealed then below = false end end
    local shared_at, links = {}, nil     -- (0.105.35 merge) an entrance's shared player lever, once a call
    local function shared_of(e)
        if shared_at[e.id] == nil then
            if links == nil then
                local okl, l = pcall(lever_links)
                links = okl and l or {}
            end
            local okp, sh = pcall(players_shared_levers, e, links)
            shared_at[e.id] = okp and sh[1] or false
        end
        return shared_at[e.id] or nil
    end
    local seen, list, total = {}, {}, 0
    -- (0.106.3) the cursed walled in over the full moon are not stranded
    local okk, kept = pcall(function() return reqscript('ai-feat-weres').kept_ids() end)
    kept = okk and type(kept) == 'table' and kept or {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        seen[u.id] = true
        local p = u.pos
        local k = key(p.x, p.y, p.z)
        local out = not GATES.inside[k]
        for _, po in ipairs(porches) do if po[k] then out = true end end
        if not out or kept[u.id] then
            STRANDED_SINCE[u.id], OFF_GROUND[u.id] = nil, nil
        else
            STRANDED_SINCE[u.id] = STRANDED_SINCE[u.id] or now
            local g = wgroup(p.x, p.y, p.z)
            local cause, w, stuck = stranded_cause(g, interior and interior.group or nil, ways, splits)
            -- (0.105.153) out for a while and on no walkable ground (up a tree, in
            -- the water): no walk group, so no way in either (was not reported)
            local F = gates_feat()
            local off
            if g == 0 then off = off_ground(u, now)
            elseif cause == 'no_path' then       -- (a branch or ledge of its own walk group: the clock runs on)
                local since, picks = off_ground(u, now)
                if F and F.SWITCH.perch ~= false and in_crown(p) then
                    off = since
                    if picks then cause = nil end
                end
            else OFF_GROUND[u.id] = nil end
            if F and not cause and g == 0 and off >= 200 then cause = 'no_path' end
            local going, traveller
            if cause == 'no_path' and F then going, traveller = under_way(u, now) end
            if going and F.SWITCH.perch ~= false then cause = nil end
            if cause then
                total = total + 1
                if #list < STRANDED_MAX then
                    local t = off or now - STRANDED_SINCE[u.id]       -- (0.109.1) off the ground: since then, not since they went out
                    local row = {id = u.id, name = readable(u), x = p.x, y = p.y, z = p.z, cause = cause,
                                 out_ticks = t, out_days = t // DAY_TICKS, group = g}
                    if on_cavern_tile(p) then row.in_cavern = true
                    elseif cause == 'no_path' then     -- (0.118) in the far rescue's lock: no way in is dug to them, it would open the cavern
                        local okl, lock = pcall(function() return reqscript('ai-far-rescue').in_lock(p.x, p.y, p.z) end)
                        if okl and lock then row.in_cavern, row.far_lock = true, true end
                    end
                    if traveller then row.mission = true end              -- (0.115) on a mission, at one spot for a day or out for ten
                    if stuck then row.stuck_gate = stuck.id end           -- (0.105.32)
                    if F and cause == 'no_path' then
                        local okp, how = pcall(F.perch, _ENV, p, g)
                        row.perch = okp and how or nil
                    end
                    local near = math.huge
                    for _, d in ipairs(vis) do
                        if row.in_cavern or not d.sealed then
                            near = math.min(near, math.max(math.abs(d.pos.x - p.x), math.abs(d.pos.y - p.y))
                                            + 3 * math.abs(d.pos.z - p.z))
                        end
                    end
                    if near < math.huge then row.danger_near = near end
                    if below and not row.in_cavern then row.danger_sealed = true end
                    if w then
                        row.entrance = {id = w.e.id, kind = w.e.kind, x = w.e.x, y = w.e.y, z = w.e.z}
                        row.by_ai = w.by_ai
                        if not w.by_ai then
                            -- (0.105.35 merge) shut on the player's lever that works other things too
                            local sh = shared_of(w.e)
                            if sh then row.entrance.shared_lever, row.entrance.works_other = sh.lever, sh.others end
                        end
                        local gd = math.huge
                        for _, d in ipairs(vis) do
                            local okd, dd = pcall(distance_to, w.e, d.pos)
                            if okd then gd = math.min(gd, dd) end
                        end
                        if gd < math.huge then row.gate_danger = gd end
                    end
                    table.insert(list, row)
                end
            end
        end
    end
    for id in pairs(STRANDED_SINCE) do if not seen[id] then STRANDED_SINCE[id], OFF_GROUND[id], WAYFARERS[id] = nil, nil, nil end end
    return {interior = interior, list = list, total = total}
end

---------------------------------------------------------------------------
-- (0.106.3) Citizens shut outside let in by the game's own look, within hours.
-- The brain sees them once a cycle, a day apart in a fast fort. While a gate the
-- AI shut is shut, each CHECK_TICKS: an entrance being opened with no watcher
-- armed is opened on (an enemy within IMMINENT of it: the watcher armed, which
-- shuts it); one shut with citizens held out by it for LETIN_AFTER ticks is
-- opened by open_entrance (its own refusals), only when every creature could be
-- read, no invader or great danger is in sight, nothing is within WIDE of it,
-- and, the watcher armed, none it has seen is out of sight now (an ambush that
-- hid again: the watcher's own clear looks open it). With any danger on the map
-- the watcher is armed after it. The player's gates, a cavern's, the seal's and
-- the lure's are never touched. Off: gates_let_in_on.
---------------------------------------------------------------------------
LETIN_AFTER = 200
LETIN = LETIN or {seen = {}, n = 0}

-- A piece of this entrance the AI shut (GATES.mine) and that is shut still?
function own_shut(e)
    if type(GATES.mine) ~= 'table' then return false end
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local b = GATES.mine[g.id] and not g.well_shaft and df.building.find(g.id)
            if b and piece_shut(g, b) then return true end
        end
    end
    return false
end

-- The AI's pieces of e that shut the way still and are not on their way open:
-- {{id, kind, why}}. only: {[id] = true}, those asked for (an opened entrance's
-- pieces are no longer booked as whose they are).
function shut_parts(e, only)
    local out, held = {}, seal_holds()
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local b = not g.well_shaft and df.building.find(g.id)
            local mine = b and (only and only[g.id] or not only and ai_piece(e, g))
            if mine and piece_shut(g, b) and not just_pulled(g.id) then
                local why = 'its lever did not open it'
                if seal_has(held, g) then why = 'the cavern seal holds it'
                elseif g.kind == 'bridge' then
                    local okh, on, how = pcall(bridge_hold, b, false)
                    if not okh or on then why = 'somebody stands on it or beside it (' .. tostring(okh and how or 'unread') .. ')'
                    elseif not g.lever_id then why = 'no lever of the AI works it' end
                end
                table.insert(out, {id = g.id, kind = g.kind, why = why})
            end
        end
    end
    return out
end

-- One of the fort's own outside who must not simply be let in: changed (a were),
-- crazed, or not to be read.
local function odd_outside()
    local okk, kept = pcall(function() return reqscript('ai-feat-weres').kept_ids() end)
    kept = okk and type(kept) == 'table' and kept or {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local k = key(u.pos.x, u.pos.y, u.pos.z)
        local out = not GATES.inside[k]
        for _, e in ipairs(GATES.entrances or {}) do if e.porch and e.porch[k] then out = true end end      -- (0.118: as stranded_citizens)
        if not kept[u.id] and out then
            local ok, odd = pcall(function()
                return (u.enemy.normal_race ~= -1 and u.enemy.normal_race ~= u.race) or dfhack.units.isCrazed(u)
            end)
            if not ok or odd then return true end
        end
    end
    return false
end

local function dangers_read()
    local F = gates_feat()
    if F then return F.read_dangers() end
    local ok, vis, unread = pcall(visible_dangers)
    return ok and type(vis) == 'table' and (unread or 0) == 0 and vis or nil
end

function let_in_look()
    if not GATES.scanned or not GATES.inside or ai_halted() then return end
    local vis = dangers_read()
    if not vis then LETIN.seen = {} return end
    local F = gates_feat()
    local bad = false
    for _, d in ipairs(vis) do if d.invader or d.great then bad = true end end
    local hid = GATES.armed and (type(GATES.peak) ~= 'number' or #vis < GATES.peak)
    local may = F and F.SWITCH.let_in ~= false and not F.ST.pulse and not bad and not hid
        and citizens_outside() > 0 and not odd_outside()
    local lure, st = lure_holds(), nil
    for _, e in ipairs(GATES.entrances or {}) do
        local skip = e.kind == 'cavern' or sealed_entrance(e)
        for id in pairs(entrance_gate_ids(e)) do if lure[id] then skip = true end end
        local booked = GATES.closed and GATES.closed[e.id]
        local nearest = math.huge
        for _, d in ipairs(vis) do nearest = math.min(nearest, distance_to(e, d.pos)) end
        local who = {}
        if skip then
            -- (left to its own rule)
        elseif booked and GATES.opening and GATES.opening[e.id] then
            if not GATES.armed then
                if nearest <= IMMINENT then arm() else set_entrance(e, false) end
                pcall(gates_persist)
            end
        elseif may and nearest > WIDE and (booked or own_shut(e)) then
            st = st or stranded_citizens() or {list = {}}
            for _, r in ipairs(st.list) do
                if r.entrance and r.entrance.id == e.id and not r.in_cavern
                        and (r.cause == 'gate_shut' or r.cause == 'lockdown') then table.insert(who, r) end
            end
        end
        local now = U.abs_tick()
        if #who == 0 then
            LETIN.seen[e.id] = nil
        elseif not LETIN.seen[e.id] or LETIN.seen[e.id] > now then
            LETIN.seen[e.id] = now
        elseif now - LETIN.seen[e.id] >= LETIN_AFTER then
            local r = open_entrance(e.id, false, false)
            if #vis > 0 and not GATES.armed and (r.ok or (r.opened or 0) > 0) then arm() end
            local why = r.ok and 'opened' or tostring(r.error)
            if r.ok then LETIN.seen[e.id], LETIN.n = nil, LETIN.n + 1 end
            if r.ok or LETIN.why ~= why then
                F.note('let_in', ('%d citizen(s) shut outside (%s) with no enemy near: the gate at %d,%d,%d %s'):format(
                    #who, tostring(who[1].name), e.x, e.y, e.z, r.ok and 'opened for them' or 'is not open yet: ' .. why:sub(1, 160)),
                    {spot = ('%d,%d,%d'):format(e.x, e.y, e.z)})
            end
            LETIN.why = why
        end
    end
end

-- The look's one timer, while something the AI shut is shut.
function let_in_start()
    local function due()
        if next(GATES.closed or {}) ~= nil then return true end
        for _, e in ipairs(GATES.entrances or {}) do if own_shut(e) then return true end end
        return false
    end
    if LETIN.timer ~= nil then
        local ok, active = pcall(dfhack.timeout_active, LETIN.timer)
        if ok and active then return end
    end
    if not due() then return end
    LETIN.timer = dfhack.timeout(CHECK_TICKS, 'ticks', function()
        LETIN.timer = nil
        local ok, err = (dfhack.ai_watched or pcall)(function() return let_in_look() end, 'let_in')
        LETIN.error = not ok and tostring(err):sub(1, 160) or nil
        let_in_start()
    end)
end

-- (13e) this file's locals the later parts use, as module names (each takes
-- them back as locals of its own)
_ENV.wgroup, _ENV.on_cavern_tile = wgroup, on_cavern_tile
_ENV.entrance_ways = entrance_ways     -- (0.105.48, K2) for the tests

---------------------------------------------------------------------------
-- (0.109.1) The trees marked for a citizen up in one (ai-feat-gates fell_tree): a
-- woodcutter goes out to each, so its mark is taken back when a danger comes. Kept
-- with the save; looked at every CHECK_TICKS while one stands.
---------------------------------------------------------------------------
FELL_KEY = 'ai-overseer/gates-fells'
FELL_ENEMY = 30          -- tiles, twice that for a flier
FELL_LONG = 1200         -- stuck this long, no walker farther off stops it; a great flier always does
FELL_TIMER = FELL_TIMER or {}

-- The danger (of visible_dangers' rows) that stops a felling at pos: its distance, or nil.
-- (a killer bird of its own: vis has them as a flock of three only)
function fell_danger(vis, pos, stuck)
    local okb, bird = pcall(function() return reqscript('ai-killer-birds').near(pos, 2 * FELL_ENEMY) end)
    if okb and bird then return bird end
    for _, d in ipairs(vis) do
        if not d.sealed then
            local ok, f = pcall(function() return df.unit.find(d.id).enemy.caste_flags.FLIER end)
            local flies = not (ok and f == false)          -- (unread: it may)
            local dd = math.max(math.abs(d.pos.x - pos.x), math.abs(d.pos.y - pos.y))
            if dd <= (flies and 2 or 1) * FELL_ENEMY or (d.great and (flies or stuck < FELL_LONG)) then return dd end
        end
    end
    return nil
end

-- (0.114) Nobody is up there for whom it was marked: he came down by himself, or left the map (game 4: a woodcutter
-- would have crossed the cavern for a messenger gone for days).
local function nobody_up(r)
    if not r.unit then return false end
    local ok, gone = pcall(function()
        local u = df.unit.find(r.unit)
        if not u or u.flags1.inactive or dfhack.units.isDead(u) then return true end
        return not in_crown(u.pos) or math.max(math.abs(u.pos.x - r.x), math.abs(u.pos.y - r.y)) > 20
    end)
    return ok and gone
end

local function fells()
    local rec = U.site_get(FELL_KEY, {})
    return type(rec) == 'table' and type(rec.list) == 'table' and rec.list or {}
end

-- (0.118) Where they stand, for the work leash (ai-leash): a cutter in its burrow could take none past it.
function fell_spots() return fells() end

function fell_look()
    FELL_TIMER.id = nil
    local list = fells()
    if #list == 0 then return 0 end
    local F, kept, now = gates_feat(), {}, U.abs_tick()
    local vis = F and not ai_halted() and F.read_dangers() or nil
    for _, r in ipairs(list) do
        local okp, plant = pcall(dfhack.maps.getPlantAtTile, r.x, r.y, r.z)
        local okm, marked = pcall(function() return plant and dfhack.designations.isPlantMarked(plant) end)
        local dd = vis and fell_danger(vis, r, (r.stuck or 0) + math.max(0, now - (r.tick or now)))
        if okp and okm and not marked then
            -- felled, or the mark gone
        elseif dd and okp and plant and pcall(dfhack.designations.unmarkPlant, plant) then
            F.note('tree_back', ('the tree at %d,%d,%d is not felled for now: an enemy is %d tiles from it'):format(r.x, r.y, r.z, dd),
                   {unit_id = r.unit})
        elseif r.other and nobody_up(r) then
            -- (0.118) not our mark: it stands, out of the book
        elseif F and F.SWITCH.perch ~= false and okp and plant and nobody_up(r) and pcall(dfhack.designations.unmarkPlant, plant) then
            F.note('tree_free', ('the tree at %d,%d,%d is left standing: nobody is up in it any more'):format(r.x, r.y, r.z), {unit_id = r.unit})
        else
            table.insert(kept, r)
        end
    end
    if #kept ~= #list then U.site_put(FELL_KEY, {list = kept}) end
    if #kept > 0 then FELL_TIMER.id = dfhack.timeout(CHECK_TICKS, 'ticks', function() fell_beat() end) end
    return #kept
end

-- (0.114) a look that failed ended the watch, and the woodcutter was let go out: it goes on
function fell_beat()
    local ok = (dfhack.ai_watched or pcall)(function() return fell_look() end, 'trees_marked')
    if not ok then FELL_TIMER.id = dfhack.timeout(CHECK_TICKS, 'ticks', function() fell_beat() end) end
end

-- The look going again (each report; a load drops the timer).
function fell_watch()
    local ok, active = pcall(function() return FELL_TIMER.id and dfhack.timeout_active(FELL_TIMER.id) end)
    if not (ok and active) then fell_beat() end
end

-- True once the mark to come is in the save; else none is made.
function fell_book(r)
    local list = fells()
    table.insert(list, r)
    return U.site_put(FELL_KEY, {list = list}) and true or false
end
