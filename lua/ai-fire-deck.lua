--@ module = true
PART_VERSION = '0.110.0'

-- Use rock over a horizontal gate mouth. Keep the shell intact and carve
-- the slit last. Nothing replaces the old gate or the ground-level road.
local KEY = 'ai-overseer/fire-deck'
local ROCK = {STONE = true, MINERAL = true, LAVA_STONE = true}
local DIRS = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}}
local RANGE = 16 -- a guess for a stair within easy reach of a barracks

local function at(x, y, z) return {x = x, y = y, z = z} end
local function gid(x, y, z) return (z * 4096 + y) * 4096 + x end
local function coord(k) return at(k % 4096, k // 4096 % 4096, k // (4096 * 4096)) end
local function U() return reqscript('ai-util') end
local function B() return reqscript('ai-builder') end
local function G() return reqscript('ai-gates') end
local function book() return U().site_get(KEY, {}) end
local function work_tiles(p) return {p.foot, p.top, p.post, p.slit} end
local DRY_FRONT = 'the dry front claims part of the firing deck, its roof or support'
local function dry_front()
    local ok, claims = pcall(reqscript, 'ai-dry-front-claims')
    return ok and claims.blocker() or nil
end

local function sound(t)
    return t and not (t.aquifer or t.liquid or t.feature or t.warm)
end

local function rock(t)
    return sound(t) and ROCK[t.material] and not (t.designated or t.building)
end

local function shell(p, read)
    local z = p.slit.z
    for _, c in ipairs(p.rim) do
        local t = read(c.x, c.y, z)
        if not (rock(t) and t.shape == 'WALL') then return false end
    end
    for _, c in ipairs({p.slit, p.post, p.top}) do
        local t = read(c.x, c.y, z + 1)
        if not (rock(t) and (t.shape == 'WALL' or t.shape == 'FLOOR')) then return false end
    end
    local under = read(p.post.x, p.post.y, z - 1)
    return sound(under) and (under.shape == 'FLOOR' or under.shape == 'WALL')
end

function next_step(p, read)
    local blocked = {stage = 'blocked'}
    if not shell(p, read) then return blocked end
    local slice = {}
    for _, name in ipairs({'foot', 'top', 'post', 'slit'}) do
        local c = p[name]
        slice[name] = read(c.x, c.y, c.z)
        if not sound(slice[name]) then return blocked end
    end
    local a, b, c, d = slice.foot, slice.top, slice.post, slice.slit
    if not (a.shape == 'FLOOR' or a.shape == 'STAIR_UP')
        or not (b.shape == 'WALL' and ROCK[b.material] or b.shape == 'STAIR_DOWN')
        or not (c.shape == 'WALL' and ROCK[c.material] or c.shape == 'FLOOR')
        or not (d.shape == 'WALL' and ROCK[d.material] or d.shape == 'FORTIFICATION') then
        return blocked
    end
    if a.shape == 'FLOOR' then return {stage = 'foot', pos = p.foot, mode = 'build', key = 'Cu'} end
    if b.shape == 'WALL' then return {stage = 'stair', pos = p.top, mode = 'dig', key = 'j'} end
    if c.shape == 'WALL' then return {stage = 'post', pos = p.post, mode = 'dig', key = 'd'} end
    if c.building then return blocked end
    if d.shape == 'FORTIFICATION' then return {stage = 'ready'} end
    if not (d.smoothed or d.smooth) then return {stage = 'smooth', pos = p.slit, mode = 'dig', key = 's'} end
    return {stage = 'slit', pos = p.slit, mode = 'dig', key = 'F'}
end

function plan(mouth, dx, dy, read, home, free)
    local z = mouth.z + 1
    local function tile(u, v)
        return at(mouth.x + u * dx + v * dy, mouth.y + u * dy - v * dx, z)
    end
    local p = {slit = tile(0, 0), post = tile(-1, 0), top = tile(-2, 0), rim = {}}
    p.foot = at(p.top.x, p.top.y, z - 1)
    if not home(p.foot) then return end
    local face = tile(1, 0)
    local sky = read(face.x, face.y, z)
    if not (sound(sky) and sky.shape == 'EMPTY' and sky.outside and not sky.building) then return end
    for u = -3, 0 do
        for v = -1, 1 do
            if u == -3 or v ~= 0 then table.insert(p.rim, tile(u, v)) end
        end
    end
    for _, c in ipairs(work_tiles(p)) do
        local t = read(c.x, c.y, c.z)
        if not (sound(t) and not (t.building or t.designated or t.smoothing) and (not free or free(c))) then return end
        if c ~= p.foot and not (rock(t) and t.shape == 'WALL') then return end
    end
    local first = next_step(p, read)
    if first.stage == 'foot' then return p end
end

local function read(x, y, z) return B().tile_info(x, y, z) end

local function barracks_side(e, stockpiles)
    local blocked = {}
    local function exclude(x1, y1, x2, y2, z)
        for x = x1, x2 do for y = y1, y2 do blocked[gid(x, y, z)] = true end end
    end
    for _, way in ipairs(G().GATES.entrances or {}) do
        for _, k in ipairs(way.inside_list or {}) do blocked[k] = true end
        for _, b in ipairs(way.equipment or {}) do exclude(b.x1, b.y1, b.x2, b.y2, b.z) end
        for _, b in ipairs(way.outer or {}) do exclude(b.x1, b.y1, b.x2, b.y2, b.z) end
    end
    for _, b in ipairs(reqscript('ai-defence-works').line_bridges()) do
        if b.z == e.z then
            exclude(b.x, b.y, b.x + (b.w or 1) - 1, b.y + (b.h or 1) - 1, b.z)
        end
    end
    local seen, queue = {}, {}
    local function add(x, y)
        if math.max(math.abs(x - e.x), math.abs(y - e.y)) > RANGE then return end
        local k = gid(x, y, e.z)
        if blocked[k] or seen[k] or not G().GATES.inside[k] or (e.porch or {})[k] then return end
        local t = read(x, y, e.z)
        local pile = t and t.building and stockpiles and dfhack.buildings.findAtTile(xyz2pos(x, y, e.z))
        if not (sound(t) and not t.outside and not t.hidden and (not t.building or pile and pile:getType() == df.building_type.Stockpile)
            and (t.shape == 'FLOOR' or t.shape == 'STAIR_UP' or t.shape == 'STAIR_UPDOWN')) then return end
        seen[k] = true
        queue[#queue + 1] = {x, y}
    end
    for _, r in ipairs(reqscript('ai-military').barracks_report()) do
        local b = df.building.find(r.id)
        if b and b.z == e.z then add(b.centerx, b.centery) end
    end
    local i = 1
    while i <= #queue do
        local p = queue[i]
        for _, d in ipairs(DIRS) do add(p[1] + d[1], p[2] + d[2]) end
        i = i + 1
    end
    return function(p) return seen[gid(p.x, p.y, p.z)] == true end
end

local function deck_boxes(p)
    local a, b, z = p.rim[1], p.rim[#p.rim], p.slit.z
    local f = p.foot
    local out = {{x1 = f.x, x2 = f.x, y1 = f.y, y2 = f.y, z = f.z, kind = 'fire_deck'}}
    for level = z, z + 1 do
        out[#out + 1] = {x1 = math.min(a.x, b.x), x2 = math.max(a.x, b.x), y1 = math.min(a.y, b.y), y2 = math.max(a.y, b.y),
                         z = level, kind = 'fire_deck'}
    end
    return out
end

local function on_yard(p, yard)
    if not yard then return false end
    for _, box in ipairs(deck_boxes(p)) do
        for x = box.x1, box.x2 do
            for y = box.y1, box.y2 do if yard(x, y, box.z) then return true end end
        end
    end
    return false
end

local function post_support(p)
    local c = p.post
    return {x1 = c.x, x2 = c.x, y1 = c.y, y2 = c.y, z = c.z - 1, kind = 'fire_deck'}
end

local function on_dry_front(p, reserved)
    return reserved and (on_yard(p, reserved) or reserved(p.post.x, p.post.y, p.post.z - 1))
end

local function on_project(p, areas)
    for _, b in ipairs(deck_boxes(p)) do
        for _, a in ipairs(areas) do
            if a.z == b.z and a.x1 <= b.x2 and b.x1 <= a.x2 and a.y1 <= b.y2 and b.y1 <= a.y2 then return true end
        end
    end
    return false
end

local function find(e, home, yard, roof, reserved)
    local areas = B().level_areas()
    local function free(c)
        return not B().tile_taken(c.x, c.y, c.z) and not (roof and roof(c.x, c.y, c.z))
    end
    for _, k in ipairs(e.inside_list or {}) do
        local m = coord(k)
        if m.z == e.z then
            for _, d in ipairs(DIRS) do
                if (e.outs or {})[gid(m.x + d[1], m.y + d[2], m.z)] then
                    local p = plan(m, d[1], d[2], read, home, free)
                    if p and not on_yard(p, yard) and not on_project(p, areas) and not on_dry_front(p, reserved) then
                        p.entrance = at(e.x, e.y, e.z)
                        return p
                    end
                end
            end
        end
    end
end

function step(a)
    local saved = book()
    if type(a.enabled) == 'boolean' then
        if not saved.deck then return {ok = true, changed = false} end
        local changed = (saved.enabled ~= false) ~= a.enabled
        if changed and not a.dry_run then
            saved.enabled = a.enabled
            if not U().site_put(KEY, saved) then return {ok = false, error = 'could not set the deck switch'} end
        end
        return {ok = true, changed = changed, dry_run = a.dry_run or nil}
    end
    if saved.enabled == false then return {ok = false, rejected = true, error = 'the firing deck is switched off'} end
    local e = G().entrance(a.entrance_id)
    if not (e and e.kind == 'surface' and e.sealed and not e.deep_road and G().GATES.inside) then
        return {ok = false, error = 'a working surface gate is required'}
    end
    local home, p = barracks_side(e), saved.deck
    local entrance = p and p.entrance
    if entrance and (entrance.x ~= e.x or entrance.y ~= e.y or entrance.z ~= e.z) then
        return {ok = false, error = 'the firing deck belongs to another gate'}
    end
    local oky, yard = pcall(function() return reqscript('ai-walled-yards').blocker() end)
    local okr, roof = pcall(function() return reqscript('ai-flush-roof').ground_blocker() end)
    if not (oky and okr) then return {ok = false, error = 'the claims of the yards or the flush roof could not be read'} end
    local reserved = dry_front()
    p = p or find(e, home, yard, roof, reserved)
    if not p or not home(p.foot) then return {ok = false, error = 'no roofed firing deck with a stair on the barracks side'} end
    if on_dry_front(p, reserved) then return {ok = false, error = DRY_FRONT} end
    local j = next_step(p, read)
    local out = {ok = j.stage ~= 'blocked', stage = j.stage, stair = p.foot, post = p.post, slit = p.slit,
                 dry_run = a.dry_run or nil}
    if not out.ok then out.error = 'the deck lost its rock shell or clear floor'; return out end
    if not j.pos then return out end
    if on_yard(p, yard) then return {ok = false, error = 'the yard claims part of the firing deck or its roof'} end
    if roof then
        for _, q in ipairs(work_tiles(p)) do
            if roof(q.x, q.y, q.z) then return {ok = false, error = 'the flush roof claims a deck work tile'} end
        end
    end
    local c = j.pos
    if j.stage == 'foot' and reqscript('ai-wagon-way').claimed(c.x, c.y, c.z) then
        return {ok = false, error = 'the wagon road claims the deck stair foot'}
    end
    local t = read(c.x, c.y, c.z)
    if t.building or t.designated or t.smoothing or B().job_tiles()[('%d,%d,%d'):format(c.x, c.y, c.z)] then
        out.ok, out.waiting = false, true
        out.error = 'the deck ' .. j.stage .. ' tile is busy'
        return out
    end
    if j.mode == 'dig' and U().dig_forbidden(c.x, c.y, c.z) then
        return {ok = false, error = 'the dig guard refused the deck tile'}
    end
    if on_dry_front(p, dry_front()) then return {ok = false, error = DRY_FRONT} end
    if not B().qf_try(j.mode, {{x = 0, y = 0, text = j.key}}, c.z, c.x, c.y, true, 1, false) then
        return {ok = false, error = 'quickfort refused the deck tile'}
    end
    if on_dry_front(p, dry_front()) then return {ok = false, error = DRY_FRONT} end
    if a.dry_run then return out end
    if not entrance and U().site_put(KEY, {deck = p}) == false then return {ok = false, error = 'could not claim the deck'} end
    if on_dry_front(p, dry_front()) then return {ok = false, error = DRY_FRONT} end
    if not B().qf_try(j.mode, {{x = 0, y = 0, text = j.key}}, c.z, c.x, c.y, false, 1, false) then
        return {ok = false, error = 'could not mark the deck tile'}
    end
    return out
end

function report()
    local d = book()
    local p = d.deck
    local out = {enabled = d.enabled ~= false}
    if p then
        out.entrance, out.stage = p.entrance, next_step(p, read).stage
        out.post, out.stair = p.post, p.foot
    end
    return out
end

function posts(e)
    local d = book()
    if d.enabled == false then return {} end
    local p = d.deck
    local entrance = p and p.entrance
    if entrance and entrance.x == e.x and entrance.y == e.y and entrance.z == e.z
        and next_step(p, read).stage == 'ready' and barracks_side(e)(p.foot) then
        return {p.post}, p.slit
    end
    return {}
end

function bolt_approach()
    local d = book()
    local p = d.deck
    if not p or d.enabled == false or next_step(p, read).stage ~= 'ready' then return end
    local e = p.entrance
    local home = barracks_side(e, true)
    if home(p.foot) then return home, p.slit, e end
end

-- Only the stair foot changes the wagon's ground. Its claim starts before
-- Quickfort marks the job, and the foot stays reserved when the deck is off.
function wagon_blocker()
    local p = book().deck
    if not p then return end
    local f = p.foot
    return function(x, y, z)
        if x == f.x and y == f.y and z == f.z then return 'the firing deck stair' end
    end
end

-- A flush roof can share untouched rock, but cannot take a tile this deck changes.
function work_blocker()
    local p = book().deck
    if not p then return end
    local tiles = work_tiles(p)
    return function(x, y, z)
        for _, c in ipairs(tiles) do
            if x == c.x and y == c.y and z == c.z then return 'the firing deck' end
        end
    end
end

function boxes()
    local p = book().deck
    return p and deck_boxes(p) or {}
end

function dry_front_boxes()
    local p = book().deck
    if not p then return {} end
    local boxes = deck_boxes(p)
    boxes[#boxes + 1] = post_support(p)
    return boxes
end
