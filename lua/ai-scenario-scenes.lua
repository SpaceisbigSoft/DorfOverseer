-- ai-scenario-scenes (0.111, package 2.5): scenes for what no game has shown yet (brain/scenario_scenes.py; docs/unseen.md).
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before it comes
-- here; no action of the bridge names it. T: that file's own readers and helpers.
--
-- stage(op, args, dry, T):
--   shut_out  {count = 5, out = 2}   the first game's fault (25 Dec) as a scene: every surface gate shut, `out` soldiers
--                 of one squad outside, `count` goblins FOE_MIN-FOE_MAX tiles from them, the rest of the army inside
--   breach    {count = 5}   goblins at the map's edge; once every surface gate is shut, a hole is opened beside none of them
--   refuge    {race}        a beast that breaks buildings, near an open gate; once those who hide are in the refuge (or after
--                 HIDE_MAX) it is set down inside the fort; HOLD ticks after the bridge is up it is taken off the map
--   line      {count = 5}   goblins at the map's edge; taken off once the second line's bridge has been up for HOLD ticks
--   held      {}            read only: what is held in this fort, by the game's own fields alone (the way back's judge)
-- facts()   the scene's own record, looked at every BEAT ticks: {op, ran, broken, error, scene = {...}}
-- bench()   {refuge = {state, stage, wait}, line = {...}}: is it built? (the bench waits for "ready")
--@ module = true
PART_VERSION = '0.110.0'

BEAT, SLOW = 25, 100
FAILS = 20                    -- so many looks in a row that broke: no more of them
FOE_MIN, FOE_MAX = 18, 28
HIDE_MAX = 1800               -- ticks for the walk to the refuge, from when it became the shelter
FAR_MIN = 27                  -- a danger inside is set down so far from the refuge's bridge (its watcher's LET_IN + 2)
HOLD = 600                    -- a bridge seen up this long is seen up
UP_MAX = 1800                 -- not up so long after it had to be: the danger is taken off all the same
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
function end_run() S = nil end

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

-- --- the first game's fault: two shut out, the army inside --------------------------------------------------

local function shut_out(a, dry, T)
    local n, k = count_of(a.count, 5, 10), count_of(a.out, 2, 4)
    if not n or not k then return reject('shut_out: count 1-10, out 1-4') end
    local why = clear_map(T)
    if why then return reject(why) end
    local G = T.gates()
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    if surface(T) ~= 'open' then return reject('no surface gate stands open, or one could not be read') end
    local list, ids = {}, {}
    local rows = {}
    for _, r in ipairs(T.entrances() or {}) do rows[r.id] = r end
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.kind ~= 'cavern' then
            if not rows[e.id] or e.sealed == false then return reject(('entrance %s can not be shut: nobody can be shut out'):format(tostring(e.id))) end
            table.insert(list, e)
            table.insert(ids, e.id)
        end
    end
    -- those inside, by squad: the smallest that has enough gives the two; somebody else must be left inside to come out
    local by, all = {}, 0
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local sq = u.military.squad_id
        if sq ~= -1 and dfhack.units.isAdult(u) and not u.flags1.has_mood and T.outside(u.pos) == false and T.group(u.pos) == T.interior_group() then
            by[sq] = by[sq] or {}
            table.insert(by[sq], u)
            all = all + 1
        end
    end
    local pick
    for sq, us in pairs(by) do
        if #us >= k and (not pick or #us < #by[pick] or #us == #by[pick] and sq < pick) then pick = sq end
    end
    if not pick or all - k < 3 then return reject(('%d soldier(s) inside: %d of one squad and three more are wanted'):format(all, k)) end
    local men = {table.unpack(by[pick], 1, k)}
    local spot, no = T.surface_spot()
    if not spot then return reject(no) end
    local foe_at = ring_spot(spot, FOE_MIN, FOE_MAX, T, true)
    if not foe_at then return reject(('no open ground %d-%d tiles from the two'):format(FOE_MIN, FOE_MAX)) end
    local tiles = reqscript('ai-spawn').spawn_tiles(spot, 3)
    if #tiles < k then return reject('no room outside for them') end
    local mids = {}
    for _, u in ipairs(men) do table.insert(mids, u.id) end
    if dry then return {ok = true, dry_run = true, men = mids, entrances = ids, spot = spot, foes_at = foe_at} end
    local bad = T.shut_all(G, list)
    if bad then
        pcall(G.gates_persist)
        return reject(('entrance %s did not shut: nobody was put out'):format(tostring(bad.id)))
    end
    for i, u in ipairs(men) do
        T.drop_job(u)
        local t = tiles[i]
        if not try(dfhack.units.teleport, u, xyz2pos(t.x, t.y, t.z)) or T.outside(u.pos) ~= true then
            T.open_all_of(G, list)
            return {ok = false, error = T.plain_name(u) .. ' could not be put outside'}
        end
    end
    pcall(G.gates_persist)
    local r = T.goblins({count = n, spot = foe_at}, false)
    if not r.ok then
        T.open_all_of(G, list)
        r.rejected = nil                                         -- (two are out: not asked again)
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
end

