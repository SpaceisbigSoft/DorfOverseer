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
-- (0.105.140 G5) A cavern stair straight over the fort's step (the fort's
-- hall right under the cavern floor) takes the hatch on the cave tile; a
-- through stair's CAVERN side is gated (walls, a door a level: `gates`);
-- wet tiles are passed over; the scan box trims stray citizens.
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
BUILDER_HOLDS_MAX = 3      -- (fixway) a level's last wall held back this often for its builder on the cavern side
REMOVE_WAIT_TICKS = 600    -- (fixway) one of our walls marked for removal at most this often a cavern
REMOVE_HOSTILE_TILES = 15  -- (fix2way) no removal with any hostile this near the wall (3 levels)
REMOVED = REMOVED or {}    -- (fix2way) "x,y,z" -> tick: a wall removed for a walled-out dwarf
REMOVED_FOR = 28 * 1200    -- (0.106 caverns) ...not for this long: never again left an open way for good
local function removed_at(k, now)
    local at = tonumber(REMOVED[k])
    local ok, on = pcall(function() return reqscript('ai-cavern-ways').switch('feet') end)
    if ok and on == false then return at ~= nil end      -- (switched off: for good, as before)
    return at ~= nil and not (now and now - at >= REMOVED_FOR)
end
local REMOVED_KEY = 'ai-overseer/junction-walls-removed'   -- (verifier 141) kept in the save
local function removed_load()
    -- per fort: a script's globals outlive a map change, so the list is loaded per site
    local oks, site = pcall(function() return df.global.plotinfo.site_id end)
    site = oks and site or -1
    if REMOVED_LOADED == site then return end
    REMOVED_LOADED = site
    for k in pairs(REMOVED) do REMOVED[k] = nil end
    local ok, d = pcall(function() return dfhack.persistent.getSiteData(REMOVED_KEY, {}) end)
    if ok and type(d) == 'table' and type(d.spots) == 'table' then
        for k, v in pairs(d.spots) do REMOVED[k] = REMOVED[k] or v end
    end
end
local function removed_save()
    pcall(function() dfhack.persistent.saveSiteData(REMOVED_KEY, {spots = REMOVED}) end)
end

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
    return {cave = des and (des.feature_global or des.feature_local) and true or false, g = g or 0, tt = tt,
            flow = des and des.flow_size or 0}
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
                tt = b.tiletype[lx][ly], flow = des.flow_size}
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
local function dry(t) return t ~= nil and (tonumber(t.flow) or 0) == 0 end
local function refused_at(rf, now, x, y, z)
    local r = rf and rf[okey(x, y, z)]
    return r ~= nil and now ~= nil and now - r < REFUSED_TICKS
end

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

