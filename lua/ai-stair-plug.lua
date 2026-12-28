-- ai-stair-plug (0.112): the way up out of a cavern under one of the AI's own wells walled inside our own rock.
--
-- B, 257: a rescue stair stood open to Cavern1 from Timber to Felsite behind a hatch, which a beast breaks. The walls at
-- its foot stand on the cavern floor, so they wait until no great beast lives in any cavern: Alu, in another one, had
-- lived there for 1,199 days. On 1 Felsite a forgotten beast could come up, and 33 died.
--
-- DFHack's quickfort (53.17-r1, build.lua and dig.lua) puts no wall and no floor on a stair, and channels no up/down
-- stair. So a NEW rescue stair leaves the well's own stairs by one plain corridor tile (`plug`), rock on both its sides,
-- and the wall stands there. The mason works from the fort's side; nothing is opened, so no beast is asked about.
-- A well GIVEN UP with a gallery gets the same wall in the gallery, one tile behind its door.
-- With `plugwells` (off as shipped) so does a well in use, as long as a great beast in its own cavern keeps its shaft shut
-- (`layer_guard`: it gives no water then): a flier that breaks buildings comes up the shaft past its hatch. Down again after.
-- A stair dug before 0.112 has no such tile: the walls at its foot stay all it has (ai-cavern-feet), and `none` says so.
--
--   * the wall is placed only with nobody of ours beyond it: not on the stair, not in the well's column, not on any
--     cavern tile, a child, a madman or a resident counted like anybody;
--   * looked at again every 50 ticks: its job is held while somebody is beyond, its own mason too;
--   * somebody beyond it all the same once it stands (a mason on the wrong side): it comes down at once;
--   * somebody stranded below later (well_rescue): it comes down first, the hatch opened, and it is built again after.
--
--   side(bottom, g, d)       the corridor tile and the stair's column on side d of the well's lowest step, or nil
--   sources(data)            {{key, pid, kind = 'stair'|'gallery', x, y, z, cells, p}}
--   find(pid, cells)         the source whose stair these cells are, or nil
--   built(src)               its wall stands
--   step(data, dry)  watch(data)  active()  report(data)  open_for(p, target, dry)   as ai-cavern-feet, which calls them
--                            (0.118: a wall the game won't take down is a refusal with `refused`, nil only when none is in their way)
--@ module = true

SITE_KEY = 'ai-overseer/stair-plug'
AGAIN = 1200               -- refused, or marked to come down: asked again after a day
NEAR = 12                  -- a danger this near the tile: no mason is sent
local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}

