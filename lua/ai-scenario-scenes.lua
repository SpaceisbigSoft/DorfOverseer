-- ai-scenario-scenes (0.111, package 2.5): scenes for what no game has shown yet (brain/scenario_scenes.py; docs/unseen.md).
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before it comes
-- here; no action of the bridge names it. T: that file's own readers and helpers.
--
-- stage(op, args, dry, T):
--   shut_out  {count = 5, out = 2}   the first game's fault (25 Dec) as a scene: every surface gate shut, `out` soldiers
--                 of one squad outside, `count` goblins FOE_MIN-FOE_MAX tiles from them, the rest of the army inside
--   breach    {count = 5}   goblins at the map's edge; once the fort's own watch has them, every surface gate is shut (by the
--                 scene, where the fort leaves them open for its squads) and a hole is opened beside none of them; the gates are
--                 the fort's again when it is found, or after HOLE_HOLD. Goblins dead before the hole: others come
--   refuge    {race}        a beast that breaks buildings, near an open gate; once those who hide are in the refuge (or after
--                 HIDE_MAX) it is set down inside the fort; KEEP ticks after the bridge is up it is taken off the map. (0.113)
--                 It is kept out of the soldiers' reach: the refuge decides, not they
--   line      {count = 5}   goblins at the map's edge; taken off once the second line's bridge has been up for HOLD ticks
--   reserve   {beasts = {'filling', 'wall'}}   nothing at first: the AI builds its water reserve (ai-lake-cistern), written down;
--                 beasts: at the beginning of each of these stages a forgotten beast near the lake, coming on
--   reserve_after {what = 'destroyer' | 'low'}   the reserve stands: a breaker of buildings in its lake; or the room let down to 2/7
--   held      {}            read only: what is held in this fort, by the game's own fields alone (the way back's judge)
-- facts()   the scene's own record, looked at every BEAT ticks: {op, ran, broken, error, scene = {...}}
-- bench()   {refuge = {state, stage, wait}, line = {...}}: is it built? (the bench waits for "ready")
--@ module = true

BEAT, SLOW = 25, 100
FAILS = 20                    -- so many looks in a row that broke: no more of them
FOE_MIN, FOE_MAX = 18, 28
HIDE_MAX = 3000               -- ticks for the walk to the refuge, from when it became the shelter. (0.117: 1800 until then: the seventh game
                              -- had 25 of 47 in after a day, 37 to 41 of 46 after two: the beast came in before the eight in ten the rule asks for)
