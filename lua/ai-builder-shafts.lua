-- ai-builder-shafts: (0.120, package 2a) stairs of more than one tile, the record of each shaft (ai-shafts.lua) and the rock
-- kept for a second staircase, as the rest of the builder asks for them.
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment.

if not PART_VERSIONS then qerror('ai-builder-shafts is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-shafts'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local info = info

-- A stair of one tile has no `steps` and reads as it always did.
function shafts() return reqscript('ai-shafts') end

-- the steps of a stair that reach its foot: those are dug deeper together (the middle's alone when it went down first)
function foot_steps(stair)
    if type(stair.steps) ~= 'table' or not stair.z_bottom then return {{0, 0}} end
    local out = {{0, 0}}
    for _, s in ipairs(stair.steps) do
        if (s[1] ~= 0 or s[2] ~= 0) and stair_shape(stair.x + s[1], stair.y + s[2], stair.z_bottom) then table.insert(out, s) end
    end
    return out
end

-- The cells that take a stair down to z: 'i' on an up-only bottom, 'i' between, 'u' on z; dx, dy for a step beside the anchor.
function extension_cells_of(stair, z)
    local steps, cells = foot_steps(stair), {}
    local function put(zz, text)
        for _, s in ipairs(steps) do
            table.insert(cells, {z = zz, text = text, dx = s[1] ~= 0 and s[1] or nil, dy = s[2] ~= 0 and s[2] or nil})
        end
    end
    for _, s in ipairs(steps) do
        local up = stair.bottom_shape == 'STAIR_UP'
        if s[1] ~= 0 or s[2] ~= 0 then up = stair_shape(stair.x + s[1], stair.y + s[2], stair.z_bottom) == 'STAIR_UP' end
        if up then
            table.insert(cells, {z = stair.z_bottom, text = 'i', dx = s[1] ~= 0 and s[1] or nil, dy = s[2] ~= 0 and s[2] or nil})
        end
    end
    for zz = stair.z_bottom - 1, z + 1, -1 do put(zz, 'i') end
    put(z, 'u')
    return cells
end

-- Stairs side by side read as one; the column its levels already hang on stays the anchor of an old one.
function one_stair_each(list)
    -- a column nobody stands beside is not in the list: the 8 round each stair are looked at
    local touch, all, have, given = false, {}, {}, list
    for _, st in ipairs(list) do table.insert(all, st); have[st.x * 100000 + st.y] = true end
    for i = 1, math.min(#list, STAIR_SAMPLE_LEVELS) do
        local st = list[i]
        for dx = -1, 1 do
            for dy = -1, 1 do
                local x, y = st.x + dx, st.y + dy
                if not have[x * 100000 + y] and st.z_top and st.z_bottom then
                    for z = st.z_top, st.z_bottom, -1 do
                        if stair_shape(x, y, z) then
                            local zt, zb = stair_run(x, y, z)
                            if zt - zb >= 1 then
                                have[x * 100000 + y] = true
                                table.insert(all, {x = x, y = y, z_top = zt, z_bottom = zb, count = 0, len = zt - zb, k = x * 100000 + y, beside = true,
                                                   citizen_z = st.citizen_z, bottom_shape = stair_shape(x, y, zb)})
                                break
                            end
                        end
                    end
                end
            end
        end
    end
    list = all
    for i, a in ipairs(list) do
        for j = i + 1, #list do
            if math.max(math.abs(a.x - list[j].x), math.abs(a.y - list[j].y)) <= 1 then touch = true break end
        end
    end
    if not touch then return given end
    local ok, out = pcall(function()
        local S = shafts()
        local rec = S.load()
        if type(rec.list) ~= 'table' then return given end
        local known = {list = {}}
        for _, s in ipairs(rec.list) do table.insert(known.list, s) end
        local okf, store = pcall(load_floors)
        for _, f in ipairs(okf and type(store) == 'table' and type(store.floors) == 'table' and store.floors or {}) do
            local st = type(f.stair) == 'table' and f.stair or {}
            if math.tointeger(st.x) and math.tointeger(st.y) and math.tointeger(f.z) and not S.at(known, st.x, st.y) then
                table.insert(known.list, {id = -1, x = st.x, y = st.y, steps = {{0, 0}}, z_top = f.z, z_bottom = f.z, state = 'open'})
            end
        end
        local got = {}
        for _, st in ipairs(S.group(list, known)) do if not st.beside or st.steps then st.beside = nil; table.insert(got, st) end end
        return got
    end)
    if ok and type(out) == 'table' then return out end
    return given
end

-- does the stair hold a column at (x, y)?
function stair_holds(st, x, y)
    if st.x == x and st.y == y then return true end
    for _, s in ipairs(type(st.steps) == 'table' and st.steps or {}) do if st.x + s[1] == x and st.y + s[2] == y then return true end end
    return false
end

-- (package 2b) The steps beside the middle of a staircase that a level on z hung on it leaves alone: set[dx][dy], or nil for
-- one tile. From the record, dug or only planned.
function steps_here(x, y, z)
    local ok, out = pcall(function()
        local set, S = {}, shafts()
        for _, s in ipairs(S.peek().list) do
            if s.x == x and s.y == y and (s.state == 'open' or s.state == 'marked') and (s.plan or #s.steps > 1) then
                local zt, zb = z, z
                for zz = s.z_top, s.z_bottom, -1 do if stair_shape(x, y, zz) then zt, zb = stair_run(x, y, zz) break end end
                for _, d in ipairs(steps_on({x = x, y = y, z_top = zt, z_bottom = zb, steps = s.steps}, z) or {}) do
                    if d[1] ~= 0 or d[2] ~= 0 then add(set, d[1], d[2]) end
                end
            end
        end
        return next(set) and set or false
    end)
    return ok and out or nil
end

-- A level given up takes its marks off: the record goes no deeper than the stair stands, or than another live level still marks.
function shaft_cut_back(p, data)
    return pcall(function()
        if type(p.stair) ~= 'table' or type(p.stairs) ~= 'table' or #p.stairs == 0 then return end
        local S = shafts(); local rec = S.load()
        local s = S.at(rec, p.stair.x, p.stair.y)
        if not s then return end
        local low
        for z = s.z_top, s.z_bottom, -1 do
            if stair_shape(s.x, s.y, z) then local _, zb = stair_run(s.x, s.y, z); low = zb break end
        end
        if not low then return end
        for _, q in ipairs(data.list) do
            if q ~= p and q.phase == 'dig' and type(q.stair) == 'table' and q.stair.x == p.stair.x and q.stair.y == p.stair.y then
                for _, c in ipairs(type(q.stairs) == 'table' and q.stairs or {}) do low = math.min(low, c.z) end
            end
        end
        if low <= s.z_bottom then return end
        for _, o in ipairs(rec.list) do if o.id == s.id then o.z_bottom = low end end
        S.save(rec)
    end)
end

-- Writes a shaft into the record (never fails the caller).
function shaft_put(s)
    return pcall(function()
        local S = shafts()
        local rec = S.load()
        local okt, now = pcall(now_tick)
        s.made = s.made or (okt and now) or nil
        S.put(rec, s)
        S.save(rec)
    end)
end

-- (0.120, package 2a) The ground of a second staircase, 3x3 with its walls, kept from the first day beside a hall's line
-- (ai-shafts find_reserve). nil and why when no such rock stands.
SHAFT_KEEP_S = 1.5
function keep_second_shaft(main_x, main_y, z_top, z_bottom)
    local S = shafts()
    local rec = S.load()
    local main = S.at(rec, main_x, main_y) or {x = main_x, y = main_y}
    local okt, tick = pcall(now_tick)
    local seed = math.tointeger(tonumber((site_get(SITE_SEED_KEY or 'ai-overseer/found_seed') or {}).seed)) or 1
    local w, h = map_size()
    local function sound(x1, y1, x2, y2, z)
        if x1 < 2 or y1 < 2 or x2 > w - 3 or y2 > h - 3 then return false end
        for x = x1, x2 do for y = y1, y2 do if not natural_wall(info(x, y, z)) then return false end end end
        return true
    end
    local till = os.clock() + SHAFT_KEEP_S
    local found, why = S.find_reserve(main, seed, sound, {z_hi = z_top - 1, z_lo = math.max(1, z_bottom - MAX_LEVELS_BELOW),
                                                          late = function() return os.clock() > till end})
    if not found then return nil, why end
    local kept = S.reserve(rec, main, found, okt and tick or nil)
    S.save(rec)
    return kept
end

-- (0.120) A work's own stair is no stair of the fort: the miners' way down to the water reserve (35 levels, in rock kept off every
-- dig) was the longest column of four drawn forts on region4, was taken for the main stair, and every new level beside it refused.
-- True when more than half of the column lies in rock kept off (ai-util dig_keep_off); its gallery's edge alone doesn't count.
function work_stair(st)
    local ok, yes = pcall(function()
        local U, kept, all = reqscript('ai-util'), 0, 0
        if type(U.KEEP_OFF) ~= 'table' or next(U.KEEP_OFF) == nil then return false end
        for z = st.z_bottom, st.z_top do
            all = all + 1
            local k = st.x .. ',' .. st.y .. ',' .. z
            for _, r in pairs(U.KEEP_OFF) do if r.tiles and r.tiles[k] then kept = kept + 1 break end end
        end
        return kept * 2 > all
    end)
    return ok and yes == true
end

-- find_stairs' columns without the works' own; none left: the main shaft on record where it stands, else the list as it came.
function fort_stairs(list, citizen_z)
    local out = {}
    for _, st in ipairs(list) do if not work_stair(st) then table.insert(out, st) end end
    if #out > 0 then return #out == #list and list or out end
    pcall(function()
        for _, s in ipairs(shafts().load().list) do
            if s.role == 'main' and (s.state == 'open' or s.state == 'marked') then
                for z = s.z_top, s.z_bottom, -1 do
                    if stair_shape(s.x, s.y, z) then
                        local zt, zb = stair_run(s.x, s.y, z)
                        if zt > zb then
                            table.insert(out, {x = s.x, y = s.y, z_top = zt, z_bottom = zb, count = 1, len = zt - zb, k = s.x * 100000 + s.y,
                                               citizen_z = citizen_z, bottom_shape = stair_shape(s.x, s.y, zb)})
                        end
                        return
                    end
                end
            end
        end
    end)
    return #out > 0 and out or list
end
