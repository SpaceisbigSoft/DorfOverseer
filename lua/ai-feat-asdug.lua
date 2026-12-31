--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-asdug (0.112 6.4, brain/features/f_asdug.py): a bedrooms level is lived in as it is dug.
--
-- Fort C, 254 to 257: 24 to 36 dwarves without a room for three years. Seven bedrooms levels of 280 to 520 tiles were
-- begun; one was given up with 388 of its 521 tiles dug, and every whole room in it was lost with the rest.
--
--   action level_cut {project_id, dry_run}   the level ends where its digging has got to: the rooms that are whole and in
--                  reach stay, the drawing of the others is taken out and their marks with it (nothing is ever marked
--                  here); it is dug then, and furnished, followed and closed like any other. The households still without
--                  a room are counted anew and get the next level.
--   never          a landmark's, a plan's or the ruler's own level; a dormitory (one hall); one whose stairs are not
--                  cut. The tiles of its floor's hall stay marked: other levels hang on them.
--   section asdug  {levels = {{id, rooms, ready, left}}}: the bedrooms levels being dug, their rooms, the whole ones in
--                  a dwarf's reach, the tiles left

local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function reject(why) return {ok = false, rejected = true, error = why} end

GAME = GAME or {}
GAME.tile = function(x, y, z) return B().tile_info(x, y, z) end
GAME.reached = function(x, y, z) return B().citizen_groups()[B().walk_group(x, y, z)] == true end

local PIECE = {d = 'Door', b = 'Bed', f = 'Cabinet', h = 'Box', s = 'Statue', c = 'Chair', t = 'Table'}

local function key(x, y) return y * 4096 + x end
local function open_floor(t) return t ~= nil and t.shape ~= 'WALL' and t.hidden ~= true and not t.liquid end
local function near(r, x, y, pad) return x >= r.x - pad and x < r.x + r.w + pad and y >= r.y - pad and y < r.y + r.h + pad end