local function U() return reqscript('ai-util') end
local function W() return reqscript('ai-well-safety') end
local function B() return W().builder() end
local function F() return reqscript('ai-cavern-feet') end
local function k(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
local function int(v) return math.tointeger(tonumber(v)) end

function on()
    local ok, v = pcall(function() return reqscript('ai-cavern-ways').switch('plug') end)
    return not ok or v ~= false
end

function load_book()
    local ok, d = pcall(function() return U().site_get(SITE_KEY, {}) end)
    d = ok and type(d) == 'table' and d or {}
    for _, n in ipairs({'walls', 'refused', 'held', 'down'}) do d[n] = type(d[n]) == 'table' and d[n] or {} end
    return d
end
local function save(d) pcall(function() U().site_put(SITE_KEY, d) end) end

-- (planning) Only rock round the corridor tile, but for the two it joins and the well's own shaft: nobody gets round it.
function side(bottom, g, d)
    local x, y, z = bottom.x + d[1], bottom.y + d[2], bottom.z
    for _, e in ipairs(DIR8) do
        local nx, ny = x + e[1], y + e[2]
        if not (nx == bottom.x and ny == bottom.y) and not (nx == g.x and ny == g.y) then
            local t = B().tile_info(nx, ny, z)
            if not t or t.shape ~= 'WALL' or t.designated then return nil end
        end
    end
    return {x = x, y = y, z = z}, {x = x + d[1], y = y + d[2]}
end

local function wells_too()
    local ok, v = pcall(function() return reqscript('ai-cavern-ways').switch('plugwells') end)
    return ok and v == true
end

-- the gallery is to be shut now: the well given up, or useless while the beast lives
local function shut_now(p)
    return p.phase == 'cancelled' or p.phase == 'done' and type(p.shaft_gate) == 'table' and p.shaft_gate.layer_guard == true and wells_too()
end

local function in_gallery(p)
    local at = {}
    local door = type(p.fort_door) == 'table' and p.fort_door or nil
    if not shut_now(p) or not door or door.kind ~= 'door' or type(p.gallery) ~= 'table' then return nil end
    for _, c in ipairs(p.gallery) do at[c.x .. ',' .. c.y] = true end
    for i, c in ipairs(p.gallery) do
        if i > 1 and not (c.x == door.x and c.y == door.y) then
            local open, last = 0, p.gallery[i - 1]
            for _, e in ipairs(DIR8) do
                local x, y = c.x + e[1], c.y + e[2]
                local t = B().tile_info(x, y, p.z)
                if not t then open = 99 elseif t.shape ~= 'WALL' then open = open + (at[x .. ',' .. y] and 1 or 99) end
            end
            if open <= 2 and math.abs(c.x - last.x) + math.abs(c.y - last.y) == 1 then
                local cells = {}
                for j = i + 1, #p.gallery do cells[#cells + 1] = {x = p.gallery[j].x, y = p.gallery[j].y, z = p.z} end
                for _, s in ipairs(type(p.shaft_stairs) == 'table' and p.shaft_stairs or {}) do cells[#cells + 1] = {x = s.x, y = s.y, z = s.z} end
                return c, cells
            end
        end
    end
end

function sources(data)
    local out = {}
    for _, p in ipairs((data or B().load_projects()).list or {}) do
        if W().is_cavern_well(p) then
            local list = {type(p.rescue) == 'table' and p.rescue or nil}
            for _, o in ipairs(type(p.rescue_old) == 'table' and p.rescue_old or {}) do list[#list + 1] = o end
            for _, r in ipairs(list) do
                local s = type(r.plug) == 'table' and int(r.plug.x) and r.plug or nil
                if s then
                    out[#out + 1] = {key = k(s.x, s.y, s.z), pid = p.id, kind = 'stair', x = int(s.x), y = int(s.y), z = int(s.z),
                                     cells = r.cells or {}, p = p}
                end
            end
            local c, cells = in_gallery(p)
            if c then out[#out + 1] = {key = k(c.x, c.y, p.z), pid = p.id, kind = 'gallery', x = c.x, y = c.y, z = p.z, cells = cells, p = p} end
        end
    end
    return out
end

local function tile_state(src)
    local t = B().tile_info(src.x, src.y, src.z)
    if not t then return 'unread' end
    if t.shape == 'WALL' then return t.material == 'CONSTRUCTION' and 'built' or 'undug' end
    local b = W().building_on(src.x, src.y, src.z)
    if b then return b.type == 'Construction' and 'planned' or 'taken' end
    return (t.shape == 'FLOOR' or t.shape == 'PEBBLES' or t.shape == 'BOULDER') and not t.designated and 'free' or 'undug'
end

function built(src) return tile_state(src) == 'built' end

function find(pid, cells)
    if not on() then return nil end
    local a = type(cells) == 'table' and cells[1] or nil
    for _, s in ipairs(a and sources() or {}) do
        local b = s.cells[1]
        if s.pid == pid and s.kind == 'stair' and b and b.x == a.x and b.y == a.y and b.z == a.z then return s end
    end
end

local function called(c) return tostring(c.name or ('unit ' .. tostring(c.id))) end

-- Somebody of ours beyond the tile: on the way behind it (`near` = that alone), on the tile, in the well's column or on
-- any cavern tile. Residents and the insane too (but whoever ai-well-safety says yields); one who can't be placed counts as beyond.
local function beyond(src, near)
    local at = {}
    for _, c in ipairs(src.cells) do at[k(c.x, c.y, c.z)] = true end
    local g = W().geom(src.p)
    local all = W().everybody()
    if not all then return not near and 'somebody who could not be read' or nil end
    for _, c in ipairs(all) do
        if not near and c.x == src.x and c.y == src.y and c.z == src.z then return called(c) end
        if not c.yields and at[k(c.x, c.y, c.z)] then return called(c) end
        if not near and not c.yields then
            if c.x == g.x and c.y == g.y and c.z >= g.hz - 1 and c.z < g.top then return called(c) end
            local t = B().tile_info(c.x, c.y, c.z)
            if not t or t.feature then return called(c) end
        end
    end
end

local function due_of(src, d, t)
    local s = tile_state(src)
    if s == 'built' then return nil, nil, s end
    if s == 'undug' then return nil, 'its corridor tile is not dug yet', s end
    if s == 'taken' or s == 'unread' then return nil, 'something stands on its corridor tile', s end
    if s == 'planned' then return nil, 'its wall waits for a mason', s end
    local at = tonumber(d.refused[src.key])
    if at and t >= at and t - at < AGAIN then return nil, 'the game refused its wall (asked again in a day)', s end
    local who = beyond(src)
    if who then return nil, who .. ' is still beyond it: walled once everybody is up', s end
    for _, x in ipairs(W().dangers() or {}) do
        if math.max(math.abs(x.x - src.x), math.abs(x.y - src.y), math.abs(x.z - src.z)) <= NEAR then
            return nil, tostring(x.name or 'a danger') .. ' is near it: no mason is sent', s
        end
    end
    if F().free_stones() < 1 then return nil, 'a stone or a block is wanted for its wall', s end
    return 'wall', nil, s
end

function step(data, dry)
    if not on() then return nil end
    local d, t = load_book(), W().now_tick()
    for _, src in ipairs(sources(data)) do
        if due_of(src, d, t) == 'wall' then
            local out = {stage = 'plug', x = src.x, y = src.y, z = src.z, project_id = src.pid, walls = 1}
            if dry then return out end
            local ok, st = pcall(B().quickfort_apply, 'build', {{x = 0, y = 0, text = 'Cw'}}, src.z, src.x, src.y)
            local done = ok and B().stat(st, 'build_designated') >= 1
            d[done and 'walls' or 'refused'][src.key] = t
            save(d)
            out.placed = done and 1 or 0
            if not done then out.stage, out.error = 'refused', 'the game would place no wall on the corridor tile' end
            pcall(function() W().watch_start() end)
            return out
        end
    end
end

function active()
    if not on() then return next(load_book().held) ~= nil end
    local d = load_book()
    return next(d.walls) ~= nil or next(d.held) ~= nil
end

local function take_down(src, d, t)
    local at = tonumber(d.down[src.key])
    if at and t >= at and t - at < AGAIN then return true end
    local ok, done = pcall(function() return dfhack.constructions.designateRemove(xyz2pos(src.x, src.y, src.z)) end)
    if ok and done then d.down[src.key] = t end
    return ok and done and true or false
end

-- Each beat of the wells' watcher
function watch(data)
    local d, t, r = load_book(), W().now_tick(), {held = 0, resumed = 0, down = 0, built = 0}
    if next(d.walls) == nil and next(d.held) == nil then return r end
    local act, changed, seen = F().acting(), false, {}
    for _, src in ipairs(sources(data)) do
        seen[src.key] = true
        if d.walls[src.key] then
            local s = tile_state(src)
            if s == 'planned' then
                local j, who = F().wall_job(src.x, src.y, src.z), beyond(src)
                -- (its own mason on the tile's far side counts: he would wall himself in)
                if j and who and not j.suspended then
                    j.set(true)
                    d.held[src.key], changed, r.held = j.id or true, true, r.held + 1
                elseif j and not who and act and on() and d.held[src.key] == (j.id or true) then
                    if j.suspended then j.set(false); r.resumed = r.resumed + 1 end
                    d.held[src.key], changed = nil, true
                end
            elseif s == 'built' then
                r.built = r.built + 1
                if d.held[src.key] then d.held[src.key], changed = nil, true end
                if act and beyond(src, true) and take_down(src, d, t) then changed, r.down = true, r.down + 1 end
            elseif s == 'free' then                       -- taken down, or its plan gone: step() sees to it again
                d.walls[src.key], d.held[src.key], d.down[src.key], changed = nil, nil, nil, true
            end
        end
    end
    -- a gallery needed again (the beast gone, a given-up well taken up): our wall in it comes down, its plan is dropped
    for key in pairs(d.walls) do
        if not seen[key] then
            local x, y, z = key:match('^(-?%d+),(-?%d+),(-?%d+)$')
            local src = {key = key, x = int(x), y = int(y), z = int(z)}
            local s = tile_state(src)
            if s == 'built' and act then
                if take_down(src, d, t) then changed, r.down = true, r.down + 1 end
            elseif s == 'planned' and act then
                pcall(function() dfhack.buildings.deconstruct(dfhack.buildings.findAtTile(xyz2pos(src.x, src.y, src.z))) end)
            elseif s ~= 'built' and s ~= 'planned' then
                d.walls[key], d.held[key], d.down[key], changed = nil, nil, nil, true
            end
        end
    end
    if changed then save(d) end
    return r
end

-- Somebody stranded in walk group `target` behind one of these walls (ai-well-safety rescue): it comes down. nil: none is in their way.
function open_for(p, target, dry)
    local d, t = load_book(), W().now_tick()
    for _, src in ipairs(sources({list = {p}})) do
        if built(src) then
            local theirs = false
            for _, c in ipairs(src.cells) do
                for dx = -1, 1 do for dy = -1, 1 do theirs = theirs or B().walk_group(c.x + dx, c.y + dy, c.z) == target end end
            end
            if theirs then
                if dry then return {ok = true, dry_run = true, unwall = {x = src.x, y = src.y, z = src.z}} end
                local again = d.down[src.key] ~= nil
                if not take_down(src, d, t) then
                    return {ok = false, rejected = true, refused = true, waiting = true,
                            error = ('the game would not take down the wall at x%d y%d z%d on their way up'):format(src.x, src.y, src.z)}
                end
                save(d)
                if again then return {ok = false, rejected = true, digging = true, error = 'the wall on their way up is already coming down'} end
                return {ok = true, unwall = {x = src.x, y = src.y, z = src.z}, project_id = p.id}
            end
        end
    end
end

function report(data)
    if not on() then return {} end
    local d, t, out = load_book(), W().now_tick(), {}
    for _, src in ipairs(sources(data)) do
        local due, why, s = due_of(src, d, t)
        out[#out + 1] = {x = src.x, y = src.y, z = src.z, kind = src.kind == 'stair' and 'plug' or 'gallery', project_id = src.pid,
                         closed = s == 'built', due = due, why = why, walls_left = s == 'built' and 0 or 1}
    end
    return out
end
