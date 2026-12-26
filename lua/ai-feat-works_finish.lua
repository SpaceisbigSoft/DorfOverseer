--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-works_finish (0.110 3.5, brain/features/f_works_finish.py): the big works' own ground, and their digging first.
--
-- The night of 24 Dec: C's irrigation was planned in 251 with a clean way for the water, dug in 220 days, its gate
-- linked, and then "the plug waits: a workshop in the way": no site search read the works' tiles. B's stood at
-- "digging" for 290 days with 35 tiles left.
--
--   at(x, y, z)      the work whose plan holds this tile, or nil (ai-builder tile_taken, ai-siege tile: no room, shop,
--                    lever, pile or zone goes there). Kept until a work's record is saved again (forget)
--   known()          (0.114) was all of it read?
--   boxes()          the same ground as boxes with one tile of rock round it, a plan's water must not be dug open
--                    (ai-builder level_areas and every search for a level, a field, a yard)
--   rank(x, y, z)    2 for a work's tile, 1 for one of a work that stands still, else nil (ai-feat-dig_crew hands
--                    digging over in this order)
--   section works_finish  {mode, tiles, first = {ids}, unread = {names}}
--                    (0.117) dug, marks: tiles dug since the scripts were loaded, tiles marked now
--                    (0.114) wanted, stale = {patches of marked digging nobody touches}: ai-dig-stale
--   action works_mode     {on, first = {ids}, wanted}: the config's works_finish_on, the works that stand, works_finish_stale_on
--   action dig_stale      ai-dig-stale
-- Works: ai-waterworks (moat, pump, irrigation, magma, mist, power), the cistern, the sealed lake cistern, the
-- cavern way, the stair past the cavern. A retired one keeps no ground. Wells and levels are projects: their own.

KEY = 'ai-overseer/works-finish'
FIRST_MAX = 8

local U = reqscript('ai-util')
local function reject(why) return {ok = false, rejected = true, error = why} end
local function key(x, y, z) return (z * 4096 + y) * 4096 + x end

function record() local r = U.site_get(KEY, {}) return type(r) == 'table' and r or {} end
function is_on() return record().on == true end

local function put(out, id, c)
    local x, y, z = math.tointeger(c.x), math.tointeger(c.y), math.tointeger(c.z)
    if x and y and z then out[key(x, y, z)] = {x = x, y = y, z = z, id = id} end
end

-- each: f(put(cell)) of one kind of work; one that cannot be read is named, the others still count
SOURCES = {
    waterworks = function(out)
        local W = reqscript('ai-waterworks')
        for id, wk in pairs(W.load_state().works) do
            local p = type(wk.plan) == 'table' and wk.plan or nil
            if p and wk.stage ~= 'retired' then
                for _, l in ipairs({p.tiles or {}, p.wet or {}, p.dig or {}, p.dig2 or {}, p.finish or {}}) do
                    for _, c in ipairs(l) do put(out, id, c) end
                end
                for _, c in ipairs({p.gate or {}, p.gate2 or {}, p.lever or {}, p.plug or {}}) do put(out, id, c) end
                for _, b in ipairs(p.builds or {}) do
                    local w, h = tostring(b.text or ''):match('%((%d+)x(%d+)%)')
                    for x = 0, (math.tointeger(tonumber(w)) or 1) - 1 do
                        for y = 0, (math.tointeger(tonumber(h)) or 1) - 1 do put(out, id, {x = b.x + x, y = b.y + y, z = b.z}) end
                    end
                end
            end
        end
    end,
    cistern = function(out)
        local d = reqscript('ai-builder').cistern_data()
        local p = d and d.plan
        if type(p) ~= 'table' or type(p.cistern) ~= 'table' then return end
        local c, zi = p.cistern, p.intake_z or p.cistern.z
        for x = c.x1, c.x2 do for y = c.y1, c.y2 do put(out, 'cistern', {x = x, y = y, z = c.z}) end end
        for _, t in ipairs(p.tunnel_path or {}) do put(out, 'cistern', {x = t.x, y = t.y, z = zi}) end
        for _, c in ipairs({p.floodgate or {}, p.plug or {}}) do put(out, 'cistern', {x = c.x, y = c.y, z = zi}) end
        if p.shaft then for z = c.z, zi do put(out, 'cistern', {x = p.shaft.x, y = p.shaft.y, z = z}) end end
        if p.well then
            for z = c.z + 1, p.well.z do put(out, 'cistern', {x = p.well.x, y = p.well.y, z = z}) end
            if p.lever then put(out, 'cistern', {x = p.lever.x, y = p.lever.y, z = p.lever.z or p.well.z}) end
        end
    end,
    lake_cistern = function(out)
        local L = reqscript('ai-lake-cistern')
        local d = L.load_state()
        local p = d.plan
        if type(p) ~= 'table' or d.stage == 'capped' then return end
        for x = p.x - L.HALF, p.x + L.HALF do for y = p.y - L.HALF, p.y + L.HALF do put(out, 'lake_cistern', {x = x, y = y, z = p.zb or p.zr}) end end
        for _, t in ipairs(p.tunnel or {}) do put(out, 'lake_cistern', {x = t.x, y = t.y, z = p.zr}) end
        for _, c in ipairs(p.seal and {p.seal, table.unpack(p.land or {})} or {}) do put(out, 'lake_cistern', {x = c.x, y = c.y, z = p.zr}) end
        for z = (p.zb or p.zr) + 1, p.zw do
            put(out, 'lake_cistern', {x = p.x, y = p.y, z = z})
            if p.stair then put(out, 'lake_cistern', {x = p.stair.x, y = p.stair.y, z = z}) end
        end
        if p.lever then put(out, 'lake_cistern', {x = p.lever.x, y = p.lever.y, z = p.lever.z or p.zw}) end
    end,
    cavern_way = function(out)
        local W = reqscript('ai-cavern-way')
        local d = U.site_get(W.SITE_KEY, {})
        if type(d.plan) == 'table' then for _, c in ipairs(W.plan_cells(d.plan)) do put(out, 'cavern_way', c) end end
    end,
    descent = function(out)
        local d = U.site_get(reqscript('ai-descent').SITE_KEY, {})
        if d.x and d.y and d.z_start then
            for z = d.z_start, d.z_start - 2, -1 do put(out, 'descent', {x = d.x, y = d.y, z = z}) end
        end
    end,
}