FAR_MIN = 27                  -- a danger inside is set down so far from the refuge's bridge (its watcher's LET_IN + 2)
HOLD = 600                    -- a bridge seen up this long is seen up
UP_MAX = 2400                 -- not up so long after it had to be: the danger is taken off all the same. (0.115: 1800 until then, less
                              -- than the 1.6 days the rule waits before it says "not up": the scene took its own beast off first, and a
                              -- bridge that never came up was void, "the danger was gone before the bridge could be up": both goes of the sixth
                              -- game, 26 Dec, where DF's own word for the minotaur's death is VANISH, the scene's killing)
PRESS = 600                   -- (0.115) not up so long after the beast is inside: it is set down before the bridge itself
SIEGE_WAIT = 900              -- the fort's watch looks every 600 ticks in quiet times: no longer waited for
HOLE_HOLD = 1200              -- the gates are kept shut by the scene so long after the hole at most
SHUT_AGAIN, SHUT_MAX = 75, 20 -- ticks between two of the scene's own pulls, and how many at most
BANDS = 3                     -- so many goblin bands at most
APART = 9                     -- a hole so far from every way in (ai-defence-breach takes nothing within 5 for new)

S = S or nil

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
local function count_of(v, default, max)
    local n = math.tointeger(tonumber(v or default))
    if not n or n < 1 or n > max then return nil end
    return n
end
local function dist(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) + 3 * math.abs(a.z - b.z) end
local function in_box(b, p) return p.z == b.z and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2 end
local function at(u) return {x = u.pos.x, y = u.pos.y, z = u.pos.z} end

local function begin(op, scene, beat, fn, T)
    local run = {op = op, start = now(), scene = scene, T = T}
    S = run
    local function look()
        if S ~= run or dfhack.isMapLoaded() ~= true then return end
        local ok, err = pcall(fn, run, run.scene)
        if ok then run.looked, run.fails = now(), 0
        else
            run.error, run.fails = tostring(err):sub(1, 200), (run.fails or 0) + 1
            if run.fails >= FAILS then run.broken = true return end
        end
        dfhack.timeout(beat, 'ticks', look)
    end
    run.beat = beat
    dfhack.timeout(beat, 'ticks', look)
    return run
end
begin_scene = begin                     -- (0.113) for ai-scenario-hatch: one record, one facts()
function end_run()
    local run = S
    S = nil
    if run and run.op == 'breach' and run.unmake and run.scene.opened_at and not run.scene.closed_at then
        return try(run.unmake)
    end
end

local function clear_map(T)
    local g = T.danger_about(false)
    if g then return 'there is already a threat on the map (' .. T.plain_name(g) .. ')' end
end

local function living(ids)
    local out = {}
    for _, id in ipairs(ids) do
        local u = df.unit.find(id)
        if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not u.flags1.caged and not u.flags1.chained then
            table.insert(out, u)
        end
    end
    return out
end

-- the surface gates: 'shut' (every one), 'open' (one at least), nil: not read, or none
local function surface(T)
    local n, open = 0, false
    for _, r in ipairs(T.entrances() or {}) do
        if r.kind ~= 'cavern' then
            if r.shut == nil then return nil end
            n = n + 1
            open = open or r.shut == false
        end
    end
    if n == 0 then return nil end
    return open and 'open' or 'shut'
end

-- squads whose kill order names one of these units
local function ordered_squads(ids)
    local want, out = {}, {}
    for _, id in ipairs(ids) do want[id] = true end
    for _, sid in ipairs(reqscript('ai-util').fort_entity().squads) do
        for _, o in ipairs(df.squad.find(sid).orders) do
            if df.squad_order_kill_listst:is_instance(o) then
                for _, id in ipairs(o.units) do if want[id] then out[sid] = true end end
            end
        end
    end
    return out
end

-- open ground r1..r2 tiles from `p` on its own walk area, the farthest from the depot's side first; nil: none
local function ring_spot(p, r1, r2, T, sky)
    local SP, g = reqscript('ai-spawn'), T.group(p)
    if not g or g <= 0 then return nil end
    for r = r1, r2 do
        for dx = -r, r do
            for dy = -r, r, math.abs(dx) == r and 1 or 2 * r do
                for _, dz in ipairs({0, 1, -1, 2, -2}) do
                    local q = {x = p.x + dx, y = p.y + dy, z = p.z + dz}
                    if SP.standable(q.x, q.y, q.z, sky) and T.group(q) == g then return q end
                end
            end
        end
    end
end

-- every surface way in and their ids; or nil and which of them no gate can shut
local function gate_list(T, G)
    local list, ids, rows = {}, {}, {}
    for _, r in ipairs(T.entrances() or {}) do rows[r.id] = r end
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.kind ~= 'cavern' then
            if not rows[e.id] or e.sealed == false then return nil, ('entrance %s can not be shut'):format(tostring(e.id)) end
            table.insert(list, e)
            table.insert(ids, e.id)
        end
    end
    return list, ids
end

-- --- the first game's fault: two shut out, the army inside --------------------------------------------------

local function shut_out(a, dry, T)
    local n, k = count_of(a.count, 5, 10), count_of(a.out, 2, 4)
    if not n or not k then return reject('shut_out: count 1-10, out 1-4') end
    local was = not dry and T.hold_result('shut_out')
    if was then return was end
    local why = clear_map(T)
    if why then return reject(why) end
    local G = T.gates()
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    if surface(T) ~= 'open' and not T.holding() then return reject('no surface gate stands open, or one could not be read') end
    local list, ids = gate_list(T, G)
    if not list then return reject(ids .. ': nobody can be shut out') end
    -- those inside, by squad: the smallest that has enough gives the two; somebody else must be left inside to come out
    local function chosen()
        local by, all, may, unread = {}, 0, T.may_go_out()
        if not may then return nil, unread end
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local sq = u.military.squad_id
            if sq ~= -1 and may(u) then
                by[sq] = by[sq] or {}
                table.insert(by[sq], u)
                all = all + 1
            end
        end
        local pick
        for sq, us in pairs(by) do
            if #us >= k and (not pick or #us < #by[pick] or #us == #by[pick] and sq < pick) then pick = sq end
        end
        if not pick or all - k < 3 then return nil, ('%d soldier(s) inside: %d of one squad and three more are wanted'):format(all, k) end
        return {table.unpack(by[pick], 1, k)}
    end
    local men, few = chosen()
    if not men then return reject(few) end
    local spot, no = T.surface_spot()
    if not spot then return reject(no) end
    local foe_at = ring_spot(spot, FOE_MIN, FOE_MAX, T, true)
    if not foe_at then return reject(('no open ground %d-%d tiles from the two'):format(FOE_MIN, FOE_MAX)) end
    local tiles = reqscript('ai-spawn').spawn_tiles(spot, 3)
    if #tiles < k then return reject('no room outside for them') end
    local mids = {}
    for _, u in ipairs(men) do table.insert(mids, u.id) end
    if dry then return {ok = true, dry_run = true, men = mids, entrances = ids, spot = spot, foes_at = foe_at} end
    -- (0.115: in the tick every gate stands shut, and those are the fort's own from then on: lua/ai-scenario-people.lua)
    local got, bad = T.hold_shut(G, list, function(now_)
    if now_ then ids = {}; for _, e in ipairs(now_) do table.insert(ids, e.id) end end
    -- (0.115 review: chosen anew in this tick: since the asking one may lie wounded, have left the squad or gone out)
    local again, why_not = chosen()
    if not again then return reject(why_not) end
    men, mids, tiles = again, {}, reqscript('ai-spawn').spawn_tiles(spot, 3)
    if #tiles < k then return reject('no room outside for them') end
    for _, u in ipairs(men) do table.insert(mids, u.id) end
    for i, u in ipairs(men) do
        T.drop_job(u)
        local t = tiles[i]
        if not try(dfhack.units.teleport, u, xyz2pos(t.x, t.y, t.z)) or T.outside(u.pos) ~= true then
            return {ok = false, error = T.plain_name(u) .. ' could not be put outside'}      -- (the hold lets go of the gates)
        end
    end
    pcall(G.gates_persist)
    local r = T.goblins({count = n, spot = foe_at}, false)
    if not r.ok then
        r.rejected = nil                                         -- (two are out: not asked again; the hold lets go of the gates)
        return r
    end
    local foes = r.units
    -- stuck: ticks in which soldiers with a kill order on them stood behind shut gates while one of the two was alive
    -- out there and the goblins could walk to him
    begin('shut_out', {men = k, alive = k, stuck = 0, ordered = 0, gates = 'shut'}, BEAT, function(run, s)
        local dt = now() - (run.looked or run.start)
        local mine, isout, liv = {}, {}, living(foes)
        for _, id in ipairs(mids) do mine[id] = true end
        s.foes, s.alive, s.gates = #liv, 0, surface(run.T)
        for _, u in ipairs(living(mids)) do
            s.alive = s.alive + 1
            if run.T.outside(u.pos) == true then table.insert(isout, u) end
        end
        s.out = #isout
        if s.alive == 0 and not s.dead_at then s.dead_at = now() end
        if #liv == 0 then s.over_at = s.over_at or now() return end
        local sq, inside = ordered_squads(foes), 0
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            if not mine[u.id] and u.military.squad_id ~= -1 then
                local sky = run.T.outside(u.pos)
                if sky == true and not s.helped_at then s.helped_at = now() end
                if sky == false and sq[u.military.squad_id] then inside = inside + 1 end
            end
        end
        if inside > 0 and not s.ordered_at then s.ordered_at = now() end
        s.ordered = math.max(s.ordered, inside)
        if s.gates == 'open' and not s.opened_at then s.opened_at = now() end
        local reach = false
        for _, u in ipairs(isout) do
            local g = run.T.group(u.pos)
            for _, f in ipairs(liv) do reach = reach or g and g > 0 and run.T.group(f.pos) == g end
        end
        if s.gates == 'shut' and inside > 0 and reach then s.stuck = s.stuck + dt end
    end, T)
    return {ok = true, units = foes, men = mids, entrances = ids, spot = spot, foes_at = foe_at, equipped = r.equipped, armed = r.armed,
            name = ('%d goblins, %d soldiers shut out with them'):format(#foes, k)}
    end)
    return got or reject(bad)
end

-- --- a wall opened from outside --------------------------------------------------------------------------------

local OPENABLE = {WALL = true}
local function shape(x, y, z)
    return try(function() return df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(x, y, z)].shape] end)
end

-- where one tile of rock parts the fort's floor from open ground: beside it (a floor), or under it (a stair)
-- want: that open ground's walk area (the goblins' own, once the gates are shut); nil: any
function hole_site(T, want)
    local G, SP = T.gates(), reqscript('ai-spawn')
    local GT, ig = G and G.GATES, T.interior_group()
    if not GT or not GT.scanned or not GT.inside or not ig then return nil, 'the entrances are not mapped yet' end
    local function clear(p)
        for _, e in ipairs(GT.entrances or {}) do
            if math.abs(e.z - p.z) <= 2 and math.max(math.abs(e.x - p.x), math.abs(e.y - p.y)) < APART then return false end
        end
        return true
    end
    local under, keys = nil, {}
    for k in pairs(GT.inside) do table.insert(keys, k) end
    table.sort(keys)
    for _, k in ipairs(keys) do
        local x, y, z = G.unkey(k)
        local p = {x = x, y = y, z = z}
        if T.outside(p) == false and T.group(p) == ig and SP.standable(x, y, z) and clear(p) then
            for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                local w, o = {x = x + d[1], y = y + d[2], z = z}, {x = x + 2 * d[1], y = y + 2 * d[2], z = z}
                if OPENABLE[shape(w.x, w.y, z) or ''] and SP.standable(o.x, o.y, z, true) then
                    local g = T.group(o)
                    -- (0.117: with a gate open all ground is one: only the search that has shut them can ask for another)
                    if g and g > 0 and (not want or g == want and g ~= ig) then return {wall = w, out = o, inside = p, how = 'floor'} end
                end
            end
            if not under and SP.standable(x, y, z + 1, true) and (not want or T.group({x = x, y = y, z = z + 1}) == want) then
                under = {wall = {x = x, y = y, z = z + 1}, out = {x = x, y = y, z = z + 1}, inside = p, how = 'stair'}
            end
        end
    end
    if under then return under end
    return nil, 'nowhere is the fort one tile of rock from open ground'
end

local function set_tile(p, name)
    local block = dfhack.maps.getTileBlock(p.x, p.y, p.z)
    block.tiletype[p.x % 16][p.y % 16] = df.tiletype[name]
    block.designation[p.x % 16][p.y % 16].hidden = false
    pcall(dfhack.maps.enableBlockUpdates, block, true)
end

local function type_at(p) return dfhack.maps.getTileType(p.x, p.y, p.z) end
local function open_hole(h)
    h.was = {}
    for _, p in ipairs(h.how == 'floor' and {h.wall} or {h.out, h.inside}) do table.insert(h.was, {p = p, tt = type_at(p)}) end
    local soil = try(function()
        local m = df.tiletype_material[df.tiletype.attrs[dfhack.maps.getTileType(h.wall.x, h.wall.y, h.wall.z)].material]
        return m == 'SOIL' or m:find('^GRASS') ~= nil
    end)
    if h.how == 'floor' then set_tile(h.wall, soil and 'SoilFloor1' or 'StoneFloor1')
    else
        set_tile(h.out, 'SoilStairD')
        set_tile(h.inside, 'StoneStairU')
    end
    for _, w in ipairs(h.was) do w.now = type_at(w.p) end
    df.global.world.reindex_pathfinding = true
    if shape(h.wall.x, h.wall.y, h.wall.z) == 'WALL' then error('the wall did not open') end
end

-- (0.117) The breach over and its hole still open: the ground as it was, or the next scenes would be played in a fort anybody can
-- walk into. Only a tile that is still what the scene made of it; the AI's own wall not built yet comes off; then the ways in anew
local function close_hole(h, T)
    local n = 0
    for _, w in ipairs(h.was or {}) do
        local p = w.p
        if w.tt and w.now ~= w.tt and type_at(p) == w.now then
            local b = try(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))
            if b and try(function() return df.building_type[b:getType()] end) == 'Construction' then try(dfhack.buildings.deconstruct, b) end
            for _, u in ipairs(h.how == 'floor' and df.global.world.units.active or {}) do
                if u.pos.x == p.x and u.pos.y == p.y and u.pos.z == p.z then
                    try(dfhack.units.teleport, u, xyz2pos(h.inside.x, h.inside.y, h.inside.z))
                end
            end
            local block = dfhack.maps.getTileBlock(p.x, p.y, p.z)
            block.tiletype[p.x % 16][p.y % 16] = w.tt
            pcall(dfhack.maps.enableBlockUpdates, block, true)
            n = n + 1
        end
    end
    if n == 0 then return 0 end
    df.global.world.reindex_pathfinding = true
    dfhack.timeout(50, 'ticks', function()                  -- (DF's walk areas are some ticks behind)
        if dfhack.isMapLoaded() ~= true then return end
        pcall(function()
            local B = reqscript('ai-defence-breach').GAME
            local d = B.load()
            if d.open then d.open, d.known = nil, nil; B.save(d) end
            B.map()
        end)
    end)
    return n
end

local function breach(a, dry, T)
    local n = count_of(a.count, 5, 10)
    if not n then return reject('breach: count 1-10') end
    local why = clear_map(T)
    if why then return reject(why) end
    if surface(T) == nil then return reject('no surface gate, or one could not be read') end
    local G = T.gates()
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    -- (with a way in that nothing shuts the fort's watch never looks for a hole: they come by that way)
    local list, ids = gate_list(T, G)
    if not list then return reject(ids .. ': no hole would be asked about') end
    local h, no = hole_site(T)
    if not h then return reject(no) end
    if dry then return {ok = true, dry_run = true, hole = h, entrances = ids} end
    local r = T.goblins({count = n}, false)
    if not r.ok then return r end
    local band = r.units
    -- (0.112: twice on 25 Dec the fort beat them outside with its gates open, and no hole was ever made)
    local function hold(run, s)
        local rows, t = {}, now()
        if s.pulled_at and t - s.pulled_at < SHUT_AGAIN or (s.pulls or 0) >= SHUT_MAX then return end
        for _, e in ipairs(run.T.entrances() or {}) do rows[e.id] = e.shut end
        local was = G.GATES.pull_now
        G.GATES.pull_now = true
        for _, e in ipairs(G.GATES.entrances or {}) do
            if e.kind ~= 'cavern' and rows[e.id] == false then
                pcall(G.set_entrance, e, true)
                s.pulled_at = t
            end
        end
        G.GATES.pull_now = was
        if s.pulled_at == t then
            s.pulls = (s.pulls or 0) + 1
            pcall(G.gates_persist)
        end
    end
    local begun = begin('breach', {bands = 1}, BEAT, function(run, s)
        local liv, t = living(band), now()
        s.foes = #liv
        if #liv == 0 and not s.opened_at and not s.over_at then
            -- (they come where there is a way to the fort: the gates are the fort's own meanwhile, and open again)
            s.shut_at = nil
            if s.bands >= BANDS then s.over_at = t return end
            if s.tried_at and t - s.tried_at < 300 then return end
            s.tried_at = t
            local more = run.T.goblins({count = n}, false)
            if more.ok then band, s.bands, s.band_at = more.units, s.bands + 1, t
                pcall(function() reqscript('ai-last-seen').follow(more.units) end)
            else s.why = tostring(more.error):sub(1, 160) end
            return
        end
        if #liv == 0 then s.over_at = s.over_at or t end
        if not s.opened_at then
            if #liv == 0 then return end
            local since = s.band_at or run.start
            local siege = try(function() return reqscript('ai-defence-breach').GAME.load().siege end)
            if not (siege and siege >= since) and t - since < SIEGE_WAIT then return end
            hold(run, s)
            if surface(run.T) ~= 'shut' then s.shut_at = nil return end
            s.shut_at = s.shut_at or t
            if t - s.shut_at < 50 then return end                  -- (DF's walk areas are some ticks behind a gate)
            local g = run.T.group(liv[1].pos)
            if not g or g <= 0 or g == run.T.interior_group() then
                s.why = 'with every gate shut the goblins\' ground is still the fort\'s own, or not read'
                return
            end
            if s.sought_at and t - s.sought_at < 300 then return end
            s.sought_at = t
            local found, none = hole_site(run.T, g)
            if not found then s.why = none return end
            h, s.why = found, nil
            s.how, s.x, s.y, s.z = h.how, h.wall.x, h.wall.y, h.wall.z
            open_hole(h)
            s.opened_at = t
            return
        end
        if not s.found_at and #liv > 0 and t - s.opened_at < HOLE_HOLD then hold(run, s) end
        local o = reqscript('ai-defence-breach').report()
        if o.open and not s.found_at and math.abs(o.open.z - h.wall.z) <= 1 and dist(o.open, h.wall) <= 8 then s.found_at = now() end
        for _, u in ipairs(liv) do
            if run.T.outside(u.pos) == false and not s.came_at then s.came_at = now() end
        end
        -- closed: rock or a built wall there again, or a gate that shuts it (the ways in no longer list it open)
        if shape(h.wall.x, h.wall.y, h.wall.z) == 'WALL' or shape(h.inside.x, h.inside.y, h.inside.z) == 'WALL' or s.found_at and o.mended
                and o.mended >= s.found_at then s.closed_at = s.closed_at or now() end
    end, T)
    begun.unmake = function() return close_hole(h, T) end
    r.hole = h
    return r
end

-- --- the two bridges: the refuge's and the second line's ---------------------------------------------------------

local function work_rows()
    return try(function() return reqscript('ai-defence-works').report().works end) or {}
end
local function works_of(kind)
    local out = {}
    for _, w in ipairs(work_rows()) do if w.kind == kind and not w.given_up then table.insert(out, w) end end
    return out
end

-- The state of what the scenes wait for. The report of the works reads the whole of each layout: kept for SLOW ticks.
local function lake() return reqscript('ai-lake-cistern') end
function lake_row() return try(function() return lake().report() end) end

-- (0.117) what came of the loads ordered into the refuge's piles, on the whole (ai-store-watch): {ways = {fetch = {n, came}, store = ...},
-- piles = {{pile, have, asked, arrived, given, taken, came, lost}}}; nil: it has no pile yet, or its books can't be read
function loads()
    return try(function()
        local r, piles = reqscript('ai-store-watch').report(), {}
        for _, p in ipairs(r.rows or {}) do
            if tostring(p.pile):find('^AI refuge') then
                local a = p.total or {}
                table.insert(piles, {pile = p.pile, have = p.have, asked = a.asked, arrived = a.arrived, given = a.given, taken = a.taken, came = a.came, lost = a.lost})
            end
        end
        return piles[1] and {ways = r.ways, piles = piles} or nil
    end)
end

local KEPT = {}
DAY = 1200
STORES_DAYS = 14              -- (0.112; 28 until 0.113) the refuge stands and its piles stay short so long: no more waiting, and why
GROUND_DAYS = 14              -- no work begun and the ground refused so long: likewise
SHORT, NONE = SHORT or {}, NONE or {}
local function since(book, kind, yes, t)
    if not yes then book[kind] = nil return 0 end
    if not book[kind] or book[kind] > t then book[kind] = t end
    return t - book[kind]
end
-- why the ground takes no such work (every place asked for was refused, none is under way), or nil
local function refused(kind)
    local said = {}
    for id, no in pairs(try(function() return reqscript('ai-defence-works').report().refused end) or {}) do
        if id == kind or id:find('^' .. kind .. ':') then table.insert(said, id .. ' ' .. tostring(no.why)) end
    end
    table.sort(said)
    return said[1] and table.concat(said, '; '):sub(1, 300) or nil
end
function bench()
    local t = try(now)
    if not t then return {} end
    if KEPT.at and t >= KEPT.at and t - KEPT.at < SLOW then return KEPT.out end
    local out = {}
    for _, kind in ipairs({'refuge', 'line'}) do
        local best
        for _, w in ipairs(works_of(kind)) do
            -- (0.113) a refuge whose bridge and piles stand is one: only its beds are waited for
            local ready = (w.state == 'ready' or kind == 'refuge' and w.stage == 'build' and (w.phase or 0) > 3) and w.linked == true and w.up == false
            local short = kind == 'refuge' and ready and ((w.drink or 0) < 2 * (w.hiders or 999) or (w.meals or 0) < (w.hiders or 999))
            local row = {state = ready and not short and 'ready' or 'building', stage = short and 'stores' or w.stage, wait = w.wait,
                         why = short and ('%s drink and %s meals for %s'):format(tostring(w.drink), tostring(w.meals), tostring(w.hiders))
                             .. (w.empty and ': ' .. w.empty or '') or nil}
            if not best or row.state == 'ready' then best = row end
        end
        if kind == 'refuge' and since(SHORT, kind, best and best.stage == 'stores', t) >= STORES_DAYS * DAY then
            best.state, best.fail, best.why = 'stuck', true, ('its piles were not filled in %d days: %s'):format(STORES_DAYS, best.why)
        end
        local no = not best and refused(kind) or nil
        if since(NONE, kind, no, t) >= GROUND_DAYS * DAY then best = {state = 'stuck', stage = 'no place', why = no} end
        out[kind] = best or {state = 'none', stage = 'not begun', why = no}
    end
    out.refuge.loads = loads()
    local r = lake_row()
    if r then
        out.reserve = {state = r.stage == 'done' and r.sealed ~= false and 'ready' or 'building', stage = r.stage or (r.searching and 'search') or nil,
                       wait = r.held, why = r.none}
    end
    KEPT = {at = t, out = out}
    return out
end

local function vanish(u) reqscript('exterminate').killUnit(u, reqscript('exterminate').killMethod.DISINTEGRATE) end

-- (own people cut off) those in no box who do not stand in the walk area of most of them, the sky's own aside
-- near: only those by that box (0.117: the refuge's bridge parts nobody from the fort who is not in or before its hall; one behind a gate shut
-- for the beast is the gate's affair, and read as cut off by the refuge)
local function cut(box, T, near)
    local by, most, n = {}, nil, 0
    local rows, kept = {}, try(T.kept_now) or {}            -- (0.115 review: one in a cell is no one cut off: a walled-in vampire was, for good)
    for _, u in ipairs(dfhack.units.getCitizens(true, true)) do
        local p = at(u)
        if not kept[u.id] and not (box and in_box(box, p)) then
            local g = T.group(p)
            if g and g > 0 then
                -- (0.117: the crowd outside is no measure of the fort: with more of the army before shut gates than within, all within were cut off)
                local sky = T.outside(p) == true
                if not sky then
                    by[g] = (by[g] or 0) + 1
                    if not most or by[g] > by[most] then most = g end
                end
                table.insert(rows, {g = g, sky = sky or near and not (box and p.z == box.z and p.x >= box.x1 - near and p.x <= box.x2 + near
                                                                                       and p.y >= box.y1 - near and p.y <= box.y2 + near)})
            end
        end
    end
    for _, r in ipairs(rows) do if r.g ~= most and not r.sky then n = n + 1 end end
    return n
end

-- what both scenes write down of the bridge(s): up, since when, down again, and who was cut off
local function note_bridges(s, kind, T, after)
    local up, box, sent, inside, hiders, row, read = false, nil, nil, nil, nil, nil, false
    for _, w in ipairs(works_of(kind)) do
        row = row or w
        up, read = up or w.up == true, read or w.up ~= nil or w.taken_down ~= nil
        box, sent, inside, hiders = box or w.box, sent or w.in_use, inside or w.inside, hiders or w.hiders
    end
    local t = now()
    if not read then up = s.up == true end                    -- (0.117) a bridge that can't be read has not come down
    s.up = up
    if not s.gone_at then s.inside, s.hiders = inside, hiders end      -- (0.116: the danger gone, they may leave: no word on the refuge)
    if sent and not s.sent_at then s.sent_at = t end
    if up and after and not s.up_at then s.up_at = t end
    if s.gone_at and not up and not s.down_at then s.down_at = t end
    if up then s.down_at = nil end
    local n = cut(box, T, kind == 'refuge' and 2 or nil)
    s.cut = n
    s.cut_most = math.max(s.cut_most or 0, n)
    s.cut_since = n > 0 and (s.cut_since or t) or nil
    s.cut_long = math.max(s.cut_long or 0, s.cut_since and t - s.cut_since or 0)
    return box, row
end

-- a floor of the fort's own far from the refuge's bridge and from everybody who hides
local function inside_spot(bridge, box, T)
    local G, SP, ig = T.gates(), reqscript('ai-spawn'), T.interior_group()
    local folk, best, bd = {}, nil, -1
    for _, u in ipairs(dfhack.units.getCitizens(true, true)) do table.insert(folk, at(u)) end
    local i = 0
    for k in pairs(G.GATES.inside or {}) do
        i = i + 1
        if i % 7 == 0 then                                      -- (a sample: thousands of tiles)
            local x, y, z = G.unkey(k)
            local p = {x = x, y = y, z = z}
            if dist(p, bridge) >= FAR_MIN and not in_box(box, p) and T.outside(p) == false and T.group(p) == ig and SP.standable(x, y, z) then
                local d = 40
                for _, c in ipairs(folk) do d = math.min(d, dist(p, c)) end
                if d > bd then best, bd = p, d end
            end
        end
    end
    return best
end

-- (0.113) THE DANGER THAT LASTS. Four games gave no verdict: soldiers killed the staged minotaur in 0.2-1.1 days, before
-- the bridge or the stores were needed. So this beast is kept out of everybody's reach and whole: with one of the fort's
-- own within OFF_MIN tiles it is set down elsewhere (outside first, inside the fort once those who hide are in), its
-- wounds are healed, one killed all the same is followed by another. What is left to decide is the refuge: its bridge up
-- for KEEP ticks, and everybody in it, made thirsty and hungry as they came, drinks and eats from its own piles.
OFF_MIN = 12
KEEP = 4 * 1200
BEASTS_MAX = 8                  -- (killed all the same: so many one after the other)
THIRST, HUNGER, SPREAD = 24000, 50000, 480     -- (DF: thirsty at 25,000, dying past 50,000; hungry at 50,000, dying past 75,000)

-- ease: a soldier counts as so many tiles farther off than he is
local function nearest(p, folk, ease)
    local d = 999
    for _, c in ipairs(folk) do d = math.min(d, dist(p, c) + (c.armed and ease or 0)) end
    return d
end
-- (0.116, fourth round) one who can meet it: in a squad, awake, on his feet, a weapon in his hand. Any other is as a civilian
local function ready(u)
    return u.military.squad_id ~= -1 and try(function()
        if u.counters.unconscious > 0 or u.flags1.on_ground then return false end
        for _, it in ipairs(u.inventory) do
            if it.mode == df.inv_item_role_type.Weapon and it.item:getType() == df.item_type.WEAPON then return true end
        end
        return false
    end) == true
end
local function out_of(box, T)
    local folk, kept = {}, try(T.kept_now) or {}
    for _, u in ipairs(dfhack.units.getCitizens(true, true)) do
        local p = at(u)
        p.armed, p.hides = ready(u), u.military.squad_id == -1
        if not kept[u.id] and not in_box(box, p) then table.insert(folk, p) end
    end
    return folk
end
-- open ground on the walk area of its first spot, the farthest from everybody
local function far_spot(run, folk)
    local SP, L, T = reqscript('ai-spawn'), try(reqscript, 'ai-last-seen'), run.T
    local g, best, bd = T.group(run.spot), nil, -1
    for r = 0, 90, 10 do
        for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {-1, 1}, {1, -1}, {-1, -1}}) do
            for dz = -6, 6 do
                local q = {x = run.spot.x + d[1] * r, y = run.spot.y + d[2] * r, z = run.spot.z + dz}
                if SP.standable(q.x, q.y, q.z, true) and T.group(q) == g and (not L or (L.edge_distance(q.x, q.y) or 0) >= 15) then
                    local n = nearest(q, folk)
                    if n > bd then best, bd = q, n end
                end
            end
        end
    end
    return best
end
local function spot_for(run, s, folk)
    if s.inside_at then return inside_spot(run.mouth, run.box, run.T) end
    return far_spot(run, folk)
end
-- the beast alive on the map; one killed or gone: another in its place. nil: BEASTS_MAX of them are gone
local function beast_now(run, s)
    local foe = living({run.beast})[1]
    if foe or s.beasts >= BEASTS_MAX then return foe end
    local p = spot_for(run, s, out_of(run.box, run.T))
    local r = p and run.T.put_beast(run.race, p, {}) or {error = 'no place for it'}
    if not r.ok then error('no other beast could be set down: ' .. tostring(r.error)) end
    run.beast, s.beasts = r.units[1], s.beasts + 1
    try(function() reqscript('ai-last-seen').follow(r.units) end)
    return df.unit.find(run.beast)
end
-- (0.115) The refuge's bridge has two reasons to go up: all who hide are in, or a danger is close (ai-defence-works,
-- NEAR_BRIDGE). The beast was kept FAR_MIN away until it was up, so with three of 47 still out it had neither. After PRESS
-- ticks it is set down as near as the second asks, and again when it walks off or nearer than PRESS_MIN.
-- (0.115 review) Never within OFF_MIN of one of the fort's own still on the way: then it waits (`waited`, at most WAIT_MAX),
-- and that time is not the bridge's (scenario_scenes _bridge). near_ticks: how long the bridge had its reason.
-- (0.116) The squads stand before that very bridge while the refuge is in use (planner_shelter _refuge_choke), so a place 12
-- tiles from every one of them may never come: after EASE_AFTER ticks of waiting a soldier may be MEN_MIN near, a civilian never.
PRESS_MIN, WAIT_MAX = 7, 2400
-- (0.117) measured from the bridge itself, as its watcher does: two tiles behind the mouth, so a beast twelve from the mouth stood fourteen from it
local function bridge_of(run)
    local m, b = run.mouth, run.box
    local x, y = math.max(b.x1, math.min(b.x2, m.x)), math.max(b.y1, math.min(b.y2, m.y))
    local function toward(a, c) return c > a and 1 or c < a and -1 or 0 end
    return {x = x + toward(x, m.x), y = y + toward(y, m.y), z = m.z}
end
-- one who hides is about to walk in, nearer to it than the beast: the bridge waits for him, rightly (ai-defence-works refuge_wants)
local function let_in(run, d, folk)
    for _, c in ipairs(folk) do
        if c.hides and c.z == run.mouth.z and dist(c, bridge_of(run)) <= 6 and dist(c, bridge_of(run)) + 1 < d then return true end
    end
    return false
end
EASE_AFTER, MEN_MIN = 600, 6
local function press_spot(run, folk)
    local SP, T, m, ig = reqscript('ai-spawn'), run.T, bridge_of(run), run.T.interior_group()
    local most = try(function() return reqscript('ai-defence-works').NEAR_BRIDGE end) or 12
    run.close = most
    for r = most, PRESS_MIN + 1, -1 do
        for dx = -r, r do
            for dy = -r, r, math.abs(dx) == r and 1 or 2 * r do
                local q = {x = m.x + dx, y = m.y + dy, z = m.z}
                if SP.standable(q.x, q.y, q.z) and not in_box(run.box, q) and T.outside(q) == false and T.group(q) == ig and nearest(q, folk, run.ease) >= OFF_MIN then return q end
            end
        end
    end
end
local function press(run, s, foe, folk, dt)
    local d = dist(at(foe), bridge_of(run))
    run.ease = (run.waits or 0) >= EASE_AFTER and OFF_MIN - MEN_MIN or 0
    local close = s.pressed_at and d >= PRESS_MIN and d <= run.close and not in_box(run.box, at(foe))
    if close and let_in(run, d, folk) then
        if not s.up_at then s.waited = math.min(WAIT_MAX, (s.waited or 0) + dt) end
    elseif close then
        s.near_ticks = (s.near_ticks or 0) + dt
    end
    if close and nearest(at(foe), folk, run.ease) >= OFF_MIN then return true end
    local q = press_spot(run, folk)
    if not q or not dfhack.units.teleport(foe, xyz2pos(q.x, q.y, q.z)) then
        -- (0.115 review: not while it was close enough, nor with all who hide in: the bridge had its reason then)
        if not close and not (s.inside and s.hiders and s.inside >= s.hiders) then
            run.waits = (run.waits or 0) + dt
            if not s.up_at then s.waited = math.min(WAIT_MAX, (s.waited or 0) + dt) end
        end
        return false
    end
    s.pressed_at, s.pressed = s.pressed_at or now(), (s.pressed or 0) + 1
    return true
end
local function keep_off(run, s, foe, dt)
    if try(function() return #foe.body.wounds > 0 end) then try(function() reqscript('full-heal').heal(foe, false) end) end
    local p, folk = at(foe), out_of(run.box, run.T)
    -- (0.117) down again too (let down for one who came late): kept FAR_MIN away from then on, the beast gave it no reason to go up once more
    if s.down_from and now() - s.down_from >= PRESS and press(run, s, foe, folk, dt) then return end
    local near = nearest(p, folk)
    local strayed = s.inside_at and (run.T.outside(p) == true or try(run.T.gates().inside_fort, p) == false or not s.up and dist(p, run.mouth) < FAR_MIN)
    if near >= OFF_MIN and not strayed or run.sought and now() - run.sought < 100 then return end
    run.sought = now()
    local q = spot_for(run, s, folk)
    if q and (strayed or nearest(q, folk) > near) and dfhack.units.teleport(foe, xyz2pos(q.x, q.y, q.z)) then
        s.moved, run.sought = s.moved + 1, nil
    end
end
-- those in the hall made thirsty and hungry, no two at once; what they do about it is watched
local function parch(run, s)
    run.need, s.asked, s.drank, s.ate, s.fed = {}, 0, 0, 0, 0
    for _, u in ipairs(dfhack.units.getCitizens(true, true)) do
        if u.military.squad_id == -1 and in_box(run.box, at(u)) and try(function() return dfhack.units.isBaby(u) or dfhack.units.isBloodsucker(u) end) ~= true then
            local c, k = u.counters2, s.asked % 5 * SPREAD
            c.thirst_timer, c.hunger_timer = math.max(c.thirst_timer, THIRST + k), math.max(c.hunger_timer, HUNGER + k)
            run.need[u.id] = {thirst = c.thirst_timer, hunger = c.hunger_timer}
            s.asked = s.asked + 1
        end
    end
end
local function fed(run, s)
    s.thirst_max = 0
    for id, r in pairs(run.need) do
        local u = df.unit.find(id)
        if u and not dfhack.units.isDead(u) then
            local c, home = u.counters2, in_box(run.box, at(u))
            if not r.drank and c.thirst_timer < r.thirst - 5000 then r.drank = true; if home then r.d, s.drank = true, s.drank + 1 end end
            if not r.ate and c.hunger_timer < r.hunger - 5000 then r.ate = true; if home then r.e, s.ate = true, s.ate + 1 end end
            if r.d and r.e and not r.fed then r.fed, s.fed = true, s.fed + 1 end
            if home then s.thirst_max = math.max(s.thirst_max, c.thirst_timer) end
        end
    end
end
-- who should hide and is not in the hall, by what they are at: {['EatFood'] = 2, ...}
local function late(box)
    local n = {}
    for _, u in ipairs(dfhack.units.getCitizens(true, true)) do
        if u.military.squad_id == -1 and not in_box(box, at(u)) then
            local k = try(function() return df.job_type[u.job.current_job.job_type] end) or 'no job'
            n[k] = (n[k] or 0) + 1
        end
    end
    return n
end

-- (0.116, fourth round) with the beast gone the refuge empties: who was in is judged as it was then
local function gone(s, t) s.gone_at, s.inside_gone, s.hiders_gone = t, s.inside, s.hiders end

function look_refuge(run, s)
    local t = now()
    local dt = t - (run.looked or run.start)
    local box, w = note_bridges(s, 'refuge', run.T, s.inside_at ~= nil)
    w = w or {}
    -- the stores and who is in, once a day
    if #s.days < 14 and t >= run.start + #s.days * DAY then
        table.insert(s.days, {tick = t, drink = w.drink, want_drink = w.want_drink, meals = w.meals, want_meals = w.want_meals,
                              inside = w.inside, hiders = w.hiders, up = w.up == true, empty = w.empty})
    end
    if s.gone_at then
        -- (0.117) another danger inside keeps it up rightly
        if s.up and try(function()
            for _, v in ipairs(reqscript('ai-defence-works').GAME.dangers()) do if v.inside then return true end end
        end) then s.other_at = t end
        return
    end
    s.down_from = s.inside_at and not s.up and (s.down_from or (s.up_at and t or s.inside_at)) or nil
    -- (0.116) the most who were in at once with the beast about; and the shelter drawn wider than the hall while it is the pick
    if s.sent_at and not s.up_at then
        if (s.inside or 0) > (s.in_most or 0) then s.in_most, s.in_most_at, s.in_most_of = s.inside, t, s.hiders end
        if box and not s.wide_at then
            local n = tonumber((try(function() return reqscript('ai-util').site_get('ai-overseer/shelter-drawn', {}) end) or {}).tiles)
            if n and n > 2 * (box.x2 - box.x1 + 1) * (box.y2 - box.y1 + 1) then s.wide_at, s.wide = t, n end
        end
    end
    local foe = beast_now(run, s)
    if not foe then gone(s, t); s.killed = true return end
    if s.sent_at and not s.inside_at then
        local n = s.hiders or 0
        if box and (s.inside or 0) >= 0.8 * n and n > 0 or t - s.sent_at >= HIDE_MAX then
            local p = inside_spot(run.mouth, run.box, run.T)
            if not p or not dfhack.units.teleport(foe, xyz2pos(p.x, p.y, p.z)) then error('it could not be set down inside') end
            s.hid, s.hid_of, s.late = s.inside, s.hiders, late(run.box)      -- (0.116e: of how many THEN)
            s.inside_at, s.drink, s.meals = t, w.drink, w.meals
            parch(run, s)
            return
        end
    elseif s.inside_at then
        s.up_ticks = s.up_ticks + (s.up and dt or 0)
        if w.in_use ~= true and not s.left_at then s.left_at = t end
        s.drink_end, s.meals_end = w.drink, w.meals
        fed(run, s)
        if s.up_at and t - s.up_at >= KEEP or not s.up_at and t - s.inside_at >= UP_MAX + (s.waited or 0) then
            vanish(foe)
            gone(s, t)
            s.taken_off = true
            return
        end
    end
    keep_off(run, s, foe, dt)
end

local BEASTS = {'MINOTAUR', 'ETTIN', 'CYCLOPS', 'GIANT'}
local function refuge(a, dry, T)
    local why = clear_map(T)
    if why then return reject(why) end
    local w = works_of('refuge')[1]
    if not w or not w.box or not w.mouth then return reject('there is no refuge') end
    local spot, no = T.near_spot('gate')
    if not spot then return reject(no) end
    local race
    for _, id in ipairs(a.race and {a.race} or BEASTS) do
        for _, c in ipairs(df.global.world.raws.creatures.all) do if c.creature_id == id then race = race or id end end
    end
    if not race then return reject('no such creature in this world\'s raws') end
    if dry then return {ok = true, dry_run = true, race = race, spot = spot} end
    local r = T.put_beast(race, spot, {})
    if not r.ok then return r end
    local run = begin('refuge', {kind = 'refuge', beasts = 1, moved = 0, up_ticks = 0, days = {}}, BEAT, look_refuge, T)
    run.beast, run.race, run.spot, run.mouth, run.box = r.units[1], race, spot, w.mouth, w.box
    return r
end

-- the way left open: when, who came to its bridge, who past it. True: seen long enough
WAY_HOLD, WAY_MAX = 2 * 1200, 4 * 1200
function note_way(s, w, liv, ids, t)
    local W = reqscript('ai-siege-way')
    local open = w ~= nil and w.way ~= nil and w.way.open == true
    if open and not s.way_at then s.way_at = t end
    if open and w.up ~= true then s.bridge_down = s.bridge_down or t end
    if not open and s.way_open then s.way_shut_at, s.way_why = t, w and w.way and w.way.why end
    if not open and w and w.way then s.way_not = w.way.why end
    s.way_open, s.way_n = open, w and w.way and w.way.n
    local before, past, G = 0, 0, reqscript('ai-gates')
    -- (one past the bridge is why the gate shuts at once: looked for after that too, the ground before the bridge left out)
    local okf, front = pcall(W.fronts)
    for _, u in ipairs(liv) do
        local x, y, z = u.pos.x, u.pos.y, u.pos.z
        if W.between(x, y, z) then before = before + 1
        elseif (open or s.way_at and okf and not front[('%d,%d,%d'):format(x, y, z)]) and G.inside_fort(at(u)) == true then past = past + 1 end
    end
    s.before_most, s.past_most = math.max(s.before_most or 0, before), math.max(s.past_most or 0, past)
    if past > 0 then s.past_at = s.past_at or t end
    -- nobody of the fort's own before the bridge while it is theirs
    local okc = pcall(function()
        for _, u in ipairs(dfhack.units.getCitizens(true, true)) do
            if not s.own_at and W.between(u.pos.x, u.pos.y, u.pos.z) then s.own_at, s.own_id = t, u.id end
        end
    end)
    if open and not okc then s.own_unread = true end
    -- caught: anywhere; caught_way: on the ground before the bridge, by where the cage first stood
    s.caught, s.cages = 0, s.cages or {}
    for _, id in ipairs(ids) do
        local u = df.unit.find(id)
        if u and u.flags1.caged then
            s.caught = s.caught + 1
            if not s.cages[tostring(id)] then
                s.cages[tostring(id)] = true
                if s.way_at and okf and front[('%d,%d,%d'):format(u.pos.x, u.pos.y, u.pos.z)] then s.caught_way = (s.caught_way or 0) + 1 end
            end
        end
    end
    return s.way_at ~= nil and t - s.way_at >= WAY_HOLD or s.way_at == nil and s.shut_at ~= nil and t - s.shut_at >= WAY_MAX
end

local function line(a, dry, T)
    local n = count_of(a.count, 5, 10)
    if not n then return reject('line: count 1-10') end
    local why = clear_map(T)
    if why then return reject(why) end
    if #works_of('line') == 0 then return reject('there is no second line') end
    local r = T.goblins({count = n}, dry)
    if not r.ok or dry then return r end
    local way = a.way == true                       -- (0.114) and the way left open to them as far as its bridge
    begin('line', {kind = way and 'way' or 'line', came = #r.units}, BEAT, function(run, s)
        local _, w = note_bridges(s, 'line', run.T, true)
        local t, liv = now(), living(r.units)
        if way and note_way(s, w, liv, r.units, t) and not s.gone_at then       -- (once: the bridge's time down counts from it)
            local E = reqscript('exterminate')
            for _, u in ipairs(liv) do E.killUnit(u, E.killMethod.DISINTEGRATE) end
            s.gone_at, s.taken_off = t, true
            return
        end
        if surface(run.T) == 'shut' and not s.shut_at then s.shut_at = t end
        if #liv == 0 then s.gone_at = s.gone_at or t return end
        if not way and s.up_at and t - s.up_at >= HOLD or s.shut_at and t - s.shut_at >= (way and 2 * WAY_MAX or UP_MAX) then
            local E = reqscript('exterminate')
            for _, u in ipairs(liv) do E.killUnit(u, E.killMethod.DISINTEGRATE) end
            s.gone_at, s.taken_off = t, true
        end
    end, T)
    return r
end

-- --- the water reserve ----------------------------------------------------------------------------------------------

BEAST_OFF, BEAST_NEAR = 60, 15      -- tiles from the plug: set down about there; so near the gate has to be shut
BEAST_TICKS = 3 * 1200              -- so long about, then taken off (or half a day after the gate was seen shut to it)

local function flow(x, y, z)
    local f = dfhack.maps.getTileFlags(x, y, z)
    return f and f.flow_size or 0
end

-- its tiles by the plan: the room, the two columns over it, the well's room; nil: no plan
local function reserve_tiles()
    local p = lake().load_state().plan
    if not p then return nil end
    local o = {p = p, zb = p.zb or p.zr, room = {}, up = {}}
    local h = lake().HALF or 2
    for x = p.x - h, p.x + h do for y = p.y - h, p.y + h do table.insert(o.room, {x = x, y = y, z = o.zb}) end end
    for z = p.zr + 1, p.zw do
        table.insert(o.up, {x = p.x, y = p.y, z = z})
        table.insert(o.up, {x = p.stair.x, y = p.stair.y, z = z})
    end
    for x = p.x - 1, p.x + 2 do for y = p.y - 1, p.y + 1 do table.insert(o.up, {x = x, y = y, z = p.zw}) end end
    return o
end

-- a race of great beasts: one that swims before one that walks; breaks: one that breaks buildings too
local function water_race(breaks)
    local best, rank
    for _, r in ipairs(reqscript('ai-beast-invite').beast_races()) do
        local c = df.global.world.raws.creatures.all[r.index]
        local swims, destroys = true, true
        for _, cs in ipairs(c.caste) do
            swims = swims and (cs.flags.CAN_SWIM_INNATE or cs.flags.CAN_SWIM) and true or false
            destroys = destroys and cs.misc.buildingdestroyer >= 2
        end
        local n = (swims and 2 or 0) + ((not breaks or destroys) and 4 or 0) + (r.flier and 0 or 1)
        if not rank or n > rank then best, rank = {id = r.id, swims = swims, breaks = destroys}, n end
    end
    return best
end

-- dry cavern floor r1..r2 tiles from the lake's water, on no ground of the fort's own; the farthest first
local function shore_spot(p, r1, r2, T)
    local SP, ig = reqscript('ai-spawn'), T.interior_group()
    for r = r2, r1, -1 do
        for dx = -r, r do
            for dy = -r, r, math.abs(dx) == r and 1 or 2 * r do
                for dz = 0, 3 do
                    local q = {x = p.water.x + dx, y = p.water.y + dy, z = p.zr + dz}
                    if SP.standable(q.x, q.y, q.z, false) and T.outside(q) == false then
                        local g = T.group(q)
                        if g and g > 0 and g ~= ig then return q end
                    end
                end
            end
        end
    end
end

local function put_by_lake(p, breaks, r1, r2, T)
    local race = water_race(breaks)
    if not race then error('no FORGOTTEN_BEAST in this world\'s raws') end
    local spot = shore_spot(p, r1, r2, T)
    if not spot then error(('no dry cavern floor %d-%d tiles from the lake\'s plug'):format(r1, r2)) end
    local r = T.put_beast(race.id, spot, {})
    if not r.ok then error(tostring(r.error)) end
    return r.units[1], race, spot
end


-- what every scene of the reserve writes down at a look
local function note_reserve(s)
    local r = lake().report()
    local t = now()
    local st = r.stage or (r.searching and 'search') or 'none'
    if s.stage ~= st then
        s.stage = st
        table.insert(s.stages, {stage = st, at = t})
        while #s.stages > 60 do table.remove(s.stages, 2) end
    end
    s.gate, s.depth, s.sealed, s.well, s.held, s.none, s.below = r.gate, r.depth, r.sealed, r.well_built, r.held, r.none, r.below
    s.most = math.max(s.most or 0, r.depth or 0)
    if r.unwatched then s.unwatched_at = s.unwatched_at or t end
    if r.wet and r.wet > 0 then s.wet_ticks = (s.wet_ticks or 0) + SLOW end
    local o = reserve_tiles()
    if o then
        for _, c in ipairs(o.up) do
            if flow(c.x, c.y, c.z) > 0 and not s.high_at then s.high_at, s.high = t, ('x%d y%d z%d'):format(c.x, c.y, c.z) end
        end
    end
    if st == 'done' and r.sealed ~= false and not s.done_at then s.done_at = t end
    return r, o, t
end

local function reserve(a, dry, T)
    local beasts = type(a.beasts) == 'table' and a.beasts or {}
    for _, b in ipairs(beasts) do if b ~= 'filling' and b ~= 'wall' then return reject('reserve: beasts are filling, wall') end end
    if not lake_row() then return reject('the reserve could not be read') end
    if dry then return {ok = true, dry_run = true, what = 'reserve'} end
    local scene = {stages = {}, beasts = {}}
    begin('reserve', scene, SLOW, function(run, s)
        local r, o, t = note_reserve(s)
        local b = s.beasts[#s.beasts]
        if b and not b.gone_at then
            local u = living({b.id})[1]
            if not u then b.gone_at = t
            else
                local d = dist(at(u), {x = o.p.water.x, y = o.p.water.y, z = o.p.zr})
                b.near = math.min(b.near or 999, d)
                if r.gate == 'shut' then b.shut_at = b.shut_at or t
                elseif d <= BEAST_NEAR and not b.open_near then b.open_near = d end
                if r.held then b.held = tostring(r.held) end
                if (r.below or 0) > 0 and t - b.at > 1200 then b.below_late = r.below end
                for _, c in ipairs(o.room) do if u.pos.x == c.x and u.pos.y == c.y and u.pos.z == c.z then b.inside = true end end
                if t - b.at >= BEAST_TICKS then vanish(u) b.gone_at, b.taken_off = t, true end
            end
        elseif #s.beasts < #beasts and s.stage == beasts[#s.beasts + 1] then
            local id, race, spot = put_by_lake(o.p, false, 45, BEAST_OFF, run.T)
            table.insert(s.beasts, {id = id, stage = s.stage, at = t, race = race.id, swims = race.swims, off = dist(spot, {x = o.p.water.x, y = o.p.water.y, z = o.p.zr})})
        end
    end, T)
    return {ok = true, what = 'reserve', units = {}, name = 'the water reserve' .. (#beasts > 0 and ', with a beast at its ' .. table.concat(beasts, ' and its ') or '')}
end

local function reserve_after(a, dry, T)
    if a.what ~= 'destroyer' and a.what ~= 'low' then return reject('reserve_after: what is destroyer or low') end
    local r0, o0 = lake_row(), try(reserve_tiles)
    if not r0 or not o0 or r0.stage ~= 'done' then return reject('the reserve does not stand yet') end
    if dry then return {ok = true, dry_run = true, what = a.what} end
    local scene, ids = {stages = {}, what = a.what}, {}
    if a.what == 'low' then
        for _, c in ipairs(o0.room) do
            local b = dfhack.maps.getTileBlock(c.x, c.y, c.z)
            b.designation[c.x % 16][c.y % 16].flow_size = 2
        end
        if flow(o0.room[1].x, o0.room[1].y, o0.zb) ~= 2 then return {ok = false, error = 'the room\'s water did not go down'} end
    else
        local id, race, spot = put_by_lake(o0.p, true, 2, 30, T)
        local u = df.unit.find(id)
        -- (into the lake itself: units are set down on dry ground only)
        scene.in_lake = race.swims and try(dfhack.units.teleport, u, xyz2pos(o0.p.water.x, o0.p.water.y, o0.p.zr)) == true or false
        scene.race, scene.swims, scene.breaks, scene.spot = race.id, race.swims, race.breaks, spot
        ids = {id}
    end
    begin('reserve_after', scene, SLOW, function(run, s)
        local r, o, t = note_reserve(s)
        if r.depth and r.depth < 3 then s.dry_ticks = (s.dry_ticks or 0) + SLOW end
        if r.well_built == false then s.no_well_at = s.no_well_at or t end
        if a.what == 'low' then
            if s.stage ~= 'done' then s.left_done = true s.done_at = nil
            elseif not s.left_done then s.done_at = nil end
            return
        end
        s.done_at = nil
        local u = living(ids)[1]
        if not u then s.gone_at = s.gone_at or t return end
        for _, list in ipairs({o.room, o.up}) do
            for _, c in ipairs(list) do if u.pos.x == c.x and u.pos.y == c.y and u.pos.z == c.z then s.inside_at = s.inside_at or t end end
        end
        s.near = math.min(s.near or 999, dist(at(u), {x = o.p.gate.x, y = o.p.gate.y, z = o.p.zr}))
        if r.gate == 'none' and not s.gate_gone_at then s.gate_gone_at = t end
    end, T)
    return {ok = true, what = a.what, units = ids, name = a.what == 'low' and 'the reserve\'s room at 2/7' or scene.race .. ' in the reserve\'s lake'}
end

-- --- the way back's judge -----------------------------------------------------------------------------------------

-- What holds somebody or something in this fort now, by the game's own fields: no record of any version of the AI is
-- asked. Each part nil when it can't be read.
local function held(_, dry, T)
    local out = {ok = true, dry_run = dry or nil, units = {}}
    out.only_assigned = try(function()
        local l = {}
        for _, u in ipairs(dfhack.units.getCitizens(true, true)) do if u.flags4.only_do_assigned_jobs then table.insert(l, u.id) end end
        return l
    end)
    out.burrows = try(function()
        local n = {}
        for _, b in ipairs(df.global.plotinfo.burrows.list) do if #b.units > 0 then n[b.name ~= '' and b.name or ('burrow ' .. b.id)] = #b.units end end
        return n
    end)
    out.bridges_up = try(function()
        local l = {}
        for _, b in ipairs(df.global.world.buildings.other.BRIDGE) do if b.gate_flags.raised then table.insert(l, b.id) end end
        return l
    end)
    out.zones_asleep = try(function()
        local n = 0
        for _, z in ipairs(df.global.world.buildings.other.ANY_ZONE) do if z.spec_sub_flag.active == false then n = n + 1 end end
        return n
    end)
    out.forbidden = try(function()
        local n = 0
        for _, it in ipairs(df.global.world.items.other.IN_PLAY) do if it.flags.forbid and not it.flags.trader then n = n + 1 end end
        return n
    end)
    out.alarm = T.alarm_on()
    out.cut = try(cut, nil, T)
    out.citizens = #dfhack.units.getCitizens(true, true)
    return out
end

-- (0.115) READ ONLY: may a refuge or a second line stand in this fort, asked in the bench's first minute (scenario_gauntlet
-- check) by the AI's own search, dry. {stands} when one does; {rows = {{ok, searching, why}}} for a refuge, or a line behind `at`;
-- {ways = {{at, ai}}} for a line with no `at` (ai: no drawbridge there, so the AI's own rule may choose it; those first). One place an asking: the search keeps its place for one only, and goes on over several.
local function sites(a, _dry, T)
    if a.what ~= 'refuge' and a.what ~= 'line' then return reject('sites: what is refuge or line') end
    local D, G = reqscript('ai-defence-works'), T.gates()
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    local out = {ok = true, dry_run = true, what = 'sites', rows = {}, stands = #works_of(a.what) > 0}
    local function ask(spot, opts)
        local r = D.step(a.what, spot, opts, true)
        table.insert(out.rows, {ok = r.ok == true and not r.searching, searching = r.searching or r.waiting or nil,
                                why = not r.ok and tostring(r.error):sub(1, 200) or nil})
    end
    if out.stands then return out end
    if a.what == 'refuge' then
        local n = 0
        for _, u in ipairs(dfhack.units.getCitizens(true, true)) do if u.military.squad_id == -1 then n = n + 1 end end
        ask(nil, {n = math.max(20, n + 10)})
    elseif type(a.at) == 'string' then ask(a.at, {})
    else
        out.ways, out.ungated = {}, 0
        for _, e in ipairs(G.GATES.entrances or {}) do
            if e.kind ~= 'cavern' and (e.sealed == false or #(e.equipment or {}) == 0) then out.ungated = out.ungated + 1 end      -- (its gate may yet be built)
            if e.kind ~= 'cavern' and e.sealed ~= false and #(e.equipment or {}) > 0 then
                local ai = not e.deep_road
                for _, l in ipairs({e.equipment, e.outer or {}}) do for _, g in ipairs(l) do ai = ai and g.kind ~= 'bridge' end end
                table.insert(out.ways, ai and 1 or #out.ways + 1, {at = ('%d,%d,%d'):format(e.x, e.y, e.z), ai = ai})
            end
        end
    end
    return out
end

OPS = {sites = sites, shut_out = shut_out, breach = breach, refuge = refuge, line = line, held = held, reserve = reserve, reserve_after = reserve_after}

function stage(op, a, dry, T) return OPS[op](a, dry, T) end

function facts()
    if not S or S.start > now() then return nil end
    if S.alone then try(function() reqscript('ai-scenario-orders').go_on(S) end) end     -- (0.116) no overseer beside it
    return {op = S.op, ran = now() - S.start, start = S.start, scene = S.scene, error = S.error,
            broken = S.broken or now() - (S.looked or S.start) > (FAILS + 1) * S.beat or nil}
end
