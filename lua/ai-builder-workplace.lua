-- A part of ai-builder loaded by ai-builder.lua to plan workshops and stores.

if not PART_VERSIONS then qerror('ai-builder-workplace is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-workplace'] = '0.110.0'   -- bumped with BRIDGE_VERSION

WORK_SECONDS = 1.0 -- A guess for the time to spend on one order's walks; leave time for the reply.
local WORK_BUDGET = setmetatable({}, {__mode = 'k'})
WORK_GOOD = 12 -- A guess for a walk short enough to stop looking.

local WORK_KEY = 'ai-overseer/work-places'
local EMPTY = {}
local PLANNED = {dig = true, furnish = true, decorate = true}
local FINISHED = {done = true, decorate = true}
local CELL_KINDS = {'build', 'place'}
local SIDE = 4096

local function work_table(v)
    return type(v) == 'table' and v or EMPTY
end

function work_begin(params)
    local work = work_table(work_table(params).work)
    if work.on == true then WORK_BUDGET[work] = {left = WORK_SECONDS} end
end

local function work_budget(params)
    return WORK_BUDGET[work_table(params.work)] or {left = WORK_SECONDS}
end

local function work_clock(budget)
    local deadline = os.clock() + budget.left
    return function() return os.clock() >= deadline end,
           function() budget.left = math.max(0, deadline - os.clock()) end
end

local function work_read(f, ...)
    local ok, value = pcall(f, ...)
    if ok then return value end
end

local function work_int(v)
    return math.tointeger(tonumber(v))
end

local function work_number(v)
    local n = tonumber(v)
    if n and n > -math.huge and n < math.huge then return n end
end

local function work_name(v)
    return type(v) == 'string' and v ~= ''
end

local function work_xy(v)
    v = work_table(v)
    return work_int(v.x), work_int(v.y)
end

local function work_box(x1, y1, x2, y2, z)
    x1, y1, x2, y2, z = work_int(x1), work_int(y1), work_int(x2), work_int(y2), work_int(z)
    if x1 and y1 and x2 and y2 and z and x1 <= x2 and y1 <= y2 then
        return {x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = z}
    end
end

local function work_area(area, z)
    area = work_table(area)
    return work_box(area.x1, area.y1, area.x2, area.y2, z)
end

local function work_middle(b)
    return (b.x1 + b.x2) // 2, (b.y1 + b.y2) // 2
end

local function work_covered(list, b, shop, late)
    local x, y = work_middle(b)
    for i, item in ipairs(list) do
        if late and i % 128 == 0 and late() then return true end
        local other = shop and item.box or item
        if (not shop or item.shop == shop) and other.z == b.z
            and x >= other.x1 and x <= other.x2 and y >= other.y1 and y <= other.y2 then
            return true
        end
    end
    return false
end

