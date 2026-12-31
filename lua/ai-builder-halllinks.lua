-- Finds, designates, and records links between halls on a level.
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment.
if not PART_VERSIONS then qerror('ai-builder-halllinks is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-halllinks'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local LINK_SECONDS = 1.2
local KINDS = {ring = true, short = true, second = true}
local ROOM_KINDS = {dining = true, bedrooms = true, suites = true, storage = true, farms = true}
local ROOM_PHASES = {furnish = true, decorate = true, done = true}
local EDGES = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local JOB, WEAK, LAST = nil, {}, nil

local function finder() return reqscript('ai-floorlinks-find') end

local function rejected(why)
    return {ok = false, rejected = true, error = why}
end

local function timed_out()
    return {ok = false, searching = true, timed_out = true, error = 'the search for a link between halls was cut short'}
end

local function ground_changed()
    return {ok = false, rejected = true, waiting = true, error = 'the ground of the link has changed'}
end

local function link_params(params)
    if params == nil then params = {} end
    if type(params) ~= 'table' then return nil, 'hall link parameters must be a table' end

    local kinds = params.kinds
    if kinds == nil then
        kinds = {'ring', 'short', 'second'}
    else
        if type(kinds) ~= 'table' or #kinds == 0 then
            return nil, 'kinds must be a nonempty list of hall link kinds'
        end
        local count = #kinds
        for k in pairs(kinds) do
            if type(k) ~= 'number' or k % 1 ~= 0 or k < 1 or k > count then
                return nil, 'kinds must be a list of hall link kinds'
            end
        end
        for i = 1, count do
            if type(kinds[i]) ~= 'string' or not KINDS[kinds[i]] then
                return nil, 'each hall link kind must be ring, short or second'
            end
        end
    end
    if params.first ~= nil and (type(params.first) ~= 'string' or not KINDS[params.first]) then
        return nil, 'first must be ring, short or second'
    end
    if params.guard ~= nil and type(params.guard) ~= 'boolean' then
        return nil, 'guard must be a boolean'
    end
    if params.long ~= nil and type(params.long) ~= 'boolean' then
        return nil, 'long must be a boolean'
    end
    if params.shoulders ~= nil and type(params.shoulders) ~= 'boolean' then
        return nil, 'shoulders must be a boolean'
    end
    local least = params.least
    if least ~= nil and (type(least) ~= 'number' or least % 1 ~= 0 or least < 1 or least > 60) then
        return nil, 'least must be a whole number from 1 to 60'
    end
    if params.reason ~= nil and type(params.reason) ~= 'string' then
        return nil, 'reason must be text'
    end
    return {
        kinds = kinds, first = params.first, guard = params.guard, reason = (params.reason or ''):sub(1, 80),
        long = params.long, shoulders = params.shoulders, least = least and math.tointeger(least),
    }
end

local function find_floor(store, id)
    for _, floor in ipairs(store.floors or {}) do
        if floor.id == id then return floor end
    end
end

local function xy(point)
    return point.x or point[1], point.y or point[2]
end

local function search_point(x, y)
    return {x, y, x = x, y = y}
end

local function tile_on_floor(floor, point)
    local x, y = xy(point)
    return tile_info(floor.stair.x + x, floor.stair.y + y, floor.z)
end

local LINK_WALK = {FLOOR = true, BOULDER = true, PEBBLES = true, SHRUB = true, SAPLING = true, TWIG = true,
    STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP = true}

-- What became of a link's tiles: 'open' and the dug ones when they lead from its first row to its last, else 'gone'.
local function end_state(floor, link)
    if not link.tiles or #link.tiles == 0 then return nil end
    local dug, remaining, queue, goals = {}, {}, {}, {}
    local wide = link.wide or 1
    for i, point in ipairs(link.tiles) do
        local tile = tile_on_floor(floor, point)
        if not tile or not tile.shape then return nil end
        if LINK_WALK[tile.shape] then
            dug[#dug + 1] = point
            if i > #link.tiles - wide then goals[point] = true end
            if i <= wide then
                queue[#queue + 1] = point
            else
                local x, y = xy(point)
                remaining[x] = remaining[x] or {}
                remaining[x][y] = point
            end
        end
    end
    if #dug == #link.tiles then return 'open', dug end
    local i = 1
    while i <= #queue do
        if goals[queue[i]] then return 'open', dug end
        local x, y = xy(queue[i])
        for _, edge in ipairs(EDGES) do
            local column, ny = remaining[x + edge[1]], y + edge[2]
            if column and column[ny] then
                queue[#queue + 1] = column[ny]
                column[ny] = nil
            end
        end
        i = i + 1
    end
    return 'gone'
end

local function end_link(floor, index)
    local link = floor.links[index]
    local state, dug = end_state(floor, link)
    if state == 'open' then
        link.state, link.tiles = state, dug
    elseif state == 'gone' then
        table.remove(floor.links, index)
        if #floor.links == 0 then floor.links = nil end
    end
    return state
end

local function sync_links(store, data)
    local digging = {}
    for _, p in ipairs(data.list) do
        if p.phase == 'dig' then digging[p.id] = true end
    end
    local changed = false
    for _, floor in ipairs(store.floors or {}) do
        for i = #(floor.links or {}), 1, -1 do
            local link = floor.links[i]
            if link.state == 'marked' and not digging[link.pid] and end_link(floor, i) then
                changed = true
            end
        end
    end
    return changed
end

local function eligible_floors(store, data)
    local busy = {}
    for _, p in ipairs(data.list) do
        if p.phase == 'dig' and p.z ~= nil then busy[p.z] = true end
    end
    local floors = {}
    for _, floor in ipairs(store.floors or {}) do
        local runs = floor.runs or {}
        if floor.hub == 'dug' and not busy[floor.z] and (#runs >= 2 or (#runs == 1 and runs[1].len >= 12)) then
            local live = 0
            for _, slot in ipairs(floor.slots or {}) do
                if not slot.dead then live = live + 1 end
            end
            if live >= 2 then floors[#floors + 1] = floor end
        end
    end
    table.sort(floors, function(a, b)
        if a.z ~= b.z then return a.z > b.z end
        return a.id < b.id
    end)
    local ids = {}
    for i, floor in ipairs(floors) do ids[i] = floor.id end
    return ids
end

local function context(floor, data)
    local stairs, why = find_stairs(10)
    if not stairs then return nil, why end
    local reserved = {}
    for _, p in ipairs(open_projects(data)) do
        for _, box in ipairs(project_areas(p)) do reserved[#reserved + 1] = box end
    end
    for _, box in ipairs(refused_sites()) do reserved[#reserved + 1] = box end
    reserved = add_work_boxes(reserved)
    local stair = {x = floor.stair.x, y = floor.stair.y, steps = floor.steps}
    local claims = reqscript('ai-floorplan').claims(floor)
    -- the staircase as it stands, for the check of safe stages (without its two ends that check fails, and a failed check refuses nothing)
    for _, st in ipairs(stairs) do
        if stair_holds(st, stair.x, stair.y) then stair.shaft = st break end
    end
    local env = floor_env(floor, stair, floor.z, data, reserved, claims, nil)
    return env, claims, stair, stairs
end

local function other_starts(stair, z, group, stairs)
    local starts, seen = {}, {}
    if not group or group == 0 then return starts end
    for _, other in ipairs(stairs) do
        if (other.x ~= stair.x or other.y ~= stair.y) and z >= other.z_bottom and z <= other.z_top then
            for _, step in ipairs(other.steps or {{0, 0}}) do
                local dx, dy = xy(step)
                for i = -1, 1 do
                    for j = -1, 1 do
                        local x, y = other.x + dx + i - stair.x, other.y + dy + j - stair.y
                        if (i ~= 0 or j ~= 0) and math.max(math.abs(x), math.abs(y)) <= 60 then
                            seen[x] = seen[x] or {}
                            if not seen[x][y] and walk_group(stair.x + x, stair.y + y, z) == group then
                                seen[x][y] = true
                                starts[#starts + 1] = search_point(x, y)
                            end
                        end
                    end
                end
            end
        end
    end
    return starts
end

local function slot_tiles(floor, slot)
    local tiles = {}
    if slot.axial then
        local rect = slot.rect
        if not rect then return nil end
        for x = rect.x1 + 1, rect.x2 - 1 do
            for y = rect.y1 + 1, rect.y2 - 1 do
                tiles[#tiles + 1] = search_point(x, y)
            end
        end
    else
        local run
        for _, r in ipairs(floor.runs or {}) do if r.id == slot.run then run = r end end
        if not run then return nil end
        for u = slot.u, slot.u + slot.w - 1 do
            for depth = 3, 2 + slot.d do
                local v = depth * slot.side
                tiles[#tiles + 1] = search_point(run.ox + u * run.dx - v * run.dy, run.oy + u * run.dy + v * run.dx)
            end
        end
    end
    return tiles
end

local function meeting_rooms(floor, stair, data)
    local rooms, on_level = {}, nil
    for i, slot in ipairs(floor.slots or {}) do
        if not slot.dead then
            local tiles = slot_tiles(floor, slot)
            if tiles then rooms[#rooms + 1] = {id = i, kind = slot.kind, tiles = tiles} end
        end
    end
    for _, p in ipairs(data.list) do
        if p.z == floor.z and ROOM_PHASES[p.phase] and not p.floor and ROOM_KINDS[p.kind] and p.area then
            on_level = on_level or room_tiles(floor.z, data)
            local area, tiles = p.area, {}
            for x = area.x1, area.x2 do
                local column = on_level[x]
                if column then
                    for y = area.y1, area.y2 do
                        if column[y] then tiles[#tiles + 1] = search_point(x - stair.x, y - stair.y) end
                    end
                end
            end
            rooms[#rooms + 1] = {id = 'p' .. p.id, kind = p.kind, tiles = tiles}
        end
    end
    return rooms
end

local function begin_floor(links, job, floor, data, params)
    local env, claims, stair, stairs = context(floor, data)
    if not env then return nil, claims end
    local group = walk_group(stair.x, stair.y, floor.z)
    local starts = other_starts(stair, floor.z, group, stairs)
    local meeting_starts = {search_point(0, 0)}
    for _, point in ipairs(starts) do meeting_starts[#meeting_starts + 1] = point end
    local function pass(x, y)
        return group ~= nil and group ~= 0 and walk_group(stair.x + x, stair.y + y, floor.z) == group
    end
    local c = links.closed(pass, meeting_rooms(floor, stair, data), meeting_starts)
    local beds_lost, food_lost = #c.beds_lost, #c.food_lost
    local kinds = {}
    for _, k in ipairs(params.kinds) do kinds[k] = true end
    local opts = {
        kinds = kinds, first = params.first, guard = params.guard, starts = starts,
        long = params.long, shoulders = params.shoulders, least = params.least,
    }
    if not c.ok then opts.extra = {{gone = c.gone, reach = c.reach, n = beds_lost + food_lost}} end

    local loss = links.loss(floor, env.open, opts)
    local worst = 0
    for _, piece in ipairs(loss.weak) do worst = math.max(worst, piece.n) end
    local st = finder().begin(floor, env.open, opts, loss)
    job.weak[#job.weak + 1] = {
        floor = floor.id, z = floor.z, elevation = ez(floor.z), rooms = loss.rooms,
        weak = #loss.weak, worst = worst, meeting = c.ok, beds_lost = beds_lost, food_lost = food_lost,
    }
    return {env = env, claims = claims, stair = stair, st = st, index = 1}
end

local function can_dig(env, claims, tiles)
    for _, point in ipairs(tiles) do
        local x, y = xy(point)
        if env.blocked(x, y, x, y) then return false, 'the link meets reserved ground' end
    end
    return env.probe(tiles, claims, 'hall')
end

local function map_cells(tiles, stair, z, op)
    local cells = {}
    for i, point in ipairs(tiles) do
        local x, y = xy(point)
        cells[i] = {x = stair.x + x, y = stair.y + y, z = z, op = op}
    end
    return cells
end

local function try_candidate(work, floor, cand)
    local ok, why = can_dig(work.env, work.claims, cand.tiles)
    if not ok then return false, why or 'the link cannot be dug' end
    local cells = map_cells(cand.tiles, work.stair, floor.z, 'dig')
    local refusal = stage_refusal('hall link', cells, {dry_run = true, more_stairs = {work.stair.shaft}})
    if refusal then return false, refusal.error or 'the link cannot be staged', refusal.searching end
    return true
end

local function search(links, job, store, data, params, deadline)
    while job.i <= #job.floors do
        if os.clock() >= deadline then return false end
        local floor = find_floor(store, job.floors[job.i])
        if floor then
            if not job.work then
                local work, why = begin_floor(links, job, floor, data, params)
                if not work then return nil, why end
                job.work = work
            end
            local work = job.work
            while not work.candidates do
                if os.clock() >= deadline then return false end
                work.candidates = finder().step(work.st, 20)
            end
            while work.index <= math.min(6, #work.candidates) do
                if os.clock() >= deadline then return false end
                local cand = work.candidates[work.index]
                local ok, why, searching = try_candidate(work, floor, cand)
                if searching then return false end
                if ok then
                    job.best[#job.best + 1] = {floor = floor.id, z = floor.z, stair = work.stair, cand = cand}
                    break
                end
                why = tostring(why)
                job.refused[why] = (job.refused[why] or 0) + 1
                work.index = work.index + 1
            end
        end
        job.i, job.work = job.i + 1, nil
    end
    return os.clock() < deadline
end

local function refused_rows(refused)
    local rows = {}
    for why, n in pairs(refused) do rows[#rows + 1] = {why = why, n = n} end
    table.sort(rows, function(a, b)
        if a.n ~= b.n then return a.n > b.n end
        return a.why < b.why
    end)
    for i = #rows, 6, -1 do rows[i] = nil end
    return rows
end

local function best_link(job, first)
    table.sort(job.best, function(a, b)
        local af, bf = a.cand.kind == first, b.cand.kind == first
        if af ~= bf then return af end
        if a.cand.score ~= b.cand.score then return a.cand.score > b.cand.score end
        if a.z ~= b.z then return a.z > b.z end
        return a.floor < b.floor
    end)
    return job.best[1]
end

local function link_answer(choice, looked)
    local cand, stair, z = choice.cand, choice.stair, choice.z
    local x, y = xy(cand.tiles[1])
    local bridge_at
    if cand.bridge_at then
        local bx, by = xy(cand.bridge_at)
        bridge_at = {x = stair.x + bx, y = stair.y + by, z = z}
    end
    return {
        ok = true, kind = cand.kind, floor = choice.floor, z = z, elevation = ez(z), x = stair.x + x, y = stair.y + y,
        tiles = #cand.tiles, wide = cand.wide, length = cand.length, walk = cand.walk, saved = cand.saved, lost = cand.lost,
        score = cand.score, bridge = cand.bridge, bridge_at = bridge_at, bridge_dir = cand.bridge_dir, a = cand.a, b = cand.b,
        looked = looked,
    }
end

local function gallery_area(gallery)
    local first = gallery[1]
    local area = {x1 = first.x, y1 = first.y, x2 = first.x, y2 = first.y, z = first.z}
    for _, cell in ipairs(gallery) do
        area.x1, area.x2 = math.min(area.x1, cell.x), math.max(area.x2, cell.x)
        area.y1, area.y2 = math.min(area.y1, cell.y), math.max(area.y2, cell.y)
    end
    area.x1, area.y1, area.x2, area.y2 = area.x1 - 1, area.y1 - 1, area.x2 + 1, area.y2 + 1
    return area
end

local function undo_gallery(gallery)
    for _, cell in ipairs(gallery) do
        pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd' .. STAIR_WORK_PRI}}, cell.z, cell.x, cell.y, 'undo')
    end
end

local function commit_link(links, data, params, choice, answer)
    CACHE = {}
    local store, writable = load_floors()
    local floor = find_floor(store, choice.floor)
    if not floor or floor.z ~= choice.z or floor.stair.x ~= choice.stair.x or floor.stair.y ~= choice.stair.y then
        return ground_changed()
    end
    local cand = choice.cand
    local env, claims, stair = context(floor, data)
    if not env then return rejected(claims) end
    if not can_dig(env, claims, cand.tiles) then return ground_changed() end
    -- (the place may have been judged up to three days ago)
    local refusal = stage_refusal('hall link', map_cells(cand.tiles, stair, floor.z, 'dig'), {more_stairs = {stair.shaft}})
    if refusal then return refusal end
    if writable == false then return {ok = false, error = 'the floor record is not writable'} end

    local id, gallery = data.next_id, map_cells(cand.tiles, stair, floor.z)
    local link = links.record(floor, cand, id)
    local p = {
        id = id, kind = 'way_in', pocket = true, hall_link = {floor = floor.id, link = link.id, kind = cand.kind},
        phase = 'dig', params = {pri = STAIR_WORK_PRI}, z = floor.z, anchor = {x = stair.x, y = stair.y},
        stair = {x = stair.x, y = stair.y}, cells = {dig = {}}, gallery = gallery, area = gallery_area(gallery),
        summary = {hall_link = true, tiles = #gallery}, started = now_tick(), designated = #gallery,
    }
    local old_links, new_links = floor.links, {}
    for i, old in ipairs(old_links or {}) do new_links[i] = old end
    new_links[#new_links + 1] = link
    local marked, why = mark_stair_cells({}, gallery)
    if not marked then return rejected(why or 'could not mark the link between halls') end

    local index = #data.list + 1
    data.list[index], data.next_id = p, id + 1
    local called, saved, save_why = pcall(function()
        local ok, reason = save_projects(data, true)
        if not ok then return false, reason or 'could not save the link project' end
        floor.links = new_links
        ok, reason = save_floors(store)
        if not ok then return false, reason or 'could not save the floor link' end
        return true
    end)
    if not called or not saved then
        floor.links = old_links
        undo_gallery(gallery)
        data.list[index], data.next_id = nil, id
        local rolled_back, restored = pcall(save_projects, data, true)
        local message = tostring(called and save_why or saved)
        if not rolled_back or not restored then message = message .. '. Could not restore the project record' end
        return {ok = false, error = message}
    end

    pcall(stage_note, 'hall link', {
        need = params.reason ~= '' and params.reason or 'link between halls',
        ground = ('floor %s, %d tiles'):format(floor.id, #gallery), id = id, x = answer.x, y = answer.y, z = answer.z,
    })
    answer.project_id = id
    return answer
end

local function order_link(params, dry_run)
    local deadline = os.clock() + LINK_SECONDS
    local normalized, why = link_params(params)
    if not normalized then return rejected(why) end
    params = normalized

    local data = load_projects()
    for _, p in ipairs(open_projects(data)) do
        if p.phase == 'dig' and (p.hall_link or p.stair_work) then      -- (a stair or a hall at work changes the ground this is judged on)
            local answer = rejected(p.hall_link and 'a link between halls is being dug already' or 'a stair or a hall is being worked on already')
            answer.waiting = true
            return answer
        end
    end
    local store, writable = load_floors()
    if sync_links(store, data) and not dry_run then
        if writable == false then return {ok = false, error = 'the floor record is not writable'} end
        local saved, save_why = save_floors(store)
        if not saved then return {ok = false, error = save_why or 'could not save the floor links'} end
    end

    local key = table.concat({
        table.concat(params.kinds, ','), params.first or '', tostring(params.guard),
        tostring(params.long), tostring(params.shoulders), tostring(params.least), params.reason,
    }, '|')
    local now = now_tick()
    if not JOB or key ~= JOB.key or now < JOB.at or now - JOB.at > 28 * 1200 then      -- (new projects don't end a search: see ai-builder-stairs-second)
        JOB = {key = key, at = now, floors = eligible_floors(store, data), i = 1, best = {}, weak = {}, refused = {}}
        WEAK = JOB.weak
    end

    local links = reqscript('ai-floorlinks')
    local searched, refusal = search(links, JOB, store, data, params, deadline)
    if refusal then
        JOB = nil
        return rejected(refusal)
    end
    if not searched then return timed_out() end
    local choice, looked = best_link(JOB, params.first), #JOB.floors
    if not choice then
        local answer = rejected('no place where a link between halls is worth its digging')
        answer.none, answer.refused, answer.floors = true, refused_rows(JOB.refused), looked
        JOB = nil
        return answer
    end
    local answer = link_answer(choice, looked)
    if dry_run then return answer end
    JOB = nil
    return commit_link(links, data, params, choice, answer)
end

function hall_link(params, dry_run)
    local ok, answer = pcall(function()
        OFFSET = elevation_offset()
        CACHE = {}
        return order_link(params, dry_run == true)
    end)
    CACHE = nil
    if not ok then
        JOB = nil
        answer = {ok = false, error = tostring(answer)}
    end
    if dry_run ~= true then
        local have_tick, tick = pcall(now_tick)
        LAST = {tick = have_tick and tick or nil, ok = answer.ok, error = answer.error, kind = answer.kind}
    end
    return answer
end

function hall_link_ended(p)
    local ok, state = pcall(function()
        OFFSET = elevation_offset()
        CACHE = {}
        if not p or not p.hall_link then return nil end
        local store, writable = load_floors()
        if writable == false then return nil end
        local floor = find_floor(store, p.hall_link.floor)
        if not floor then return nil end
        for i, link in ipairs(floor.links or {}) do
            if link.id == p.hall_link.link then
                local result = end_link(floor, i)
                if result and save_floors(store) then return result end
                return nil
            end
        end
    end)
    CACHE = nil
    if ok then return state end
end

local function report_links()
    local report = {list = {}, open = 0, marked = 0, weak = {}, last = LAST}
    for i = 1, math.min(20, #WEAK) do report.weak[i] = WEAK[i] end
    local store, digging = load_floors(), {}
    for _, p in ipairs(load_projects().list) do if p.phase == 'dig' then digging[p.id] = true end end
    for _, floor in ipairs(store.floors or {}) do
        for _, link in ipairs(floor.links or {}) do
            local state, tiles = link.state, link.tiles or {}
            if state == 'marked' and #tiles > 0 then
                local all_dug = true
                for _, point in ipairs(tiles) do
                    local tile = tile_on_floor(floor, point)
                    if not tile or not LINK_WALK[tile.shape] then
                        all_dug = false
                        break
                    end
                end
                -- (its project ended without a word: counted no more, the next order clears it)
                if all_dug then state = 'open' elseif not digging[link.pid] then state = 'ended' end
            end
            if state == 'open' or state == 'marked' then report[state] = report[state] + 1 end
            if #report.list < 40 then
                report.list[#report.list + 1] = {
                    id = link.id, floor = floor.id, elevation = ez(floor.z), a = link.a, b = link.b,
                    tiles = #tiles, wide = link.wide, state = state, bridge = link.bridge,
                }
            end
        end
    end
    return report
end

function hall_links_report()
    local ok, report = pcall(function()
        OFFSET = elevation_offset()
        CACHE = {}
        return report_links()
    end)
    CACHE = nil
    if ok then return report end
    return {list = {}, open = 0, marked = 0, weak = {}, last = LAST}
end

function hall_links_forget()
    pcall(function() OFFSET = elevation_offset() end)
    JOB, WEAK, LAST = nil, {}, nil
end
