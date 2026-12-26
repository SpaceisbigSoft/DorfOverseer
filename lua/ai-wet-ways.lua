-- ai-wet-ways (0.116): the ways into the fort that nobody walks and something can swim. Measured, nothing is built.
--
-- The gate scan (ai-gates-scan explore) follows what can be walked, by the tile's shape. A lake or a flooded shaft of
-- more than one level is open space under water above its bed: no walk, so a hall beside it had no entrance there and
-- nothing said so. Three such ways, each only where the water is 4/7 or deeper and leads on to the open or a cavern:
--   water          open space full of water beside the fort's floor
--   fortification  one wholly under water (7/7): the wiki (Fortification, bug 3327) says swimmers pass it; at 6/7 not
--   bank           an open edge over water of 7/7: up a sheer bank (the wiki, Swimming, lets a novice out without a
--                  ramp; whether a beast paths so no game has shown)
-- A floor or ramp under deep water has a walkable shape: the scan sees that one as an entrance already.
-- A water of the fort's own (a cistern, a moat with nothing behind it) leads nowhere and is left out.
--
--   note(list, k, x, y, z, t, at)   explore's: beside the inside tile k lies t, which nobody walks
--   survey(list, T, unkey, key)     {n, list = {{x, y, z, kind, to, n}}, cut, error}: one row for each water and kind
--@ module = true

DEEP, FULL = 4, 7
MOST = 4000               -- tiles of water followed in all, a scan
ROWS = 8
OPEN = {EMPTY = true, RAMP_TOP = true}

local function wet(t, least) return t and t.liquid and not t.magma and (t.depth or 0) >= least end

function note(list, k, x, y, z, t, at)
    if t.hidden or t.magma then return end
    if OPEN[t.shape] then
        if wet(t, DEEP) then list[#list + 1] = {k, x, y, z, 'water'}
        elseif not t.liquid then
            local b = at(x, y, z - 1)
            if wet(b, FULL) and not b.hidden and b.shape ~= 'WALL' then list[#list + 1] = {k, x, y, z - 1, 'bank'} end
        end
    elseif t.shape == 'FORTIFICATION' and wet(t, FULL) then list[#list + 1] = {k, x, y, z, 'fortification'} end
end

function survey(list, T, unkey, key)
    local body, rows, out, tiles = {}, {}, {n = 0, list = {}, error = list.error}, 0
    -- the whole water of a tile: {to = 'the open' | 'a cavern' | nil}
    local function follow(x0, y0, z0)
        local b, q, head = {}, {{x0, y0, z0}}, 1
        body[key(x0, y0, z0)] = b
        while q[head] do
            if tiles >= MOST then out.cut = true return b end
            local x, y, z = table.unpack(q[head])
            head, tiles = head + 1, tiles + 1
            local here = T(x, y, z)
            if here.feature then b.to = b.to or 'a cavern' elseif here.outside then b.to = b.to or 'the open' end
            local function at(nx, ny, nz)
                local k = key(nx, ny, nz)
                if body[k] then return end
                local t = T(nx, ny, nz)
                if not t then return end
                if wet(t, DEEP) and t.shape ~= 'WALL' and (t.shape ~= 'FORTIFICATION' or t.depth >= FULL) then
                    body[k] = b
                    q[#q + 1] = {nx, ny, nz}
                elseif t.walk and nz == z then
                    if t.feature then b.to = b.to or 'a cavern' elseif t.outside then b.to = b.to or 'the open' end
                end
            end
            for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then at(x + dx, y + dy, z) end end end
            if OPEN[here.shape] or here.shape == 'STAIR_DOWN' or here.shape == 'STAIR_UPDOWN' then at(x, y, z - 1) end
            local over = T(x, y, z + 1)
            if over and (OPEN[over.shape] or over.shape == 'STAIR_DOWN' or over.shape == 'STAIR_UPDOWN') then at(x, y, z + 1) end
        end
        return b
    end
    for _, o in ipairs(list) do
        local x, y, z, kind = o[2], o[3], o[4], o[5]
        local b = body[key(x, y, z)] or follow(x, y, z)
        if b.to then
            local row = b[kind]
            if not row then
                local ix, iy, iz = unkey(o[1])
                row = {x = ix, y = iy, z = iz, kind = kind, to = b.to, n = 0}
                b[kind] = row
                out.n = out.n + 1
                if #out.list < ROWS then table.insert(out.list, row) end
            end
            row.n = row.n + 1
        end
    end
    return out
end
