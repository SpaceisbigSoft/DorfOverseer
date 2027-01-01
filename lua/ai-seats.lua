-- Audit dining hall seats and repair planned halls.
--@ module = true
VERSION_MARK = '0.110.0'

local LIMIT = 20000
local MIN, MAX = math.mininteger, math.maxinteger
local FURNITURE = {t = 'Table', c = 'Chair', s = 'Statue'}

local function integer(n)
    if type(n) == 'number' then return math.tointeger(n) end
end

local function coordinates(p)
    if type(p) ~= 'table' then return end
    return integer(rawget(p, 'x') or rawget(p, 1)), integer(rawget(p, 'y') or rawget(p, 2))
end

local function get(grid, x, y)
    local column = grid[x]
    if column then return column[y] end
end

local function put(grid, p, value)
    local x, y = p[1], p[2]
    local column = grid[x]
    if not column then
        column = {}
        grid[x] = column
    end
    column[y] = value
end

local function ordered(a, b)
    if a[2] ~= b[2] then return a[2] < b[2] end
    return a[1] < b[1]
end

local function points(list)
    local result, seen = {}, {}
    if type(list) == 'table' then
        for i, item in next, list do
            if integer(i) and i >= 1 then
                local x, y = coordinates(item)
                if x and y and not get(seen, x, y) then
                    local p = {x, y}
                    put(seen, p, true)
                    result[#result + 1] = p
                end
            end
        end
    end
    table.sort(result, ordered)
    return result
end

local function sides(p)
    local x, y = p[1], p[2]
    local result = {}
    if y > MIN then result[#result + 1] = {x, y - 1} end
    if x > MIN then result[#result + 1] = {x - 1, y} end
    if x < MAX then result[#result + 1] = {x + 1, y} end
    if y < MAX then result[#result + 1] = {x, y + 1} end
    return result
end

local function touches_reach(p, reach)
    for _, side in ipairs(sides(p)) do
        if get(reach, side[1], side[2]) then return true end
    end
    return false
end

local function flood(seeds, free, seen)
    local reach, queue = {}, {}
    local function visit(p)
        local x, y = p[1], p[2]
        if #queue < LIMIT and not get(reach, x, y)
            and not (seen and get(seen, x, y)) and free(x, y) then
            put(reach, p, true)
            if seen then put(seen, p, true) end
            queue[#queue + 1] = p
        end
    end

    for _, p in ipairs(seeds) do
        visit(p)
        if #queue == LIMIT then break end
    end
    local head = 1
    while head <= #queue and #queue < LIMIT do
        for _, p in ipairs(sides(queue[head])) do visit(p) end
        head = head + 1
    end
    return reach, #queue
end

local function find_reach(tables, chairs, free, starts)
    local reach, size = flood(points(starts), free)
    if size > 0 then return reach end

    local contacts, seen = {}, {}
    for _, group in ipairs({tables, chairs}) do
        for _, p in ipairs(group) do
            for _, side in ipairs(sides(p)) do contacts[#contacts + 1] = side end
        end
    end
    for _, p in ipairs(points(contacts)) do
        if not get(seen, p[1], p[2]) and free(p[1], p[2]) then
            local component, count = flood({p}, free, seen)
            if count > size then reach, size = component, count end
            if size == LIMIT then break end
        end
    end
    return reach
end

local function match(edges)
    local owner, assigned = {}, {}
    for root = 1, #edges do
        local seen, stack = {}, {{id = root, next_edge = 1}}
        while #stack > 0 do
            local frame = stack[#stack]
            local chair = edges[frame.id][frame.next_edge]
            if not chair then
                stack[#stack] = nil
            else
                frame.next_edge = frame.next_edge + 1
                if not seen[chair] then
                    seen[chair] = true
                    local previous_owner = owner[chair]
                    if previous_owner then
                        stack[#stack + 1] = {id = previous_owner, next_edge = 1}
                    else
                        -- Flip the path from the free chair back to the root.
                        for i = #stack, 1, -1 do
                            local id = stack[i].id
                            local previous_chair = assigned[id]
                            owner[chair], assigned[id] = id, chair
                            chair = previous_chair
                        end
                        break
                    end
                end
            end
        end
    end
    return assigned, owner
end

function audit(tables, chairs, free, starts)
    tables, chairs = points(tables), points(chairs)
    local occupied = {}
    for _, group in ipairs({tables, chairs}) do
        for _, p in ipairs(group) do put(occupied, p, true) end
    end
    local function passable(x, y)
        if get(occupied, x, y) then return false end
        local ok, value = pcall(free, x, y)
        return ok and value == true
    end

    local reach = find_reach(tables, chairs, passable, starts)
    local report = {
        seats = 0, tables = #tables, chairs = #chairs,
        pairs = {}, lone = {}, shut = {}, spare = {}, reach = reach,
    }
    local open, edges = {}, {}
    for i, p in ipairs(chairs) do
        if touches_reach(p, reach) then
            put(open, p, i)
        else
            report.shut[#report.shut + 1] = p
        end
    end
    for i, p in ipairs(tables) do
        local adjacent = {}
        for _, side in ipairs(sides(p)) do
            local chair = get(open, side[1], side[2])
            if chair then adjacent[#adjacent + 1] = chair end
        end
        edges[i] = adjacent
    end

    local assigned, owner = match(edges)
    for i, p in ipairs(tables) do
        if assigned[i] then
            report.pairs[#report.pairs + 1] = {table = p, chair = chairs[assigned[i]]}
        else
            report.lone[#report.lone + 1] = p
        end
    end
    for i, p in ipairs(chairs) do
        if not owner[i] and get(open, p[1], p[2]) then
            report.spare[#report.spare + 1] = p
        end
    end
    report.seats = #report.pairs
    return report
end

local function keeps_reach(before, after, except)
    for x, column in pairs(before.reach) do
        for y in pairs(column) do
            if not (except and x == except[1] and y == except[2]) and not get(after.reach, x, y) then
                return false
            end
        end
    end
    return true
end

local function pair_indexes(report)
    local tables, chairs = {}, {}
    for _, pair in ipairs(report.pairs) do
        put(tables, pair.table, pair.chair)
        put(chairs, pair.chair, pair.table)
    end
    return tables, chairs
end

local function keeps_pairs(before, paired)
    for _, pair in ipairs(before.pairs) do
        local chair = get(paired, pair.table[1], pair.table[2])
        if not chair or chair[1] ~= pair.chair[1] or chair[2] ~= pair.chair[2] then
            return false
        end
    end
    return true
end

function mend(tables, chairs, free, starts, max, chair_floor)
    local limit = max == nil and 4 or (integer(max) or 0)
    local added = {}
    tables, chairs = points(tables), points(chairs)
    local before = audit(tables, chairs, free, starts)
    local paired = pair_indexes(before)

    for _, p in ipairs(before.lone) do
        if #added >= limit then break end
        if not get(paired, p[1], p[2]) then
            for _, side in ipairs(sides(p)) do
                if get(before.reach, side[1], side[2]) and (not chair_floor or chair_floor(side[1], side[2])) then
                    chairs[#chairs + 1] = side
                    local after = audit(tables, chairs, free, starts)
                    local after_pairs = pair_indexes(after)
                    if touches_reach(side, after.reach) and keeps_reach(before, after, side)
                        and keeps_pairs(before, after_pairs) then
                        added[#added + 1] = side
                        before, paired = after, after_pairs
                        break
                    end
                    chairs[#chairs] = nil
                end
            end
        end
    end
    return added, before.lone
end

local function plain(value)
    return type(value) == 'table' and getmetatable(value) == nil
end

local function read_cells(list)
    if not plain(list) then return end
    local count = 0
    for key in pairs(list) do
        if not integer(key) or key < 1 then return end
        count = count + 1
    end
    local result = {}
    for i = 1, count do
        local item = list[i]
        local x, y = coordinates(item)
        if not x or not y then return end
        local text = rawget(item, 'text') or rawget(item, 3)
        if type(text) ~= 'string' then return end
        result[i] = {x, y, text = text, source = item}
    end
    return result
end

local function bad(report)
    return #report.lone + #report.shut + #report.spare
end

local function improves(before, after, except)
    return bad(after) < bad(before) and keeps_reach(before, after, except)
end

local function bounds(groups)
    local left, right, top, bottom = MAX, MIN, MAX, MIN
    for _, group in ipairs({groups.t, groups.c}) do
        for _, p in ipairs(group) do
            left, right = math.min(left, p[1]), math.max(right, p[1])
            top, bottom = math.min(top, p[2]), math.max(bottom, p[2])
        end
    end
    return left > MIN and left - 1 or MIN, right < MAX and right + 1 or MAX,
        top > MIN and top - 1 or MIN, bottom < MAX and bottom + 1 or MAX
end

function fit(L)
    if type(L) ~= 'table' then return 0, nil end
    local tiles, build = rawget(L, 'tiles'), rawget(L, 'build')
    local dig, stock = rawget(L, 'dig'), rawget(L, 'furniture')
    local entries = read_cells(build)
    if not entries or not read_cells(dig) or not plain(tiles) or not plain(stock) then return 0, nil end
    for x, column in pairs(tiles) do
        if not integer(x) or not plain(column) then return 0, nil end
        for y, value in pairs(column) do
            if not integer(y) or type(value) ~= 'boolean' then return 0, nil end
        end
    end
    for _, name in pairs(FURNITURE) do
        if stock[name] ~= nil and (not integer(stock[name]) or stock[name] < 0) then return 0, nil end   -- (none planned: no key)
    end
    local cells = {}
    for _, cell in ipairs(entries) do
        if get(cells, cell[1], cell[2]) then return 0, nil end
        put(cells, cell, cell)
    end

    local extra
    local dance = rawget(L, 'dance_floor')
    if type(dance) ~= 'table' or not (integer(dance.x1) and integer(dance.x2) and integer(dance.y1) and integer(dance.y2)) then
        dance = nil
    end

    local function chair_floor(x, y)
        return not dance or x < dance.x1 or x > dance.x2 or y < dance.y1 or y > dance.y2
    end
    local function dug(x, y)
        return get(tiles, x, y) == true or (extra and x == extra[1] and y == extra[2])
    end

    local function free(x, y)
        if not (dug(x, y) or (x == 0 and y == 0)) then return false end
        local cell = get(cells, x, y)
        return not cell or (not FURNITURE[cell.text] and cell.text:find('d', 1, true) ~= nil)
    end

    local function starts()
        local result = {{0, 0}}
        for y = -1, 1 do
            for x = -1, 1 do
                if (x ~= 0 or y ~= 0) and dug(x, y) then result[#result + 1] = {x, y} end
            end
        end
        return result
    end

    local function furnishings()
        local groups = {t = {}, c = {}, s = {}}
        for _, column in pairs(cells) do
            for _, cell in pairs(column) do
                local group = groups[cell.text]
                if group then group[#group + 1] = cell end
            end
        end
        return groups
    end

    local function inspect()
        local groups = furnishings()
        return audit(groups.t, groups.c, free, starts())
    end

    local function commit_removal(cell)
        for i, item in ipairs(build) do
            if rawequal(item, cell.source) then
                table.remove(build, i)
                break
            end
        end
        local name = FURNITURE[cell.text]
        stock[name] = (stock[name] or 1) - 1
    end

    local function try_remove(before, cell, with_partner)
        put(cells, cell, nil)
        local after = inspect()
        local needs_partner = false
        if with_partner then
            local paired_tables, paired_chairs = pair_indexes(after)
            local opposite = cell.text == 't' and 'c' or 't'
            local paired = opposite == 't' and paired_tables or paired_chairs
            for _, side in ipairs(sides(cell)) do
                local partner = get(cells, side[1], side[2])
                if partner and partner.text == opposite and not get(paired, side[1], side[2]) then
                    needs_partner = true
                    put(cells, partner, nil)
                    local trial = inspect()
                    if improves(before, trial) then
                        commit_removal(cell)
                        commit_removal(partner)
                        return trial
                    end
                    put(cells, partner, partner)
                end
            end
        end
        if not needs_partner and improves(before, after) then
            commit_removal(cell)
            return after
        end
        put(cells, cell, cell)
    end

    local function try_statue(before)
        local shut = {}
        for _, p in ipairs(before.shut) do put(shut, p, true) end
        local statues = furnishings().s
        table.sort(statues, ordered)
        for _, cell in ipairs(statues) do
            for _, side in ipairs(sides(cell)) do
                local x, y = side[1], side[2]
                if get(shut, x, y) or (free(x, y) and not get(before.reach, x, y)) then
                    local after = try_remove(before, cell, false)
                    if after then return after end
                    break
                end
            end
        end
    end

    local function try_rock(before)
        if #before.shut == 0 then return end
        local left, right, top, bottom = bounds(furnishings())
        local targets, candidates = {}, {}
        for _, p in ipairs(before.shut) do
            targets[#targets + 1] = p
            for _, side in ipairs(sides(p)) do
                local x, y = side[1], side[2]
                if free(x, y) and not get(before.reach, x, y) then targets[#targets + 1] = side end
            end
        end
        for _, target in ipairs(targets) do
            for _, p in ipairs(sides(target)) do
                local x, y = p[1], p[2]
                if x >= left and x <= right and y >= top and y <= bottom
                    and (x ~= 0 or y ~= 0) and not dug(x, y) and touches_reach(p, before.reach) then
                    candidates[#candidates + 1] = p
                end
            end
        end
        for _, p in ipairs(points(candidates)) do
            extra = p
            local after = inspect()
            extra = nil
            if improves(before, after) then
                put(tiles, p, true)
                table.insert(dig, {x = p[1], y = p[2], text = 'd'})
                return after
            end
        end
    end

    local function try_chair(before)
        if #before.lone == 0 then return end
        local groups = furnishings()
        local suggestions = mend(groups.t, groups.c, free, starts(), 1, chair_floor)
        local p = suggestions[1]
        if not p then return end

        local previous = get(cells, p[1], p[2])
        if previous then return end      -- (a door)
        local item = {x = p[1], y = p[2], text = 'c'}
        put(cells, p, {p[1], p[2], text = 'c', source = item})
        local after = inspect()
        if improves(before, after, p) then
            if previous then
                for i, cell in ipairs(build) do
                    if rawequal(cell, previous.source) then
                        build[i] = item
                        break
                    end
                end
            else
                build[#build + 1] = item
            end
            stock.Chair = (stock.Chair or 0) + 1
            return after
        end
        put(cells, p, previous)
    end

    local function try_drop(before)
        for _, group in ipairs({before.lone, before.shut, before.spare}) do
            for _, p in ipairs(group) do
                local after = try_remove(before, get(cells, p[1], p[2]), true)
                if after then return after end
            end
        end
    end

    local changes, report = 0, inspect()
    for _ = 1, 40 do
        if bad(report) == 0 then break end
        local after = try_statue(report) or try_rock(report) or try_chair(report) or try_drop(report)
        if not after then break end
        changes, report = changes + 1, after
    end
    return changes, {seats = report.seats}
end
