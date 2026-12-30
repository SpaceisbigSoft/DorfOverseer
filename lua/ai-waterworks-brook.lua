-- ai-waterworks-brook (0.111, 8.1 and 8.2): the water of the farm room and the moat, tried before it is dug and
-- watched while it can run.
--
-- A part of ai-waterworks (see ai-waterworks-steps): every name here is reqscript('ai-waterworks').name.
--
--   works_trial(p)   the plan's water let run through ai-watersim: with the gate shut nothing passes it; with the
--                    gate stuck open for good nothing leaves the planned tiles, and water does get there. The dry
--                    run (path_check) only knows where water MAY go, not how high it is pushed.
--   works_beat(S)    the watcher of every work with one gate (moat, irrigation, pump, magma: the one pit and the hall): shuts the
--                    gate by its lever, with no dwarf and no brain, when water gets out or somebody stands in it;
--                    shuts the farm room's gate as soon as its floor is wet; and pulls again until a gate that must be
--                    shut IS shut (a pull can fail, an item on the gate's tile keeps it open).
--
-- What DF does (the wiki's Pressure, Floodgate and Irrigation pages, 25 Dec 2026):
--   * pushed water rises as high as the full tile it falls on, a level under the top of what pushes, and never
--     through a diagonal;
--   * a floodgate obeys its lever after a delay; until then `closed` tells the old state (gate_moving);
--   * an item on its tile keeps a floodgate open; once it is gone the gate shuts by itself;
--   * a film of 1/7 dries, tile by tile, each in its own time (27 Dec: about 14 days on the average, the last of 18 after
--     more than 30: dry_look plants what is dry meanwhile); deeper water does not: a farm room filled to the brim would never be a field. A pond even
--     one level higher than the room fills it so, at once; level water runs in slowly enough for its gate.
-- The brain's switches: works_watch_on, works_trial_on, works_step_on (planner_config_works).

if not WATERWORKS_PART_LOCALS then qerror('ai-waterworks-brook is a part of ai-waterworks; run ai-waterworks') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-waterworks-brook'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local OPEN, key, N4, leak, depth_at = WATERWORKS_PART_LOCALS.OPEN, WATERWORKS_PART_LOCALS.key, WATERWORKS_PART_LOCALS.N4, WATERWORKS_PART_LOCALS.leak, WATERWORKS_PART_LOCALS.depth_at

BROOK = {trial = true, step = false}      -- this call's settings (step: opts.trial, opts.pressure_step)
TRIAL_STEPS = 500
TRIAL_TRIES = 8         -- trials a call while a site is looked for (the chosen plan is always tried)
HEAD_TILES = 20000      -- tiles of a body of water walked to find its highest level (0.117: 1,500 before a bigger one was refused:
                        -- fort B's cavern lake has 4,446, and every farm room by such a lake was given up for good)
MOAT_SPLASH = 4         -- wet tiles of ground beside the moat that are no flood
JAM_TICKS = 300         -- a gate to be shut before its plug is dug and still open so long: what lies on its tile is moved off
DOSE = 8                -- sevenths in the farm room at which its gate is shut (it takes its time: more comes in)
DOSES_MAX = 3           -- the farm room watered so often at most
DEEP_DAYS = 7           -- (0.119) a farm room all of it 2/7 or deeper, its gate shut and no more in it, so long: it never dries
SLOW_TICKS = 200        -- (0.119) a gate that takes longer to shut (about 100 are usual): what holds it is read and said
WATCH_TICKS = {open = 10, run = 50, idle = 100}
WATCHED = {moat = true, irrigation = true, pump = true, magma = true}

local trials_left = TRIAL_TRIES
local head_of                 -- (0.117) the last body walked: the sites of one search lie by the same water
function brook_reset() trials_left, head_of = TRIAL_TRIES, nil end

---------------------------------------------------------------------------
-- The trial
---------------------------------------------------------------------------

-- the highest level of the water that hangs together with this tile (never by a diagonal: pressure passes none), and
-- (0.117) whether all of it was looked at: a body too big for that may stand higher where nobody looked
function water_top(src)
    local h = head_of
    if h and h.tick == now() and h.cap == HEAD_TILES and h.seen[key(src.x, src.y, src.z)] then return h.top, h.whole end
    local seen, todo, top, n = {[key(src.x, src.y, src.z)] = true}, {src}, src.z, 0
    while #todo > 0 and n < HEAD_TILES do
        local c = table.remove(todo)
        n, top = n + 1, math.max(top, c.z)
        -- (up is looked at last, so taken first)
        for _, d in ipairs({{0, 0, -1}, {1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}}) do
            local x, y, z = c.x + d[1], c.y + d[2], c.z + d[3]
            local k = key(x, y, z)
            if not seen[k] then
                local t = T(x, y, z)
                if t and t.liquid and not t.magma then seen[k] = true; table.insert(todo, {x = x, y = y, z = z}) end
            end
        end
    end
    head_of = {tick = now(), cap = HEAD_TILES, whole = #todo == 0, seen = seen, top = top}
    return top, #todo == 0
end

local FALLS = {EMPTY = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP_TOP = true}
local function trial_run(p, src, top, shut)
    local W = water_sim()
    local kind, mine = {}, {}
    for _, c in ipairs(p.tiles) do kind[key(c.x, c.y, c.z)] = W.FLOOR; mine[key(c.x, c.y, c.z)] = true end
    for _, l in ipairs({p.dig, {p.plug}}) do
        for _, c in ipairs(l) do
            local k = key(c.x, c.y, c.z)
            -- (a moat's own channel may hold water; a stair's top on the fort's floor may not)
            if c.text == 'h' then kind[k] = W.FALL; mine[k] = true
            elseif c.text == 'j' or c.text == 'i' then kind[k] = W.FALL
            else kind[k] = kind[k] or W.FLOOR end
        end
    end
    local sk, gk = key(src.x, src.y, src.z), key(p.gate.x, p.gate.y, p.gate.z)
    if shut then kind[gk] = W.SOLID end
    local s = W.new{sources = {{x = src.x, y = src.y, z = src.z, top = top}}, seed = 11, tile = function(x, y, z)
        local k = key(x, y, z)
        if k == sk then return W.FLOOR end
        if kind[k] then return kind[k] end
        local t = T(x, y, z)
        -- (what is wet already is left out: the source stands for all of it)
        if not t or t.liquid or not OPEN[t.shape] then return W.SOLID end
        return FALLS[t.shape] and W.FALL or W.FLOOR
    end}
    local out
    local function spilt()
        local n, first = 0, nil
        for _, k in ipairs(s.list) do
            if s.d[k] > 0 then
                local x, y, z = W.at(k)
                local kk = key(x, y, z)
                if not mine[kk] and kk ~= sk then
                    n, first = n + 1, first or {x = x, y = y, z = z}
                end
            end
        end
        return n > (p.kind == 'moat' and MOAT_SPLASH or 0) and first or nil
    end
    s:run(TRIAL_STEPS, function(q) if q.steps % 8 == 0 then out = spilt() end return out ~= nil end)
    return s, out or spilt()
end

-- nil and what was found, or why the water is not to be let in; `pressed`: the source stands too high for this plan
function works_trial(p)
    if p.kind ~= 'moat' and p.kind ~= 'irrigation' then return nil end
    local src = p.kind == 'moat' and p.river or p.src
    if not src then return nil end
    local top, stands
    if p.kind == 'moat' then top = math.max(p.pressure_top or src.z, src.z)
    else
        local whole
        stands, whole = water_top(src)
        if not whole then return ('the trial: its water is too big to look at whole (over %d tiles): how high it stands is not known'):format(HEAD_TILES), false end
        top = math.max(src.z, stands - 1)
    end
    local function at(c) return (' at x%d y%d, elevation %d'):format(c.x, c.y, ez(c.z)) end
    local s, bad = trial_run(p, src, top, true)
    if bad then return 'the trial: with its gate shut the water would still come out' .. at(bad), top > src.z end
    local up = {}
    for _, c in ipairs(p.upstream or {}) do up[key(c.x, c.y, c.z)] = true end
    up[key(p.plug.x, p.plug.y, p.gate.z)] = true
    for _, c in ipairs(p.wet) do
        local k = key(c.x, c.y, c.z)
        if not up[k] and s:depth(c.x, c.y, c.z) > 0 then
            return 'the trial: the water would get past the shut gate' .. at(c), top > src.z
        end
    end
    s, bad = trial_run(p, src, top, false)
    if bad then
        return ('the trial: with the gate stuck open the water would come out%s%s'):format(at(bad),
            top > src.z and (' (its source stands %d level(s) higher and pushes it)'):format(top - src.z + 1) or ''), top > src.z
    end
    local want = p.kind == 'moat' and s:depth(p.test.x, p.test.y, p.test.z) or 0
    if p.room then
        for x = p.room.x1, p.room.x2 do for y = p.room.y1, p.room.y2 do want = math.max(want, s:depth(x, y, p.room.z)) end end
    end
    if want < (p.kind == 'moat' and p.test.want or 1) then return 'the trial: too little water would get there', false end
    -- water over the source tile pushes: the room would be full to the brim in moments, and full water never dries
    if stands and stands > src.z and not p.corner then
        return ('the trial: the water stands %d level(s) higher than the farm room and would fill it to the brim: it would never dry')
            :format(stands - src.z), true
    end
    p.trial = {steps = s.steps, top = top, depth = want}
    return nil, false
end

-- while a site is looked for: nil (it passes, is not tried, or this call's trials are used up), or why
function works_try(p)
    if not BROOK.trial or trials_left <= 0 then return nil end
    trials_left = trials_left - 1
    local ok, why, pressed = pcall(works_trial, p)
    if not ok then return nil end            -- (tried again on the chosen plan: works_trial_bad)
    return why, pressed
end

-- the chosen plan, and again over what was really dug: why not, or nil. A trial that breaks lets no water in.
function works_trial_bad(p)
    if not BROOK.trial or (p.kind ~= 'moat' and p.kind ~= 'irrigation') then return nil end
    if not pcall(water_sim) then return nil end          -- (no simulator beside it: the dry run alone, as before)
    local ok, why = pcall(works_trial, p)
    if not ok then return 'the trial of its water broke: ' .. tostring(why):sub(1, 120) end
    return why
end

-- (0.120, package 7) the one check of all water works, on the real tiles: why not, or nil (magma: not asked)
function works_flood(p, dry)
    if p.kind == 'magma' or p.kind == 'power' then return nil end
    local ok, S = pcall(reqscript, 'ai-water-safe-works')
    if not ok or type(S) ~= 'table' or not S.ask then return nil end
    local ran, why = pcall(S.ask, p.kind, p, {dry_run = dry})
    return not ran and 'the water check broke: ' .. tostring(why):sub(1, 120) or why and 'no water is let in: ' .. why or nil
end

---------------------------------------------------------------------------
-- The gate
---------------------------------------------------------------------------

-- 'open', 'closed', 'opening', 'closing', or nil (none, or not built)
function gate_state(g)
    if not g or not g.built then return nil end
    return gate_moving(g.id) or (g.closed and 'closed' or 'open')
end

-- The gate told to shut, by its lever, at once. A gate already on its way shut is left alone (another pull would
-- open it again), one on its way open is turned back. true: it was open or opening
function gate_shut(lever_id, g)
    if not lever_id then return false end
    cancel_pulls(lever_id)
    local m = gate_state(g)
    if m == 'open' or m == 'opening' then pull(lever_id, true) return true end
    return false
end

-- what lies on the gate's tile, moved to the work's next tile on the fort's side: how many
function gate_clear(p)
    local n = 0
    pcall(function()
        local up = {[key(p.plug.x, p.plug.y, p.gate.z)] = true}
        for _, c in ipairs(p.upstream or {}) do up[key(c.x, c.y, c.z)] = true end
        local mine, to = {}, nil
        for _, c in ipairs(p.wet) do mine[key(c.x, c.y, c.z)] = true end
        for _, d in ipairs(N4) do
            local k = key(p.gate.x + d[1], p.gate.y + d[2], p.gate.z)
            if mine[k] and not up[k] then to = xyz2pos(p.gate.x + d[1], p.gate.y + d[2], p.gate.z) end
        end
        if not to then return end
        local ids = {}
        for _, id in ipairs(dfhack.maps.getTileBlock(p.gate.x, p.gate.y, p.gate.z).items) do table.insert(ids, id) end
        for _, id in ipairs(ids) do
            local it = df.item.find(id)
            if it and it.flags.on_ground and it.pos.x == p.gate.x and it.pos.y == p.gate.y and it.pos.z == p.gate.z
                    and dfhack.items.moveToGround(it, to) then n = n + 1 end
        end
    end)
    return n
end

-- the work's pieces that do not stand on the map, not even as a site: {{x, y, z, text}}
function works_missing(p)
    local out = {}
    if not building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate') then table.insert(out, {x = p.gate.x, y = p.gate.y, z = p.gate.z, text = 'x'}) end
    if not building(p.lever.x, p.lever.y, p.lever.z, 'Trap') then table.insert(out, {x = p.lever.x, y = p.lever.y, z = p.lever.z, text = 'Tl'}) end
    for _, b in ipairs(p.builds or {}) do
        -- (0.112) a pump over an open floor: only once the one that bears it stands
        local under = b.after and p.builds[b.after]
        local u = under and building(under.x, under.y, under.z, under.kind)
        if not building(b.x, b.y, b.z, b.kind) and (not under or u and u.built) then table.insert(out, b) end
    end
    return out
end

---------------------------------------------------------------------------
-- The watcher
---------------------------------------------------------------------------

-- water where it must not be: {x, y, z}, or nil. Before, a stair's top was never looked at: water climbing it
-- into the fort was no leak
function works_leak(p, wk)
    local lk = leak(p)
    if not lk and p.style == 'hall' then return forge_leak(p, wk) end
    if lk or (p.kind ~= 'irrigation' and p.kind ~= 'moat') then return lk end
    local mine = {}
    for _, l in ipairs({p.tiles, p.kind == 'moat' and p.dig or {}}) do for _, c in ipairs(l) do mine[key(c.x, c.y, c.z)] = true end end
    if p.kind == 'moat' then mine[key(p.plug.x, p.plug.y, p.plug.z)] = true end
    local seen, n, first = {}, 0, nil
    for _, c in ipairs(p.dig) do
        if p.kind == 'moat' or not mine[key(c.x, c.y, c.z)] then
            for dx = -1, 1 do for dy = -1, 1 do
                local x, y = c.x + dx, c.y + dy
                local k = key(x, y, c.z)
                if not seen[k] and not mine[k] and math.max(math.abs(x - p.plug.x), math.abs(y - p.plug.y)) > 1 then
                    seen[k] = true
                    local t = T(x, y, c.z)
                    if t and t.liquid then n, first = n + 1, first or {x = x, y = y, z = c.z} end
                end
            end end
        end
    end
    return n > (p.kind == 'moat' and MOAT_SPLASH or 0) and first or nil
end

local function in_it(p)
    local at = {}
    for _, c in ipairs(p.wet) do at[key(c.x, c.y, c.z)] = true end
    for _, c in ipairs(citizens() or {}) do
        if at[key(c.x, c.y, c.z)] and depth_at(c) >= (p.kind == 'magma' and 1 or 4) then return c end
    end
end

local function room_water(p)
    local units, wet = 0, 0
    for x = p.room.x1, p.room.x2 do for y = p.room.y1, p.room.y2 do
        local d = depth_at({x = x, y = y, z = p.room.z})
        units, wet = units + d, wet + (d > 0 and 1 or 0)
    end end
    return units, wet
end

-- (0.118e) the farm room while it dries: its wet tiles; the dry mud with no farm plot yet (`bare`); the tiles under a
-- plot, and under one that stands. `ready`: as much dry mud lies bare as is still wet: planted now, so the rest comes in
-- a few patches. Never while the room is to be watered once more. `late`: no tile dried in IRR_DRY_DAYS. `over`: planted,
-- and nothing more to wait for: every tile has its plot (so each was dry once: the gate is tight), or half of them have
-- and the last film lies on (0.118q: 1/7, no more: deeper is water coming in)
function dry_look(p, wk, st)
    local r, d = p.room, {bare = {}, planted = 0, built = 0, tiles = 0}
    local watered, left, deep, low = 0, 0, 0, 7
    d.units, d.wet = room_water(p)
    for x = r.x1, r.x2 do for y = r.y1, r.y2 do
        local depth = depth_at({x = x, y = y, z = r.z})
        deep, low = math.max(deep, depth), math.min(low, depth)
        if not (x == r.x1 and y == r.y1) then            -- (the stair: no plot there, but its water counts)
            d.tiles = d.tiles + 1
            local wet, muddy = depth > 0, mud(x, y, r.z)
            if wet or muddy then watered = watered + 1 end
            local b = building(x, y, r.z, 'FarmPlot')
            if b then d.planted, d.built = d.planted + 1, d.built + (b.built and 1 or 0)
            elseif wet then left = left + 1
            elseif muddy then table.insert(d.bare, {x = x, y = y, z = r.z, text = 'p'}) end
        end
    end end
    local again = wk.doses and wk.doses < DOSES_MAX and watered * 2 < d.tiles and not (st and st.watch_off) and not wk.planted
    d.late = now() - math.max(wk.dry_low_at or 0, wk.since or now()) > IRR_DRY_DAYS * DAY
    d.ready = #d.bare > 0 and (#d.bare >= left or d.late and wk.planted ~= nil) and not again
    d.over = wk.planted and #d.bare == 0 and (left == 0 or d.late and d.planted * 2 >= d.tiles) and deep <= 1 or false
    -- (0.118p) all dry, or no more than a film on a room planted by half or that has no wet tile to plant
    d.fit = d.wet == 0 or deep <= 1 and (left == 0 or d.planted * 2 >= d.tiles)
    -- (0.119) only a film of 1/7 dries: no tile of it can, and no more came in since the gate was seen shut
    local seen = wk.shut_seen
    d.drowned = low >= 2 and wk.stage == 'drying' and seen and seen.units and seen.tick >= (wk.since or 0) and d.units <= seen.units
        and now() - seen.tick >= DEEP_DAYS * DAY and gate_state(building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate')) == 'closed' or false
    return d
end

-- (0.118p) no watcher: the step itself shuts the farm room's gate and clears its tile. nil once it is shut (or gone)
function dry_gate(p, wk)
    local g = building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate')
    if (gate_state(g) or 'closed') == 'closed' then return nil end
    gate_shut(wk.lever_id, g)
    gate_clear(p)
    return "the farm room's floodgate is not shut yet: water is still getting in"
end

-- (0.118p) why the room is still wet, by the water in it now and when its gate was seen shut. "water is still getting
-- in" stands in each: by these words the hold is kept watched (LEAK_WATCH_HOLDS)
function dry_why(units, was)
    if not units or not was then return 'water is still getting in (the floodgate leaks, or a second way in), or it lies too deep to dry' end
    local both = ('%d sevenths now, %d when the gate was seen shut'):format(units, was)
    if units > was then return 'water is still getting in (the floodgate leaks, or a second way in): ' .. both end
    return ('no more than came in (%s): it lies too deep to dry, or water is still getting in as slowly as it dries'):format(both)
end

-- (0.119) why the drying room is given up, or nil. One too deep to dry says nothing of water getting in (none does), so the
-- brain lets it go, its gate shut, and may dig another; before, it was looked at for ever and no other was begun
function dry_over(wk, d, wet)
    local s = wk.shut_seen
    if d and d.drowned then
        return ('the farm room is too deep to dry: %d sevenths on %d tiles, none under 2/7 (only 1/7 dries); its floodgate took %d ticks to shut%s')
            :format(d.units, d.tiles + 1, s.after or 0, s.held and ' (in it: ' .. s.held .. ')' or '')
    end
    if now() - math.max(wk.dry_low_at or 0, wk.since or now()) <= IRR_DRY_DAYS * DAY then return nil end
    return ('the farm room is still wet after %d days (%d tile(s)): %s; the AI keeps it watched, its floodgate shut, and looks again every few days')
        :format(IRR_DRY_DAYS, wet, dry_why(d and d.units, s and s.units))
end

-- (0.119) what is on the tile of a gate that does not shut, in few words: works_irrigation's took 990 ticks on 28 Dec with one
-- item moved off it, and nothing told what else held it
function gate_held(p, m)
    local out = {tostring(m)}
    pcall(function()
        for _, u in ipairs(dfhack.units.getUnitsInBox(p.gate.x, p.gate.y, p.gate.z, p.gate.x, p.gate.y, p.gate.z)) do
            table.insert(out, 'unit ' .. u.id)
        end
        for _, id in ipairs(dfhack.maps.getTileBlock(p.gate.x, p.gate.y, p.gate.z).items) do
            local it = df.item.find(id)
            if it and it.pos.x == p.gate.x and it.pos.y == p.gate.y and it.pos.z == p.gate.z then
                table.insert(out, ('%s %d%s'):format(df.item_type[it:getType()], id, it.flags.in_job and ' in a job' or ''))
            end
        end
    end)
    return table.concat(out, ', '):sub(1, 120)
end

-- (0.118q) the fewest wet tiles so far and when they last grew fewer: kept here, for the step isn't asked meanwhile
-- (0.118p) the first look after the spreading counts afresh, for this watering (dry_base: its `since`): asked seldom, a
-- step saw 2 wet tiles, then 18, and the 2 stood for good
function dry_clock(wk, t)
    if wk.kind ~= 'irrigation' or wk.stage ~= 'drying' or not wk.plan.room then return false end
    local _, wet = room_water(wk.plan)
    local since, low = wk.since or t, wk.dry_low
    if t - since < 2 * DAY then                            -- (what came in still runs out over the floor: no clock yet)
        if wet == low then return false end
    else
        if wk.dry_base == since and low and wet >= low then return false end
        if low and wet < low then wk.dry_low_at = t end
        wk.dry_base = since
    end
    wk.dry_low = wet
    return true
end

-- (0.118y) its source under ice: no day of the winter counts as a stall (28 of its 84 gave the work up, and given up twice it is
-- never begun again). true: the clocks were set on
function ice_clock(p, wk)
    local src = p.kind ~= 'magma' and (p.river or p.src) or nil
    local t = type(src) == 'table' and T(src.x, src.y, src.z) or nil
    if not t or t.material ~= 'FROZEN_LIQUID' then return false end
    wk.test_from, wk.rise_at = now(), wk.rise_at and now()
    return true
end

local AFTER = {drying = true, finishing = true, done = true}
-- ticks until the next look at this work, or nil: nothing more to watch
local function beat_one(id, wk, S, t, save)
    local p = wk.plan
    if dry_clock(wk, t) then save() end
    local g = wk.lever_id and building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate')
    local m = gate_state(g)
    if not m then return wk.stage ~= 'retired' and wk.lever_id and WATCH_TICKS.idle or nil end
    if wk.stage == 'held' or wk.stage == 'retired' or wk.shut or p.kind == 'irrigation' and AFTER[wk.stage]
            or p.style == 'hall' and wk.stage == 'done' then
        if m == 'closed' then
            if S.from[id] then
                wk.shut_seen, S.from[id] = {tick = t, after = t - S.from[id], held = wk.gate_held}, nil
                wk.gate_held = nil
                if p.room then wk.shut_seen.units, wk.shut_seen.wet = room_water(p) end      -- (0.118e) more later: a leak
                save()
            end
            return wk.stage ~= 'retired' and WATCH_TICKS.idle or nil
        end
        S.from[id] = S.from[id] or t
        if t - S.from[id] > SLOW_TICKS and not wk.gate_held then wk.gate_held = gate_held(p, m); save() end
        gate_shut(wk.lever_id, g)
        -- (0.118e) at every look from the first, not after 300 ticks: works_step's gate took 470 to shut where others took
        -- 90 and 110, and every tile of its farm room stayed wet for 28 days
        local n = gate_clear(p)
        if n > 0 then
            wk.gate_items = (wk.gate_items or 0) + n
            save()
            log_line(('%s: %d item(s) lay in the closing gate: moved off its tile'):format(id, n))
        end
        return WATCH_TICKS.open
    end
    S.from[id] = nil
    -- (0.117) while the workshops are built over it too: the gate stands open then, for days, and nobody looked
    if wk.stage ~= 'filling' and wk.stage ~= 'finishing' and wk.stage ~= 'done' then return WATCH_TICKS.idle end
    if m == 'closed' then return wk.stage ~= 'done' and WATCH_TICKS.run or WATCH_TICKS.idle end
    local lk = works_leak(p, wk)
    if lk then
        S.from[id] = t
        gate_shut(wk.lever_id, g)
        if p.kind == 'pump' then pumps_stop(S.st) end
        wk.leak = {tick = t, x = lk.x, y = lk.y, e = ez(lk.z)}
        wk.stage, wk.why = 'held', ('liquid got out at x%d y%d, elevation %d: the floodgate was shut'):format(lk.x, lk.y, ez(lk.z))
        save()
        log_line(id .. ': ' .. wk.why)
        return WATCH_TICKS.open
    end
    if wk.stage == 'filling' or p.kind == 'magma' then
        local c = in_it(p)
        if c then
            S.from[id] = t
            gate_shut(wk.lever_id, g)
            wk.shut, wk.shut_at, wk.shut_open = ('a dwarf stands in it at x%d y%d'):format(c.x, c.y), t, true
            save()
            return WATCH_TICKS.open
        end
        if p.kind == 'irrigation' then
            local units, wet = room_water(p)
            if units >= DOSE then
                S.from[id] = t
                gate_shut(wk.lever_id, g)
                wk.doses = (wk.doses or 0) + 1
                wk.dose = {tick = t, units = units, wet = wet}
                wk.opened_once, wk.gate_seen_open = true, wk.gate_seen_open or t
                wk.stage, wk.since, wk.dry_low, wk.dry_low_at = 'drying', t, nil, nil
                save()
            end
            return WATCH_TICKS.open
        end
        return WATCH_TICKS.run
    end
    return WATCH_TICKS.idle
end

function works_beat(S)
    local st, t = load_state(), now()
    if st.watch_off then return nil end
    if S.last and t < S.last then S.from = {} end           -- (an earlier save was loaded)
    S.last, S.from, S.error, S.st = t, S.from or {}, nil, st
    local soon, dirty = nil, false
    for id, wk in pairs(st.works) do
        local p = type(wk) == 'table' and wk.plan
        if type(p) == 'table' and WATCHED[p.kind] and p.gate then
            -- (one work that can't be read never leaves another unwatched)
            local ok, n = pcall(beat_one, id, wk, S, t, function() dirty = true end)
            if not ok then S.error, n = tostring(n):sub(1, 160), WATCH_TICKS.run end
            if n and (not soon or n < soon) then soon = n end
        end
    end
    if dirty then save_state(st) end
    return soon
end

local CODE = {}
function works_watch_start()
    if not dfhack.timeout then return false end
    local S = dfhack[WATCH_KEY]
    if type(S) ~= 'table' or S.code ~= CODE then S = {code = CODE, from = {}}; dfhack[WATCH_KEY] = S end
    if S.timer and (not dfhack.timeout_active or dfhack.timeout_active(S.timer) ~= nil) then return false end
    local function tick()
        S.timer = nil
        if dfhack[WATCH_KEY] ~= S then return end
        local ok, n = (dfhack.ai_watched or pcall)(function() return works_beat(S) end, 'waterworks')
        if not ok then S.error, n = tostring(n):sub(1, 160), WATCH_TICKS.run end
        if n then S.timer = dfhack.timeout(n, 'ticks', tick) end
    end
    S.timer = dfhack.timeout(WATCH_TICKS.open, 'ticks', tick)
    return true
end
WATCH_KEY = 'ai_works_watch'

-- (after a load the first report starts it again; it stops by itself when nothing is left to watch)
function works_watch_resume(st)
    if st.watch_off then return end
    for _, wk in pairs(st.works) do
        if type(wk) == 'table' and wk.lever_id and WATCHED[wk.kind] then works_watch_start() return end
    end
end

function brook_row(row, wk, st)
    row.dose, row.doses, row.shut_seen, row.leak = wk.dose, wk.doses, wk.shut_seen, wk.leak
    row.gate_items = wk.gate_items
    row.trial = type(wk.plan) == 'table' and wk.plan.kind ~= 'mist' and wk.plan.trial or nil
    if wk.kind == 'irrigation' and wk.stage == 'held' and wk.dose then row.units, row.wet = room_water(wk.plan) end
    if wk.kind == 'irrigation' and wk.stage == 'drying' then
        -- (0.118e) read now, not at the last step; `dry_wait`: a step would only say "still wet"
        -- (0.118q: with no watcher the step itself keeps the clock)
        local d = dry_look(wk.plan, wk, st)
        row.wet, row.units, row.planted = d.wet, d.units, d.planted
        row.dry_wait = d.wet > 0 and not d.ready and not d.over and not d.late and not d.drowned and not (st and st.watch_off) or nil
    end
    local S = dfhack[WATCH_KEY]
    if type(S) == 'table' then row.watch_error = S.error end
end