-- its rooms by the bedroom zones of its own drawing, relative to its anchor; {x, y, w, h, ready}
local function rooms_of(p)
    local a, out = p.anchor or p.stair, {}
    for _, c in ipairs(p.cells.zone or {}) do
        local w, h = tostring(c.text):match('^b%((%d+)x(%d+)%)$')
        if w then
            local r = {x = c.x, y = c.y, w = tonumber(w), h = tonumber(h), ready = true}
            for x = r.x, r.x + r.w - 1 do
                for y = r.y, r.y + r.h - 1 do
                    if r.ready and not open_floor(GAME.tile(a.x + x, a.y + y, p.z)) then r.ready = false end
                end
            end
            r.ready = r.ready and GAME.reached(a.x + r.x + r.w // 2, a.y + r.y + r.h // 2, p.z) == true
            table.insert(out, r)
        end
    end
    return out
end

local function may(p)
    if p.cottage_court then return 'the cottage court is furnished after its whole cut' end
    if p.kind ~= 'bedrooms' or p.phase ~= 'dig' then return 'only a bedrooms level that is being dug is cut' end
    if p.grand or p.ruler or type(p.cells) ~= 'table' or type(p.anchor or p.stair) ~= 'table' then return 'that level is not the brain\'s own to cut' end
    if type(p.params) == 'table' and (p.params.dormitory or p.params.landmark or p.params.ruler) then return 'that level is one work' end
    if p.reused then return 'it is made of rooms that stand already' end
    for _, c in ipairs(p.stairs or {}) do
        local t = p.stair and GAME.tile(p.stair.x + (c.dx or 0), p.stair.y + (c.dy or 0), c.z)
        if not t or not tostring(t.shape):find('^STAIR') then return 'its stairs are not cut yet' end
    end
end

function cut(a)
    local id = math.tointeger(tonumber(a.project_id))
    if not id then return reject('level_cut needs project_id') end
    local b, layouts = B(), reqscript('ai-layouts')
    local data, p = b.load_projects(), nil
    for _, q in ipairs(data.list) do if q.id == id then p = q end end
    if not p then return reject('no such AI project') end
    local why = may(p)
    if why then return reject(why) end
    local at = p.anchor or p.stair
    local keep, gone = {}, {}
    for _, r in ipairs(rooms_of(p)) do table.insert(r.ready and keep or gone, r) end
    if #keep == 0 then return reject('none of its rooms is whole and in reach yet') end
    if #gone == 0 then return reject('all its rooms are dug: nothing to cut') end
    -- what is open stays its own; the rest is let go. Rock of its floor's hall keeps its marks (other levels hang on it), but
    -- this level waits for it no more
    local hall, own, dig, undo, stairs = {}, {}, {}, {}, {}
    for _, l in ipairs(type(p.links) == 'table' and p.links or {}) do if type(l) == 'table' and l.x then hall[key(l.x, l.y)] = true end end
    for _, c in ipairs(p.cells.dig or {}) do
        if tostring(c.text):find('^[jui]%d?$') then
            stairs[key(c.x, c.y)] = true
            own[key(c.x, c.y)] = true
            table.insert(dig, c)
        end
    end
    for x, col in pairs(layouts.tiles_from_dig(p.cells.dig)) do
        for y in pairs(col) do
            if not stairs[key(x, y)] then
                local t = GAME.tile(at.x + x, at.y + y, p.z)
                if t and t.shape ~= 'WALL' then
                    own[key(x, y)] = true
                    table.insert(dig, {x = x, y = y, text = 'd'})
                elseif not hall[key(x, y)] then
                    table.insert(undo, {x = x, y = y, text = 'd'})
                end
            end
        end
    end
    local function sorted(t) table.sort(t, function(m, n) return m.y < n.y or m.y == n.y and m.x < n.x end) return t end
    sorted(dig)
    sorted(undo)
    local function in_any(list, x, y, pad) for _, r in ipairs(list) do if near(r, x, y, pad) then return true end end return false end
    local furniture, cells = {}, {}
    for mode, list in pairs(p.cells) do cells[mode] = list end
    cells.dig, cells.build, cells.zone = dig, {}, {}
    for _, c in ipairs(p.cells.build or {}) do
        local k = tostring(c.text):match('^%a+')
        local door = k == 'd'
        -- a door stands beside its room: that of a room let go goes too
        local lost = in_any(gone, c.x, c.y, door and 1 or 0) and not (door and in_any(keep, c.x, c.y, 1))
        if own[key(c.x, c.y)] and not lost then
            table.insert(cells.build, c)
            if PIECE[k] then furniture[PIECE[k]] = (furniture[PIECE[k]] or 0) + 1 end
        end
    end
    for _, c in ipairs(p.cells.zone or {}) do if in_any(keep, c.x, c.y, 0) then table.insert(cells.zone, c) end end
    for _, mode in ipairs({'smooth', 'engrave'}) do
        if type(p.cells[mode]) == 'table' then
            cells[mode] = {}
            for _, c in ipairs(p.cells[mode]) do
                -- (0.117) hall rock still marked is no wall of this level's: it is to be dug (smoothing took the job off it)
                local by = false
                local undug = hall[key(c.x, c.y)] and not own[key(c.x, c.y)]
                if not undug then for x = c.x - 1, c.x + 1 do for y = c.y - 1, c.y + 1 do by = by or own[key(x, y)] == true end end end
                if by then table.insert(cells[mode], c) end
            end
        end
    end
    local out = {ok = true, project_id = id, rooms = #keep, dropped = #gone, undug = #undo, dry_run = a.dry_run or nil}
    if a.dry_run then return out end
    p.cells, p.furniture = cells, furniture
    p.summary = type(p.summary) == 'table' and p.summary or {}
    p.summary.rooms, p.summary.beds = #keep, furniture.Bed or 0
    if type(p.params) == 'table' then p.params.rooms = #keep end
    p.cut = {rooms = #keep, dropped = #gone, undug = #undo, tick = U.abs_tick()}
    if not b.save_projects(data) then return {ok = false, error = 'could not save the project with the fort'} end
    if #undo > 0 then b.undo_dig(undo, nil, p.z, at) end
    -- (0.118) their ground too: a Merchant city's first floor kept 42 bedroom places for 20 rooms, two others' were "full"
    if type(b.floor_let_go) == 'function' then out.given_back = b.floor_let_go(p, keep) end
    return out
end

function section()
    local out = {levels = {}}
    for _, p in ipairs(B().projects_read_only().list) do
        if not may(p) then
            local n, left = 0, 0
            local rooms = rooms_of(p)
            for _, r in ipairs(rooms) do if r.ready then n = n + 1 end end
            local at = p.anchor or p.stair
            for x, col in pairs(reqscript('ai-layouts').tiles_from_dig(p.cells.dig)) do
                for y in pairs(col) do
                    local t = GAME.tile(at.x + x, at.y + y, p.z)
                    if t and t.shape == 'WALL' then left = left + 1 end
                end
            end
            table.insert(out.levels, {id = p.id, rooms = #rooms, ready = n, left = left, cut = p.cut and true or nil})
        end
    end
    return out
end

FEATURE = {
    name = 'asdug',
    actions = {level_cut = cut},
    dry_ok = {'level_cut'},
    sections = {asdug = section},
}
