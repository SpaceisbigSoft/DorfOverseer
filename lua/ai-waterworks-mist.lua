-- ai-waterworks-mist (0.109 u2): the mist work: river water falling beside a hall, for the dwarves who pass.
--
-- (r8) A part of ai-waterworks, not a script of its own: ai-waterworks.lua
-- loads it into its own environment, so every name here is
-- reqscript('ai-waterworks').name and the hooks and helpers defined there
-- (T, building, designate, load_state, ...) are in reach.
--
--   side view (zs: the river's level, z: the hall's; the fall is as high as the map makes it)
--   zs    river | plug | grate | A |   | B | feed ......... | fall |      A, B: floodgates, a lever each
--   ..                                                      | fall | rock
--         (the feed meets the shaft over a corner: no pressure passes a diagonal)
--   z     hall floor | openings | landing | openings | rock
--   z-1                | wells: dry, the water falls through; watched, for they fill first when the drain stops
--   z-2                | the wells' foot, one room, full | drain, full ....... | the map's edge, carved open
--
-- The rules it keeps (docs/study-water.md): two gates in series, each proven alone; the drain first, the
-- river last; the water falls a level free over the drain, so the drain runs full under pressure while the hall
-- stays dry; the drain is tried with twice the water that comes in; every opening in the hall floor is a
-- down stair (it lets water by and can be walked on, and is the way in for the diggers); a grate keeps
-- what swims in the river out.
-- The place, height, form and size come from the fort: a rock wall beside a much used floor near the
-- dwarves, the river's level, and the forms in the order the brain sends (its hall shape and size):
--   fall     one stream in a niche                 curtain  2-4 streams side by side
--   basin    a stream into a shallow pool          run      a stream, its water led off along the hall
-- Nothing is dug before ai-watersim has let the water run through the plan on the real tiles.
-- While it runs a watcher looks every MIST_BEAT ticks: water on the hall's floor, the chamber filling, a
-- citizen in deep water: both gates shut at once, no dwarf needed. It also counts who passes (the benefit).
-- This file: the settings, the hooks and the plan. The steps, the gates, the watcher and the report's row are in
-- ai-waterworks-mist-work.lua, loaded right after it.

if not WATERWORKS_PART_LOCALS then qerror('ai-waterworks-mist is a part of ai-waterworks; run ai-waterworks') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-waterworks-mist'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local OPEN, key, rock, N4, N8 = WATERWORKS_PART_LOCALS.OPEN, WATERWORKS_PART_LOCALS.key, WATERWORKS_PART_LOCALS.rock, WATERWORKS_PART_LOCALS.N4, WATERWORKS_PART_LOCALS.N8

MIST_FORMS = {'fall', 'curtain', 'basin', 'run'}
MIST_FALL_MIN, MIST_FALL_MAX = 2, 40    -- levels from the feed down to the hall's floor (mist: more than one)
MIST_NEAR = 26           -- the place this near the fort's middle
MIST_LEVELS = 4          -- the busiest levels looked at
MIST_FEED_MAX = 110      -- tiles
MIST_DRAIN_MAX = 150
MIST_SITES = 10          -- places tried for their feed and drain a call
MIST_SECONDS = 3         -- (only where the search is not spread over calls: ai-slices hunt)
MIST_SPARE = 2           -- the drain is tried with this many times the water that comes in
MIST_SPARE_LEAST = 4     -- ... and with this much a step at least: more than a corner lets by at best (half a full tile)
MIST_CHAMBER_MAX = 3     -- the wells under the openings no deeper than this in the trial
MIST_SPLASH = 12         -- a film on so many hall tiles at most is no flood (a real hall had one on 25: docs/study-water.md)
MIST_SPLASH_DEPTH = 2    -- ... no deeper than this
MIST_TEST_DAYS = 2       -- watched this long before it counts as done
MIST_BEAT = 25
MIST_REACH = 3           -- hall tiles this near the water count as passed by it
MIST_PASS_TICKS = 600    -- the same dwarf counts again after this long
MIST_KEY = 'ai_mist_watch'
local FALLS = {EMPTY = true, RAMP_TOP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, BROOK_TOP = true}
local HARD = {STONE = true, MINERAL = true, LAVA_STONE = true}

-- == Hooks (the tests swap these) ==

