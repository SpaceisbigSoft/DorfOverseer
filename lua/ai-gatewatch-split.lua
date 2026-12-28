-- ai-gatewatch-split: the split watch: an open door or hatch whose two sides must be one walk group; what each report finds of it;
-- (0.118) and a citizen who can't walk in from where they stand: perch, tree_case, fell_tree.
--
-- (0.113) A part of ai-feat-gates, not a script of its own: ai-feat-gates.lua loads it into its own environment, so
-- every name here is reqscript('ai-feat-gates').name and the names defined there are in reach. Split off ai-feat-gates.

if not GATEWATCH_PART_LOCALS then qerror('ai-gatewatch-split is a part of ai-feat-gates; run ai-feat-gates') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-gatewatch-split'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local gates, now, halted, count, log, announce, timer, entrance_holding, wait_look, pulse_look, keep_split, pulse_danger, wgroup, names_of = GATEWATCH_PART_LOCALS.gates, GATEWATCH_PART_LOCALS.now, GATEWATCH_PART_LOCALS.halted, GATEWATCH_PART_LOCALS.count, GATEWATCH_PART_LOCALS.log, GATEWATCH_PART_LOCALS.announce, GATEWATCH_PART_LOCALS.timer, GATEWATCH_PART_LOCALS.entrance_holding, GATEWATCH_PART_LOCALS.wait_look, GATEWATCH_PART_LOCALS.pulse_look, GATEWATCH_PART_LOCALS.keep_split, GATEWATCH_PART_LOCALS.pulse_danger, GATEWATCH_PART_LOCALS.wgroup, GATEWATCH_PART_LOCALS.names_of   -- the locals of ai-feat-gates

---------------------------------------------------------------------------
-- The split watch: an open door or hatch whose two sides must be one walk group
---------------------------------------------------------------------------

local split_look

local function occ_name(x, y, z)
    local ok, n = pcall(function()
        local _, occ = dfhack.maps.getTileFlags(x, y, z)
        return df.tile_building_occ[occ.building]
    end)
    return ok and n or nil
end

local function may_pull(id)
    local c = ST.cure[id]
    if not c or (c.how ~= 'gave_up' and c.how ~= 'stays_shut') then return true end
    local t = now()
    return t ~= nil and (t < c.tick or t - c.tick >= GAVE_UP_REST * ((c.times or 1) > 1 and 7 or 1))
end

-- Worked by the AI's own lever for this entrance?
function ours(g) return g.lever_driven == true and g.drive_lever ~= nil and g.drive_ai == true end

