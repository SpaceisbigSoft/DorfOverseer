--@module = true
PART_VERSION = '0.110.0'

-- Reuses a dormitory once the fort can sleep elsewhere.

local KEY = 'ai-overseer/dormuse'
local DAY = 1200
local USES = {store = true, tavern = true, meeting = true, hospital = true}

GAME = GAME or {}

function GAME.tick()
    return reqscript('ai-util').abs_tick()
end

function GAME.load()
    return reqscript('ai-util').site_get(KEY, {})
end

function GAME.save(r)
    return reqscript('ai-util').site_put(KEY, r)
end

function GAME.waits()
    return reqscript('ai-feat-renewal').waits()
end

function GAME.dorms()
    local out = {}
    for _, b in ipairs(df.global.world.buildings.other.ZONE_DORMITORY) do
        if b.spec_sub_flag.active ~= false then
            out[#out + 1] = {id = b.id, x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z}
        end
    end
    return out
end

function GAME.beds()
    local lying = {}
    for _, u in ipairs(df.global.world.units.active) do
        local job = u.job.current_job
        if not dfhack.units.isDead(u) and (u.flags1.on_ground or (job and job.job_type == df.job_type.Sleep)) then
            lying[('%d,%d,%d'):format(u.pos.x, u.pos.y, u.pos.z)] = true
        end
    end

    local out = {}
    for _, b in ipairs(df.global.world.buildings.other.BED) do
        local x, y, z = b.centerx, b.centery, b.z
        local owned, shared = false, nil
        for _, zone in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(x, y, z)) or {}) do
            if zone.type == df.civzone_type.Bedroom and zone.assigned_unit_id >= 0 then
                owned = true
            elseif zone.type == df.civzone_type.Dormitory and zone.spec_sub_flag.active ~= false then
                shared = shared and math.min(shared, zone.id) or zone.id
            end
        end
        out[#out + 1] = {
            id = b.id, x = x, y = y, z = z, owned = owned, shared = shared,
            built = b:getBuildStage() == b:getMaxBuildStage(),
            busy = #b.jobs > 0 or lying[('%d,%d,%d'):format(x, y, z)] == true,
        }
    end
    return out
end

function GAME.sleepers(x1, y1, x2, y2, z)
    local count = 0
    for _, u in ipairs(df.global.world.units.active) do
        local p, job = u.pos, u.job.current_job
        if p.z == z and p.x >= x1 and p.x <= x2 and p.y >= y1 and p.y <= y2
            and job and job.job_type == df.job_type.Sleep and dfhack.units.isCitizen(u) and not dfhack.units.isDead(u) then
            count = count + 1
        end
    end
    return count
end

