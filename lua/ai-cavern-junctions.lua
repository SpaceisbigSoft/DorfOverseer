-- (0.105.138 G3) Every way from the fort into a cavern: where the dwarves'
-- walk meets a cavern layer, stairs and ramps first, dug tunnels too.
--
-- Why: Fort A's main stair (x124 y152) ran from Cavern1's floor (z132-138)
-- up to z164 with no door or hatch, and was never an opening on record: the
-- deep section looked for junctions only on the levels round the cavern's
-- ceiling (z_top-1..z_top+3), so it read `junctions: []` and the seal had
-- nothing on that stair to lock while forgotten beasts walked up it.
--
-- Now the search covers the cavern's whole height (z_bottom..z_top+3) over
-- the citizens' x/y span and open_at (+5 round it): a walkable tile of the citizens'
-- walk group that is not a cavern tile, beside (same level), or straight
-- over or under (a stair, a ramp) a walkable cavern tile of the same group.
-- That is many more tiles than before, so it is
--   * cached per cavern and map, and looked at again once a game day, or
--     when the cavern's open_at changes (a new way dug);
--   * read in slices: at most READS_PER_REPORT tile reads and SCAN_MS of a
--     report (the report's deadline is 1.5 s); the last whole pass's
--     junctions are reported meanwhile; a pass stops at PASS_MAX reads;
--   * each tile read once a pass (the levels z-1..z+1 kept while walked).
-- Each junction says its fort-side end (`gate`): over a stair, the first
-- step the fort's side of the cavern takes a hatch on (a hatch closes the
-- way down from its tile); on a dug tunnel's narrow floor, a door; a ramp
-- or a wide floor: none (the gates' scan and its walls answer those). A
-- junction with a door, hatch or bridge already on its way is only put on
-- record. ai-threats' openings record takes them all (openings()), so the
-- seal locks them; build_gate places the hatch or door the brain asks for
-- (build_gate_doors with x, y, z, build).
--   find(row, groups, cits, key, now, opts)   the deep row's junctions, openings
--   openings()                                every junction's tile on record, every cavern
--   build_gate(a)                             the bridge action
-- Pure reads but build_gate.
--@module = true

READS_PER_REPORT = 30000   -- tile reads a report at most (the pass goes on next report)
SCAN_MS = 35               -- and its time
PASS_MAX = 600000          -- a pass stops here (a huge span): what it found is kept
REFRESH_TICKS = 1200       -- a game day between passes
RAW_MAX = 200              -- fort tiles beside a cavern kept a pass, before they are grouped
FOUND_MAX = 8              -- junctions reported a cavern
SPAN_PAD = 5               -- round the citizens' x/y span
CLIMB = 8                  -- stair steps looked along for the hatch's spot
REFUSED_TICKS = 1200       -- a refused hatch or door asked again after a day

JSTATE = JSTATE or {}      -- cavern name -> {key, tick, at, found, pass, refused = {"x,y,z" = tick}}

local STAIR = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local DOWNISH = {STAIR_DOWN = true, STAIR_UPDOWN = true}   -- a hatch goes on these
local UPISH = {STAIR_UP = true, STAIR_UPDOWN = true}
local RAMPS = {RAMP = true, RAMP_TOP = true}
local RANK = {stair = 1, ramp = 2, floor = 3}
local GATE_TYPES = {Door = true, Hatch = true, Bridge = true}

local function okey(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

function shape_of(tt)
    if tt == nil then return nil end
    local ok, s = pcall(function() return df.tiletype_shape[df.tiletype.attrs[tt].shape] end)
    return ok and s and tostring(s) or nil
end

function kind_of(shape)
    if STAIR[shape] then return 'stair' end
    if RAMPS[shape] then return 'ramp' end
    return 'floor'
end

-- A tile: {cave, g (walk group), tt} or nil (off the map). The game's API,
-- or (in the game, much cheaper) the block's own arrays.
local function api_read(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    if not tt then return nil end
    local des = dfhack.maps.getTileFlags(x, y, z)
    local g = dfhack.maps.getWalkableGroup({x = x, y = y, z = z})
    return {cave = des and (des.feature_global or des.feature_local) and true or false, g = g or 0, tt = tt}
end

function tile_reader()
    if not (dfhack.maps and dfhack.maps.getTileBlock) then return api_read end
    local ck, cb, fast
    return function(x, y, z)
        if fast == false then return api_read(x, y, z) end
        if x < 0 or y < 0 or z < 0 then return nil end
        local k = (x // 16) + (y // 16) * 4096 + z * 16777216
        local b
        if k == ck then b = cb else b = dfhack.maps.getTileBlock(x, y, z); ck, cb = k, b end
        if not b then return nil end
        local lx, ly = x % 16, y % 16
        if fast == nil then
            -- (a stand-in block without the arrays: the API from here on)
            fast = pcall(function() local _ = b.walkable[lx][ly], b.designation[lx][ly].feature_global, b.tiletype[lx][ly] end)
            if not fast then return api_read(x, y, z) end
        end
        local des = b.designation[lx][ly]
        return {cave = (des.feature_global or des.feature_local) and true or false, g = b.walkable[lx][ly],
                tt = b.tiletype[lx][ly]}
    end
end

-- What stands on a tile: {type = 'Door'|'Hatch'|'Bridge'|..., id, built, closed, locked} or nil.
function building_at(x, y, z)
    local out
    pcall(function()
        local b = dfhack.buildings.findAtTile({x = x, y = y, z = z})
        if not b then return end
        out = {type = tostring(df.building_type[b:getType()] or b:getType()), id = b.id}
        pcall(function() out.built = b:getBuildStage() >= b:getMaxBuildStage() end)
        pcall(function() out.closed = b.door_flags.closed == true end)
        pcall(function() out.locked = b.door_flags.forbidden == true end)
    end)
    return out
end

-- Does a fort tile at (x, y, z) walk into the cavern tile n at (dx, dy, dz)?
-- Same level: always; straight over or under: by a stair's ends; a ramp
-- (or a ramp's top) climbs to or from the level beside.
local function joins(ts, ns, dx, dy, dz)
    if dz == 0 then return true end
    local straight = dx == 0 and dy == 0
    if dz < 0 then
        if straight then return DOWNISH[ts] and (UPISH[ns] or RAMPS[ns] or ns == nil) and true or false end
        return ns == 'RAMP'
    end
    if straight then return UPISH[ts] and (DOWNISH[ns] or ns == 'RAMP_TOP' or ns == nil) and true or false end
    return ts == 'RAMP'
end

-- A new pass over a box {x1, x2, y1, y2, z1, z2}.
function new_pass(box)
    return {box = box, z = box.z1, y = box.y1, raw = {}, reads = 0, mem = {}}
end

-- One slice of a pass (pure: read(x, y, z), groups {walk group = true},
-- budget {reads, ms}). True once the pass is done.
function step(p, read, groups, budget)
    local b, mem = p.box, p.mem or {}
    p.mem = mem
    local start, t0 = p.reads, os.clock()
    local max_reads, max_s = (budget and budget.reads) or READS_PER_REPORT, ((budget and budget.ms) or SCAN_MS) / 1000
    local function info(x, y, z)
        local lvl = mem[z]
        if not lvl then lvl = {}; mem[z] = lvl end
        local k = x + y * 8192
        local v = lvl[k]
        if v ~= nil then return v or nil end
        p.reads = p.reads + 1
        v = read(x, y, z)
        lvl[k] = v or false
        return v
    end
    while p.z <= b.z2 do
        local z = p.z
        mem[z - 2] = nil
        for y = p.y, b.y2 do
            for x = b.x1, b.x2 do
                local t = info(x, y, z)
                if t and not t.cave and t.g ~= 0 and groups[t.g] then
                    local ts
                    for dz = -1, 1 do
                        for dy = -1, 1 do
                            for dx = -1, 1 do
                                if dx ~= 0 or dy ~= 0 or dz ~= 0 then
                                    local n = info(x + dx, y + dy, z + dz)
                                    if n and n.cave and n.g == t.g then
                                        ts = ts or shape_of(t.tt) or '?'
                                        local ns = shape_of(n.tt)
                                        if joins(ts, ns, dx, dy, dz) then
                                            p.raw[#p.raw + 1] = {x = x, y = y, z = z, shape = ts,
                                                                 cave = {x = x + dx, y = y + dy, z = z + dz, shape = ns}}
                                            goto next_tile
                                        end
                                    end
                                end
                            end
                        end
                    end
                end
                ::next_tile::
            end
            if #p.raw >= RAW_MAX or p.reads >= PASS_MAX then
                p.cut, p.mem = true, nil
                return true
            end
            if p.reads - start >= max_reads or os.clock() - t0 >= max_s then
                p.y = y + 1
                if p.y > b.y2 then p.y, p.z = b.y1, z + 1 end
                if p.z <= b.z2 then return false end
                p.mem = nil
                return true
            end
        end
        p.y, p.z = b.y1, z + 1
    end
    p.mem = nil
    return true
end

-- The raw fort tiles grouped into junctions: a stair column is one (its
-- highest step beside the cavern), tiles of a kind within 2 of one already
-- taken are the same way in; stairs, then ramps, then floors; FOUND_MAX.
function group(raw)
    local cols = {}
    for _, r in ipairs(raw) do
        r.kind = kind_of(r.shape)
        if r.kind == 'stair' then
            local k = r.x .. ',' .. r.y
            if not cols[k] or cols[k].z < r.z then cols[k] = r end
        end
    end
    local list = {}
    for _, r in ipairs(raw) do
        if r.kind ~= 'stair' or cols[r.x .. ',' .. r.y] == r then list[#list + 1] = r end
    end
    table.sort(list, function(a, b)
        if RANK[a.kind] ~= RANK[b.kind] then return RANK[a.kind] < RANK[b.kind] end
        if a.z ~= b.z then return a.z > b.z end
        if a.y ~= b.y then return a.y < b.y end
        return a.x < b.x
    end)
    local out = {}
    for _, r in ipairs(list) do
        local same = false
        for _, o in ipairs(out) do
            if o.kind == r.kind and math.abs(o.x - r.x) <= 2 and math.abs(o.y - r.y) <= 2 and math.abs(o.z - r.z) <= 1 then
                same = true
                break
            end
        end
        if not same then
            out[#out + 1] = r
            if #out >= FOUND_MAX then break end
        end
    end
    return out
end

-- A walkable cavern tile beside (x, y, z) on its own level?
local function touches_cave(read, x, y, z)
    for dy = -1, 1 do
        for dx = -1, 1 do
            if dx ~= 0 or dy ~= 0 then
                local n = read(x + dx, y + dy, z)
                if n and n.cave and n.g ~= 0 then return true end
            end
        end
    end
    return false
end

local function fort_tile(t) return t and not t.cave and t.g ~= 0 end

-- (0.105.139, the verifier) a fort level opening off the stair at x, y, z: a
-- walkable non-cavern tile beside the stair that touches no cavern itself (a
-- workshop, a hall). A hatch past it would shut that level in with the cavern.
local function side_fort(read, x, y, z)
    for dy = -1, 1 do
        for dx = -1, 1 do
            if dx ~= 0 or dy ~= 0 then
                local n = read(x + dx, y + dy, z)
                if fort_tile(n) and not touches_cave(read, x + dx, y + dy, z) then return true end
            end
        end
    end
    return false
end

-- The fort-side end of a junction j: {x, y, z, build = 'hatch'|'door'} or
-- nil and why; and the doors, hatches or bridges already on its way (the
-- first one found). up: the fort is above (else below). zr: the cavern's
-- {z1, z2} (a stair that goes on past the cavern on the far side would
-- shut fort levels in with the cavern: no hatch on it).
function gate_spot(read, bldg, j, up, zr)
    local x, y = j.x, j.y
    local function standing(z)
        local b = bldg(x, y, z)
        if b and GATE_TYPES[b.type] then b.x, b.y, b.z = x, y, z; return b end
    end
    local have = standing(j.z)
    if j.kind == 'stair' then
        -- the far side: does the stair go on, the fort's ground, past the cavern?
        local dir = up and -1 or 1
        local z = j.z + dir
        while true do
            local t = read(x, y, z)
            if not (fort_tile(t) and STAIR[shape_of(t.tt) or '']) then break end
            -- (0.105.139) a fort level off the stair on the cavern's side (inside the cavern's height too)
            if (up and z < zr[1]) or (not up and z > zr[2]) or side_fort(read, x, y, z) then
                -- (0.105.139) nothing on it recorded either: the seal would lock the fort's own stair
                j.through = true
                return nil, 'the stair goes on past the cavern: a hatch on it would shut levels in with the cavern', nil
            end
            z = z + dir
        end
        if up then
            -- a hatch on tile h closes h from h-1: the lowest step whose own level
            -- touches no cavern (the junction itself, when the cavern is only under it)
            for h = j.z, j.z + CLIMB do
                local t = read(x, y, h)
                if not fort_tile(t) then break end
                local s = shape_of(t.tt)
                if h > j.z then
                    have = have or standing(h)
                    local below = read(x, y, h - 1)
                    if not (UPISH[shape_of(below and below.tt) or ''] and DOWNISH[s or '']) then break end
                end
                if DOWNISH[s or ''] and not touches_cave(read, x, y, h) and (h > j.z or j.cave.z < j.z) then
                    for lv = j.z, h - 1 do
                        if side_fort(read, x, y, lv) then
                            j.through = true
                            return nil, 'a fort level opens off the stair below the hatch: it would be shut in with the cavern', nil
                        end
                    end
                    return {x = x, y = y, z = h, build = 'hatch'}, nil, have
                end
            end
        else
            -- the fort below: a hatch on tile h closes it from the fort's h-1 under it
            for h = j.z, j.z - CLIMB, -1 do
                local t, below = read(x, y, h), read(x, y, h - 1)
                if not (fort_tile(t) and fort_tile(below)) then break end
                if h < j.z then have = have or standing(h) end
                local s, sb = shape_of(t.tt), shape_of(below.tt)
                if not (DOWNISH[s or ''] and UPISH[sb or '']) then break end
                if not touches_cave(read, x, y, h - 1) then
                    for lv = h, j.z do
                        if side_fort(read, x, y, lv) then
                            j.through = true
                            return nil, 'a fort level opens off the stair above the hatch: it would be shut in with the cavern', nil
                        end
                    end
                    have = have or standing(h - 1)
                    return {x = x, y = y, z = h, build = 'hatch'}, nil, have
                end
            end
        end
        return nil, 'no stair step clear of the cavern to take a hatch', have
    end
    if j.kind == 'floor' then
        local function walk(dx, dy)
            local t = read(x + dx, y + dy, j.z)
            return t and t.g ~= 0
        end
        if j.shape == 'FLOOR' and ((not walk(-1, 0) and not walk(1, 0)) or (not walk(0, -1) and not walk(0, 1))) then
            return {x = x, y = y, z = j.z, build = 'door'}, nil, have
        end
        return nil, 'a wide opening: the gates\' scan walls or doors it', have
    end
    return nil, 'a ramp: the gates\' scan walls or doors it', have
end

-- The junctions finished: each one's gate spot and what stands there.
local function finish(found, read, bldg, fz, zr)
    for _, j in ipairs(found) do
        local spot, why, have = gate_spot(read, bldg, j, (fz or zr[2]) >= j.z, zr)
        j.gate, j.why = spot, why
        j.at = have and {x = have.x, y = have.y, z = have.z} or spot and {x = spot.x, y = spot.y, z = spot.z}
            or {x = j.x, y = j.y, z = j.z}
    end
    return found
end

-- What stands there now (each report: cheap, a tile or two a junction).
local function refresh(found, bldg, st, now)
    for _, j in ipairs(found) do
        local b = bldg(j.at.x, j.at.y, j.at.z)
        if b and GATE_TYPES[b.type] then
            j.closed, j.building, j.built, j.locked = true, b.type, b.built, b.locked
        else
            j.closed, j.building, j.built, j.locked = false, nil, nil, nil
        end
        local r = st.refused and st.refused[okey(j.at.x, j.at.y, j.at.z)]
        j.refused = (r and now - r < REFUSED_TICKS) or nil
    end
end

local function box_of(row, cits)
    local x1, x2, y1, y2 = math.huge, -math.huge, math.huge, -math.huge
    local zs = {}
    for _, p in ipairs(cits or {}) do
        x1, x2 = math.min(x1, p.x), math.max(x2, p.x)
        y1, y2 = math.min(y1, p.y), math.max(y2, p.y)
        zs[#zs + 1] = p.z
    end
    if x1 == math.huge then return nil end
    -- where the cavern's tile in the fort's walk is (open_at), too: a tunnel off past the dwarves' span
    local oa = row.open_at
    if type(oa) == 'table' and tonumber(oa.x) and tonumber(oa.y) then
        x1, x2 = math.min(x1, oa.x), math.max(x2, oa.x)
        y1, y2 = math.min(y1, oa.y), math.max(y2, oa.y)
    end
    table.sort(zs)
    local lo, hi = math.min(row.z_bottom, row.z_top), math.max(row.z_bottom, row.z_top)
    return {x1 = math.max(1, x1 - SPAN_PAD), x2 = x2 + SPAN_PAD, y1 = math.max(1, y1 - SPAN_PAD), y2 = y2 + SPAN_PAD,
            z1 = lo, z2 = hi + 3}, zs[(#zs + 1) // 2]
end

-- The deep row's junctions and openings (nil, nil until a first pass ends).
-- row: {name, z_top, z_bottom, open_at}; groups: the citizens' walk groups;
-- cits: their positions; key: the map's key; now: the tick. opts (tests):
-- {read, bldg, budget}.
function find(row, groups, cits, key, now, opts)
    opts = opts or {}
    local read, bldg = opts.read or tile_reader(), opts.bldg or building_at
    local name = tostring(row.name)
    local st = JSTATE[name]
    local at = row.open_at and okey(row.open_at.x, row.open_at.y, row.open_at.z) or ''
    if not st or st.key ~= key then
        st = {key = key, refused = {}}
        JSTATE[name] = st
    end
    local due = not st.tick or now - st.tick >= REFRESH_TICKS or st.at ~= at
    if due and not st.pass then
        local box, fz = box_of(row, cits)
        if box then st.pass, st.fz, st.pass_at = new_pass(box), fz, at end
    end
    st.last_reads = 0
    if st.pass then
        local p = st.pass
        local r0 = p.reads
        if step(p, read, groups or {}, opts.budget) then
            local lo, hi = math.min(row.z_bottom, row.z_top), math.max(row.z_bottom, row.z_top)
            st.found = finish(group(p.raw), read, bldg, st.fz, {lo, hi})
            st.tick, st.at, st.cut, st.pass = now, st.pass_at, p.cut, nil
        end
        st.last_reads = p.reads - r0
    end
    if not st.found then return nil, nil end
    refresh(st.found, bldg, st, now)
    st.layer = name
    local js, ops = {}, {}
    for _, j in ipairs(st.found) do
        js[#js + 1] = {x = j.x, y = j.y, z = j.z, kind = j.kind, shape = j.shape, closed = j.closed,
                       building = j.building, built = j.built, cave = j.cave, gate = j.gate, why = j.why,
                       refused = j.refused}
        ops[#ops + 1] = {x = j.at.x, y = j.at.y, z = j.at.z, kind = j.kind, closed = j.closed, building = j.building,
                         build = (not j.closed and j.gate) and j.gate.build or nil}
    end
    return js, ops
end

-- Every cavern's junction tiles, for ai-threats' openings record:
-- {{x, y, z, kind, closed, layer}}.
function openings()
    local out = {}
    for name, st in pairs(JSTATE) do
        for _, j in ipairs(st.found or {}) do
            -- (0.105.139) a through stair, or one with fort levels off it, is never a way the seal locks
            if not j.through then
                out[#out + 1] = {x = j.at.x, y = j.at.y, z = j.at.z, kind = j.kind, closed = j.closed, layer = name}
            end
        end
    end
    table.sort(out, function(a, b)
        if a.layer ~= b.layer then return a.layer < b.layer end
        if a.z ~= b.z then return a.z < b.z end
        if a.y ~= b.y then return a.y < b.y end
        return a.x < b.x
    end)
    return out
end

-- The bridge action (build_gate_doors with x, y, z and build): the hatch or
-- door on a junction's gate spot, only where the last pass put one and
-- nothing stands. place(key, pos) (tests): else ai-gates' place (buildingplan,
-- recorded as the AI's).
function build_gate(a, place, now)
    local x, y, z = tonumber(a.x), tonumber(a.y), tonumber(a.z)
    if not (x and y and z) then return {ok = false, rejected = true, error = 'build_gate_doors needs entrance_id, or x, y, z'} end
    local st, j
    for _, s in pairs(JSTATE) do
        for _, f in ipairs(s.found or {}) do
            if f.gate and f.gate.x == x and f.gate.y == y and f.gate.z == z then st, j = s, f end
        end
    end
    if not j then return {ok = false, rejected = true, error = 'no cavern junction gate on record there (the deep report finds them)'} end
    local b = building_at(x, y, z)
    if b then return {ok = false, rejected = true, nothing_to_do = true, error = 'a ' .. tostring(b.type) .. ' stands there already'} end
    if a.build and a.build ~= j.gate.build then
        return {ok = false, rejected = true, error = 'that spot takes a ' .. j.gate.build}
    end
    place = place or function(k, pos) return reqscript('ai-gates').place(k, pos) end
    local okp, placed, why = pcall(place, j.gate.build == 'hatch' and 'H' or 'd', {x = x, y = y, z = z})
    if not (okp and placed) then
        st.refused = st.refused or {}
        st.refused[okey(x, y, z)] = now or (df.global.cur_year * 403200 + df.global.cur_year_tick)
        return {ok = false, error = 'the ' .. j.gate.build .. ' would not go there: ' .. tostring(okp and why or placed):sub(1, 120)}
    end
    return {ok = true, built = j.gate.build, x = x, y = y, z = z, layer = st.layer}
end
