--@ module = true
-- Weigh sleep disturbed by digging and felling against the walk to a place.
local U = reqscript('ai-util')

REACH = 8
WALK_LEVEL = 4 -- Guess for the walk up or down one level.
POINTS_TOP = 40
BEDS_BY_BEDS = 0.5
EMPTY_BED = 0.5
TOLERATE = 2
PIECE = 15
BODY = 90
KEY = 'ai-overseer/quiet'
LOG_MAX = 40
PLAN_REACH = 45

local EMPTY = {}

local function as_table(v)
    return type(v) == 'table' and v or EMPTY
end

local function integer(v)
    return math.tointeger(tonumber(v))
end

local function number(v)
    local n = tonumber(v)
    if n and n > -math.huge and n < math.huge then return n end
end

local function clamp(n, low, high)
    return math.max(low, math.min(high, n))
end

local function rectangle(x1, y1, x2, y2)
    x1, y1, x2, y2 = integer(x1), integer(y1), integer(x2), integer(y2)
    if not (x1 and y1 and x2 and y2) then return nil end
    return {x1 = math.min(x1, x2), y1 = math.min(y1, y2), x2 = math.max(x1, x2), y2 = math.max(y1, y2)}
end

local function box(v, default_z)
    v = as_table(v)
    local b = rectangle(v.x1, v.y1, v.x2, v.y2)
    if not b then return nil end
    if v.z ~= nil or (v.z1 == nil and v.z2 == nil) then
        b.z = integer(v.z == nil and default_z or v.z)
        if not b.z then return nil end
    else
        local z1, z2 = integer(v.z1), integer(v.z2)
        if not (z1 and z2) then return nil end
        b.z1, b.z2 = math.min(z1, z2), math.max(z1, z2)
    end
    return b
end

local function reaches(edge, other, reach)
    return edge > math.maxinteger - reach or edge + reach >= other
end

local function close_axis(a1, a2, b1, b2, reach)
    return reaches(a2, b1, reach) and reaches(b2, a1, reach)
end

local function boxes_near(a, b)
    return close_axis(a.x1, a.x2, b.x1, b.x2, REACH)
        and close_axis(a.y1, a.y2, b.y1, b.y2, REACH)
        and close_axis(a.z or a.z1, a.z or a.z2, b.z or b.z1, b.z or b.z2, REACH)
end

function near(ax1, ay1, ax2, ay2, az1, az2, bx1, by1, bx2, by2, bz1, bz2)
    local a = box({x1 = ax1, y1 = ay1, x2 = ax2, y2 = ay2, z1 = az1, z2 = az2})
    local b = box({x1 = bx1, y1 = by1, x2 = bx2, y2 = by2, z1 = bz1, z2 = bz2})
    return a ~= nil and b ~= nil and boxes_near(a, b)
end

function ask(q)
    if type(q) ~= 'table' or q.on ~= true then return nil end
    local plan, count = {}, 0
    for _, v in ipairs(as_table(q.plan)) do
        local elev = integer(v)
        if elev and not plan[elev] then
            plan[elev] = true
            count = count + 1
            if count == 12 then break end
        end
    end
    return {
        bedless = q.bedless == true,
        need = q.need == true,
        mining = clamp(number(q.mining) or 0, -100, 150),
        piece = clamp(integer(q.piece) or PIECE, 5, 40),
        plan = plan,
    }
end

local free_kinds = {
    hospital = true, jail = true, barracks = true, archery = true, were_cells = true,
    well = true, cistern = true, way_in = true, farms = true, landmark = true,
}
local food_shops = {Still = true, Kitchen = true, Butchers = true, Fishery = true}

