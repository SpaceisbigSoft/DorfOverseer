--@ module = true
-- Read-only apron and ditch plans. The caller supplies a fresh map and walk snapshot.
VERSION_MARK = '0.110.0'

local MIN_ARM, MAX_ARM = 3, 5 -- the lengths used by ai-gates-wings
local WALK_LIMIT, TOTAL_LINK_READS = 1024, 16000 -- guesses: bounded proofs, never assumed safe at the cap
local BED_CLEARANCE = 9
local LANE_DEPTH = 5 -- two paved tiles, the ditch, its return, and the clear end beyond it
local ROCK = {STONE = true, MINERAL = true, LAVA_STONE = true}
local SURFACE = {FLOOR = true, WALL = true, EMPTY = true}

local function point(x, y, z) return {x = x, y = y, z = z} end
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local function at_z(p, dz) return point(p.x, p.y, p.z + dz) end
local function integer(n) return type(n) == 'number' and math.tointeger(n) ~= nil end
local function positioned(p)
    return type(p) == 'table' and integer(p.x) and integer(p.y) and integer(p.z)
end

local function refuse(why, p)
    error(why .. (p and (' at %s'):format(key(p)) or ''), 0)
end

local function point_list(list, why, nonempty)
    if type(list) ~= 'table' or (nonempty and #list == 0) then refuse(why) end
    for i, p in pairs(list) do
        if not (integer(i) and i >= 1 and i <= #list and positioned(p)) then refuse(why) end
    end
    for i = 1, #list do if not positioned(list[i]) then refuse(why) end end
    return list
end

local function reader(snapshot)
    if type(snapshot) ~= 'table' or type(snapshot.tile) ~= 'function' or type(snapshot.claim) ~= 'function'
            or type(snapshot.links) ~= 'function' then
        refuse('dry-front snapshot is incomplete')
    end
    local c = {seen = {}, link_cache = {}, link_reads = 0, done = snapshot.done or 0}
    c.inside = point_list(snapshot.inside, 'fort anchors are unreadable', true)
    c.outside = point_list(snapshot.outside, 'outside exits are unreadable', true)
    c.beds = point_list(snapshot.occupied_beds, 'occupied beds are unreadable')
    if not integer(c.done) or c.done < 0 then refuse('completed job prefix is invalid') end
    local limit = snapshot.walk_limit
    if limit ~= nil and (not integer(limit) or limit < 1) then refuse('walk limit is invalid') end
    c.walk_limit = math.min(limit or WALK_LIMIT, WALK_LIMIT)
    function c.tile(p)
        local k = key(p)
        if c.seen[k] == nil then
            local ok, t = pcall(snapshot.tile, p.x, p.y, p.z)
            c.seen[k] = ok and type(t) == 'table' and t or false
        end
        return c.seen[k]
    end
    function c.claim(p, role)
        local ok, claim = pcall(snapshot.claim, p.x, p.y, p.z, role)
        if not ok or claim == nil then refuse('claims are unreadable', p) end
        if claim ~= false then refuse(type(claim) == 'string' and claim or 'another use is claimed', p) end
    end
    function c.links(p, cuts, mode, reverse)
        local cache_key = mode .. (reverse and ':back:' or ':out:') .. key(p)
        local cached = c.link_cache[cache_key]
        if cached then return cached end
        c.link_reads = c.link_reads + 1
        if c.link_reads > TOTAL_LINK_READS then refuse('walk proof capped', p) end
        local ok, links, complete = pcall(snapshot.links, p, cuts, mode, reverse)
        if not ok or complete ~= true or type(links) ~= 'table' or #links > 26 then refuse('walk proof incomplete', p) end
        point_list(links, 'walk proof incomplete')
        for _, n in ipairs(links) do
            if key(p) == key(n) or math.max(math.abs(p.x - n.x), math.abs(p.y - n.y), math.abs(p.z - n.z)) > 1 then
                refuse('walk proof has a nonadjacent link', p)
            end
        end
        c.link_cache[cache_key] = links
        return links
    end
    return c
end

local function dry(c, p)
    local t = c.tile(p)
    if not t or type(t.shape) ~= 'string' or type(t.material) ~= 'string' or t.hidden ~= false then
        refuse('terrain is hidden or unreadable', p)
    end
    if t.liquid == true or t.magma == true then refuse('water or magma', p) end
    if t.aquifer == true then refuse('aquifer', p) end
    if t.feature == true or t.warm == true then refuse('a feature or warm rock', p) end
    if t.liquid ~= false or t.aquifer ~= false or t.feature ~= false then refuse('terrain hazards are unreadable', p) end
    return t
end

local function free(t)
    return t.bridge == false and t.building == false and t.designated == false
end

local function rock(t)
    return free(t) and ROCK[t.material] and not (t.interior or t.tunnel or t.cavern)
end

local function outside_floor(c, p)
    local t = dry(c, p)
    if not (t.outside == true and t.shape == 'FLOOR' and free(t)) then refuse('clear exterior access required', p) end
    return t
end

local function empty_above(c, p)
    local upper = at_z(p, 1)
    local t = dry(c, upper)
    if not (t.shape == 'EMPTY' and free(t)) then refuse('headroom or overhead support at risk', upper) end
end

local function standing_arms(front, c)
    if not positioned(front) or front.standing ~= true or not (integer(front.dx) and integer(front.dy))
            or math.abs(front.dx) + math.abs(front.dy) ~= 1 or type(front.arms) ~= 'table' or #front.arms ~= 2 then
        refuse('a finished gatehouse and surveyed outward axis are required')
    end
    local dx, dy, px, py = front.dx, front.dy, -front.dy, front.dx
    local arms = {{}, {}}
    for _, arm in ipairs(front.arms) do
        point_list(arm, 'standing wall arms are unreadable', true)
        if #arm > MAX_ARM then refuse('wall arm exceeds surveyed length') end
        for _, w in ipairs(arm) do
            local x, y = w.x - front.x, w.y - front.y
            local v = x * px + y * py
            if w.z ~= front.z or x * dx + y * dy ~= 0 or math.abs(v) < 2 then
                refuse('the two wall arms must flank the gate', w)
            end
            local side = arms[v < 0 and 1 or 2]
            if side[math.abs(v)] then refuse('a wall arm tile is recorded twice', w) end
            local t = dry(c, w)
            if not (t.shape == 'WALL' and t.material == 'CONSTRUCTION' and t.bridge == false) then
                refuse('a recorded wall arm is no longer standing', w)
            end
            side[math.abs(v)] = point(w.x, w.y, w.z)
        end
    end
    local ordered = {{}, {}}
    for i, arm in ipairs(arms) do
        local n = 2
        while arm[n] do
            ordered[i][#ordered[i] + 1] = arm[n]
            n = n + 1
        end
        if #ordered[i] < MIN_ARM then refuse('both wall arms must stand continuously') end
        for v in pairs(arm) do if v >= n then refuse('both wall arms must stand continuously') end end
        if #ordered[i] > MAX_ARM then refuse('wall arm exceeds surveyed length') end
    end
    return ordered, px, py
end

local function add(list, have, p)
    local k = key(p)
    if not have[k] then list[#list + 1], have[k] = p, true end
end

local function geometry(front, c, apron_only)
    local arms, px, py = standing_arms(front, c)
    local p = {front = point(front.x, front.y, front.z), pave = {}, cut = {}, jobs = {}, work = {}, support = {},
        access = {}, approach = {}, bypasses = {{}, {}}, footprint = {}}
    p.front.dx, p.front.dy, p.front.standing, p.front.arms = front.dx, front.dy, true, arms
    local function at(u, v)
        return point(front.x + u * front.dx + v * px, front.y + u * front.dy + v * py, front.z)
    end
    local cut_keys, have_work, have_support, have_access = {}, {}, {}, {}
    local function job(kind, cell, stand)
        cell.kind, cell.stands = kind, {stand}
        p[kind][#p[kind] + 1] = cell
        add(p.work, have_work, cell)
        add(p.access, have_access, stand)
        add(p.access, have_access, at_z(stand, 1))
        add(p.work, have_work, at_z(cell, 1))
        add(p.support, have_support, at_z(stand, -1))
        if kind == 'cut' then
            cut_keys[key(cell)] = true
            add(p.work, have_work, at_z(cell, -1))
            add(p.support, have_support, at_z(cell, -2))
        else
            add(p.support, have_support, at_z(cell, -1))
        end
    end
    -- From each wall outward: two paved rows, a ditch across the face and one outer return.
    for i, arm in ipairs(arms) do
        local side = i == 1 and -1 or 1
        for n = 2, #arm + 1 do
            local v = n * side
            job('pave', at(1, v), at(2, v))
            job('pave', at(2, v), at(1, v))
            if not apron_only then job('cut', at(3, v), at(2, v)) end
        end
        if not apron_only then job('cut', at(4, side * (#arm + 1)), at(LANE_DEPTH, side * (#arm + 1))) end
        -- Three lanes past each end, one more tile deep than the return.
        for n = #arm + 2, #arm + 4 do
            for u = 1, LANE_DEPTH do p.bypasses[i][#p.bypasses[i] + 1] = at(u, n * side) end
        end
    end
    for _, list in ipairs({p.pave, p.cut}) do for _, cell in ipairs(list) do p.jobs[#p.jobs + 1] = cell end end
    for v = -1, 1 do for u = 1, LANE_DEPTH do p.approach[#p.approach + 1] = at(u, v) end end
    local function room_to_walk(list)
        for _, cell in ipairs(list) do add(p.access, have_access, at_z(cell, 1)) end
    end
    room_to_walk(p.approach)
    for _, bypass in ipairs(p.bypasses) do room_to_walk(bypass) end
    -- A cut may expose a side tile or remove its support. Keep and check this ring at all three levels.
    local pocket, have_pocket = {}, {}
    for _, cell in ipairs(p.cut) do
        for dx = -1, 1 do for dy = -1, 1 do
            if dx ~= 0 or dy ~= 0 then
                local n = point(cell.x + dx, cell.y + dy, cell.z)
                if not cut_keys[key(n)] then
                    for dz = -2, 0 do add(p.access, have_access, at_z(n, dz)) end
                    add(pocket, have_pocket, n)
                end
            end
        end end
    end
    for _, bank in ipairs(pocket) do
        local t = dry(c, bank)
        if t.shape == 'FLOOR' or t.shape == 'WALL' then add(p.support, have_support, at_z(bank, -1)) end
    end
    local footprint = {}
    for _, list in ipairs({p.work, p.support, p.approach, p.bypasses[1], p.bypasses[2], p.access}) do
        for _, cell in ipairs(list) do add(p.footprint, footprint, cell) end
    end
    return p, pocket
end

local function check_claims(plan, c)
    local checked = {}
    local function claim(list, role)
        for _, p in ipairs(list) do
            local k = key(p)
            if not checked[k] then
                c.claim(p, role)
                checked[k] = true
            end
        end
    end
    claim(plan.work, 'work')
    claim(plan.support, 'support')
    claim(plan.approach, 'approach')
    for _, bypass in ipairs(plan.bypasses) do claim(bypass, 'bypass') end
    claim(plan.access, 'access')
    for _, p in ipairs(plan.footprint) do
        for _, bed in ipairs(c.beds) do
            if math.max(math.abs(p.x - bed.x), math.abs(p.y - bed.y), math.abs(p.z - bed.z)) <= BED_CLEARANCE then
                refuse('occupied bed within nine tiles', p)
            end
        end
    end
end

local function inspect(plan, pockets, c)
    check_claims(plan, c)
    for _, list in ipairs({plan.approach, plan.bypasses[1], plan.bypasses[2]}) do
        for _, p in ipairs(list) do outside_floor(c, p); empty_above(c, p) end
    end
    local targets, seen = {}, {}
    for _, p in ipairs(pockets) do
        local t = dry(c, p)
        if not SURFACE[t.shape] then refuse('actual surface bank is not flat, open air or wall', p) end
        if t.shape == 'FLOOR' or t.shape == 'WALL' then
            local footing = at_z(p, -1)
            local under = dry(c, footing)
            if not (rock(under) and under.shape == 'WALL') then refuse('no solid support beneath the bank', footing) end
        end
        if t.shape == 'FLOOR' then add(targets, seen, p) end
    end
    for i, job in ipairs(plan.jobs) do
        local t = dry(c, job)
        local below, stand = at_z(job, -1), job.stands[1]
        local b = dry(c, below)
        empty_above(c, job)
        outside_floor(c, stand)
        empty_above(c, stand)
        local footing = at_z(stand, -1)
        local s = dry(c, footing)
        if not (rock(s) and s.shape == 'WALL') then refuse('no orthogonal rock support for the stand', footing) end
        if job.kind == 'pave' then
            if not (t.outside == true and t.shape == 'FLOOR' and free(t)) or (i <= c.done and t.stone_paving ~= true)
                    or (i > c.done and t.material == 'CONSTRUCTION') then
                refuse('stone paving or suitable ground could not be verified', job)
            end
            if not (rock(b) and b.shape == 'WALL') then refuse('paving has no solid rock support', below) end
        else
            add(targets, seen, job)
            if i <= c.done then
                if not (free(t) and (t.shape == 'EMPTY' or t.shape == 'RAMP_TOP')) then refuse('the saved cut changed', job) end
                if not (rock(b) and (b.shape == 'FLOOR' or b.shape == 'RAMP')) then refuse('ditch bottom is not bare rock', below) end
            else
                if not (free(t) and t.outside == true and t.shape == 'FLOOR' and (ROCK[t.material] or t.material == 'SOIL')) then
                    refuse('cut needs clear exterior ground', job)
                end
                if not (rock(b) and b.shape == 'WALL') then refuse('the cut cannot leave a bare rock bottom', below) end
            end
            local base = at_z(job, -2)
            local under = dry(c, base)
            if not (rock(under) and under.shape == 'WALL') then refuse('no solid rock two levels below the cut', base) end
        end
        add(targets, seen, stand)
    end
    for _, list in ipairs({c.inside, plan.approach, plan.bypasses[1], plan.bypasses[2]}) do
        for _, p in ipairs(list) do add(targets, seen, p) end
    end
    for _, p in ipairs(plan.access) do
        if not free(dry(c, p)) then refuse('a building, bridge or designation occupies the access footprint', p) end
    end
    return targets
end

local function walkable(c, p)
    local t = c.tile(p)
    return t and type(t.shape) == 'string' and type(t.material) == 'string' and t.hidden == false
        and t.liquid == false and t.aquifer == false and t.feature == false and not (t.magma or t.warm)
end

local function travel(c, targets, cuts, reverse)
    local start = c.inside[1]
    local want, exits, left = {}, {}, 0
    for _, p in ipairs(targets) do
        local k = key(p)
        if not cuts[k] and not want[k] then want[k] = true; left = left + 1 end
    end
    for _, p in ipairs(c.outside) do
        local t = c.tile(p)
        if walkable(c, p) and t.outside == true and not cuts[key(p)] then exits[key(p)] = true end
    end
    if not next(exits) or not walkable(c, start) then refuse('fort anchor or safe outside exit is unreadable') end
    local seen, queue, head, reached_exit = {[key(start)] = true}, {start}, 1, false
    while head <= #queue do
        local p = queue[head]
        local k = key(p)
        if want[k] then left = left - 1 end
        reached_exit = reached_exit or exits[k]
        if left == 0 and reached_exit then return end
        for _, n in ipairs(c.links(p, cuts, 'live', reverse)) do
            local nk = key(n)
            if not seen[nk] and not cuts[nk] and walkable(c, n) then
                if #queue >= c.walk_limit then refuse('walk proof capped', n) end
                seen[nk], queue[#queue + 1] = true, n
            end
        end
        head = head + 1
    end
    refuse(reverse and 'no safe worker return or pocket exit' or 'no safe exit or worker approach from the fort')
end

local function cut_paths(plan, c, cuts, targets)
    -- Any new edge due to these flat cuts is incident to a changed column. Never let a new landing
    -- reach other lower ground. Check each surface landing from outside without using the altered columns.
    local z = plan.front.z
    local surface, have_surface = {}, {}
    local function changed(p)
        return (p.z == z or p.z == z - 1) and cuts[key(point(p.x, p.y, z))]
    end
    local function sealed(p)
        for _, n in ipairs(c.links(p, cuts, 'closed', false)) do
            if not changed(n) then
                local t = dry(c, n)
                if n.z ~= z or t.outside ~= true or t.interior or t.tunnel or t.cavern then
                    refuse('new outside path to underground or fort ground with gates closed', n)
                end
                add(surface, have_surface, n)
            end
        end
    end
    local bottoms, reached, entries = {}, {}, {}
    for _, p in ipairs(plan.cut) do
        if cuts[key(p)] then bottoms[key(at_z(p, -1))] = true end
    end
    for _, p in ipairs(plan.cut) do
        if cuts[key(p)] then
            local below = at_z(p, -1)
            sealed(p)
            sealed(below)
            for _, n in ipairs(c.links(below, cuts, 'live', true)) do
                local k = key(n)
                if not cuts[k] and not bottoms[k] then add(entries, reached, below); break end
            end
        end
    end
    if #surface > 0 then
        local pending, seen, queue, head = #surface, {}, {}, 1
        local function exterior(p)
            local t = c.tile(p)
            return walkable(c, p) and t.outside == true and not (t.interior or t.tunnel or t.cavern)
        end
        for _, p in ipairs(c.outside) do if not changed(p) and exterior(p) then add(queue, seen, p) end end
        if #queue > c.walk_limit then refuse('closed-gate outside walk capped') end
        while head <= #queue do
            local p = queue[head]
            if have_surface[key(p)] then pending = pending - 1 end
            if pending == 0 then break end
            for _, n in ipairs(c.links(p, cuts, 'closed', false)) do
                if not seen[key(n)] and not changed(n) and exterior(n) then
                    if #queue >= c.walk_limit then refuse('closed-gate outside walk capped', n) end
                    add(queue, seen, n)
                end
            end
            head = head + 1
        end
        if pending > 0 then refuse('new outside path reaches a pocket without an existing closed-gate outside route') end
    end
    -- Any part of the ditch a walker can enter is a pocket whose return must also be proved.
    local head = 1
    while head <= #entries do
        if #entries > c.walk_limit then refuse('ditch pocket walk capped') end
        local p = entries[head]
        targets[#targets + 1] = p
        for _, n in ipairs(c.links(p, cuts, 'live', false)) do
            if bottoms[key(n)] then add(entries, reached, n) end
        end
        head = head + 1
    end
end

local function check_lanes(plan, c, cuts)
    local function linked(p, q)
        local k = key(q)
        for _, n in ipairs(c.links(p, cuts, 'live', false)) do if key(n) == k then return true end end
        return false
    end
    for _, list in ipairs({plan.approach, plan.bypasses[1], plan.bypasses[2]}) do
        for i = 1, #list do
            -- Each of the three lanes is listed over five tiles from the bridge outward.
            if i % LANE_DEPTH ~= 0 and not (linked(list[i], list[i + 1]) and linked(list[i + 1], list[i])) then
                refuse('the gate approach or an end bypass has lost a walk link', list[i])
            end
        end
    end
end

local function prove(plan, pockets, c, stage)
    if not integer(stage) or stage < c.done or stage > #plan.jobs then refuse('job prefix is invalid') end
    local fixed_targets = inspect(plan, pockets, c)
    local cuts = {}
    for i = 0, stage do
        local job = plan.jobs[i]
        if job and job.kind == 'cut' then
            cuts[key(job)] = true
            c.link_cache = {}
        end
        if i >= c.done then
            local targets = {table.unpack(fixed_targets)}
            if next(cuts) then cut_paths(plan, c, cuts, targets) end
            check_lanes(plan, c, cuts)
            travel(c, targets, cuts, false)
            travel(c, targets, cuts, true)
        end
    end
end

local function equal(a, b)
    if type(a) ~= type(b) then return false end
    if type(a) ~= 'table' then return a == b end
    for k, v in pairs(a) do if not equal(v, b[k]) then return false end end
    for k in pairs(b) do if a[k] == nil then return false end end
    return true
end

-- front is the bridge center, surveyed outward unit axis and the two sets of live wall tiles.
-- Tile flags use ai-builder.tile_info names, plus a checked bridge flag and stone_paving for verified own stone Cf.
-- snapshot.claim(x, y, z, role) returns false for clear, a reason for occupied, or nil if unread.
-- snapshot.links(point, surface_cut_keys, mode, reverse) returns linked points and true for a complete read.
-- The modes are live and closed. Links must account for projected cuts and give incoming links if reverse is true.
-- snapshot.inside/outside/occupied_beds list known fort anchors, safe exits and occupied beds as xyz points.
function plan(front, snapshot)
    local ok, result = pcall(function()
        local c = reader(snapshot)
        if c.done ~= 0 then refuse('a new plan cannot start with completed jobs') end
        local p, pockets = geometry(front, c)
        prove(p, pockets, c, #p.jobs)
        return p
    end)
    if ok then return result, nil end
    return nil, result
end

-- stage is the number of jobs in the prefix to project. snapshot.done is the live, completed prefix.
function validate_stage(saved, snapshot, stage)
    local ok, why = pcall(function()
        if type(saved) ~= 'table' then refuse('saved dry-front plan is unreadable') end
        local c = reader(snapshot)
        local p, pockets = geometry(saved.front, c)
        if not equal(p, saved) then refuse('saved dry-front footprint differs from its surveyed plan') end
        prove(p, pockets, c, stage == nil and #p.jobs or stage)
    end)
    if ok then return true, nil end
    return nil, why
end

-- Paving stands on its own. The future ditch leaves no claim until it has its own live proof.
function plan_apron(front, snapshot)
    local ok, result = pcall(function()
        local c = reader(snapshot)
        if c.done ~= 0 then refuse('a new apron cannot start with completed jobs') end
        local p, pockets = geometry(front, c, true)
        prove(p, pockets, c, #p.pave)
        return p
    end)
    if ok then return result, nil end
    return nil, result
end

function validate_apron(saved, snapshot)
    local ok, why = pcall(function()
        local c = reader(snapshot)
        local p, pockets = geometry(saved.front, c, true)
        if not equal(p, saved) then refuse('the saved apron footprint differs from its surveyed plan') end
        prove(p, pockets, c, #p.pave)
    end)
    if ok then return true, nil end
    return nil, why
end
