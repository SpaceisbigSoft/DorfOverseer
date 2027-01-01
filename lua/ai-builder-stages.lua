-- ai-builder-stages: (0.120, package 1) each stage of a cut judged (ai-stages) before it is ordered, a dug level looked at
-- before it is furnished, and both written into the works' book (ai-stages-book).
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment.

if not PART_VERSIONS then qerror('ai-builder-stages is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-stages'] = '0.110.0'   -- bumped with BRIDGE_VERSION

STAGES_KEY = 'ai-overseer/stages'
STAGE_READS = 120000
STAGE_SECONDS = 0.4
STAGE_KEEP = 1200
HANDOVER_HOLD = 28 * 1200

local searches = {}
local last, refusals = nil, 0

local function attempt(fn, ...)
    local ok, value = pcall(fn, ...)
    if ok then return value end
end

function stages_state()
    local state = attempt(site_get, STAGES_KEY)
    return type(state) == 'table' and state or {}
end

function stages_on(which)
    return stages_state()[which .. '_off'] ~= true
end

function stage_stairs(more)
    local stairs, recorded = {}, {}
    local module = attempt(shafts)
    local record = module and attempt(module.load)
    for _, s in ipairs(record and record.list or {}) do
        if s.state == 'marked' or s.state == 'open' then
            local steps = attempt(module.steps_of, s)
            if steps then
                stairs[#stairs + 1] = {
                    x = s.x, y = s.y, z_top = s.z_top, z_bottom = s.z_bottom, steps = steps,
                }
                recorded[s.x .. ',' .. s.y] = true
            end
        end
    end
    -- (the caller names the stair it digs from: the search over the map is for those who don't)
    for _, s in ipairs(#(more or {}) == 0 and attempt(find_stairs, 5) or {}) do
        if not recorded[s.x .. ',' .. s.y] then
            stairs[#stairs + 1] = s
        end
    end
    for _, s in ipairs(more or {}) do
        stairs[#stairs + 1] = s
    end
    return stairs
end

local function project_start(area, z)
    if not area then return end
    z = area.z or z
    local cx, cy = (area.x1 + area.x2) // 2, (area.y1 + area.y2) // 2
    local radius = math.max(cx - area.x1, area.x2 - cx) + math.max(cy - area.y1, area.y2 - cy)
    local reads = 0
    for distance = 0, radius do
        for y = math.max(area.y1, cy - distance), math.min(area.y2, cy + distance) do
            local dx = distance - math.abs(y - cy)
            for x = cx - dx, cx + dx, math.max(1, 2 * dx) do
                if x >= area.x1 and x <= area.x2 then
                    reads = reads + 1
                    local group = attempt(walk_group, x, y, z)
                    if group and group ~= 0 then return {x = x, y = y, z = z} end
                    if reads == 25 then return end
                end
            end
        end
    end
end

function stage_starts()
    local starts = {}
    for i, pos in ipairs(attempt(citizen_positions) or {}) do
        if i > 200 then break end
        starts[#starts + 1] = pos
    end
    local data = attempt(projects_read_only)
    local projects = 0
    for _, p in ipairs(data and data.list or {}) do
        if p.phase == 'furnish' or p.phase == 'decorate' or p.phase == 'done' then
            projects = projects + 1
            local pos = attempt(project_start, p.area, p.z)
            if pos then starts[#starts + 1] = pos end
            if projects == 150 then break end
        end
    end
    return starts
end

local function signature(kind, cells)
    local x, y, z, xy = 0, 0, 0, 0
    local counts, ops = {}, {}
    for _, c in ipairs(cells) do
        x, y, z, xy = x + c.x, y + c.y, z + c.z, xy + ((c.x * 73856093) ~ (c.y * 19349663) ~ (c.z * 83492791) ~ #c.op * 7919 ~ c.op:byte()) ^ 2 % 1000003 // 1
        local op = c.op
        if not counts[op] then ops[#ops + 1] = op end
        counts[op] = (counts[op] or 0) + 1
    end
    table.sort(ops)
    local parts = {kind, #cells, x, y, z, xy}
    for _, op in ipairs(ops) do
        parts[#parts + 1] = op
        parts[#parts + 1] = counts[op]
    end
    return table.concat(parts, '\0')
end

local function check_cut(kind, cells, how)
    local checker = reqscript('ai-stages')
    local key = signature(kind, cells)
    local tick = attempt(now_tick)
    local st, born
    for i = #searches, 1, -1 do
        local search = searches[i]
        if type(tick) ~= 'number' or tick < search.tick or tick - search.tick > STAGE_KEEP then
            table.remove(searches, i)
        elseif search.key == key then
            st, born = search.state, search.tick       -- (what it has read is as old as its first call)
            table.remove(searches, i)
        end
    end
    if not st then
        st = checker.begin(cells, info, {
            proved = how.proved,
            stairs = stage_stairs(how.more_stairs),
            starts = stage_starts,
            max_reads = STAGE_READS,
        })
    end

    local started = os.clock()
    repeat
        local result = checker.step(st, 4000)
        if result then
            local go, words = checker.verdict(result, cells)
            return result, go, words, checker
        end
    until os.clock() - started >= STAGE_SECONDS

    if type(tick) == 'number' then
        if #searches == 4 then table.remove(searches, 1) end
        searches[#searches + 1] = {key = key, tick = born or tick, state = st}
    end
end

-- The Quickfort cells of one level as the checker's, added to `into`, which is returned. Never fails the caller.
function stage_cells(into, list, z, ax, ay)
    if not stages_on('check') then return into end
    local checker = attempt(reqscript, 'ai-stages')
    for _, c in ipairs(checker and attempt(checker.cells_of, list, z, ax, ay) or {}) do into[#into + 1] = c end
    return into
end

local function record_refusal(kind, code, words, x, y, z)
    refusals = refusals + 1
    last = {kind = kind, code = code, words = words, x = x, y = y, z = z, tick = attempt(now_tick)}
end

function stage_refusal(kind, cells, how)
    if not stages_on('check') then return end
    how = how or {}
    local ok, result, go, words, checker = pcall(check_cut, kind, cells, how)
    if not ok then
        local message = attempt(tostring, result) or 'stage checker failed'
        local cutoff = attempt(utf8.offset, message, 161)
        STAGE_ERROR = cutoff and message:sub(1, cutoff - 1) or message
        if how.strict then return {ok = false, error = 'the stage check could not read the route'} end
        return
    end
    if not result then
        return {ok = false, searching = true, error = 'the plan is still being checked for safe stages'}
    end
    if go then
        if words then STAGE_NOTE = words end
        return
    end

    local code = result.code or type(result.unknown) == 'table' and not result.unknown.WATER and next(result.unknown) or 'WATER'
    words = words or result.words or code
    local x, y, z = result.x, result.y, result.z
    record_refusal(kind, code, words, x, y, z)
    if not how.dry_run and not how.quiet then
        attempt(checker.refused, kind, code)
    end
    if not how.dry_run then
        local stair = how.stair
        if how.stair_cells and stair and x and y and math.abs(x - stair.x) <= 1 and math.abs(y - stair.y) <= 1 then
            attempt(mark_bad_extension, stair.x, stair.y, words)
        elseif how.area then
            attempt(mark_refused_site, how.area)
        end
    end

    local refusal = {ok = false, stage = code, error = 'not safe to dig there: ' .. words}
    if math.tointeger(x) and math.tointeger(y) and math.tointeger(z) then
        local elevation = math.tointeger(attempt(ez, z)) or z
        refusal.at = {x = x, y = y, z = z}
        refusal.error = ('not safe to dig there: %s at x%d y%d z%d'):format(words, x, y, elevation)
    end
    return refusal
end

function stage_note(kind, w)
    if not stages_on('check') or type(w) ~= 'table' then return end
    local book = attempt(reqscript, 'ai-stages-book')
    if book then
        attempt(book.note, {
            kind = kind, need = w.need, ground = w.ground, replaces = w.replaces,
            id = w.id, x = w.x, y = w.y, z = w.z,
        })
    end
end

function note_level(params, r, dry_run)
    if dry_run or type(r) ~= 'table' then return end
    params = params or {}
    if r.ok and r.project_id then
        local need = params.why
        if not need then
            local parts = {}
            local fields = {params.urgent and 'urgent', params.need, params.name, params.plan and params.plan.district}
            for i = 1, 4 do
                if fields[i] then parts[#parts + 1] = tostring(fields[i]) end
            end
            need = table.concat(parts, ', ')
        end
        local ground
        if r.elevation then
            ground = 'elevation ' .. r.elevation
            if r.in_district then ground = ground .. ', in its district' end
        end
        stage_note(params.kind, {
            need = need, ground = ground, id = r.project_id, replaces = r.replaces,
            x = r.anchor and r.anchor.x, y = r.anchor and r.anchor.y, z = r.z,
        })
    elseif r.ok == false and not (r.searching or r.waiting or r.stage or r.timed_out) and type(r.error) == 'string' then
        local words = r.error:lower()
        if words:find('unfinished building projects', 1, true) or words:find('could not save', 1, true)
            or words:find('the plan could not be saved', 1, true) then
            return
        end
        if not stages_on('check') then return end
        local book = attempt(reqscript, 'ai-stages-book')
        if book then attempt(book.refused, params.kind, r.error) end
    end
end

local function handover_fault(p)
    local anchor = anchor_of(p)
    if not anchor then return end
    local tiles = layouts.tiles_from_dig(cells_of(p, 'dig'))
    local dug = {}
    for dx, column in pairs(tiles) do
        for dy in pairs(column) do
            local pos = {x = anchor.x + dx, y = anchor.y + dy, z = p.z}
            local tile = attempt(tile_info, pos.x, pos.y, pos.z)
            if tile and tile.magma then return 'WATER', 'magma stands in it', pos end
            if tile and tile.liquid and tile.depth and tile.depth >= 4 then
                return 'WATER', 'water stands in it', pos
            end
            dug[#dug + 1] = pos
            if #dug == 1500 then break end
        end
        if #dug == 1500 then break end
    end

    local groups = {}
    for _, pos in ipairs(attempt(citizen_positions) or {}) do
        local group = attempt(walk_group, pos.x, pos.y, pos.z)
        if group and group ~= 0 then groups[group] = true end
    end
    if not next(groups) then return end

    local standing
    for _, pos in ipairs(dug) do
        local group = attempt(walk_group, pos.x, pos.y, pos.z)
        if groups[group] then return end
        if group and group ~= 0 then standing = standing or pos end
    end
    if not standing then return end
    for _, pos in ipairs(dug) do
        for dy = -1, 1 do
            for dx = -1, 1 do
                if dx ~= 0 or dy ~= 0 then
                    local group = attempt(walk_group, pos.x + dx, pos.y + dy, pos.z)
                    if groups[group] then return end
                end
            end
        end
    end
    return 'WAY', 'no dwarf can reach it over finished stairs and floors', standing
end

local function set_hold(p, hold)
    p.stage_hold = hold
    local data = attempt(load_projects)
    for _, project in ipairs(data and data.list or {}) do
        if project.id == p.id then
            project.stage_hold = hold
            attempt(save_projects, data, true)
            return
        end
    end
end

function stage_handover(p)
    if p.kind == 'well' or p.kind == 'way_in' or p.kind == 'were_cells' or p.dig_done == 'open' then return end
    if not stages_on('check') then return end
    local ok, code, words, pos = pcall(handover_fault, p)
    if not ok then return end
    if not code then
        if p.stage_hold then set_hold(p, nil) end
        return
    end

    local tick = attempt(now_tick)
    if type(tick) ~= 'number' then return end
    local hold = p.stage_hold
    if not hold or type(hold.tick) ~= 'number' or tick < hold.tick then
        hold = {tick = tick, code = code}
        set_hold(p, hold)
    elseif hold.code ~= code then
        -- A different fault during the same hold keeps the original deadline.
        hold = {tick = hold.tick, code = code}
        set_hold(p, hold)
    end
    if tick - hold.tick >= HANDOVER_HOLD then
        STAGE_NOTE = 'handing over the level after 28 days with a fault still present (' .. words .. ')'
        return
    end
    record_refusal(p.kind, code, words, pos.x, pos.y, pos.z)
    return {ok = false, rejected = true, waiting = true, stage = code, error = "the level isn't handed over yet: " .. words}
end

function stages_row()
    return {check = stages_on('check'), last = last, refusals = refusals, note = STAGE_NOTE, error = STAGE_ERROR}
end

function stage_forget()
    searches = {}
    last, refusals = nil, 0
    STAGE_NOTE, STAGE_ERROR = nil, nil
end
