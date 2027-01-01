--@ module = true
-- Site record for an ore wall left standing beside a hall.
VERSION_MARK = '0.110.0'

KEY = 'ai-overseer/ore-monument'
REFUSAL = 'reserved for the ore monument'

local function integer(n)
    if type(n) == 'number' and n >= 0 then return math.tointeger(n) end
end

local function signed(n)
    if type(n) == 'number' then return math.tointeger(n) end
end

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end

local function checked(record)
    if type(record) ~= 'table' or type(record.tiles) ~= 'table' then return nil end
    local inorganic, tiles = integer(record.inorganic), record.tiles
    local n = #tiles
    if not inorganic or n < 4 or n > 12 then return nil end
    for i in pairs(tiles) do
        if not integer(i) or i < 1 or i > n then return nil end
    end
    local seen, copy = {}, {inorganic = inorganic, tiles = {}}
    if record.bar_floor ~= nil then
        copy.bar_floor = integer(record.bar_floor)
        if not copy.bar_floor then return nil end
    end
    for i = 1, n do
        local p = tiles[i]
        if type(p) ~= 'table' then return nil end
        local x, y, z = integer(p.x), integer(p.y), integer(p.z)
        if not (x and y and z) then return nil end
        local k = key(x, y, z)
        if seen[k] then return nil end
        seen[k], copy.tiles[i] = true, {x = x, y = y, z = z}
    end
    return copy
end

local function same(a, b)
    if not a or a.inorganic ~= b.inorganic or #a.tiles ~= #b.tiles then return false end
    for i, p in ipairs(a.tiles) do
        local q = b.tiles[i]
        if p.x ~= q.x or p.y ~= q.y or p.z ~= q.z then return false end
    end
    return true
end

-- The returned coordinates are detached from the saved record.
function load()
    local ok, record = pcall(function() return dfhack.persistent.getSiteData(KEY, false) end)
    if not ok then return nil, 'the ore monument record could not be read' end
    if record == false then return nil end
    local copy = checked(record)
    if not copy then return nil, 'the ore monument record is invalid' end
    return copy
end

local function wall_inorganic(p)
    local maps = dfhack.maps
    local tt = maps.getTileType(p.x, p.y, p.z)
    local attrs = tt and df.tiletype.attrs[tt]
    if not attrs or df.tiletype_shape[attrs.shape] ~= 'WALL' or df.tiletype_material[attrs.material] ~= 'MINERAL' then return end
    local flags = maps.getTileFlags(p.x, p.y, p.z)
    if not flags or flags.hidden ~= false then return end
    local block = maps.getTileBlock(p.x, p.y, p.z)
    if not block then return end
    local inorganic
    -- DFHack's SquashVeins reads the whole block and lets the last mask at a tile win.
    for _, ev in ipairs(block.block_events) do
        if df.block_square_event_mineralst:is_instance(ev)
                and maps.getTileAssignment(ev.tile_bitmask, p.x & 15, p.y & 15) then
            inorganic = ev.inorganic_mat
        end
    end
    return integer(inorganic)
end

-- The caller must be able to read the live switch, usable stock and critical demand.
-- Only an affirmative result protects the wall. The stock check receives the raw ID.
local function active_checked(record, authorize)
    if type(authorize) ~= 'function' then return false end
    local ok, active = pcall(function()
        if authorize(record.inorganic) ~= true then return false end
        for _, p in ipairs(record.tiles) do
            if wall_inorganic(p) ~= record.inorganic then return false end
        end
        return true
    end)
    return ok and active == true
end

function active(record, authorize)
    local copy = checked(record)
    return copy ~= nil and active_checked(copy, authorize)
end

function reserve(record, authorize)
    local copy = checked(record)
    if not copy then return false, 'the ore monument record is invalid' end
    local old, why = load()
    if why then return false, why end
    if old and not same(old, copy) then return false, 'another ore monument is already saved' end
    if not active_checked(copy, authorize) then return false, 'the ore monument is no longer eligible' end
    if old and (not copy.bar_floor or old.bar_floor == copy.bar_floor) then return true end
    local ok, saved = pcall(function() return dfhack.persistent.saveSiteData(KEY, copy) end)
    if ok and (saved == true or saved == nil and same(load(), copy)) then return true end
    return false, 'the ore monument could not be saved'
