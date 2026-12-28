-- ai-gates-stuck: a gate the game treats as shut (unstick_gate, open_entrance,
-- close_threatened_gates, free_gate_jobs) and the save-aware arm/open_all/check/summary.
--
-- (13e) A part of ai-gates, not a script of its own: ai-gates.lua loads it
-- into its own environment, so every name here is reqscript('ai-gates').name
-- and the helpers defined there (tile, building_at, key, ...) are in reach.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-gates-stuck'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, key, STAIR_UP, ref_ids, set_entrance, wgroup, on_cavern_tile = U, key, STAIR_UP, ref_ids, set_entrance, wgroup, on_cavern_tile   -- (13e) the hub's and earlier parts' locals

---------------------------------------------------------------------------
-- (0.105.32) A gate the game treats as shut. E (8 Nov): the founding
-- stair's hatch, on its lever, was shut and opened again by instant pulls
-- in a brief alarm; from then on it read open (`closed` false) but DF's walk
-- map was split at it (the hatch and the surface one group, the stair under
-- it and the fort another). Every citizen who went out, and every migrant
-- wave, was stranded there and reported as "no path"; 64 died of thirst
-- with 470+ drinks in store. Why DF held it is not known (a flag the report
-- didn't read, the walk map not redone after the instant pull, the half-done
-- link), so the fix doesn't need to know it:
--   gate_splits()   each entrance's doors and hatches that read open (not
--                   closed, not locked) with their two sides in different
--                   walk groups: the entrance's `split`, with everything
--                   about the piece (flags, tiles, link). A few walk-group
--                   reads a piece, at each report.
--   unstick_gate()  one step a call: 1 unlock and open it, and ask DF to
--                   redo its walk map; 2 its own lever pulled twice (shut,
--                   open); 3 the piece taken down (the AI's only), and the
--                   spot remembered (GATES.stuck_removed, kept with the
--                   save): no lever drives a new piece there for a year.
-- After each instant pull that opens a gate, its sides are read again; a
-- split is noted (GATES.split_seen: id -> tick) so the report shows since
-- when (a split the report then finds joined is dropped).
---------------------------------------------------------------------------

STUCK_ENEMY_NEAR = 12           -- tiles: no unsticking with an enemy in sight this close to the gate
local DOOR_FLAG_NAMES = {'forbidden', 'internal', 'taken_by_invaders', 'used_by_intruder', 'closed',
                         'operated_by_mechanisms', 'pet_passable', 'accept_pets'}   -- read when pairs can't
local BUILDING_FIELDS = {'close_timer'}        -- other fields a door or hatch may be held by

-- (0.105.153) ai-feat-gates (a gate opened for citizens shut out, judged and
-- looked after), when it is there and switched on; else nil: as before it.
function gates_feat()
    local ok, F = pcall(function() return reqscript('ai-feat-gates') end)
    if ok and type(F) == 'table' and type(F.on) == 'function' and F.on() then return F end
    return nil
end

-- A door or hatch just opened: its two sides read again as time runs.
function watch_open(g, b)
    local F = gates_feat()
    if F then pcall(F.watch, g, b) end
end

-- (for the bridge) an action that carries entrance_spot: its entrance's number
-- now, or the refusal ("entrance moved"); nil: go on.
function pin_entrance(action)
    local F = gates_feat()
    if F then return F.pin_entrance(action) end
    if action.entrance_id ~= nil then
        action.entrance_id = entrance_id_at(action.entrance_spot) or action.entrance_id
    end
    return nil
end

local function stuck_key(x, y, z) return ('%d:%d:%d'):format(x, y, z) end

function copy_stuck(t)
    local out = {}
    for k, v in pairs(t or {}) do
        if type(k) == 'string' and type(v) == 'number' then out[k] = v end
    end
    return out
end

-- The stuck gates taken down less than a year ago ("x:y:z" -> tick), the
-- older ones dropped.
function stuck_removed_live()
    local okn, now = pcall(U.abs_tick)
    local out = {}
    for k, v in pairs(copy_stuck(GATES.stuck_removed)) do
        if not okn or now - v < U.TICKS_PER_YEAR then out[k] = v end
    end
    GATES.stuck_removed = next(out) and out or nil
    return out
end

-- When a stuck gate at this spot was taken down (tick), if less than a year ago.
function stuck_spot(x, y, z)
    if type(GATES.stuck_removed) ~= 'table' or x == nil then return nil end
    return stuck_removed_live()[stuck_key(x, y, z)]
end

local function piece_pos(g)
    return g.x or g.x1, g.y or g.y1, g.z
end

local function shape_at(x, y, z)
    local ok, t = pcall(tile, x, y, z)
    return ok and t and t.shape or nil
end

-- The two tiles a piece joins: a hatch, its own tile and the stair under
-- it; a door, its two walkable neighbours along the way through. nil when
-- it joins nothing (a hatch over no stair).
function piece_sides(kind, x, y, z)
    if kind == 'hatch' then
        local s = shape_at(x, y, z - 1)
        if not (s and STAIR_UP[s]) then return nil end
        return {x = x, y = y, z = z}, {x = x, y = y, z = z - 1}
    elseif kind == 'door' then
        for _, d in ipairs({{1, 0}, {0, 1}}) do
            local a, c = {x = x + d[1], y = y + d[2], z = z}, {x = x - d[1], y = y - d[2], z = z}
            if wgroup(a.x, a.y, a.z) ~= 0 and wgroup(c.x, c.y, c.z) ~= 0 then return a, c end
        end
    end
    return nil
end

-- Reads open: not shut by DF's flag and not locked.
local function reads_open(b)
    local okc, c = pcall(function() return b.door_flags.closed end)
    local okf, f = pcall(function() return b.door_flags.forbidden end)
    return okc and okf and not c and not f
end

-- Every door flag (by pairs, else by name), and the building's other
-- fields that may hold it: what the report can show of why DF holds it.
function piece_flags(b)
    local out = {}
    pcall(function()
        for k, v in pairs(b.door_flags) do
            if type(k) == 'string' and (type(v) == 'boolean' or type(v) == 'number') then out[k] = v end
        end
    end)
    if next(out) == nil then
        for _, n in ipairs(DOOR_FLAG_NAMES) do
            local ok, v = pcall(function() return b.door_flags[n] end)
            if ok and (type(v) == 'boolean' or type(v) == 'number') then out[n] = v end
        end
    end
    for _, f in ipairs(BUILDING_FIELDS) do
        local ok, v = pcall(function() return b[f] end)
        if ok and (type(v) == 'boolean' or type(v) == 'number') then out[f] = v end
    end
    pcall(function()        -- the building's own flags, the ones set
        for k, v in pairs(b.flags) do
            if type(k) == 'string' and v == true then out['building_' .. k] = true end
        end
    end)
    pcall(function() out.jobs = #b.jobs end)
    return out
end

local function tile_name(x, y, z)
    local ok, n = pcall(function()
        local tt = dfhack.maps.getTileType(x, y, z)
        return tt and df.tiletype[tt] or nil
    end)
    return ok and n or nil
end

-- The driving lever, its links, the mechanisms the piece holds.
function piece_link(g, b)
    local out = {status = 'none'}
    local lid = g.drive_lever or g.lever_id
    if lid then
        out.lever_id = lid
        out.status = 'linked'
        pcall(function()
            local lv = df.building.find(lid)
            out.lever_name = tostring(lv.name or '')
            out.linked_mechanisms = #lv.linked_mechanisms
            for _, j in ipairs(lv.jobs or {}) do
                if j.job_type == df.job_type.LinkBuildingToTrigger then out.status = 'linking' end
                if j.job_type == df.job_type.PullLever then out.pull_waiting = true end
            end
        end)
    end
    if g.levers and #g.levers > 1 then
        out.levers = {}
        for _, l in ipairs(g.levers) do table.insert(out.levers, l.id) end
    end
    pcall(function()
        local n, trig = 0, 0
        for _, ci in ipairs(b.contained_items or {}) do
            local it = ci.item
            if it:getType() == df.item_type.TRAPPARTS then n = n + 1 end
            if #ref_ids(it, df.general_ref_type.BUILDING_TRIGGER) > 0 then trig = trig + 1 end
        end
        out.mechanisms, out.trigger_refs = n, trig
    end)
    return out
end

-- Which side is out: the one not in the fort's interior group, else the
-- one off the map of the inside, else (a hatch) the one above it, under it
-- for a cavern's.
local function side_roles(e, kind, a, c, ga, gc, interior_group)
    if interior_group == ga then return gc, ga end
    if interior_group == gc then return ga, gc end
    local ins = GATES.inside or {}
    local ia, ic = ins[key(a.x, a.y, a.z)] == true, ins[key(c.x, c.y, c.z)] == true
    if ia and not ic then return gc, ga end
    if ic and not ia then return ga, gc end
    if kind == 'hatch' and e and e.kind == 'cavern' then return gc, ga end
    return ga, gc
end

-- One piece's walk groups now: split (true/false), and the two groups;
-- nil when it can't be told.
local function sides_now(kind, x, y, z)
    local a, c = piece_sides(kind, x, y, z)
    if not a then return nil end
    local ga, gc = wgroup(a.x, a.y, a.z), wgroup(c.x, c.y, c.z)
    if ga == 0 or gc == 0 then return nil end
    return ga ~= gc, a, c, ga, gc
end

-- (for ai-feat-gates) split now (true/false), nil when it can't be told
function sides_split(kind, x, y, z) return (sides_now(kind, x, y, z)) end

-- The split record of a gate piece, or nil (not split, not open, unread).
function piece_split(e, g, interior_group)
    if g.kind ~= 'door' and g.kind ~= 'hatch' then return nil end
    local okb, b = pcall(df.building.find, g.id)
    if not okb or not b or not reads_open(b) then return nil end
    local x, y, z = piece_pos(g)
    local split, a, c, ga, gc = sides_now(g.kind, x, y, z)
    if not split then return nil end
    local og, ig = side_roles(e, g.kind, a, c, ga, gc, interior_group)
    return {id = g.id, kind = g.kind, x = x, y = y, z = z, outside_group = og, inside_group = ig,
            flags = piece_flags(b),
            tiles = {above = tile_name(x, y, z + 1), at = tile_name(x, y, z), below = tile_name(x, y, z - 1)},
            link = piece_link(g, b)}
end

-- Every entrance's split pieces (e.split, nil when none); split_seen kept
-- for the ones still split. Returns how many.
function gate_splits()
    local okn, now = pcall(U.abs_tick)
    now = okn and now or 0
    local oki, interior = pcall(fort_interior)
    local ig = oki and interior and interior.group or nil
    local seen_old, seen, n = GATES.split_seen or {}, {}, 0
    for _, e in ipairs(GATES.entrances or {}) do
        local list = {}
        for _, g in ipairs(e.equipment or {}) do
            local ok, p = pcall(piece_split, e, g, ig)
            if ok and p then
                seen[p.id] = seen_old[p.id] or now
                p.since = seen[p.id]
                table.insert(list, p)
            end
        end
        e.split = #list > 0 and list or nil
        n = n + #list
    end
    GATES.split_seen = next(seen) and seen or nil
    GATES.splits_at = now
    return n
end

-- After an instant pull meant to open a gate: its sides read again; split
-- ones noted (the report then reads them itself).
function note_split_after_open(g, b)
    local kind = g.kind
    if kind ~= 'door' and kind ~= 'hatch' then return false end
    -- (0.105.153) read here in the pull's own tick, before DF has redone its
    -- map: the verdict that counts is the split watch's, some ticks on
    watch_open(g, b)
    if not reads_open(b) then return false end
    local split = sides_now(kind, b.x1, b.y1, b.z)
    if not split then return false end
    local okn, now = pcall(U.abs_tick)
    GATES.split_seen = GATES.split_seen or {}
    GATES.split_seen[b.id] = GATES.split_seen[b.id] or (okn and now or 0)
    return true
end

function entrance_of_piece(id)          -- (0.119: for ai-span-safe) the entrance a gate piece belongs to, and the piece
    for _, e in ipairs(GATES.entrances or {}) do
        for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
            for _, g in ipairs(list) do if g.id == id then return e, g end end
        end
    end
    return nil
end

local function find_piece(id)
    for _, e in ipairs(GATES.entrances or {}) do
        for _, g in ipairs(e.equipment or {}) do
            if g.id == id then return e, g end
        end
    end
    return nil
end

local function enemy_near(x, y, z)
    local ok, vis = pcall(visible_dangers)
    local best
    for _, d in ipairs(ok and vis or {}) do
        local dd = math.max(math.abs(d.pos.x - x), math.abs(d.pos.y - y)) + 3 * math.abs(d.pos.z - z)
        if not best or dd < best then best = dd end
    end
    return best
end

-- DF asked to redo its walk map, where the field exists. true if set.
-- (0.105.47, J16) ai-util's repath: one way to do it for every module
function reindex_paths()
    return U.repath('unstick') == true
end

-- The AI's own piece: worked by an "AI gate..." lever, or a hatch of a cut
-- the AI made. A player's own gate is never taken down.
local function ai_piece(e, g)
    if g.drive_ai then return true end
    for _, l in ipairs(g.levers or {}) do
        if ai_lever_name(l.name) then return true end
    end
    return e.cut == true and g.kind == 'hatch'
end

local function where(x, y, z) return ('x%d y%d z%d'):format(x, y, z) end

-- One step (1-3) at a gate piece that reads open but DF holds shut.
-- {ok, step, done, split_after, flags_before, flags_after, dry_run?}.
-- (0.105.35) cavern_ok: the brain read the caverns and found no great
-- danger there: a cavern's way gets step 2 too (the AI's own piece
-- only, as anywhere), for citizens cut off on its far side; (v35 fix) never
-- step 3 (taken down) on a cavern's way. (0.105.151 item11) rescue: citizens
-- shut outside, every enemy that reaches them outside (the brain's read).
function unstick_gate(id, step, dry_run, cavern_ok, rescue)
    pcall(gates_restore)        -- (the save's record read back before this one is added)
    if not GATES.scanned then return {ok = false, rejected = true, error = 'map the entrances first'} end
    if step ~= 1 and step ~= 2 and step ~= 3 then
        return {ok = false, rejected = true, error = 'unstick_gate needs step 1, 2 or 3'}
    end
    local e, g = find_piece(id)
    if not g then
        return {ok = false, rejected = true, error = ('no gate %s at a mapped entrance (scan first)'):format(tostring(id))}
    end
    if g.kind ~= 'door' and g.kind ~= 'hatch' then
        return {ok = false, rejected = true, error = 'only a door or hatch is unstuck (a drawbridge is its lever\'s)'}
    end
    local okb, b = pcall(df.building.find, id)
    if not okb or not b then return {ok = false, rejected = true, error = 'that gate is gone'} end
    -- (0.106) open briefly for citizens, a great danger about: not pulled nor
    -- taken down until it is shut again (also with the feature switched off meanwhile)
    local okp, owned = pcall(function() return reqscript('ai-feat-gates').pulse_owns(id) end)
    if okp and owned == true then
        return {ok = false, rejected = true, waiting = true, step = step, pulse = true,
                error = 'this gate is open briefly to let citizens in: it is left alone until it is shut again'}
    end
    local x, y, z = piece_pos(g)
    if seal_has(seal_holds(), g) then
        return {ok = false, rejected = true, step = step,
                error = 'the cavern seal holds this gate shut (a great beast in the caverns): it stays until the seal lifts'}
    end
    local near = enemy_near(x, y, z)
    if near and near <= STUCK_ENEMY_NEAR then
        return {ok = false, rejected = true, step = step, enemy_near = near,
                error = ('an enemy is in sight %d tiles from the gate: it is left as it is until they are gone'):format(near)}
    end
    -- (merge32 review) the split read again now, not trusted from the scan:
    -- a piece whose two sides walk together is left alone (no pull, no
    -- taking down)
    local split_now, sa, sc, sga, sgc = sides_now(g.kind, x, y, z)
    if split_now ~= true then
        return {ok = false, rejected = true, step = step, split_after = split_now,
                error = split_now == false and 'it is not stuck now (both sides are one walk group again): left as it is'
                    or 'its two sides can\'t be read now: left as it is'}
    end
    -- (merge32 review) a cavern's way: never pulled open and shut or taken
    -- down (a hatch the AI put on a cavern's way keeps what's down there out)
    local oki, interior = pcall(fort_interior)
    local og = side_roles(e, g.kind, sa, sc, sga, sgc, oki and interior and interior.group or nil)
    local out_tile = og == sga and sa or sc
    local cavern = e.kind == 'cavern' or on_cavern_tile(out_tile)
    if cavern and step >= 2 and cavern_ok ~= true then
        return {ok = false, rejected = true, step = step, cavern = true,
                error = 'this gate is on a cavern\'s way: the AI does not pull it open and shut or take it down; '
                    .. 'see to it by hand'}
    end
    -- (v35 fix) never taken down on a cavern's way, even with the caverns read
    -- safe now: that way into the caverns would stay open until a door is rebuilt
    if cavern and step == 3 then
        return {ok = false, rejected = true, step = step, cavern = true,
                error = 'this gate is on a cavern\'s way: the AI does not take it down (the way into the caverns '
                    .. 'would stay open)'}
    end
    -- (merge32 review) the gate watcher's: an entrance it holds shut isn't
    -- opened by a pull; nothing is taken down while it is armed or an invader
    -- is in sight
    local held = GATES.closed and GATES.closed[e.id] and true or false
    local okf, locked = pcall(function() return b.door_flags.forbidden end)
    -- (0.105.151 item11) rescue: the brain read citizens shut outside with
    -- every enemy that can reach them outside too (C 5 Dec: the hatch held 4
    -- out, the squads in, 4 dead), none within STUCK_ENEMY_NEAR of the gate
    -- (above): the lever is pulled with the watcher armed or holding the
    -- entrance (it shuts it again when danger comes close, as open_entrance),
    -- and the gate taken down with the watcher armed, never one it holds
    if held and (step == 2 or (step == 1 and (door_shut(b) or (okf and locked))))
            and not (rescue == true and step == 2) then
        return {ok = false, rejected = true, step = step, watcher = true,
                error = 'the gate watcher holds this entrance shut (danger near): it is not pulled until the watcher opens it'}
    end
    if (step == 1 or (step == 2 and rescue ~= true)) and GATES.armed and door_shut(b) then
        return {ok = false, rejected = true, step = step, watcher = true,
                error = 'the gate watcher is armed and this gate reads shut: it is not opened until the alarm is over'}
    end
    if step == 3 then
        local okv, vis = pcall(visible_dangers)
        local invader = false
        for _, d in ipairs(okv and vis or {}) do if d.invader then invader = true end end
        if (held and rescue == true) or ((GATES.armed or invader) and rescue ~= true) then
            return {ok = false, rejected = true, step = step, watcher = true,
                    error = held and rescue == true and 'the gate watcher holds this entrance shut: it is not taken down'
                        or GATES.armed and 'the gate watcher is armed: no gate is taken down until the alarm is over'
                        or 'an invader is in sight on the map: no gate is taken down until they are gone'}
        end
    end
    local before = piece_flags(b)
    local out = {ok = true, step = step, id = id, flags_before = before, dry_run = dry_run or nil}
    local lever = g.drive_lever
    local did = {}
    local function finish_step()
        if dry_run then
            table.insert(did, 'would ask DF to redo its walk map')
        else
            out.reindexed = reindex_paths()
            table.insert(did, out.reindexed and 'asked DF to redo its walk map'
                or 'DF\'s walk map could not be asked to redo (no such field here)')
            local split = sides_now(g.kind, x, y, z)
            out.split_after = split
            out.shut_after = door_shut(b)
            watch_open(g, b)
        end
    end
    if step == 1 then
        local shut = door_shut(b)
        if before.forbidden then table.insert(did, (dry_run and 'would unlock it' or 'unlocked it')) end
        if shut then
            if lever then
                table.insert(did, ('%s its lever %d (it read shut)'):format(dry_run and 'would open it by' or 'opened it by', lever))
            else
                table.insert(did, dry_run and 'would set it open (it read shut, no lever of its own)'
                    or 'set it open (it read shut, no lever of its own)')
            end
        end
        if not dry_run then
            U.lock_door(b, false, 'unstick')
            if shut and lever then
                out.pulled = pull_instant(lever)
                if not out.pulled then table.insert(did, 'the lever pull was refused') end
            elseif shut then
                U.shut_door(b, false, 'unstick')
            end
        end
        finish_step()
    elseif step == 2 then
        if not lever then
            -- (merge32 review) nothing to pull: the step done as nothing, so
            -- the brain goes on to step 3 (a refusal was asked again for ever)
            out.done = 'no lever: skipped'
            out.split_after = split_now
            out.skipped = true
            if not dry_run then out.split_after = sides_now(g.kind, x, y, z); out.flags_after = before end
            return out
        end
        if dry_run then
            table.insert(did, ('would pull its lever %d twice at once (shut, then open)'):format(lever))
        else
            -- (0.118) shut since the brain read it open (the watcher's): one pull opens it, two left it shut
            local n, want = 0, door_shut(b) and 1 or 2
            for _ = 1, want do if pull_instant(lever) then n = n + 1 end end
            out.pulls = n
            table.insert(did, ('pulled its lever %d %d time(s) at once (%s)'):format(lever, n,
                want == 1 and 'it read shut: open' or 'shut, then open'))
            if n < want then out.ok = false; out.error = want == 1 and 'the lever would not be pulled' or 'the lever would not be pulled twice' end
        end
        finish_step()
    else
        if not ai_piece(e, g) then
            return {ok = false, rejected = true, step = step, flags_before = before,
                    error = 'this gate is the player\'s own (no "AI gate" lever works it): the AI does not take it down; '
                        .. 'take it down by hand, or name its lever "AI gate"'}
        end
        local okj, going = pcall(function()
            for _, j in ipairs(b.jobs or {}) do
                if j.job_type == df.job_type.DestroyBuilding then return true end
            end
            return false
        end)
        if okj and going then
            return {ok = false, rejected = true, step = step, flags_before = before,
                    error = 'it is already being taken down'}
        end
        local what = ('the %s at %s'):format(g.kind, where(x, y, z))
        if dry_run then
            table.insert(did, ('would take down %s%s; no lever-driven piece goes back there for a year'):format(
                what, lever and (' (its link to lever ' .. lever .. ' goes with it)') or ''))
        else
            -- DFHack has no call to undo a link: the link goes with the piece
            local okd, gone = pcall(dfhack.buildings.deconstruct, b)
            if not okd then
                return {ok = false, step = step, flags_before = before,
                        error = 'the game would not take it down: ' .. tostring(gone):sub(1, 120)}
            end
            out.removed_now = gone == true
            table.insert(did, ('%s %s%s'):format(gone == true and 'took down' or 'marked for taking down', what,
                lever and (' (its link to lever ' .. lever .. ' goes with it)') or ''))
            local okn, now = pcall(U.abs_tick)
            local s = stuck_removed_live()
            s[stuck_key(x, y, z)] = okn and now or 0
            GATES.stuck_removed = s
            if GATES.split_seen then GATES.split_seen[id] = nil end
            pcall(gates_persist)
            table.insert(did, 'no lever-driven piece goes back there for a year')
            out.split_after = sides_now(g.kind, x, y, z)
        end
    end
    out.done = table.concat(did, '; ')
    if not dry_run then
        local okf, b2 = pcall(df.building.find, id)
        out.flags_after = okf and b2 and piece_flags(b2) or nil
    end
    return out
end

-- (0.105.35 merge) The player's own levers (not named "AI gate...") that
-- opening this entrance would pull (a drawbridge's lever_id, a door's or
-- hatch's drive_lever) and that also work something besides this
-- entrance's gates, read live from the links: {{lever = id, others = n}}.
-- Such a lever is never pulled for the entrance (the pull would work the
-- player's other things too). levers: lever_links()'s map, if already read.
function players_shared_levers(e, levers)
    if not levers then
        local okl, l = pcall(lever_links)
        levers = okl and l or {}
    end
    local mine = entrance_gate_ids(e)
    local out, seen = {}, {}
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local lid = g.kind == 'bridge' and g.lever_id or (g.lever_driven and g.drive_lever) or nil
            if lid and not seen[lid] then
                seen[lid] = true
                local okb, lv = pcall(df.building.find, lid)
                local name = okb and lv and tostring(lv.name or '') or ''
                if not ai_lever_name(name) then
                    local others = 0
                    for _, tid in ipairs(lever_targets(levers, lid)) do
                        if not mine[tid] then others = others + 1 end
                    end
                    if others > 0 then table.insert(out, {lever = lid, others = others}) end
                end
            end
        end
    end
    return out
end

-- (0.105.34) One entrance opened for citizens the AI's gates shut out, while
-- a siege is held off elsewhere (the player: nothing waits for them). Only
-- the gates of this entrance; the watcher stays armed and shuts it again if
-- danger comes within IMMINENT. Refused while a visible danger (or any great
-- danger in sight) is within IMMINENT of it, or the cavern seal holds it.
-- (0.106.2) The shut out called in as their gate opens, with the alarm on: the
-- AI shelter had a patch where they stood (ai-society cover_cut_off), and it
-- was drawn again in the very cycle the gate opened, before DF's walk map
-- joined its two sides (100 ticks later). The one let in stayed in the patch,
-- the gate opened for nobody, twice in three days with goblins 15 tiles off
-- (fort B, 23 Dec). For LET_IN_TICKS they get no patch, and the shelter is
-- drawn again now without it; after that once more, so one still shut out has
-- a patch again whatever the brain does. Returns how many were called, or nil.
LET_IN_TICKS = 600
function call_in(ids)
    local function alarm_on() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end
    local ok, on = pcall(alarm_on)
    if #ids == 0 or not (ok and on) then return nil end
    local now = U.abs_tick()
    -- (0.118) those called to another gate a moment ago stay called (all were forgotten, and by a scan too)
    local called = {}
    for id, till in pairs(type(GATES.let_in) == 'table' and GATES.let_in or {}) do
        if till > now and till - now <= LET_IN_TICKS then called[id] = till end
    end
    GATES.let_in = called
    for _, id in ipairs(ids) do GATES.let_in[id] = now + LET_IN_TICKS end
    pcall(function()
        dfhack.timeout(LET_IN_TICKS + 1, 'ticks', function()
            pcall(function() if alarm_on() then reqscript('ai-society').refresh_shelter() end end)
        end)
    end)
    local okr, r = pcall(function() return reqscript('ai-society').refresh_shelter() end)
    return okr and type(r) == 'table' and r.refreshed and #ids or nil
end

-- (0.105.35) cavern_ok: the brain read the caverns and found no great danger
-- there (its cavern_great, deep_read): a cavern entrance opens too, for
-- citizens shut out on its far side (the seal and a great danger in sight
-- still refuse it). (v35 fix) Only an entrance the AI shut (GATES.closed).
-- (0.105.153) With ai-feat-gates: spot ("x,y,z") says which entrance is meant;
-- a great danger is judged by its distance and way here (judge), the gate then
-- opened briefly for a citizen at it (pulse); dangers unread refuse; a gate
-- that is gone refuses and maps the entrances again; refused for now, its
-- waiter looks again within ticks.
function open_entrance(id, dry_run, cavern_ok, spot)
    local F = gates_feat()
    local e
    if F then
        local no
        e, no = F.entrance_for(id, spot)
        if not e then return no end
        id = e.id
    end
    for _, x in ipairs(not F and GATES.entrances or {}) do if x.id == id then e = x end end
    if not e then return {ok = false, rejected = true, error = 'no entrance ' .. tostring(id)} end
    if e.kind == 'cavern' and cavern_ok ~= true then
        return {ok = false, rejected = true, error = 'a cavern entrance stays as the cavern rules keep it'}
    end
    -- (0.105.36, D2) the seal and a great danger in sight pass (a siege's titan
    -- held off at another gate): waiting, so the brain looks again soon
    -- instead of backing off for days while the shut-out go thirsty
    if sealed_entrance(e) then
        return {ok = false, rejected = true, waiting = true, error = 'the cavern seal holds this entrance'}
    end
    local nearest, judged = math.huge, nil
    if F then
        local gone = F.missing_piece(e)
        if gone then
            GATES.rescan = true
            return {ok = false, rejected = true, waiting = true, gone = gone, rescan = true,
                    error = ('gate %d of this entrance is gone: the entrances are mapped again'):format(gone)}
        end
        local okj, j = pcall(F.judge, e)
        if not okj or type(j) ~= 'table' then
            j = {ok = false, rejected = true, waiting = true, unknown = true,
                 error = 'the danger at this entrance could not be judged: ' .. tostring(j):sub(1, 100)}
        end
        if not j.ok then
            if not dry_run then pcall(F.wait_for, e, j, cavern_ok) end
            return j
        end
        judged, nearest = j, j.nearest or math.huge
    end
    local okv, vis = false, nil
    if not F then okv, vis = pcall(visible_dangers) end
    for _, d in ipairs(okv and vis or {}) do
        if d.great then return {ok = false, rejected = true, waiting = true, error = 'a great danger is in sight'} end
        local okd, dd = pcall(distance_to, e, d.pos)
        if okd and dd < nearest then nearest = dd end
    end
    if nearest <= IMMINENT then
        return {ok = false, rejected = true, waiting = true, nearest = nearest,
                error = ('an enemy is %d tiles from this entrance'):format(nearest)}
    end
    -- (v35 fix) a gate the AI didn't shut is the player's: never opened by
    -- the AI (no lever of the player's pulled, no door the player locked
    -- unlocked); the brain digs the shut-out a way in instead
    -- (0.105.48, K2) unbooked, yet a piece the AI shut is still shut (one piece
    -- of two found open and let be): that piece is the AI's to open
    if not (GATES.closed and GATES.closed[e.id]) and not own_shut(e) then
        local okp, shared = pcall(players_shared_levers, e)
        local sh = okp and shared and shared[1] or nil
        return {ok = false, rejected = true, not_ai = true,
                shared_lever = sh and sh.lever or nil, works_other = sh and sh.others or nil,
                error = 'its gate was not shut by the AI: the AI does not open the player\'s gate'
                    .. (sh and (' (the player\'s lever %d works %d other thing(s))'):format(sh.lever, sh.others) or '')}
    end
    if dry_run then
        return {ok = true, dry_run = true, entrance = id, nearest = nearest < math.huge and nearest or nil,
                brief = judged and judged.pulse or nil}
    end
    -- (0.106.2) who is shut out at this entrance, read while it is still shut
    local out_ids = {}
    pcall(function()
        for _, r in ipairs((stranded_citizens() or {}).list or {}) do
            if r.entrance and r.entrance.id == e.id then table.insert(out_ids, r.id) end
        end
    end)
    local were = {}          -- (0.106.3) the AI's pieces that shut it now
    pcall(function() for _, p in ipairs(shut_parts(e)) do were[p.id] = true end end)
    local done
    if judged and judged.pulse then
        -- (kept in the save before the gate opens: a load in between shuts it again)
        if not F.begin(e, judged) then
            return {ok = false, rejected = true, waiting = true,
                    error = 'the brief opening could not be kept in the save: not opened'}
        end
        done = F.set_now(_ENV, judged.inner and F.inner_of(e) or e, false)      -- (0.118) the bridge stays up
    else
        done = set_entrance(e, false)
        if F and F.SWITCH.race ~= false then pcall(function() reqscript('ai-gate-race').opened(_ENV, e) end) end      -- (0.111)
    end
    pcall(gates_persist)
    -- (0.106.3) a part that shuts the way still and isn't on its way open: not
    -- done ("ok, opened 0, still_shut" was taken for it), tried again within ticks
    local okp, parts = pcall(shut_parts, e, were)
    if okp and #parts > 0 and not (judged and judged.pulse) then
        local words = {}
        for _, p in ipairs(parts) do table.insert(words, ('%s %d: %s'):format(p.kind, p.id, p.why)) end
        local r = {ok = false, rejected = true, waiting = true, entrance = id, opened = done, still_shut = true, parts = parts,
                   error = ('the way is shut still (%s): tried again within hours'):format(table.concat(words, '; '))}
        if F then pcall(F.wait_for, e, r, cavern_ok) end
        return r
    end
    if F then pcall(function() reqscript('ai-gate-soldier').opened(_ENV, e, out_ids) end) end      -- (0.118, on trial)
    local let = (tonumber(done) or 0) > 0 and call_in(out_ids) or nil
    return {ok = true, entrance = id, opened = done, let_in = let, brief = judged and judged.pulse or nil, still_shut = GATES.closed[e.id] and true or nil,
            nearest = nearest < math.huge and nearest or nil}
end

-- (0.105.35) The gate watcher failing (the player: nothing waits for them):
-- every entrance with a visible danger within IMMINENT of it shut now, as
-- the watcher's own look would. Refused (waiting) when none is that close.
function close_threatened_gates(dry_run)
    if not GATES.scanned or not GATES.entrances then
        return {ok = false, rejected = true, error = 'map the entrances first'}
    end
    local okv, vis = pcall(visible_dangers)
    if not okv then return {ok = false, error = 'the dangers could not be read: ' .. tostring(vis):sub(1, 120)} end
    local ids, done, waits = {}, 0, 0
    GATES.closed = GATES.closed or {}
    -- (0.118) booked as shut, a piece of it open still: its pull was refused (one of ours on the bridge) and nobody
    -- but the failing watcher looked again. Asked again; not one whose pull went off within the watcher's 10 looks
    -- (piece by piece: of two bridges one went up, and the other, refused, was not asked again either)
    local function not_pulled(e)
        local now, late, out, n = now_tick_abs(), {}, {equipment = {}, outer = {}}, 0
        for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
            for _, g in ipairs(list) do
                local t = now and GATES.close_pulled and GATES.close_pulled[g.id]
                if t and now >= t and now - t <= 10 * CHECK_TICKS then late[g.lever_id or g.drive_lever or g.id] = true end
            end
        end
        for _, k in ipairs({'equipment', 'outer'}) do
            for _, g in ipairs(e[k] or {}) do
                local b = not g.well_shaft and df.building.find(g.id)
                if b and piece_shut(g, b) == false and not late[g.lever_id or g.drive_lever or g.id] then n = n + 1; table.insert(out[k], g) end
            end
        end
        return n > 0 and setmetatable(out, {__index = e}) or nil
    end
    for _, e in ipairs(GATES.entrances) do
        -- (0.105.36, X1) not `e.sealed`: the scan sets it on every entrance whose
        -- gates seal it, so no gate was ever shut here (the cavern seal is
        -- sealed_entrance(e), and a seal-held gate is shut already)
        -- (0.105.36) one being opened (a bridge still up, a pull on its way) is
        -- shut again too, as the watcher's look would
        local opening = GATES.opening and GATES.opening[e.id]
        -- (0.105.36 fix) and only with a gate open to shut: one the player
        -- shut already is theirs, never booked as the AI's
        local ask = e
        if GATES.closed[e.id] and not opening then ask = not_pulled(e) end
        if #(e.equipment or {}) > 0 and ask
                and (opening or open_pieces(e) > 0) then
            local nearest = math.huge
            for _, d in ipairs(vis or {}) do
                local okd, dd = pcall(distance_to, e, d.pos)
                if okd and dd < nearest then nearest = dd end
            end
            if nearest <= IMMINENT then
                table.insert(ids, e.id)
                if not dry_run then
                    -- (0.105.36 fix) its queued opening pull taken away (0.118: the word that it opens goes with a close that
                    -- came through, by set_entrance itself: one that broke off left the pull and nobody to look at it)
                    local okc, n = pcall(set_entrance, ask, true, opening)
                    if okc then done = done + (n or 0) end
                    if (not okc or (n or 0) == 0) and open_pieces(e) > 0 then waits = waits + 1 end
                end
            end
        end
    end
    if #ids == 0 then
        return {ok = false, rejected = true, waiting = true,
                error = ('no enemy within %d tiles of an open gate'):format(IMMINENT)}
    end
    if not dry_run then pcall(gates_persist) end
    if done == 0 and waits > 0 then
        return {ok = false, rejected = true, waiting = true, entrances = ids,
                error = 'no gate could be shut yet (one of ours on the bridge, or it moves): tried again next cycle'}
    end
    return {ok = true, entrances = ids, closed = done, dry_run = dry_run or nil}
end

-- (0.105.35) A gate planned at an entrance waits a week with parts free:
-- the building jobs of what is planned there unsuspended (a suspended job
-- is the usual cause). Refused when none is suspended. (v35 fix) Only the
-- pieces the AI planned (gate_planned_records).
-- (0.105.36, D2) ai_plan: the brain's memory says the AI fortified this
-- entrance (memory.gates_fortified): a piece planned there with no record
-- (planned before v35 kept them) is the AI's too; a record of another
-- building on its tile still says it isn't. (0.105.36 fix) Only one whose
-- id is older than the records (gate_planned_since): one the player planned
-- since, unrecorded, is theirs. Records of what is gone or
-- built are forgotten first.
-- (G2) opts: {link_lever = id, cancel_link = bool}: that AI gate lever's link
-- job resumed, or cancelled (the lever is free again); {replan = true}: the
-- AI's pieces planned there cancelled (a dead plan: no job at all, or a wait
-- of weeks), so the gate is planned again. Fort A, 2 Dec: "no suspended job
-- at the 1 piece(s) planned there" every 10 minutes for 600 game days.
function fix_link_job(lever_id, cancel, dry_run)
    local okb, lv = pcall(df.building.find, tonumber(lever_id))
    lv = okb and lv or nil
    if not lv or not tostring(lv.name or ''):lower():find('^ai gate') then
        return {ok = false, rejected = true, error = 'no AI gate lever ' .. tostring(lever_id)}
    end
    local job
    for _, j in ipairs(lv.jobs) do
        if j.job_type == df.job_type.LinkBuildingToTrigger then job = j end
    end
    if not job then
        return {ok = false, rejected = true, error = ('no link job at lever %d (linked or cancelled meanwhile)'):format(lv.id)}
    end
    if cancel then
        if dry_run then return {ok = true, dry_run = true, cancelled_link = 1, lever_id = lv.id} end
        local okr = pcall(dfhack.job.removeJob, job)
        if not okr then return {ok = false, error = ('the game would not cancel the link job at lever %d'):format(lv.id)} end
        GATES.rescan = true
        return {ok = true, cancelled_link = 1, lever_id = lv.id}
    end
    if not job.flags.suspend then
        return {ok = false, rejected = true, error = ('the link job at lever %d is not suspended'):format(lv.id)}
    end
    if not dry_run then job.flags.suspend = false end
    return {ok = true, unsuspended_link = 1, lever_id = lv.id, dry_run = dry_run or nil}
end

-- (0.119) DFHack's suspendmanager holds a building job while a forbidden item, or one on another job, lies on its site
-- ("Blocked by an unmovable item"), and holds it again after every resume: armies, 13 to 27 Malachite 259, the hatch over
-- the old stair resumed four times, open 41 days. What is forbidden there is let go, so its builder clears it (as
-- act_free_slabs has it): never the job's own, one on a job, an artifact. How many.
function clear_site(b, dry_run)
    local own, n = {}, 0
    for _, j in ipairs(b.jobs or {}) do pcall(function() for _, ji in ipairs(j.items) do own[ji.item.id] = true end end) end
    for x = b.x1 or 0, b.x2 or b.x1 or -1 do
        for y = b.y1, b.y2 or b.y1 do
            pcall(function()
                for _, iid in ipairs(dfhack.maps.getTileBlock(x, y, b.z).items) do
                    local o = df.item.find(iid)
                    if o and not own[o.id] and o.pos.x == x and o.pos.y == y and o.pos.z == b.z and o.flags.on_ground
                            and o.flags.forbid and not o.flags.in_job and not o.flags.artifact then
                        if not dry_run then o.flags.forbid = false end
                        n = n + 1
                    end
                end
            end)
        end
    end
    return n
end

function free_gate_jobs(id, dry_run, ai_plan, opts)
    opts = type(opts) == 'table' and opts or {}
    if opts.link_lever ~= nil then return fix_link_job(opts.link_lever, opts.cancel_link == true, dry_run) end
    local e
    for _, x in ipairs(GATES.entrances or {}) do if x.id == id then e = x end end
    if not e then return {ok = false, rejected = true, error = 'no entrance ' .. tostring(id)} end
    if not dry_run then
        pcall(function()
            local _, list = gate_planned_records()
            local kept = prune_gate_planned(list)
            if #kept ~= #list then U.site_put(GATE_PLANNED_KEY, {tiles = kept}) end
        end)
    end
    local okr, recs = pcall(gate_planned_records)
    recs = okr and recs or {}
    -- (0.105.36 fix) ai_plan: only a piece older than the AI's records (planned
    -- before it kept them); a later one with no record is the player's
    local oks, since = pcall(gate_planned_since, not dry_run)
    since = oks and since or nil
    local function unrecorded(b)
        if b.x1 == nil or b.z == nil then return false end
        if not since or not math.tointeger(b.id) or b.id >= since then return false end
        for x = b.x1, b.x2 or b.x1 do
            for y = b.y1, b.y2 or b.y1 do
                if recs[('%d,%d,%d'):format(x, y, b.z)] ~= nil then return false end
            end
        end
        return true
    end
    -- (r1g8) a piece the AI's own builder planned (inside one of its levels'
    -- areas: a floor's wall or door near the entrance) is not the player's,
    -- though it is no gate piece (F: "the player's" said of the AI's own
    -- floor-2 walls, 18:33-18:35 15 Nov)
    local levels
    local function ai_work(b)
        if b.x1 == nil or b.z == nil then return false end
        if levels == nil then
            levels = {}
            pcall(function()
                local B = reqscript('ai-builder')
                for _, p in ipairs(B.load_projects().list or {}) do
                    for _, a in ipairs(B.project_areas(p)) do table.insert(levels, a) end
                end
            end)
        end
        for _, a in ipairs(levels) do
            if a.z == b.z and a.x1 and b.x1 >= a.x1 and b.x1 <= a.x2 and b.y1 >= a.y1 and b.y1 <= a.y2 then
                return true
            end
        end
        return false
    end
    local n, seen, theirs, works = 0, 0, 0, 0
    local jobless, standing, cancelled, theirs_dead = 0, 0, 0, 0     -- (G2)
    local unparted, cleared = 0, 0
    local function parts_wait(b)
        local okp, p = pcall(function() return reqscript('ai-builder').is_planned(b) end)
        return okp and p == true
    end
    for _, bid in ipairs(e.pending_ids or {}) do
        local okb, b = pcall(df.building.find, bid)
        if okb and b then
            seen = seen + 1
            -- (v35 fix) only what the AI planned: the player's suspended job stays theirs
            local mine = ai_planned_building(b) or (ai_plan == true and unrecorded(b))
            local nj, ns = 0, 0
            for _, j in ipairs(b.jobs or {}) do
                nj = nj + 1
                if j.flags and j.flags.suspend then ns = ns + 1 end
            end
            if nj == 0 then jobless = jobless + 1 elseif ns == 0 then standing = standing + 1 end
            if not mine and nj == 0 then theirs_dead = theirs_dead + 1 end
            -- (G2) a dead plan (no job), or the brain's replan after weeks: the
            -- AI's piece taken away (b is gone after it: nothing read from it)
            if mine and (opts.replan == true or (nj == 0 and opts.dead_plans == true)) then
                if dry_run then cancelled = cancelled + 1
                else
                    local okd = pcall(dfhack.buildings.deconstruct, b)
                    if okd then cancelled = cancelled + 1 end
                end
            else
                for _, j in ipairs(b.jobs or {}) do
                    if j.flags and j.flags.suspend then
                        -- (0.118v) one buildingplan still seeks the parts of is held for them: let go, its builder finds
                        -- none and DF takes the gate's plan away
                        if mine and parts_wait(b) then
                            unparted = unparted + 1
                        elseif mine then
                            n, cleared = n + 1, cleared + clear_site(b, dry_run)
                            if not dry_run then j.flags.suspend = false end
                        elseif ai_work(b) then
                            works = works + 1
                        else
                            theirs = theirs + 1
                        end
                    end
                end
            end
        end
    end
    if cancelled > 0 then
        -- (G2) the plan taken away: the entrance reads open at the next scan and the gate is planned again
        if not dry_run then GATES.rescan = true end
        return {ok = true, cancelled = cancelled, unsuspended = n > 0 and n or nil, dry_run = dry_run or nil}
    end
    if n == 0 then
        local words = {}
        if works > 0 then
            table.insert(words, ('%d on the AI\'s own level works there (no gate piece: its builder sees '
                                 .. 'them through)'):format(works))
        end
        if theirs > 0 then
            table.insert(words, ('%d on what the player planned (the AI leaves them)'):format(theirs))
        end
        -- (G2) why none is suspended: no job at all (a dead plan), or a job no builder has taken
        local how = {}
        if jobless > 0 then table.insert(how, ('%d with no building job at all (a dead plan%s)'):format(jobless,
            theirs_dead > 0 and ', the player\'s: theirs to cancel' or '')) end
        if standing > 0 then table.insert(how, ('%d whose job stands unsuspended (no builder has come)'):format(standing)) end
        if unparted > 0 then table.insert(how, ('%d held till its parts are found'):format(unparted)) end
        return {ok = false, rejected = true, players = theirs > 0 or nil, ai_works = works > 0 and works or nil,
                jobless = jobless > 0 and jobless or nil, standing = standing > 0 and standing or nil,
                error = #words > 0 and ('the suspended job(s) there: ' .. table.concat(words, '; '))
                    or ('no suspended job at the %d piece(s) planned there'):format(seen)
                        .. (#how > 0 and (': ' .. table.concat(how, '; ')) or '')}
    end
    return {ok = true, unsuspended = n, cleared = cleared > 0 and cleared or nil, dry_run = dry_run or nil}
end

-- (the file's own functions, as just defined above: a reload of the script takes the new ones)
GATES_ORIG = {arm = arm, open_all = open_all, check = check, summary = summary}

function arm()
    pcall(gates_restore)
    local r = GATES_ORIG.arm()
    pcall(gates_persist)
    return r
end

function open_all()
    pcall(function() reqscript('ai-feat-gates').release() end)      -- (0.106) no pulse shuts one again after this
    pcall(gates_restore)
    local saved = GATES_SAVE.saved
    local r = GATES_ORIG.open_all()
    if saved and not GATES.scanned then
        -- no map of the entrances yet: the saved gates opened by their ids;
        -- the saved state is kept (unarmed) until they are all down
        local ok, opened, waiting = pcall(open_saved_gates, saved)
        if ok then
            r.opened = (r.opened or 0) + opened
            if waiting > 0 then r.waiting = (r.waiting or 0) + waiting end
            saved.armed = false
            if waiting == 0 then GATES_SAVE.saved = {armed = false, gates = {}, stuck_removed = stuck_removed_live()} end
            U.site_put(GATES_SAVE_KEY, GATES_SAVE.saved)
            GATES_SAVE.persisted = GATES_SAVE.saved
        end
        return r
    end
    pcall(gates_persist)
    return r
end

function check()
    GATES_ORIG.check()
    pcall(gates_persist)
end

function summary()
    pcall(brain_seen)           -- (0.105.47, J16) the brain is here: the watcher's heartbeat
    if not ONLOAD_INIT_DONE then ONLOAD_INIT_DONE = (pcall(install_onload_init)) end   -- (0.105.48, K2) once a session
    -- (0.105.48 round 2) halted, the report is a report: nothing restored or
    -- armed from the save, no link taken up, no lever pulled, no watch started
    -- (the watcher's own looks only release while halted)
    local halted = ai_halted()
    if not halted then pcall(gates_restore) end
    -- (0.105.23) a link made while no watch ran (a reload): taken up, and a
    -- hatch it shut opened, at the next report at the latest
    if GATES.scanned then
        if not halted then
            pcall(attach_links)
            if not GATES.armed then pcall(open_lever_hatches) end
            if link_jobs_pending() then pcall(link_watch_start) end
        end
        pcall(gate_splits)        -- (0.105.32) each entrance's gates that read open but DF holds shut
    end
    local F = gates_feat()
    if F and GATES.scanned then pcall(F.note_report, _ENV) end
    local out = GATES_ORIG.summary()
    if not halted then pcall(let_in_start) end                      -- (0.106.3) (its timer dies with the map)
    out.let_in = {n = LETIN.n, why = LETIN.why, error = LETIN.error}
    out.wet_ways = GATES.wet_ways      -- (0.116) ways in that are swum, not walked (ai-wet-ways)
    pcall(function() out.gates_watch = reqscript('ai-feat-gates').section() end)   -- (0.105.153) also when switched off
    -- (0.105.26) citizens outside who can't walk back in (nil without a map of the inside)
    local oks, st = pcall(stranded_citizens)
    if oks and st then
        out.stranded, out.stranded_total = st.list, st.total
        out.interior = st.interior
    elseif not oks then
        out.stranded_error = tostring(st):sub(1, 160)
    end
    pcall(gates_persist)
    -- what came back from the save after a load (the brain says it once)
    out.restored = GATES_SAVE.restored_from_save
    out.onload_check = GATES_SAVE.onload          -- (0.105.48, K2) what the map load's re-check did
    if GATES_SAVE.saved and next(GATES_SAVE.saved.gates or {}) ~= nil then
        -- gates the save says are closed, not yet matched to a scan: the
        -- planner may open them (open_gates) before the scan
        out.saved_closed = #GATES_SAVE.saved.gates
        if GATES_SAVE.saved.armed then out.armed = true end
    end
    return out
end

---------------------------------------------------------------------------
-- (0.105.48, K2) After a load, before any brain reports. Timers die with the
-- map, so a lockdown in force at a save (the keeper stopping with an enemy in
-- reach, a crash, DF quitting) was held by nobody until a brain's first
-- `entrances` report. Now, on SC_MAP_LOADED (this module's state hook within
-- a DF session; the init file `onMapLoad-ai-overseer.init`, which runs
-- `ai-bridge mapload`, after a DF restart): a save holding a lockdown has its
-- entrances mapped and the watcher re-armed from it (gates_restore, whose
-- lift_restored opens at once every entrance with no live danger: no invader
-- or great danger in sight, nothing within WIDE); with a danger the watcher
-- holds it and lifts it itself once the danger is gone (the brain away). No
-- map (the scan failed): with no live danger near the saved gates, they are
-- opened by their ids (open_all). Once a load. Returns what it did.
---------------------------------------------------------------------------
ONLOAD_INIT_NAME = 'onMapLoad-ai-overseer.init'
ONLOAD_INIT_TEXT = '# (DF AI Overseer) after a load, the AI\'s gate lockdown re-checked: opened unless a danger is near\n'
    .. 'ai-bridge mapload\n'

-- Pure: the nearest of the dangers (vis: {pos}) to the saved gates
-- (positions {x, y, z}), as the watcher measures (3 levels), or math.huge.
function nearest_to_spots(vis, spots)
    local best = math.huge
    for _, d in ipairs(vis or {}) do
        for _, p in ipairs(spots or {}) do
            if d.pos and math.abs(d.pos.z - p.z) <= 3 then
                best = math.min(best, math.max(math.abs(d.pos.x - p.x), math.abs(d.pos.y - p.y)))
            end
        end
    end
    return best
end

-- Pure: is a danger live? (vis: visible_dangers(); nearest: to the gates)
function live_danger(vis, nearest)
    for _, d in ipairs(vis or {}) do
        if d.invader or d.great or d.great_below then return true end      -- (0.109.1) no map: which gate is a cavern's isn't known
    end
    return type(nearest) == 'number' and nearest <= WIDE
end

-- (0.105.152) The danger to the saved gates (no map of the entrances): {live
-- (true: they stay as they are), unknown (the dangers or their places could
-- not be read: unsafe, so live too), invaders, great, seen, nearest}. The one
-- judge for a map load's re-check below and for the AI stopping (ai-way-out).
function saved_gates_danger(saved)
    if saved == nil then
        saved = GATES_SAVE.saved
        if saved == nil and not GATES_SAVE.restored then saved = U.site_get(GATES_SAVE_KEY, {}) end
    end
    local out = {live = true, unknown = true, invaders = 0, great = 0, seen = 0}
    local ok = pcall(function()
        local vis, unread = visible_dangers()
        for _, d in ipairs(vis) do
            out.seen = out.seen + 1
            if d.invader then out.invaders = out.invaders + 1 end
            if d.great or d.great_below then out.great = out.great + 1 end
        end
        if (unread or 0) > 0 and gates_feat() then error('a creature that could not be read') end   -- (0.105.153)
        local spots = {}
        for _, g in ipairs(type(saved) == 'table' and saved.gates or {}) do
            local b = df.building.find(g.id)
            if b then table.insert(spots, {x = b.x1, y = b.y1, z = b.z}) end
        end
        for _, d in ipairs(#spots > 0 and vis or {}) do
            if not d.pos then error('a danger with no place') end
        end
        local near = nearest_to_spots(vis, spots)
        out.nearest = near < math.huge and near or nil
        out.live, out.unknown = live_danger(vis, near), nil
    end)
    if not ok then out.live, out.unknown = true, true end
    return out
end

function on_map_loaded()
    if GATES_SAVE.onload_done then return {ok = true, already = true} end
    GATES_SAVE.onload_done = true
    local okf, fort = pcall(function() return dfhack.world.isFortressMode() end)
    if okf and fort == false then return {ok = true, not_fort = true} end
    local saved = U.site_get(GATES_SAVE_KEY, {})
    if type(saved) ~= 'table' or not (saved.armed or next(saved.gates or {}) ~= nil) then
        return {ok = true, nothing = true}
    end
    local out = {ok = true, saved_gates = #(saved.gates or {}), armed_in_save = saved.armed == true or nil}
    pcall(gates_restore)                      -- read back first: the scan then leaves its hatches to it
    if not GATES.scanned then
        local oks, err = pcall(scan)          -- (its summary restores the save: gates_restore)
        if not oks then out.scan_error = tostring(err):sub(1, 160) end
    end
    pcall(gates_restore)
    if GATES.scanned then
        local n = 0
        for _ in pairs(GATES.closed or {}) do n = n + 1 end
        out.mapped, out.armed, out.still_closed = true, GATES.armed and true or nil, n > 0 and n or nil
        out.lifted = GATES.restored_lifted
    else
        -- no map of the entrances: the saved gates by their ids
        local d = saved_gates_danger(saved)
        if d.live then
            out.kept = true                   -- a danger near: the brain decides when it reports
            out.unknown_danger = d.unknown    -- (0.105.152) or the dangers couldn't be read: not taken as none
        else
            local okr, r = pcall(open_all)
            out.opened = okr and type(r) == 'table' and r.opened or 0
        end
    end
    pcall(gates_persist)
    GATES_SAVE.onload = out
    return out
end

-- (0.105.48, K2) The init file DFHack runs on each map load (dfhack-config/
-- init/onMapLoad-*.init), written once if missing. Returns true when it is there.
function install_onload_init()
    local okp, base = pcall(dfhack.getDFPath)
    if not okp or type(base) ~= 'string' then return false end
    local dir = base .. '/dfhack-config/init'
    local path = dir .. '/' .. ONLOAD_INIT_NAME
    local f = io.open(path, 'r')
    if f then f:close() return true end
    pcall(dfhack.filesystem.mkdir_recursive, dir)
    local w = io.open(path, 'w')
    if not w then return false end
    w:write(ONLOAD_INIT_TEXT)
    w:close()
    return true
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-gates-save'] = function(sc)
        if sc == SC_MAP_UNLOADED then GATES_SAVE = {} end
        -- (0.105.48, K2) a few frames on (the map settled; the init file's
        -- `ai-bridge mapload` may have done it already: once a load)
        if sc == SC_MAP_LOADED and dfhack.timeout then
            pcall(dfhack.timeout, 10, 'frames', function() pcall(on_map_loaded) end)
        end
    end
end