function GAME.boxes(dorm)
    local out = {}
    for _, b in ipairs(df.global.world.buildings.other.BOX) do
        local x, y = b.centerx, b.centery
        if b.z == dorm.z and x >= dorm.x1 and x <= dorm.x2 and y >= dorm.y1 and y <= dorm.y2 then
            out[#out + 1] = {id = b.id, x = x, y = y, full = #b.contained_items > 1}
        end
    end
    return out
end

function GAME.stands(id)
    return df.building.find(id) ~= nil
end

function GAME.take_down(id)
    local b = df.building.find(id)
    if not b then return false end
    for _, job in ipairs(b.jobs) do
        if job.job_type == df.job_type.DestroyBuilding then return false end
    end
    dfhack.buildings.deconstruct(b)
    return true
end

function GAME.close(id)
    local b = df.building.find(id)
    if not b then return false end
    b.spec_sub_flag.active = false
end

function GAME.open(id)
    local b = df.building.find(id)
    if not b then return false end
    b.spec_sub_flag.active = true
end

function GAME.lay(mode, cells, z, x, y, dry)
    return reqscript('ai-builder').qf_try(mode, cells, z, x, y, dry)
end

function GAME.free(x, y, z)
    local tile = reqscript('ai-builder').tile_info(x, y, z)
    return tile and tile.shape == 'FLOOR' and not tile.building and not tile.liquid
end

function GAME.off()
    return reqscript('ai-builder').elevation_offset()
end

local function read(fn, ...)
    local ok, value = pcall(fn, ...)
    if ok then return value end
end

local function change(fn, ...)
    local ok, value = pcall(fn, ...)
    return ok and value ~= false
end

local function waits()
    local ok, why = pcall(GAME.waits)
    if ok and why == nil then return nil end
    if ok and type(why) == 'string' and why ~= '' then return why end
    return 'the danger could not be read'
end

local function integer(v)
    return type(v) == 'number' and math.tointeger(v) ~= nil
end

local function table_or_empty(v)
    return type(v) == 'table' and v or {}
end

local function box(v)
    return type(v) == 'table' and integer(v.x1) and integer(v.y1) and integer(v.x2) and integer(v.y2)
        and integer(v.z) and v.x1 <= v.x2 and v.y1 <= v.y2
end

local function piece(v)
    return type(v) == 'table' and integer(v.id) and integer(v.x) and integer(v.y)
end

local function inside(p, x1, y1, x2, y2)
    return p.x >= x1 and p.x <= x2 and p.y >= y1 and p.y <= y2
end

local function tail(list, count)
    local out = {}
    for i = math.max(1, #list - count + 1), #list do out[#out + 1] = list[i] end
    return out
end

local function reject(why)
    return {ok = false, rejected = true, error = why}
end

local function piles_ok(piles)
    return type(piles) == 'string' and #piles <= 6 and piles:match('^[A-Za-z]+$') ~= nil
end

local function recent(past, zone, tick)
    for _, p in ipairs(table_or_empty(past)) do
        if type(p) == 'table' and p.zone == zone and integer(p.tick) and tick - p.tick < 336 * DAY then
            return true
        end
    end
    return false
end

local function kept_strip(d, beds, keep)
    local along_x = d.x2 - d.x1 >= d.y2 - d.y1
    local axis = along_x and 'x' or 'y'
    local lo, hi = d[axis .. '1'], d[axis .. '2']
    local positions = {}
    for i, b in ipairs(beds) do positions[i] = b[axis] end
    table.sort(positions)

    local lo_end = math.min(hi, positions[keep] + 1)
    local hi_start = math.max(lo, positions[#positions - keep + 1] - 1)
    local start, stop = lo, lo_end
    if hi - hi_start < lo_end - lo then start, stop = hi_start, hi end
    if hi - lo - (stop - start) < 3 then return nil end
    if along_x then return start, d.y1, stop, d.y2 end
    return d.x1, start, d.x2, stop
end

local function outside_kept(p, n)
    return n.kx1 == nil or not inside(p, n.kx1, n.ky1, n.kx2, n.ky2)
end

function dormuse_begin(a)
    if type(a) ~= 'table' or not integer(a.zone) or a.zone < 0 or type(a.use) ~= 'string' or not USES[a.use] then
        return reject('give a dormitory id and a use')
    end
    local keep = a.keep == nil and 0 or a.keep
    local piles = a.piles == nil and 'u' or a.piles
    if not integer(keep) or keep < 0 or keep > 8 then return reject('keep must be from 0 to 8') end
    if not piles_ok(piles) then return reject('piles must be one to six letters') end
    if a.dry_run ~= nil and type(a.dry_run) ~= 'boolean' then return reject('dry_run must be a boolean') end

    local r = read(GAME.load)
    if type(r) ~= 'table' or r.on ~= true then return reject('dormitory reuse is off') end
    if r.now ~= nil then return reject('a dormitory is already being reused') end
    local why = waits()
    if why then return reject(why) end
    local tick, dorms = read(GAME.tick), read(GAME.dorms)
    if not integer(tick) or type(dorms) ~= 'table' then return reject('the dormitories could not be read') end

    local d
    for _, candidate in ipairs(dorms) do
        if box(candidate) and candidate.id == a.zone then
            d = candidate
            break
        end
    end
    if not d then return reject('no such active dormitory') end
    if d.x2 - d.x1 >= 31 or d.y2 - d.y1 >= 31 then return reject('the dormitory exceeds 31 by 31') end
    if recent(r.past, a.zone, tick) then return reject('the dormitory was used within 336 days') end

    local beds, boxes = read(GAME.beds), read(GAME.boxes, d)
    if type(beds) ~= 'table' or type(boxes) ~= 'table' then return reject('the dormitory furniture could not be read') end
    local in_room = {}
    for _, b in ipairs(beds) do
        if not piece(b) then return reject('the dormitory beds could not be read') end
        if b.z == d.z and inside(b, d.x1, d.y1, d.x2, d.y2) then in_room[#in_room + 1] = b end
    end

    local n = {
        zone = d.id, use = a.use, piles = piles, keep = math.min(keep, #in_room), step = 'empty',
        x1 = d.x1, y1 = d.y1, x2 = d.x2, y2 = d.y2, z = d.z,
        since = tick, at = tick, beds = {}, boxes = {},
    }
    if n.keep > 0 then
        n.kx1, n.ky1, n.kx2, n.ky2 = kept_strip(d, in_room, n.keep)
        if not n.kx1 then return reject('keep must leave at least three tiles along the dormitory') end
    end
    for _, b in ipairs(in_room) do
        if outside_kept(b, n) then n.beds[#n.beds + 1] = {id = b.id, x = b.x, y = b.y} end
    end
    for _, b in ipairs(boxes) do
        if not piece(b) then return reject('the dormitory chests could not be read') end
        if inside(b, d.x1, d.y1, d.x2, d.y2) and outside_kept(b, n) then
            n.boxes[#n.boxes + 1] = {id = b.id, x = b.x, y = b.y}
        end
    end
    if not a.dry_run then
        r.now, r.past = n, table_or_empty(r.past)
        if not change(GAME.save, r) then return reject('the reuse could not be saved') end
    end
    return {ok = true}
end

function dormuse_mode(a)
    if type(a) ~= 'table' or type(a.on) ~= 'boolean' or (a.dry_run ~= nil and type(a.dry_run) ~= 'boolean') then
        return reject('give on as a boolean')
    end
    local r = read(GAME.load)
    if type(r) ~= 'table' then return reject('the reuse record could not be read') end
    if not a.dry_run then
        r.on, r.past = a.on, table_or_empty(r.past)
        if not change(GAME.save, r) then return reject('the mode could not be saved') end
    end
    return {ok = true}
end

local function finish(r, tick, why)
    local n = r.now
    local entry = {zone = n.zone, use = n.use, tick = tick}
    if why then entry.off = why else entry.done = true end
    r.past = tail(table_or_empty(r.past), 9)
    r.past[#r.past + 1] = entry
    r.now = nil
end

local function standing(pieces)
    local out = {}
    for _, p in ipairs(pieces) do
        if not piece(p) then return nil end
        local stands = read(GAME.stands, p.id)
        if type(stands) ~= 'boolean' then return nil end
        if stands then out[#out + 1] = p end
    end
    return out
end

local function by_id(list)
    if type(list) ~= 'table' then return nil end
    local out = {}
    for _, p in ipairs(list) do
        if piece(p) then out[p.id] = p end
    end
    return out
end

local function empty(r, tick)
    local n = r.now
    if n.use == 'hospital' then
        n.step = 'close'
        return
    end

    local beds, boxes = standing(n.beds), standing(n.boxes)
    if not beds or not boxes then return end
    local age = tick - n.since
    if (#beds > 0 or #boxes > 0) and age >= 84 * DAY then
        finish(r, tick, 'the beds would not come free')
        return
    end

    local left = 4
    local live_beds = #beds > 0 and by_id(read(GAME.beds)) or {}
    for _, b in ipairs(beds) do
        local live = live_beds[b.id]
        if left == 0 then break end
        if live and live.busy == false and read(GAME.sleepers, b.x, b.y, b.x, b.y, n.z) == 0 then
            local ok, queued = pcall(GAME.take_down, b.id)
            if not ok or queued ~= false then left = left - 1 end
        end
    end

    local live_boxes = #boxes > 0 and by_id(read(GAME.boxes, n)) or {}
    local struck = {}
    for _, b in ipairs(boxes) do
        local live = live_boxes[b.id]
        if live and live.full == true then
            if age >= 28 * DAY then struck[b.id] = true end
        elseif live and (live.full == nil or live.full == false) and left > 0 then
            local ok, queued = pcall(GAME.take_down, b.id)
            if not ok or queued ~= false then left = left - 1 end
        end
    end
    if next(struck) then
        local kept = {}
        for _, b in ipairs(n.boxes) do
            if not struck[b.id] then kept[#kept + 1] = b end
        end
        n.boxes = kept
    end

    beds, boxes = standing(n.beds), standing(n.boxes)
    if beds and #beds == 0 and boxes and #boxes == 0 then n.step = 'close' end
end

local function reuse_box(n)
    local x1, y1, x2, y2 = n.x1, n.y1, n.x2, n.y2
    if n.kx1 ~= nil then
        if n.kx1 > x1 then x2 = n.kx1 - 1
        elseif n.kx2 < x2 then x1 = n.kx2 + 1
        elseif n.ky1 > y1 then y2 = n.ky1 - 1
        else y1 = n.ky2 + 1 end
    end
    return x1, y1, x2, y2
end

local function place(mode, cells, z, x, y)
    return read(GAME.lay, mode, cells, z, x, y, true) and read(GAME.lay, mode, cells, z, x, y, false)
end

local function furnishings(n, x1, y1, x2, y2)
    local cells, used = {}, {}
    for _, b in ipairs(n.beds) do
        if #cells == 8 then break end
        if not piece(b) then return nil end
        local bed_key = ('%d,%d'):format(b.x, b.y)
        if not used[bed_key] and inside(b, x1, y1, x2, y2) and read(GAME.free, b.x, b.y, n.z) == true then
            for _, c in ipairs(n.boxes) do
                if not piece(c) then return nil end
                local box_key = ('%d,%d'):format(c.x, c.y)
                if not used[box_key] and inside(c, x1, y1, x2, y2)
                    and math.abs(c.x - b.x) + math.abs(c.y - b.y) == 1 and read(GAME.free, c.x, c.y, n.z) == true then
                    cells[#cells + 1] = {x = b.x - x1, y = b.y - y1, text = 't'}
                    cells[#cells + 1] = {x = c.x - x1, y = c.y - y1, text = 'c'}
                    used[bed_key], used[box_key] = true, true
                    break
                end
            end
        end
    end
    return cells
end

local function lay(n)
    local x1, y1, x2, y2 = reuse_box(n)
    if x2 < x1 or y2 < y1 then return false end
    local size = ('(%dx%d)'):format(x2 - x1 + 1, y2 - y1 + 1)
    if n.use == 'store' then
        return piles_ok(n.piles) and place('place', {{x = 0, y = 0, text = n.piles .. size}}, n.z, x1, y1)
    end

    if n.use == 'meeting' or n.use == 'tavern' then
        local cells = furnishings(n, x1, y1, x2, y2)
        if not cells then return false end
        if #cells > 0 and not place('build', cells, n.z, x1, y1) then return false end
        -- Furniture has had its turn even if the zone needs another try.
        n.beds, n.boxes = {}, {}
    end
    local label = 'm'
    if n.use == 'tavern' or n.use == 'hospital' then label = 'm{location=' .. n.use .. '}' end
    return place('zone', {{x = 0, y = 0, text = label .. size}}, n.z, x1, y1)
end

function work()
    local r = read(GAME.load)
    local n = type(r) == 'table' and r.now
    if not box(n) or not integer(n.zone) or type(n.use) ~= 'string' or not USES[n.use]
        or not integer(n.at) or not integer(n.since) or type(n.beds) ~= 'table' or type(n.boxes) ~= 'table' then
        return
    end
    if n.kx1 ~= nil and not (integer(n.kx1) and integer(n.ky1) and integer(n.kx2) and integer(n.ky2)) then return end
    local tick = read(GAME.tick)
    if not integer(tick) or (tick >= n.at and tick - n.at < DAY) or waits() then return end
    if tick < n.at then n.since = tick end
    n.at = tick

    if n.step == 'empty' then
        empty(r, tick)
    elseif n.step == 'close' then
        -- With kept beds, the open dormitory still covers the whole room. This is harmless.
        if not read(GAME.stands, n.zone) then finish(r, tick, 'the dormitory is gone')
        elseif (integer(n.keep) and n.keep > 0) or change(GAME.close, n.zone) then
            n.step, n.since = 'lay', tick
        end
    elseif n.step == 'lay' then
        local age = tick - n.since
        if age <= 14 * DAY and lay(n) then
            finish(r, tick)
        elseif age >= 14 * DAY and (not read(GAME.stands, n.zone) or change(GAME.open, n.zone)) then
            finish(r, tick, 'the new use could not be laid')
        end
    end
    change(GAME.save, r)
end

function section()
    pcall(work)
    local r = read(GAME.load)
    if type(r) ~= 'table' or r.on ~= true then return {mode = false} end
    local report = {mode = true, past = tail(table_or_empty(r.past), 5), waits = waits()}
    local n, tick = r.now, read(GAME.tick)
    if type(n) == 'table' and integer(n.since) and integer(tick) then
        report.now = {zone = n.zone, use = n.use, step = n.step, days = math.max(0, tick - n.since) // DAY}
    end

    local beds, dorms, offset = read(GAME.beds), read(GAME.dorms), read(GAME.off)
    if type(beds) ~= 'table' or type(dorms) ~= 'table' or not integer(offset) then return report end
    local total, owned, shared, by_dorm = 0, 0, 0, {}
    for _, b in ipairs(beds) do
        if not piece(b) or type(b.built) ~= 'boolean' then return report end
        if b.built then
            total = total + 1
            if b.owned == true then owned = owned + 1 end
            if integer(b.shared) then
                shared = shared + 1
                local count = by_dorm[b.shared] or {beds = 0, busy = 0}
                count.beds = count.beds + 1
                if b.busy == true then count.busy = count.busy + 1 end
                by_dorm[b.shared] = count
            end
        end
    end

    local summaries = {}
    for _, d in ipairs(dorms) do
        if not box(d) or not integer(d.id) then return report end
        local count = by_dorm[d.id] or {beds = 0, busy = 0}
        summaries[#summaries + 1] = {
            id = d.id, x = d.x1, y = d.y1, e = d.z + offset, w = d.x2 - d.x1 + 1, h = d.y2 - d.y1 + 1,
            beds = count.beds, busy = count.busy,
        }
    end
    table.sort(summaries, function(a, b) return a.id < b.id end)
    while #summaries > 6 do summaries[#summaries] = nil end
    report.dorms, report.beds, report.owned, report.shared = summaries, total, owned, shared
    return report
end

FEATURE = {
    name = 'dormuse',
    actions = {dormuse_begin = dormuse_begin, dormuse_mode = dormuse_mode},
    dry_ok = {dormuse_begin = true, dormuse_mode = true},
    sections = {dorm_use = section},
}