-- (0.105.140 G5) A through stair (it goes on past the cavern to fort levels,
-- or fort levels open off it on the cavern's side) gets no hatch: its
-- CAVERN side is gated instead. At each level where cavern floor touches
-- the stair column, a constructed wall on each open cavern floor tile beside
-- it (one door a level where a wall or door stands orthogonally beside that
-- tile, so the way stays usable and the seal locks it). Nothing goes on the
-- stair column: every fort level keeps its stair. A tile with a building,
-- liquid, or not a plain floor (a ramp, a shrub, a tree) takes none: counted
-- open. Gives the gate list {x, y, z, build = 'wall'|'door'|'hatch'}, the
-- tiles left open and why.
GATES_MAX = 24
-- (29 Nov, the forgotten-beast round) walls only on the cavern side: no new
-- door a level. Every forgotten beast is a building destroyer (level 2):
-- doors and hatches break, walls hold. The caverns are reached by the
-- guarded cavern way (its tunnel's drawbridge). A door or hatch already
-- standing there is kept (counted: `breakable`). true: 0.105.140's door a level.
SIDE_DOOR = false
local function holds_door(read, bldg, x, y, z)
    local t = read(x, y, z)
    if t and shape_of(t.tt) == 'WALL' then return true end
    local b = bldg(x, y, z)
    return (b and b.type == 'Door') and true or false
end

-- (r140 verifier) Does a fort tile reach the rest of the fort without the
-- cavern: a bounded walk (WALK_MAX tiles) over walkable non-cavern tiles
-- (same level, stairs, ramps) from the start tiles to one above the cavern
-- (z > zr[2]: the surface and the fort's way to it are above every cavern)?
-- true: reached; false: walked out without; nil: the walk was cut (can't tell).
-- (item3, C 30 Nov) best-first, the highest level first: C's two halls under
-- Cavern1 (x119 y123, x118 y134) read "could not be followed" every pass,
-- the walk breadth-first over their own wide levels spent its 3000 tiles
-- before it climbed the fort's stair, so their stairs got no hatch and the
-- seal said only "nothing on them to lock". A stair up is now taken first.
WALK_MAX = 8000
function reaches_fort(read, starts, zr)
    local seen, n = {}, 0
    local memo = {}
    local function rd(x, y, z)
        local k = x + y * 4096 + z * 16777216
        local v = memo[k]
        if v == nil then v = read(x, y, z) or false; memo[k] = v end
        return v or nil
    end
    -- a stack per level, the highest level's popped first
    local stacks, top = {}, nil
    local function push(p)
        local z = p[3]
        local s = stacks[z]
        if not s then s = {}; stacks[z] = s end
        s[#s + 1] = p
        if top == nil or z > top then top = z end
    end
    local function pop()
        while top ~= nil do
            local s = stacks[top]
            if s and #s > 0 then
                local p = s[#s]
                s[#s] = nil
                return p
            end
            stacks[top] = nil
            local nt
            for z in pairs(stacks) do if nt == nil or z > nt then nt = z end end
            top = nt
        end
    end
    for _, p in ipairs(starts) do
        local k = p[1] + p[2] * 4096 + p[3] * 16777216
        if not seen[k] then seen[k] = true; push(p) end
    end
    while true do
        local p = pop()
        if not p then break end
        local x, y, z = p[1], p[2], p[3]
        if z > zr[2] then return true end
        n = n + 1
        if n > WALK_MAX then return nil end
        local t = rd(x, y, z)
        local ts = t and shape_of(t.tt) or nil
        for dz = -1, 1 do
            for dy = -1, 1 do
                for dx = -1, 1 do
                    if dx ~= 0 or dy ~= 0 or dz ~= 0 then
                        local k = (x + dx) + (y + dy) * 4096 + (z + dz) * 16777216
                        if not seen[k] then
                            local u = rd(x + dx, y + dy, z + dz)
                            if fort_tile(u) and (dz == 0 or joins(ts, shape_of(u.tt), dx, dy, dz)) then
                                seen[k] = true
                                push({x + dx, y + dy, z + dz})
                            end
                        end
                    end
                end
            end
        end
    end
    return false
end

function cavern_side(read, bldg, j, zr)
    local x, y = j.x, j.y
    local function col(z) local t = read(x, y, z); return fort_tile(t) and STAIR[shape_of(t.tt) or ''] end
    local lo, hi = j.z, j.z
    while lo > j.z - 200 and col(lo - 1) do lo = lo - 1 end
    while hi < j.z + 200 and col(hi + 1) do hi = hi + 1 end
    local gates, open, why = {}, 0, nil
    -- (r140 verifier) the column's levels reach the rest of the fort only through the cavern
    -- (a workshop level dug off a stair from the cavern floor): no wall, door or hatch on it
    local starts = {}
    for z = lo, hi do starts[#starts + 1] = {x, y, z} end
    local reach = reaches_fort(read, starts, zr)
    if reach ~= true then
        return gates, 1, reach == false and 'the fort levels off the stair reach the rest of the fort only through '
            .. 'the cavern: left an open way (walls or a hatch would shut them in)'
            or 'the fort levels off the stair could not be followed to the rest of the fort: left an open way'
    end
    local function add(g) if #gates < GATES_MAX then gates[#gates + 1] = g else open = open + 1 end end
    for lv = math.max(lo, zr[1] - 1), math.min(hi, zr[2] + 3) do
        -- (r140 verifier) every level keeps one orthogonal door at least (with a wall or door
        -- beside it, or one of this level's walls, built first: `needs`); a level that can't
        -- have one takes no walls at all
        local walls, door, cands, lv_open = {}, nil, {}, 0
        for dy = -1, 1 do
            for dx = -1, 1 do
                if dx ~= 0 or dy ~= 0 then
                    local nx, ny = x + dx, y + dy
                    local n = read(nx, ny, lv)
                    if n and n.cave and n.g ~= 0 then
                        local b = bldg(nx, ny, lv)
                        local s = shape_of(n.tt) or '?'
                        if b and (b.type == 'Door' or b.type == 'Hatch') then
                            if door then walls[#walls + 1] = {x = nx, y = ny, z = lv, build = 'door'}
                            else door = {x = nx, y = ny, z = lv, build = 'door'} end
                        elseif b and b.type == 'Construction' then
                            walls[#walls + 1] = {x = nx, y = ny, z = lv, build = 'wall'}
                        elseif b then
                            lv_open, why = lv_open + 1, 'a ' .. tostring(b.type) .. ' stands on the cavern tile beside the stair'
                        elseif not dry(n) then
                            lv_open, why = lv_open + 1, 'liquid on the cavern tile beside the stair'
                        elseif s ~= 'FLOOR' then
                            lv_open, why = lv_open + 1, 'a ' .. s .. ' beside the stair takes no wall'
                        else
                            local w = {x = nx, y = ny, z = lv, build = 'wall'}
                            walls[#walls + 1] = w
                            if dx == 0 or dy == 0 then cands[#cands + 1] = {w = w, dx = dx, dy = dy} end
                        end
                    end
                end
            end
        end
        if not door and #walls > 0 and SIDE_DOOR then
            local function wall_at(ox, oy)
                for _, w in ipairs(walls) do if w.x == ox and w.y == oy and w.build == 'wall' then return w end end
            end
            local pick, needs
            for _, c in ipairs(cands) do         -- a wall or door already beside it
                for _, o in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                    local ox, oy = c.w.x + o[1], c.w.y + o[2]
                    if not (ox == x and oy == y) and not wall_at(ox, oy) and holds_door(read, bldg, ox, oy, lv) then
                        pick = c
                        break
                    end
                end
                if pick then break end
            end
            if not pick then
                for _, c in ipairs(cands) do     -- else its side tiles walled first
                    local sides = c.dx == 0 and {{c.w.x - 1, c.w.y}, {c.w.x + 1, c.w.y}} or {{c.w.x, c.w.y - 1}, {c.w.x, c.w.y + 1}}
                    local nd = {}
                    for _, sd in ipairs(sides) do
                        local w = wall_at(sd[1], sd[2])
                        if w and w ~= c.w then nd[#nd + 1] = {x = w.x, y = w.y, z = w.z} end
                    end
                    if #nd > 0 then pick, needs = c, nd; break end
                end
            end
            if pick then
                pick.w.build, pick.w.needs = 'door', needs
                door = pick.w
                if needs then        -- the walls it stands on first, the door after them
                    for i, w in ipairs(walls) do if w == pick.w then table.remove(walls, i) break end end
                    walls[#walls + 1] = door
                end
            end
        elseif door then
            table.insert(walls, 1, door)
        end
        if door or #walls == 0 or not SIDE_DOOR then
            for _, w in ipairs(walls) do add(w) end
            open = open + lv_open
        else
            open = open + lv_open + #walls
            why = 'no tile beside the stair at elevation ' .. lv .. ' takes a door: that level left open'
        end
    end
    -- the column's top under the cavern's own stair: a hatch on that cave tile
    local over = read(x, y, hi + 1)
    if over and over.cave and over.g ~= 0 then
        local s = shape_of(over.tt) or ''
        local above = read(x, y, hi + 2)
        if DOWNISH[s] and dry(over) and not (UPISH[s] and above and above.g ~= 0 and STAIR[shape_of(above.tt) or '']) then
            add({x = x, y = y, z = hi + 1, build = 'hatch'})
        else
            open, why = open + 1, 'the cavern\'s own stair over the column takes no hatch'
        end
    end
    local under = read(x, y, lo - 1)
    if under and under.cave and under.g ~= 0 then
        open, why = open + 1, 'the stair ends on the cavern\'s own tile under it'
    end
    return gates, open, why
end

-- (item3, C 30 Nov) The cavern's own stair over a fort stair (x, y, z0 up
-- while it is a cavern stair) that takes no hatch: a constructed wall on
-- each open cavern floor tile beside it at every level of it, so the cavern
-- floor no longer reaches the stair; the stair itself is kept (a fort level
-- under it, or above it, keeps its way). Safe only where nobody is shut in:
-- the fort level under it reaches the rest of the fort without the cavern
-- (reach true), or the stair goes on up to a fort tile that does. Returns
-- the gate list, the tiles left open, why (the last reason one was left
-- open, or why none is safe) and safe.
function column_walls(read, bldg, x, y, z0, zr, reach)
    local gates, open, why = {}, 0, nil
    local top = z0
    while top < z0 + 200 do
        local t = read(x, y, top + 1)
        if not (t and t.cave and t.g ~= 0 and STAIR[shape_of(t.tt) or '']) then break end
        top = top + 1
    end
    local safe = reach == true
    if not safe then
        -- the stair's top meets a fort stair over it: the fort's way, kept by the walls
        local tt, up = read(x, y, top), read(x, y, top + 1)
        if fort_tile(up) and joins(shape_of(tt and tt.tt) or '', shape_of(up.tt), 0, 0, 1)
                and reaches_fort(read, {{x, y, top + 1}}, zr) == true then
            safe = true
        end
    end
    if not safe then
        return gates, 1, reach == false and 'walls round the cavern\'s stair would shut that level in'
            or 'nobody can tell whether walls round the cavern\'s stair would shut that level in', false
    end
    for lv = z0, top do
        for dy = -1, 1 do
            for dx = -1, 1 do
                if dx ~= 0 or dy ~= 0 then
                    local nx, ny = x + dx, y + dy
                    local n = read(nx, ny, lv)
                    if n and n.cave and n.g ~= 0 then
                        local b = bldg(nx, ny, lv)
                        local s = shape_of(n.tt) or '?'
                        local g
                        if b and (b.type == 'Door' or b.type == 'Hatch') then
                            g = {x = nx, y = ny, z = lv, build = 'door'}         -- kept: the seal locks it
                        elseif b and b.type == 'Construction' then
                            g = {x = nx, y = ny, z = lv, build = 'wall'}
                        elseif b then
                            open, why = open + 1, 'a ' .. tostring(b.type) .. ' stands on the cavern tile beside its stair'
                        elseif not dry(n) then
                            open, why = open + 1, 'liquid on the cavern tile beside its stair'
                        elseif s ~= 'FLOOR' then
                            open, why = open + 1, 'a ' .. s .. ' beside its stair takes no wall'
                        else
                            g = {x = nx, y = ny, z = lv, build = 'wall'}
                        end
                        if g then
                            if #gates < GATES_MAX then gates[#gates + 1] = g else open = open + 1 end
                        end
                    end
                end
            end
        end
    end
    return gates, open, why, true
end

-- The fort-side end of a junction j: {x, y, z, build = 'hatch'|'door'} or
-- nil and why; and the doors, hatches or bridges already on its way (the
-- first one found). up: the fort is above (else below; (0.105.140 G5) a
-- cavern tile straight over or under the junction decides it, not the
-- citizens' z). zr: the cavern's {z1, z2} (a stair that goes on past the
-- cavern on the far side would shut fort levels in with the cavern: no
-- hatch on it, its cavern side gated: j.gates). ctx: {refused, now} (a
-- refused door's spot passed over for another).
function gate_spot(read, bldg, j, up, zr, ctx)
    ctx = ctx or {}
    local x, y = j.x, j.y
    local function standing(z)
        local b = bldg(x, y, z)
        if b and GATE_TYPES[b.type] then b.x, b.y, b.z = x, y, z; return b end
    end
    local have = standing(j.z)
    if j.kind == 'stair' then
        local c = type(j.cave) == 'table' and j.cave or {}
        local straight = c.x == x and c.y == y and c.z ~= nil and c.z ~= j.z
        if straight then up = c.z < j.z end
        -- (0.105.140 G5) A, C, E, F: the fort's hall right under the cavern
        -- floor, its up stair (z136) under the cavern's down stair (z137): the
        -- hatch on the cavern's stair cuts the fort level from the cavern
        -- above; nothing is shut in (unless that stair goes on up)
        if straight and c.z == j.z + 1 and DOWNISH[c.shape or ''] then
            local ct, over = read(x, y, c.z), read(x, y, c.z + 1)
            local goes_up = (UPISH[c.shape] and over and over.g ~= 0 and STAIR[shape_of(over.tt) or '']) and true or false
            -- (r140 verifier) a fort hall under the cavern that reaches the rest of the fort only
            -- through the cavern: a hatch would shut it in
            local reach = reaches_fort(read, {{x, y, j.z}}, zr)
            if reach == true and dry(ct) and not goes_up then
                return {x = x, y = y, z = c.z, build = 'hatch'}, nil, have or standing(c.z)
            end
            -- (item3, C 30 Nov) no hatch on the cavern's stair: the next-best closer, walls on
            -- the cavern floor round that stair (column_walls), else said why
            local why
            if reach == false then
                why = 'the fort level under the cavern\'s stair reaches the rest of the fort only through the cavern: no hatch'
            elseif reach == nil then
                why = 'the fort level under the cavern\'s stair could not be followed to the rest of the fort (' .. WALK_MAX
                    .. ' tiles walked): no hatch'
            elseif goes_up then
                why = 'the cavern\'s stair over the fort\'s goes on up: no hatch on it'
            else
                why = 'liquid on the cavern\'s stair over the fort\'s: no hatch'
            end
            local gl, open, gwhy, safe = column_walls(read, bldg, x, y, c.z, zr, reach)
            if not safe then
                return nil, why .. '; ' .. gwhy .. ': left an open way', have
            end
            if #gl > 0 then
                j.through, j.closer = true, 'cavern_column'
                j.gates, j.uncovered, j.side_why = gl, open, gwhy
                return nil, why .. '; the cavern floor round its stair walled instead (' .. #gl .. ' spot(s), ' .. open
                    .. ' left open' .. (gwhy and (': ' .. gwhy) or '') .. ')', nil
            end
            -- no wall takes: the hatch after all where it shuts nobody in (a stair that goes on up)
            if reach == true and dry(ct) then
                return {x = x, y = y, z = c.z, build = 'hatch'}, nil, have or standing(c.z)
            end
            return nil, why .. '; ' .. (gwhy or 'no cavern floor round its stair takes a wall') .. ': left an open way', have
        end
        local function through(why)
            j.through = true
            j.gates, j.uncovered, j.side_why = cavern_side(read, bldg, j, zr)
            if #j.gates == 0 and j.side_why then return nil, why .. '; ' .. j.side_why, nil end
            return nil, why .. '; its cavern side gated instead (' .. #j.gates .. ' spot(s), ' .. j.uncovered .. ' left open'
                .. (j.side_why and (': ' .. j.side_why) or '') .. ')', nil
        end
        -- the far side: does the stair go on, the fort's ground, past the cavern?
        local dir = up and -1 or 1
        local z = j.z + dir
        while true do
            local t = read(x, y, z)
            if not (fort_tile(t) and STAIR[shape_of(t.tt) or '']) then break end
            -- (0.105.139) a fort level off the stair on the cavern's side (inside the cavern's height too)
            if (up and z < zr[1]) or (not up and z > zr[2]) or side_fort(read, x, y, z) then
                return through('the stair goes on past the cavern: a hatch on it would shut levels in with the cavern')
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
                if DOWNISH[s or ''] and dry(t) and not touches_cave(read, x, y, h) and (h > j.z or (c.z or j.z) < j.z) then
                    for lv = j.z, h - 1 do
                        if side_fort(read, x, y, lv) then
                            return through('a fort level opens off the stair below the hatch: it would be shut in with the cavern')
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
                if dry(t) and not touches_cave(read, x, y, h - 1) then
                    for lv = h, j.z do
                        if side_fort(read, x, y, lv) then
                            return through('a fort level opens off the stair above the hatch: it would be shut in with the cavern')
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
        local function walk(xx, yy)
            local t = read(xx, yy, j.z)
            return t and t.g ~= 0
        end
        local across_x = not walk(x - 1, y) and not walk(x + 1, y)    -- rock east and west: the tunnel runs north-south
        local across_y = not walk(x, y - 1) and not walk(x, y + 1)
        if j.shape == 'FLOOR' and (across_x or across_y) then
            local function usable(xx, yy) return dry(read(xx, yy, j.z)) and not refused_at(ctx.refused, ctx.now, xx, yy, j.z) end
            if usable(x, y) then return {x = x, y = y, z = j.z, build = 'door'}, nil, have end
            -- (0.105.140 G5) a wet (or refused) spot: the next dry narrow tile
            -- along the tunnel, away from the cavern
            local c = type(j.cave) == 'table' and j.cave or {x = x, y = y}
            local function sign(v) return v > 0 and 1 or v < 0 and -1 or 0 end
            local sx, sy = 0, 0
            if across_x then sy = sign(y - (c.y or y)) else sx = sign(x - (c.x or x)) end
            if sx ~= 0 or sy ~= 0 then
                for k = 1, 3 do
                    local tx, ty = x + sx * k, y + sy * k
                    local t = read(tx, ty, j.z)
                    if not (fort_tile(t) and shape_of(t.tt) == 'FLOOR') then break end
                    local narrow = across_x and (not walk(tx - 1, ty) and not walk(tx + 1, ty))
                        or (not across_x and not walk(tx, ty - 1) and not walk(tx, ty + 1))
                    if not narrow then break end
                    if usable(tx, ty) then
                        local b = bldg(tx, ty, j.z)
                        if b and GATE_TYPES[b.type] then b.x, b.y, b.z = tx, ty, j.z; have = have or b end
                        return {x = tx, y = ty, z = j.z, build = 'door'}, nil, have
                    end
                end
            end
            return nil, 'the tunnel\'s floor by the cavern is wet (or its door refused): no dry narrow spot for a door', have
        end
        return nil, 'a wide opening: the gates\' scan walls or doors it', have
    end
    return nil, 'a ramp: the gates\' scan walls or doors it', have
end

-- The junctions finished: each one's gate spot and what stands there.
local function finish(found, read, bldg, fz, zr, ctx)
    for _, j in ipairs(found) do
        local spot, why, have = gate_spot(read, bldg, j, (fz or zr[2]) >= j.z, zr, ctx)
        j.gate, j.why = spot, why
        j.at = have and {x = have.x, y = have.y, z = have.z} or spot and {x = spot.x, y = spot.y, z = spot.z}
            or {x = j.x, y = j.y, z = j.z}
    end
    return found
end

-- What stands there now (each report: cheap, a tile or two a junction).
local function refresh(found, bldg, st, now, read)
    for _, j in ipairs(found) do
        local b = bldg(j.at.x, j.at.y, j.at.z)
        if b and GATE_TYPES[b.type] then
            j.closed, j.building, j.built, j.locked = true, b.type, b.built, b.locked
        else
            j.closed, j.building, j.built, j.locked = false, nil, nil, nil
        end
        j.refused = refused_at(st.refused, now, j.at.x, j.at.y, j.at.z) or nil
        if j.gates then
            -- (0.105.140 G5) a through stair: closed once every cavern-side spot holds its wall or door
            local all = #j.gates > 0 and (j.uncovered or 0) == 0
            for _, g in ipairs(j.gates) do
                local gb = bldg(g.x, g.y, g.z)
                if g.build == 'wall' then
                    local t = read and read(g.x, g.y, g.z)
                    g.done = (t and shape_of(t.tt) == 'WALL') and true or false
                    g.planned = (gb and gb.type == 'Construction') and true or nil
                else
                    g.done = (gb and GATE_TYPES[gb.type]) and true or false
                    g.planned = nil
                    -- (r140 verifier) a door whose support is one of the walls: it waits for it
                    g.waits = nil
                    for _, nd in ipairs(not g.done and g.needs or {}) do
                        local t = read and read(nd.x, nd.y, nd.z)
                        if not (t and shape_of(t.tt) == 'WALL') then g.waits = true end
                    end
                end
                g.blocked = (gb and not g.done and not g.planned) and tostring(gb.type) or nil
                g.refused = (refused_at(st.refused, now, g.x, g.y, g.z) or removed_at(okey(g.x, g.y, g.z), now)) and true or nil
                if not g.done then all = false end
            end
            j.closed = all
        end
    end
end

-- (fixway) Our cavern-side walls on through stairs (walls only since the fb
-- round: a forgotten beast breaks doors and hatches) never shut a dwarf out:
-- * a planned, unbuilt wall's construction job is suspended while a citizen
--   is on the cavern floor (the brain places none then; this holds one placed
--   before he went down) and resumed once nobody is: `held`;
-- * a level's last open wall is held back while its builder works it from
--   the cavern side (he would stand behind it), BUILDER_HOLDS_MAX times;
-- * a citizen walled out after all (his walk group cut off from the fort's,
--   one of our finished walls beside it, the cavern way no way back for
--   him, no loose great beast): that wall marked for removal and booked
--   refused a day (`walled_out`, said in the report), rebuilt once he is up.
-- env (tests): citizens() -> {{id, name, x, y, z}}, job(x, y, z) ->
-- {suspended, worker = {x, y, z} | nil, set = fn(bool)} | nil, group(x, y, z),
-- remove(x, y, z) -> bool, loose_beast() -> bool, way_back(group) -> bool.
local function default_env(read)
    local env = {}
    function env.citizens()
        local out = {}
        pcall(function()
            for _, u in ipairs(dfhack.units.getCitizens(true)) do
                local okn, name = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
                out[#out + 1] = {id = u.id, name = okn and name or ('unit ' .. tostring(u.id)),
                                 x = u.pos.x, y = u.pos.y, z = u.pos.z}
            end
        end)
        return out
    end
    function env.job(x, y, z)
        local out
        pcall(function()
            local b = dfhack.buildings.findAtTile({x = x, y = y, z = z})
            if not b or b:getType() ~= df.building_type.Construction or #b.jobs == 0 then return end
            local j = b.jobs[0]
            local w = dfhack.job.getWorker(j)
            out = {suspended = j.flags.suspend and true or false,
                   worker = w and {x = w.pos.x, y = w.pos.y, z = w.pos.z} or nil,
                   set = function(v) j.flags.suspend = v and true or false end}
        end)
        return out
    end
    function env.group(x, y, z)
        local ok, g = pcall(dfhack.maps.getWalkableGroup, {x = x, y = y, z = z})
        return ok and tonumber(g) or 0
    end
    function env.remove(x, y, z)
        local ok, done = pcall(function() return dfhack.constructions.designateRemove(x, y, z) end)
        return ok and done and true or false
    end
    function env.loose_beast()
        local ok, l = pcall(function() return reqscript('ai-lure').great_beasts() end)
        if not ok or type(l) ~= 'table' then return true end       -- unknown: as if one were about
        for _, b in ipairs(l) do if not b.caged then return true end end
        return false
    end
    function env.hostile_near(x, y, z)
        local ok, near = pcall(function()
            local U = reqscript('ai-util')
            return U.near_danger(U.danger_spots(), x, y, z, REMOVE_HOSTILE_TILES)
        end)
        return not ok or near == true       -- unknown: as if one were near
    end
    function env.acting()                   -- (fix2way) the AI not halted, the brain here
        local ok, yes = pcall(function()
            return not reqscript('ai-status').is_halted() and not reqscript('ai-gates').brain_away()
        end)
        return ok and yes == true
    end
    function env.way_back(g)
        local ok, yes = pcall(function() return reqscript('ai-cavern-way').reaches_group(g) end)
        return ok and yes == true
    end
    return env
end

function hold_walls(st, now, read, env)
    env = env or default_env(read)
    removed_load()
    -- (fix2way, re-verify #4) jobs held or let go and walls removed only for the
    -- brain's cycle with the AI not halted: other reports only say what is held
    local act = not env.acting or env.acting()
    st.held = st.held or {}
    st.builder_holds = st.builder_holds or {}
    local below = {}
    for _, c in ipairs(env.citizens() or {}) do
        local t = read(c.x, c.y, c.z)
        if t and t.cave then below[#below + 1] = c end
    end
    local out = {held = 0, resumed = 0, walled_out = nil}
    for _, j in ipairs(st.found or {}) do
        if j.through and j.gates then
            local undone = {}
            for _, g in ipairs(j.gates) do
                if g.build == 'wall' and not g.done then
                    undone[g.z] = (undone[g.z] or 0) + 1
                end
            end
            for _, g in ipairs(j.gates) do
                local k = okey(g.x, g.y, g.z)
                if g.build == 'wall' and g.planned and not g.done then
                    local jb = env.job(g.x, g.y, g.z)
                    if jb then
                        local why
                        -- someone below who is not this wall's own builder
                        for _, c in ipairs(below) do
                            local w = jb.worker
                            if not (w and w.x == c.x and w.y == c.y and w.z == c.z) then
                                why = (c.name or 'a citizen') .. ' is on the cavern floor'
                                break
                            end
                        end
                        if not why and jb.worker and undone[g.z] == 1 then
                            local wt = read(jb.worker.x, jb.worker.y, jb.worker.z)
                            if wt and wt.cave and (st.builder_holds[k] or 0) < BUILDER_HOLDS_MAX then
                                why = 'its builder works it from the cavern side (the last open tile of its level)'
                                if not jb.suspended then st.builder_holds[k] = (st.builder_holds[k] or 0) + 1 end
                            end
                        end
                        if why then
                            if not jb.suspended and act then jb.set(true); out.held = out.held + 1 end
                            st.held[k] = why
                        elseif (st.held[k] or jb.suspended) and act then
                            -- (verifier 141, third pass) also a job of ours left suspended by a
                            -- hold from before a reload (st.held is in memory only): nothing holds it now
                            if jb.suspended then jb.set(false); out.resumed = out.resumed + 1 end
                            st.held[k] = nil
                        end
                    else
                        st.held[k] = nil
                    end
                elseif st.held[k] and g.done then
                    st.held[k] = nil
                end
            end
        end
    end
    -- walled out after all
    if act and #below > 0 and now - (tonumber(st.removed_tick) or -1e9) >= REMOVE_WAIT_TICKS then
        for _, c in ipairs(below) do
            local cg = env.group(c.x, c.y, c.z)
            local hit
            for _, j in ipairs(st.found or {}) do
                if j.through and j.gates and cg ~= 0 then
                    local fg = env.group(j.x, j.y, j.z)
                    if fg ~= 0 and fg ~= cg then
                        for _, g in ipairs(j.gates) do
                            if g.build == 'wall' and g.done then
                                for dy = -1, 1 do
                                    for dx = -1, 1 do
                                        if not hit and (dx ~= 0 or dy ~= 0) then
                                            local nx, ny = g.x + dx, g.y + dy
                                            if not (nx == j.x and ny == j.y) and env.group(nx, ny, g.z) == cg then
                                                hit = {j = j, g = g}
                                            end
                                        end
                                    end
                                end
                            end
                        end
                    end
                end
            end
            if hit then
                local why
                if env.way_back(cg) then
                    why = nil               -- the cavern way is his way back (the seal's shut_out lets him in)
                elseif env.loose_beast() then
                    why = 'a great beast is about: the wall stays'
                elseif env.hostile_near and env.hostile_near(hit.g.x, hit.g.y, hit.g.z) then
                    why = 'a hostile is near the wall: it stays for now'        -- (fix2way, #5)
                elseif removed_at(okey(hit.g.x, hit.g.y, hit.g.z), now) then
                    why = 'its wall was removed lately and is not built again yet'   -- (fix2way, #5)
                elseif env.remove(hit.g.x, hit.g.y, hit.g.z) then
                    st.refused = st.refused or {}
                    st.refused[okey(hit.g.x, hit.g.y, hit.g.z)] = now
                    REMOVED[okey(hit.g.x, hit.g.y, hit.g.z)] = now           -- (fix2way, #5) for good
                    removed_save()
                    st.removed_tick = now
                    why = 'its wall at x' .. hit.g.x .. ' y' .. hit.g.y .. ' z' .. hit.g.z
                        .. ' marked for removal (not built again for 28 days)'
                else
                    why = 'the game would not remove its wall'
                end
                if why then
                    out.walled_out = {name = c.name, id = c.id, x = c.x, y = c.y, z = c.z, why = why}
                    break
                end
            end
        end
    end
    st.walled_out = out.walled_out
    return out
end

-- (0.105.140 G5) the citizens' inner 90% on each axis: D's fishers far out
-- (x20-181 y52-230, ~783k reads, over PASS_MAX) cut every pass short
local function inner(vals)
    table.sort(vals)
    local n = #vals
    local cut = n >= 10 and math.ceil(n * 0.05) or 0
    return vals[1 + cut], vals[n - cut]
end

local function box_of(row, cits, st)
    local xs, ys, zs = {}, {}, {}
    for _, p in ipairs(cits or {}) do
        if tonumber(p.x) and tonumber(p.y) then
            xs[#xs + 1], ys[#ys + 1], zs[#zs + 1] = p.x, p.y, p.z
        end
    end
    if #xs == 0 then return nil end
    local x1, x2 = inner(xs)
    local y1, y2 = inner(ys)
    local function take(x, y)
        x1, x2 = math.min(x1, x), math.max(x2, x)
        y1, y2 = math.min(y1, y), math.max(y2, y)
    end
    -- where the cavern's tile in the fort's walk is (open_at), too: a tunnel off past the dwarves' span
    local oa = row.open_at
    if type(oa) == 'table' and tonumber(oa.x) and tonumber(oa.y) then take(oa.x, oa.y) end
    -- (0.105.140 G5) and the fort's stairs into the cavern the last pass found
    for _, j in ipairs(st and st.found or {}) do
        if j.kind == 'stair' then take(j.x, j.y) end
    end
    local zv = {}
    for _, z in ipairs(zs) do if tonumber(z) then zv[#zv + 1] = z end end
    table.sort(zv)
    local lo, hi = math.min(row.z_bottom, row.z_top), math.max(row.z_bottom, row.z_top)
    return {x1 = math.max(1, x1 - SPAN_PAD), x2 = x2 + SPAN_PAD, y1 = math.max(1, y1 - SPAN_PAD), y2 = y2 + SPAN_PAD,
            z1 = lo, z2 = hi + 3}, zv[(#zv + 1) // 2]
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
        local box, fz = box_of(row, cits, st)
        if box then st.pass, st.fz, st.pass_at, st.box = new_pass(box), fz, at, box end
    end
    st.last_reads = 0
    if st.pass then
        local p = st.pass
        local r0 = p.reads
        if step(p, read, groups or {}, opts.budget) then
            local lo, hi = math.min(row.z_bottom, row.z_top), math.max(row.z_bottom, row.z_top)
            st.found = finish(group(p.raw), read, bldg, st.fz, {lo, hi}, {refused = st.refused, now = now})
            st.tick, st.at, st.cut, st.pass = now, st.pass_at, p.cut, nil
        end
        st.last_reads = p.reads - r0
    end
    if not st.found then return nil, nil end
    refresh(st.found, bldg, st, now, read)
    st.layer = name
    -- (fixway) our walls never shut a dwarf out (opts.hold: tests' env, false: off)
    if opts.hold ~= false then
        local okh, hr = pcall(hold_walls, st, now, read, type(opts.hold) == 'table' and opts.hold or nil)
        st.hold_error = (not okh) and tostring(hr):sub(1, 160) or nil
    end
    local js, ops = {}, {}
    local told = false          -- (fixway) the walled-out line on the first through stair only
    for _, j in ipairs(st.found) do
        local gl
        if j.gates then
            gl = {}
            for _, g in ipairs(j.gates) do
                gl[#gl + 1] = {x = g.x, y = g.y, z = g.z, build = g.build, done = g.done, planned = g.planned,
                               blocked = g.blocked, refused = g.refused, waits = g.waits,
                               held = (st.held or {})[okey(g.x, g.y, g.z)]}     -- (fixway) why its job is held
            end
        end
        js[#js + 1] = {x = j.x, y = j.y, z = j.z, kind = j.kind, shape = j.shape, closed = j.closed,
                       building = j.building, built = j.built, cave = j.cave, gate = j.gate, why = j.why,
                       refused = j.refused, gates = gl, uncovered = j.gates and j.uncovered or nil,
                       through = j.through or nil,
                       closer = j.closer,       -- (item3) 'cavern_column': walls round the cavern's own stair
                       walled_out = (j.through and not told) and st.walled_out or nil,
                       hold_error = (j.through and not told) and st.hold_error or nil}
        if j.through then told = true end
        ops[#ops + 1] = {x = j.at.x, y = j.at.y, z = j.at.z, kind = j.kind, closed = j.closed, building = j.building,
                         build = (not j.closed and j.gate) and j.gate.build or nil}
    end
    return js, ops
end

-- (item3) The caverns whose junction search has a finished pass on this map:
-- {name = true}. ai-threats drops the junction rows on its openings record
-- these no longer list (a spot moved, a stair now walled on its cavern side).
function found_layers()
    local out = {}
    for name, st in pairs(JSTATE) do
        if type(st) == 'table' and type(st.found) == 'table' then out[name] = true end
    end
    return out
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
            else
                -- (0.105.140 G5) its cavern side's doors (and a hatch on the cavern's own stair) are:
                -- the seal locks them; walls need no locking
                for _, g in ipairs(j.gates or {}) do
                    if g.build ~= 'wall' then
                        out[#out + 1] = {x = g.x, y = g.y, z = g.z, kind = 'stair_side', closed = g.done == true,
                                         layer = name}
                    end
                end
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

-- (0.105.140 G5) What could keep a build off the tile now: {liquid, unit,
-- tree} (tests replace this).
function spot_state(x, y, z)
    local out = {}
    pcall(function()
        local des, occ = dfhack.maps.getTileFlags(x, y, z)
        if des and des.flow_size > 0 then out.liquid = des.flow_size end
        if occ and (occ.unit or occ.unit_grounded) then out.unit = true end
        local tt = dfhack.maps.getTileType(x, y, z)
        local s = shape_of(tt) or ''
        if s:find('TREE') or s == 'TRUNK_BRANCH' or s == 'BRANCH' or s == 'TWIG' or s == 'SAPLING' then out.tree = s end
    end)
    return out
end

local KEYS = {hatch = 'H', door = 'd', wall = 'Cw'}

-- The bridge action (build_gate_doors with x, y, z and build): the hatch,
-- door or (0.105.140 G5) wall on a junction's gate spot (or a through
-- stair's cavern-side spot), only where the last pass put one and nothing
-- stands. place(key, pos) (tests): else ai-gates' place (buildingplan,
-- recorded as the AI's). A refusal is booked: that spot waits a day.
function build_gate(a, place, now)
    local x, y, z = tonumber(a.x), tonumber(a.y), tonumber(a.z)
    if not (x and y and z) then return {ok = false, rejected = true, error = 'build_gate_doors needs entrance_id, or x, y, z'} end
    local st, g
    for _, s in pairs(JSTATE) do
        for _, f in ipairs(s.found or {}) do
            if f.gate and f.gate.x == x and f.gate.y == y and f.gate.z == z then st, g = s, f.gate end
            for _, c in ipairs(f.gates or {}) do
                if c.x == x and c.y == y and c.z == z then st, g = s, c end
            end
        end
    end
    if not g then return {ok = false, rejected = true, error = 'no cavern junction gate on record there (the deep report finds them)'} end
    local tb = now
    if not tb then pcall(function() tb = df.global.cur_year * 403200 + df.global.cur_year_tick end) end
    if removed_at(okey(x, y, z), tb) then   -- (fix2way, #5) no build, remove, rebuild loop
        return {ok = false, rejected = true, removed = true,
                error = 'this wall was removed once to let a walled-out dwarf back: not built again'}
    end
    local b = building_at(x, y, z)
    if b then return {ok = false, rejected = true, nothing_to_do = true, error = 'a ' .. tostring(b.type) .. ' stands there already'} end
    if a.build and a.build ~= g.build then
        return {ok = false, rejected = true, error = 'that spot takes a ' .. g.build}
    end
    local function book()
        st.refused = st.refused or {}
        st.refused[okey(x, y, z)] = now or (df.global.cur_year * 403200 + df.global.cur_year_tick)
    end
    local ss = spot_state(x, y, z) or {}
    if ss.liquid or ss.unit or ss.tree then
        book()
        return {ok = false, refused = true, error = 'the ' .. g.build .. ' waits: ' ..
            (ss.liquid and ('liquid ' .. tostring(ss.liquid) .. '/7') or ss.unit and 'a creature stands there'
             or ('a tree (' .. tostring(ss.tree) .. ')')) .. ' on the tile'}
    end
    place = place or function(k, pos) return reqscript('ai-gates').place(k, pos) end
    local okp, placed, why = pcall(place, KEYS[g.build] or 'd', {x = x, y = y, z = z})
    if not (okp and placed) then
        book()
        return {ok = false, error = 'the ' .. g.build .. ' would not go there: ' .. tostring(okp and why or placed):sub(1, 120)}
    end
    return {ok = true, built = g.build, x = x, y = y, z = z, layer = st.layer}
end