function map_size() local x, y = dfhack.maps.getTileSize(); return x, y end
function water_sim() return reqscript('ai-watersim') end
function remove_building(id) return pcall(function() dfhack.buildings.deconstruct(df.building.find(id)) end) end
-- a floodgate on its way ('opening', 'closing') or nil: it takes about 100 ticks, and `closed` tells the old state
function gate_moving(id)
    local ok, v = pcall(function()
        local f = df.building.find(id).gate_flags
        return f.closing and 'closing' or f.opening and 'opening' or nil
    end)
    return ok and v or nil
end
-- {{id, x, y, z}} of the citizens
function folk()
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(false)) do
        local x, y, z = dfhack.units.getPosition(u)
        if x then table.insert(out, {id = u.id, x = x, y = y, z = z}) end
    end
    return out
end
-- the tiles that hold mist now: {["x,y,z"] = true}
function mist_tiles()
    local out = {}
    for _, f in ipairs(df.global.flows) do
        if f.type == df.flow_type.Mist and f.density > 0 then out[key(f.pos.x, f.pos.y, f.pos.z)] = true end
    end
    return out
end
-- citizens who thought of a waterfall in the last 28 days
function waterfall_thoughts()
    local n, since = 0, now() - 28 * DAY
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        pcall(function()
            for _, em in ipairs(u.status.current_soul.personality.emotions) do
                if em.thought == df.unit_thought_type.Waterfall and em.year * 403200 + em.year_tick >= since then n = n + 1 return end
            end
        end)
    end
    return n
end

-- a tile read once while a place is looked for (thousands of looks at the same ones)
local TILE_CACHE
local function Tc(x, y, z)
    if not TILE_CACHE then return T(x, y, z) end
    local k = x + y * 4096 + z * 16777216
    local t = TILE_CACHE[k]
    if t == nil then t = T(x, y, z) or false; TILE_CACHE[k] = t end
    return t or nil
end

-- (0.109 w2) out of time? A search spread over several calls (ai-slices hunt) pauses there instead, and never is.
local function clock_or(breath, seconds)
    if breath then return function(long) breath(long) return false end end
    local stop = os.clock() + seconds
    return function() return os.clock() > stop end
end

-- == The forms ==

-- cells by {u, v}: u along the wall, v into the rock (1 beside the hall). F the landing under a stream,
-- D an opening over the chamber, W wet floor. pit: where the chamber drops to the drain.
function mist_form(name, size)
    local f = {name = name, cells = {}, V = 3}
    local function put(u, v, k) table.insert(f.cells, {u = u, v = v, k = k}) end
    size = math.max(1, math.min(3, math.tointeger(size) or 1))
    if name == 'basin' then
        f.U, f.V, f.pit = 5, 5, {u = 5, v = 5}
        for u = 1, 5 do for v = 1, 5 do
            put(u, v, u == 3 and v == 3 and 'F' or (u >= 2 and u <= 4 and v >= 2 and v <= 4) and 'W' or 'D')
        end end
        return f
    end
    local n = name == 'curtain' and size + 1 or 1
    f.U = n + 2
    for u = 1, f.U do for v = 1, 3 do put(u, v, v == 2 and u > 1 and u < f.U and 'F' or 'D') end end
    f.pit = {u = f.U, v = 3}
    if name == 'run' then
        local far = 3 + 2 + 2 * size
        for u = 4, far do put(u, 1, 'D') end
        f.U, f.pit = far, {u = far, v = 1}
    end
    return f
end

-- == The way through the rock ==

-- a dug tile's rock: solid, closed round it but for the work's own tiles, closed over it, nothing wet near
-- (its tiles read once a search: Tc)
local function whole_rock(x, y, z, own)
    if not rock(Tc(x, y, z)) or dig_guard_why(x, y, z) then return false end
    for _, d in ipairs(N8) do
        local nx, ny = x + d[1], y + d[2]
        if not (own and own[key(nx, ny, z)]) then
            local t = Tc(nx, ny, z)
            if t and (t.shape ~= 'WALL' or t.liquid or t.aquifer) then return false end
        end
    end
    local up, down = Tc(x, y, z + 1), Tc(x, y, z - 1)
    if not up or FALLS[up.shape] or up.liquid or up.aquifer or (down and down.liquid) then return false end
    return true
end