function free(params)
    params = as_table(params)
    if params.urgent == true then return 'urgent' end
    if type(params.need) == 'string' and params.need ~= '' then return 'a need' end
    if params.ruler == true then return "the ruler's own place" end
    if params.grand == true then return "the fort's plan" end
    local kind = params.kind
    if free_kinds[kind] then return kind end
    if kind == 'workshops' then
        for _, shop in ipairs(as_table(params.shops)) do
            if food_shops[shop] then return 'food and drink' end
        end
    end
    if kind == 'bedrooms' and as_table(params.quiet).bedless == true then
        return 'dwarves without a bed'
    end
end

local function clean_boxes(boxes)
    local out = {}
    for _, v in ipairs(as_table(boxes)) do
        local b = box(v)
        if b then out[#out + 1] = b end
    end
    return out
end

local function near_any(b, boxes)
    for _, other in ipairs(boxes) do
        if boxes_near(b, other) then return true end
    end
    return false
end

local function bed(v)
    v = as_table(v)
    local x, y, z = integer(v.x), integer(v.y), integer(v.z)
    if x and y and z then return {x = x, y = y, z = z, w = number(v.w)} end
end

local function tile_box(x, y, z)
    return {x1 = x, y1 = y, x2 = x, y2 = y, z = z}
end

function bed_count(beds, boxes)
    local rooms = clean_boxes(boxes)
    local sum = 0
    for _, v in ipairs(as_table(beds)) do
        local b = bed(v)
        if b and near_any(tile_box(b.x, b.y, b.z), rooms) then
            sum = sum + (b.w or 1)
        end
    end
    return sum
end

function stirred(cuts, boxes)
    local rooms = clean_boxes(boxes)
    local sum, heaviest, why = 0, nil, nil
    for _, v in ipairs(as_table(cuts)) do
        local cut = box(v)
        if cut and near_any(cut, rooms) then
            local w = number(v.w) or 1
            sum = sum + w
            if heaviest == nil or w > heaviest then
                heaviest, why = w, v.why
            end
        end
    end
    return sum, why
end

local bed_kinds = {bedrooms = true, suites = true}
local bed_phases = {furnish = true, decorate = true, done = true}

function project_beds(list)
    local out = {}
    for _, v in ipairs(as_table(list)) do
        local p = as_table(v)
        local z = integer(p.z)
        if z and bed_kinds[p.kind] and bed_phases[p.phase] then
            local w = p.phase == 'furnish' and EMPTY_BED or 1        -- a finished level is lived in
            local before = #out
            local anchor = as_table(p.anchor)
            local ax, ay = integer(anchor.x), integer(anchor.y)
            if ax and ay then
                for _, item in ipairs(as_table(as_table(p.cells).build)) do
                    local cell = as_table(item)
                    local x, y = integer(cell.x), integer(cell.y)
                    if x and y and tostring(cell.text):match('^%a+') == 'b' then
                        out[#out + 1] = {x = ax + x, y = ay + y, z = z, w = w}
                    end
                end
            end
            if #out == before then
                local area = box(p.area, z)
                if area then
                    for y = area.y1, area.y2 - 3, 4 do
                        for x = area.x1, area.x2 - 3, 4 do
                            out[#out + 1] = {x = x + 2, y = y + 2, z = z, w = w}
                        end
                    end
                end
            end
        end
    end
    return out
end

local function tile_key(x, y, z)
    return x .. ',' .. y .. ',' .. z
end

function merge_beds(built, drawn)
    local out, occupied = {}, {}
    for _, v in ipairs(as_table(built)) do
        local b = bed(v)
        if b then
            out[#out + 1] = b
            occupied[tile_key(b.x, b.y, b.z)] = true
        end
    end
    for _, v in ipairs(as_table(drawn)) do
        local b = bed(v)
        if b and not occupied[tile_key(b.x, b.y, b.z)] then out[#out + 1] = b end
    end
    return out
end

local function add_cut(out, b, w, why)
    if not b then return end
    b.w, b.why = w, why
    out[#out + 1] = b
end

function project_cuts(list, skip_id)
    local out = {}
    for _, v in ipairs(as_table(list)) do
        local p = as_table(v)
        if p.phase == 'dig' and type(p.area) == 'table' and (skip_id == nil or p.id ~= skip_id) then
            local kind = type(p.kind) == 'string' and p.kind or 'project'
            local why = 'the ' .. kind .. ' level being dug'
            add_cut(out, box(p.area, p.z), 6, why)
            for _, area in ipairs(as_table(p.areas)) do
                add_cut(out, box(area, p.z), 2, why)
            end
        end
    end
    return out
end

function kept_cuts(boxes)
    local out, shafts = {}, {}
    for _, v in ipairs(as_table(boxes)) do
        local shaft = as_table(v).shaft_kept
        if shaft ~= nil and shaft == shaft then
            local b = box(v)
            if b then
                local low, high = b.z or b.z1, b.z or b.z2
                local cut = shafts[shaft]
                if cut then
                    cut.x1, cut.y1 = math.min(cut.x1, b.x1), math.min(cut.y1, b.y1)
                    cut.x2, cut.y2 = math.max(cut.x2, b.x2), math.max(cut.y2, b.y2)
                    cut.z1, cut.z2 = math.min(cut.z1, low), math.max(cut.z2, high)
                else
                    b.z, b.z1, b.z2 = nil, low, high
                    shafts[shaft] = b
                    add_cut(out, b, 4, 'the ground of a second staircase')
                end
            end
        end
    end
    return out
end

function next_cuts(floors)
    local out = {}
    for _, v in ipairs(as_table(floors)) do
        local floor = as_table(v)
        local stair = as_table(floor.stair)
        local sx, sy, z = integer(stair.x), integer(stair.y), integer(floor.z)
        if sx and sy and z then
            for _, item in ipairs(as_table(floor.runs)) do
                local run = as_table(item)
                local tag = run.tag
                if tag == nil then tag = floor.tag end
                local len = integer(run.len)
                if (tag == 'industry' or tag == 'storage') and not run.closed and len and len > 0 then
                    local ox, oy = integer(run.ox), integer(run.oy)
                    local dx, dy = integer(run.dx), integer(run.dy)
                    if ox and oy and dx and dy then
                        local u0 = run.node == 5 and 3 or 2
                        local first, last = u0 + len, u0 + len + 9
                        local x1, y1 = sx + ox + first * dx, sy + oy + first * dy
                        local x2, y2 = sx + ox + last * dx, sy + oy + last * dy
                        local vx, vy = 8 * math.abs(dy), 8 * math.abs(dx)
                        local b = {
                            x1 = math.min(x1, x2) - vx, y1 = math.min(y1, y2) - vy,
                            x2 = math.max(x1, x2) + vx, y2 = math.max(y1, y2) + vy, z = z,
                        }
                        add_cut(out, b, 3, 'where the workshops or stores grow next')
                    end
                end
            end
        end
    end
    return out
end

function ore_cuts(rows)
    local out = {}
    for _, v in ipairs(as_table(rows)) do
        local n = number(as_table(v).n)
        if n and n >= 8 then
            add_cut(out, box(v), math.min(10, n // 8), 'ore still to be mined')
        end
    end
    return out
end

function points(ctx, boxes)
    ctx = as_table(ctx)
    if ctx.role ~= 'work' and ctx.role ~= 'beds' then return 0, nil end
    local count = bed_count(ctx.beds, boxes)
    local value, why = count, nil
    if ctx.role == 'beds' then
        local cuts
        cuts, why = stirred(ctx.cuts, boxes)
        value = cuts + BEDS_BY_BEDS * count
    end
    if why == nil and count > 0 then
        why = math.floor(count) .. ' bed(s) within ' .. REACH .. ' tiles'
    end
    return math.min(POINTS_TOP, value), why
end

function score(points_, steps, levels)
    return (number(points_) or 0) + (number(steps) or 0) + WALK_LEVEL * (number(levels) or 0)
end

function best(cands)
    local index, lowest
    for i, cand in ipairs(as_table(cands)) do
        if type(cand) == 'table' then
            local value = score(cand.points, cand.work or cand.steps, cand.work and 0 or cand.levels)      -- (0.120 p5) the loads' real walk instead of the guess
            if lowest == nil or value < lowest then index, lowest = i, value end
        end
    end
    return index
end

function body_max(q)
    q = as_table(q)
    if q.need == true then return math.huge end
    return math.floor(BODY + 1.5 * math.max(0, number(q.mining) or 0))
end

function in_plan(q, z, offset, x, y, stairs)
    local plan = as_table(as_table(q).plan)
    z, offset = integer(z), integer(offset == nil and 0 or offset)
    x, y = integer(x), integer(y)
    if not (z and offset and x and y and plan[z + offset]) then return false end
    for _, v in ipairs(as_table(stairs)) do
        local stair = as_table(v)
        local sx, sy = integer(stair.x), integer(stair.y)
        if sx and sy and close_axis(x, x, sx, sx, PLAN_REACH) and close_axis(y, y, sy, sy, PLAN_REACH) then
            return true
        end
    end
    return false
end

local function bed_weight(x, y, z)
    local ok, used = pcall(function()
        local zones = dfhack.buildings.findCivzonesAt(xyz2pos(x, y, z))
        if zones == nil then return true end
        local types = df.civzone_type
        for _, zone in ipairs(zones) do
            if zone.type == types.Dormitory then return true end
            if zone.type == types.Bedroom then
                local id = zone.assigned_unit_id
                if type(id) == 'number' and id >= 0 then return true end
            end
        end
        return false
    end)
    if not ok or used then return 1 end
    return EMPTY_BED
end

function read_beds()
    local ok, beds = pcall(function()
        local out = {}
        for _, b in ipairs(df.global.world.buildings.other.BED or EMPTY) do
            if type(b) == 'table' or type(b) == 'userdata' then
                local x, y, z = integer(b.centerx or b.x1), integer(b.centery or b.y1), integer(b.z)
                if x and y and z then
                    out[#out + 1] = {x = x, y = y, z = z, w = bed_weight(x, y, z)}
                end
            end
        end
        return out
    end)
    if ok then return beds end
    return {}
end

function engraving_cells(cells, z)
    local x1, y1, x2, y2 = math.huge, math.huge, -math.huge, -math.huge
    for _, c in ipairs(cells) do
        if c.text == 'e' then
            x1, y1 = math.min(x1, c.x), math.min(y1, c.y)
            x2, y2 = math.max(x2, c.x), math.max(y2, c.y)
        end
    end
    if x1 > x2 then return cells end
    local occupied, free = {}, {}
    for _, b in ipairs(read_beds()) do
        if b.w >= 1 and near(x1, y1, x2, y2, z, z, b.x, b.y, b.x, b.y, b.z, b.z) then
            occupied[#occupied + 1] = b
        end
    end
    if #occupied == 0 then return cells end
    for _, c in ipairs(cells) do
        local held = false
        if c.text == 'e' then
            for _, b in ipairs(occupied) do
                if near(c.x, c.y, c.x, c.y, z, z, b.x, b.y, b.x, b.y, b.z, b.z) then held = true; break end
            end
        end
        if not held then free[#free + 1] = c end
    end
    return free
end

local function extra_list(v)
    if type(v) == 'function' then
        local ok, list = pcall(v)
        if ok then return list end
        return nil
    end
    return v
end

local function append(out, list)
    for _, v in ipairs(list) do out[#out + 1] = v end
end

function context(params, B, data, extra)
    params = as_table(params)
    local q = ask(params.quiet)
    if not q or free(params) then return nil end
    local role = bed_kinds[params.kind] and 'beds' or 'work'
    local list = as_table(data).list
    local beds = merge_beds(read_beds(), project_beds(list))
    if role == 'work' and #beds == 0 then return nil end
    local cuts = {}
    if role == 'beds' then
        extra = as_table(extra)
        cuts = project_cuts(list)
        append(cuts, kept_cuts(extra_list(extra.kept)))
        append(cuts, next_cuts(extra_list(extra.floors)))
        append(cuts, ore_cuts(extra_list(extra.ore)))
    end
    return {role = role, beds = beds, cuts = cuts, q = q, cands = {}, kind = params.kind, tries = 0}
end

function strict(ctx, env, sx, sy, z)
    sx, sy, z = integer(sx), integer(sy), integer(z)
    if type(env) ~= 'table' or not (sx and sy and z) then return env end
    local old = env.blocked
    env.blocked = function(...)
        if type(old) == 'function' then
            local ok, blocked = pcall(old, ...)
            if ok and blocked == true then return true end
        end
        local x1, y1, x2, y2 = ...
        if type(x1) == 'table' then x1, y1, x2, y2 = x1.x1, x1.y1, x1.x2, x1.y2 end
        local b = rectangle(x1, y1, x2, y2)
        if not b or b.x2 - b.x1 < 3 or b.y2 - b.y1 < 3 then return false end
        b.x1, b.x2, b.y1, b.y2, b.z = b.x1 + sx, b.x2 + sx, b.y1 + sy, b.y2 + sy, z
        return points(ctx, {b}) > TOLERATE
    end
    return env
end

local function xy(pos)
    pos = as_table(pos)
    return integer(pos.x), integer(pos.y)
end

-- the noisy ground as boxes to keep clear of, one a level and a square of 16 tiles: for the search that places a level the old way
function noisy_boxes(ctx)
    local out, seen = {}, {}
    local function add(x1, y1, x2, y2, z1, z2)
        for z = z1 - REACH, z2 + REACH do
            local k = tile_key(x1 // 16, y1 // 16, z)
            local b = seen[k]
            if not b or x2 - x1 > 16 or y2 - y1 > 16 then
                b = {x1 = x1 - REACH, y1 = y1 - REACH, x2 = x2 + REACH, y2 = y2 + REACH, z = z, why = 'beds in use'}
                seen[k] = seen[k] or b
                out[#out + 1] = b
            else
                b.x1, b.y1 = math.min(b.x1, x1 - REACH), math.min(b.y1, y1 - REACH)
                b.x2, b.y2 = math.max(b.x2, x2 + REACH), math.max(b.y2, y2 + REACH)
            end
        end
    end
    for _, b in ipairs(as_table(as_table(ctx).beds)) do add(b.x, b.y, b.x, b.y, b.z, b.z) end
    for _, c in ipairs(as_table(as_table(ctx).cuts)) do
        if (number(c.w) or 0) > TOLERATE then add(c.x1, c.y1, c.x2, c.y2, c.z or c.z1, c.z or c.z2) end
    end
    return out
end

function site_boxes(site)
    site = as_table(site)
    local out = {}
    local z = integer(site.z)
    local ax, ay = xy(site.anchor)
    if ax and ay and z then
        local placement = as_table(as_table(site._commit).placement)
        for _, v in ipairs(as_table(placement.puts)) do
            local rect = as_table(as_table(v).rect)
            local b = rectangle(rect.x1, rect.y1, rect.x2, rect.y2)
            if b then
                b.x1, b.x2, b.y1, b.y2, b.z = b.x1 + ax, b.x2 + ax, b.y1 + ay, b.y2 + ay, z
                out[#out + 1] = b
            end
        end
    end
    if #out == 0 then
        local area = box(site.area, z)
        if area then out[1] = area end
    end
    return out
end

function weigh(ctx, site, first_z)
    if type(ctx) ~= 'table' or type(site) ~= 'table' then return nil end
    local boxes = site_boxes(site)
    local p, why = points(ctx, boxes)
    local sx, sy = xy(site.stair)
    if not (sx and sy) then sx, sy = xy(site.anchor) end
    local steps
    if sx and sy then
        for _, b in ipairs(boxes) do
            local x, y = b.x1 / 2 + b.x2 / 2, b.y1 / 2 + b.y2 / 2
            local walk = math.max(math.abs(x - sx), math.abs(y - sy))
            if steps == nil or walk < steps then steps = walk end
        end
    end
    local z = integer(site.z)
    first_z = integer(first_z)
    local levels = z and first_z and math.abs(z - first_z) or 0
    local cand = {points = p, why = why, steps = steps or 0, levels = levels, site = site, extra = nil}
    if type(ctx.cands) ~= 'table' then ctx.cands = {} end
    ctx.cands[#ctx.cands + 1] = cand
    return cand
end

function log_choice(ctx, cand, tick)
    cand = as_table(cand)
    local p = number(cand.points)
    if p and p > TOLERATE then gave_way(as_table(ctx).kind, p, cand.why, tick) end
end

local function read_log()
    return as_table(U.site_get(KEY, {v = 1, n = 0, list = {}}))
end

local function tail(list, limit)
    list = as_table(list)
    local out = {}
    for i = math.max(1, #list - limit + 1), #list do out[#out + 1] = list[i] end
    return out
end

function gave_way(kind, points_, why, tick)
    pcall(function()
        local rec = read_log()
        if (number(rec.v) or 1) > 1 then return end
        local list = tail(rec.list, LOG_MAX - 1)
        list[#list + 1] = {kind = kind, points = points_, why = why, tick = tick}
        U.site_put(KEY, {v = 1, n = (integer(rec.n) or 0) + 1, list = list})
        pcall(function()       -- (package 1's count of refusals, where it stands)
            if dfhack and dfhack.findScript and not dfhack.findScript('ai-stages') then return end
            reqscript('ai-stages').refused('noise', kind)
        end)
    end)
end

function miner(q_, B, data, extra)
    local q = ask(q_)
    if not q then return nil end
    extra = as_table(extra)
    local m = {q = q, beds = merge_beds(read_beds(), project_beds(as_table(data).list)), kept = 0, noisy = 0}
    local noises, cave_limits = {}, {}
    local limit = body_max(q)

    function m.noise(x, y, z)
        x, y, z = integer(x), integer(y), integer(z)
        if not (x and y and z) then return 0 end
        local key = tile_key(x, y, z)
        if noises[key] == nil then noises[key] = bed_count(m.beds, {tile_box(x, y, z)}) end
        return noises[key]
    end

    function m.away(x, y, z)
        return math.min(POINTS_TOP, m.noise(x, y, z))
    end

    function m.quiet(x, y, z) return m.noise(x, y, z) <= TOLERATE end

    function m.take(x, y, z)
        if m.noise(x, y, z) <= TOLERATE then return true end
        if m.noisy >= q.piece then return false end
        m.noisy = m.noisy + 1
        return true
    end

    function m.stop(x, y, z)
        if type(extra.cave) ~= 'function' or limit == math.huge then return false end
        x, y, z = integer(x), integer(y), integer(z)
        if not in_plan(q, z, extra.offset, x, y, extra.stairs) then return false end
        local key = tile_key(x // 4, y // 4, z)
        if cave_limits[key] == nil then
            local ok, value = pcall(extra.cave, x, y, z)
            local open = ok and number(value)
            cave_limits[key] = open and open >= limit or false
        end
        if not cave_limits[key] then return false end
        m.kept = m.kept + 1
        return true
    end

    function m.close(kind, tick)
        if m.noisy > 0 then gave_way(kind, m.noisy, 'mined beside beds, a piece at a time', tick) end
    end

    return m
end

function section()
    local ok, report = pcall(function()
        local rec = read_log()
        return {n = integer(rec.n) or 0, last = tail(rec.list, 5)}
    end)
    if ok then return report end
    return {n = 0, last = {}}
end
