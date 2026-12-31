-- ai-builder-cistern-ground: the rock and the water as the cistern's search asks for them, each tile read once.
--
-- (0.117 speed) A part of ai-builder, loaded into its environment after 'cistern' (ai-builder.lua PARTS).
-- Game 7: the search of a grown fort's last ten levels had HUNT_MOST_S (120 s of work) and ended without an
-- answer, half the frames of 14 game days gone: from each site it walked the same rock again, 9 to 22 tiles
-- read whole for each tile of the way. Here a tile is read once and kept as a few bits, and after the first way
-- that found nothing on a level the rock is walked once from the water's side: a site it does not reach has no
-- way, without a walk of its own. The answers are those of the walks (tests/test_117_speed_cistern.py).

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-cistern-ground'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local ez = ez
local DIR8, capped = CISTERN_PART_LOCALS.DIR8, CISTERN_PART_LOCALS.capped      -- (0.118y) for cistern_sealed, at the end

local SOLID, STILL, RIVER, WET, CAPPED, HARD, UNDER = 1, 2, 4, 8, 16, 32, 64
local ROW = 4096                -- a tile's key: (y + 2) * ROW + x + 2
CISTERN_GROUND_TICKS = 1200     -- what was read is kept this long at most: the game goes on between two slices
CISTERN_GROUND = {SOLID = SOLID, STILL = STILL, RIVER = RIVER, WET = WET, CAPPED = CAPPED, HARD = HARD, UNDER = UNDER}

-- (0.118y) What DFHack's dig-now never digs (dig-now.cpp is_diggable), so no plug may be of it. A tree's root is a wall
-- like any other and counts as solid rock (solid_rock leaves out the trunk and what is built only).
PLUG_UNDUG = {ROOT = true, TREE = true, CONSTRUCTION = true}
PLUG_TRIES = 3           -- (0.118y) dig-now left the plug so often, whatever the tile: given up (it was asked till the stuck sweep, 84 days on)

local function bits_of(t)
    if not t then return 0 end
    local b = solid_rock(t) and SOLID or 0
    if t.subterranean == true and not t.outside then b = b | UNDER end
    if PLUG_UNDUG[t.material] then b = b | HARD end
    if t.liquid and not t.magma then
        b = b | WET
        if not t.salt and (t.depth or 0) >= 4 then
            b = b | ((t.material == 'RIVER' or t.material == 'BROOK') and RIVER or STILL)
        end
    end
    if not t.liquid and (t.shape == 'WALL' or t.shape == 'FLOOR') then b = b | CAPPED end
    return b
end

