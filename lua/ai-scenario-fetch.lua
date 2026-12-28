-- ai-scenario-fetch (0.118y): the bench's scene for the lock out of the caverns (caverns_far_rescue_on, off as shipped;
-- lua/ai-far-rescue.lua). brain/scenario_fetch.py judges it.
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before it comes here.
-- T: that file's own readers and helpers; the record and its looks are ai-scenario-scenes' (begin_scene, facts).
--
--   fetch {take = 'none' | 'low' | 'top' | 'both', off}
--     Great beasts about are taken off the copy first (the rescue waits for them, and the seal keeps the well's door locked). Then a
--     grown civilian is set on a seen cavern floor more than FAR_MIN tiles from every cavern well, where the rescue's own search
--     finds a stair for him ('both': by two wells), and the rescue's own dry run says yes. From there on all is the AI's: that he
--     is asked for, the digging, the hatches, the miner, the way up.
--     low, top, both: at the rescue's stage `open`, as soon as somebody is in the lock (after WAIT_IN ticks another civilian is set
--     there), the lower, the upper or both hatches are gone, as a beast would leave them.
--     off = true: played with the switch off (its own proof: nobody comes).
--   The record: {take, unit, x, y, z, tiles (from the nearest well with a way), wells, removed, well (the project), stages = {stage = tick},
--     result, wait, why (what the rescue's dry run says while none runs), held (ticks a danger held it up), danger, both_at,
--     men, home, lost_home_at, home_at (all of them), over_at, walled_at (the corridor tile),
--     taken_at, no_take, missed_at, inside, set_in, held_before, out, out_at, loose_at (the other hatch not shut), door_open_at,
--     damaged_at, second_at, second_well, dead_in, dead_below, dead, ended_at}
--@ module = true

FAR_MIN, FAR_BEST = 15, 40      -- tiles: within 15 the well's own near rescue takes him; the nearest to 40 first
CLEAR = 30                      -- no danger so near the spot (ai-far-rescue CLEAR_NEAR)
TRIES = 200                     -- spots looked at closely
BEAT, ASK = 10, 400
WAIT_IN = 100
HOLD = 300                      -- so long what holds must go on holding
LOOSE = 50

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local function set_of(list)
    local s = {}
    for _, c in pairs(list or {}) do s[key(c)] = true end
    return s
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.unit(id)
    local u = df.unit.find(id)
    return u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and u or nil
end
function GAME.folk() return dfhack.units.getCitizens(true) end
function GAME.digs(u) return u.status.labors.MINE == true end
function GAME.put(u, p) return dfhack.units.teleport(u, xyz2pos(p.x, p.y, p.z)) end
function GAME.stand(p) return reqscript('ai-spawn').standable(p.x, p.y, p.z) end
function GAME.shape(p) return df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(p.x, p.y, p.z)].shape] end
-- the seen floors of the found caverns, {x, y, z} in lists by name
function GAME.seen()
    local out = {}
    for _, c in ipairs(reqscript('ai-bridge').get_deep().caverns or {}) do
        -- (0.119: not scanned yet, right after a load: none, and asked again)
        if c.discovered then out[c.name] = (reqscript('ai-cavern-scan').CAVERN_SCAN.caverns[c.name] or {}).seen or {} end
    end
    return out
end
function GAME.far() return reqscript('ai-far-rescue') end
function GAME.safety() return reqscript('ai-well-safety') end
-- the projects, decoded again only once anybody saved them
WATCH = WATCH or {}
function GAME.data()
    local B = GAME.safety().builder()
    if type(B.watch_projects) == 'function' then return B.watch_projects(WATCH) end
    return B.load_projects()
end
function GAME.greats(T) return reqscript('ai-scenario-hurry').GAME.greats(T) end
function GAME.vanish(u) return reqscript('ai-scenario-hurry').GAME.vanish(u) end
-- a built hatch gone at once: DFHack's deconstruct only orders it taken down while it reads built. true: nothing stands there now
function GAME.take(p)
    local at = xyz2pos(p.x, p.y, p.z)
    local b = dfhack.buildings.findAtTile(at)
    if not b or b:getType() ~= df.building_type.Hatch then return false end
    b:setBuildStage(0)
    dfhack.buildings.deconstruct(b)
    df.global.world.reindex_pathfinding = true
    return dfhack.buildings.findAtTile(at) == nil
