--@module = true
PART_VERSION = '0.110.0'

local SIDES = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local function at(x, y, z) return xyz2pos(x, y, z) end

local function dry(t)
    return t and not (t.hidden or t.liquid or t.aquifer or t.feature or t.warm or t.designated)
end

local function floor(B, x, y, z)
    local t = B.tile_info(x, y, z)
    return dry(t) and t.shape == 'FLOOR' and t
end

local function distance(p, q)
    return math.max(math.abs(p.x - q.x), math.abs(p.y - q.y))
end

local function passable_entrance(G, e)
    if (G.GATES.closed or {})[e.id] then return false end
    for _, pieces in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(pieces) do
            local b = df.building.find(g.id)
            if not b or b:getBuildStage() < b:getMaxBuildStage() or G.piece_shut(g, b) ~= false then return false end
            if g.kind == 'bridge' and (b.gate_flags.raised or b.gate_flags.lowering or b.gate_flags.raising) then return false end
        end
    end
    return true
end

local function shelter_rows(B)
    local rows = reqscript('ai-walled-yards').hive_yards()
    local c = B.court_data()
    if c and c.secured and c.door then
        local zone = B.court_zone(c)
        local x, y, r = c.x, c.y, c.r
        rows[#rows + 1] = {x1 = x - r, x2 = x + r, y1 = y - r, y2 = y + r, z = c.z,
                           kind = 'garden court', gate = c.door, meeting = zone and zone.id,
                           hive_open = B.court_secure_scan(c).secured and B.court_door_locked(c) == false}
    end
    return rows
end