HAD = HAD or nil
function forget() HAD = nil end

local function read()
    local out = {tiles = {}, n = 0, unread = {}}
    for name, f in pairs(SOURCES) do
        if not pcall(f, out.tiles) then table.insert(out.unread, name) end
    end
    table.sort(out.unread)
    for _ in pairs(out.tiles) do out.n = out.n + 1 end
    return out
end

-- read again when a work's record was saved (forget), and once a game day
local function ground()
    local now = U.abs_tick()
    if not HAD or now < HAD.tick or now - HAD.tick >= 1200 then
        local r = record()
        HAD = r.on == true and read() or {tiles = {}, n = 0, unread = {}}
        HAD.tick, HAD.first = now, {}
        for _, id in ipairs(r.first or {}) do HAD.first[id] = true end
    end
    return HAD
end

function at(x, y, z)
    local ok, t = pcall(function() return ground().tiles[key(x, y, z)] end)
    return ok and t and t.id or nil
end

-- (0.114) false: a work's ground could not be read, or is not kept: what `at` answers is no proof that a tile is nobody's
function known()
    local ok, g = pcall(ground)
    return ok and is_on() and #g.unread == 0
end

function rank(x, y, z)
    local id = at(x, y, z)
    return id and (ground().first[id] and 1 or 2) or nil
end

-- runs along x, those under one another of the same width made one box, one tile wider all round
function boxes()
    local ok, out = pcall(function()
        local g = ground()
        if g.boxes then return g.boxes end
        local rows, out, open_ = {}, {}, {}
        for _, t in pairs(g.tiles) do table.insert(rows, t) end
        table.sort(rows, function(a, b)
            if a.z ~= b.z then return a.z < b.z end
            if a.y ~= b.y then return a.y < b.y end
            return a.x < b.x
        end)
        local i = 1
        while i <= #rows do
            local a, j = rows[i], i
            while rows[j + 1] and rows[j + 1].z == a.z and rows[j + 1].y == a.y and rows[j + 1].x == rows[j].x + 1 do j = j + 1 end
            local k = a.z .. ':' .. a.x .. ':' .. rows[j].x
            local b = open_[k]
            if b and b.y2 == a.y - 1 then b.y2 = a.y
            else
                b = {x1 = a.x, y1 = a.y, x2 = rows[j].x, y2 = a.y, z = a.z}
                open_[k] = b
                table.insert(out, b)
            end
            i = j + 1
        end
        for _, b in ipairs(out) do b.x1, b.y1, b.x2, b.y2 = b.x1 - 1, b.y1 - 1, b.x2 + 1, b.y2 + 1 end
        if is_on() then pcall(function() for _, b in ipairs(reqscript('ai-lake-cistern').boxes()) do table.insert(out, b) end end) end
        g.boxes = out
        return out
    end)
    return ok and out or {}
end

function section()
    local r = record()
    if r.on ~= true then return {mode = false} end
    local g = ground()
    local out = {mode = true, tiles = g.n, first = r.first or {}, unread = #g.unread > 0 and g.unread or nil}
    local ok, D = pcall(reqscript, 'ai-dig-stale')
    if ok then                                              -- (0.114)
        out.wanted = r.wanted == true
        if r.wanted == true then
            local okr, rows = pcall(D.rows)
            if okr then
                out.stale = rows
                pcall(function() out.dug, out.marks = D.count() end)          -- (0.117)
            else out.stale_error = tostring(rows):sub(1, 160) end
        end
    end
    return out
end

function act(a)
    if type(a.on) ~= 'boolean' then return reject('works_mode needs on') end
    local first = {}
    for _, id in ipairs(type(a.first) == 'table' and a.first or {}) do
        if #first < FIRST_MAX and type(id) == 'string' then table.insert(first, id) end
    end
    if a.dry_run then return {ok = true, dry_run = true, on = a.on, first = first} end
    if U.site_put(KEY, {on = a.on, first = a.on and first or nil, wanted = a.on and a.wanted == true or nil}) ~= true then return {ok = false, error = 'could not save it with the fort'} end
    forget()
    return {ok = true, on = a.on, first = first, wanted = a.wanted == true or nil}
end

local function stale_forget() pcall(function() reqscript('ai-dig-stale').forget() end) end

FEATURE = {
    name = 'works_finish',
    actions = {works_mode = act, dig_stale = function(a) return reqscript('ai-dig-stale').act(a) end},
    dry_ok = {'works_mode', 'dig_stale'},
    sections = {works_finish = section},
    on_load = function() forget() stale_forget() end,
    on_unload = function() forget() stale_forget() end,
}