-- The shortest way from a tile over tiles that pass ok(x, y), to the first that is_goal(x, y); h: a guess that
-- is never too long. {tiles, the first one left out}, or nil; and true when the time ran out (late() says so).
function mist_route(from, ok, is_goal, h, most, late)
    local S = 4096
    local g, prev, buckets, f = {[from.x + from.y * S] = 0}, {}, {}, h(from.x, from.y)
    buckets[f] = {{from.x, from.y}}
    local n = 0
    while f <= most do
        local b = buckets[f]
        local c = b and table.remove(b)
        if not c then f = f + 1 else
            local ck = c[1] + c[2] * S
            if g[ck] + h(c[1], c[2]) == f and not (prev[-ck - 1]) then
                prev[-ck - 1] = true
                if is_goal(c[1], c[2]) then
                    local out = {}
                    while ck do
                        table.insert(out, 1, {x = ck % S, y = ck // S})
                        ck = prev[ck]
                    end
                    table.remove(out, 1)
                    return out
                end
                n = n + 1
                if late and n % 4 == 0 and late() then return nil, true end
                for _, d in ipairs(N4) do
                    local x, y = c[1] + d[1], c[2] + d[2]
                    local k = x + y * S
                    if (g[k] == nil or g[k] > g[ck] + 1) and ok(x, y) then
                        g[k], prev[k] = g[ck] + 1, ck
                        local nf = g[k] + h(x, y)
                        buckets[nf] = buckets[nf] or {}
                        table.insert(buckets[nf], {x, y})
                    end
                end
            end
        end
    end
    return nil
end

local function once_each(f)
    local seen = {}
    return function(x, y)
        local k = x + y * 4096
        if seen[k] == nil then seen[k] = f(x, y) and true or false end
        return seen[k]
    end
end

-- the plug's tile: it touches the river, but it must be let be dug, with nothing open or wet over it, nor wet under it
local function plug_rock(x, y, z)
    local up, down = Tc(x, y, z + 1), Tc(x, y, z - 1)
    return rock(Tc(x, y, z)) and not dig_guard_why(x, y, z) and up ~= nil and not (FALLS[up.shape] or up.liquid or up.aquifer)
        and not (down and down.liquid)
end

-- Where the river can be let in: {water = {x, y, z}, line = 6 tiles straight away from it}: the plug, the
-- grate, gate A, a tile, gate B, a tile. By level.
local function river_inlets(breath)
    local w, out, seen = water_survey(), {}, {}
    if not w then return nil, 'no water survey yet' end
    local near = {}
    for _, b in ipairs(w.bodies or {}) do if b.kind == 'river' and b.nearest then table.insert(near, b.nearest) end end
    for _, b in ipairs(w.waters or {}) do if b.flow == 'flowing' and b.nearest then table.insert(near, b.nearest) end end
    if #near == 0 then return nil, 'no river or brook on the map: only running water is let fall (a pool or a cistern would run dry)' end
    for _, n in ipairs(near) do
        for x = n.x - 14, n.x + 14 do for y = n.y - 14, n.y + 14 do
            if breath then breath() end
            local t = not seen[key(x, y, n.z)] and Tc(x, y, n.z)
            seen[key(x, y, n.z)] = true
            if t and t.liquid and not t.magma and not t.salt and (t.material == 'RIVER' or t.material == 'BROOK') then
                for _, d in ipairs(N4) do
                    local line, good = {}, plug_rock(x + d[1], y + d[2], n.z)
                    for i = 1, 6 do
                        if not good then break end
                        local lx, ly = x + d[1] * i, y + d[2] * i
                        if i > 1 and not whole_rock(lx, ly, n.z) then good = false end
                        line[i] = {x = lx, y = ly, z = n.z}
                    end
                    if good then
                        out[n.z] = out[n.z] or {}
                        table.insert(out[n.z], {water = {x = x, y = y, z = n.z}, line = line})
                    end
                end
            end
        end end
    end
    if next(out) == nil then return nil, 'no whole rock beside the river to let it in through' end
    return out
end

-- == The place ==

local function hall_floor(t)
    return t ~= nil and t.shape == 'FLOOR' and not t.outside and not t.liquid and not t.building and not t.designated
        and not t.feature
end

local function at_uv(s, u, v)
    return {x = s.x + s.d[1] * v + s.p[1] * (u - s.c), y = s.y + s.d[2] * v + s.p[2] * (u - s.c), z = s.z}
end

-- why this form does not fit beside hall tile s = {x, y, z, d, p, c}, or nil
local function form_fault(f, s)
    local own, used = {}, {}
    for _, q in ipairs(f.cells) do
        local c = at_uv(s, q.u, q.v)
        own[key(c.x, c.y, c.z)], used[#used + 1] = true, c
    end
    for u = 0, f.U + 1 do
        for v = -1, 0 do
            local c = at_uv(s, u, v)
            local t = Tc(c.x, c.y, c.z)
            if u >= 1 and u <= f.U then
                if not hall_floor(t) then return 'the hall is too narrow there' end
            elseif not t or FALLS[t.shape] then return 'an opening in the hall\'s floor beside it' end
            own[key(c.x, c.y, c.z)] = true
        end
    end
    for _, c in ipairs(used) do
        if not whole_rock(c.x, c.y, c.z, own) then return 'no whole rock beside the hall' end
        if not rock(Tc(c.x, c.y, c.z + 1)) or not whole_rock(c.x, c.y, c.z - 1) or not whole_rock(c.x, c.y, c.z - 2) then
            return 'no whole rock under or over it'
        end
    end
end

-- The plan's tiles from the place, the feed (from the intake to the fall) and the drain (from the pit to the edge)
local function mist_tiles_of(f, s, inlet, feed, drain, edge)
    local p = {kind = 'mist', form = f.name, dig = {}, builds = {}, tiles = {}, wet = {}, channels = {}, stops = {}, phases = {},
               falls = {}, landing = {}, chamber = {}, guard = {}, zone = {}, fall = inlet.water.z - s.z, src = inlet.water,
               feed_tiles = #inlet.line + #feed, drain_tiles = #drain, site = {x = s.x, y = s.y, z = s.z}}
    local function wet(c) local q = {x = c.x, y = c.y, z = c.z}; table.insert(p.wet, q); table.insert(p.tiles, q) end
    local function phase(name) local l = {name = name, cells = {}}; table.insert(p.phases, l); return l.cells end
    local function dig(l, c, text) table.insert(l, {x = c.x, y = c.y, z = c.z, text = text}); wet(c) end
    local z, zs = s.z, inlet.water.z
    local l = phase('the niche and the wells under its openings')
    local streams = {}
    for _, q in ipairs(f.cells) do
        local c = at_uv(s, q.u, q.v)
        dig(l, c, q.k == 'F' and 'u' or q.k == 'D' and 'j' or 'd')
        if q.k == 'F' then table.insert(streams, c); table.insert(p.landing, c)
        elseif q.k == 'D' then
            local b = {x = c.x, y = c.y, z = z - 1}
            dig(l, b, 'i')
            dig(l, {x = c.x, y = c.y, z = z - 2}, 'u')
            table.insert(p.chamber, b)
        end
    end
    local function runs(tiles, name)
        for i = 1, #tiles, dig_segment() do
            local seg = phase(name)
            for j = i, math.min(#tiles, i + dig_segment() - 1) do dig(seg, tiles[j], 'd') end
        end
    end
    for _, c in ipairs(drain) do c.z = z - 2 end
    runs(drain, 'the drain')
    wet(edge)
    table.insert(phase('the map\'s edge, smoothed'), {x = edge.x, y = edge.y, z = edge.z, text = 's'})
    table.insert(phase('the map\'s edge, carved open'), {x = edge.x, y = edge.y, z = edge.z, text = 'F'})
    p.edge = edge
    l = phase('the fall\'s shaft')
    for _, c in ipairs(streams) do
        for zz = z + 1, zs do
            dig(l, {x = c.x, y = c.y, z = zz}, zz == zs and 'j' or 'i')
            table.insert(p.falls, {x = c.x, y = c.y, z = zz})
        end
    end
    local way = {}                              -- from the fall out to the river; the plug is left standing
    for i = #feed, 1, -1 do table.insert(way, {x = feed[i].x, y = feed[i].y, z = zs}) end
    for i = 6, 2, -1 do table.insert(way, inlet.line[i]) end
    p.feed_end = {x = way[1].x, y = way[1].y, z = zs}
    runs(way, 'the feed')
    local t = inlet.line
    p.plug = {x = t[1].x, y = t[1].y, z = zs, text = 'd'}
    wet(p.plug)
    p.grate, p.gate2, p.between, p.gate = t[2], t[3], t[4], t[5]
    p.upstream = {t[2], t[3], t[4]}
    p.builds = {{x = t[2].x, y = t[2].y, z = zs, text = 'W', kind = 'GrateWall'}, {x = t[3].x, y = t[3].y, z = zs, text = 'x', kind = 'Floodgate'}}
    for u = 0, f.U + 1 do
        local c = at_uv(s, u, 0)
        p.stops[key(c.x, c.y, c.z)] = true
        if OPEN[(Tc(c.x, c.y, c.z) or {}).shape] then table.insert(p.guard, c) end
    end
    local wet_at = {}
    for _, c in ipairs(p.tiles) do wet_at[key(c.x, c.y, c.z)] = true end
    for _, c in ipairs(p.landing) do
        for dx = -MIST_REACH - 1, MIST_REACH + 1 do for dy = -MIST_REACH - 1, MIST_REACH + 1 do
            local k = key(c.x + dx, c.y + dy, z)
            if not wet_at[k] and hall_floor(Tc(c.x + dx, c.y + dy, z)) then
                wet_at[k] = true
                table.insert(p.zone, {x = c.x + dx, y = c.y + dy, z = z})
            end
        end end
    end
    p.dig = p.phases[1].cells
    p.test = {mode = 'mist', x = p.landing[1].x, y = p.landing[1].y, z = z}
    return p
end

-- == The trial: the water let run through the plan before it is dug ==

-- opts: shut = {tiles closed}, blocked = the drain's end closed, spare = n: so many times `inflow` let fall
function mist_run(p, o, breath)
    local W = water_sim()
    local kind, shut = {}, {}
    for _, c in ipairs(o.shut or {}) do shut[key(c.x, c.y, c.z)] = true end
    for _, c in ipairs(p.tiles) do kind[key(c.x, c.y, c.z)] = W.FLOOR end
    for _, ph in ipairs(p.phases) do for _, c in ipairs(ph.cells) do
        if c.text == 'j' or c.text == 'i' then kind[key(c.x, c.y, c.z)] = W.FALL end
    end end
    local ek = key(p.edge.x, p.edge.y, p.edge.z)
    local out = {spilt = nil}
    local sources = {{x = p.src.x, y = p.src.y, z = p.src.z, top = p.src.z}}
    if o.spare then
        sources = {}
        local n = 0
        for _, c in ipairs(p.falls) do if c.z == p.src.z then n = n + 1 end end
        for _, c in ipairs(p.falls) do
            if c.z == p.src.z then table.insert(sources, {x = c.x, y = c.y, z = c.z - 1, top = c.z - 1, rate = o.spare / n}) end
        end
    end
    local sk = key(p.src.x, p.src.y, p.src.z)
    local s = W.new{sources = sources, seed = 7, pause = breath and function() breath(true) end, tile = function(x, y, z)
        local k = key(x, y, z)
        if shut[k] then return W.SOLID end
        if k == sk then return W.FLOOR end
        if kind[k] then return kind[k], 0, k == ek and not o.blocked end
        local t = Tc(x, y, z)
        -- (what is wet already is left out: the river beyond the intake)
        if not t or t.liquid or t.shape == 'WALL' or not (OPEN[t.shape] or t.shape == 'FORTIFICATION') then return W.SOLID end
        return FALLS[t.shape] and W.FALL or W.FLOOR
    end}
    local from_river = {[sk] = true}
    local function spilt()
        local n, deepest, at = 0, 0, nil
        for i = #s.list, 1, -1 do
            local x, y, z = W.at(s.list[i])
            local k = key(x, y, z)
            local v = s.d[s.list[i]]
            if v > 0 and not kind[k] and not from_river[k] then
                n = n + 1
                if v > deepest then deepest, at = v, {x = x, y = y, z = z} end
            end
        end
        out.splash = math.max(out.splash or 0, n)
        if deepest > MIST_SPLASH_DEPTH or n > MIST_SPLASH then return at end
    end
    s:run(o.steps, function(q) if q.steps % 8 == 0 then out.spilt = spilt() end return out.spilt ~= nil end)
    out.steps = s.steps
    if out.spilt then return out end
    local r = s:settle(200)
    out.spilt = spilt()
    out.inflow, out.outflow = r.inflow, r.outflow
    local function most(list) local m = 0; for _, c in ipairs(list) do m = math.max(m, r.mean[W.key(c.x, c.y, c.z)] or 0) end return m end
    out.landing, out.chamber = most(p.landing), most(p.chamber)
    local drained = 0
    for _, c in ipairs(p.phases[1].cells) do if c.text ~= 'u' and c.z == p.site.z then drained = math.max(drained, r.mean[W.key(c.x, c.y, c.z)] or 0) end end
    out.openings = drained
    return out
end

-- Why the plan is not safe, or nil and what the trial found
function mist_trial(p, breath)
    local steps = 500 + 6 * (p.feed_tiles + p.drain_tiles)
    local function r2(v) return math.floor((v or 0) * 100 + 0.5) / 100 end
    local function where(c) return (' at x%d y%d, elevation %d'):format(c.x, c.y, ez(c.z)) end
    local a = mist_run(p, {steps = steps}, breath)
    if a.spilt then return 'the trial: water would come out' .. where(a.spilt) end
    if a.inflow <= 0.02 or a.landing <= 0 then return 'the trial: no water would reach the fall' end
    if a.outflow < 0.9 * a.inflow then return 'the trial: the drain would not take what comes in' end
    if a.chamber > MIST_CHAMBER_MAX then return 'the trial: the water would stand under the hall\'s floor' end
    local spare = math.max(MIST_SPARE_LEAST, MIST_SPARE * a.inflow)
    local b = mist_run(p, {steps = steps, spare = spare}, breath)
    if b.spilt then return ('the trial: with %.1f a step instead of %.1f water would come out'):format(spare, a.inflow) .. where(b.spilt) end
    if b.inflow < 0.9 * spare or b.outflow < 0.9 * spare or b.chamber > MIST_CHAMBER_MAX then
        return ('the trial: the drain would not take %.1f a step (%.1f comes in)'):format(spare, a.inflow)
    end
    for i, g in ipairs({p.gate2, p.gate}) do
        local c = mist_run(p, {steps = 150, shut = {g}}, breath)
        if c.spilt or c.landing > 0 then return ('the trial: water gets past gate %s alone'):format(i == 1 and 'A' or 'B') end
    end
    local e = mist_run(p, {steps = steps, blocked = true}, breath)
    return nil, {inflow = r2(a.inflow), outflow = r2(a.outflow), landing = r2(a.landing), openings = r2(a.openings), splash = math.max(a.splash or 0, b.splash or 0), chamber = r2(a.chamber),
                 spare_in = r2(spare), spare_out = r2(b.outflow), spare_chamber = r2(b.chamber),
                 blocked_steps = e.spilt and e.steps or nil}
end

-- == The search ==

-- (0.109 w2) fn(breath) in slices (ai-slices hunt; whole without it), each tile read once. When it paused,
-- still(same, results...) is asked before they are taken: same(cells): that ground looks as the search saw it.
-- The hunt's state, then fn's results
function mist_hunt(name, asked, fn, still)
    local cache, far, own, own_far = {}, FAR, nil, nil         -- (this call's settings hold for the whole search)
    local function enter() own, TILE_CACHE, own_far, FAR = TILE_CACHE, cache, FAR, far end
    local function leave() TILE_CACHE, FAR = own, own_far end
    local ok, S = pcall(reqscript, 'ai-slices')
    if not ok or type(S) ~= 'table' or type(S.hunt) ~= 'function' then
        enter()
        local r = table.pack(pcall(fn))
        leave()
        if not r[1] then error(r[2], 0) end
        return 'done', table.unpack(r, 2, r.n)
    end
    local r = table.pack(S.hunt(name, {key = asked, now = now(), enter = enter, leave = leave,
        fn = function(breath) return cache, fn(breath) end,
        check = function(seen, ...)
            return still(function(cells)
                return S.same_ground(cells, function(x, y, z) return seen[x + y * 4096 + z * 16777216] end, T)
            end, ...)
        end}))
    if r[1] ~= 'done' then return r[1] end
    return 'done', table.unpack(r, 3, r.n)
end

local function lever_free(c)
    local t = T(c.x, c.y, c.z)
    return t ~= nil and t.shape == 'FLOOR' and not t.building and not t.liquid and not t.designated
end

-- opts: {forms = {names, the best first}, size = 1-3, seed}
-- plan | nil, why, later, looking: the search goes on (between the calls too): to be asked again soon
function plan_mist(opts)
    opts = opts or {}
    local asked = table.concat(opts.forms or {}, ' ') .. ('|%s|%s'):format(tostring(opts.size), tostring(opts.seed))
    local ok, state, p, why, later = pcall(mist_hunt, 'mist', asked, function(breath) return find_mist(opts, breath) end,
        function(same, q)
            return q == nil or same(q.tiles) and same(q.guard) and same(q.zone) and lever_free(q.lever) and lever_free(q.lever2)
                and path_check(q).ok
        end)
    if not ok then return nil, 'the search failed: ' .. tostring(state):sub(1, 160) end
    if state == 'looking' then return nil, 'the place for the fall is being looked for', true, true end
    if state == 'changed' then return nil, 'the ground changed while the fall\'s place was looked for', true end
    if state == 'late' then return nil, 'the search for the fall\'s place took too long' end
    return p, why, later
end

function find_mist(opts, breath)
    local cs = citizens() or {}
    if #cs == 0 then return nil, 'no citizens' end
    local inlets, no = river_inlets(breath)
    if not inlets then return nil, no end
    local MX, MY = map_size()
    local late_now = clock_or(breath, MIST_SECONDS)
    local per, xs, ys, levels = {}, 0, 0, {}
    for _, c in ipairs(cs) do per[c.z] = (per[c.z] or 0) + 1; xs, ys = xs + c.x, ys + c.y end
    local mx, my = xs // #cs, ys // #cs
    for z, n in pairs(per) do table.insert(levels, {z = z, n = n}) end
    table.sort(levels, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.z > b.z end)
    local groups = citizen_groups()
    local seed = math.tointeger(opts.seed) or 0
    local why, sites = 'no level of the fort lies 2 to ' .. MIST_FALL_MAX .. ' levels under the river', {}
    for i = 1, math.min(MIST_LEVELS, #levels) do
        local z = levels[i].z
        local under = false
        for zs in pairs(inlets) do if zs - z >= MIST_FALL_MIN and zs - z <= MIST_FALL_MAX then under = true end end
        if under then
            why = 'no whole rock wall beside a much used floor for the fall'
            for x = mx - MIST_NEAR, mx + MIST_NEAR do for y = my - MIST_NEAR, my + MIST_NEAR do
                if breath and breath() then groups = citizen_groups() end     -- (a dig meanwhile numbers them anew)
                if hall_floor(Tc(x, y, z)) and (next(groups) == nil or groups[walk_group(x, y, z)]) then
                    for di, d in ipairs(N4) do
                        if rock(Tc(x + d[1], y + d[2], z)) and hall_floor(Tc(x - d[1], y - d[2], z)) then
                            local room = 0
                            for a = -3, 3 do for b = 0, 3 do
                                if hall_floor(Tc(x - d[1] * b + d[2] * a, y - d[2] * b + d[1] * a, z)) then room = room + 1 end
                            end end
                            table.insert(sites, {x = x, y = y, z = z, d = d, side = (seed + x + y) % 2 == 0 and 1 or -1,
                                score = math.max(math.abs(x - mx), math.abs(y - my)) + 6 * (i - 1) - room // 2
                                    + (x * 31 + y * 17 + di * 7 + seed) % 5})
                        end
                    end
                end
            end end
        end
    end
    table.sort(sites, function(a, b)
        if a.score ~= b.score then return a.score < b.score end
        if a.x ~= b.x then return a.x < b.x end
        if a.y ~= b.y then return a.y < b.y end
        return a.z * 8 + a.d[1] * 2 + a.d[2] < b.z * 8 + b.d[1] * 2 + b.d[2]
    end)
    local forms, listed = {}, {}
    for _, l in ipairs({opts.forms or {}, MIST_FORMS}) do for _, n in ipairs(l) do
        if not listed[n] then
            listed[n] = true
            for _, k in ipairs(MIST_FORMS) do if k == n then table.insert(forms, mist_form(n, opts.size)) end end
        end
    end end
    local late = false
    for _, f in ipairs(forms) do
        local tried = 0             -- (each form its share: one that never fits leaves the others theirs)
        for _, q in ipairs(sites) do
            if late_now() then late = true break end
            if tried * #forms >= MIST_SITES then break end
            local s = {x = q.x, y = q.y, z = q.z, d = q.d, p = {-q.d[2] * q.side, q.d[1] * q.side}, c = f.name == 'run' and 2 or (f.U + 1) // 2}
            if not form_fault(f, s) then
                tried = tried + 1
                local p, no2, cut = mist_at(f, s, inlets, MX, MY, late_now, breath)
                if p then return p end
                why, late = no2 or why, late or cut
            end
        end
        if late then break end
    end
    if late then return nil, 'the search for the fall\'s place ran out of time; ' .. why, true end
    return nil, why
end

-- the whole plan at one place: its shaft, feed, drain, checks and trial; or nil, why, out of time
function mist_at(f, s, inlets, MX, MY, late_now, breath)
    local streams, pit, own = {}, at_uv(s, f.pit.u, f.pit.v), {}
    for _, q in ipairs(f.cells) do if q.k == 'F' then table.insert(streams, at_uv(s, q.u, q.v)) end end
    -- the drain: the nearest edge of the map, its last tile hard rock
    local zd = s.z - 2
    local function beyond(x, y)
        return x == 1 and {x = 0, y = y} or x == MX - 2 and {x = MX - 1, y = y} or y == 1 and {x = x, y = 0} or y == MY - 2 and {x = x, y = MY - 1} or nil
    end
    local ok = once_each(function(x, y) return x >= 1 and y >= 1 and x <= MX - 2 and y <= MY - 2 and whole_rock(x, y, zd) end)
    local drain, cut = mist_route(pit, ok, function(x, y)
        local e = beyond(x, y)
        local t = e and Tc(e.x, e.y, zd)
        return t ~= nil and rock(t) and HARD[t.material] == true
    end, function(x, y) return math.min(x - 1, y - 1, MX - 2 - x, MY - 2 - y) end, MIST_DRAIN_MAX, late_now)
    if not drain or #drain == 0 then return nil, 'no way through whole rock for the drain to the map\'s edge', cut end
    local last = drain[#drain]
    local edge = beyond(last.x, last.y)
    edge.z = zd
    local why = 'no whole rock for the fall\'s shaft up to the river\'s level'
    for zs, list in pairs(inlets) do
        local good = zs - s.z >= MIST_FALL_MIN and zs - s.z <= MIST_FALL_MAX
        for z = s.z + 1, zs do
            for _, c in ipairs(streams) do own[key(c.x, c.y, z)] = true end
            for _, c in ipairs(streams) do good = good and whole_rock(c.x, c.y, z, own) end
            if not good then break end
        end
        if good then
            local function far(a) return math.abs(a.line[6].x - s.x) + math.abs(a.line[6].y - s.y) end
            table.sort(list, function(a, b)
                local da, db = far(a), far(b)
                if da ~= db then return da < db end
                return a.line[2].x * 4096 + a.line[2].y < b.line[2].x * 4096 + b.line[2].y
            end)
            -- the shaft is entered over a corner only: no pressure passes a diagonal, so the river does not push
            -- its whole weight down the fall (in the trial a sixth of the water comes in)
            local function beside(x, y)
                local corner = false
                for _, c in ipairs(streams) do
                    local dx, dy = math.abs(c.x - x), math.abs(c.y - y)
                    if dx + dy <= 1 then return 'side' end
                    corner = corner or dx == 1 and dy == 1
                end
                return corner and 'corner' or nil
            end
            local pass = once_each(function(x, y) return beside(x, y) ~= 'side' and whole_rock(x, y, zs) end)
            for i = 1, math.min(3, #list) do
                local from = list[i].line[6]
                local lined = {}
                for _, c in ipairs(list[i].line) do for _, d in ipairs({{0, 0}, table.unpack(N8)}) do lined[key(c.x + d[1], c.y + d[2], zs)] = true end end
                local start = from
                for _, c in ipairs(list[i].line) do if beside(c.x, c.y) == 'side' then start = nil end end
                -- (the line itself beside the shaft: the river's weight would go straight down it)
                local feed, cut2 = nil, nil
                if start then feed, cut2 = mist_route(start, function(x, y)
                    return pass(x, y) and (not lined[key(x, y, zs)] or math.abs(x - from.x) + math.abs(y - from.y) == 1
                        and not (x == list[i].line[5].x and y == list[i].line[5].y))
                end, function(x, y) return beside(x, y) == 'corner' end,
                    function(x, y) return math.max(0, math.abs(x - streams[1].x) + math.abs(y - streams[1].y) - #streams - 1) end, MIST_FEED_MAX, late_now) end
                if feed then
                    local p = mist_tiles_of(f, s, list[i], feed, drain, edge)
                    local avoid = {}
                    for _, c in ipairs(p.tiles) do avoid[key(c.x, c.y, c.z)] = true end
                    for _, c in ipairs(p.guard) do avoid[key(c.x, c.y, c.z)] = true end
                    for _, c in ipairs(p.zone) do avoid[key(c.x, c.y, c.z)] = true end
                    p.lever = lever_spot(s.x - s.d[1] * 3, s.y - s.d[2] * 3, s.z, avoid)
                    if p.lever then avoid[key(p.lever.x, p.lever.y, p.lever.z)] = true end
                    p.lever2 = p.lever and lever_spot(p.lever.x, p.lever.y, s.z, avoid)
                    if not p.lever2 then return nil, 'no free floor for the two levers' end
                    p.lever.name, p.lever2.name = 'AI mist', 'AI mist intake'
                    local by, path = bypass(p), nil
                    if by then why = by.why else
                        path = path_check(p)
                        if not path.ok then why = ('dry run: %s at x%d y%d, elevation %d'):format(path.why, path.at.x, path.at.y, path.at.e) else
                            local bad, found = mist_trial(p, breath)
                            if not bad then p.trial, p.path = found, path return p end
                            why = bad
                        end
                    end
                elseif cut2 then return nil, 'no time left for the feed', true
                else why = 'no way through whole rock from the river to the fall' end
            end
        end
    end
    return nil, why
end