-- --- a wall opened from outside --------------------------------------------------------------------------------

local OPENABLE = {WALL = true}
local function shape(x, y, z)
    return try(function() return df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(x, y, z)].shape] end)
end

-- where one tile of rock parts the fort's floor from open ground: beside it (a floor), or under it (a stair)
function hole_site(T)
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
                    if g and g > 0 and g ~= ig then return {wall = w, out = o, inside = p, how = 'floor'} end
                end
            end
            if not under and SP.standable(x, y, z + 1, true) then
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

local function open_hole(h)
    local soil = try(function()
        local m = df.tiletype_material[df.tiletype.attrs[dfhack.maps.getTileType(h.wall.x, h.wall.y, h.wall.z)].material]
        return m == 'SOIL' or m:find('^GRASS') ~= nil
    end)
    if h.how == 'floor' then set_tile(h.wall, soil and 'SoilFloor1' or 'StoneFloor1')
    else
        set_tile(h.out, 'SoilStairD')
        set_tile(h.inside, 'StoneStairU')
    end
    df.global.world.reindex_pathfinding = true
    if shape(h.wall.x, h.wall.y, h.wall.z) == 'WALL' then error('the wall did not open') end
end

local function breach(a, dry, T)
    local n = count_of(a.count, 5, 10)
    if not n then return reject('breach: count 1-10') end
    local why = clear_map(T)
    if why then return reject(why) end
    if surface(T) == nil then return reject('no surface gate, or one could not be read') end
    local h, no = hole_site(T)
    if not h then return reject(no) end
    if dry then return {ok = true, dry_run = true, hole = h} end
    local r = T.goblins({count = n}, false)
    if not r.ok then return r end
    begin('breach', {how = h.how, x = h.wall.x, y = h.wall.y, z = h.wall.z}, BEAT, function(run, s)
        local liv = living(r.units)
        s.foes = #liv
        if #liv == 0 then s.over_at = s.over_at or now() end
        if not s.opened_at then
            -- (every gate shut a while, so that the fort's own watch has the ways in as they are)
            if #liv > 0 and surface(run.T) == 'shut' then
                s.shut_at = s.shut_at or now()
                if now() - s.shut_at >= 300 then open_hole(h) s.opened_at = now() end
            else s.shut_at = nil end
            return
        end
        local o = reqscript('ai-defence-breach').report()
        if o.open and not s.found_at and math.abs(o.open.z - h.wall.z) <= 1 and dist(o.open, h.wall) <= 8 then s.found_at = now() end
        for _, u in ipairs(liv) do
            if run.T.outside(u.pos) == false and not s.came_at then s.came_at = now() end
        end
        -- closed: rock or a built wall there again, or a gate that shuts it (the ways in no longer list it open)
        if shape(h.wall.x, h.wall.y, h.wall.z) == 'WALL' or shape(h.inside.x, h.inside.y, h.inside.z) == 'WALL' or s.found_at and o.mended
                and o.mended >= s.found_at then s.closed_at = s.closed_at or now() end
    end, T)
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
local KEPT = {}
function bench()
    local t = try(now)
    if not t then return {} end
    if KEPT.at and t >= KEPT.at and t - KEPT.at < SLOW then return KEPT.out end
    local out = {}
    for _, kind in ipairs({'refuge', 'line'}) do
        local best
        for _, w in ipairs(works_of(kind)) do
            local ready = w.state == 'ready' and w.linked == true and w.up == false
            local short = kind == 'refuge' and ready and ((w.drink or 0) < 2 * (w.hiders or 999) or (w.meals or 0) < (w.hiders or 999))
            local row = {state = ready and not short and 'ready' or 'building', stage = short and 'stores' or w.stage, wait = w.wait,
                         why = short and ('%s drink and %s meals for %s'):format(tostring(w.drink), tostring(w.meals), tostring(w.hiders)) or nil}
            if not best or row.state == 'ready' then best = row end
        end
        out[kind] = best or {state = 'none', stage = 'not begun'}
    end
    KEPT = {at = t, out = out}
    return out
end

-- (own people cut off) those in no box who do not stand in the walk area of most of them, the sky's own aside
local function cut(box, T)
    local by, most, n = {}, nil, 0
    local rows = {}
    for _, u in ipairs(dfhack.units.getCitizens(true, true)) do
        local p = at(u)
        if not (box and in_box(box, p)) then
            local g = T.group(p)
            if g and g > 0 then
                by[g] = (by[g] or 0) + 1
                if not most or by[g] > by[most] then most = g end
                table.insert(rows, {g = g, sky = T.outside(p) == true})
            end
        end
    end
    for _, r in ipairs(rows) do if r.g ~= most and not r.sky then n = n + 1 end end
    return n
end

-- what both scenes write down of the bridge(s): up, since when, down again, and who was cut off
local function note_bridges(s, kind, T, after)
    local up, box, sent, inside, hiders = false, nil, nil, nil, nil
    for _, w in ipairs(works_of(kind)) do
        up = up or w.up == true
        box, sent, inside, hiders = box or w.box, sent or w.in_use, inside or w.inside, hiders or w.hiders
    end
    local t = now()
    s.up, s.inside, s.hiders = up, inside, hiders
    if sent and not s.sent_at then s.sent_at = t end
    if up and after and not s.up_at then s.up_at = t end
    if s.gone_at and not up and not s.down_at then s.down_at = t end
    if up then s.down_at = nil end
    local n = cut(box, T)
    s.cut = n
    s.cut_most = math.max(s.cut_most or 0, n)
    s.cut_since = n > 0 and (s.cut_since or t) or nil
    s.cut_long = math.max(s.cut_long or 0, s.cut_since and t - s.cut_since or 0)
    return box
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
    local id = r.units[1]
    begin('refuge', {kind = 'refuge'}, BEAT, function(run, s)
        local box = note_bridges(s, 'refuge', run.T, s.inside_at ~= nil)
        local t, foe = now(), living({id})[1]
        if not foe then s.gone_at = s.gone_at or t return end
        if s.sent_at and not s.inside_at then
            local n = s.hiders or 0
            if box and (s.inside or 0) >= 0.8 * n and n > 0 or t - s.sent_at >= HIDE_MAX then
                s.hid = s.inside
                local p = inside_spot(w.mouth, w.box, run.T)
                if not p or not dfhack.units.teleport(foe, xyz2pos(p.x, p.y, p.z)) then error('it could not be set down inside') end
                s.inside_at = t
            end
        elseif s.inside_at and (s.up_at and t - s.up_at >= HOLD or t - s.inside_at >= UP_MAX) then
            reqscript('exterminate').killUnit(foe, reqscript('exterminate').killMethod.DISINTEGRATE)
            s.gone_at, s.taken_off = t, true
        end
    end, T)
    return r
end

local function line(a, dry, T)
    local n = count_of(a.count, 5, 10)
    if not n then return reject('line: count 1-10') end
    local why = clear_map(T)
    if why then return reject(why) end
    if #works_of('line') == 0 then return reject('there is no second line') end
    local r = T.goblins({count = n}, dry)
    if not r.ok or dry then return r end
    begin('line', {kind = 'line'}, BEAT, function(run, s)
        note_bridges(s, 'line', run.T, true)
        local t, liv = now(), living(r.units)
        if surface(run.T) == 'shut' and not s.shut_at then s.shut_at = t end
        if #liv == 0 then s.gone_at = s.gone_at or t return end
        if s.up_at and t - s.up_at >= HOLD or s.shut_at and t - s.shut_at >= UP_MAX then
            local E = reqscript('exterminate')
            for _, u in ipairs(liv) do E.killUnit(u, E.killMethod.DISINTEGRATE) end
            s.gone_at, s.taken_off = t, true
        end
    end, T)
    return r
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

OPS = {shut_out = shut_out, breach = breach, refuge = refuge, line = line, held = held}

function stage(op, a, dry, T) return OPS[op](a, dry, T) end

function facts()
    if not S or S.start > now() then return nil end
    return {op = S.op, ran = now() - S.start, start = S.start, scene = S.scene, error = S.error,
            broken = S.broken or now() - (S.looked or S.start) > (FAILS + 1) * S.beat or nil}
end
