--@ module = true
PART_VERSIONS = {['ai-apron-canopy'] = '0.110.0'}

local KEY = 'ai-overseer/apron-canopy'
local SLICE, HOLD, WATCH = 32, 3600, 20 -- guesses: plants per slice, ticks between sweeps and alarm looks
local BED_CLEARANCE = 9
local timer
GAME = GAME or {}

local function util() return reqscript('ai-util') end
local function plant_at(p) return dfhack.maps.getPlantAtTile(p.x, p.y, p.z) end
local function same(p, q) return p.x == q.x and p.y == q.y and p.z == q.z end

function GAME.tick() return util().abs_tick() end
function GAME.load() return util().site_get(KEY, {}) end
function GAME.save(state) return util().site_put(KEY, state) end
function GAME.count() return #df.global.world.plants.all end

local function tree(p)
    local t = p and p.tree_info
    if not t then return end
    local pos = p.pos
    return {x = pos.x, y = pos.y, z = pos.z, mat = p.material, height = t.body_height,
            rx = t.dim_x // 2, ry = t.dim_y // 2}
end

function GAME.root(i) return tree(df.global.world.plants.all[i]) end
function GAME.live(p) return tree(plant_at(p)) end

function GAME.walls()
    local out, seen = {}, {}
    local function add(x, y, z)
        x, y, z = math.tointeger(x), math.tointeger(y), math.tointeger(z)
        if not (x and y and z) then return end
        local key = ('%d,%d,%d'):format(x, y, z)
        if seen[key] then return end
        seen[key] = true
        out[#out + 1] = {x = x, y = y, z = z}
    end
    local gates = reqscript('ai-gates')
    for _, list in pairs(gates.wing_records()) do
        for _, p in ipairs(list) do add(p:match('^(-?%d+),(-?%d+),(-?%d+)$')) end
    end
    for _, e in ipairs(gates.GATES.entrances or {}) do
        local bridge = e.gatehouse_bridge
        local h = bridge and e.gatehouse == 'standing' and gates.lid_hatch(e)
        if h and h.z == bridge.z and (h.x == bridge.x or h.y == bridge.y) then
            local dx, dy = bridge.x - h.x, bridge.y - h.y
            local len = math.abs(dx) + math.abs(dy)
            if len > 0 and len <= 8 then -- guess: cap a stale bridge-to-hatch read
                dx, dy = dx // len, dy // len
                add(h.x - dx, h.y - dy, h.z)
                for i = -1, len do
                    add(h.x + i * dx + dy, h.y + i * dy + dx, h.z)
                    add(h.x + i * dx - dy, h.y + i * dy - dx, h.z)
                end
            end
        end
    end
    local front = reqscript('ai-dry-front-claims').load()
    local arms = front and front.plan and front.plan.front and front.plan.front.arms
    for _, arm in ipairs(arms or {}) do
        for _, p in ipairs(arm) do add(p.x, p.y, p.z) end
    end
    return out
end

function GAME.wall(w)
    local t = reqscript('ai-gates').tile(w.x, w.y, w.z)
    return t and not t.hidden and t.material == 'CONSTRUCTION' and t.shape == 'WALL'
end

function GAME.branch(p, x, y, z)
    local t = reqscript('ai-gates').tile(x, y, z)
    if not t or t.hidden or t.material ~= 'TREE' or (t.shape ~= 'BRANCH' and t.shape ~= 'TRUNK_BRANCH') then return false end
    local plant = dfhack.maps.getPlantAtTile(x, y, z)
    return plant and same(plant.pos, p)
end

local function crosses(p, walls)
    for _, w in ipairs(walls) do
        local z = w.z + 1
        if z > p.z and z < p.z + p.height and math.abs(w.x - p.x) <= p.rx and math.abs(w.y - p.y) <= p.ry
            and GAME.wall(w) and GAME.branch(p, w.x, w.y, z) then
            -- Check both sides of the wall at its top, using three tiles of this tree.
            for _, axis in ipairs({{1, 0}, {0, 1}}) do
                local ax, ay, bx, by = w.x - axis[1], w.y - axis[2], w.x + axis[1], w.y + axis[2]
                if GAME.branch(p, ax, ay, z) and GAME.branch(p, bx, by, z)
                    and not GAME.wall({x = ax, y = ay, z = w.z}) and not GAME.wall({x = bx, y = by, z = w.z}) then return true end
            end
        end
    end
    return false
end

function GAME.quiet()
    if reqscript('ai-feat-wood').alarmed() or reqscript('ai-status').is_halted() then return false end
    local dangers = reqscript('ai-feat-gates').read_dangers()
    return type(dangers) == 'table' and #dangers == 0
end

local fell_job

function GAME.clear(p, pending)
    local cutting = pending and fell_job(p)
    local cutter = cutting and dfhack.job.getWorker(cutting)
    local grove = reqscript('ai-forestry').grove_rect()
    local x1, x2, y1, y2 = p.x - p.rx, p.x + p.rx, p.y - p.ry, p.y + p.ry
    if grove and grove.z == p.z and grove.x1 <= x2 and grove.x2 >= x1 and grove.y1 <= y2 and grove.y2 >= y1 then return false end
    for _, u in ipairs(df.global.world.units.active) do
        if not dfhack.units.isDead(u) then
            local q, job = u.pos, u.job.current_job
            local gap = math.max(x1 - q.x, q.x - x2, y1 - q.y, q.y - y2, p.z - q.z, q.z - (p.z + p.height - 1))
            local working = cutter and cutter.id == u.id and job and job.id == cutting.id and q.z == p.z
            if (gap <= 0 and not working) or (gap < BED_CLEARANCE and job and job.job_type == df.job_type.Sleep) then
                return false
            end
        end
    end
    local claimed = reqscript('ai-wagon-way').claim_reader()
    for x = x1, x2 do
        for y = y1, y2 do
            for z = p.z - 1, p.z + p.height - 1 do
                if claimed(x, y, z) then return false end
            end
        end
    end
    local front, read = reqscript('ai-dry-front-claims').load()
    if not read then return false end
    local job = front and front.pending and front.plan and front.plan.pave[(front.done or 0) + 1]
    local function near_work(q)
        return q.x >= x1 and q.x <= x2 and q.y >= y1 and q.y <= y2 and q.z >= p.z - 1 and q.z < p.z + p.height
    end
    if job and (near_work(job) or near_work(job.stands[1])) then return false end
    return true
end

function pending_blocker()
    local p = GAME.load().pending
    if not p then return end
    return function(x, y, z)
        return math.abs(p.x - x) <= p.rx and math.abs(p.y - y) <= p.ry and z >= p.z - 1 and z < p.z + p.height
    end
end

fell_job = function(p)
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and j.job_type == df.job_type.FellTree then
            local q = j.pos
            if same(p, q) then return j end
            -- A wide trunk can carry the job on a tile other than the root.
            if math.abs(q.x - p.x) <= p.rx and math.abs(q.y - p.y) <= p.ry then
                local plant = plant_at(q)
                if plant and same(p, plant.pos) then return j end
            end
        end
        link = link.next
    end
end

function GAME.ready(p)
    local plant, forest = plant_at(p), reqscript('ai-forestry')
    local kind, where = forest.tile_class(p.x, p.y, p.z)
    if kind ~= 'tree' or where ~= 'surface' or not plant or not dfhack.designations.canMarkPlant(plant) or fell_job(p) then return false end
    local wood = reqscript('ai-feat-wood')
    local wild = reqscript('ai-feat-tree').report()
    if type(wild.savagery) ~= 'number' then return false end
    if wild.savagery > 65 then
        local jobs = wood.fell_jobs()
        if not jobs or not wild.min or not wild.counter or wild.min - wild.counter < 100 * (#jobs + 1) then return false end
    end
    for _, u in ipairs((wood.cutters())) do
        if forest.tree_reachable(u.pos, p.x, p.y, p.z) then return true end
    end
    return false
end

function GAME.marked(p) return dfhack.designations.isPlantMarked(plant_at(p)) or fell_job(p) ~= nil end
function GAME.mark(p) reqscript('ai-builder').fell_tree(p.x, p.y, p.z) end
function GAME.unmark(p)
    local j = fell_job(p)
    if j and dfhack.job.removeJob(j) == false then return false end
    local plant = plant_at(p)
    if dfhack.designations.isPlantMarked(plant) then dfhack.designations.unmarkPlant(plant) end
    return not GAME.marked(p)
end

local function matching(p)
    local live = GAME.live(p)
    return live and same(p, live) and p.mat == live.mat and p.height == live.height and p.rx == live.rx and p.ry == live.ry
end

local function resting(state, now)
    local deadline = state.next_at
    return type(deadline) == 'number' and type(now) == 'number' and now < deadline and deadline - now <= HOLD
end

function guard(stop)
    local state = GAME.load()
    local p = state.pending
    if not p then return false end
    local live = GAME.live(p)
    if live and same(p, live) and p.mat == live.mat and GAME.marked(live) then
        local ok, keep = pcall(function()
            return not stop and resting(state, GAME.tick()) and matching(p) and GAME.quiet() and GAME.clear(live, true)
        end)
        if ok and keep then return true end
        if not GAME.unmark(live) then return true end
    end
    state.pending = nil
    return not GAME.save(state)
end

function GAME.watch()
    if timer then return end
    local ok, again = pcall(guard)
    if not ok or again then
        timer = dfhack.timeout(WATCH, 'ticks', function() timer = nil; GAME.watch() end)
    end
end

function unload() timer = nil end

local function sweep(a)
    if a.stop == true then
        local active = a.dry_run ~= true and guard(true)
        return {ok = not active, waiting = active or nil}
    end
    if (tonumber(a.count) or 0) < 1 then return {ok = false, error = 'no felling allowance'} end
    if not GAME.quiet() then return {ok = false, waiting = true, error = 'danger or alarm'} end
    local state, now = GAME.load(), GAME.tick()
    if state.pending or resting(state, now) then
        return {ok = false, waiting = true, error = 'the canopy sweep is resting'}
    end
    local walls, n = GAME.walls(), GAME.count()
    if #walls == 0 then return {ok = false, waiting = true, error = 'no saved gate wall flanks'} end
    local first = math.min(state.cursor or 0, n)
    local last = math.min(first + SLICE, n)
    for i = first, last - 1 do
        local p = GAME.root(i)
        if p and crosses(p, walls) and matching(p) and GAME.ready(p) and GAME.clear(p) then
            if a.dry_run then return {ok = true, dry_run = true, tree = p} end
            if not GAME.quiet() then return {ok = false, waiting = true, error = 'danger or alarm'} end
            state.pending, state.cursor, state.next_at = p, i + 1, now + HOLD
            if not GAME.save(state) then return {ok = false, waiting = true, error = 'could not save the owned mark'} end
            local placed = pcall(GAME.mark, p)
            GAME.watch()
            if placed and GAME.marked(p) then return {ok = true, tree = p} end
            return {ok = false, waiting = true, error = 'tree mark not seen'}
        end
    end
    if not a.dry_run then
        state.cursor, state.next_at = last < n and last or 0, last == n and now + HOLD or nil
        GAME.save(state)
    end
    return {ok = false, waiting = true, error = last < n and 'checking more trees' or 'no safe canopy crossing'}
end

function step(a)
    local ok, result = pcall(sweep, a)
    return ok and result or {ok = false, waiting = true, error = 'could not read the apron canopy'}
end

function report()
    local state = GAME.load()
    local next_at = state.next_at
    return {pending = state.pending ~= nil, next_at = next_at, walls = #GAME.walls()}
end
