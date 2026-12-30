-- ai-builder-stages-reload: (0.120, package 1, N2) once a loaded map, the projects' and shafts' records against what is dug and marked.
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment.

if not PART_VERSIONS then qerror('ai-builder-stages-reload is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-stages-reload'] = '0.110.0'   -- bumped with BRIDGE_VERSION

RELOAD = RELOAD or {}

local marks = {
    dig = 'Default', channel = 'Channel', ramp = 'Ramp',
    up = 'UpStair', down = 'DownStair', updown = 'UpDownStair',
}
local keys = {Default = 'd', Channel = 'h', Ramp = 'r', UpStair = 'u', DownStair = 'j', UpDownStair = 'i'}
local stair_ops = {u = 'up', j = 'down', i = 'updown'}
local stair_shapes = {up = 'STAIR_UP', down = 'STAIR_DOWN', updown = 'STAIR_UPDOWN'}
local keeper_kinds = {well = true, way_in = true, were_cells = true}
local later_phases = {furnish = true, decorate = true, done = true}

local function new_row()
    return {
        tick = 0, looked = 0, projects = 0, shafts = 0, missing = 0, wrong = 0,
        doubled = 0, orphan = 0, wet = 0, lost = 0, waiting = 0, refused = 0,
        unread = 0, conflict_n = 0, conflicts = {}, opened = 0, errors = 0,
    }
end

local function xy_key(x, y)
    return x .. ',' .. y
end

local function tile_key(x, y, z)
    return xy_key(x, y) .. ',' .. z
end

