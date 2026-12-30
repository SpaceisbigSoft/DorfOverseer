--@ module = true
-- Hall form rules and stair-relative geometry for fort floors.
VERSION_MARK = '0.110.0'

local function get(record, key)
    if type(record) == 'table' then
        return rawget(record, key)
    end
end

local function next_item(list, index)
    index = index + 1
    local value = get(list, index)
    if value ~= nil then
        return index, value
    end
end

local function items(record, key)
    return next_item, get(record, key), 0
end

local function integer(value)
    if type(value) == 'number' then
        return math.tointeger(value)
    end
end

local function field_integer(record, key, index)
    return integer(get(record, key)) or integer(get(record, index))
end

local function limit(value, default, minimum)
    local number = integer(value)
    if number and number >= minimum then
        return number
    end
    return default
end

function half_of(run)
    local half = get(run, 'half')
    if half == 0 or half == 2 then
        return half
    end
    return 1
end

function core_of(run)
    local half = half_of(run)
    if half == 2 and get(run, 'shoulder') == true then
        return 1
    end
    return half
end

function rules(form, run_max)
    local name = get(form, 'name')
    local result = {name = name, halves = {1}, landing_gap = 1, courts = {3}}
    if name == 'guarded_cross' then
        result.sight = integer(run_max)
    elseif name == 'cloister' then
        result.lanes = 12
        result.landing = 'walk'
    elseif name == 'street' then
        result.halves = {2, 1}
        result.courts = {5}
        result.landing = 'pillars'
    elseif name == 'bends' then
        if get(form, 'spur') == 1 then
            result.spur = {rooms = 4, kinds = {bedrooms = true}}
        end
    elseif name == 'crosscuts' then
        result.lanes = 12
    elseif name == 'courts' then
        result.courts = {7, 5}
    else
        return nil
    end
    return result
end

local function hub_radius(floor)
    for _, tile in items(floor, 'steps') do
        local x = field_integer(tile, 'x', 1)
        local y = field_integer(tile, 'y', 2)
        if x and y and (x ~= 0 or y ~= 0) then
            return 2
        end
    end
    return 1
end

local function in_square(x, y, radius)
    return x >= -radius and x <= radius and y >= -radius and y <= radius
end

local function hub_pillar(floor, x, y, radius)
    return radius == 2 and get(floor, 'landing') == 'pillars'
        and (x == -2 or x == 2) and (y == -2 or y == 2)
end

function kept(floor, x, y)
    return hub_pillar(floor, x, y, hub_radius(floor))
end

local function first_column(run)
    return get(run, 'node') == 5 and 3 or 2
end

local function last_column(run)
    local offset = first_column(run) - 1
    local len = integer(get(run, 'len'))
    if len and len <= math.maxinteger - offset then
        return len + offset
    end
end

local function axes(run)
    local ox = integer(get(run, 'ox'))
    local oy = integer(get(run, 'oy'))
    local dx = integer(get(run, 'dx'))
    local dy = integer(get(run, 'dy'))
    local horizontal = dy == 0 and (dx == -1 or dx == 1)
    local vertical = dx == 0 and (dy == -1 or dy == 1)
    if ox and oy and (horizontal or vertical) then
        return {ox = ox, oy = oy, dx = dx, dy = dy}
    end
end

local function to_xy(axis, u, v)
    return axis.ox + u * axis.dx - v * axis.dy, axis.oy + u * axis.dy + v * axis.dx
end

local function to_uv(axis, x, y)
    local rx, ry = x - axis.ox, y - axis.oy
    return rx * axis.dx + ry * axis.dy, ry * axis.dx - rx * axis.dy
end

local function find_run(floor, id)
    if integer(id) then
        for _, run in items(floor, 'runs') do
            if get(run, 'id') == id then
                return run
            end
        end
    end
end

local function gate_near(floor, id, side, u)
    for _, slot in items(floor, 'slots') do
        if get(slot, 'run') == id and get(slot, 'side') == side then
            local gate = get(slot, 'gate')
            local a = field_integer(gate, 'a', 1)
            local b = field_integer(gate, 'b', 2)
            if a and b and a <= b and a - 1 <= u and b >= u - 1 then
                return true
            end
        end
    end
    return false
end