local function work_add_store(things, flag, b, planned, late)
    if not b or not work_name(flag) then return end
    local list = things.stores[flag]
    if not list then
        list = {}
        things.stores[flag] = list
    end
    if not planned or not work_covered(list, b, nil, late) then list[#list + 1] = b end
end

local function work_add_shop(things, shop, b, planned, late)
    if not b or not work_name(shop) then return end
    local list = things.shops
    if not planned or not work_covered(list, b, shop, late) then list[#list + 1] = {shop = shop, box = b} end
end

local function work_empty_things()
    return {stores = {}, shops = {}, eat = {}}
end

local function work_buildings(name, visit, late)
    -- The vector and its buildings can fail independently.
    pcall(function()
        for _, b in ipairs(df.global.world.buildings.other[name] or EMPTY) do
            if late and late() then return end
            pcall(visit, b)
        end
    end)
end

local function work_standing(late)
    local things = work_empty_things()
    local flags = work_table(work_table(layouts).STOCKPILES)
    local core = work_table(work_read(reqscript, 'ai-core'))
    local court = work_table(work_read(reqscript, 'ai-receiving'))
    local reserved = {}
    for _, box in ipairs(work_table(work_read(court.ground))) do
        if box.what == 'store' then reserved[#reserved + 1] = box end
    end
    work_buildings('STOCKPILE', function(sp)
        local b = work_box(sp.x1, sp.y1, sp.x2, sp.y2, sp.z)
        local settings = sp.settings.flags
        if not b or not settings or work_covered(reserved, b) or work_read(core.owns_store, sp.name) then return end
        for flag in pairs(flags) do
            if work_read(function() return settings[flag] end) == true then
                work_add_store(things, flag, b)
            end
        end
    end, late)

    local links = work_table(work_read(reqscript, 'ai-pile-links'))
    local function visit(b)
        work_add_shop(things, links.shop_kind(b), work_box(b.x1, b.y1, b.x2, b.y2, b.z))
    end
    work_buildings('WORKSHOP_ANY', visit, late)
    work_buildings('FURNACE_ANY', visit, late)
    return things
end

local function work_cell_keys()
    local keys = {build = {}, place = {}}
    for shop, text in pairs(work_table(work_table(layouts).WORKSHOPS)) do
        if work_name(shop) and work_name(text) then keys.build[text] = shop end
    end
    for flag, key in pairs(work_table(work_table(layouts).STOCKPILES)) do
        if work_name(flag) and work_name(key) then keys.place[key] = flag end
    end
    return keys
end

local function work_cells(things, anchor, z, cells, keys, planned, late)
    local ax, ay = work_xy(anchor)
    z = work_int(z)
    if not (ax and ay and z) then return end
    for _, kind in ipairs(CELL_KINDS) do
        for _, value in ipairs(work_table(cells[kind])) do
            if late and late() then return end
            local c = work_table(value)
            local x, y = work_xy(c)
            if x and y and work_name(c.text) then
                x, y = x + ax, y + ay
                if kind == 'build' then
                    local shop = keys.build[c.text]
                    if shop then
                        local r = shop == 'Quern' and 0 or shop == 'Siege' and 2 or 1
                        work_add_shop(things, shop, work_box(x - r, y - r, x + r, y + r, z), planned, late)
                    end
                else
                    local key, width, height = c.text:match('^(.-)%((%d+)x(%d+)%)$')
                    local w, h = 1, 1
                    if key then w, h = work_int(width), work_int(height) end
                    local flag = keys.place[key or c.text]
                    if flag and w and h and w > 0 and h > 0 then
                        work_add_store(things, flag, work_box(x, y, x + (w - 1), y + (h - 1), z), planned, late)
                    end
                end
            end
        end
    end
end

local function work_project_cells(things, p, keys, with_places, late)
    local anchor = work_read(anchor_of, p)
    local build = work_read(cells_of, p, 'build')
    local place = with_places and work_read(cells_of, p, 'place')
    work_cells(things, anchor, p.z, {build = build, place = place}, keys, true, late)
end

function work_things(data, late)
    if data == nil then data = work_read(load_projects) end
    local things, keys = work_standing(late), work_cell_keys()
    -- Fall back to drawings when the standing buildings cannot be read.
    local blind = #things.shops == 0 and next(things.stores) == nil
    for _, value in ipairs(work_table(work_table(data).list)) do
        local p = work_table(value)
        if late and late() then break end
        if PLANNED[p.phase] or blind and p.phase == 'done' then work_project_cells(things, p, keys, true, late) end
        if p.phase ~= 'cancelled' and (p.kind == 'dining' or p.kind == 'tavern') then
            local b = work_area(p.area, p.z)
            if b then things.eat[#things.eat + 1] = b end
        end
    end
    return things
end

local function work_tile_key(x, y, z)
    if x and y and z and x >= 0 and x < SIDE and y >= 0 and y < SIDE and z >= 0 and z < SIDE then
        return (z * SIDE + y) * SIDE + x
    end
end

local function work_memo(memo, stair_group)
    local cache = rawget(memo, stair_group)
    if type(cache) ~= 'table' or type(rawget(cache, 'groups')) ~= 'table' or type(rawget(cache, 'info')) ~= 'table' then
        cache = {groups = {}, info = {}}
        rawset(memo, stair_group, cache)
    end
    return cache
end

local function work_group(x, y, z, groups, key)
    key = key or work_tile_key(x, y, z)
    if not key then return 0 end
    local group = groups[key]
    if group == nil then
        group = work_int(walk_group(x, y, z))
        group = group and group > 0 and group or 0
        groups[key] = group
    end
    return group
end

function work_env(site, L, stair_group, memo)
    site, L = work_table(site), work_table(L)
    local ax, ay = work_xy(site.anchor)
    local sz = work_int(site.z)
    local sx, sy = work_xy(site.stair)
    local bottom = work_int(work_table(site.stair).z_bottom)
    local extend = site.extend and sx and sy and sz and bottom
    local tiles, extra, links = work_table(L.tiles), work_table(site.extra), {}
    local passed = {}
    stair_group = work_int(stair_group) or 0
    local cache = work_memo(type(memo) == 'table' and memo or {}, stair_group)
    local groups, known = cache.groups, cache.info

    for _, link in ipairs(work_table(site.links)) do
        local x, y = work_xy(link)
        if x and y then add(links, x, y) end
    end

    local function on_column(x, y, z)
        return extend and x == sx and y == sy and z >= sz and z <= bottom
    end

    local function read_tile(x, y, z, key)
        local t = known[key]
        if t == nil then
            t = work_table(info(x, y, z))
            known[key] = t
        end
        return t
    end

    local function pass_tile(x, y, z, key)
        local answer = passed[key]
        if answer ~= nil then return answer end

        -- The layout can open a tile that the standing map refuses.
        local own = false
        if z == sz and ax and ay then
            local dx, dy = x - ax, y - ay
            own = has(tiles, dx, dy) or has(extra, dx, dy) or has(links, dx, dy)
        end
        answer = not not (own or on_column(x, y, z)
            or (stair_group ~= 0 and work_group(x, y, z, groups, key) == stair_group)
            or read_tile(x, y, z, key).designated == true)
        passed[key] = answer
        return answer
    end

    local function pass(x, y, z)
        x, y, z = work_int(x), work_int(y), work_int(z)
        local key = work_tile_key(x, y, z)
        return key ~= nil and pass_tile(x, y, z, key)
    end

    local function stair_end(x, y, z, key, shape, dig)
        local t = read_tile(x, y, z, key)
        local standing = stair_shape(x, y, z) or t.shape
        return standing == shape or standing == 'STAIR_UPDOWN'
            or (t.designated == true and (t.dig == dig or t.dig == 'UpDownStair'))
    end

    local function climb(x, y, z)
        x, y, z = work_int(x), work_int(y), work_int(z)
        local lower = work_tile_key(x, y, z)
        if not lower or z >= SIDE - 1 then return false end
        local upper = lower + SIDE * SIDE
        if on_column(x, y, z) and z < bottom then return true end
        -- most tiles are no stair: asked first, and of the tile just walked before the rock under it
        local above = passed[upper] == true
        if not (above and stair_end(x, y, z + 1, upper, 'STAIR_DOWN', 'DownStair') or not above and stair_end(x, y, z, lower, 'STAIR_UP', 'UpStair')) then return false end
        return stair_end(x, y, z, lower, 'STAIR_UP', 'UpStair') and stair_end(x, y, z + 1, upper, 'STAIR_DOWN', 'DownStair')
            and pass_tile(x, y, z, lower) and pass_tile(x, y, z + 1, upper)
    end

    return {pass = pass, climb = climb}
end

function work_context(params, data, ctx)
    params = work_table(params)
    local budget = work_budget(params)
    local late, spent = work_clock(budget)
    local ok, result = pcall(function()
        if (params.kind ~= 'workshops' and params.kind ~= 'storage')
            or params.urgent == true or params.ruler == true or params.grand == true or late() then return ctx end
        local A = reqscript('ai-worksteps').ask(params.work)
        if not A then return ctx end
        local things = work_things(data, late)
        if late() or not next(things.stores) and #things.shops == 0 then return ctx end
        local out = ctx or {role = 'none', beds = {}, cuts = {}, q = {}, cands = {}, kind = params.kind, tries = 0}
        out.work = {ask = A, things = things, budget = budget, memo = {}}
        return out
    end)
    spent()
    if ok then return result end
    return ctx
end

local function work_flood(W, box, env, A, late, goals)
    if late() then return nil, nil, false end
    return W.flood(box, env, {level = A.level, max = W.MAX, tiles = W.TILES, late = late, goals = goals})
end

local function work_candidate_stair(site, groups)
    local sx, sy = work_xy(site.stair)
    local z = work_int(site.z)
    local bottom = work_int(work_table(site.stair).z_bottom)
    local group = work_group(sx, sy, site.extend and bottom or z, groups)
    if group == 0 then group = work_group(sx, sy, site.extend and z or bottom, groups) end
    return work_box(sx, sy, sx, sy, z), group
end

local function work_store_goals(stores, late)
    local goals = {}
    for _, boxes in pairs(stores) do
        local group = {}
        for i, box in ipairs(boxes) do
            if i % 128 == 0 and late() then return goals end
            group[#group + 1] = {box = box}
        end
        goals[#goals + 1] = group
    end
    return goals
end

function work_weigh(ctx, cand, site, L)
    ctx = work_table(ctx)
    local w = work_table(ctx.work)
    if not w.budget or w.budget.left <= 0 or type(cand) ~= 'table' then return end
    local late, spent = work_clock(w.budget)

    local ok, weighed, walk = pcall(function()
        local W = reqscript('ai-worksteps')
        local A, things = w.ask, w.things
        site = work_table(site)
        local own = work_empty_things()
        work_cells(own, site.anchor, site.z, work_table(L), work_cell_keys(), false, late)
        if late() then return end
        if type(w.memo) ~= 'table' then w.memo = {} end
        local stair, group = work_candidate_stair(site, work_memo(w.memo, 0).groups)
        local env = work_env(site, L, group, w.memo)
        local total, loads = 0, 0

        if ctx.kind == 'workshops' then
            -- Keep this candidate's piles out of later candidates.
            local stores = {}
            for flag, boxes in pairs(things.stores) do stores[flag] = boxes end
            for flag, boxes in pairs(own.stores) do
                local merged = {}
                for i, b in ipairs(stores[flag] or EMPTY) do
                    if i % 128 == 0 and late() then return end
                    merged[#merged + 1] = b
                end
                for _, b in ipairs(boxes) do merged[#merged + 1] = b end
                stores[flag] = merged
            end
            for _, entry in ipairs(own.shops) do
                local goals = W.shop_goals(entry.shop, stores, things.eat, A, late)
                local at = work_flood(W, entry.box, env, A, late, goals)
                if late() then return end
                local t, n = W.shop_cost(entry.shop, at, stores, things.eat, stair, A, late)
                total, loads = total + t, loads + n
            end
        elseif ctx.kind == 'storage' then
            for flag, boxes in pairs(own.stores) do
                local goals = W.store_goals(flag, things.shops, things.eat, stair, A, late)
                local at = work_flood(W, boxes[1], env, A, late, goals)
                if late() then return end
                local t, n = W.store_cost(flag, at, things.shops, things.eat, stair, A, late)
                total, loads = total + t, loads + n
            end
        end

        local score, steps = W.mean(total, loads, A)
        local first = work_table(ctx.cands)[1]
        if score and first and first ~= cand then score = score + W.MOVE end
        return score, steps
    end)

    local finished = not late()
    spent()
    if ok and finished and weighed ~= nil and walk ~= nil then
        cand.work, cand.walk = weighed, walk
    end
end

function work_other(ctx, env, sx, sy, z)
    sx, sy, z = work_int(sx), work_int(sy), work_int(z)
    if type(env) ~= 'table' or not (sx and sy and z) then return env end
    local Q = work_read(reqscript, 'ai-quiet')
    if not Q then return env end
    ctx = work_table(ctx)
    local cands = work_table(ctx.cands)
    local points = work_number(work_table(cands[#cands]).points)
    if points and points > Q.TOLERATE then
        env = Q.strict(ctx, env, sx, sy, z)
    end

    local rooms = {}
    for _, value in ipairs(cands) do
        local site = work_table(work_table(value).site)
        if work_int(site.z) == z then
            for _, b in ipairs(work_table(work_read(Q.site_boxes, site))) do
                if b.z == z then rooms[#rooms + 1] = b end
            end
        end
    end

    local old = env.blocked
    env.blocked = function(...)
        if type(old) == 'function' and work_read(old, ...) == true then return true end
        local x1, y1, x2, y2 = ...
        if type(x1) == 'table' then x1, y1, x2, y2 = x1.x1, x1.y1, x1.x2, x1.y2 end
        x1, y1, x2, y2 = work_int(x1), work_int(y1), work_int(x2), work_int(y2)
        if not (x1 and y1 and x2 and y2) then return false end
        local lx, hx = math.min(x1, x2) + sx, math.max(x1, x2) + sx
        local ly, hy = math.min(y1, y2) + sy, math.max(y1, y2) + sy
        if hx - lx < 3 or hy - ly < 3 then return false end
        for _, b in ipairs(rooms) do
            if lx <= b.x2 + 1 and b.x1 <= hx + 1 and ly <= b.y2 + 1 and b.y1 <= hy + 1 then return true end
        end
        return false
    end
    return env
end

function work_done(ctx)
    ctx = work_table(ctx)
    if type(ctx.work) ~= 'table' then return nil end
    if ctx.work.budget.left <= 0 then return true end
    local cands = work_table(ctx.cands)
    local cand = work_table(cands[#cands])
    local points, score = work_number(cand.points), work_number(cand.work)
    local Q = work_read(reqscript, 'ai-quiet')
    return Q ~= nil and points ~= nil and score ~= nil and points <= Q.TOLERATE and score <= WORK_GOOD
end

-- Before the best is taken: a walk known for one place and not for another can't be compared. The first unknown: none is
-- used (and without beds to weigh the first place stands, as before); a later one unknown: that one is left out.
function work_settle(ctx)
    if type(ctx.work) ~= 'table' or not ctx.cands[1] then return end
    local first = ctx.cands[1].work
    for i = #ctx.cands, 1, -1 do
        if not first then ctx.cands[i].work = nil end
        if i > 1 and (first and not ctx.cands[i].work or not first and ctx.role == 'none') then table.remove(ctx.cands, i) end
    end
end

-- The shops of a level, the one that is carried the most to first (ties as asked): its pile room is given first.
function work_busiest(shops, params)
    local ok, out = pcall(function()
        local W = reqscript('ai-worksteps')
        local A = W.ask(params.work)
        if not A then return shops end
        local rows = {}
        for i, shop in ipairs(shops) do
            local n = 0
            for _, pair in ipairs(W.pairs_of(shop, A)) do if pair.way == 'in' then n = n + pair.loads end end
            rows[i] = {shop = shop, n = n, i = i}
        end
        table.sort(rows, function(a, b) return a.n > b.n or a.n == b.n and a.i < b.i end)
        local list = {}
        for i, r in ipairs(rows) do list[i] = r.shop end
        return list
    end)
    return ok and out or shops
end

function work_note(cand, limit)
    cand = work_table(cand)
    local walk, weighed = work_number(cand.walk), work_number(cand.work)
    if not (walk and weighed) then return nil end
    limit = work_number(limit)
    return {steps = math.floor(walk + 0.5), weighed = math.floor(weighed * 10 + 0.5) / 10,
            over = limit and walk > limit or nil}
end

function work_near_first(cands, params)
    params = work_table(params)
    local late, spent = work_clock(work_budget(params))
    local ok, moved = pcall(function()
        if type(cands) ~= 'table' or late() then return 0 end
        local W = reqscript('ai-worksteps')
        local A = W.ask(params.work)
        if not A then return 0 end
        local stores = work_things(work_read(load_projects) or EMPTY, late).stores
        if late() then return 0 end
        local known = {}
        for _, shop in ipairs(work_table(params.shops)) do
            if work_name(shop) then
                for _, pair in ipairs(W.pairs_of(shop, A)) do
                    if stores[pair.flag] then known[pair.flag] = stores[pair.flag] end
                end
            end
        end
        if not next(known) then return 0 end

        local goals, memo = work_store_goals(known, late), {}
        local groups = work_memo(memo, 0).groups
        local near, far = {}, {}
        for i, value in ipairs(cands) do
            local is_far = false
            if i <= 6 and not late() then
                local p = work_table(value)
                local box = work_area(p.area, p.z)
                if box then
                    local anchor = work_read(anchor_of, p)
                    local sx, sy = work_xy(p.stair)
                    local ax, ay = work_xy(anchor)
                    local group = work_group(sx, sy, box.z, groups)
                    if group == 0 then group = work_group(ax, ay, box.z, groups) end
                    local env = work_env({z = box.z, anchor = anchor, stair = p.stair}, nil, group, memo)
                    local at = work_flood(W, box, env, A, late, goals)
                    if not late() then
                        for _, boxes in pairs(known) do
                            local steps = W.nearest(at, boxes, nil, late)
                            if steps == nil or steps > A.limit then
                                is_far = true
                                break
                            end
                        end
                        if late() then is_far = false end
                    end
                end
            end
            local list = is_far and far or near
            list[#list + 1] = value
        end

        for i, p in ipairs(near) do cands[i] = p end
        for i, p in ipairs(far) do cands[#near + i] = p end
        return #far
    end)
    spent()
    return ok and moved or 0
end

local function work_shop_group(box, late, groups)
    for y = box.y1, box.y2 do
        for x = box.x1, box.x2 do
            if late() then return 0 end
            local group = work_group(x, y, box.z, groups)
            if group ~= 0 then return group end
        end
    end
    -- An occupied footprint can take its group from the tiles beside it.
    for y = box.y1 - 1, box.y2 + 1 do
        for x = box.x1 - 1, box.x2 + 1 do
            if late() then return 0 end
            if x < box.x1 or x > box.x2 or y < box.y1 or y > box.y2 then
                local group = work_group(x, y, box.z, groups)
                if group ~= 0 then return group end
            end
        end
    end
    return 0
end

function work_steps(o, dry_run)
    local deadline = os.clock() + WORK_SECONDS
    local function late() return os.clock() >= deadline end
    local pairs_out = {}
    local answer = {ok = true, pairs = pairs_out, dry_run = dry_run == true}

    local ok = pcall(function()
        o = work_table(o)
        local W = reqscript('ai-worksteps')
        local A = W.ask{on = true, level = o.level, limit = o.limit}
        if not A then return end
        local things = work_standing(late)
        if #things.shops == 0 and not late() then
            local data, keys = work_table(work_read(load_projects)), work_cell_keys()
            for _, value in ipairs(work_table(data.list)) do
                if late() then return end
                local p = work_table(value)
                if FINISHED[p.phase] then work_project_cells(things, p, keys, next(work_table(data.list)) ~= nil, late) end
            end
        end

        local memo = {}
        local groups = work_memo(memo, 0).groups
        for _, entry in ipairs(things.shops) do
            if late() then return end
            local box, at = entry.box, nil
            local x, y = work_middle(box)
            local shop_pairs, stores = W.pairs_of(entry.shop, A), {}
            for _, pair in ipairs(shop_pairs) do stores[pair.flag] = things.stores[pair.flag] end
            for _, pair in ipairs(shop_pairs) do
                local boxes = stores[pair.flag]
                if boxes then
                    if #pairs_out >= 60 then
                        answer.partial = true
                        return
                    end
                    if late() then return end
                    if not at then
                        local group = work_shop_group(box, late, groups)
                        local env = work_env(nil, nil, group, memo)
                        local _, complete
                        at, _, complete = work_flood(W, box, env, A, late, work_store_goals(stores, late))
                        if late() then return end
                        if complete == false then answer.partial = true end
                    end
                    local steps = W.nearest(at, boxes, nil, late) or W.MAX
                    if late() then return end
                    pairs_out[#pairs_out + 1] = {shop = entry.shop, x = x, y = y, z = box.z,
                                                 flag = pair.flag, way = pair.way, steps = steps}
                end
            end
        end
    end)
    if not ok or late() then answer.partial = true end

    if not answer.dry_run then
        local called, saved, why = pcall(function()
            return site_put(WORK_KEY, {v = 1, tick = now_tick(), pairs = pairs_out, partial = answer.partial})
        end)
        if not called or saved ~= true then
            local detail = called and why or saved
            answer.ok = false
            answer.error = work_name(detail) and detail or 'the workplace survey could not be saved'
        end
    end
    return answer
end

function work_places_report()
    local fallback = {n = 0, far = {}}
    local ok, report = pcall(function()
        local rec = work_table(site_get(WORK_KEY))
        local tick = work_int(rec.tick)
        if rec.v ~= 1 or not tick or type(rec.pairs) ~= 'table' then return fallback end
        local out = {looked = tick, n = 0, far = {}}
        for _, value in ipairs(rec.pairs) do
            local row = work_table(value)
            local steps = work_number(row.steps)
            local way = type(row.way)
            if not steps or steps < 0 or not work_name(row.shop) or not work_name(row.flag)
                or not (work_int(row.x) and work_int(row.y) and work_int(row.z))
                or (way ~= 'string' and way ~= 'number' and way ~= 'boolean') then
                return fallback
            end
            out.n = out.n + 1
            local i = #out.far + 1
            while i > 1 and steps > work_number(out.far[i - 1].steps) do i = i - 1 end
            if i <= 5 then
                table.insert(out.far, i, row)
                out.far[6] = nil
            end
        end
        return out
    end)
    return ok and report or fallback
end