local function add_claim(pass, x, y, z, op, owner)
    local key = tile_key(x, y, z)
    local item = pass.claims[key]
    if not item then
        item = {key = key, x = x, y = y, z = z, claims = {}}
        pass.claims[key] = item
    end
    item.claims[#item.claims + 1] = {
        id = owner.id, op = op, key = keys[marks[op]], live = owner.live,
        urgent = owner.urgent, skip = owner.skip, shaft_state = owner.shaft_state,
    }
    if not owner.shaft_state then item.has_project = true end
    if not item.queued and not owner.skip and owner.shaft_state ~= 'open' then
        item.queued = true
        pass.items[#pass.items + 1] = item
    end
end

local function claim_project(pass, stages, p, live)
    local owner = {
        id = p.id, live = live, urgent = p.urgent,
        skip = not not (later_phases[p.phase] or keeper_kinds[p.kind] or
            p.held or p.up or p.shaft or p.dig_done == 'open'),
    }
    local a = anchor_of(p)
    local stairs = stair_keys(p)
    for _, c in ipairs(stages.cells_of(cells_of(p, 'dig'), p.z, a.x, a.y)) do
        local stair = stairs[xy_key(c.x - a.x, c.y - a.y)]
        add_claim(pass, c.x, c.y, c.z, stair_ops[stair] or c.op, owner)
    end
    -- a finished level's stair is the shaft's: the next level takes its foot deeper
    for _, c in ipairs(not later_phases[p.phase] and p.stairs or {}) do
        add_claim(pass, p.stair.x + (c.dx or 0), p.stair.y + (c.dy or 0), c.z, stair_ops[c.text], owner)
    end
    -- a stair work's or a well's own steps and way: its keeper (dig_progress) sets them again; here they are only kept from others
    if not later_phases[p.phase] and live then
        local own = {id = p.id, live = live, skip = true}
        for _, c in ipairs(type(p.shaft_stairs) == 'table' and p.shaft_stairs or {}) do
            if stair_ops[c.key] then add_claim(pass, c.x, c.y, c.z, stair_ops[c.key], own) end
        end
        for _, g in ipairs(type(p.gallery) == 'table' and p.gallery or {}) do add_claim(pass, g.x, g.y, g.z or p.z, 'dig', own) end
    end
end

local function shaft_tiles(module, s, visit)
    for _, step in ipairs(module.steps_of(s)) do
        local x, y = s.x + step[1], s.y + step[2]
        for z = s.z_top, s.z_bottom, -1 do
            local op = z == s.z_top and 'down' or (z == s.z_bottom and 'up' or 'updown')
            if visit(x, y, z, op) == false then return false end
        end
    end
    return true
end

local function start_pass(pass)
    local row = new_row()
    pass.result = row
    row.tick = now_tick()
    pass.started = row.tick
    pass.claims, pass.items, pass.i = {}, {}, 0
    pass.holds, pass.marked_shafts, pass.seen, pass.gen = {}, {}, {}, PROJECTS_GEN

    local stages = reqscript('ai-stages')
    for _, p in ipairs(load_projects().list) do
        local live = p.phase == 'dig' or later_phases[p.phase] == true
        local recent = p.phase == 'cancelled' and type(p.cancelled_tick) == 'number' and
            p.cancelled_tick >= row.tick - 403200 and p.cancelled_tick <= row.tick
        if live or recent then
            claim_project(pass, stages, p, live)
            pass.seen[p.id] = true
            row.projects = row.projects + 1
        end
    end

    local module = shafts()
    for _, s in ipairs(module.load().list) do
        if s.state == 'marked' or s.state == 'open' then
            local owner = {id = 's' .. s.id, live = true, shaft_state = s.state}
            shaft_tiles(module, s, function(x, y, z, op)
                add_claim(pass, x, y, z, op, owner)
            end)
            if s.state == 'marked' then pass.marked_shafts[s.id] = true end
            row.shafts = row.shafts + 1
        end
    end
end

local function done(op, t)
    local shape = t.shape
    if op == 'dig' then return shape ~= 'WALL' end
    if op == 'channel' then return shape ~= 'WALL' and shape ~= 'FLOOR' end
    if op == 'ramp' then return shape == 'RAMP' end
    return shape == stair_shapes[op] or shape == 'STAIR_UPDOWN'
end

local function agree(a, b)
    if a == b then return a end
    if stair_shapes[a] and stair_shapes[b] then return 'updown' end
end

local function live_wants(item, open)
    local projects, shafts_here, by_id = {}, {}, {}
    local marked_shaft
    for _, c in ipairs(item.claims) do
        if c.live and c.shaft_state then
            shafts_here[#shafts_here + 1] = c
            if c.shaft_state == 'marked' then marked_shaft = marked_shaft or c end
        elseif c.live then
            local want = by_id[c.id]
            if want then
                want.op = agree(want.op, c.op) or (stair_shapes[c.op] and c.op) or want.op
                want.marks[marks[c.op]] = true
            else
                want = {id = c.id, op = c.op, urgent = c.urgent, marks = {[marks[c.op]] = true}}
                by_id[c.id] = want
                projects[#projects + 1] = want
            end
        end
    end
    -- a level centred on the staircase draws a floor over it: the stair is what is wanted there
    local stair = #shafts_here > 0
    for _, w in ipairs(projects) do stair = stair or open and stair_shapes[w.op] ~= nil end
    if stair then
        for i = #projects, 1, -1 do
            if projects[i].op == 'dig' then
                if #projects == 1 and shafts_here[1] then
                    projects[1].op = shafts_here[1].op
                    projects[1].marks[marks[shafts_here[1].op]] = true
                else
                    table.remove(projects, i)
                end
            end
        end
    end
    table.sort(projects, function(a, b) return a.id < b.id end)
    return projects, shafts_here, marked_shaft
end

local function report(row, item, first, held, why)
    row.conflict_n = row.conflict_n + 1
    if #row.conflicts < 8 then
        row.conflicts[#row.conflicts + 1] = {x = item.x, y = item.y, z = item.z, first = first, held = held, why = why}
    end
end

local function conflict_reason(a, b)
    if (a == 'dig' and stair_shapes[b]) or (b == 'dig' and stair_shapes[a]) then
        return 'dig over a stair'
    end
    return a .. ' and ' .. b .. ' overlap'
end

local function apply(item, key, command)
    return quickfort_apply('dig', {{x = 0, y = 0, text = key}}, item.z, item.x, item.y, command)
end

local function replace_mark(item, old_mark, key)
    apply(item, keys[old_mark] or key, 'undo')
    apply(item, key)
end

local function resolve_wants(pass, item, projects, shafts_here, first, current_mark)
    local want, conflict, later_mark = first.op, false, false
    for i = 2, #projects do
        local other = projects[i]
        local shared = agree(want, other.op)
        if shared then
            want = shared
        else
            local holds = pass.holds[other.id] or {}
            pass.holds[other.id] = holds
            holds[item.key] = first.id
            report(pass.result, item, first.id, other.id, conflict_reason(first.op, other.op))
            conflict = true
            later_mark = later_mark or other.marks[current_mark] or marks[other.op] == current_mark
        end
    end
    for _, c in ipairs(shafts_here) do
        want = agree(want, c.op) or want
    end
    return want, conflict, later_mark
end

local function clear_orphan(row, item, t, job)
    if t.shape ~= 'WALL' or not t.designated or t.marked or job then return end
    for _, c in ipairs(item.claims) do
        if not c.live and t.dig == marks[c.op] then
            if work_at(item.x, item.y, item.z) ~= nil then return end
            apply(item, c.key, 'undo')
            local after = tile_info(item.x, item.y, item.z)
            if after and not after.designated then row.orphan = row.orphan + 1 end
            return
        end
    end
end

local function stair_neighbor(item, dz)
    local t = tile_info(item.x, item.y, item.z + dz)
    return t and (t.shape == 'STAIR_UP' or t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN' or
        (t.dig and t.dig:find('Stair', 1, true) ~= nil))
end

local function restore_missing(row, item, first, want, key)
    if not item.has_project and not (stair_neighbor(item, 1) or stair_neighbor(item, -1)) then return end
    local result = reqscript('ai-stages').check(
        {{x = item.x, y = item.y, z = item.z, op = want}},
        tile_info, {proved = {SUPPORT = true, AIR = true, WAY = true}})
    if not result or result.ok ~= true then
        row.wet = row.wet + 1
        report(row, item, first.id, nil, (result and result.words) or 'Water check unknown')
    elseif stat(apply(item, key .. (first.urgent and '2' or '')), 'dig_designated') == 1 then
        row.missing = row.missing + 1
    else
        row.refused = row.refused + 1
    end
end

local function reconcile_tile(pass, item)
    local row = pass.result
    local t = tile_info(item.x, item.y, item.z)
    if not t then
        row.unread = row.unread + 1
        return
    end
    for _, c in ipairs(item.claims) do
        if c.skip then return end
    end

    local job = job_tiles()[item.key]
    local projects, shafts_here, marked_shaft = live_wants(item, t.shape ~= 'WALL')
    local first = projects[1] or marked_shaft
    if not first then
        if #shafts_here == 0 then clear_orphan(row, item, t, job) end
        return
    end

    local want, conflict, later_mark = resolve_wants(pass, item, projects, shafts_here, first, t.dig)
    local mark = marks[want]
    local key = keys[mark]
    local finished = done(want, t)
    if conflict then
        if not finished and later_mark and t.designated and not t.marked and not (job and dig_job(job)) then
            replace_mark(item, t.dig, key)
        end
    elseif finished then
        if t.designated and not t.marked and not job and t.dig == 'Default' and t.shape ~= 'WALL' then
            apply(item, key, 'undo')
            row.doubled = row.doubled + 1
        end
    elseif job and dig_job(job) then
        return
    elseif t.marked then
        row.waiting = row.waiting + 1
    elseif t.designated then
        if t.dig ~= mark and not (t.dig == 'UpDownStair' and stair_shapes[want]) then
            -- only a kind the AI itself puts there: a claim's own, a plain dig (a raise wrote it), another stair where a stair goes
            local mine = t.dig == 'Default' or stair_shapes[want] and (t.dig == 'UpStair' or t.dig == 'DownStair')
            for _, c in ipairs(item.claims) do mine = mine or marks[c.op] == t.dig end
            if mine then
                replace_mark(item, t.dig, key)
                row.wrong = row.wrong + 1
            else
                row.waiting = row.waiting + 1
            end
        end
    elseif t.shape == 'WALL' then
        restore_missing(row, item, first, want, key)
    else
        row.lost = row.lost + 1
    end
end

local function attempt(row, fn, ...)
    local ok, result = pcall(fn, ...)
    if not ok or result == false then row.errors = row.errors + 1 end
end

local function open_shaft(row, module, s)
    local open = shaft_tiles(module, s, function(x, y, z, op)
        local t = tile_info(x, y, z)
        return t ~= nil and done(op, t)
    end)
    if open then
        s.state = 'open'
        row.opened = row.opened + 1
    end
end

local function save_shafts(pass)
    if not next(pass.marked_shafts) then return end
    local module = shafts()
    local rec = module.load()
    local row = pass.result
    for _, s in ipairs(rec.list) do
        if s.state == 'marked' and pass.marked_shafts[s.id] then
            attempt(row, open_shaft, row, module, s)
        end
    end
    if row.opened > 0 then return module.save(rec) end
end

local function save_holds(pass)
    local data = load_projects()
    local digging = {}
    for _, p in ipairs(data.list) do
        if p.phase == 'dig' then digging[p.id] = true end
    end

    local changed = false
    for _, p in ipairs(data.list) do
        local held = type(p.stage_held) == 'table' and p.stage_held or nil
        if held then
            for key, id in pairs(held) do
                if not digging[id] then
                    held[key] = nil
                    changed = true
                end
            end
        end
        if p.phase == 'dig' and pass.holds[p.id] then
            for key, id in pairs(pass.holds[p.id]) do
                if digging[id] then
                    held = held or {}
                    if held[key] ~= id then
                        held[key] = id
                        changed = true
                    end
                end
            end
        end
        if held then
            if next(held) then
                p.stage_held = held
            else
                p.stage_held = nil
                changed = true
            end
        end
    end
    if changed then return save_projects(data, true) end
end

-- a project begun while the pass still runs (a stair work, a level): its tiles are claimed too, so nothing of it reads as an orphan
local function join_new(pass)
    if pass.gen == PROJECTS_GEN then return end
    pass.gen = PROJECTS_GEN
    for _, p in ipairs(load_projects().list) do
        if p.phase == 'dig' and not pass.seen[p.id] then
            pass.seen[p.id] = true
            claim_project(pass, reqscript('ai-stages'), p, true)
        end
    end
end

local function run_slice(pass, ms)
    if not stages_on('reload') then return false end
    local deadline = os.clock() + (ms or 15) / 1000
    if pass.started == nil then start_pass(pass) end

    local row = pass.result
    attempt(row, join_new, pass)
    while pass.i < #pass.items do
        pass.i = pass.i + 1
        row.looked = pass.i
        attempt(row, reconcile_tile, pass, pass.items[pass.i])
        if pass.i < #pass.items and os.clock() >= deadline then return true end
    end

    attempt(row, save_shafts, pass)
    attempt(row, save_holds, pass)
    pass.done, pass.row = true, row
    return false
end

function reload_forget()
    RELOAD = {}
end

function reload_step(ms)
    local pass = RELOAD
    if pass.done then return false end
    local ok, more = pcall(run_slice, pass, ms)
    if ok then return more end
    local row = pass.result or new_row()
    row.errors = row.errors + 1
    pass.done, pass.row = true, row
    return false
end

function reload_row()
    if RELOAD.row then return RELOAD.row end
    if RELOAD.items then return {running = true, looked = RELOAD.i, of = #RELOAD.items} end
    return {}
end

function stage_held(p, x, y, z)
    local ok, active = pcall(function()
        if type(p.stage_held) ~= 'table' or not stages_on('reload') then return false end
        local id = p.stage_held[tile_key(x, y, z)]
        if id == nil then return false end
        for _, other in ipairs(projects_read_only().list) do
            if other.id == id then return other.phase == 'dig' end
        end
        return false
    end)
    return ok and active == true
end