end
function GAME.begin(scene, fn, T) return reqscript('ai-scenario-scenes').begin_scene('fetch', scene, BEAT, fn, T) end

-- a grown civilian inside who may go out, one who digs last of all (the fort's only miner is wanted at the stair); or nil and why
local function one(T, but)
    local may, why = T.may_go_out()
    if not may then return nil, why end
    local miner
    for _, u in ipairs(GAME.folk()) do
        if not (but and but[u.id]) and u.military.squad_id == -1 and may(u) then
            if try(GAME.digs, u) ~= true then return u end
            miner = miner or u
        end
    end
    if miner then return miner end
    return nil, 'no grown civilian inside who is free to go'
end

-- == Where ==

-- {x, y, z, tiles, wells, cavern}: a floor far from every cavern well, with `want` wells that have a way down to it; or nil and why
function spot(T, ig, want)
    local FR, W, wells = GAME.far(), GAME.safety(), {}
    for _, p in ipairs(GAME.data().list or {}) do
        if W.is_cavern_well(p) then
            local g = W.geom(p)
            wells[#wells + 1] = {p = p, x = g.x, y = g.y, hz = g.hz, done = p.phase == 'done'}
        end
    end
    if #wells < want then return nil, ('the fort has %d cavern well(s), %d are needed'):format(#wells, want) end
    local ways, why, list, any = {}, nil, {}, false
    -- the wells with a way down to this ground, asked once for each
    local function by(g)
        if not ways[g] then
            ways[g] = {}
            for _, w in ipairs(wells) do
                local ok, plan, no = pcall(FR.plan_at, w.p, g)
                if w.done and ok and plan then table.insert(ways[g], w) else why = tostring(not ok and plan or no or why) end
            end
        end
        return ways[g]
    end
    for name, seen in pairs(GAME.seen()) do
        for _, p in ipairs(seen) do
            any = true
            local near
            for _, w in ipairs(wells) do
                local d = math.max(math.abs(w.x - p.x), math.abs(w.y - p.y))
                near = math.min(near or d, d)
            end
            local g = near > FAR_MIN and T.group(p)
            if g and g > 0 and g ~= ig and #by(g) >= want then
                local d
                for _, w in ipairs(ways[g]) do
                    if p.z < w.hz then
                        local dd = math.max(math.abs(w.x - p.x), math.abs(w.y - p.y))
                        d = math.min(d or dd, dd)
                    end
                end
                if d then list[#list + 1] = {x = p.x, y = p.y, z = p.z, tiles = d, wells = #ways[g], cavern = tostring(name)} end
            end
        end
    end
    if not any then return nil, 'no cavern is found yet' end
    if #list == 0 then
        return nil, ('no seen cavern floor more than %d tiles from every well that %d well(s) can dig a way up from%s')
            :format(FAR_MIN, want, why and ': ' .. why or '')
    end
    table.sort(list, function(a, b)
        local x, y = math.abs(a.tiles - FAR_BEST), math.abs(b.tiles - FAR_BEST)
        if x ~= y then return x < y end
        return key(a) < key(b)
    end)
    local foes = W.dangers()
    for i = 1, math.min(TRIES, #list) do
        local p, near = list[i], false
        for _, f in ipairs(foes) do near = near or math.max(math.abs(f.x - p.x), math.abs(f.y - p.y), math.abs(f.z - p.z)) <= CLEAR end
        if not near and GAME.stand(p) then return p end
    end
    return nil, 'every such cavern floor is taken or has a danger near'
end

-- == What is seen ==

local function firm(b) return b ~= nil and b.built == true and b.locked == true and b.closed ~= false end
local function hatch_at(p)
    local b = p and GAME.safety().building_on(p.x, p.y, p.z)
    return b and b.type == 'Hatch' and b or nil
end

local function project(data, id)
    for _, p in ipairs(data.list or {}) do if p.id == id then return p end end
end

-- the lock whose rescue is looked at: read while its record is there
local function note_lock(run, s, p)
    local f = p and p.rescue_far
    if not f then return end
    run.plug, run.top, run.low = f.plug, f.shut_by or run.top, f.deep or run.low
    run.lock, run.steps = GAME.far().lock_tiles(p, f.plug), set_of(f.cells)
    run.home = set_of(run.lock)
    for _, id in ipairs(f.lost or {}) do run.men[id] = run.men[id] or {} end
end

local function in_lock(run, u) return run.home ~= nil and run.home[key(u.pos)] == true end
local function on_steps(run, u) return run.steps ~= nil and run.steps[key(u.pos)] == true end
local function back(run, u) return not in_lock(run, u) and not on_steps(run, u) and run.T.group(u.pos) == run.T.interior_group() end

-- the hatches taken away, somebody in the lock
local function strike(run, s, t)
    run.open_from = run.open_from or t
    local inside = {}
    for _, u in ipairs(GAME.folk()) do if in_lock(run, u) then inside[#inside + 1] = u end end
    if #inside == 0 then
        if t - run.open_from < WAIT_IN then return end
        local u, why = one(run.T, run.men)
        local p
        for _, c in ipairs(run.lock) do if GAME.stand(c) then p = c break end end
        if not u or not p then s.no_take = why or 'no tile of the lock to set anybody on' return end
        run.T.drop_job(u)
        if not try(GAME.put, u, p) or key(u.pos) ~= key(p) then s.no_take = 'nobody could be set in the lock' return end
        s.set_in, inside = u.id, {u}
    end
    local gone = {}
    if s.take ~= 'top' then gone[#gone + 1] = run.low or false end
    if s.take ~= 'low' then gone[#gone + 1] = run.top or false end
    for _, h in ipairs(gone) do
        if not h or not GAME.take(h) then s.no_take = 'a hatch could not be taken away' return end
    end
    s.taken_at, s.inside, s.held_before, s.no_take, run.inside = t, #inside, s.held, nil, {}
    for _, u in ipairs(inside) do run.inside[u.id], run.men[u.id] = true, run.men[u.id] or {} end
end

function look(run, s)
    if s.ended_at then return end
    local t, FR = GAME.now(), GAME.far()
    local dt = t - (run.looked or run.start)
    local data = GAME.data()
    local r = FR.report(data) or {}
    local runs = r.stage ~= nil and r.stage ~= 'over'
    -- == the rescue
    if runs then
        if r.project_id ~= s.well and not s.taken_at then s.well = r.project_id end
        if r.project_id == s.well then
            s.stages[r.stage] = s.stages[r.stage] or t
            s.over_at, s.result = nil, nil
            if not s.taken_at then note_lock(run, s, project(data, s.well)) end
        elseif not s.second_at then s.second_at, s.second_well = t, r.project_id end
    end
    local own = s.well and project(data, s.well)
    if own and not own.rescue_far and not s.over_at then
        s.over_at, s.result = t, own.rescue_far_last and own.rescue_far_last.result
    end
    for _, d in ipairs(r.damaged or {}) do if d.project_id == s.well then s.damaged_at = s.damaged_at or t end end
    s.wait = runs and r.wait or nil
    if r.both == true and not s.both_at then s.both_at = t end
    -- == who is where
    local n, home = 0, 0
    for id, m in pairs(run.men) do
        local u = GAME.unit(id)
        n = n + 1
        if not u and not m.dead then
            m.dead = true
            if id == s.unit and not m.locked and not m.home then s.dead_below = t
            elseif not m.home then s.dead_in, s.dead = s.dead_in or t, id end
        elseif u then
            m.locked = in_lock(run, u) or on_steps(run, u)
            if not m.home and back(run, u) then m.home = t end
        end
        if m.home then home = home + 1 end
    end
    s.men, s.home = n, home
    s.lost_home_at = run.men[s.unit].home
    if home == n then s.home_at = s.home_at or t else s.home_at = nil end
    -- == what holds it up
    local danger
    if runs and r.stage ~= 'damaged' then
        danger = r.wait and (r.wait:match('^(.-) is about') or r.wait:match('^(.-): not opened')) or nil
    elseif home < n then                                 -- (none begun yet, or the lock lost both hatches: what says the next one?)
        if t - (run.asked or run.start) >= ASK then
            run.asked = t
            local u = not run.men[s.unit].home and GAME.unit(s.unit) or nil
            for id, m in pairs(run.men) do if not u and not m.home then u = GAME.unit(id) end end
            local a = u and FR.start(u.pos.x, u.pos.y, u.pos.z, true) or {}
            s.why, run.danger = a.error, a.danger
        end
        danger = run.danger
    end
    if danger then s.held, s.danger = s.held + dt, tostring(danger) end
    -- == the end, by what was asked
    if s.take == 'none' then
        if s.stages.open and s.over_at and not s.walled_at and GAME.shape(run.plug) == 'WALL' then s.walled_at = t end
        if s.home_at and s.walled_at then s.ended_at = t end
        return
    end
    if not s.taken_at then
        if s.missed_at or s.no_take then return end
        if runs and r.stage == 'open' and r.project_id == s.well then strike(run, s, t)
        elseif s.stages.open then s.missed_at = t end
        return
    end
    if s.take == 'both' then
        local _, _, door = GAME.safety().door_state(own)
        if not (door and door.locked) and GAME.shape(run.plug) ~= 'WALL' then s.door_open_at = s.door_open_at or t end
        if s.second_at and s.damaged_at and t - math.max(s.second_at, s.damaged_at) >= HOLD then s.ended_at = t end
        return
    end
    local all, out = 0, 0
    for id in pairs(run.inside) do
        all = all + 1
        if run.men[id].home then out = out + 1 end
    end
    s.out = out
    if out == all and not s.out_at then s.out_at = t end
    if not s.out_at then return end
    -- the hatch that was left: shut from the moment they are out
    run.loose = not firm(hatch_at(s.take == 'low' and run.top or run.low)) and (run.loose or t) or nil
    if run.loose and t - run.loose >= LOOSE and not s.loose_at then s.loose_at = run.loose end
    if t - s.out_at >= HOLD and not run.loose then s.ended_at = t end
end

-- == The op ==

local TAKES = {none = true, low = true, top = true, both = true}

function stage(a, dry, T)
    local take = a.take or 'none'
    if not TAKES[take] then return reject('fetch: take is none, low, top or both') end
    local FR = GAME.far()
    if not FR.on() and a.off ~= true then return reject('caverns_far_rescue_on has not reached the game yet') end
    local ig = T.interior_group()
    if not ig or ig <= 0 then return reject('the fort\'s own walk area could not be read') end
    -- (the beasts first: while one lives the seal may hold the well's door, and no way is found)
    local greats, removed = GAME.greats(T), {}
    for _, u in ipairs(greats) do
        removed[#removed + 1] = T.plain_name(u)
        if not dry then GAME.vanish(u) end
    end
    local off = #removed > 0 and not dry and (' (taken off the map: %s)'):format(table.concat(removed, ', ')) or ''
    local p, why = spot(T, ig, take == 'both' and 2 or 1)
    if not p then return reject(why .. off) end
    local u, no = one(T)
    if not u then return reject(no .. off) end
    if dry then return {ok = true, dry_run = true, spot = p, removed = removed} end
    local home = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    T.drop_job(u)
    if not try(GAME.put, u, p) or key(u.pos) ~= key(p) then return {ok = false, error = T.plain_name(u) .. ' could not be set down there'} end
    if a.off ~= true then
        local ok, r = pcall(FR.start, p.x, p.y, p.z, true)
        if not ok or not r.ok then
            try(GAME.put, u, home)
            return reject(('the rescue would not begin: %s%s'):format(tostring(ok and r.error or r), off))
        end
    end
    local run = GAME.begin({take = take, unit = u.id, x = p.x, y = p.y, z = p.z, cavern = p.cavern, tiles = p.tiles, wells = p.wells,
                            removed = #removed > 0 and removed or nil, stages = {}, held = 0, men = 1, home = 0}, look, T)
    run.men = {[u.id] = {}}
    -- the scene over (tidy): whoever it put down there or shut in is no affair of the next one
    run.unmake = function()
        for id, m in pairs(run.men) do
            local w = not m.home and GAME.unit(id)
            if w then try(GAME.put, w, home) end
        end
    end
    return {ok = true, what = 'fetch', units = {}, men = {u.id}, spot = p, cavern = p.cavern,
            name = ('%s lost in %s, %d tiles from the well'):format(T.plain_name(u), p.cavern, p.tiles)}
end
