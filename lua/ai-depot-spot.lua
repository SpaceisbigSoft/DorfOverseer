-- ai-depot-spot (0.110, 4.2): why the game won't place the trade depot in its dug hall, and
-- what is done about it. Fort A asked 11 times in six years at the same spot (x84 y159
-- elevation 38, "the game would not place the trade depot in the hall") and nothing said why:
-- the hall counts as dug when no tile is a wall any more, and a depot wants 25 tiles of plain,
-- free floor.
--
--   look(x, y, z, H)   what stands on the 25 tiles: {{x, y, what, kind, id, fix}}
--   help(d, H, dry)    a stockpile laid in the hall taken away, a boulder smoothed, rock left
--                      standing dug; else another 25 tiles of the hall; else the reason in words.
-- H: {info(x, y, z), built(x, y, z), try(x, y, z) -> the game takes a depot there, remove(id),
--     dig(x, y, z, key), box(id) -> {x1, y1, x2, y2}}: ai-builder's own (ai-builder-wagonroad place_deep_depot).
--@module = true

R = 2                     -- a depot is 5 x 5
FLAT = {FLOOR = true}     -- what a depot can stand on
REMOVABLE = {Stockpile = true}

local function words(t)
    if not t then return 'off the map' end
    if t.hidden then return 'rock not yet seen' end
    if (tonumber(t.depth) or 0) > 0 then return t.magma and 'magma' or 'water' end
    if t.shape == 'WALL' or t.shape == 'FORTIFICATION' then return t.material == 'CONSTRUCTION' and 'a built wall' or 'rock left standing' end
    return ({EMPTY = 'a hole', RAMP_TOP = 'a hole over a ramp', RAMP = 'a ramp', BOULDER = 'a boulder', SAPLING = 'a sapling',
             SHRUB = 'a shrub', BRANCH = 'a tree', TWIG = 'a tree', TRUNK_BRANCH = 'a tree'})[t.shape]
        or tostring(t.shape):lower():gsub('_', ' ')
end

-- What keeps one tile from a depot, or nil.
function tile_block(x, y, z, H)
    local t = H.info(x, y, z)
    if not t or t.hidden or (tonumber(t.depth) or 0) > 0 or not FLAT[t.shape] then
        local fix
        if t and not t.hidden and t.material ~= 'CONSTRUCTION' and (tonumber(t.depth) or 0) == 0 then
            fix = (t.shape == 'WALL' and 'd') or (t.shape == 'BOULDER' and 's') or (t.shape == 'RAMP' and 'z') or nil
        end
        return {x = x, y = y, z = z, what = words(t), fix = fix, pending = t and t.designated or nil}
    end
    if t.building then
        local b = H.built(x, y, z) or {}
        local kind = b.kind or b.occ or 'something'
        return {x = x, y = y, z = z, what = 'a building (' .. tostring(kind):lower() .. ')', kind = b.kind, id = b.id,
                fix = REMOVABLE[b.kind or ''] and b.id and 'remove' or nil}
    end
    return nil
end

function look(cx, cy, z, H)
    local out = {}
    for y = cy - R, cy + R do
        for x = cx - R, cx + R do
            local b = tile_block(x, y, z, H)
            if b then table.insert(out, b) end
        end
    end
    return out
end

-- Pure: the blocks in words, the commonest first: "3 a boulder, 1 a building (stockpile)"
function said(blocks)
    local n, order = {}, {}
    for _, b in ipairs(blocks) do
        if not n[b.what] then n[b.what] = 0; table.insert(order, b.what) end
        n[b.what] = n[b.what] + 1
    end
    table.sort(order, function(a, b) if n[a] ~= n[b] then return n[a] > n[b] end return a < b end)
    for i, w in ipairs(order) do order[i] = ('%s on %d tile(s)'):format(w, n[w]) end
    return table.concat(order, ', ')
end

-- Pure: the middles a depot could have in the hall, the nearest to the planned one first.
function spots(hall, c)
    local out = {}
    for y = hall.y1 + R, hall.y2 - R do
        for x = hall.x1 + R, hall.x2 - R do
            if x ~= c.x or y ~= c.y then table.insert(out, {x = x, y = y, far = math.abs(x - c.x) + math.abs(y - c.y)}) end
        end
    end
    table.sort(out, function(a, b)
        if a.far ~= b.far then return a.far < b.far end
        if a.y ~= b.y then return a.y < b.y end
        return a.x < b.x
    end)
    return out
end

-- After the game refused the planned spot. {ok, fixed = n, note} when something was cleared or dug;
-- {spot = {x, y}} another middle the game takes; {error = why} when neither.
function help(d, H, dry)
    local c = d.depot
    local blocks = look(c.x, c.y, c.z, H)
    if d.hall then
        for _, s in ipairs(spots(d.hall, c)) do
            if #look(s.x, s.y, c.z, H) == 0 and H.try(s.x, s.y, c.z) then return {spot = {x = s.x, y = s.y}, blocks = #blocks} end
        end
    end
    local done, seen, pending = 0, {}, 0
    local why = #blocks > 0 and said(blocks) or 'every tile looks free to the AI, and the game gives no reason'
    -- nothing is taken away for a floor that can't be had, nor a pile that reaches out of the hall
    for _, b in ipairs(blocks) do
        if not b.fix and not b.pending then return {error = why} end
        if b.fix == 'remove' then
            local p, h = H.box and H.box(b.id), d.hall
            if not (p and h and p.x1 >= h.x1 and p.x2 <= h.x2 and p.y1 >= h.y1 and p.y2 <= h.y2) then
                return {error = why .. '; the stockpile reaches out of the hall and stays'}
            end
        end
    end
    for _, b in ipairs(blocks) do
        if b.pending then
            pending = pending + 1
        elseif b.fix == 'remove' then
            if not seen[b.id] then
                seen[b.id] = true
                if dry or H.remove(b.id) then done = done + 1 end
            end
        elseif b.fix then
            if dry or H.dig(b.x, b.y, b.z, b.fix) then done = done + 1 end
        end
    end
    if done > 0 then return {ok = true, fixed = done, note = 'cleared for the depot: ' .. why} end
    if pending > 0 then return {waiting = true, error = 'the depot\'s floor is being cleared: ' .. why} end
    return {error = why}
end
