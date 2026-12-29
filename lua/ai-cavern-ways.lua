-- (0.106 caverns, 23 Dec) No breach into a cavern while another way stands open.
--
-- The cavern way's last tile was dug once its own drawbridge was linked;
-- nobody asked whether the other ways between that cavern and the fort were
-- shut (C, D, E 5 Dec: a well's rescue stair under one hatch). The junction
-- search can't say so: it looks only inside the citizens' inner 90% box,
-- stops at a tile count, and calls a door or a hatch "closed", which a
-- forgotten beast breaks. Here, before the last tile is marked:
--   * every block of the cavern's levels, the whole map across, is walked:
--     a tile the fort walks, or ANY stair, beside open cavern is a way; so is
--     any other floor beside it from which the fort can be reached THROUGH
--     doors and hatches (locked ones cut DF's walk groups, not a beast's way);
--     in slices each report, whole again, in one go, at the marking itself;
--   * a door, hatch, floodgate, grate or bars beside open cavern is a way
--     too, never a barrier; a wall is one (then nothing touches), and a
--     raised drawbridge (its tile can't be walked: nothing touches);
--   * a cavern well's shaft (a one-tile hole over its lake) counts shut when
--     its hatch is built, linked to its lever and shut, or open with its
--     watcher running (it shuts it as a danger nears: `shafts`, said); so did a
--     rescue stair with only open air beside it (the walls round its foot
--     built) under a hatch built and locked: only a flier reaches either.
--     (0.113) Not any more: whether a beast breaks a locked hatch from below
--     is half known (0.118: over a stair it held once), so ai-cavern-lids says for every file what may be
--     broken, and such a shaft or stair counts OPEN (caverns_lids_on; off: as
--     before). A hatch once locked and then gone is reported (`hatch_lost`) and
--     set again; a new rescue stair is dug clear of the drop, so walls alone shut it;
--     (0.119, the owner's yes of 28 Dec) for the last tile alone a well's hatch that is LOCKED counts shut, no great beast
--     known below: `locked`, said. None is locked by itself: the breach asks for it (`lock`, ai-breach-lids).
--   * a survey not whole (cut, unread, too many ways) counts NOT closed;
--   * the way's own drawbridge is built, linked and RAISED first.
--   * (0.116) between two surveys ai-cavern-news watches for a way opened since: named at once, or a survey sooner.
--
--   switch(name)              a job's switch (the brain's, kept in the save): true unless off (apart: off unless on)
--   set_switches(t, dry_run)  the action: {name = bool}
--   advance(d, max_s)         a slice of the survey for the way's record d
--   verdict(d)                {complete, closed, open = {...}, n_open, shafts, locked, lock, tick, why}
--   breach_gate(d, st, set_pieces, dry_run, lock)  (lock: the wells' hatches may be locked for it) the breach step's answer, or nil to go on
--   report(out, d, st)        out.ways for the cavern_way section
--@ module = true

SWITCH_KEY = 'ai-overseer/caverns-switches'
SLICE_S = 0.06            -- a report's slice
FINAL_S = 6               -- the whole walk at the marking (guessed 1-2 s in a 192x192 fort)
FLOOD_MAX = 3000          -- tiles followed behind a door: more counts as reaching the fort
REFRESH = 7 * 1200        -- a finished pass looked at again after
REST_HELD = 28 * 1200     -- (0.115) and after this while a well's shaft, read anew at every report, keeps the answer "not shut"
CONTACTS_MAX = 60
SURVEY = SURVEY or nil    -- {key, pass, done}
local STAIR = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local OPEN_DOWN = {EMPTY = true, RAMP_TOP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local BREAKABLE = {'DOOR', 'HATCH', 'FLOODGATE', 'GRATE_WALL', 'GRATE_FLOOR', 'BARS_VERTICAL', 'BARS_FLOOR'}
local BREAKABLE_TOO = {WINDOW_ANY = 'WINDOW', STATUE = 'STATUE'}      -- the game's list, our word
local BREAKS = {}
for _, l in ipairs({BREAKABLE, BREAKABLE_TOO}) do for _, k in pairs(l) do BREAKS[k:lower()] = true end end

local function U() return reqscript('ai-util') end
local function CW() return reqscript('ai-cavern-way') end
local function NEWS() local ok, m = pcall(reqscript, 'ai-cavern-news'); return ok and type(m) == 'table' and m.look and m or nil end
local function BL() local ok, m = pcall(reqscript, 'ai-breach-lids'); return ok and type(m) == 'table' and m.shut and m or nil end
local function J() return reqscript('ai-cavern-junctions') end
local function B() return reqscript('ai-builder') end
local function okey(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
local function now() local ok, t = pcall(function() return U().abs_tick() end); return ok and t or 0 end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-cavern-ways'] = function(sc) if sc == SC_MAP_UNLOADED then SURVEY = nil end end
end

-- == The switches ==

function switch(name)
    local ok, d = pcall(function() return U().site_get(SWITCH_KEY, {}) end)
    local v = ok and type(d) == 'table' and d[name]
    if name == 'apart' or name == 'plugwells' or name == 'cut' or name == 'lost' or name == 'cutlids' or name == 'lidstair' or name == 'far' then return v == true end       -- (0.111) ships off: a save the brain has told nothing yet frees no way
    return not (ok and type(d) == 'table' and v == false)
end

function set_switches(t, dry_run)
    local d = {}
    for _, k in ipairs({'feet', 'breach', 'resite', 'sealed', 'cages', 'open', 'apart', 'plug', 'plugwells', 'cut', 'cutlids', 'lids', 'lidstair', 'lost', 'far', 'breachlids'}) do
        if type(t) == 'table' and t[k] == false then d[k] = false end
    end
    if type(t) == 'table' and t.apart == true then d.apart = true end
    if type(t) == 'table' and t.cut == true then d.cut = true end
    if type(t) == 'table' and t.lost == true then d.lost = true end
    if type(t) == 'table' and t.far == true then d.far = true end                  -- (0.115) and the far rescue
    if type(t) == 'table' and t.plugwells == true then d.plugwells = true end      -- (0.112) ships off as well
    if type(t) == 'table' and t.cutlids == true then d.cutlids = true end          -- (0.113) and this
    if type(t) == 'table' and t.lidstair == true then d.lidstair = true end        -- (0.118) and this
    if not dry_run then U().site_put(SWITCH_KEY, d) end
    return {ok = true, off = d, dry_run = dry_run or nil}
end

-- == Reading (tests replace these) ==

-- {cave, g, shape, wet, full (7/7)} of a tile, or nil
function make_reader()
    if READER_FN then return READER_FN() end
    local Jm = J()
    local rd = Jm.tile_reader()
    return function(x, y, z)
        local t = rd(x, y, z)
        if not t then return nil end
        return {cave = t.cave, g = t.g, shape = Jm.shape_of(t.tt), wet = (tonumber(t.flow) or 0) > 0, full = (tonumber(t.flow) or 0) >= 7}
    end
end

-- (0.110, 2.7) `read` for a caller that asks a tile's shape first and nothing more of rock and air:
-- those by their tile type alone. The way's report read some 230 tiles whole for its joined levels,
-- nearly all rock, at every report (most of its 60-100 ms).
function rock_first(read)
    local names = {}
    return function(x, y, z)
        local ok, shape = pcall(function()
            local tt = dfhack.maps.getTileType(x, y, z)
            if tt and names[tt] == nil then names[tt] = df.tiletype_shape[df.tiletype.attrs[tt].shape] or false end
            return tt and names[tt]
        end)
        if ok and (shape == 'WALL' or shape == 'EMPTY') then return {shape = shape} end
        return read(x, y, z)
    end
end

function map_blocks()
    if DIMS_FN then return DIMS_FN() end
    return df.global.world.map.x_count_block, df.global.world.map.y_count_block
end

local STAIR_TT = {}
local function stair_tt(tt)
    local v = STAIR_TT[tt]
    if v == nil then v = STAIR[J().shape_of(tt) or ''] == true; STAIR_TT[tt] = v end
    return v
end

-- (0.116) a tile something can swim or fly through, by its tile type: its water is asked where it lies beside the cavern
NO_ROCK = {}
function no_rock(tt)
    local v = NO_ROCK[tt]
    if v == nil then
        local s = J().shape_of(tt)
        v = s ~= nil and s ~= 'WALL' and s ~= '?'
        NO_ROCK[tt] = v
    end
    return v
end

-- visit(x, y, g) for each walkable tile of a block, and each other that is no rock; the cavern's own tiles left out ((0.111) they are
-- no way out of it, and each was asked for by name first: 50 ms of every report, and no pass was whole after 30 days in the game of 25 Dec)
-- (0.116) note: {shut(lx, ly), caves}: a tile of the fort's side that can't be walked now and may be one day (under water, a
-- constructed wall), and the cavern's own walk groups, counted, two tiles of each: for ai-cavern-news
local SHUT_TT = {}
local function shut_tt(tt)
    local v = false
    pcall(function()
        local shape = J().shape_of(tt)
        v = shape ~= nil and shape ~= 'WALL' and shape ~= 'EMPTY' and shape ~= 'RAMP_TOP' and shape ~= 'NONE'
        if not v and shape == 'WALL' then v = df.tiletype.attrs[tt].material == df.tiletype_material.CONSTRUCTION end
    end)
    SHUT_TT[tt] = v
    return v
end

function each_walkable(bx, by, z, visit, note)
    if CELLS_FN then return CELLS_FN(bx, by, z, visit) end
    local b = dfhack.maps.getTileBlock(bx * 16, by * 16, z)
    if not b then return end
    local w, tts, des = b.walkable, b.tiletype, b.designation
    local caves = note and note.caves
    for lx = 0, 15 do
        local row, tr, dr = w[lx], tts[lx], des and des[lx]
        for ly = 0, 15 do
            local g = row[ly]
            local known, tt, open = g ~= 0, nil, nil
            if not known then
                tt = tr[ly]
                known = STAIR_TT[tt]
                if known == nil then known = stair_tt(tt) end
                -- (0.116) no walk area, and yet no rock: open air, or a floor that may stand in deep water
                open = not known and no_rock(tt) or nil
            end
            if known or open then
                local f = dr and dr[ly]
                if not (f and (f.feature_global or f.feature_local)) then
                    visit(bx * 16 + lx, by * 16 + ly, g, open)
                    if open and note then
                        local v = SHUT_TT[tt]
                        if v == nil then v = shut_tt(tt) end
                        if v then note.shut(lx, ly) end
                    end
                elseif caves and g ~= 0 then
                    local c = caves[g]
                    if not c then caves[g] = {n = 1, x = bx * 16 + lx, y = by * 16 + ly, z = z}
                    else c.n = c.n + 1; c.x2, c.y2, c.z2 = bx * 16 + lx, by * 16 + ly, z end
                end
            elseif note then
                local v = SHUT_TT[tt]
                if v == nil then v = shut_tt(tt) end
                if v then
                    local f = dr and dr[ly]
                    if not (f and (f.feature_global or f.feature_local)) then note.shut(lx, ly) end
                end
            end
        end
    end
end

function fort_groups()
    if GROUPS_FN then return GROUPS_FN() end
    local out, n, of, main = {}, 0, {}, nil
    for _, u in ipairs(U().citizens(true)) do
        local g = dfhack.maps.getWalkableGroup(xyz2pos(u.pos.x, u.pos.y, u.pos.z))
        if g and g ~= 0 then
            if not out[g] then out[g], n = true, n + 1 end
            of[g] = (of[g] or 0) + 1
            if not main or of[g] > of[main] then main = g end
        end
    end
    return out, n, main          -- main: where most of them stand
end

-- doors, hatches and the like on these levels: {{x, y, z, type}}
function breakables(z1, z2)
    if BREAK_FN then return BREAK_FN(z1, z2) end
    local out = {}
    for _, k in ipairs(BREAKABLE) do
        for _, b in ipairs(df.global.world.buildings.other[k]) do
            if b.z >= z1 and b.z <= z2 then out[#out + 1] = {x = b.centerx, y = b.centery, z = b.z, type = k} end
        end
    end
    -- (0.118y) what else a beast breaks and nobody walks through: beside the cavern it was on no list at all
    for k, word in pairs(BREAKABLE_TOO) do
        pcall(function()
            for _, b in ipairs(df.global.world.buildings.other[k]) do
                if b.z >= z1 and b.z <= z2 then out[#out + 1] = {x = b.centerx, y = b.centery, z = b.z, type = word} end
            end
        end)
    end
    return out
end

-- the cavern wells' own shafts: {tiles = {key = true}, list = {{project_id, x, y, z, ok, state}}}
function well_shafts()
    if SHAFTS_FN then return SHAFTS_FN() end
    local WS, Bm = reqscript('ai-well-safety'), B()
    local out = {tiles = {}, list = {}}
    local watching = false
    pcall(function()
        local w = Bm.SHAFT_WATCH
        watching = w.on == true and w.timer ~= nil and not w.halted
            and (type(dfhack.timeout_active) ~= 'function' or dfhack.timeout_active(w.timer) ~= nil)
    end)
    for _, p in ipairs(Bm.load_projects().list or {}) do
        if WS.is_cavern_well(p) then
            local g = WS.geom(p)
            for z = g.hz, g.top do out.tiles[okey(g.x, g.y, z)] = true end
            if Bm.shaft_bottom_open(p) then
                local gs = Bm.shaft_gate_state(p)
                local st, h = gs.state, gs.hatch or {}
                out.list[#out.list + 1] = {project_id = p.id, x = g.x, y = g.y, z = g.hz, state = st,
                                           ok = st == 'closed' or (st == 'open' and watching),
                                           built = h.built == true, locked = h.built == true and h.closed == true and h.forbidden == true}
            end
        end
    end
    return out
end

-- == The walk ==

-- does the fort tile t at x, y, z open onto the cavern (own: tiles that are no
-- cavern)? 'open', 'air' (only open air on its own level: a flier's way) or nil
function touches(read, x, y, z, t, own)
    local function cave(dx, dy, dz)
        if own[okey(x + dx, y + dy, z + dz)] then return nil end
        local n = read(x + dx, y + dy, z + dz)
        return n and n.cave and n or nil
    end
    local air = nil
    for dy = -1, 1 do
        for dx = -1, 1 do
            if dx ~= 0 or dy ~= 0 then
                local n = cave(dx, dy, 0)
                if n and n.shape == 'EMPTY' and n.g == 0 and not n.wet then air = 'air'
                elseif n and n.shape ~= 'WALL' then return 'open' end
                if t.shape == 'RAMP' then
                    n = cave(dx, dy, 1)
                    if n and n.g ~= 0 then return 'open' end
                end
                n = cave(dx, dy, -1)
                if n and n.shape == 'RAMP' then return 'open' end
            end
        end
    end
    local n = cave(0, 0, 1)
    if n and OPEN_DOWN[n.shape or ''] then return 'open' end
    n = cave(0, 0, -1)
    if n ~= nil and n.shape ~= 'WALL' and OPEN_DOWN[t.shape or ''] then return 'open' end
    return air
end

-- a built, raised drawbridge on a lever: the one building nothing gets through. (0.118y) At the edge it is raised to alone:
-- the rest of its span stands open then (over a drop a flier goes up through it), and a retracting one shuts nothing.
function stands_up(b, x, y)
    local at = ({[0] = {x, b.x1}, {x, b.x2}, {y, b.y1}, {y, b.y2}})[tonumber(b.direction) or -1]      -- left, right, up, down
    return at ~= nil and at[1] == at[2]
end

function raised_bridge(x, y, z)
    if RAISED_FN then return RAISED_FN(x, y, z) end
    local ok, yes = pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        if not b or b:getType() ~= df.building_type.Bridge or b:getBuildStage() < b:getMaxBuildStage() then return false end
        return CW().bridge_up(b) and stands_up(b, x, y) and next(reqscript('ai-gates').lever_links()[b.id] or {}) ~= nil
    end)
    return ok and yes == true
end

-- (0.116) no walk area: water (what swims comes through) or open air (what flies). A flooded tunnel or an open shaft between
-- the lake and the fort was on no list: DF gives neither a walk area, and only walked tiles and stairs were looked at.
-- A fortification: at 7/7 alone, and only what swims (the wiki; DF's bug 3327).
function slit(t) return t.shape == 'FORTIFICATION' and not t.full end
function through_kind(t) return t.wet and not slit(t) and 'flooded tile' or OPEN_DOWN[t.shape or ''] and 'open drop' or nil end

-- Can the fort's walk (groups) be reached from x, y, z over the fort's side of
-- the rock, whatever door, hatch or other building stands on it? memo: tiles
-- known already ({[key] = bool}). Too far to tell: yes.
-- by_air (0.116): through water and open air too, as what swims or flies goes (its own memo)
function reaches_fort(read, x, y, z, groups, memo, by_air)
    local k0 = okey(x, y, z)
    if memo[k0] ~= nil then return memo[k0] end
    local seen, queue, head, hit = {[k0] = true}, {{x, y, z}}, 1, false
    local function through(nx, ny, nz, t)
        local k = okey(nx, ny, nz)
        if seen[k] or not t or t.cave or t.shape == 'WALL' or t.shape == 'FORTIFICATION' and not (by_air and t.full) then return end
        if t.shape == 'EMPTY' and t.g == 0 and not by_air then return end
        seen[k] = true
        if t.g == 0 and raised_bridge(nx, ny, nz) then return end
        queue[#queue + 1] = {nx, ny, nz}
    end
    while queue[head] do
        local p = queue[head]
        head = head + 1
        local t = read(p[1], p[2], p[3])
        if (t and groups[t.g]) or head > FLOOD_MAX or memo[okey(p[1], p[2], p[3])] then hit = true; break end
        local ramp = t and t.shape == 'RAMP'
        for dy = -1, 1 do
            for dx = -1, 1 do
                if dx ~= 0 or dy ~= 0 then
                    through(p[1] + dx, p[2] + dy, p[3], read(p[1] + dx, p[2] + dy, p[3]))
                    if ramp then through(p[1] + dx, p[2] + dy, p[3] + 1, read(p[1] + dx, p[2] + dy, p[3] + 1)) end
                    local n = read(p[1] + dx, p[2] + dy, p[3] - 1)
                    if n and n.shape == 'RAMP' then through(p[1] + dx, p[2] + dy, p[3] - 1, n) end
                end
            end
        end
        if by_air and t then
            local over = read(p[1], p[2], p[3] + 1)
            if over and OPEN_DOWN[over.shape or ''] then through(p[1], p[2], p[3] + 1, over) end
            if OPEN_DOWN[t.shape or ''] then through(p[1], p[2], p[3] - 1, read(p[1], p[2], p[3] - 1)) end
        elseif t and STAIR[t.shape or ''] then
            for _, dz in ipairs({-1, 1}) do
                local n = read(p[1], p[2], p[3] + dz)
                if n and STAIR[n.shape or ''] then through(p[1], p[2], p[3] + dz, n) end
            end
        end
    end
    for k in pairs(seen) do memo[k] = hit end
    return hit
end

local function key_of(d) return tostring(d.layer) .. '|' .. tostring(d.z_bottom) .. '|' .. tostring(d.z_top) .. '|' .. tostring(d.started) end

local function own_tiles(d, shafts)
    local own = {}
    for _, c in ipairs(CW().plan_cells(d.plan)) do own[okey(c.x, c.y, c.z)] = true end
    for k in pairs(shafts.tiles or {}) do own[k] = true end
    return own
end

local function new_pass(d)
    local z1, z2 = tonumber(d.z_bottom), tonumber(d.z_top)
    if not z1 or not z2 then error('the cavern\'s levels are not known') end
    local nx, ny = map_blocks()
    local groups, n, main = fort_groups()
    if n == 0 then error('no citizen\'s walk could be read') end
    local own = own_tiles(d, well_shafts())
    local N = NEWS()
    return {news = N and N.begin(main) or nil, pockets = {}, z1 = z1 - 1, z2 = z2 + 2, z = z1 - 1, bx = 0, by = 0, nx = nx, ny = ny, groups = groups, own = own,
            contacts = {}, at = now(), blocks = 0, memo = {}, air_memo = {}}
end

-- (0.112) Is there a cavern tile round a fort tile at all (3x3x3)? Each walkable tile of the fort was held against its 26
-- neighbours one by one, each read whole and named: 60 ms of nearly every report in the games of 25 Dec, a pass in some
-- 35 reports. Now each block's cavern tiles are noted once, and a block DF gives no cavern is none (its global_feature and
-- local_feature are -1). Only ever says no where touches() could find nothing: what can't be read is "maybe".
-- Kept for one slice (the rock may be dug before the next). -> may(x, y, z), quiet(bx, by, z)
-- (0.114) The tiles are noted only round a tile of the fort: quiet() asks the blocks' own word alone. In the fourth game
-- nearly every block of the cavern's levels was noted (and again in the next slice) with no fort tile near it: a pass
-- took ten reports, longer than its rest of seven days, so it never rested.
function cave_near()
    local kept = {}
    local function mask(bx, by, z)
        local k = bx + by * 4096 + z * 16777216
        local m = kept[k]
        if m ~= nil then return m end
        local ok, r = pcall(function()
            local b = dfhack.maps.getTileBlock(bx * 16, by * 16, z)
            if not b then return true end
            if b.global_feature == -1 and b.local_feature == -1 then return false end
            local des, out, any = b.designation, {}, false
            for lx = 0, 15 do
                local row = des[lx]
                for ly = 0, 15 do
                    local f = row[ly]
                    if f.feature_global or f.feature_local then out[lx * 16 + ly] = true; any = true end
                end
            end
            return any and out
        end)
        m = not ok or r
        kept[k] = m
        return m
    end
    local words = {}
    local function some(bx, by, z)          -- false: DF gives this block no cavern
        local k = bx + by * 4096 + z * 16777216
        local m = words[k]
        if m == nil then
            local ok, none = pcall(function()
                local b = dfhack.maps.getTileBlock(bx * 16, by * 16, z)
                return b ~= nil and b.global_feature == -1 and b.local_feature == -1
            end)
            m = not (ok and none)
            words[k] = m
        end
        return m
    end
    local function outside(bx, by) return bx < 0 or by < 0 end        -- (over the map's edge there is no tile)
    local function may(x, y, z)
        local lx, ly = x % 16, y % 16
        if lx > 0 and lx < 15 and ly > 0 and ly < 15 then       -- (all its neighbours in the block's own column)
            for dz = -1, 1 do
                local m = mask(x // 16, y // 16, z + dz)
                if m == true then return true end
                if m then
                    for i = (lx - 1) * 16, (lx + 1) * 16, 16 do
                        if m[i + ly - 1] or m[i + ly] or m[i + ly + 1] then return true end
                    end
                end
            end
            return false
        end
        for dz = -1, 1 do
            for nx = x - 1, x + 1 do
                for ny = y - 1, y + 1 do
                    local bx, by = nx // 16, ny // 16
                    if not outside(bx, by) then
                        local m = mask(bx, by, z + dz)
                        if m and (m == true or m[(nx % 16) * 16 + ny % 16]) then return true end
                    end
                end
            end
        end
        return false
    end
    local function quiet(bx, by, z, nx, ny)
        for dz = -1, 1 do
            for i = math.max(0, bx - 1), math.min(nx - 1, bx + 1) do
                for j = math.max(0, by - 1), math.min(ny - 1, by + 1) do
                    if some(i, j, z + dz) then return false end
                end
            end
        end
        return true
    end
    return may, quiet
end

-- a block's walk for the pass p: block(bx, by, z), and the reader
local function walker(p)
    local read = make_reader()
    local nxt, nyt = p.nx * 16, p.ny * 16
    local raw = read
    read = function(x, y, z)          -- a tile of the map that can't be read: the survey is not whole
        local t = raw(x, y, z)
        if not t and x >= 0 and y >= 0 and x < nxt and y < nyt then p.unread = okey(x, y, z) end
        return t
    end
    local may, quiet = cave_near()
    if READER_FN or CELLS_FN then may, quiet = nil, nil end
    local function still(bx, by, z) return quiet ~= nil and quiet(bx, by, z, p.nx, p.ny) end
    local N, W = p.news and NEWS() or nil, p.news
    local x0, x1, y0, y1                         -- the fort's side of this block, for the watch
    local note = N and {caves = W.counting and W.caves or nil, shut = function(lx, ly)
        if not x0 then x0, x1, y0, y1 = lx, lx, ly, ly return end
        if lx < x0 then x0 = lx elseif lx > x1 then x1 = lx end
        if ly < y0 then y0 = ly elseif ly > y1 then y1 = ly end
    end} or nil
    return function(bx, by, z)
        if still(bx, by, z) then return true end
        x0 = nil
        each_walkable(bx, by, z, function(x, y, g, open)          -- (open: water or air, no walk area)
            if note and not open then note.shut(x % 16, y % 16) end
            if #p.contacts >= CONTACTS_MAX or may and not may(x, y, z) or p.own[okey(x, y, z)] then return end
            local t = read(x, y, z)
            local how = t and not t.cave and touches(read, x, y, z, t, p.own)
            if how then
                local stair = STAIR[t.shape or '']
                local c = {x = x, y = y, z = z, kind = stair and 'stair' or g == 0 and through_kind(t) or 'floor', air = how == 'air' or nil}
                if p.groups[g] or stair or g ~= 0 and reaches_fort(read, x, y, z, p.groups, p.memo)
                        or (g ~= 0 or through_kind(t)) and reaches_fort(read, x, y, z, p.groups, p.air_memo, true) then p.contacts[#p.contacts + 1] = c
                elseif g ~= 0 and #p.pockets < CONTACTS_MAX then p.pockets[#p.pockets + 1] = c end      -- (0.116) no way yet: asked again by the watch
            end
        end, note)
        if x0 then N.ring(W, bx, by, z, x0, x1, y0, y1, p, still) end
    end, read
end

-- doors and hatches (a locked one can't be walked: the walk above passes it); only: {[block] = true} or nil for all
local function walk_breakables(p, read, only)
    for _, b in ipairs(breakables(p.z1, p.z2)) do
        if not p.own[okey(b.x, b.y, b.z)] and (not only or only[okey(b.x // 16, b.y // 16, b.z)]) then
            local t = read(b.x, b.y, b.z)
            local how = t and not t.cave and touches(read, b.x, b.y, b.z, t, p.own)
            if how then
                p.contacts[#p.contacts + 1] = {x = b.x, y = b.y, z = b.z, kind = b.type:lower(), air = how == 'air' or nil}
            end
        end
    end
end

-- blocks until max_s is over; true once the pass is whole
local function walk(p, max_s)
    local t0 = os.clock()
    local block, read = walker(p)
    local bx, by, z = p.bx, p.by, p.z
    local function rest() if p.news then NEWS().settle(p.news, bx, by, z) end end
    while p.z <= p.z2 do
        block(p.bx, p.by, p.z)
        p.blocks = p.blocks + 1
        if #p.contacts >= CONTACTS_MAX then p.cut = true; rest(); return true end
        p.bx = p.bx + 1
        if p.bx >= p.nx then p.bx, p.by = 0, p.by + 1 end
        if p.by >= p.ny then p.by, p.z = 0, p.z + 1 end
        if os.clock() - t0 >= max_s and p.z <= p.z2 then rest(); return false end
    end
    rest()
    walk_breakables(p, read)
    return true
end

-- (0.116) A few blocks walked again for ai-cavern-news, with the fort's walk of now: block(bx, by, z), read, and
-- finish(): the ways found there that the last survey had not, put on its list (their number); false: a door's tile not read
function part(d, S, groups)
    local D = S.done
    local p = {news = D.watch, pockets = {}, contacts = {}, memo = {}, air_memo = {}, groups = groups, own = own_tiles(d, well_shafts()),
               nx = D.nx, ny = D.ny, z1 = D.z1, z2 = D.z2}
    local walk1, read = walker(p)
    local done, n = {}, 0
    local function block(bx, by, z)
        p.unread, n = nil, n + 1
        done[okey(bx, by, z)] = true
        local none = walk1(bx, by, z)
        return p.unread == nil, none
    end
    local function finish()
        p.unread = nil
        if n > 0 then walk_breakables(p, read, done) end
        -- (a block walked again gives its pockets again: each stands on the list once)
        local has, list = {}, D.pockets or {}
        for _, c in ipairs(list) do has[okey(c.x, c.y, c.z)] = true end
        for _, c in ipairs(p.pockets) do
            if #list < CONTACTS_MAX and not has[okey(c.x, c.y, c.z)] then has[okey(c.x, c.y, c.z)] = true; list[#list + 1] = c end
        end
        D.pockets = list
        return add_ways(D, p.contacts), p.unread == nil
    end
    return block, finish
end

function add_ways(D, list)
    local has, new = {}, 0
    for _, c in ipairs(D.contacts) do has[okey(c.x, c.y, c.z)] = true end
    for _, c in ipairs(list) do
        if #D.contacts >= CONTACTS_MAX then D.cut = true; break end
        if not has[okey(c.x, c.y, c.z)] then has[okey(c.x, c.y, c.z)] = true; new = new + 1; D.contacts[#D.contacts + 1] = c end
    end
    return new
end

function advance(d, max_s, fresh)
    local key, t = key_of(d), now()
    if not SURVEY or SURVEY.key ~= key then SURVEY = {key = key} end
    local S = SURVEY
    -- (a sign stands until the survey it asked for is whole, not till that one's first slice: see verdict)
    local sign = S.sign or S.pass and S.pass.waits
    local ok, err = pcall(function()
        -- (however long the slices take: a report comes every ~1,300 ticks, and the marking walks it whole again)
        if S.pass and t < S.pass.at then S.pass = nil end
        if fresh then S.pass = nil end       -- whole in one go: nothing is dug behind its back
        if not S.pass then
            -- (0.116) the watch for a way opened since: named by the look itself, or a sign that asks for a survey sooner
            local since, N, due = S.done and t - S.done.at or -1, NEWS(), false
            if not fresh and N and since >= 0 and S.done.watch then due = N.look(d, S, t) end
            if not fresh and not due and since >= 0 and since < REFRESH then return end
            -- (0.115) In the game of 0.114 two shafts under hatches kept the way undug for good, and yet seven reports in
            -- ten paid a slice (60 ms) to learn what else is open. Nothing is dug on this answer: the marking walks it all anew.
            -- (a walk cut short or unread is not rested on; `kept`: past its week, no longer good for "shut", see verdict)
            if not fresh and not due and S.held and S.done and not S.done.cut and not S.done.unread
                    and t - S.done.at >= 0 and t - S.done.at < REST_HELD then
                S.done.kept = true
                return
            end
            S.pass = new_pass(d)
            S.pass.sign, S.pass.waits, S.sign = due and S.sign or nil, S.sign or sign, nil
        else         -- (r4) DF numbers its walk areas anew between two slices; the last survey, still asked meanwhile, needs them too
            local g, n = fort_groups()
            if n > 0 then
                S.pass.groups = g
                if S.done then S.done.groups, S.done.groups_at = g, t end
            end
        end
        if walk(S.pass, max_s) then
            local p, was = S.pass, S.done
            S.done = {contacts = p.contacts, cut = p.cut, unread = p.unread, groups = p.groups, groups_at = t, at = p.at, blocks = p.blocks,
                      watch = p.news, pockets = p.pockets, z1 = p.z1, z2 = p.z2, nx = p.nx, ny = p.ny}
            if p.news then NEWS().ready(S, p, was, t) end
            S.pass = nil
        end
    end)
    S.error = (not ok) and tostring(err):sub(1, 140) or nil
    if not ok then S.pass, S.done = nil, nil end
    return ok and S.pass == nil and S.done ~= nil
end

local function off_of() local ok, v = pcall(function() return B().elevation_offset() end); return ok and tonumber(v) or 0 end

-- What the last whole pass says now (each way looked at again).
function verdict(d)
    local S = SURVEY
    local out = {complete = false, closed = false, open = {}, n_open = 0, shafts = 0}
    if not S or S.key ~= key_of(d) or not S.done then
        out.why = S and S.error and ('the survey failed: ' .. S.error) or 'the ways between the cavern and the fort are still being surveyed'
        return out
    end
    out.tick = S.done.at
    if S.done.cut then out.why = ('more than %d tiles of the fort open onto the cavern'):format(CONTACTS_MAX - 1) end
    local unread
    local ok, err = pcall(function()
        local shafts = well_shafts()
        local own, raw = own_tiles(d, shafts), make_reader()
        local seen, memo, air_memo = {}, {}, {}
        local xt, yt = map_blocks()
        xt, yt = xt * 16, yt * 16
        -- (0.118y) a tile that can't be read is no wall: the answer is not whole then
        local function read(x, y, z)
            local t = raw(x, y, z)
            if not t and x >= 0 and y >= 0 and x < xt and y < yt then unread = okey(x, y, z) end
            return t
        end
        -- (0.118y) the fort's walk of now: DF numbers its walk areas anew at every door, and by the old numbers a door
        -- open to the fort was "walled off" (asked by the way's watcher between two reports). Read only before a way is
        -- let go as shut, and once a moment: an old number that still fits says "open", the safe side.
        local function apart_now(t)
            if S.done.groups[t.g] then return false end
            if S.done.groups_at ~= now() then
                local g, n = fort_groups()
                if n > 0 then S.done.groups, S.done.groups_at = g, now() end
            end
            return not S.done.groups[t.g]
        end
        for _, c in ipairs(S.done.contacts) do
            local t = read(c.x, c.y, c.z)
            local k = okey(c.x, c.y, c.z)
            local how = not t and 'open' or (not t.cave and t.shape ~= 'WALL' and touches(read, c.x, c.y, c.z, t, own)) or nil
            if seen[k] then how = nil end
            if how and t and c.kind == 'floor' and apart_now(t)
                    and not reaches_fort(read, c.x, c.y, c.z, S.done.groups, memo)
                    and not reaches_fort(read, c.x, c.y, c.z, S.done.groups, air_memo, true) then how = nil end      -- (a landing over an open shaft)
            -- (run dry or floored over since, its tile has a walk area: asked all the same, or one walled off stayed a way till the next survey)
            if how and t and (c.kind == 'flooded tile' or c.kind == 'open drop') and apart_now(t)
                    and not ((t.g ~= 0 or through_kind(t)) and reaches_fort(read, c.x, c.y, c.z, S.done.groups, air_memo, true)) then how = nil end
            -- (0.118w) a door, floodgate or hatch walled off on the fort's side: a beast that breaks it stands before the wall
            if how and t and BREAKS[c.kind] and apart_now(t)
                    and not reaches_fort(read, c.x, c.y, c.z, S.done.groups, memo)
                    and not reaches_fort(read, c.x, c.y, c.z, S.done.groups, air_memo, true) then how = nil end
            if how == 'air' and reqscript('ai-cavern-feet').capped(c.x, c.y, c.z) then
                seen[k], how = true, nil
                out.capped = (out.capped or 0) + 1
            end
            if how then
                seen[k] = true
                out.n_open = out.n_open + 1
                if #out.open < 5 then out.open[#out.open + 1] = {x = c.x, y = c.y, z = c.z, kind = c.kind} end
            end
        end
        S.held = nil
        local L, clear, to_lock = BL(), nil, {}
        for _, s in ipairs(shafts.list) do
            -- (0.113) shut, but by a hatch alone; one that comes out in another cavern is no way into this one (as before)
            local here = s.z - 1 >= (tonumber(d.z_bottom) or s.z) - 1 and s.z - 1 <= (tonumber(d.z_top) or s.z) + 1
            local lid = s.ok and here and not reqscript('ai-cavern-lids').holds(s, read)
            -- (0.119) locked, and no great beast known below: shut, for the last tile (nobody else asks this verdict)
            if lid and s.locked and L then
                if clear == nil then clear = L.beasts_clear() end
                if L.shut(s, clear) then lid, out.locked = false, (out.locked or 0) + 1 end
            end
            if s.ok and not lid then out.shafts = out.shafts + 1
            else
                out.n_open = out.n_open + 1
                S.held = true
                if here then to_lock[#to_lock + 1] = s end
                table.insert(out.open, 1, {x = s.x, y = s.y, z = s.z, kind = 'shaft', project_id = s.project_id, state = s.state, lid = lid or nil})
                out.open[6] = nil
            end
        end
        -- (nothing else is open: their hatches are all the last tile waits for)
        if L and #to_lock > 0 and #to_lock == out.n_open then out.lock = L.ask(to_lock) end
    end)
    if not ok then out.why = 'the ways could not be looked at again: ' .. tostring(err):sub(1, 100); return out end
    if S.done.unread then out.why = 'a tile of the map could not be read (' .. S.done.unread .. ')' end
    out.unread = unread             -- (0.118z) the last tile's job is not let go on past a door nobody could look behind
    if unread then out.why = 'a tile of the map could not be read (' .. unread .. ')' end
    out.complete = not S.done.cut and not S.done.unread and not unread
    if S.done.watch and next(S.done.watch.unread) then       -- (r4) a block that changed since, not read whole yet
        out.complete, out.why = false, 'a tile dug since the last survey could not be read'
    elseif S.done.watch and S.done.watch.error then          -- (0.116e) the last look broke off
        out.complete, out.why = false, 'what was dug since the last survey could not be looked at: ' .. S.done.watch.error
    end
    -- (0.115) kept while a shaft stood open: a way opened since is not on it, so once the shaft is shut it can't say "shut"
    if S.done.kept then
        out.complete, out.stale = false, true
        out.age_days = math.max(0, now() - S.done.at) // 1200
        if out.n_open == 0 then out.why = 'the ways between the cavern and the fort are being surveyed again: the last survey is old' end
    end
    local sign = S.sign or S.pass and S.pass.waits
    if sign and sign.joined and out.n_open == 0 then     -- (0.116) one walks from the fort into the cavern, and no way there is known
        out.complete, out.joined = false, true
        out.why = ('the fort\'s walk has joined the cavern\'s at x%d y%d elevation %d since the last survey: surveyed again soon')
            :format(sign.x, sign.y, sign.z + off_of())
    end
    if out.lock and (S.done.cut or S.done.unread or unread or sign and sign.joined) then out.lock = nil end      -- (0.119) no well shut for an answer not known
    if S.done.watch then out.watch = NEWS().words(S) end
    out.closed = out.complete and out.n_open == 0
    return out
end

function words(v)
    if v.closed then return 'every other way into the cavern is shut' end
    local w = v.open[1]
    if w then
        return ('%d way(s) between the cavern and the fort not shut by a wall or a raised bridge: a %s at x%d y%d elevation %d')
            :format(v.n_open, tostring(w.kind), w.x, w.y, w.z + off_of()) .. (w.lid and ' (' .. reqscript('ai-cavern-lids').WHY .. ')' or '')
            .. (v.lock and v.lock.why and ('; ' .. v.lock.why) or '')
            .. (v.stale and (' (the rest last looked at %d days ago: more may have opened since)'):format(tonumber(v.age_days) or 0) or '')
    end
    return tostring(v.why)
end

-- (0.109.2) The last tile marked and its mark gone again by the next look, over and over: B, winter 253 to
-- 257: 39 times in half a year (its gate lowered and raised each time), never dug. Three tries a day apart as
-- before; then one a season at first, the way shut meanwhile, and what the tile shows is said.
BREACH_MARKS = 3
BREACH_REST_DAYS = 28

function tile_words(p)
    local out = {}
    pcall(function()
        local t = B().tile_info(p.x, p.y, p.z)
        if t.warm then out[#out + 1] = 'warm stone' end
        if t.hidden then out[#out + 1] = 'not yet seen' end
        for dz = -1, 1 do for dy = -1, 1 do for dx = -1, 1 do
            local n = B().tile_info(p.x + dx, p.y + dy, p.z + dz)
            if n and (n.liquid or n.aquifer) and out[#out] ~= 'water beside it' then out[#out + 1] = 'water beside it' end
        end end end
    end)
    return #out > 0 and (' (' .. table.concat(out, ', ') .. ')') or ''
end

function mark_lost(d, st, set_pieces, dry_run)
    local n = tonumber(d.breach_marks) or 0
    if n < BREACH_MARKS then return nil end
    local since = now() - (tonumber(d.opened_tick) or 0)
    if since < 0 or since >= BREACH_REST_DAYS * 1200 * 2 ^ math.min(n - BREACH_MARKS, 3) then return nil end
    if not st.bridge_up and not dry_run then
        local okb, by = pcall(function() return CW().beyond(d, false) end)
        if okb and type(by) == 'table' and (tonumber(by.n) or 0) == 0 then set_pieces(st, true, false) end
    end
    return ('the game took its dig mark away %d times%s: asked again in some weeks'):format(n, tile_words(d.plan.door))
end

-- The breach step, asked: nil (go on: mark the last tile) or the step's answer.
function breach_gate(d, st, set_pieces, dry_run, lock)
    if not switch('breach') then return nil end
    local function wait(why, v)
        return {ok = false, rejected = true, waiting = true, nothing_to_do = true, ways = v,
                error = 'the last tile into the cavern waits: ' .. why}
    end
    if not (type(st.bridge) == 'table' and st.bridge.built and st.bridge_linked) then
        return wait('its drawbridge is not built and linked')
    end
    local lost = mark_lost(d, st, set_pieces, dry_run)
    if lost then return wait(lost) end
    advance(d, FINAL_S, true)
    local S = SURVEY
    if not S or S.pass or not S.done or S.done.at ~= now() then
        return wait(S and S.error and ('the survey failed: ' .. S.error) or 'the ways between the cavern and the fort could not be surveyed in one go')
    end
    local v = verdict(d)
    if not v.closed then
        if type(lock) == 'table' and v.lock and v.lock.can then       -- (0.119) lock: the wells the brain says can be spared
            local may = {}
            for _, id in ipairs(lock) do may[tonumber(id) or false] = true end
            for _, id in ipairs(v.lock.ids) do
                if not may[id] then return wait(('well %s opens there too since the last report'):format(tostring(id)), v) end
            end
            return BL().begin(v.lock.ids, dry_run)
        end
        return wait(words(v), v)
    end
    -- (0.110) seen raised once for this drawbridge, not again before every try (B: 39 rounds of it)
    local okn, once = pcall(function() return reqscript('ai-cavern-open').on() end)
    once = okn and once == true
    if once and st.bridge_up and st.bridge_risen ~= false and d.bridge_rose ~= st.bridge.id and not dry_run then
        d.bridge_rose = st.bridge.id
        U().site_put(CW().SITE_KEY, d)
    end
    -- (0.118y) on its way up yet (100 ticks): not seen raised, and nothing opens
    if st.bridge_up and st.bridge_risen == false then return wait('its drawbridge is still rising') end
    if not st.bridge_up and not (once and d.bridge_rose == st.bridge.id) then
        -- seen raised once before anything opens (a bridge that won't rise is no barrier)
        local okb, by = pcall(function() return CW().beyond(d, false) end)
        if not okb or type(by) ~= 'table' or (tonumber(by.n) or 0) > 0 then return wait('someone is in its tunnel') end
        if dry_run then return {ok = true, dry_run = true, stage = 'raise_for_breach'} end
        local r = set_pieces(st, true, false)
        if not r.ok then return wait(r.waits or 'its drawbridge would not rise') end
        return {ok = true, stage = 'raise_for_breach'}
    end
    return nil
end

-- (0.110 r2) The last tile's job waits: why it may not go on for the other ways, or nil.
-- fresh: the whole survey now (before the gate opens again); else what the last whole pass says.
function other_way(d, fresh)
    if not switch('breach') then return nil end
    if fresh then
        advance(d, FINAL_S, true)
        local S = SURVEY
        if not S or S.pass or not S.done then return 'the ways between the cavern and the fort could not be surveyed in one go' end
        local v = verdict(d)
        return not v.closed and words(v) or nil
    end
    local v = verdict(d)
    return ((tonumber(v.n_open) or 0) > 0 or v.stale or v.joined or v.unread) and words(v) or nil
end

-- The door is being built with the drawbridge up (a danger shut the way first):
-- lowered for its builder once it is safe, as the breach.
function open_for_door(d, st, set_pieces, dry_run, sealed)
    local function wait(why)
        return {ok = false, rejected = true, waiting = true, nothing_to_do = true, error = 'the way\'s door waits: ' .. why}
    end
    if sealed() then return wait('the caverns are sealed against a great beast') end
    local ok, why = pcall(function() return reqscript('ai-way-guard').blocked(st) end)
    if not ok or why then return wait(ok and why or 'the great beasts could not be read') end
    local near = CW().dangers_near(d.plan.out, CW().BREACH_CLEAR)
    if #near > 0 then return wait(tostring(near[1].name) .. ' is near the cavern side') end
    if dry_run then return {ok = true, dry_run = true, stage = 'open_for_door'} end
    local r = set_pieces(st, false, false)
    if not r.ok then return wait(r.waits or 'its drawbridge would not come down') end
    d.open_for, d.opened_tick = 'build', now()
    U().site_put(CW().SITE_KEY, d, true)          -- (the bridge is down already)
    CW().watch_start()
    return {ok = true, stage = 'open_for_door'}
end

local WANTED = {breach = true, breaching = true, bridge_link = true, bridge_linking = true, bridge_lever = true,
                bridge_lever_building = true}
function report(out, d, st)
    if type(st) == 'table' and BL() then      -- (0.119) the wells' hatches locked for the last tile: still wanted?
        pcall(function() BL().keep(st) end)
    end
    if type(out) ~= 'table' or type(st) ~= 'table' or st.breached or not WANTED[st.state or ''] then return end
    if not switch('breach') then return end
    advance(d, SLICE_S)
    out.ways = verdict(d)
    out.ways.words = words(out.ways)
end
