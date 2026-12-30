-- ai-builder-halls-wide: dig the shoulders of three-wide halls and the outer rings of garden courts, one piece at a time.
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment.

if not PART_VERSIONS then qerror('ai-builder-halls-wide is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-halls-wide'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local HALL_SECONDS = 0.4
local HALL_REPORT_TICKS = 1200
local HALL_FORM_OPTIONS = {most = 12, pillar = 4}
local hall_report

local function copy_record(value, seen)
    if type(value) ~= 'table' then return value end
    seen = seen or {}
    if seen[value] then return seen[value] end
    local copy = {}
    seen[value] = copy
    for key, item in pairs(value) do
        copy[copy_record(key, seen)] = copy_record(item, seen)
    end
    return copy
end

local function hall_piece(work)
    return {run = work.run, what = work.what, to = work.to}
end

local function hall_reservations(data)
    local reserved = {}
    for _, p in ipairs(data.list) do
        if p.phase ~= 'done' and p.phase ~= 'cancelled' and type(p.area) == 'table' then
            reserved[#reserved + 1] = p.area
        end
    end
    for _, area in ipairs(refused_sites()) do
        reserved[#reserved + 1] = area
    end
    add_work_boxes(reserved)
    return reserved
end

local function uncut_hall_tiles(tiles, stair, z, jobs, deadline)
    local uncut, waiting = {}, 0
    for _, cell in ipairs(tiles) do
        if os.clock() >= deadline then return nil end
        local x, y = stair.x + cell.x, stair.y + cell.y
        local t = tile_info(x, y, z)
        if not t or t.shape == 'WALL' then
            local key = x .. ',' .. y .. ',' .. z
            if t and (t.designated or dig_job(jobs[key])) then
                waiting = waiting + 1
            else
                uncut[#uncut + 1] = cell
            end
        end
    end
    return uncut, waiting
end

local function probe_hall_tiles(env, known, tiles, deadline)
    if env.probe(tiles, known, 'hall') then return tiles end
    local safe, why, held = {}, nil, false
    for _, cell in ipairs(tiles) do
        if os.clock() >= deadline then return nil end
        local ok, reason = env.probe({cell}, known, 'hall')
        if ok then
            safe[#safe + 1] = cell
        else
            why = why or reason
            if tostring(reason):find('^overlaps') then held = true end
        end
    end
    return safe, why, held
end

local function floor_hall_work(floor, HF, FP, data, reserved, jobs, deadline)
    local trial, skipped = copy_record(floor), {}
    local stair, z = floor.stair, floor.z
    local env, known
    while true do
        if os.clock() >= deadline then return nil end
        local work = HF.work(trial, HALL_FORM_OPTIONS)
        if not work then return nil end
        local uncut, waiting = uncut_hall_tiles(work.tiles, stair, z, jobs, deadline)
        if not uncut then return nil end
        if #uncut > 0 then
            if not env then
                known = FP.claims(floor)
                env = floor_env(floor, stair, z, data, reserved, known, deadline)
            end
            if os.clock() >= deadline then return nil end
            local safe, why, held = probe_hall_tiles(env, known, uncut, deadline)
            if not safe or os.clock() >= deadline then return nil end
            if #safe == 0 and held then return nil end      -- (an open project's ground: asked again when it is done)
            if #safe > 0 then
                local tiles = {}
                for _, cell in ipairs(safe) do
                    tiles[#tiles + 1] = {x = stair.x + cell.x, y = stair.y + cell.y, z = z}
                end
                return {
                    floor = floor.id, z = z, x = stair.x, y = stair.y, run = work.run, what = work.what,
                    from = work.from, to = work.to, tiles = tiles, left = #uncut - #safe, waiting = waiting,
                    why = why, skipped = skipped,
                }
            end
        end
        if waiting > 0 or os.clock() >= deadline then return nil end
        local piece = hall_piece(work)
        if not HF.widened(trial, piece) then return nil end
        skipped[#skipped + 1] = piece
    end
    return nil
end

local function find_hall_work(only, data)
    local deadline = os.clock() + HALL_SECONDS
    OFFSET = elevation_offset()
    local store = load_floors()
    data = data or load_projects()
    local HF, FP = reqscript('ai-hallforms'), reqscript('ai-floorplan')
    local reserved, jobs = hall_reservations(data), job_tiles()
    for _, floor in ipairs(store.floors) do
        if os.clock() >= deadline then return nil, 'out of time' end
        if only == nil or floor.id == only then
            local work = floor_hall_work(floor, HF, FP, data, reserved, jobs, deadline)
            if os.clock() >= deadline then return nil, 'out of time' end
            if work then return work end
        end
    end
    if os.clock() >= deadline then return nil, 'out of time' end
    return nil, 'no hall is left to widen'
end

function halls_wide_due(only)
    local ok, work, why = pcall(find_hall_work, only)
    if ok then return work, why end
    return nil, 'the hall could not be surveyed'
end

local function undo_hall_marks(tiles)
    for i = #tiles, 1, -1 do
        local tile = tiles[i]
        pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd4'}}, tile.z, tile.x, tile.y, 'undo', false)
    end
end

local function do_widen_hall(a, dry_run)
    local data = load_projects()
    if stair_work_open(data) then
        return {ok = false, rejected = true, waiting = true, error = 'a stair or a hall is being worked on already'}
    end
    local only = a and a.floor
    if only ~= nil and (type(only) ~= 'number' or not math.tointeger(only) or only < 1) then
        return {ok = false, rejected = true, error = 'widen_hall: floor must be a whole number'}
    end
    local work, why = find_hall_work(only, data)
    if not work then return {ok = false, rejected = true, error = why} end

    dry_run = dry_run == true
    local dig = {}
    for _, tile in ipairs(work.tiles) do
        dig[#dig + 1] = {x = tile.x - work.x, y = tile.y - work.y, text = 'd'}
    end
    local cells = stage_cells({}, dig, work.z, work.x, work.y)
    local refused = stage_refusal('widen_hall', cells, {dry_run = dry_run, proved = {WATER = true}, area = nil})
    if refused then return refused end

    local answer = {
        ok = true, tiles = #work.tiles, floor = work.floor, run = work.run, what = work.what,
        from = work.from, to = work.to, elevation = ez(work.z), left = work.left,
    }
    if dry_run then
        answer.dry_run = true
        return answer
    end

    local list, next_id = data.list, data.next_id
    local count = #list
    local record = hall_piece(work)
    record.floor, record.skipped = work.floor, work.skipped

    local marked, mark_error = mark_stair_cells({}, work.tiles)
    if not marked then return {ok = false, error = mark_error} end

    local ok, project = pcall(function()
        local p = stair_project(data, 'hall', work.z, work.x, work.y, {}, work.tiles, {hall_work = record})
        if p and save_projects(data) then return p end
    end)
    if not ok or not project then
        undo_hall_marks(work.tiles)
        for i = #list, count + 1, -1 do list[i] = nil end
        data.list, data.next_id = list, next_id
        return {ok = false, error = 'the hall work could not be saved'}
    end
    answer.project_id = project.id
    return answer
end

function widen_hall(a, dry_run)
    hall_report = nil
    local ok, answer = pcall(do_widen_hall, a, dry_run)
    if ok then return answer end
    return {ok = false, error = 'the hall could not be widened'}
end

local function update_hall_floor(HF, floor, work, gallery, id)
    local run
    for _, r in ipairs(floor.runs) do if r.id == work.run then run = r end end
    if not run then return false end
    if run.wide_id == id then return true end      -- (told twice of one project)
    for _, piece in ipairs(work.skipped or {}) do
        if not HF.widened(floor, piece) then return false end
        for _, r in ipairs(floor.runs) do if r.id == piece.run then r.wide_tries, r.wide_id = nil, nil end end
    end
    for _, tile in ipairs(gallery) do
        local t = tile_info(tile.x, tile.y, tile.z)
        if t and t.shape ~= 'WALL' then
            run.wide_tries, run.wide_id = nil, nil
            return HF.widened(floor, hall_piece(work))
        end
    end
    run.wide_tries, run.wide_id = (run.wide_tries or 0) + 1, id
    if run.wide_tries < 2 then return true end
    run.wide_tries = nil
    return HF.widened(floor, hall_piece(work))
end

local function record_hall_end(p)
    OFFSET = elevation_offset()
    local store, writable = load_floors()
    if not writable or not store then return false end
    local work = p.hall_work
    for i, floor in ipairs(store.floors) do
        if floor.id == work.floor then
            local updated = copy_record(floor)
            if not update_hall_floor(reqscript('ai-hallforms'), updated, work, p.gallery, p.id) then return false end
            store.floors[i] = updated
            local ok, saved = pcall(save_floors, store)
            if ok and saved then return true end
            store.floors[i] = floor
            return false
        end
    end
    return false
end

function hall_work_ended(p)
    hall_report = nil
    local ok, saved = pcall(record_hall_end, p)
    return ok and saved == true
end

local function make_hall_row()
    local tick = now_tick()
    if hall_report and (tick < hall_report.seen or tick - hall_report.at >= HALL_REPORT_TICKS) then
        hall_report = nil
    end

    local data = load_projects()
    local project = stair_work_open(data)
    if not hall_report then
        local work, why = find_hall_work(nil, data)
        local row = {due = 0, why = why}
        if work then
            row = {
                due = #work.tiles, floor = work.floor, run = work.run, what = work.what,
                elevation = ez(work.z), waiting = work.waiting,
            }
        end
        hall_report = {at = tick, row = row}
    end
    hall_report.seen = tick
    local row = {}
    for key, value in pairs(hall_report.row) do row[key] = value end
    if project and project.stair_work == 'hall' then row.under_way = true end
    return row
end

function halls_wide_row()
    local ok, row = pcall(make_hall_row)
    if ok then return row end
    return {due = 0}
end