end

-- Read the site once per map reader. Check live conditions only at a saved coordinate.
function lookup(authorize)
    local record = load()
    if not record then return function() end end
    local seen = {}
    for _, p in ipairs(record.tiles) do seen[key(p.x, p.y, p.z)] = true end
    return function(x, y, z)
        x, y, z = integer(x), integer(y), integer(z)
        if x and y and z and seen[key(x, y, z)] and active_checked(record, authorize) then return REFUSAL end
    end
end

local ORTHO = {{-1, 0}, {0, -1}, {0, 1}, {1, 0}}
-- Guesses: cap the records and map cells examined in one survey.
local PROJECT_MAX, AREA_MAX, FLOOR_MAX, WALL_MAX, JOB_MAX = 128, 1024, 64, 128, 5000

local function coord(p) return key(p.x, p.y, p.z) end
local function offset(p, d) return {x = p.x + d[1], y = p.y + d[2], z = p.z} end
local function by_coord(a, b)
    if a.x ~= b.x then return a.x < b.x end
    return a.y < b.y
end

local function hall_projects(data)
    local out, ids = {}, {}
    if #data.list > PROJECT_MAX then return out end
    for _, p in ipairs(data.list) do
        local a, id = p.anchor, integer(p.id)
        if p.phase == 'done' and id and type(a) == 'table' and integer(a.x) and integer(a.y) and integer(p.z)
                and type(p.links) == 'table' and #p.links > 0 and #p.links <= FLOOR_MAX then
            if ids[id] then return {} end
            ids[id] = true
            table.insert(out, p)
        end
    end
    table.sort(out, function(a, b) return a.id < b.id end)
    return out
end

local function jobs_now()
    local jobs, link, n = {}, df.global.world.jobs.list.next, 0
    while link and n < JOB_MAX do
        local j = link.item
        local p = j.pos
        local k, kind = coord(p), df.job_type[j.job_type]
        if kind == 'SmoothWall' or kind == 'DetailWall' then
            if jobs[k] == nil then jobs[k] = kind end
        else
            jobs[k] = true
        end
        if kind == 'DigChannel' then jobs[key(p.x, p.y, p.z - 1)] = true end
        link, n = link.next, n + 1
    end
    if not link then return jobs end
end

