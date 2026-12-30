--@ module = true
-- Finds a soil field and a one-tile-wide hall from the stair.
VERSION_MARK = '0.110.0'

SIZES = {{10,6},{15,3},{3,15},{10,3},{5,6},{6,5},{3,10},{5,3},{3,5},{3,3}}
MAX_HALL = 34
MORE_HALL = 8

local DIRECTIONS = {{0,-1},{1,0},{0,1},{-1,0}}

local function memoise(predicate)
    local rows = {}
    return function(x, y)
        local row = rows[y]
        if not row then
            row = {}
            rows[y] = row
        end
        if row[x] == nil then
            row[x] = not not predicate(x, y)
        end
        return row[x]
    end
end

local function choose(best, near, want, reason)
    local choice, choice_rank, choice_area
    for index = 1, #SIZES do
        local candidate = best[index]
        if candidate and candidate.tip.len <= near + MORE_HALL then
            local enough = want ~= nil and candidate.tiles >= want
            local rank = enough and 0 or 1
            local area = enough and candidate.tiles or -candidate.tiles
            if not choice or rank < choice_rank or
                    (rank == choice_rank and
                        (area < choice_area or
                            (area == choice_area and candidate.tip.len < choice.tip.len))) then
                choice, choice_rank, choice_area = candidate, rank, area
            end
        end
    end
    if not choice then
        return nil, reason
    end

    local hall = {}
    local step = choice.tip
    while step.parent do
        hall[step.len] = {x = step.x, y = step.y}
        step = step.parent
    end
    return {
        hall = hall,
        x = choice.x,
        y = choice.y,
        w = choice.w,
        h = choice.h,
        tiles = choice.tiles,
        len = choice.tip.len,
    }
end

function search(o)
    if type(o) ~= 'table' or type(o.sx) ~= 'number' or type(o.sy) ~= 'number' or
            type(o.dig) ~= 'function' or type(o.rim) ~= 'function' or
            type(o.soil) ~= 'function' or
            (o.late ~= nil and type(o.late) ~= 'function') or
            (o.want ~= nil and type(o.want) ~= 'number') or
            (o.max_hall ~= nil and type(o.max_hall) ~= 'number') then
        return nil, 'bad ask'
    end
    local sx, sy = math.tointeger(o.sx), math.tointeger(o.sy)
    if not sx or not sy then
        return nil, 'bad ask'
    end

    local max_hall = o.max_hall or MAX_HALL
    local dig, rim, soil = memoise(o.dig), memoise(o.rim), memoise(o.soil)
    local stair = {x = sx, y = sy, len = 0}
    local seen = {[sy] = {[sx] = true}}
    local queue, best = {}, {}
    local near

    local function reach(parent, direction)
        local delta = DIRECTIONS[direction]
        local x, y = parent.x + delta[1], parent.y + delta[2]
        local row = seen[y]
        if not row then
            row = {}
            seen[y] = row
        end
        if row[x] then
            return
        end
        row[x] = true

        if not dig(x, y) then
            return
        end
        for ny = y - 1, y + 1 do
            for nx = x - 1, x + 1 do
                if (nx ~= x or ny ~= y) and
                        (math.abs(nx - sx) > 1 or math.abs(ny - sy) > 1) and
                        not rim(nx, ny) then
                    return
                end
            end
        end

        queue[#queue + 1] = {
            x = x, y = y, len = parent.len + 1, parent = parent, direction = direction,
        }
    end

    local function wall_at(tip, x, y)
        return (x == tip.x and y == tip.y) or rim(x, y)
    end

    local function fits(tip, x, y, w, h)
        local right, bottom = x + w - 1, y + h - 1
        local left_wall, top_wall = x - 1, y - 1
        local right_wall, bottom_wall = right + 1, bottom + 1

        if sx >= left_wall and sx <= right_wall and sy >= top_wall and sy <= bottom_wall then
            return false
        end

        -- The tip is on the ring. Every earlier hall tile must be outside it.
        local step = tip.parent
        while step.parent do
            if step.x >= left_wall and step.x <= right_wall and
                    step.y >= top_wall and step.y <= bottom_wall then
                return false
            end
            step = step.parent
        end

        for ny = y, bottom do
            for nx = x, right do
                if not dig(nx, ny) or not soil(nx, ny) then
                    return false
                end
            end
        end
        for nx = left_wall, right_wall do
            if not wall_at(tip, nx, top_wall) or not wall_at(tip, nx, bottom_wall) then
                return false
            end
        end
        for ny = y, bottom do
            if not wall_at(tip, left_wall, ny) or not wall_at(tip, right_wall, ny) then
                return false
            end
        end
        return true
    end

    local function find_fields(tip)
        for _, delta in ipairs(DIRECTIONS) do
            local dx, dy = delta[1], delta[2]
            local bx, by = tip.x + dx, tip.y + dy
            if (bx ~= sx or by ~= sy) and dig(bx, by) and soil(bx, by) then
                for index, size in ipairs(SIZES) do
                    if not best[index] then
                        local w, h = size[1], size[2]
                        local span = dx == 0 and w or h
                        local middle, last = span // 2, span - 1
                        local offsets = {middle}
                        if middle ~= 0 then
                            offsets[#offsets + 1] = 0
                        end
                        if last ~= middle and last ~= 0 then
                            offsets[#offsets + 1] = last
                        end

                        for _, offset in ipairs(offsets) do
                            local x, y = bx, by
                            if dx == 0 then
                                x = x - offset
                                if dy < 0 then
                                    y = y - h + 1
                                end
                            else
                                y = y - offset
                                if dx < 0 then
                                    x = x - w + 1
                                end
                            end
                            if fits(tip, x, y, w, h) then
                                best[index] = {tip = tip, x = x, y = y, w = w, h = h, tiles = w * h}
                                near = near or tip.len
                                break
                            end
                        end
                    end
                end
            end
        end
    end

    if max_hall >= 1 then
        for direction = 1, #DIRECTIONS do
            reach(stair, direction)
        end
    end

    local head = 1
    while head <= #queue do
        local tip = queue[head]
        head = head + 1
        if o.late and o.late() then
            return choose(best, near, o.want, 'time')
        end
        find_fields(tip)

        local next_len = tip.len + 1
        if next_len <= max_hall and (not near or next_len <= near + MORE_HALL) then
            reach(tip, tip.direction)
            for direction = 1, #DIRECTIONS do
                if direction ~= tip.direction then
                    reach(tip, direction)
                end
            end
        end
    end

    return choose(best, near, o.want, 'no soil in reach')
end

function plots(w, h)
    local pw, ph = w, h
    if w % 5 == 0 and h % 3 == 0 then
        pw, ph = 5, 3
    elseif w % 3 == 0 and h % 5 == 0 then
        pw, ph = 3, 5
    elseif w > 10 or h > 10 then
        return nil
    end

    local pieces = {}
    for y = 0, h - 1, ph do
        for x = 0, w - 1, pw do
            pieces[#pieces + 1] = {x = x, y = y, w = pw, h = ph}
        end
    end
    return pieces
end
