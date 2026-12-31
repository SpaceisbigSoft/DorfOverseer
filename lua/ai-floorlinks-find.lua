-- Finds short cross-links between halls on one fortress floor.
--@ module = true
VERSION_MARK = '0.110.0'

local directions = {{1, 0, 'east'}, {0, 1, 'south'}, {-1, 0, 'west'}, {0, -1, 'north'}}
local LONG_REACH = 24 -- guess
local empty = {}

local function tab(value)
    return type(value) == 'table' and value or empty
end

local function integer(value, default)
    return (type(value) == 'number' and math.tointeger(value)) or default
end

local function cell(set, x, y)
    return tab(tab(set)[x])[y]
end

local function geometry(floor, stairs)
    local h, bounds, runs = 1, {math.huge, math.huge, -math.huge, -math.huge}, {}
    local function point(x, y)
        if not integer(x) or not integer(y) then return end
        bounds[1], bounds[2] = math.min(bounds[1], x), math.min(bounds[2], y)
        bounds[3], bounds[4] = math.max(bounds[3], x), math.max(bounds[4], y)
    end
    local function rect(r, u1, v1, u2, v2)
        point(r.ox + u1*r.dx - v1*r.dy, r.oy + u1*r.dy + v1*r.dx)
        point(r.ox + u2*r.dx - v2*r.dy, r.oy + u2*r.dy + v2*r.dx)
    end
    for _, entry in ipairs(stairs) do
        local p = tab(entry)
        if integer(p[1]) and integer(p[2]) and (p[1] ~= 0 or p[2] ~= 0) then h = 2 end
    end
    for _, entry in ipairs(tab(floor.runs)) do
        local r = tab(entry)
        local dx, dy, len = integer(r.dx), integer(r.dy), integer(r.len)
        local id_type = type(r.id)
        if (id_type == 'string' or (id_type == 'number' and r.id == r.id)) and r.closed ~= 'released'
            and integer(r.ox) and integer(r.oy) and dx and dy and math.abs(dx) + math.abs(dy) == 1
            and len and len >= 0 then
            local parent = r.parent or 0
            local n = parent == 0 and h or (r.node == 5 and 2 or 1)
            local half = (r.half == 0 or r.half == 2) and r.half or 1
            rect(r, -n, -n, n, n)
            if len > 0 then
                if r.neck == true then rect(r, n + 1, 0, n + 1, 0) end
                local u = n + (r.neck == true and 2 or 1)
                if u <= n + len then rect(r, u, -half, n + len, half) end
            end
            runs[r.id] = {
                run = r, parent = parent, node = n, tip = n + len,
                tail = math.max(n + 1, n + len - 2), blind = len > 0 and r.closed ~= 'terminus',
            }
        end
    end
    for _, entry in ipairs(tab(floor.runs)) do
        local child = runs[tab(entry).id]
        local parent = child and child.parent ~= 0 and runs[child.parent]
        if parent then
            local r, c = parent.run, child.run
            local u = (c.ox - r.ox)*r.dx + (c.oy - r.oy)*r.dy
            if u + child.node >= parent.tail then parent.blind = false end
        end
    end
    for _, entry in ipairs(tab(floor.slots)) do
        local s = tab(entry)
        local run = runs[s.run]
        local axial = s.axial == true or s.side == 0
        local u, w, d = integer(s.u), integer(s.w), integer(s.d)
        if axial and run and s.dead ~= true then run.blind = false end
        if axial and type(s.rect) == 'table' then
            point(s.rect[1] or s.rect.x1, s.rect[2] or s.rect.y1)
            point(s.rect[3] or s.rect.x2, s.rect[4] or s.rect.y2)
        elseif run and u and w and w > 0 and d and d >= 0 then
            if axial then
                local v = -(w // 2)
                rect(run.run, u, v, u + d, v + w - 1)
            elseif s.side == 1 or s.side == -1 then
                rect(run.run, u, 2*s.side, u + w - 1, (2 + d)*s.side)
            end
        end
    end
    for _, link in ipairs(tab(floor.links)) do
        for _, entry in ipairs(tab(tab(link).tiles)) do point(tab(entry)[1], tab(entry)[2]) end
    end
    return runs, math.max(-200, bounds[1] - 3), math.max(-200, bounds[2] - 3),
        math.min(200, bounds[3] + 3), math.min(200, bounds[4] + 3)
end

local function setup(floor, look, opts, measured_loss)
    floor, opts = tab(floor), tab(opts)
    if type(look) ~= 'function' then look = function() return 'bad' end end
    local m = reqscript('ai-floorlinks')
    local g = m.grid(floor, look, opts)
    local runs, xmin, ymin, xmax, ymax = geometry(floor, tab(g.stairs))
    local kinds = type(opts.kinds) == 'table' and opts.kinds or {ring = true, short = true, second = true}
    local long = opts.long == true
    local ring_limit = kinds.ring and integer(opts.ring_reach, 8) or 0
    local reach_limit = (kinds.short or kinds.second) and integer(opts.reach, 12) or 0
    local most = integer(opts.most, 12)
    if xmin > xmax or ymin > ymax or most <= 0
        or (math.max(ring_limit, reach_limit) < 2 and not (long and kinds.second)) then
        return {answer = {}}
    end

    local starts, extra_starts, losses = {}, {}, {}
    for _, list in ipairs({tab(g.stairs), tab(opts.starts)}) do
        for _, entry in ipairs(list) do
            local p = tab(entry)
            if integer(p[1]) and integer(p[2]) then
                starts[#starts + 1] = {p[1], p[2]}
                if list ~= g.stairs then extra_starts[#extra_starts + 1] = starts[#starts] end
            end
        end
    end
    if kinds.second and (reach_limit >= 2 or long) then
        local loss_opts = {least = integer(opts.least, 4), starts = extra_starts, shoulders = opts.shoulders}
        local loss = tab(measured_loss or m.loss(floor, look, loss_opts))
        for _, entry in ipairs(tab(loss.weak)) do
            local piece, gone = tab(entry), {}
            if integer(piece.n) then
                for _, tile in ipairs(tab(piece.tiles)) do
                    local x, y = integer(tab(tile)[1]), integer(tab(tile)[2])
                    if x and y then
                        gone[x] = gone[x] or {}
                        gone[x][y] = true
                    end
                end
                losses[#losses + 1] = {gone = gone, reach = m.reach(g, starts, gone), n = piece.n}
            end
        end
        for _, entry in ipairs(tab(opts.extra)) do
            if integer(tab(entry).n) then losses[#losses + 1] = entry end
        end
    end
    return {
        g = g, reach = m.reach, served = m.reach(g, starts, {}), losses = losses, runs = runs,
        kinds = kinds, ring_limit = ring_limit, reach_limit = reach_limit, guard = opts.guard == true, long = long,
        ring_walk = integer(opts.ring_walk, 12), saved = integer(opts.saved, 25), first = opts.first, most = most,
        xmin = xmin, xmax = xmax, ymax = ymax, x = xmin, y = ymin, ymin = ymin, d = 1,
        k = ring_limit >= 3 and 3 or 2, fit = {}, candidates = {}, groups = {},
    }
end

local function row(k, x, y, d, r)
    local dx, dy = directions[d][1], directions[d][2]
    return x + (dx < 0 and k - 1 or 0) + r*dx, y + (dy < 0 and k - 1 or 0) + r*dy
end

local function fits(st, x, y)
    local right, bottom = x + st.k - 1, y + st.k - 1
    if x < -200 or y < -200 or right > 200 or bottom > 200 then return false end
    local key = (y + 200)*401 + x + 200
    if st.fit[key] ~= nil then return st.fit[key] end
    for iy = y - 1, bottom + 1 do
        for ix = x - 1, right + 1 do
            local tile = st.g.at(ix, iy)
            local inside = ix >= x and ix <= right and iy >= y and iy <= bottom
            if tile ~= 'rock' and (tile ~= 'hall' or inside) then
                st.fit[key] = false
                return false
            end
        end
    end
    st.fit[key] = true
    return true
end

local function face(st, x, y, d, r, served)
    local dx, dy = math.abs(directions[d][2]), math.abs(directions[d][1])
    local rx, ry = row(st.k, x, y, d, r)
    local tile = st.g.at(rx, ry)
    if served and tile ~= 'hall' then return end
    for i = 0, st.k - 1 do
        local tx, ty = rx + i*dx, ry + i*dy
        local r1 = tile == 'hall' and st.runs[st.g.run_at(tx, ty)]
        if st.g.at(tx, ty) ~= tile or (served and not cell(served, tx, ty)) then return end
        if r1 and (r1.run or r1).half == 0 then return end        -- never onto a one-wide spur of private doors (his word, #28498)
    end
    return tile
end

local function source(st)
    while true do
        if st.y > st.ymax then
            if st.k == 1 or (st.k == 2 and not (st.long and st.kinds.second and #st.losses > 0)) then return end
            st.k, st.x, st.y, st.d, st.fit = st.k - 1, st.xmin, st.ymin, 1, {}
        end
        local x, y, d = st.x, st.y, st.d
        st.d = d % 4 + 1
        if d == 4 then
            st.x = x + 1
            if st.x > st.xmax then st.x, st.y = st.xmin, y + 1 end
        end
        if fits(st, x, y) and face(st, x, y, d, -1, st.served) == 'hall' then return {x, y, d} end
    end
end

local function blind_at(run, x, y)
    if not run or not run.blind then return false end
    local r = run.run
    local u = (x - r.ox)*r.dx + (y - r.oy)*r.dy
    return u >= run.tail and u <= run.tip
end

local function rooms(g, id)
    return integer(tab(g.rooms)[id], 0)
end

local function group(groups, a, b)
    groups[a], groups[b] = groups[a] or {}, groups[b] or {}
    local pair = groups[a][b] or {kept = {}}
    groups[a][b], groups[b][a] = pair, pair
    return pair
end

local function offer(st, src, distances, p, d, q, x, y)
    local k, g = st.k, st.g
    local sx, sy, sd = src[1], src[2], src[3]
    local ax, ay = row(k, sx, sy, sd, -1)
    local bx, by = row(k, x, y, d, k)
    if not cell(st.served, bx, by) then return end        -- (a dug pocket nobody can walk to is no hall: its 'way round' of 200 steps won every time)
    local a, b = g.run_at(ax, ay) or 0, g.run_at(bx, by) or 0
    local ra, rb = st.runs[a], st.runs[b]
    local length, walk = k + p + q, cell(distances, bx, by) or 200
    local saved = walk - (length + 1)
    local kind, worth, lost

    if k == 2 and st.kinds.short and length <= st.reach_limit and saved >= st.saved and walk >= 2*(length + 1) then
        local busy = math.min(a == 0 and 2 or rooms(g, a), b == 0 and 2 or rooms(g, b))
        if busy >= 2 then kind, worth = 'short', math.min(saved, 90) + 3*math.min(busy, 20) end
    end
    if k >= 2 and st.kinds.ring and length <= st.ring_limit and walk >= st.ring_walk then
        local ar, br = blind_at(ra, ax, ay), blind_at(rb, bx, by)
        if ar or br then
            local count = math.max(ar and rooms(g, a) or 0, br and rooms(g, b) or 0)
            local value = 20 + math.min(saved, 60) + 4*math.min(10, count)
            if not worth or value >= worth then kind, worth = 'ring', value end
        end
    end
    -- A bypass beside the lost place is no second way (guess).
    if k <= 2 and st.kinds.second and walk >= st.ring_walk then
        for _, loss in ipairs(st.losses) do
            if not cell(loss.gone, ax, ay) and not cell(loss.gone, bx, by) then
                local ar, br = not not cell(loss.reach, ax, ay), not not cell(loss.reach, bx, by)
                if ar ~= br then lost = math.max(lost or loss.n, loss.n) end
            end
        end
        local allowed = st.long and lost and math.min(LONG_REACH, st.reach_limit + lost) or st.reach_limit
        if lost and length <= allowed then
            local value = 40 + 5*math.min(lost, 30) + math.max(0, math.min(saved, 30))
            if k == 1 then value = value // 2 end -- guess
            if not worth or value >= worth then kind, worth = 'second', value end
        end
    end
    if not kind then return end

    local across = g.root(a) ~= g.root(b) or tab(ra and ra.run).tag ~= tab(rb and rb.run).tag
    local bridge, straight = st.guard and across, math.max(k + p, k + q)
    if bridge and straight < 3 then return end
    local ex, ey = sx + p*directions[sd][1], sy + p*directions[sd][2]
    local tiles = {}
    local function add_rows(rx, ry, dir, first, last, offset)
        local tx, ty = math.abs(directions[dir][2]), math.abs(directions[dir][1])
        for r = first, last do
            local fx, fy = row(k, rx, ry, dir, r)
            for i = 0, k - 1 do
                local ix, iy = fx + tx*i, fy + ty*i
                if r + offset > 0 and r + offset < length - 1 then
                    for _, edge in ipairs(directions) do
                        if g.at(ix + edge[1], iy + edge[2]) == 'hall' then return false end
                    end
                end
                tiles[#tiles + 1] = {ix, iy}
            end
        end
        return true
    end
    if not add_rows(sx, sy, sd, 0, k + p - 1, 0) or not add_rows(ex, ey, d, k, k + q - 1, p) then return end

    local pair = group(st.groups, a, b)
    if k == 3 then pair.wide_ring = true end
    local c = {
        kind = kind, score = (100*worth) // (#tiles + 6), worth = worth, tiles = tiles, wide = k,
        length = length, walk = walk, saved = saved, lost = kind == 'second' and lost or nil,
        a = a, b = b, ends = {{ax, ay}, {bx, by}}, across = across, bridge = bridge,
        pair = pair, order = #st.candidates + 1,
    }
    if bridge then
        local mx, my, md = sx, sy, sd
        if q > p then mx, my, md = ex, ey, d end
        c.bridge_at, c.bridge_dir = {row(k, mx, my, md, (straight - 1) // 2)}, directions[md][3]
    end
    st.candidates[#st.candidates + 1] = c
end

local function trace(st, src, distances, x, y, d, limit, first_pushes)
    local dx, dy, k = directions[d][1], directions[d][2], st.k
    for n = 0, limit do
        local front = face(st, x, y, d, k)
        if front == 'hall' and (not first_pushes or n >= k) then
            offer(st, src, distances, first_pushes or n, d, first_pushes and n or 0, x, y)
        end
        if not first_pushes and limit - n >= k then
            trace(st, src, distances, x, y, (d + 2) % 4 + 1, limit - n, n)
            trace(st, src, distances, x, y, d % 4 + 1, limit - n, n)
        end
        if n == limit or front ~= 'rock' or not fits(st, x + dx, y + dy) then break end
        x, y = x + dx, y + dy
    end
end

local function near(a, b)
    return math.abs(a[1] - b[1]) <= 6 and math.abs(a[2] - b[2]) <= 6
end

local function finish(st)
    table.sort(st.candidates, function(a, b)
        local af, bf = a.kind == st.first, b.kind == st.first
        if af ~= bf then return af end
        if a.score ~= b.score then return a.score > b.score end
        if #a.tiles ~= #b.tiles then return #a.tiles < #b.tiles end
        local ap, bp = a.tiles[1], b.tiles[1]
        if ap[2] ~= bp[2] then return ap[2] < bp[2] end
        if ap[1] ~= bp[1] then return ap[1] < bp[1] end
        return a.order < b.order
    end)
    local wide_loss
    for _, c in ipairs(st.candidates) do
        if c.kind == 'second' and c.wide == 2 then
            wide_loss = math.max(wide_loss or c.lost, c.lost)
        end
    end
    local answer = {}
    for _, c in ipairs(st.candidates) do
        local pair = c.pair
        if not (c.kind == 'ring' and c.wide == 2 and pair.wide_ring)
            and not (c.wide == 1 and wide_loss and wide_loss >= c.lost) then
            local close = false
            for _, kept in ipairs(pair.kept) do
                local a, b = c.tiles, kept.tiles
                if near(a[1], b[1]) or near(a[1], b[#b]) or near(b[1], a[#a]) then
                    close = true
                    break
                end
            end
            if not close then
                pair.kept[#pair.kept + 1] = c
                c.pair, c.order = nil, nil
                answer[#answer + 1] = c
                if #answer == st.most then break end
            end
        end
    end
    st.candidates, st.groups, st.fit, st.losses, st.served = nil, nil, nil, nil, nil
    st.answer = answer
    return answer
end

local function work(st, n)
    st.next = st.next or source(st)
    for _ = 1, n do
        local src = st.next
        if not src then return finish(st) end
        local x, y, d = src[1], src[2], src[3]
        local long_reach = st.long and #st.losses > 0 and LONG_REACH or 0
        local limit = st.k == 3 and st.ring_limit or math.max(st.ring_limit, st.reach_limit, long_reach)
        local distances = st.reach(st.g, {{row(st.k, x, y, d, -1)}}, {})
        trace(st, src, distances, x, y, d, limit - st.k)
        st.next = source(st)
    end
    if not st.next then return finish(st) end
end

function begin(floor, look, opts, measured_loss)
    local ok, st = pcall(setup, floor, look, opts, measured_loss)
    return ok and st or {answer = {}}
end

function step(st, n)
    if type(st) ~= 'table' then return {} end
    local answer = rawget(st, 'answer')
    if type(answer) == 'table' then return answer end
    local ok, result = pcall(work, st, math.max(0, integer(n, 40)))
    if ok then return result end
    answer = {}
    rawset(st, 'answer', answer)
    return answer
end
