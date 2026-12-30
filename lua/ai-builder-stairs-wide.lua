-- ai-builder-stairs-wide: (0.120, package 2b) a new fort's main stair planned three wide: the rock of its side steps kept, and
-- cut later from the one-tile stair dug at founding.
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment.

if not PART_VERSIONS then qerror('ai-builder-stairs-wide is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-stairs-wide'] = '0.110.0'   -- bumped with BRIDGE_VERSION

WIDE_BELOW = 3
WIDE_MIN = 4
WIDE_SECONDS = 0.5
STAIR_WORK_PRI = '4'

local function integer(value)
    return type(value) == 'number' and math.tointeger(value) or nil
end

local function stair_search(fn, ...)
    CACHE = {}
    local ok, result, why = pcall(fn, ...)
    CACHE = nil
    return ok, result, why
end

local function planned_shaft(S, main_only, x, y, look)
    local rec, status
    if look then rec = S.peek() else rec, status = S.load() end
    if status == 'newer' or type(rec) ~= 'table' or type(rec.list) ~= 'table' then return nil end
    for _, s in ipairs(rec.list) do
        if (s.state == 'marked' or s.state == 'open') and type(s.plan) == 'table' and integer(s.wide_top)
                and (not main_only or s.role == 'main') and (x == nil or (s.x == x and s.y == y)) then
            return s, rec
        end
    end
    return nil
end

function stair_plan(x, y)
    if not (integer(x) and integer(y)) then return nil end
    local ok, plan = pcall(function()
        local s = planned_shaft(shafts(), false, x, y, true)
        if s then return {id = s.id, steps = s.plan, top = s.wide_top} end
    end)
    if ok then return plan end
    return nil
end