-- Keep a current interior reference. Walk groups alone can still include a locked door.
function context()
    local B, G, U = reqscript('ai-builder'), reqscript('ai-gates'), reqscript('ai-util')
    if df.global.plotinfo.alerts.civ_alert_idx ~= 0 or not G.GATES.scanned then return end
    local spots, unread = U.danger_spots_read()
    if unread ~= 0 or #spots > 0 then return end
    local home = G.fort_interior()
    if not home or not home.group or home.group == 0 then return end
    local gates = {}
    for _, e in ipairs(G.GATES.entrances) do
        if e.kind == 'surface' and passable_entrance(G, e) then gates[#gates + 1] = e end
    end
    if #gates == 0 then return end
    return {B = B, home = home, gates = gates, shelters = shelter_rows(B), groups = B.citizen_groups()}
end

local function near_gate(ctx, p, radius)
    for _, g in ipairs(ctx.gates) do
        if p.z == g.z and distance(p, g) <= radius then return true end
    end
    return false
end

local function home_route(ctx, p, radius)
    local B, home = ctx.B, ctx.home
    return B.walk_group(p.x, p.y, p.z) == home.group and near_gate(ctx, p, radius)
        and (not home.x or dfhack.maps.canWalkBetween(at(home.x, home.y, home.z), p) == true)
end

local function contains(yard, p)
    return p.z == yard.z and p.x > yard.x1 and p.x < yard.x2 and p.y > yard.y1 and p.y < yard.y2
end

local function gate_sides(yard)
    local g = yard.gate
    local dx = g.x == yard.x1 and 1 or g.x == yard.x2 and -1 or 0
    local dy = g.y == yard.y1 and 1 or g.y == yard.y2 and -1 or 0
    return at(g.x + dx, g.y + dy, yard.z), at(g.x - dx, g.y - dy, yard.z)
end

local function linked(ctx, yard, radius)
    if not yard.hive_open then return false end
    local B = ctx.B
    local inner, outer = gate_sides(yard)
    local a, b = floor(B, inner.x, inner.y, inner.z), floor(B, outer.x, outer.y, outer.z)
    return a and b and not (a.building or b.building)
        and home_route(ctx, inner, radius) and home_route(ctx, outer, radius)
end

local function clear(B, p)
    local t = floor(B, p.x, p.y, p.z)
    return t and not t.building and not dfhack.buildings.findAtTile(p) and t
end

local function sky(B, p)
    local t = B.tile_info(p.x, p.y, p.z)
    if t and t.outside == true then return true end
    for _, d in ipairs(SIDES) do
        t = B.tile_info(p.x + d[1], p.y + d[2], p.z)
        if t and t.outside == true then return true end
    end
    return false
end

local function unclaimed(B, yard, p)
    if B.work_at(p.x, p.y, p.z) or B.wagon_way_at(p.x, p.y, p.z) then return false end
    local zones = dfhack.buildings.findCivzonesAt(p)
    if zones == nil then return true end
    for _, z in ipairs(zones) do
        if z.id ~= yard.meeting then return false end
    end
    return true
end

-- Leave every walk that is open now connected after taking one flank tile.
local function walks(yard, open, omit)
    local first = gate_sides(yard)
    local function key(x, y) return x .. ',' .. y end
    local todo, seen, head = {first}, {[key(first.x, first.y)] = true}, 1
    while todo[head] do
        local p = todo[head]
        head = head + 1
        for _, d in ipairs(SIDES) do
            local x, y = p.x + d[1], p.y + d[2]
            local k = key(x, y)
            if open[k] and not seen[k] and not (omit and x == omit.x and y == omit.y) then
                seen[k] = true
                todo[#todo + 1] = at(x, y, yard.z)
            end
        end
    end
    return #todo, seen
end

function spot(ctx, hives, apart, radius, check)
    if not ctx then return nil, 'no safe return through an open fort gate' end
    local B = ctx.B
    for _, yard in ipairs(ctx.shelters) do
        if linked(ctx, yard, radius) then
            local spots, open = {}, {}
            for x = yard.x1 + 1, yard.x2 - 1 do
                for y = yard.y1 + 1, yard.y2 - 1 do
                    local p = at(x, y, yard.z)
                    if clear(B, p) then
                        open[x .. ',' .. y] = true
                        local gx, gy = yard.gate.x, yard.gate.y
                        local cx, cy = (yard.x1 + yard.x2) // 2, (yard.y1 + yard.y2) // 2
                        local flank = math.min(x - yard.x1, yard.x2 - x, y - yard.y1, yard.y2 - y) <= 2
                        if flank and x ~= gx and y ~= gy and x ~= cx and y ~= cy and distance(p, yard.gate) > 1 then
                            spots[#spots + 1] = p
                        end
                    end
                end
            end
            local count, seen = walks(yard, open)
            for _, p in ipairs(spots) do
                local spaced = true
                for _, b in ipairs(hives) do
                    if b.z == p.z and distance(p, {x = b.centerx, y = b.centery}) < apart then spaced = false; break end
                end
                if spaced and seen[p.x .. ',' .. p.y] and home_route(ctx, p, radius) and sky(B, p) and unclaimed(B, yard, p)
                        and walks(yard, open, p) == count - 1 and check(p) then
                    return {x = p.x, y = p.y, z = p.z, shelter = yard.kind}
                end
            end
        end
    end
    return nil, 'no free reachable flank in a completed shelter'
end

local function shelter_open(ctx, p, radius)
    for _, yard in ipairs(ctx.shelters) do
        if contains(yard, p) and not linked(ctx, yard, radius) then return false end
    end
    return true
end

function access(ctx, p, radius, installed_shelter)
    if not ctx or not near_gate(ctx, p, radius) or not shelter_open(ctx, p, radius) then return false end
    if installed_shelter then
        local found = false
        for _, yard in ipairs(ctx.shelters) do
            if yard.kind == installed_shelter and contains(yard, p) then found = true; break end
        end
        if not found then return false end
    end
    for _, d in ipairs(SIDES) do
        local q = at(p.x + d[1], p.y + d[2], p.z)
        if clear(ctx.B, q) and home_route(ctx, q, radius) then return true end
    end
    return false
end

-- DF picks the source. Every reachable wild source has to pass before a hive can ask.
function colonies(ctx, positions, radius)
    if not ctx then return 0, false end
    local B, count, unsafe = ctx.B, 0, false
    for _, p in ipairs(positions) do
        local reachable, safe = false, false
        for dx = -1, 1 do for dy = -1, 1 do
            local q = at(p.x + dx, p.y + dy, p.z)
            local g = B.walk_group(q.x, q.y, q.z)
            if g == ctx.home.group or ctx.groups[g] then
                reachable = true
                if clear(B, q) and home_route(ctx, q, radius) and shelter_open(ctx, q, radius) then safe = true end
            end
        end end
        if safe and near_gate(ctx, p, radius) and shelter_open(ctx, p, radius) then count = count + 1
        elseif reachable then unsafe = true end
    end
    return count, not unsafe
end

function jobs(b, install, gather, remove)
    local pending = {}
    for _, j in ipairs(b.jobs or {}) do
        if install and j.job_type == df.job_type.InstallColonyInHive or gather and j.job_type == df.job_type.CollectHiveProducts then
            pending[#pending + 1] = j
        end
    end
    if not remove then return #pending end
    local cancelled = 0
    for _, j in ipairs(pending) do
        local ok, removed = pcall(dfhack.job.removeJob, j)
        if ok and removed ~= false then cancelled = cancelled + 1 end
    end
    return #pending, cancelled
end
