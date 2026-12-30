-- Map floor geometry, measure access losses, and normalize cross-link records.
--@ module = true
VERSION_MARK = '0.110.0'

local empty = {}

local function field(value, key)
    if type(value) == 'table' then return rawget(value, key) end
end

local function whole(value)
    return type(value) == 'number' and value % 1 == 0
end

local function positive_id(value)
    return whole(value) and value > 0
end

local function entries(value)
    local source = type(value) == 'table' and value or empty
    local keys = {}
    for key in next, source do
        if positive_id(key) then keys[#keys + 1] = key end
    end
    table.sort(keys)
    local index = 0
    return function()
        index = index + 1
        local key = keys[index]
        if key then return key, rawget(source, key) end
    end
end

local function points(value)
    local result = {}
    for _, point in entries(value) do
        local x, y = field(point, 1), field(point, 2)
        if whole(x) and whole(y) then result[#result + 1] = {x, y} end
    end
    return result
end

local function get(set, x, y)
    return field(field(set, x), y)
end

local function put(set, x, y, value)
    local row = set[x]
    if not row then
        row = {}
        set[x] = row
    end
    row[y] = value
end

local function mark(set, tiles)
    for _, tile in ipairs(tiles) do put(set, tile[1], tile[2], true) end
end

local function call(callback, x, y)
    local ok, value = pcall(callback, x, y)
    if ok then return value end
end

local function in_bounds(x, y)
    return x >= -200 and x <= 200 and y >= -200 and y <= 200
end

local function local_point(run, x, y)
    local rx, ry = x - run.ox, y - run.oy
    local dx, dy = run.dx, run.dy
    return (rx * dx + ry * dy) / run.norm, (ry * dx - rx * dy) / run.norm
end

local function world_point(run, u, v)
    return run.ox + u * run.dx - v * run.dy, run.oy + u * run.dy + v * run.dx
end

local function add_tile(tiles, run, u, v)
    local x, y = world_point(run, u, v)
    if whole(x) and whole(y) then tiles[#tiles + 1] = {x, y} end
end

-- (0.120 w2, joined with ai-hallforms) a hall's true dug half width at column u: a neck 0, an undug shoulder still 1
local function dug_half(run, u)
    if run.neck and u == run.n + 1 then return 0 end
    if run.h == 2 and run.shoulder and (not run.wide_to or u > run.wide_to) then return 1 end
    return run.h
end

local function column(run, u)
    local tiles = {}
    local h = dug_half(run, u)
    for v = -h, h do add_tile(tiles, run, u, v) end
    return tiles
end

local function read_run(value, hub)
    local id, parent = field(value, 'id'), field(value, 'parent')
    local ox, oy = field(value, 'ox'), field(value, 'oy')
    local dx, dy = field(value, 'dx'), field(value, 'dy')
    if not whole(id) or id == 0 or not whole(ox) or not whole(oy)
        or not whole(dx) or not whole(dy) or (dx == 0 and dy == 0) then
        return
    end
    parent = whole(parent) and parent or 0
    local h, len, wide_to = field(value, 'half'), field(value, 'len'), field(value, 'wide_to')
    local n = parent == 0 and hub or (field(value, 'node') == 5 and 2 or 1)
    dx, dy = dx + 0.0, dy + 0.0
    return {
        id = id, parent = parent, ox = ox + 0.0, oy = oy + 0.0, dx = dx, dy = dy, norm = dx * dx + dy * dy,
        n = n, h = (h == 0 or h == 1 or h == 2) and h or 1,
        court = n == 2 and field(value, 'court') == 7 and 3 or n, court_dug = field(value, 'court_dug') == true,
        shoulder = field(value, 'shoulder') == true, wide_to = whole(wide_to) and wide_to + 0.0 or nil,
        last = n + (whole(len) and len > 0 and len + 0.0 or 0),
        neck = field(value, 'neck') == true, released = field(value, 'closed') == 'released',
    }
end

local function read_rect(value)
    local x1, y1, x2, y2 = field(value, 1) or field(value, 'x1'), field(value, 2) or field(value, 'y1'),
        field(value, 3) or field(value, 'x2'), field(value, 4) or field(value, 'y2')
    if whole(x1) and whole(y1) and whole(x2) and whole(y2) then
        return {math.min(x1, x2), math.min(y1, y2), math.max(x1, x2), math.max(y1, y2)}
    end
end

local function read_slot(value, index, by_id)
    local id, side = field(value, 'run'), field(value, 'side')
    local axial = field(value, 'axial') == true or side == 0
    local u, w, d = field(value, 'u'), field(value, 'w'), field(value, 'd')
    return {
        index = index, run = whole(id) and by_id[id] or nil,
        live = field(value, 'dead') ~= true, axial = axial,
        rect = axial and read_rect(field(value, 'rect')) or nil,
        side = (side == 1 or side == -1) and side or nil,
        u = whole(u) and u + 0.0 or nil, w = whole(w) and w > 0 and w or nil,
        d = whole(d) and d >= 0 and d or nil,
    }
end

local function room_tile(slot, x, y)
    local rect = slot.rect
    if rect then return x >= rect[1] and x <= rect[3] and y >= rect[2] and y <= rect[4] end
    if not (slot.run and slot.u and slot.w and slot.d) then return false end
    local u, v = local_point(slot.run, x, y)
    if not whole(u) or not whole(v) or u < slot.u then return false end
    if slot.axial then
        local low = -(slot.w // 2)
        return u - slot.u <= slot.d and v >= low and v - low < slot.w
    end
    if not slot.side then return false end
    local row, wall = v * slot.side, slot.run.h + 1
    return u - slot.u < slot.w and row >= wall and row - wall <= slot.d
end

local function build_grid(floor, look, opts)
    local link_set = tiles_of(floor)
    local shoulders = field(opts, 'shoulders') == true
    local hub, stairs, step_set = 1, {{0, 0}}, {}
    put(step_set, 0, 0, true)
    for _, tile in ipairs(points(field(floor, 'steps'))) do
        if not get(step_set, tile[1], tile[2]) then
            hub = 2
            stairs[#stairs + 1] = tile
            put(step_set, tile[1], tile[2], true)
        end
    end

    local runs, by_id, slots = {}, {}, {}
    local g = {stairs = stairs, rooms = {}}
    for _, value in entries(field(floor, 'runs')) do
        local run = read_run(value, hub)
        if run then
            by_id[run.id] = by_id[run.id] or run
            if not run.released then
                runs[#runs + 1] = run
                g.rooms[run.id] = 0
            end
        end
    end
    for index, value in entries(field(floor, 'slots')) do
        if type(value) == 'table' then
            local slot = read_slot(value, index, by_id)
            slots[#slots + 1] = slot
            if slot.live and slot.run and not slot.run.released then
                local id = slot.run.id
                g.rooms[id] = g.rooms[id] + 1
            end
        end
    end

    local memo = {}
    function g.at(x, y)
        if not whole(x) or not whole(y) then return 'bad' end
        local kind = get(memo, x, y)
        if kind then return kind end
        if get(step_set, x, y) then
            kind = 'stair'
        else
            for _, slot in ipairs(slots) do
                if room_tile(slot, x, y) then
                    kind = 'room'
                    break
                end
            end
            local seen
            if not kind and get(link_set, x, y) then
                seen = call(look, x, y) or false
                if seen == 'open' then kind = 'hall' end
            end
            local claimed = math.abs(x) <= hub and math.abs(y) <= hub
            local shoulder = false
            if not kind then
                for _, run in ipairs(runs) do
                    local u, v = local_point(run, x, y)
                    if whole(u) and whole(v) then
                        local au, av = math.abs(u), math.abs(v)
                        local in_node = au <= run.court and av <= run.court
                        local in_hall = u > run.n and u <= run.last and av <= run.h
                        local dug = in_hall and av <= dug_half(run, u)
                        local undug_ring = in_node and run.court == 3 and not run.court_dug and (au == 3 or av == 3)
                        if undug_ring and not dug then
                            kind = 'bad'
                            break
                        end
                        if in_hall and not dug then
                            if not (shoulders and run.h == 2 and run.shoulder and not (run.neck and u == run.n + 1)) then
                                kind = 'bad'
                                break
                            end
                            shoulder = true
                        elseif in_node or in_hall then
                            claimed = true
                        end
                    end
                end
            end
            if not kind then
                if seen == nil then seen = call(look, x, y) end
                kind = seen == 'open' and not shoulder and 'hall' or (seen == 'rock' and not claimed and 'rock' or 'bad')
            end
        end
        put(memo, x, y, kind)
        return kind
    end

    function g.run_at(x, y)
        if not whole(x) or not whole(y) then return 0 end
        local in_hub = x >= -hub and x <= hub and y >= -hub and y <= hub
        for _, run in ipairs(runs) do
            local u, v = local_point(run, x, y)
            if whole(u) and whole(v) then
                local nr = run.court_dug and run.court or run.n
                if math.abs(u) <= nr and math.abs(v) <= nr and not (nr == 3 and math.abs(u) == 3 and math.abs(v) == 3)
                    and (run.parent ~= 0 or not in_hub) then
                    return run.id
                end
                if u > run.n and u <= run.last and math.abs(v) <= dug_half(run, u) then return run.id end
            end
        end
        return 0
    end

    function g.root(id)
        if not whole(id) then return 0 end
        for _ = 0, 30 do
            local run = by_id[id]
            if not run or run.released then return 0 end
            if run.parent == 0 then return id end
            id = run.parent
        end
        return 0
    end

    return g, runs, slots, by_id, hub, step_set
end

function grid(floor, look, opts)
    local g = build_grid(floor, look, opts)
    return g
end

local function flood(starts, gone, pass, limit)
    local seen, queue = {}, {}
    local function visit(x, y, distance)
        if #queue < limit and in_bounds(x, y) and get(seen, x, y) == nil
            and get(gone, x, y) ~= true and pass(x, y) then
            put(seen, x, y, distance)
            queue[#queue + 1] = {x, y}
        end
    end
    for _, tile in ipairs(starts) do visit(tile[1], tile[2], 0) end
    local head = 1
    while head <= #queue and #queue < limit do
        local x, y = queue[head][1], queue[head][2]
        local distance = get(seen, x, y) + 1
        for dx = -1, 1 do
            for dy = -1, 1 do
                if dx ~= 0 or dy ~= 0 then visit(x + dx, y + dy, distance) end
            end
        end
        head = head + 1
    end
    return seen
end

local function hall_pass(at)
    return function(x, y)
        local kind = call(at, x, y)
        return kind == 'hall' or kind == 'stair'
    end
end

function reach(g, starts, gone)
    return flood(points(starts), gone, hall_pass(field(g, 'at')), 6000)
end

local function front(slot)
    local run = slot.run
    local tiles = {}
    if not run or run.released or run.last == run.n then return tiles end
    if slot.axial then return column(run, run.last) end
    if not (slot.side and slot.u and slot.w) then return tiles end

    local first = math.max(slot.u, run.n + (run.neck and run.h ~= 0 and 2 or 1))
    local last = math.min(slot.u + (slot.w - 1), run.last)
    -- Clip to a world axis that changes along the hall.
    local origin_x, origin_y = world_point(run, 0, slot.side * run.h)
    local origin, delta = origin_x, run.dx
    if delta == 0 then origin, delta = origin_y, run.dy end
    local edge1, edge2 = (-200 - origin) / delta, (200 - origin) / delta
    first = math.max(first, math.ceil(math.min(edge1, edge2)))
    last = math.min(last, math.floor(math.max(edge1, edge2)))
    for offset = 0, math.min(400, last - first) do
        local u = first + offset
        local x, y = world_point(run, u, slot.side * dug_half(run, u))
        if in_bounds(x, y) then tiles[#tiles + 1] = {x, y} end
    end
    return tiles
end

local function touches(seen, tiles)
    for _, tile in ipairs(tiles) do
        if get(seen, tile[1], tile[2]) ~= nil then return true end
    end
    return false
end

function loss(floor, look, opts)
    local g, runs, slots, by_id, hub, step_set = build_grid(floor, look, opts)
    local starts = points(field(opts, 'starts'))
    for _, tile in ipairs(g.stairs) do starts[#starts + 1] = tile end
    local least = field(opts, 'least')
    if type(least) ~= 'number' or least ~= least then least = 4 end
    local pass = hall_pass(g.at)
    local before = flood(starts, nil, pass, 6000)
    local served = {}
    for _, slot in ipairs(slots) do
        if slot.live then
            local tiles = front(slot)
            if touches(before, tiles) then served[#served + 1] = {index = slot.index, tiles = tiles} end
        end
    end

    local pieces, weak, order = {}, {}, {}
    local function trial(what, id, tiles)
        local gone, lost = {}, {}
        mark(gone, tiles)
        local after = flood(starts, gone, pass, 6000)
        for _, slot in ipairs(served) do
            if not touches(after, slot.tiles) then lost[#lost + 1] = slot.index end
        end
        local piece = {what = what, id = id, tiles = tiles, lost = lost, n = #lost}
        pieces[#pieces + 1] = piece
        if what ~= 'landing' and piece.n >= least then
            weak[#weak + 1] = piece
            order[piece] = #pieces
        end
    end

    local landing = {}
    for x = -hub, hub do
        for y = -hub, hub do
            if not get(step_set, x, y) then landing[#landing + 1] = {x, y} end
        end
    end
    for _, tile in ipairs(g.stairs) do landing[#landing + 1] = tile end
    trial('landing', 0, landing)
    for _, run in ipairs(runs) do
        if run.last > run.n then trial('crossing', run.id, column(run, run.n + 1)) end
        local parent = by_id[run.parent]
        if parent and parent ~= run and not parent.released then
            local node = {}
            for u = -run.n, run.n do
                for v = -run.n, run.n do add_tile(node, run, u, v) end
            end
            trial('node', run.id, node)
        end
    end
    for _, link in entries(field(floor, 'links')) do
        local id = field(link, 'id')
        if positive_id(id) then trial('link', id, points(field(link, 'tiles'))) end
    end
    table.sort(weak, function(a, b)
        if a.n ~= b.n then return a.n > b.n end
        return order[a] < order[b]
    end)
    return {pieces = pieces, weak = weak, rooms = #served}
end

local function kinds(list, defaults)
    local result = {}
    for _, kind in entries(type(list) == 'table' and list or defaults) do
        if type(kind) == 'string' then result[kind] = true end
    end
    return result
end

function closed(pass, rooms, starts, opts)
    local meeting = kinds(field(opts, 'meeting'), {'dining'})
    local beds = kinds(field(opts, 'beds'), {'bedrooms', 'suites'})
    local food = kinds(field(opts, 'food'), {'storage', 'farms'})
    local gone, checked, memo = {}, {}, {}
    for _, room in entries(rooms) do
        local id, kind = field(room, 'id'), field(room, 'kind')
        if meeting[kind] or beds[kind] or food[kind] then
            local tiles = points(field(room, 'tiles'))
            if meeting[kind] then mark(gone, tiles) end
            if id ~= nil and (beds[kind] or food[kind]) then
                checked[#checked + 1] = {id = id, kind = kind, tiles = tiles}
            end
        end
    end
    local function walkable(x, y)
        local value = get(memo, x, y)
        if value == nil then
            value = call(pass, x, y) == true
            put(memo, x, y, value)
        end
        return value
    end
    local landings = points(starts)
    local before = flood(landings, nil, walkable, 20000)
    local after = next(gone) and flood(landings, gone, walkable, 20000) or before
    local beds_lost, food_lost = {}, {}
    for _, room in ipairs(checked) do
        if touches(before, room.tiles) and not touches(after, room.tiles) then
            if beds[room.kind] then beds_lost[#beds_lost + 1] = room.id end
            if food[room.kind] then food_lost[#food_lost + 1] = room.id end
        end
    end
    return {ok = #beds_lost == 0 and #food_lost == 0, beds_lost = beds_lost, food_lost = food_lost, gone = gone, reach = after}
end

function record(floor, cand, pid)
    local highest = 0
    for _, link in entries(field(floor, 'links')) do
        local id = field(link, 'id')
        if positive_id(id) and id > highest then highest = id end
    end
    return {
        id = highest + (highest == math.maxinteger and 1.0 or 1),
        a = field(cand, 'a'), b = field(cand, 'b'), tiles = points(field(cand, 'tiles')),
        wide = field(cand, 'wide'), pid = pid, state = 'marked', bridge = field(cand, 'bridge') == true or nil,
    }
end

function clean(links)
    local result, used = {}, {}
    for _, link in entries(links) do
        local id = field(link, 'id')
        if positive_id(id) and not used[id] then
            local tiles = points(field(link, 'tiles'))
            if #tiles > 0 then
                local a, b, wide = field(link, 'a'), field(link, 'b'), field(link, 'wide')
                local pid, state = field(link, 'pid'), field(link, 'state')
                result[#result + 1] = {
                    id = id, a = whole(a) and a or 0, b = whole(b) and b or 0, tiles = tiles,
                    wide = whole(wide) and wide >= 1 and wide <= 3 and wide or 2,
                    pid = (type(pid) == 'number' or type(pid) == 'string') and pid or nil,
                    state = state == 'open' and 'open' or 'marked', bridge = field(link, 'bridge') == true or nil,
                }
                used[id] = true
            end
        end
    end
    if #result > 0 then return result end
end

function tiles_of(floor)
    local result = {}
    for _, link in entries(field(floor, 'links')) do mark(result, points(field(link, 'tiles'))) end
    return result
end