-- One search's ground. pause: its breath, or nil: a search under a deadline, which walks no level whole.
function cistern_ground(pause)
    local G = {reads = 0, walked = 0}
    local levels, rings, fields, failed, kept, at, turn

    local function forget()
        levels, rings, fields, failed, kept, at, turn = {}, {}, {}, {}, {}, now_tick(), (turn or 0) + 1
    end
    forget()

    -- after a pause: what is too old is read anew
    function G.back()
        local now = now_tick()
        if now < at or now - at >= CISTERN_GROUND_TICKS then forget() end
    end

    local function code(x, y, z)
        local lv = levels[z]
        if not lv then lv = {} levels[z] = lv end
        local k = (y + 2) * ROW + x + 2
        local b = lv[k]
        if not b then
            G.reads = G.reads + 1
            b = bits_of(tile_info(x, y, z))
            lv[k] = b
        end
        return b
    end
    G.code = code

    function G.is(x, y, z, bit) return code(x, y, z) & bit ~= 0 end

    -- the 8 neighbours together, as two bits: 1 all rock, 2 all rock or water
    local function ring(x, y, z)
        local lv = rings[z]
        if not lv then lv = {} rings[z] = lv end
        local k = (y + 2) * ROW + x + 2
        local r = lv[k]
        if not r then
            local all, either = SOLID, SOLID
            for dy = -1, 1 do
                for dx = -1, 1 do
                    if dx ~= 0 or dy ~= 0 then
                        local b = code(x + dx, y + dy, z)
                        all = all & b
                        if b & (SOLID | WET) == 0 then either = 0 end
                    end
                end
                if either == 0 then all = 0 break end
            end
            r = all | either << 1
            lv[k] = r
        end
        return r
    end
    function G.ring_solid(x, y, z) return ring(x, y, z) & 1 ~= 0 end
    function G.ring_plug(x, y, z) return ring(x, y, z) & 2 ~= 0 end

    -- an answer about the water at a tile, asked once: name, tile, fn(x, y, z)
    function G.once(name, x, y, z, fn)
        local k = name .. x .. ',' .. y .. ',' .. z
        local r = kept[k]
        if not r then
            local mine = turn
            r = table.pack(fn(x, y, z))
            if mine == turn then kept[k] = r end
        end
        return table.unpack(r, 1, r.n)
    end

    -- Level z walked from the water's side: tile key -> how many tiles a tunnel from there needs, the plug the last,
    -- through rock with rock all round (cap: held down from above too). want: the waters that count. nil: given up.
    local function field(z, want, cap, box, most)
        local mine, dist, queue, head = turn, {}, {}, 1       -- (the plugs first)
        for y = box.y1, box.y2 do
            if pause then pause(true) end
            for x = box.x1, box.x2 do
                if code(x, y, z) & (SOLID | HARD) == SOLID and (code(x + 1, y, z) | code(x - 1, y, z) | code(x, y + 1, z) | code(x, y - 1, z)) & want ~= 0
                        and ring(x, y, z) & 2 ~= 0 then
                    queue[#queue + 1] = {x, y, 1}
                end
            end
        end
        while head <= #queue do
            if pause and head % 64 == 0 then pause(true) end
            local q = queue[head]
            queue[head] = false
            head = head + 1
            local n = q[3] + 1
            if n <= most then
                for i = 1, 4 do
                    local nx = q[1] + (i == 1 and 1 or i == 2 and -1 or 0)
                    local ny = q[2] + (i == 3 and 1 or i == 4 and -1 or 0)
                    local k = (ny + 2) * ROW + nx + 2
                    if not dist[k] and nx >= box.x1 and nx <= box.x2 and ny >= box.y1 and ny <= box.y2
                            and code(nx, ny, z) & SOLID ~= 0 and ring(nx, ny, z) & 1 ~= 0
                            and (not cap or code(nx, ny, z + 1) & CAPPED ~= 0) then
                        dist[k] = n
                        queue[#queue + 1] = {nx, ny, n}
                    end
                end
            end
        end
        return mine == turn and dist or nil
    end

    -- May a tunnel from the tiles round c (x1, y1, x2, y2; rock itself, rock round it) reach such water in
    -- maxlen tiles? false: surely not. Known once a way on this level was walked in vain (G.vain).
    local function walked(z, maxlen, want, cap)
        local key = z .. '|' .. want .. (cap and 'c' or '') .. '|' .. maxlen
        local f = fields[key]
        if f == nil then
            local w, h = map_size()
            G.walked = G.walked + 1
            f = field(z, want, cap, {x1 = math.max(0, G.box.x1 - maxlen - 1), y1 = math.max(0, G.box.y1 - maxlen - 1),
                                     x2 = math.min(w - 1, G.box.x2 + maxlen + 1), y2 = math.min(h - 1, G.box.y2 + maxlen + 1)}, maxlen)
            fields[key] = f
        end
        return f
    end

    -- (0.118z) A tunnel of up to maxlen tiles to such water, led by the level walked from its side: each site's own walk
    -- went over the whole disc (110 tiles: 15 s and 900 MB a fort level). As short as that one's. path of {x, y, n, from},
    -- or nil; second answer false: the level could not be walked. free(x, y): may the tunnel be there at all?
    function G.led(c, z, maxlen, want, free)
        local f = pause and G.box and walked(z, maxlen, want)
        if not f then return nil, false end
        local rows, best, low, high = {}, {}, math.huge, 0        -- by the length of the whole tunnel; the last found first
        local function put(x, y, n, from)
            local k = (y + 2) * ROW + x + 2
            local h = f[k] or (from and from[5] == 2 and code(x, y, z) & (SOLID | HARD) == SOLID and 1)
            local all = h and n - 1 + h
            if not all or all > maxlen or best[k] and best[k] <= n or not free(x, y) then return end
            best[k] = n
            if not rows[all] then rows[all] = {} end
            table.insert(rows[all], {x, y, n, from, h, k})
            low, high = math.min(low, all), math.max(high, all)
        end
        for x = c.x1, c.x2 do put(x, c.y1 - 1, 1) put(x, c.y2 + 1, 1) end
        for y = c.y1, c.y2 do put(c.x1 - 1, y, 1) put(c.x2 + 1, y, 1) end
        local looked = 0
        while low <= high do
            local row = rows[low]
            local q = row and table.remove(row)
            if not q then low = low + 1
            elseif best[q[6]] == q[3] then
                looked = looked + 1
                if looked % 16 == 0 then pause(true) end
                local x, y, n = q[1], q[2], q[3]
                if q[5] == 1 then
                    if ring(x, y, z) & 2 ~= 0 and (code(x + 1, y, z) | code(x - 1, y, z) | code(x, y + 1, z) | code(x, y - 1, z)) & want ~= 0 then
                        return q, true
                    end
                else
                    put(x + 1, y, n + 1, q) put(x - 1, y, n + 1, q) put(x, y + 1, n + 1, q) put(x, y - 1, n + 1, q)
                end
            end
        end
        return nil, true
    end

    function G.may(c, z, maxlen, want, cap)
        if not pause or not G.box or not failed[z .. '|' .. want .. (cap and 'c' or '') .. '|' .. maxlen] then return true end
        local f = walked(z, maxlen, want, cap)
        if not f then return true end
        local function there(x, y)
            -- (a tile beside the room that is no rock may stand in for one: that way is walked)
            return f[(y + 2) * ROW + x + 2] ~= nil or code(x, y, z) & SOLID == 0
        end
        for x = c.x1, c.x2 do if there(x, c.y1 - 1) or there(x, c.y2 + 1) then return true end end
        for y = c.y1, c.y2 do if there(c.x1 - 1, y) or there(c.x2 + 1, y) then return true end end
        return false
    end
    function G.vain(z, maxlen, want, cap)
        failed[z .. '|' .. want .. (cap and 'c' or '') .. '|' .. maxlen] = true
    end
    return G
end

-- (0.104.145) Is the cistern still closed where the water goes? The room's
-- ring (rock but the well's stair and the corner or tunnel), rock under the
-- room, a floor or wall over it but the well; the tunnel and shaft rock all
-- round. Returns ok, where (in words) when not.
-- (0.104.168) and, when not, every open spot found: {x, y, z, fix = 'wall' |
-- 'floor' | nil (nothing the AI can build there), words}, so the AI can close
-- them itself (cistern_close_gaps); `where` is still the first.
-- (r2h1) The water works' outlets from this cistern: the muddied farm
-- level fed from a river-fed cistern (ai-waterworks plan_irrigation, its plan
-- `cistern_fed`) cuts its plug through the room's wall, its own floodgate in
-- its tunnel (that tunnel checked by the water works). Its plug and tunnel
-- are no gap in the cistern's wall: {["x,y,z"] = true}.
function cistern_outlets(p)
    local out = {}
    pcall(function()
        local st = reqscript('ai-waterworks').load_state()
        local wk = type(st) == 'table' and type(st.works) == 'table' and st.works.irrigation or nil
        local q = type(wk) == 'table' and wk.plan or nil
        if type(q) ~= 'table' or type(q.cistern_fed) ~= 'table' or wk.stage == 'retired' then return end
        local f = q.cistern_fed
        if f.x1 ~= p.cistern.x1 or f.y1 ~= p.cistern.y1 or f.z ~= p.cistern.z then return end
        for _, list in ipairs({{q.plug or {}}, q.upstream or {}, {q.gate or {}}}) do
            for _, c in ipairs(list) do
                if c.x and c.y and c.z then out[c.x .. ',' .. c.y .. ',' .. c.z] = true end
            end
        end
    end)
    return out
end

function cistern_sealed(p, stage)
    local d_stage_hole = stage == 'hole' or stage == 'well' or stage == 'done'
    local c, z = p.cistern, p.cistern.z
    local zi = p.intake_z or z
    local open_ = cistern_outlets(p)
    local function mark(x, y, zz) open_[x .. ',' .. y .. ',' .. zz] = true end
    local outlet_parts = p.drain and {p.drain.overflow, p.drain.drain, p.drain.basin} or {}
    for _, part in ipairs(outlet_parts) do
        for _, cell in ipairs(part) do mark(cell.x, cell.y, cell.z) end
    end
    for yy = c.y1, c.y2 do for xx = c.x1, c.x2 do mark(xx, yy, z) end end
    for _, t in ipairs(p.tunnel_path or {}) do mark(t.x, t.y, zi) end
    if p.shaft then
        for zz = z, zi do mark(p.shaft.x, p.shaft.y, zz) end
    end
    local function closed(x, y, zz)
        if open_[x .. ',' .. y .. ',' .. zz] then return true end
        local t = tile_info(x, y, zz)
        -- (review) any wall holds water, a built one too (the player's repair)
        return (t ~= nil and t.shape == 'WALL' and not t.liquid)
            or (t and t.liquid and zz == zi and x == p.water.x and y == p.water.y)
    end
    local function where(x, y, zz) return ('x%d y%d elevation %d'):format(x, y, ez(zz)) end
    -- (0.104.168) every gap collected (each tile once), not just the first
    local gaps, seen_gap = {}, {}
    local function gap(fix, words, x, y, zz)
        local k = x .. ',' .. y .. ',' .. zz
        if seen_gap[k] then return end
        seen_gap[k] = true
        table.insert(gaps, {x = x, y = y, z = zz, fix = fix, words = words .. where(x, y, zz)})
    end
    for _, part in ipairs(outlet_parts) do
        for _, cell in ipairs(part) do
            for _, e in ipairs(DIR8) do
                local x, y, zz = cell.x + e[1], cell.y + e[2], cell.z
                if not closed(x, y, zz) then gap('wall', 'the overflow wall is open at ', x, y, zz) end
            end
            local x, y, zz = cell.x, cell.y, cell.z + 1
            if not open_[x .. ',' .. y .. ',' .. zz] and not capped(tile_info(x, y, zz)) then
                gap('floor', 'the overflow roof is open at ', x, y, zz)
            end
        end
    end
    -- the room: its ring and what lies under and over it
    for yy = c.y1 - 1, c.y2 + 1 do
        for xx = c.x1 - 1, c.x2 + 1 do
            local inside = xx >= c.x1 and xx <= c.x2 and yy >= c.y1 and yy <= c.y2
            if not inside and not closed(xx, yy, z) then gap('wall', 'the cistern\'s wall is open at ', xx, yy, z) end
            if inside then
                local here = tile_info(xx, yy, z)
                if here and (here.shape == 'EMPTY' or here.shape == 'RAMP_TOP' or here.shape == 'STAIR_DOWN'
                        or here.shape == 'STAIR_UPDOWN' or here.shape == 'RAMP')
                        and not (xx == p.well.x and yy == p.well.y and d_stage_hole) then
                    gap('floor', 'the cistern\'s floor is open at ', xx, yy, z)
                end
                if not (xx == p.well.x and yy == p.well.y) and not capped(tile_info(xx, yy, z + 1)) then
                    gap('floor', 'the cistern\'s roof is open at ', xx, yy, z + 1)
                end
            end
        end
    end
    -- the tunnel (under pressure): rock all round, over and under; the plug's water side excepted
    local path = p.tunnel_path or {}
    for i = 1, #path - 1 do
        local q = path[i]
        for _, e in ipairs(DIR8) do
            local nx, ny = q.x + e[1], q.y + e[2]
            local zz = zi
            local inroom = zi == z and nx >= c.x1 and nx <= c.x2 and ny >= c.y1 and ny <= c.y2
            if not inroom and not closed(nx, ny, zz) then
                -- (water beside the plug's neighbours is the source itself)
                local t = tile_info(nx, ny, zz)
                if not (t and t.liquid and math.abs(nx - p.plug.x) <= 1 and math.abs(ny - p.plug.y) <= 1) then
                    gap('wall', 'the cistern\'s tunnel is open at ', nx, ny, zz)
                end
            end
        end
        if p.shaft and not capped(tile_info(q.x, q.y, zi + 1)) then
            gap('floor', 'the tunnel\'s roof is open at ', q.x, q.y, zi + 1)
        end
    end
    -- the tunnel's own tiles: dug floors (a channel or a stair would let it down)
    for i = 1, #path - 1 do
        local q = tile_info(path[i].x, path[i].y, zi)
        if q and (q.shape == 'EMPTY' or q.shape == 'RAMP_TOP' or q.shape == 'STAIR_DOWN' or q.shape == 'STAIR_UPDOWN') then
            gap('floor', 'the cistern\'s tunnel floor is open at ', path[i].x, path[i].y, zi)
        end
    end
    -- the shaft: rock all round on every level, the corner diagonal at the bottom
    if p.shaft then
        local foot = tile_info(p.shaft.x, p.shaft.y, z)
        if foot and foot.shape ~= 'STAIR_UP' and foot.shape ~= 'WALL' then
            gap(nil, 'the shaft\'s foot is open below at ', p.shaft.x, p.shaft.y, z)
        end
        for zz = z, zi do
            for _, e in ipairs(DIR8) do
                local nx, ny = p.shaft.x + e[1], p.shaft.y + e[2]
                local ok_ = closed(nx, ny, zz) or (zz == z and p.corner and nx == p.corner.x and ny == p.corner.y)
                if not ok_ then gap('wall', 'the cistern\'s shaft is open at ', nx, ny, zz) end
            end
        end
        if not capped(tile_info(p.shaft.x, p.shaft.y, zi + 1)) then
            gap('floor', 'the shaft\'s top is open at ', p.shaft.x, p.shaft.y, zi + 1)
        end
    end
    if #gaps > 0 then return false, gaps[1].words, gaps end
    return true
end
