--@ module = true
-- Site records for stair shafts and reserved stairwells.

local KEY = 'ai-overseer/shafts'
local STATES = {marked = true, open = true, kept = true, given = true}
local ROLES = {main = true, second = true, other = true}
local SOURCES = {founding = true, extension = true, stairwell = true, found = true}
local FULL_STEPS = {{0, 0}, {-1, -1}, {0, -1}, {1, -1}, {-1, 0}, {1, 0}, {-1, 1}, {0, 1}, {1, 1}}

local function field(t, key)
    if type(t) == 'table' then return rawget(t, key) end
    return nil
end

local function integer(value)
    return math.tointeger(tonumber(value))
end

local function array_values(t)
    local keys, values = {}, {}
    if type(t) ~= 'table' then return values end
    for key in next, t do
        if math.type(key) == 'integer' and key >= 1 then keys[#keys + 1] = key end
    end
    table.sort(keys)
    for i, key in ipairs(keys) do values[i] = rawget(t, key) end
    return values
end

function steps_of(s)
    local steps, present = {{0, 0}}, {}
    local source = field(s, 'steps')
    if type(source) ~= 'table' then return steps end
    for key, step in next, source do
        if math.type(key) == 'integer' and key >= 1 then
            local dx, dy = integer(field(step, 1)), integer(field(step, 2))
            if dx and dy and dx >= -1 and dx <= 1 and dy >= -1 and dy <= 1 then
                present[dy * 3 + dx] = true
            end
        end
    end
    for dy = -1, 1 do
        for dx = -1, 1 do
            local key = dy * 3 + dx
            if key ~= 0 and present[key] then steps[#steps + 1] = {dx, dy} end
        end
    end
    return steps
end

local function clean_shaft(s)
    local x, y = integer(field(s, 'x')), integer(field(s, 'y'))
    local top, bottom = integer(field(s, 'z_top')), integer(field(s, 'z_bottom'))
    if not (x and y and top and bottom) then return nil end
    if top < bottom then top, bottom = bottom, top end

    local state, role, from = field(s, 'state'), field(s, 'role'), field(s, 'from')
    local why, wide_why = field(s, 'why'), field(s, 'wide_why')
    -- (package 2b) `plan`: the steps a new fort's stair is to have, from `wide_top` down; dug later, in rock kept for them
    local plan, wide_top = steps_of({steps = field(s, 'plan')}), integer(field(s, 'wide_top'))
    if #plan < 2 or not wide_top then plan, wide_top = nil, nil end
    return {
        id = integer(field(s, 'id')),
        x = x, y = y, z_top = top, z_bottom = bottom,
        steps = steps_of(s),
        state = STATES[state] and state or 'open',
        role = ROLES[role] and role or 'other',
        from = SOURCES[from] and from or 'found',
        made = integer(field(s, 'made')),
        of = integer(field(s, 'of')),
        why = type(why) == 'string' and why or nil,
        plan = plan, wide_top = wide_top, wide_why = type(wide_why) == 'string' and wide_why or nil,
    }
end

local function same_record(value, expected)
    if type(expected) ~= 'table' then
        return value == expected and math.type(value) == math.type(expected)
    end
    if type(value) ~= 'table' or getmetatable(value) ~= nil then return false end
    for key, item in next, expected do
        if not same_record(rawget(value, key), item) then return false end
    end
    for key in next, value do
        if expected[key] == nil then return false end
    end
    return true
end

function clean(rec)
    local version = tonumber(field(rec, 'v'))
    if version and version > 1 then return rec, 'newer' end

    local list, used, largest = {}, {}, 0
    for _, item in ipairs(array_values(field(rec, 'list'))) do
        local s = clean_shaft(item)
        if s then
            local id = s.id
            if id and id < math.maxinteger and not used[id] then
                used[id] = true
                largest = math.max(largest, id)
            else
                s.id = nil
            end
            list[#list + 1] = s
        end
    end

    local next_id = math.max(largest + 1, integer(field(rec, 'next')) or 1)
    local free = 1
    for _, s in ipairs(list) do
        if s.id == nil then
            if next_id < math.maxinteger then
                s.id = next_id
                next_id = next_id + 1
            else
                while used[free] do free = free + 1 end
                s.id = free
            end
            used[s.id] = true
        end
    end

    local out = {v = 1, next = next_id, list = list}
    if same_record(rec, out) then return rec, false end
    return out, true
end

function load()
    local U = reqscript('ai-util')
    return clean(U.site_get(KEY, {}))
end

function save(rec)
    local out, changed = clean(rec)
    if changed == 'newer' then return false end
    local U = reqscript('ai-util')
    PEEK = nil
    return U.site_put(KEY, out)
end

-- The record only to be read, one reading a game moment: the site checks ask for it at every place they look at.
PEEK = nil
function peek()
    local ok, now = pcall(function() return df.global.cur_year * 403200 + df.global.cur_year_tick end)
    if not ok then return (load()) end
    if not PEEK or PEEK.at ~= now then PEEK = {at = now, rec = (load())} end
    return PEEK.rec
end

local function current_record(rec)
    local out, changed = clean(rec)
    if changed ~= 'newer' then return out end
end

local function writable_record(rec)
    if type(rec) == 'table' then return current_record(rec) end
end

local function commit(rec, out)
    if rawequal(rec, out) then return end
    for key in next, rec do rawset(rec, key, nil) end
    for key, value in next, out do rawset(rec, key, value) end
end

local function active(s)
    return s.state == 'marked' or s.state == 'open'
end

function is_wide(s)
    return #steps_of(s) > 1
end

function half(s)
    return is_wide(s) and 1 or 0
end

function box(s, pad)
    local x, y = integer(field(s, 'x')), integer(field(s, 'y'))
    if not (x and y) then return nil end
    pad = integer(pad) or 0
    local x1, y1, x2, y2 = x, y, x, y
    for _, step in ipairs(steps_of(s)) do
        local sx, sy = x + step[1], y + step[2]
        x1, y1 = math.min(x1, sx), math.min(y1, sy)
        x2, y2 = math.max(x2, sx), math.max(y2, sy)
    end
    return {x1 = x1 - pad, y1 = y1 - pad, x2 = x2 + pad, y2 = y2 + pad}
end

local function has_tile(s, x, y)
    for _, step in ipairs(s.steps) do
        if s.x + step[1] == x and s.y + step[2] == y then return true end
    end
    return false
end

function at(rec, x, y, z)
    x, y = integer(x), integer(y)
    local level = integer(z)
    if not (x and y) or (z ~= nil and level == nil) then return nil end
    local out = current_record(rec)
    if not out then return nil end
    for _, s in ipairs(out.list) do
        if active(s) and (level == nil or (s.z_bottom <= level and level <= s.z_top)) and has_tile(s, x, y) then
            return s
        end
    end
    return nil
end

local function append(rec, s)
    if rec.next == math.maxinteger then return nil end
    s.id = rec.next
    rec.next = rec.next + 1
    rec.list[#rec.list + 1] = s
    return s
end

function put(rec, s)
    local incoming = clean_shaft(s)
    if not incoming then return nil end
    local out = writable_record(rec)
    if not out then return nil end

    -- (every shaft that shares a tile becomes the first of them: none stays behind as a double)
    local target, steps
    local i = 1
    while i <= #out.list do
        local existing, shared = out.list[i], false
        if active(existing) then
            for _, step in ipairs(incoming.steps) do
                if has_tile(existing, incoming.x + step[1], incoming.y + step[2]) then shared = true break end
            end
        end
        local from = target and existing or incoming
        if shared then
            if not target then
                target, steps = existing, {}
                for _, step in ipairs(existing.steps) do steps[#steps + 1] = step end
            else
                table.remove(out.list, i)
                i = i - 1
            end
            for _, step in ipairs(from.steps) do steps[#steps + 1] = {from.x + step[1] - target.x, from.y + step[2] - target.y} end
            target.z_top = math.max(target.z_top, from.z_top)
            target.z_bottom = math.min(target.z_bottom, from.z_bottom)
            if from == incoming and field(s, 'state') == 'open' or from ~= incoming and from.state == 'open' then target.state = 'open' end
            if from.role == 'main' then target.role = 'main' end
            if not target.plan and from.plan and from.x == target.x and from.y == target.y then
                target.plan, target.wide_top = from.plan, from.wide_top
            end
        end
        i = i + 1
    end
    if target then
        target.steps = steps_of({steps = steps})
        commit(rec, out)
        return target
    end

    local shaft = append(out, incoming)
    if shaft then commit(rec, out) end
    return shaft
end

function drop(rec, id)
    id = integer(id)
    local out = id and writable_record(rec)
    if not out then return false end
    for i, s in ipairs(out.list) do
        if s.id == id then
            table.remove(out.list, i)
            commit(rec, out)
            return true
        end
    end
    return false
end

local function cell(grid, x, y)
    local row = grid[x]
    return row and row[y]
end

local function group_column(members, recorded)
    local best = members[1]
    if #members == 1 then return best.column, {} end

    local anchor, rank
    local x1, y1, x2, y2 = best.x, best.y, best.x, best.y
    for _, node in ipairs(members) do
        x1, y1 = math.min(x1, node.x), math.min(y1, node.y)
        x2, y2 = math.max(x2, node.x), math.max(y2, node.y)
        local r = cell(recorded, node.x, node.y)
        if r and (not rank or r < rank or (r == rank and node.index < anchor.index)) then
            anchor, rank = node, r
        end
    end

    local width, height = x2 - x1, y2 - y1
    if not anchor and width <= 2 and height <= 2 then
        -- only a column that goes as deep as any: beside a deeper one the way down would be shut
        local distance, low = math.huge, math.huge
        for _, node in ipairs(members) do low = math.min(low, node.bottom) end
        for _, node in ipairs(members) do if node.bottom == low then
            local dx, dy = 2 * (node.x - x1) - width, 2 * (node.y - y1) - height
            local d = dx * dx + dy * dy
            if d < distance or (d == distance and (node.len > anchor.len or
                (node.len == anchor.len and (node.k < anchor.k or (node.k == anchor.k and node.index < anchor.index))))) then
                anchor, distance = node, d
            end
        end end
    end
    anchor = anchor or best

    local steps, rest, out, count = {}, {}, {}, 0
    for _, node in ipairs(members) do
        local dx, dy = node.x - anchor.x, node.y - anchor.y
        if math.max(math.abs(dx), math.abs(dy)) <= 1 then steps[#steps + 1] = {dx, dy}; count = math.max(count, node.count) else rest[#rest + 1] = node end
    end
    for key, value in next, anchor.column do out[key] = value end
    out.steps = steps_of({steps = steps})
    out.count = count
    return out, rest
end

function group(columns, rec)
    local grid, nodes = {}, {}
    for i, column in ipairs(array_values(columns)) do
        local x, y = integer(field(column, 'x')), integer(field(column, 'y'))
        local top, bottom = integer(field(column, 'z_top')), integer(field(column, 'z_bottom'))
        if x and y and top and bottom then
            local node = {
                column = column, index = i, x = x, y = y,
                top = math.max(top, bottom), bottom = math.min(top, bottom),
                count = integer(field(column, 'count')) or 0,
                len = integer(field(column, 'len')) or 0,
                k = integer(field(column, 'k')) or math.huge,
            }
            grid[x] = grid[x] or {}
            local bucket = grid[x][y] or {}
            grid[x][y] = bucket
            bucket[#bucket + 1] = node
            nodes[#nodes + 1] = node
        end
    end

    local recorded, whose = {}, {}          -- whose: the shaft a tile was dug or planned for (its steps are one stair, however short yet)
    local out = current_record(rec)
    for i, s in ipairs(out and out.list or {}) do
        if active(s) then
            for _, list in ipairs({s.steps, s.plan or {}}) do
                for _, step in ipairs(list) do whose[(s.x + step[1]) .. ',' .. (s.y + step[2])] = i end
            end
            recorded[s.x] = recorded[s.x] or {}
            recorded[s.x][s.y] = recorded[s.x][s.y] or i
        end
    end

    local result, seen = {}, {}
    for _, first in ipairs(nodes) do
        if not seen[first] then
            local members, i = {first}, 1
            seen[first] = true
            while i <= #members do
                local node = members[i]
                i = i + 1
                for dy = -1, 1 do
                    for dx = -1, 1 do
                        if dx ~= 0 or dy ~= 0 then
                            local bucket = cell(grid, node.x + dx, node.y + dy)
                            for _, neighbour in ipairs(bucket or {}) do
                                local top = math.min(node.top, neighbour.top)
                                local bottom = math.max(node.bottom, neighbour.bottom)
                                local mine = whose[node.x .. ',' .. node.y]
                                if not seen[neighbour] and top > bottom
                                        and (mine and mine == whose[neighbour.x .. ',' .. neighbour.y]
                                            or 2 * (top - bottom + 1) >= math.max(node.top - node.bottom, neighbour.top - neighbour.bottom) + 1) then
                                    seen[neighbour] = true
                                    members[#members + 1] = neighbour
                                end
                            end
                        end
                    end
                end
            end
            while #members > 0 do                -- (what lies farther than a step off is a stair of its own)
                local one
                one, members = group_column(members, recorded)
                result[#result + 1] = one
            end
        end
    end
    return result
end

function kept_boxes(rec, why)
    local boxes, out = {}, current_record(rec)
    why = type(why) == 'string' and why or 'kept for a second staircase'
    for _, s in ipairs(out and out.list or {}) do
        if s.state == 'kept' then
            local b = box(s, 1)
            for z = s.z_top, s.z_bottom, -1 do
                boxes[#boxes + 1] = {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = z, why = why, shaft_kept = s.id}
                if z == s.z_bottom then break end
            end
        end
    end
    return boxes
end

-- (package 2b) Rock no other work may take: a planned step of the main stair (stair_x, stair_y: a level hung on that stair
-- may), and round a second staircase that is being dug or stands. By tile (by_tile): a level's box may reach over it.
function work_boxes(rec)
    local boxes, out = {}, current_record(rec)
    for _, s in ipairs(out and out.list or {}) do
        local b, top, main, why
        if active(s) and s.plan then
            -- (the steps alone: with their rim no corridor could leave the stair, and a hospital hangs off one)
            b, top, main = box({x = s.x, y = s.y, steps = s.plan}, 0), math.min(s.wide_top, s.z_top), true
            why = 'kept for the side steps of the main staircase'
        elseif active(s) and s.role == 'second' and #s.steps > 1 then
            b, top, why = box(s, 1), s.z_top, 'the second staircase is there'
        end
        for z = top or 0, b and s.z_bottom or 1, -1 do
            boxes[#boxes + 1] = {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = z, why = why, by_tile = true, plan_of = main and #s.steps <= 1 and s.id or nil,
                                 stair_x = main and s.x or nil, stair_y = main and s.y or nil}
        end
    end
    return boxes
end

SPOTS = {
    {dir = 'north', dx = 0, dy = -1, sx = -1, sy = 0},
    {dir = 'north', dx = 0, dy = -1, sx = 1, sy = 0},
    {dir = 'east', dx = 1, dy = 0, sx = 0, sy = -1},
    {dir = 'east', dx = 1, dy = 0, sx = 0, sy = 1},
    {dir = 'south', dx = 0, dy = 1, sx = 1, sy = 0},
    {dir = 'south', dx = 0, dy = 1, sx = -1, sy = 0},
    {dir = 'west', dx = -1, dy = 0, sx = 0, sy = 1},
    {dir = 'west', dx = -1, dy = 0, sx = 0, sy = -1},
}

local function says_yes(fn, ...)
    local ok, answer = pcall(fn, ...)
    return ok and answer == true
end

local function rock_run(sound, x, y, hi, lo)
    local top, bottom
    local len, skipped, z = 0, 0, hi
    while true do
        if says_yes(sound, x - 2, y - 2, x + 2, y + 2, z) then
            top, bottom, len = top or z, z, len + 1
        elseif top then
            break
        else
            skipped = skipped + 1
            if skipped > 3 then break end
        end
        if z == lo then break end
        z = z - 1
    end
    return top, bottom, len
end

function find_reserve(main, seed, sound, opts)
    local mx, my = integer(field(main, 'x')), integer(field(main, 'y'))
    local hi, lo = integer(field(opts, 'z_hi')), integer(field(opts, 'z_lo'))
    local near = integer(field(opts, 'near')) or 10
    local far = integer(field(opts, 'far')) or 16
    local minimum = integer(field(opts, 'min_levels')) or 5
    local late = field(opts, 'late')
    if not (mx and my and hi and lo) or hi < lo or near < 0 or far < near or minimum < 1 or type(sound) ~= 'function' then
        return nil, 'invalid reserve search', 0
    end

    local found, longest, looked = {}, 0, 0
    local stopped = false
    for _, spot in ipairs(SPOTS) do
        for along = near, far do
            if type(late) == 'function' and says_yes(late) then
                stopped = true
                break
            end
            local x, y = mx + along * spot.dx + 4 * spot.sx, my + along * spot.dy + 4 * spot.sy
            looked = looked + 1
            local top, bottom, len = rock_run(sound, x, y, hi, lo)
            if len >= minimum then
                found[#found + 1] = {x = x, y = y, z_top = top, z_bottom = bottom, dir = spot.dir, along = along, len = len}
                longest = math.max(longest, len)
            end
            if along == far then break end
        end
        if stopped then break end
    end

    if #found == 0 then return nil, 'no sound spot for a second staircase', looked end
    local choices = {}
    for _, spot in ipairs(found) do
        if spot.len >= longest - 1 then choices[#choices + 1] = spot end
    end
    local p = 2147483647
    local hash = (((integer(seed) or 0) % p) * 104729 + (mx % p) * 8191 + (my % p) * 131071) % p
    local chosen = choices[hash % #choices + 1]
    chosen.len = nil
    chosen.looked, chosen.fits = looked, #found
    return chosen
end

function reserve(rec, main, found, tick)
    local of = integer(field(main, 'id'))
    if of == nil then return nil end
    local s = clean_shaft({
        x = field(found, 'x'), y = field(found, 'y'),
        z_top = field(found, 'z_top'), z_bottom = field(found, 'z_bottom'),
        steps = FULL_STEPS, state = 'kept', role = 'second', from = 'founding', of = of, made = tick,
    })
    if not s then return nil end
    local out = writable_record(rec)
    if not out or not append(out, s) then return nil end
    for i = #out.list - 1, 1, -1 do
        local old = out.list[i]
        if old.state == 'kept' and old.of == of then table.remove(out.list, i) end
    end
    commit(rec, out)
    return s
end

function give_way(rec, id, why)
    id = integer(id)
    local out = id and writable_record(rec)
    if not out then return false end
    for _, s in ipairs(out.list) do
        if s.id == id and s.state == 'kept' then
            s.state = 'given'
            s.why = type(why) == 'string' and why or nil
            commit(rec, out)
            return true
        end
    end
    return false
end

-- (0.120, mends) The side steps planned for a staircase of one tile are given up (none of them is dug): it stays as it is.
function plan_gives_way(rec, id, why)
    id = integer(id)
    local out = id and writable_record(rec)
    if not out then return false end
    for _, s in ipairs(out.list) do
        if s.id == id and s.plan and #s.steps <= 1 then
            s.plan, s.wide_top = nil, nil
            s.wide_why = type(why) == 'string' and why or nil
            commit(rec, out)
            return true
        end
    end
    return false
end

function rows(rec)
    local result, out = {}, current_record(rec)
    for _, s in ipairs(out and out.list or {}) do
        result[#result + 1] = {
            id = s.id, x = s.x, y = s.y, wide = #s.steps, top = s.z_top, bottom = s.z_bottom,
            state = s.state, role = s.role, from = s.from,
        }
    end
    return result
end
