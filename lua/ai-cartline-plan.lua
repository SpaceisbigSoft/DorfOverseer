-- ai-cartline-plan (0.111, 9.5): the course of one minecart line from a deep level up to a stone
-- pile, on a map given as two tests, so that it is tried on a drawn map. Nothing here touches the game.
--
-- The line goes up one ramp a tile in a straight row (a carved ramp opens the tile above it, and the
-- next ramp stands there), then along a short tunnel to a floor the dwarves use:
--   level z+2                 ^ > > T      T the landing: the cart stops and tips its load
--   level z+1             ^
--   level z    B > > ^                     B the loading place, on stone floor beside the ramp
--@module = true
PART_VERSION = '0.110.0'

RUN_MAX = 20          -- tiles of level tunnel at the top, at most
RISE_MAX = 60         -- levels climbed at most (a guided cart is walked all the way)
DIRS = {{1, 0, 'E', 'W'}, {-1, 0, 'W', 'E'}, {0, 1, 'S', 'N'}, {0, -1, 'N', 'S'}}      -- dx, dy, uphill, back

-- map = {floor = fn(x, y, z): bare stone floor of the fort, free and walked to;
--        rock = fn(x, y, z): undug dry stone that may be dug (no water, magma, cavern or room beside it)}
-- from: {x, y, z} a floor tile of the deep level; top: the level to reach.
-- The course or nil and why: {from, to, dir, tiles = {{x, y, z, what = 'floor' | 'ramp' | 'run' | 'land'}}}
function course(map, from, top, d)
    local dx, dy = d[1], d[2]
    local rise = top - from.z
    if rise < 1 or rise > RISE_MAX then return nil, 'the rise is ' .. rise .. ' levels' end
    if not map.floor(from.x, from.y, from.z) then return nil, 'no free stone floor to load on' end
    local tiles = {{x = from.x, y = from.y, z = from.z, what = 'floor'}}
    local x, y = from.x, from.y
    -- a tile to dig, and rock on both its sides (a second opening beside it is a way in or a fall)
    local function digs(tx, ty, tz)
        return map.rock(tx, ty, tz) and map.rock(tx + dy, ty + dx, tz) and map.rock(tx - dy, ty - dx, tz)
    end
    for k = 0, rise - 1 do
        x, y = x + dx, y + dy
        local z = from.z + k
        if not digs(x, y, z) then return nil, ('no rock for the ramp at x%d y%d z%d'):format(x, y, z) end
        if not digs(x, y, z + 1) then return nil, ('no rock over the ramp at x%d y%d z%d'):format(x, y, z) end
        if not map.rock(x + dx, y + dy, z) then return nil, ('nothing for the ramp to lean on at x%d y%d z%d'):format(x, y, z) end
        table.insert(tiles, {x = x, y = y, z = z, what = 'ramp'})
    end
    for _ = 0, RUN_MAX do
        x, y = x + dx, y + dy
        if map.floor(x, y, top) then
            local land = {x = x, y = y, z = top, what = 'land'}
            table.insert(tiles, land)
            return {from = tiles[1], to = land, dir = d[3], back = d[4], tiles = tiles, rise = rise}
        end
        if not digs(x, y, top) then return nil, ('the tunnel meets no floor at x%d y%d z%d'):format(x, y, top) end
        table.insert(tiles, {x = x, y = y, z = top, what = 'run'})
    end
    return nil, 'no floor within ' .. RUN_MAX .. ' tiles of the last ramp'
end

-- A floor tile beside the landing for the stone tipped out of the cart: {x, y, side} or nil.
function tip(map, c)
    for _, d in ipairs(DIRS) do
        if d[3] ~= c.back then
            local x, y = c.to.x + d[1], c.to.y + d[2]
            if map.floor(x, y, c.to.z) then return {x = x, y = y, side = d[3]} end
        end
    end
    return nil
end

-- The shortest course from any of the starts ({x, y, z}), with a place to tip; nil and the last reason.
function best(map, starts, top, over)
    local got, why
    for _, s in ipairs(starts) do
        if over and over() then return got, got == nil and 'search cut short' or nil end
        for _, d in ipairs(DIRS) do
            local c, w = course(map, s, top, d)
            if c then
                c.tip = tip(map, c)
                if not c.tip then why = 'no floor to tip the stone on'
                elseif not got or #c.tiles < #got.tiles then got = c end
            else why = why or w end
        end
    end
    return got, got == nil and (why or 'no place to start from') or nil
end

-- What each level is told: {[z] = {{x, y, dig, track}}}: the digging and then the track's own sign.
function levels(c)
    local out = {}
    for _, t in ipairs(c.tiles) do
        local through = (c.dir == 'E' or c.dir == 'W') and 'trackEW' or 'trackNS'
        out[t.z] = out[t.z] or {}
        table.insert(out[t.z], {x = t.x, y = t.y, dig = t.what == 'ramp' and 'r' or t.what == 'run' and 'd' or nil,
                                track = t.what == 'floor' and 'track' .. c.dir or t.what == 'land' and 'track' .. c.back or through})
    end
    return out
end

-- How far the line is: look(x, y, z) -> {ramp, floor, track}, any nil. 'dig', 'track' or 'laid', and the tiles left.
function stage(c, look)
    local dig, track = 0, 0
    for _, t in ipairs(c.tiles) do
        local g = look(t.x, t.y, t.z) or {}
        if not (t.what == 'ramp' and g.ramp or t.what ~= 'ramp' and g.floor) then dig = dig + 1
        elseif not g.track then track = track + 1 end
    end
    if dig > 0 then return 'dig', dig end
    if track > 0 then return 'track', track end
    return 'laid', 0
end