-- Watch this piece, just opened (or found split). o.look: only read and ask DF
-- to redo its map, no lever pulled (a cavern's way, one nobody opened).
function watch(g, b, o)
    if not on() or not SWITCH.split then return false end
    if g.kind ~= 'door' and g.kind ~= 'hatch' then return false end
    local it = ST.split[g.id]
    if it and it.phase == 'shut' then return true end       -- (its own pull on the way back open)
    -- only a lever is worked, and only the AI's: DF's walk groups pass a lock, so
    -- locking a plain door cures nothing (and a save in between would leave it locked)
    if not ours(g) then o = {look = true} end
    return new_watch(g, b, o)
end

function new_watch(g, b, o)
    local x, y, z = g.x or g.x1 or b.x1, g.y or g.y1 or b.y1, g.z or b.z
    ST.split[g.id] = {id = g.id, kind = g.kind, x = x, y = y, z = z, lever = g.lever_driven and g.drive_lever or nil,
                      driven = g.lever_driven == true, start = now() or 0, phase = 'open', looks = 0, splits = 0, joined = 0, unread = 0,
                      cycles = 0, repulls = 0, look_only = (o and o.look) or not may_pull(g.id) or nil}
    timer('split', SPLIT_LOOK, function() split_look() end)
    return true
end

local function split_done(it, how, text)
    ST.split[it.id] = nil
    local t = now() or 0
    local old = ST.cure[it.id]
    if how == 'joined' then
        ST.cure[it.id] = nil
        if it.cycles > 0 or it.splits > 0 or it.repulls > 0 then
            count('cured')
            log('split_cured', ('the %s at %d,%d,%d: its two sides are one walk group again %d ticks after it opened (%d time(s) '
                .. 'shut and open again, %d pull(s) because it read shut)'):format(it.kind, it.x, it.y, it.z, t - it.start,
                it.cycles, it.repulls), {id = it.id, cycles = it.cycles, ticks = t - it.start, occ = it.occ})
        else
            count('joined')
        end
        return
    end
    count(how)
    -- only looked at, nothing pulled: the earlier verdict stands
    if it.look_only and old then return end
    ST.cure[it.id] = {how = how, tick = t, cycles = it.cycles, repulls = it.repulls, x = it.x, y = it.y, z = it.z,
                      look_only = it.look_only, occ = it.occ, times = (old and old.how == how and (old.times or 1) or 0) + 1}
    log('split_' .. how, ('the %s at %d,%d,%d %s'):format(it.kind, it.x, it.y, it.z, text), {id = it.id, cycles = it.cycles, occ = it.occ})
    announce(('the %s at x%d y%d %s'):format(it.kind, it.x, it.y, text), false)
end

local function pull_it(G, it) return it.lever ~= nil and G.pull_instant(it.lever) or false end

local function split_one(G, it)
    local okb, b = pcall(df.building.find, it.id)
    if not okb or not b then
        ST.split[it.id] = nil
        G.GATES.rescan = true
        return
    end
    local e, g = entrance_holding(G, it.id)
    if not e then
        -- no entrance holds it now (a rescan dropped it): never left shut by our own pull
        if it.phase == 'shut' and G.door_shut(b) then pull_it(G, it) end
        ST.split[it.id] = nil
        return
    end
    if (not on() or not SWITCH.split) and it.phase ~= 'shut' then ST.split[it.id] = nil return end
    if G.GATES.closed and G.GATES.closed[e.id] and not (G.GATES.opening and G.GATES.opening[e.id]) then
        ST.split[it.id] = nil                 -- shut on purpose meanwhile: theirs (its booking opens it again)
        return
    end
    local sealed = G.seal_has(G.seal_holds(), g)
    if sealed and it.phase ~= 'shut' then ST.split[it.id] = nil return end
    if halted(G) and it.phase ~= 'shut' then return end
    -- (the dangers are read only when something would be pulled)
    local function is_hot()
        local vis = read_dangers()
        for _, d in ipairs(vis or {}) do
            if math.max(math.abs(d.pos.x - it.x), math.abs(d.pos.y - it.y), math.abs(d.pos.z - it.z)) <= HOT_NEAR then return true end
        end
        return vis == nil
    end
    local shut
    if it.driven then shut = G.door_shut(b)
    else local ok, f = pcall(function() return b.door_flags.forbidden end); if ok then shut = f == true end end
    it.looks = it.looks + 1
    if it.phase == 'shut' then
        -- (halted too: opening what it shut itself is a release, as the watcher's own looks do)
        -- (during a pulse the danger is the pulse's to judge: it shuts and books the gate at its next look)
        if ST.pulse and entrance_holding(G, ST.pulse.piece) == e and pulse_danger(G, e, ST.pulse.lead, ST.pulse.inner) then return end
        if sealed or is_hot() then
            -- an enemy came while it was shut: left shut, and booked as the AI's so that it is opened again
            G.GATES.closed = G.GATES.closed or {}
            G.GATES.mine = type(G.GATES.mine) == 'table' and G.GATES.mine or {}
            G.GATES.closed[e.id], G.GATES.mine[it.id] = true, true
            ST.split[it.id] = nil
            log('split_held', ('the %s at %d,%d,%d stays shut: an enemy came near while it was being freed')
                :format(it.kind, it.x, it.y, it.z), {id = it.id})
            pcall(G.gates_persist)
            return
        end
        if shut ~= false then pull_it(G, it) end
        it.phase, it.splits, it.joined = 'open', 0, 0
        return
    end
    if shut == nil then
        it.unread = it.unread + 1
    elseif shut then
        -- meant open, reads shut (C, 14 and 17 Moonstone: a day after the double pull)
        if not it.driven then ST.split[it.id] = nil return end    -- locked by another rule: theirs
        if it.look_only then return split_done(it, 'stays_shut', 'reads shut') end
        if is_hot() then it.rest = (now() or 0) + HOT_REST return end
        if it.repulls >= SPLIT_REPULLS or not it.lever then
            return split_done(it, 'stays_shut', ('reads shut again after %d pull(s) of its lever: the way is NOT open'):format(it.repulls))
        end
        it.repulls = it.repulls + 1
        pull_it(G, it)
        return
    else
        local split = G.piece_sides(it.kind, it.x, it.y, it.z) and G.sides_split(it.kind, it.x, it.y, it.z)
        if split == nil then
            it.unread = it.unread + 1
        elseif split == false then
            it.joined = it.joined + 1
            if it.joined >= 2 then return split_done(it, 'joined') end
        else
            it.joined, it.splits = 0, it.splits + 1
            if it.splits == 2 then
                -- what DFHack does for a finished building (Buildings.cpp markBuildingTiles):
                -- the tile's occupancy set from the building's state, then the walk map redone
                it.occ = tostring(occ_name(it.x, it.y, it.z)) .. '->'
                pcall(function() b:updateOccupancy(it.x, it.y) end)
                it.occ = it.occ .. tostring(occ_name(it.x, it.y, it.z))
            elseif it.splits >= 4 and is_hot() then
                it.rest = (now() or 0) + HOT_REST
            elseif it.splits >= 4 then
                if it.look_only then
                    return split_done(it, 'left_split', 'reads open but its two sides are still two walk groups: nobody can pass it')
                elseif it.cycles >= SPLIT_CYCLES then
                    return split_done(it, 'gave_up', ('reads open but its two sides are still two walk groups after %d time(s) shut '
                        .. 'and open again: nobody can pass it; it has to be taken down'):format(it.cycles))
                end
                if not keep_split(it.id) then it.rest = (now() or 0) + HOT_REST return end    -- not kept in the save: not shut
                it.cycles = it.cycles + 1
                if pull_it(G, it) then it.phase = 'shut' end
                return
            end
            pcall(G.repath)
        end
    end
    if it.unread >= SPLIT_UNREAD then
        split_done(it, 'unread', 'was opened, and whether its two sides join cannot be read')
    end
end

split_look = function()
    local G = gates()
    if not G then timer('split', SPLIT_LOOK, function() split_look() end) return end
    local ids = {}
    for id in pairs(ST.split) do table.insert(ids, id) end
    table.sort(ids)
    for _, id in ipairs(ids) do
        local ok, err = true, nil
        local t, rest = now(), ST.split[id].rest
        if not (rest and t and t < rest and rest - t <= HOT_REST) then ok, err = pcall(split_one, G, ST.split[id]) end
        if not ok and ST.split[id] then
            ST.split[id].unread = ST.split[id].unread + 1
            ST.error = tostring(err):sub(1, 160)
            if ST.split[id].unread >= SPLIT_UNREAD then split_done(ST.split[id], 'unread', 'could not be looked after: ' .. ST.error) end
        end
    end
    keep_split()
    if next(ST.split) ~= nil then timer('split', SPLIT_LOOK, function() split_look() end) end
end

-- At each report: a split the report found and nobody watches is watched (a
-- cavern's way, or with the watcher armed: only read), what became of it on its row.
function note_report(G)
    pcall(resume)
    pcall(function() reqscript('ai-past-beast').start() end)      -- (0.109; it stops by itself with no squad called in)
    pcall(function() G.fell_watch() end)
    -- a look that was lost (the game gave no timer): taken up again
    if ST.pulse then timer('pulse', PULSE_LOOK, function() pulse_look() end) end
    if next(ST.split) ~= nil then timer('split', SPLIT_LOOK, function() split_look() end) end
    if next(ST.wait) ~= nil then timer('wait', WAIT_LOOK, function() wait_look() end) end
    for id, c in pairs(ST.cure) do
        local okb, b = pcall(df.building.find, id)
        if okb and not b then ST.cure[id] = nil end
    end
    for _, e in ipairs(G.GATES.entrances or {}) do
        for _, p in ipairs(e.split or {}) do
            local _, g = entrance_holding(G, p.id)
            if g and not ST.split[p.id] and not halted(G) and not (G.GATES.closed and G.GATES.closed[e.id]) then
                local okb, b = pcall(df.building.find, p.id)
                if okb and b then watch(g, b, {look = e.kind == 'cavern' or G.GATES.armed == true}) end
            end
            local c = ST.cure[p.id]
            p.cure = c and {how = c.how, cycles = c.cycles, times = c.times, tick = c.tick} or nil
            p.watched = ST.split[p.id] and true or nil
        end
    end
end

---------------------------------------------------------------------------
-- A citizen who can't walk in from where they stand
---------------------------------------------------------------------------

LEDGE_TILES = 60

local function tile_of(G, x, y, z)
    local ok, t = pcall(G.tile, x, y, z)
    return ok and t or nil
end

-- Why no way leads in from here: {kind = 'tree'|'water'|'air'|'ledge', tile,
-- up (levels above the ground under it, for a tree)}, or nil (ground like any other).
function perch(G, pos, group)      -- (0.109.1) beside: the crown's tile they hold on to, from the air next to it
    local t = tile_of(G, pos.x, pos.y, pos.z)
    if not t then return nil end
    local mat, shape = t.material, t.shape
    local what = tostring(shape) .. ' ' .. tostring(mat)
    if mat == 'TREE' or shape == 'BRANCH' or shape == 'TRUNK_BRANCH' or shape == 'TWIG' then
        local up = 0
        for dz = 1, 15 do
            local d = tile_of(G, pos.x, pos.y, pos.z - dz)
            if not d then break end
            up = dz
            if d.material ~= 'TREE' and d.shape ~= 'EMPTY' and d.shape ~= 'NONE' then break end
        end
        return {kind = 'tree', tile = what, up = up}
    end
    if group == 0 and (shape == 'EMPTY' or shape == 'RAMP_TOP') then
        for dx = -1, 1 do
            for dy = -1, 1 do
                local n = tile_of(G, pos.x + dx, pos.y + dy, pos.z)
                if n and n.material == 'TREE' then
                    local up = 1
                    for dz = 1, 15 do
                        up = dz
                        local d = tile_of(G, pos.x, pos.y, pos.z - dz)
                        if not d or (d.material ~= 'TREE' and d.shape ~= 'EMPTY' and d.shape ~= 'RAMP_TOP' and d.shape ~= 'NONE') then break end
                    end
                    return {kind = 'tree', tile = what, up = up, beside = {x = pos.x + dx, y = pos.y + dy, z = pos.z}}
                end
            end
        end
    end
    if (t.depth or 0) >= 4 then return {kind = 'water', tile = what} end
    if group == 0 then return {kind = 'air', tile = what} end
    -- a small patch of its own walk group: a ledge, a roof, a pit
    local seen, queue, n = {}, {{pos.x, pos.y, pos.z}}, 0
    seen[G.key(pos.x, pos.y, pos.z)] = true
    local head = 1
    while queue[head] do
        local x, y, z = table.unpack(queue[head])
        head, n = head + 1, n + 1
        if n > LEDGE_TILES then return nil end
        for dz = -1, 1 do
            for dx = -1, 1 do
                for dy = -1, 1 do
                    local k = G.key(x + dx, y + dy, z + dz)
                    if not seen[k] and wgroup({x = x + dx, y = y + dy, z = z + dz}) == group then
                        seen[k] = true
                        table.insert(queue, {x + dx, y + dy, z + dz})
                    end
                end
            end
        end
    end
    return {kind = 'ledge', tile = what, tiles = n}
end

-- (0.114) Is he up a tree and cut off there now, by the game's own look, with no enemy near? {G, id, u, p (perch),
-- stuck}, or nil and the refusal. Felling and the stair (ai-tree-stair) both ask it.
function tree_case(a, what)
    local G = gates()
    local id = math.tointeger(tonumber(a.unit_id))
    local function no(r) r.ok, r.rejected = false, true return nil, r end
    if not id then return no{error = what .. ' needs unit_id'} end
    if not G then return no{error = 'no gates module'} end
    local oku, u = pcall(df.unit.find, id)
    local okc, citizen = pcall(function() return dfhack.units.isCitizen(u) end)
    if not oku or not u or not okc or not citizen then return no{error = 'no such citizen'} end
    local p = perch(G, u.pos, wgroup(u.pos))
    if not p or p.kind ~= 'tree' then
        return no{not_in_tree = true, error = 'they are not up a tree now'}
    end
    -- still cut off now, by the game's own look (on a branch with a way down they walk)
    local oks, st = pcall(G.stranded_citizens)
    local cut_off, stuck = false, 0
    for _, r in ipairs(oks and type(st) == 'table' and st.list or {}) do
        if r.id == id and r.cause == 'no_path' and r.perch and r.perch.kind == 'tree' then cut_off, stuck = true, tonumber(r.out_ticks) or 0 end
    end
    if not cut_off then
        return no{waiting = true, error = 'that they are cut off up there could not be confirmed'}
    end
    local vis, why = read_dangers()
    if not vis then return no{waiting = true, error = why .. ': nothing is done at the tree now'} end
    local dd = G.fell_danger(vis, u.pos, stuck)
    if dd then return no{waiting = true, error = ('an enemy is %d tiles from the tree'):format(dd)} end
    return {G = G, id = id, u = u, p = p, stuck = stuck}
end

-- The tree under a citizen marked for felling (a woodcutter outside must do
-- it, and the dwarf in it falls with it: only for one out for days, no enemy near).
function fell_tree(a)
    local c, refused = tree_case(a, 'gates_fell_tree')
    if not c then return refused end
    local G, id, u, p, stuck = c.G, c.id, c.u, c.p, c.stuck
    local hold = p.beside or u.pos
    local okp, plant = pcall(dfhack.maps.getPlantAtTile, hold.x, hold.y, hold.z)
    if not okp or not plant then return {ok = false, rejected = true, error = 'the tree could not be found'} end
    local at = {x = plant.pos.x, y = plant.pos.y, z = plant.pos.z}
    local okm, marked = pcall(dfhack.designations.isPlantMarked, plant)
    if okm and marked then
        -- (0.118) marked by another hand (autochop's), far out: in the book all the same, or the leash let no cutter go there
        -- (B, 258: 52 and 44 days up two trees past its 30 tiles)
        if a.dry_run ~= true then
            local known = false
            for _, r in ipairs(G.fell_spots()) do if r.x == at.x and r.y == at.y and r.z == at.z then known = true end end
            if not known then G.fell_book({x = at.x, y = at.y, z = at.z, unit = id, tick = now(), stuck = stuck, other = true}) end
            pcall(G.fell_watch)
        end
        return {ok = true, already = true, tree = at, up = p.up}
    end
    local okk, can = pcall(dfhack.designations.canMarkPlant, plant)
    if okk and can == false then return {ok = false, rejected = true, tree = at, error = 'that tree cannot be marked for felling'} end
    if a.dry_run == true then return {ok = true, dry_run = true, tree = at, up = p.up} end
    if not G.fell_book({x = at.x, y = at.y, z = at.z, unit = id, tick = now(), stuck = stuck}) then
        return {ok = false, rejected = true, waiting = true, error = 'the mark could not be kept in the save: not made'}
    end
    local okf, done = pcall(dfhack.designations.markPlant, plant)
    pcall(G.fell_watch)
    if not okf or done == false then return {ok = false, error = 'the game would not mark the tree', tree = at} end
    count('trees')
    log('tree', ('the tree at %d,%d,%d is marked for felling: %s is up in it'):format(at.x, at.y, at.z, names_of({id})), {unit_id = id})
    return {ok = true, tree = at, up = p.up}
end