local function add_work_tile(piece, axis, radius, u, v, pillar)
    local x, y = to_xy(axis, u, v)
    if not in_square(x, y, radius) then
        local list = pillar and piece.pillars or piece.tiles
        list[#list + 1] = {x = x, y = y}
    end
end

function work(floor, opts)
    local most = limit(get(opts, 'most'), 24, 0)
    local pillar = limit(get(opts, 'pillar'), 4, 1)
    local radius = hub_radius(floor)
    for _, run in items(floor, 'runs') do
        local id = integer(get(run, 'id'))
        local u0, e = first_column(run), last_column(run)
        local axis = axes(run)
        if id and axis and e and e >= u0 and get(run, 'closed') ~= 'released' then
            if u0 == 3 and get(run, 'court') == 7 and get(run, 'court_dug') ~= true then
                local piece = {run = id, what = 'court', tiles = {}, pillars = {}}
                for u = -3, 3 do
                    for v = -3, 3 do
                        local rim_u, rim_v = math.abs(u) == 3, math.abs(v) == 3
                        if rim_u or rim_v then
                            add_work_tile(piece, axis, radius, u, v, rim_u and rim_v)
                        end
                    end
                end
                return piece
            end
            if most > 0 and half_of(run) == 2 and get(run, 'shoulder') == true then
                local old = integer(get(run, 'wide_to')) or u0 - 1
                if old < e then
                    local first = math.max(u0, old + 1)
                    local last = first + math.min(e - first, most - 1)
                    local piece = {run = id, what = 'shoulder', from = first, to = last, tiles = {}, pillars = {}}
                    local parent = get(run, 'parent')
                    local at_hub = parent == nil or parent == 0
                    for offset = 0, last - first do
                        local u = first + offset
                        local landing_corner = at_hub and radius == 1 and u == 2
                        -- a neck's door stands alone in its column: no way round it through the shoulders
                        local neck = get(run, 'neck') == true and u == u0
                        local interval = (u - u0) % pillar == pillar - 1
                        for v = -2, 2, 4 do
                            local post = landing_corner or neck or (interval and not gate_near(floor, id, v // 2, u))
                            add_work_tile(piece, axis, radius, u, v, post)
                        end
                    end
                    return piece
                end
            end
        end
    end
end

function widened(floor, w)
    local run = find_run(floor, get(w, 'run'))
    if not run then
        return false
    end
    local what = get(w, 'what')
    if what == 'court' then
        rawset(run, 'court_dug', true)
        return true
    end
    if what == 'shoulder' then
        local last = integer(get(w, 'to'))
        local e = last_column(run)
        if last and e then
            local old = integer(get(run, 'wide_to')) or last
            local wide_to = math.min(e, math.max(old, last))      -- (the run may have been cut back meanwhile)
            rawset(run, 'wide_to', wide_to)
            if wide_to >= e then
                rawset(run, 'shoulder', nil)
            end
            return true
        end
    end
    return false
end

local function target_at(floor, id, x, y, radius)
    if in_square(x, y, radius) then
        if not hub_pillar(floor, x, y, radius) then
            return 0
        end
        return nil
    end
    for _, run in items(floor, 'runs') do
        local other = integer(get(run, 'id'))
        local axis = axes(run)
        if other and other ~= id and axis then
            local u, v = to_uv(axis, x, y)
            local u0, e = first_column(run), last_column(run)
            local node_radius = u0 - 1
            if u0 == 3 and get(run, 'court') == 7 and get(run, 'court_dug') == true then
                node_radius = 3
            end
            local core = core_of(run)
            if core == 1 and half_of(run) == 2 and u <= (integer(get(run, 'wide_to')) or 0) then core = 2 end
            local corner = node_radius == 3 and math.abs(u) == 3 and math.abs(v) == 3
            if in_square(u, v, node_radius) and not corner or (e and u >= u0 and u <= e and v >= -core and v <= core) then
                return other
            end
        end
    end
end

local function slot_bounds(floor, slot)
    local side = get(slot, 'side')
    local x1, y1, x2, y2
    if side == 0 and get(slot, 'axial') == true then
        local rect = get(slot, 'rect')
        x1, y1 = field_integer(rect, 'x1', 1), field_integer(rect, 'y1', 2)
        x2, y2 = field_integer(rect, 'x2', 3), field_integer(rect, 'y2', 4)
    elseif side == -1 or side == 1 then
        local run = find_run(floor, get(slot, 'run'))
        local axis = axes(run)
        local u = integer(get(slot, 'u'))
        local w = integer(get(slot, 'w'))
        local d = integer(get(slot, 'd'))
        if axis and u and w and w > 0 and d and d >= 0 then
            local v = half_of(run) + 1
            x1, y1 = to_xy(axis, u, v * side)
            x2, y2 = to_xy(axis, u + (w - 1), (v + d) * side)
        end
    end
    if x1 and y1 and x2 and y2 then
        return {math.min(x1, x2), math.min(y1, y2), math.max(x1, x2), math.max(y1, y2)}
    end
end

function ring_gap(floor, id, most)
    local run = find_run(floor, id)
    local e = last_column(run)
    local axis = axes(run)
    local closed = get(run, 'closed')
    if not axis or not e or e < first_column(run) or closed == 'released' or closed == 'terminus' then
        return nil, 'no open end'
    end

    local radius = hub_radius(floor)
    local reach = math.min(limit(most, 12, 0), math.maxinteger - e)
    local target, gap
    for distance = 1, reach do
        local x, y = to_xy(axis, e + distance, 0)
        target = target_at(floor, id, x, y, radius)
        if target then
            gap = distance - 1
            break
        end
    end
    if not target then
        return nil, 'nothing ahead'
    end
    if gap == 0 then
        return nil, 'joined'
    end

    local boxes, tiles = {}, {}
    for _, slot in items(floor, 'slots') do
        local box = slot_bounds(floor, slot)
        if box then
            boxes[#boxes + 1] = box
        end
    end
    for distance = 1, gap do
        for v = -1, 1 do
            local x, y = to_xy(axis, e + distance, v)
            for _, box in ipairs(boxes) do
                if x >= box[1] and y >= box[2] and x <= box[3] and y <= box[4] then
                    return nil, 'a room stands in it'
                end
            end
            tiles[#tiles + 1] = {x = x, y = y}
        end
    end
    return {a = id, b = target, gap = gap, tiles = tiles}
end

function ring_gaps(floor, most)
    local gaps = {}
    for _, run in items(floor, 'runs') do
        local gap = ring_gap(floor, get(run, 'id'), most)
        if gap then
            gaps[#gaps + 1] = gap
        end
    end
    table.sort(gaps, function(a, b)
        if a.gap == b.gap then
            return a.a < b.a
        end
        return a.gap < b.gap
    end)
    return gaps
end

-- For ai-floorplace, on its working copy of a floor (runs with u0 and h, `fixed` the boxes of hub, halls and nodes): the
-- strips straight ahead of the halls' ends that meet another hall within `most` tiles. No room is put there, so that the
-- ring (or the cut between two ways) can be closed later; ring_gap finds the same gap on the saved record.
function strips(S, most)
    local out = {}
    for _, r in ipairs(S.runs) do
        if r.len > 0 and r.h > 0 and r.closed ~= 'terminus' then
            local e = r.u0 + r.len - 1
            local x, y = r.ox + e * r.dx, r.oy + e * r.dy
            local near
            for _, o in ipairs(S.fixed) do
                if o.run ~= r.id and not o.off then
                    local d
                    if r.dx ~= 0 then
                        if o.y1 <= y and o.y2 >= y then d = r.dx > 0 and o.x1 - x or x - o.x2 end
                    elseif o.x1 <= x and o.x2 >= x then
                        d = r.dy > 0 and o.y1 - y or y - o.y2
                    end
                    if d and d > 0 and (not near or d < near) then near = d end
                end
            end
            if near and near > 1 and near - 1 <= most then
                local ax, ay = x + r.dx, y + r.dy
                local bx, by = x + (near - 1) * r.dx, y + (near - 1) * r.dy
                local px, py = math.abs(r.dy), math.abs(r.dx)
                out[#out + 1] = {run = r.id, x1 = math.min(ax, bx) - px, y1 = math.min(ay, by) - py,
                                 x2 = math.max(ax, bx) + px, y2 = math.max(ay, by) + py}
            end
        end
    end
    return out
end

-- Long streets keep room on both shoulders for later links.
local MIN_STREET, INTERVAL, LINK_GAP = 24, 20, 4      -- guesses for where a link is worth leaving room
GAPS = {}

local function gap_occupied(run, first, last)
    for _, side in ipairs({-1, 1}) do
        for _, slot in ipairs(run.ss[side]) do
            if slot.u <= last and slot.e >= first then return true end
        end
    end
    return false
end

function GAPS.after(run, first, last, cap)
    if cap - run.u0 + 1 <= MIN_STREET or run.h == 0 then return nil end
    for u = run.u0 + INTERVAL - 2, last, INTERVAL do
        local ending = u + LINK_GAP - 1
        if first <= ending and not gap_occupied(run, u, ending) then return ending + 1 end
    end
end

function GAPS.tail(run, last_room, need, reach)
    if run.closed or run.nkids > 0 or run.h == 0 or need - run.u0 + 1 <= MIN_STREET then return need end
    local wanted = math.max(need, last_room + LINK_GAP)
    return wanted <= reach and wanted or need
end

local function long_street(floor, placement)
    local long = {}
    for _, runs in ipairs({floor.runs or {}, placement.runs}) do
        for _, run in ipairs(runs) do long[run.id] = run.len > MIN_STREET end
    end
    for _, put in ipairs(placement.puts) do
        if not put.axial and long[put.run] then return true end
    end
    return false
end

function GAPS.place(place, floor, req, G, env)
    local plain = {}
    for k, v in pairs(G) do plain[k] = v end
    plain.gaps = nil
    local before, why = place(floor, req, plain, env)
    if not before or env.late() or not long_street(floor, before) then return before, why end
    return place(floor, req, G, env) or before
end
