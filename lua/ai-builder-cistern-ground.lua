-- ai-builder-cistern-ground: the rock and the water as the cistern's search asks for them, each tile read once.
--
-- (0.117 speed) A part of ai-builder, loaded into its environment after 'cistern' (ai-builder.lua PARTS).
-- Game 7: the search of a grown fort's last ten levels had HUNT_MOST_S (120 s of work) and ended without an
-- answer, half the frames of 14 game days gone: from each site it walked the same rock again, 9 to 22 tiles
-- read whole for each tile of the way. Here a tile is read once and kept as a few bits, and after the first way
-- that found nothing on a level the rock is walked once from the water's side: a site it does not reach has no
-- way, without a walk of its own. The answers are those of the walks (tests/test_117_speed_cistern.py).

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-cistern-ground'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local SOLID, STILL, RIVER, WET, CAPPED, HARD = 1, 2, 4, 8, 16, 32      -- (0.118y) HARD: rock dig-now leaves (no plug)
local ROW = 4096                -- a tile's key: (y + 2) * ROW + x + 2
CISTERN_GROUND_TICKS = 1200     -- what was read is kept this long at most: the game goes on between two slices
CISTERN_GROUND = {SOLID = SOLID, STILL = STILL, RIVER = RIVER, WET = WET, CAPPED = CAPPED, HARD = HARD}

-- (0.118y) What DFHack's dig-now never digs (dig-now.cpp is_diggable), so no plug may be of it. A tree's root is a wall
-- like any other and counts as solid rock (solid_rock leaves out the trunk and what is built only).
PLUG_UNDUG = {ROOT = true, TREE = true, CONSTRUCTION = true}

local function bits_of(t)
    if not t then return 0 end
    local b = solid_rock(t) and SOLID or 0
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
    function G.may(c, z, maxlen, want, cap)
        local key = z .. '|' .. want .. (cap and 'c' or '') .. '|' .. maxlen
        if not pause or not G.box or not failed[key] then return true end
        local f = fields[key]
        if f == nil then
            local w, h = map_size()
            G.walked = G.walked + 1
            f = field(z, want, cap, {x1 = math.max(0, G.box.x1 - maxlen - 1), y1 = math.max(0, G.box.y1 - maxlen - 1),
                                     x2 = math.min(w - 1, G.box.x2 + maxlen + 1), y2 = math.min(h - 1, G.box.y2 + maxlen + 1)}, maxlen)
            if not f then return true end
            fields[key] = f
        end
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