local function boxes_now(B, W, data)
    -- When this reader says unknown, an empty work box list is not proof of free ground.
    if not W.known() then return end
    local out = {}
    local function add(boxes, owner)
        if #out + #boxes > AREA_MAX then return false end
        for _, b in ipairs(boxes) do
            if not (signed(b.x1) and signed(b.y1) and signed(b.x2) and signed(b.y2) and integer(b.z))
                    or b.x1 > b.x2 or b.y1 > b.y2 then return false end
            out[#out + 1] = {box = b, owner = owner}
        end
        return true
    end
    if not (add(data.old_areas or {}) and add(W.boxes())) then return end
    for _, p in ipairs(data.list) do
        if not add(B.project_areas(p), p) then return end
    end
    return out
end

local function indoor(t)
    return t and t.subterranean == true and t.outside == false and t.feature == false and t.liquid == false
        and t.aquifer == false and t.warm == false
end

local function survey_reader(B, U, jobs, boxes, home, active_tiles)
    local cache = {}
    local function tile(x, y, z)
        local k = key(x, y, z)
        local t = cache[k]
        if t == nil then t = B.tile_info(x, y, z) or false; cache[k] = t end
        return t
    end
    local function free(p, t, owner, walking)
        local k = coord(p)
        local owned = active_tiles and active_tiles[k]
        local job = jobs[k]
        if not indoor(t) or t.hidden ~= false or t.designated ~= false or t.marked ~= false or t.building ~= false
                or not owned and t.smoothing ~= false
                or job and not (owned and (job == 'SmoothWall' or job == 'DetailWall')) then return false end
        for _, row in ipairs(boxes) do
            local b = row.box
            if row.owner ~= owner and b.z == p.z and b.x1 <= p.x and p.x <= b.x2 and b.y1 <= p.y and p.y <= b.y2 then
                return false
            end
        end
        local pos = xyz2pos(p.x, p.y, p.z)
        local buildings = dfhack.buildings
        if buildings.findAtTile(pos) then return false end
        if walking then return true end
        local zones = buildings.findCivzonesAt(pos)
        return not zones or #zones == 0
    end
    local function hazard(x, y, z)
        local t = tile(x, y, z)
        if not indoor(t) or t.shape == 'EMPTY' or t.dig == 'Channel' then return true end
        local deep, unreadable = U.deep_tile(x, y, z)
        return deep or unreadable
    end
    return {
        floor = function(p, owner)
            local t = tile(p.x, p.y, p.z)
            if t and t.shape == 'FLOOR' and free(p, t, owner, true) then
                local g = integer(B.walk_group(p.x, p.y, p.z))
                if g and g > 0 and (not home or g == home.group and home.contains(p)) then return g end
            end
        end,
        ore = function(p, owner)
            local t = tile(p.x, p.y, p.z)
            if not t or t.shape ~= 'WALL' or t.material ~= 'MINERAL' or not free(p, t, owner) then return end
            if t.smoothed ~= false and not (active_tiles and active_tiles[coord(p)]) then return end
            local i = wall_inorganic(p)
            local raw = i and df.global.world.raws.inorganics.all[i]
            if not raw or not raw.metal_ore or #raw.metal_ore.mat_index == 0 then return end
            for _, r in pairs(U.KEEP_OFF) do if r.tiles[coord(p)] then return end end
            for dy = -1, 1 do
                for dx = -1, 1 do if hazard(p.x + dx, p.y + dy, p.z) then return end end
            end
            if not (hazard(p.x, p.y, p.z - 1) or hazard(p.x, p.y, p.z + 1)) then return i end
        end,
    }
end

local function walk(starts, visit, cap)
    local head, seen = 1, {}
    for _, p in ipairs(starts) do seen[coord(p)] = true end
    while head <= #starts and #starts < cap do
        local from = starts[head]
        for _, d in ipairs(ORTHO) do
            local p = offset(from, d)
            local k = coord(p)
            if not seen[k] and visit(k, coord(from)) then
                seen[k], starts[#starts + 1] = true, p
                if #starts == cap then break end
            end
        end
        head = head + 1
    end
    return starts, seen
end

local function hall_candidate(p, read, occupied, budget, active)
    local cells, floors, starts = {}, {}, {}
    for _, c in ipairs(p.links) do
        local dx, dy = signed(c.x), signed(c.y)
        if not (dx and dy and integer(p.anchor.x + dx) and integer(p.anchor.y + dy)) then return end
        table.insert(cells, {x = p.anchor.x + dx, y = p.anchor.y + dy, z = p.z})
    end
    table.sort(cells, by_coord)
    for _, pos in ipairs(cells) do
        local k = coord(pos)
        if floors[k] == nil then
            floors[k] = read.floor(pos, p) or false
            if floors[k] and occupied[k] then table.insert(starts, pos) end
        end
    end
    local reach = walk(starts, function(k, from) return floors[k] == floors[from] end, FLOOR_MAX)
    table.sort(reach, by_coord)
    local walls, order = {}, {}
    for _, pos in ipairs(reach) do
        for _, d in ipairs(ORTHO) do
            local wall = offset(pos, d)
            local k = coord(wall)
            if budget.walls > 0 and not floors[k] and walls[k] == nil then
                budget.walls = budget.walls - 1
                walls[k] = read.ore(wall, p) or false
                if walls[k] then table.insert(order, wall) end
            end
        end
    end
    if active then
        for _, wall in ipairs(active.tiles) do
            if walls[coord(wall)] ~= active.inorganic then return end
        end
        return active, reach
    end
    table.sort(order, by_coord)
    local checked_ = {}
    for _, wall in ipairs(order) do
        local k = coord(wall)
        if not checked_[k] then
            local i = walls[k]
            local vein, seen = walk({wall}, function(at) return walls[at] == i end, 12)
            if #vein >= 4 then
                table.sort(vein, by_coord)
                return {inorganic = i, tiles = vein}, reach
            end
            for at in pairs(seen) do checked_[at] = true end
        end
    end
end

local function diagnostic_candidate(home, active)
    local B, U = reqscript('ai-builder'), reqscript('ai-util')
    local data = B.projects_read_only()
    local projects = hall_projects(data)
    if #projects == 0 then return end
    local occupied = {}
    for _, u in ipairs(U.report_citizens(true)) do
        if not u.flags1.caged and not u.flags1.chained and dfhack.units.isActive(u) then occupied[coord(u.pos)] = true end
    end
    if next(occupied) == nil then return end
    local jobs = jobs_now()
    local boxes = boxes_now(B, reqscript('ai-feat-works_finish'), data)
    if not (jobs and boxes) then return end
    local active_tiles = {}
    for _, p in ipairs(active and active.tiles or {}) do active_tiles[coord(p)] = true end
    local read = survey_reader(B, U, jobs, boxes, home, active_tiles)
    local floors, budget = FLOOR_MAX, {walls = WALL_MAX}
    for _, project in ipairs(projects) do
        local n = #project.links
        if n > floors or budget.walls == 0 then break end
        floors = floors - n
        local possible, faces = hall_candidate(project, read, occupied, budget, active)
        if possible then return possible, faces, jobs end
    end
end

-- A local route from a citizen in the hall is evidence of use. A live monument
-- also needs a guarded reservation and a safe route from the rest of the fort.
local function enabled()
    local ok, settings = pcall(function() return reqscript('ai-overseer-settings').load_settings() end)
    return ok and type(settings) == 'table' and settings.ore_monument_on ~= false
end

function report()
    local out = {enabled = enabled(), eligible = false, active = false, remaining_unsmoothed = false,
                 blocker = 'ore monument reservation and fort access are unverified'}
    if out.enabled then
        local read, possible = pcall(diagnostic_candidate)
        if read then out.possible = possible end
    end
    return out
end

local function metals(inorganic)
    return reqscript('ai-industry').metals_of(inorganic)
end

local function supplied(record)
    local gear = reqscript('ai-military').gear_report()
    local reserves = type(gear) == 'table' and gear.bars
    if type(reserves) ~= 'table' or not integer(gear.forges) or gear.forges == 0 then return false end
    local total = 0
    for _, count in pairs(reserves) do
        if not integer(count) then return false end
        total = total + count
    end
    if total < record.bar_floor then return false end
    local products = metals(record.inorganic)
    if #products == 0 or type(gear.all_bars) ~= 'table' then return false end
    for _, metal in ipairs(products) do
        if (integer(gear.all_bars[metal]) or 0) < math.max(1, record.bar_floor) then return false end
    end
    return true
end

local function home_ground()
    local G = reqscript('ai-gates')
    local inside, home = G.GATES.inside, G.fort_interior()
    if type(inside) ~= 'table' or not home or not home.group or home.group == 0 then return end
    return {group = home.group, contains = function(p) return inside[G.key(p.x, p.y, p.z)] == true end}
end

local function finish_plan(candidate, faces, jobs)
    local B, z = reqscript('ai-builder'), candidate.tiles[1].z
    local dug, done = {}, {}
    local ok, engraved = pcall(function() return reqscript('ai-noble-demands').engravings_on({[z] = true}) end)
    if ok and type(engraved) == 'table' then done = engraved end
    local engrave = false
    for _, p in ipairs(faces) do
        if done[coord(p)] then engrave = true; break end
    end
    for _, p in ipairs(candidate.tiles) do
        local t, k = B.tile_info(p.x, p.y, p.z), coord(p)
        if not t then return nil end
        if not (t.smoothing or jobs[k]) then
            local step = t.smoothed == false and 's' or engrave and not done[k] and 'e'
            if step then dug[#dug + 1] = {x = p.x, y = p.y, text = step} end
        end
    end
    return engrave and reqscript('ai-quiet').engraving_cells(dug, z) or dug
end

local function live_plan(active)
    local home = home_ground()
    if not home then return end
    local candidate, faces, jobs = diagnostic_candidate(home, active)
    if not candidate then return end
    local marks = finish_plan(candidate, faces, jobs)
    if marks then return candidate, marks end
end

function live_report()
    local row = {enabled = enabled(), eligible = false, active = false, remaining_unsmoothed = false}
    if not row.enabled then return row end
    local old, why = load()
    if why then return row end
    local active = old
    row.active = active ~= nil
    local ok, candidate, marks = pcall(live_plan, active)
    if ok and candidate then
        row.candidate = candidate
        row.metals = metals(candidate.inorganic)
        row.eligible = #marks > 0 and #row.metals > 0
        row.remaining_unsmoothed = row.active and row.eligible or false
    elseif active then
        row.candidate = active
    end
    return row
end

local function rejected(why)
    return {ok = false, rejected = true, error = why}
end

function set_on(on, dry)
    if type(on) ~= 'boolean' then return rejected('ore_monument_mode needs on: true or false') end
    local S = reqscript('ai-overseer-settings')
    local settings = S.load_settings()
    if not dry then
        settings.ore_monument_on = on
        S.save_settings(settings)
        if enabled() ~= on then return rejected('the ore monument mode could not be saved') end
    end
    return {ok = true, enabled = on, dry_run = dry or nil}
end

function preserve(candidate, bar_floor, dry)
    if not enabled() then return rejected('the ore monument is switched off') end
    candidate, bar_floor = checked(candidate), integer(bar_floor)
    if not (candidate and bar_floor) then return rejected('an ore vein and its bar reserve are needed') end
    candidate.bar_floor = bar_floor
    local old, why = load()
    if why or old and not same(old, candidate) then return rejected(why or 'another ore monument is saved') end
    local read, actual, cells = pcall(live_plan, old)
    if not read or not actual or not same(candidate, actual) or #cells == 0 then return rejected('the vein or its standing face changed') end
    local B, z = reqscript('ai-builder'), candidate.tiles[1].z
    if not B.qf_try('dig', cells, z, 0, 0, true, #cells) then return rejected('the game would not finish the vein') end
    local ok, stock = pcall(supplied, candidate)
    if not ok or not stock then return rejected('the fort needs its bars') end
    if dry then return {ok = true, marked = #cells, dry_run = true} end
    local saved, reason = reserve(candidate, function() return true end)
    if not saved then return rejected(reason) end
    local good, failed, result = B.qf_try('dig', cells, z, 0, 0, false, #cells)
    local marked = failed ~= 'dry' and B.stat(result, 'dig_designated') or 0
    if marked == 0 then
        local restored = pcall(function()
            if old then
                dfhack.persistent.saveSiteData(KEY, old)
            else
                dfhack.persistent.deleteSiteData(KEY)
            end
        end)
        local current, err = load()
        local intact = restored and not err and
            ((not old and not current) or
             (old and current and same(old, current) and old.bar_floor == current.bar_floor))
        return {ok = false, reserved = current ~= nil, marked = 0,
                error = intact and 'the game marked none of the vein'
                    or 'the game marked none of the vein and its reservation could not be restored'}
    end
    return {ok = good and marked == #cells, reserved = true, marked = marked}
end

-- The caller retains this lookup only for the current search or write.
function live_lookup()
    local record = load()
    if not (record and record.bar_floor and enabled()) then return end
    local seen, has_stock = {}, nil
    for _, p in ipairs(record.tiles) do seen[coord(p)] = true end
    return function(x, y, z)
        if not seen[key(x, y, z)] then return end
        if has_stock == nil then has_stock = active_checked(record, function() return supplied(record) end) end
        if has_stock then return REFUSAL end
    end
end

function reconcile()
    local record = load()
    if not (record and enabled()) then return end
    local B = reqscript('ai-builder')
    for _, p in ipairs(record.tiles) do
        local t = B.tile_info(p.x, p.y, p.z)
        local i = t and t.shape == 'WALL' and wall_inorganic(p)
        if t and (t.shape ~= 'WALL' or t.material ~= 'MINERAL' or i and i ~= record.inorganic) then
            dfhack.persistent.deleteSiteData(KEY)
            if not load() then dfhack.gui.showAnnouncement('AI Overseer: the vein is gone', COLOR_YELLOW, true) end
            return
        end
    end
end