local function level_steps(stair, z)
    if type(stair) ~= 'table' or not (integer(stair.x) and integer(stair.y)
            and integer(stair.z_top) and integer(stair.z_bottom) and integer(z))
            or stair.z_top < stair.z_bottom or (stair.steps ~= nil and type(stair.steps) ~= 'table') then
        return nil
    end

    local S = shafts()
    local steps = {}
    local plan = stair_plan(stair.x, stair.y)
    if plan and z <= plan.top then
        for _, step in ipairs(plan.steps) do steps[#steps + 1] = step end
    end
    for _, step in ipairs(S.steps_of(stair)) do
        local dx, dy = step[1], step[2]
        if dx ~= 0 or dy ~= 0 then
            local x, y = stair.x + dx, stair.y + dy
            if stair_shape(x, y, z) or (z < stair.z_bottom and stair_shape(x, y, stair.z_bottom)) then
                steps[#steps + 1] = step
            end
        end
    end
    local out = S.steps_of({steps = steps})
    if #out > 1 then return out end
    return nil
end

function steps_on(stair, z)
    local ok, steps = pcall(level_steps, stair, z)
    if ok then return steps end
    return nil
end

local function founding_obstruction(why, x, y, z)
    return ('%s at x%d y%d, elevation %d'):format(why, x, y, ez(z))
end

local function founding_level(x, y, z, row, deadline)
    for _, step in ipairs(row) do
        local sx, sy = x + step[1], y + step[2]
        for dy = -1, 1 do
            for dx = -1, 1 do
                if os.clock() >= deadline then return nil, 'out of time' end
                local nx, ny = sx + dx, sy + dy
                if nx ~= x or ny ~= y then
                    local ok, why = natural_wall(info(nx, ny, z))
                    if not ok then return false, founding_obstruction(why or 'not natural rock', nx, ny, z) end
                end
            end
        end
        local above = info(sx, sy, z + 1)
        if above and (above.aquifer or above.liquid) then
            return false, founding_obstruction('liquid or aquifer above the step', sx, sy, z)
        end
        local why = dig_forbidden(sx, sy, z)
        if why then return false, founding_obstruction(why, sx, sy, z) end
    end
    return true
end

local function founding_width(x, y, z, depth, deadline)
    if not (integer(x) and integer(y) and integer(z) and integer(depth)) or z < 2 or depth < 1 then
        return nil, 'invalid stair head or depth'
    end
    OFFSET = elevation_offset()
    -- (rock right under the soil: still far enough down for the first levels)
    local top, bottom = z - 2, math.max(1, math.min(z - depth - WIDE_BELOW, z - 1 - WIDE_MIN - WIDE_BELOW))
    local best, best_why
    for _, row in ipairs({{{-1, 0}, {1, 0}}, {{0, -1}, {0, 1}}}) do
        local levels, why = 0, nil
        for zz = top, bottom, -1 do
            local sound, blocked = founding_level(x, y, zz, row, deadline)
            if sound == nil then return nil, blocked end
            if not sound then
                why = blocked
                break
            end
            levels = levels + 1
        end
        local candidate = {steps = {{0, 0}, row[1], row[2]}, top = top, levels = levels}
        if not best or levels > best.levels then
            best, best_why = candidate, why
        elseif levels >= WIDE_MIN and levels == best.levels then
            local saved = site_get('ai-overseer/found_seed')
            local seed = type(saved) == 'table' and math.tointeger(tonumber(saved.seed)) or 1
            local p = 65521
            local hash = ((seed % p) * 109 + (x % p) * 251 + (y % p) * 509) % p
            if hash % 2 == 1 then best = candidate end
        end
    end
    if best.levels >= WIDE_MIN then return best end
    return nil, best_why or ('only %d levels in the search down to elevation %d'):format(best.levels, ez(bottom))
end

function wide_founding(x, y, z, depth)
    local deadline = os.clock() + WIDE_SECONDS
    local ok, plan, why = stair_search(founding_width, x, y, z, depth, deadline)
    if os.clock() >= deadline then return nil, 'out of time' end
    if not ok then return nil, 'the wide stair could not be surveyed' end
    if plan then return plan end
    return nil, why
end

local function anchor_run(s)
    for z = s.z_top, s.z_bottom, -1 do
        if stair_shape(s.x, s.y, z) then return stair_run(s.x, s.y, z) end
    end
    return nil
end

local function side_neighbour_hazard(t)
    if not t then return nil end
    if t.liquid then return 'liquid beside the step' end
    if t.aquifer then return 'an aquifer beside the step' end
    if t.outside then return 'outside space beside the step' end
    if t.feature then return 'a cavern beside the step' end
    return nil
end

local function side_cell(x, y, z, hi, lo, columns, jobs)
    local t = info(x, y, z)
    if t and t.designated or dig_job(jobs[x .. ',' .. y .. ',' .. z]) then return 'waiting' end      -- (DF takes the mark off as a dwarf digs)

    local shape = stair_shape(x, y, z)
    local key = z == hi and 'j' or z == lo and 'u' or 'i'
    if shape == 'STAIR_UP' and z > lo then
        key = 'i'
    elseif shape == 'STAIR_DOWN' and z < hi then
        return nil, 'a down-only stair breaks the column'
    elseif shape then
        return 'standing'
    else
        local rock, why = natural_wall(t)
        if not rock then return nil, why or 'not natural rock' end
    end

    local why = dig_forbidden(x, y, z)
    if why then return nil, why end
    local above = info(x, y, z + 1)
    if above and (above.aquifer or above.liquid) then return nil, 'liquid or aquifer above the step' end
    for dy = -1, 1 do
        for dx = -1, 1 do
            local nx, ny = x + dx, y + dy
            if not (columns[nx] and columns[nx][ny]) then
                why = side_neighbour_hazard(info(nx, ny, z))
                if why then return nil, why end
            end
        end
    end
    local below = info(x, y, z - 1)
    if below and below.feature then return nil, 'a cavern below the step' end
    if below and below.liquid then return nil, 'liquid below the step' end
    return 'cut', key
end

local function side_work_due()
    local s = planned_shaft(shafts(), true)
    if not s then return nil end
    local run_top, lo = anchor_run(s)
    if not (integer(run_top) and integer(lo)) then return nil end
    local hi = math.min(s.wide_top, run_top - 2)
    -- one step goes on through a cavern (ai-descent, walled round one tile): the side steps end where that way begins
    local cross = site_get('ai-overseer/descent')
    if type(cross) == 'table' and cross.x == s.x and cross.y == s.y and integer(cross.z_start) then lo = math.max(lo, cross.z_start) end
    local out = {id = s.id, x = s.x, y = s.y, plan = s.plan, top = hi, bottom = lo, cells = {}, under_way = 0, done = 0}

    local okj, jobs = pcall(job_tiles)
    if not okj or type(jobs) ~= 'table' then jobs = {} end
    local columns = {[s.x] = {[s.y] = true}}
    for _, step in ipairs(s.plan) do
        local x, y = s.x + step[1], s.y + step[2]
        columns[x] = columns[x] or {}
        columns[x][y] = true
    end

    for _, step in ipairs(s.plan) do
        if step[1] ~= 0 or step[2] ~= 0 then
            local x, y = s.x + step[1], s.y + step[2]
            local cells, levels, waiting = {}, 0, 0
            for z = hi, lo, -1 do
                local status, key = side_cell(x, y, z, hi, lo, columns, jobs)
                if not status then
                    if not out.stopped or z > out.stopped.z then out.stopped = {z = z, why = key} end
                    local last = cells[#cells]
                    if last and last.z == z + 1 then
                        -- A step that already goes up can stay as the new foot.
                        if stair_shape(x, y, last.z) == 'STAIR_UP' then
                            cells[#cells] = nil
                        else
                            last.key = 'u'
                        end
                    end
                    break
                end
                levels = levels + 1
                if status == 'waiting' then waiting = waiting + 1 end
                if status == 'cut' then cells[#cells + 1] = {x = x, y = y, z = z, key = key} end
            end
            out.under_way = out.under_way + waiting
            if levels > 0 and levels == hi - lo + 1 and waiting == 0 and #cells == 0 then out.done = out.done + 1 end
            if levels >= 2 then
                for _, cell in ipairs(cells) do out.cells[#out.cells + 1] = cell end
            end
        end
    end
    table.sort(out.cells, function(a, b)
        if a.z ~= b.z then return a.z > b.z end
        if a.y ~= b.y then return a.y < b.y end
        return a.x < b.x
    end)
    return out
end

function sides_due()
    local ok, due = stair_search(side_work_due)
    if ok then return due end
    return nil
end

local STAIR_DIG_KEYS = {j = true, i = true, u = true, d = true}

local function stair_marks(cells, gallery)
    if gallery == nil then gallery = {} end
    if type(cells) ~= 'table' or type(gallery) ~= 'table' then return nil end
    local marks = {}
    for kind, group in ipairs({cells, gallery}) do
        for _, c in ipairs(group) do
            if type(c) ~= 'table' or not (integer(c.x) and integer(c.y) and integer(c.z)) then return nil end
            local key = kind == 2 and 'd' or c.key
            if not STAIR_DIG_KEYS[key] then return nil end
            marks[#marks + 1] = {x = c.x, y = c.y, z = c.z, text = key .. STAIR_WORK_PRI}
        end
    end
    return marks
end

local function stair_project_data(data)
    if type(data) ~= 'table' or type(data.list) ~= 'table' then return nil end
    local id = integer(data.next_id)
    if id and id >= 1 and id < math.maxinteger then return id end
    return nil
end

local function append_stair_project(data, what, z, x, y, cells, gallery, extra)
    local id = stair_project_data(data)
    if not id or (what ~= 'sides' and what ~= 'second' and what ~= 'hall') or not (integer(z) and integer(x) and integer(y))
            or (extra ~= nil and type(extra) ~= 'table') then
        return nil
    end
    local marks = stair_marks(cells, gallery)
    if not marks then return nil end

    local project = {
        id = id, kind = 'way_in', pocket = true, stair_work = what, phase = 'dig', params = {pri = STAIR_WORK_PRI},
        z = z, anchor = {x = x, y = y}, stair = {x = x, y = y}, cells = {dig = {}},
        shaft_stairs = cells, gallery = gallery or {}, summary = {stair_work = what, tiles = #marks},
        started = now_tick(), designated = #marks,
    }
    for key, value in pairs(extra or {}) do project[key] = value end
    data.list[#data.list + 1] = project
    data.next_id = id + 1
    return project
end

function stair_project(data, what, z, x, y, cells, gallery, extra)
    local ok, project = pcall(append_stair_project, data, what, z, x, y, cells, gallery, extra)
    if ok then return project end
    return nil
end

local function open_stair_project(data)
    if type(data) ~= 'table' or type(data.list) ~= 'table' then return nil end
    for _, project in ipairs(data.list) do
        if type(project) == 'table' and (project.stair_work or project.hall_link) and project.phase == 'dig' then return project end
    end
    return nil
end

function stair_work_open(data)
    local ok, project = pcall(open_stair_project, data)
    if ok then return project end
    return nil
end

local function apply_stair_mark(mark, command, dry_run)
    return quickfort_apply('dig', {{x = 0, y = 0, text = mark.text}}, mark.z, mark.x, mark.y, command, dry_run)
end

local function count_stair_mark(mark, dry_run)
    return stat(apply_stair_mark(mark, 'run', dry_run), 'dig_designated')
end

local function undo_stair_marks(marks, last)
    for i = last, 1, -1 do pcall(apply_stair_mark, marks[i], 'undo', false) end
end

local function mark_stair_work(cells, gallery)
    local marks = stair_marks(cells, gallery)
    if not marks then return false, 'invalid staircase cells' end
    OFFSET = elevation_offset()
    for _, mark in ipairs(marks) do
        local ok, n = pcall(count_stair_mark, mark, true)
        if not ok or n ~= 1 then
            return false, ('the game would not dig the staircase at elevation %d'):format(ez(mark.z))
        end
    end
    for i, mark in ipairs(marks) do
        local ok, n = pcall(count_stair_mark, mark, false)
        if not ok or n ~= 1 then
            -- A thrown call may already have placed its mark.
            local last = i - 1
            if not ok or (type(n) == 'number' and n > 0) then last = i end
            undo_stair_marks(marks, last)
            return false, ('the game refused a staircase mark at elevation %d'):format(ez(mark.z))
        end
    end
    return true
end

function mark_stair_cells(cells, gallery)
    local ok, marked, why = pcall(mark_stair_work, cells, gallery)
    if ok then return marked, why end
    return false, 'the staircase marks could not be prepared'
end

local function do_stair_sides(dry_run)
    OFFSET = elevation_offset()
    if dry_run ~= nil and type(dry_run) ~= 'boolean' then
        return {ok = false, rejected = true, error = 'dry_run must be a boolean'}
    end
    local data = load_projects()
    if stair_work_open(data) then
        return {ok = false, rejected = true, error = 'a staircase is being worked on already', waiting = true}
    end
    local due = sides_due()
    if not due then return {ok = false, rejected = true, error = 'the main staircase was not planned wide'} end
    if #due.cells == 0 then
        return {ok = false, rejected = true, error = 'nothing of the side steps is left to dig',
                done = due.done == #due.plan - 1 or nil, waiting = due.under_way > 0 or nil}
    end

    local levels, last_z = 0, nil
    for _, cell in ipairs(due.cells) do
        if cell.z ~= last_z then levels, last_z = levels + 1, cell.z end
    end
    local result = {ok = true, tiles = #due.cells, levels = levels, x = due.x, y = due.y}
    if dry_run then
        result.dry_run = true
        return result
    end

    local next_id = stair_project_data(data)
    if not next_id then return {ok = false, error = 'the staircase project list is invalid'} end
    if due.stopped then result.stopped = ('%s at elevation %d'):format(due.stopped.why, ez(due.stopped.z)) end
    local gallery = {}
    local marks = stair_marks(due.cells, gallery)
    local old_count = #data.list
    local marked, why = mark_stair_cells(due.cells, gallery)
    if not marked then return {ok = false, error = why} end

    local project = stair_project(data, 'sides', due.top, due.x, due.y, due.cells, gallery, nil)
    local saved, answer = false, nil
    if project then saved, answer = pcall(save_projects, data) end
    if not saved or not answer then
        undo_stair_marks(marks, #marks)
        data.list[old_count + 1] = nil
        data.next_id = next_id
        return {ok = false, error = 'the staircase project could not be saved'}
    end
    result.project_id = project.id
    return result
end

function stair_sides(dry_run)
    local ok, result = pcall(do_stair_sides, dry_run)
    if ok then return result end
    return {ok = false, error = 'the side steps could not be prepared'}
end

local function record_finished_sides(x, y)
    local S = shafts()
    local s, rec = planned_shaft(S, true, x, y)
    if not s then return nil end
    local top, bottom = anchor_run(s)
    if not (integer(top) and integer(bottom)) then return nil end

    local steps = {{0, 0}}
    for _, step in ipairs(s.plan) do
        if step[1] ~= 0 or step[2] ~= 0 then
            local sx, sy = x + step[1], y + step[2]
            for z = s.wide_top, bottom, -1 do
                if stair_shape(sx, sy, z) then
                    local hi, lo = stair_run(sx, sy, z)
                    if integer(hi) and integer(lo) and hi > lo then
                        steps[#steps + 1] = step
                        break
                    end
                end
            end
        end
    end
    local shaft = S.put(rec, {x = x, y = y, z_top = top, z_bottom = bottom, steps = steps, state = 'open', role = 'main'})
    if shaft and S.save(rec) then return #shaft.steps end
    return nil
end

function sides_done(x, y)
    if not (integer(x) and integer(y)) then return nil end
    local ok, count = stair_search(record_finished_sides, x, y)
    if ok then return count end
    return nil
end

-- What a stair work's project wants next (next_step, ai-builder-projects-progress): 'finish', 'cancel', or false to wait.
-- A few steps the rock would not give don't undo the rest: what serves is kept, a second staircase that joins too little is not.
function stair_work_step(p, r)
    local d = r.dig
    if not d or d.total == 0 then return false end
    if d.dug == d.total then return 'finish' end
    local missing = d.stuck + (p.unmark_tried and d.marked or 0)
    if missing == 0 or d.dug + d.stuck + d.marked < d.total then return false end
    if p.stair_work == 'second' then
        local n, whole = second_reached(p)
        return n and n >= 2 and whole and 'finish' or 'cancel'
    end
    return d.dug > 0 and 'finish' or 'cancel'
end

-- Its record once it ended, dug or given up.
function stair_work_ended(p)
    if p.stair_work == 'hall' then return hall_work_ended(p) end      -- (p6)
    if p.stair_work == 'second' then return second_done(p) end
    return sides_done(p.stair.x, p.stair.y)
end

-- What stands beside the main stair's steps, on the levels where its landing is dug: a statue or a door there is a neck that no
-- wider stair mends. How many tiles, and the first few {x, y, z}. (The surface and the level under it are the gate's.)
function landing_blocks(stair)
    local own, n, out = {}, 0, {}
    local steps = shafts().steps_of(stair)
    for _, s in ipairs(steps) do own[s[1] .. ',' .. s[2]] = true end
    for z = stair.z_top - 2, stair.z_bottom, -1 do
        local seen = {}
        for _, s in ipairs(steps) do
            for dx = s[1] - 1, s[1] + 1 do
                for dy = s[2] - 1, s[2] + 1 do
                    local k = dx .. ',' .. dy
                    if not own[k] and not seen[k] then
                        seen[k] = true
                        local t = tile_info(stair.x + dx, stair.y + dy, z)
                        if t and t.shape == 'FLOOR' and t.building then
                            n = n + 1
                            if #out < 5 then table.insert(out, {x = stair.x + dx, y = stair.y + dy, z = z}) end
                        end
                    end
                end
            end
        end
    end
    return n, out
end
