--@ module = true
PART_VERSIONS = {['ai-dry-front-game'] = '0.110.0'}

local KEY = 'ai-overseer/dry-front'
local STONE = {STONE = true, MINERAL = true, LAVA_STONE = true}
local WALK = {FLOOR = true, BOULDER = true, PEBBLES = true, STAIR_UPDOWN = true, STAIR_UP = true, STAIR_DOWN = true}
local UP, DOWN = {STAIR_UP = true, STAIR_UPDOWN = true}, {STAIR_DOWN = true, STAIR_UPDOWN = true}
local DIRS = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
GAME = {}

local function U() return reqscript('ai-util') end
local function B() return reqscript('ai-builder') end
local function G() return reqscript('ai-gates') end
local function W() return reqscript('ai-wagon-way') end
local function at(x, y, z) return {x = x, y = y, z = z} end
local function same(p, q) return p.x == q.x and p.y == q.y and p.z == q.z end
local function id(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local function pos(p) return xyz2pos(p.x, p.y, p.z) end
local function building(p) return dfhack.buildings.findAtTile(pos(p)) end
local function tile(p) return B().tile_info(p.x, p.y, p.z) end
local function standing(b) return b:getBuildStage() >= b:getMaxBuildStage() end

function GAME.load() return reqscript('ai-dry-front-claims').load() end
function GAME.save(s) return U().site_put(KEY, s) end
function GAME.planner() return reqscript('ai-dry-front-plan') end

function GAME.quiet()
    if reqscript('ai-status').is_halted() or reqscript('ai-feat-wood').alarmed() or G().GATES.armed then return false end
    local vis = reqscript('ai-feat-gates').read_dangers()
    return type(vis) == 'table' and #vis == 0
end

local function bridge_open(b)
    if not b or b:getType() ~= df.building_type.Bridge or not standing(b) then return false end
    local f = b.gate_flags
    return f.raised == false and f.raising == false and f.lowering == false and f.collapsing == false
end

function GAME.front(saved)
    local gates = G()
    if not gates.GATES.scanned then return end
    for _, e in ipairs(gates.GATES.entrances or {}) do
        local p = e.kind == 'surface' and e.gatehouse == 'standing' and e.gatehouse_bridge
        local h = p and gates.lid_hatch(e)
        local hatch = h and building(h)
        if hatch and hatch.id == h.id and hatch:getType() == df.building_type.Hatch and standing(hatch)
            and h.z == p.z and (not saved or same(saved, p)) and bridge_open(building(p)) then
            local dx, dy = p.x - h.x, p.y - h.y
            local n = math.abs(dx) + math.abs(dy)
            if n > 0 and (dx == 0 or dy == 0) then
                dx, dy = dx // n, dy // n
                local arms = {{}, {}}
                for _, k in ipairs(gates.wing_pieces_of(e) or {}) do
                    local x, y, z = k:match('^(-?%d+),(-?%d+),(-?%d+)$')
                    if x then
                        local w = at(tonumber(x), tonumber(y), tonumber(z))
                        local u, v = (w.x - p.x) * dx + (w.y - p.y) * dy, (w.y - p.y) * dx - (w.x - p.x) * dy
                        if w.z == p.z and u == 0 and math.abs(v) >= 2 and math.abs(v) <= 6 then
                            local t = tile(w)
                            local arm = arms[v < 0 and 1 or 2]
                            if t and t.shape == 'WALL' and t.material == 'CONSTRUCTION' then arm[#arm + 1] = w end
                        end
                    end
                end
                if #arms[1] >= 3 and #arms[2] >= 3 then
                    return {x = p.x, y = p.y, z = p.z, dx = dx, dy = dy, standing = true, arms = arms, hatch = h}
                end
            end
        end
    end
end

function GAME.eligible(saved)
    local way = W().report()
    return way.on == true and way.state == 'clear' and GAME.front(saved) ~= nil
end

local function stone_material(mat, index)
    local info = dfhack.matinfo.decode(mat, index)
    return info and info.material.flags.IS_STONE == true
end

local function paving(p)
    local c = dfhack.constructions.findAtTile(pos(p))
    if c and c.flags.top_of_wall == false and stone_material(c.mat_type, c.mat_index) then return c end
end

local function dry(t)
    return t and t.hidden == false and t.liquid == false and t.aquifer == false and t.feature == false and t.warm == false
end

local function open_floor(t)
    return dry(t) and t.outside and t.shape == 'FLOOR' and not (t.designated or t.smoothing)
end

local function sleepers()
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do
        local j = u.job.current_job
        if j and j.job_type == df.job_type.Sleep and dfhack.units.isCitizen(u) and not dfhack.units.isDead(u) then
            out[#out + 1] = at(u.pos.x, u.pos.y, u.pos.z)
        end
    end
    return out
end

local function bounds(list, p)
    for _, b in ipairs(list) do
        if not b.wagon and b.z == p.z and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2 then return true end
    end
    return false
end

function GAME.context(front, done, owned, deadline)
    local end_at = deadline or os.clock() + 0.80
    local function late() return os.clock() >= end_at end
    local path, envelope = W().checked_route(late)
    if not path then return nil, 'the current three-wide wagon way could not be verified' end
    local b, g = B(), G()
    local w, h, d = dfhack.maps.getTileSize()
    local exit, best
    for _, p in ipairs(path) do
        if late() then return nil, 'apron route search timed out' end
        local dist = math.abs(p.x - front.x) + math.abs(p.y - front.y)
        if p.z == front.z and (not best or dist < best) and open_floor(tile(p)) then exit, best = p, dist end
    end
    if not exit then return nil, 'no exterior exit on the current wagon way at this level' end
    local boxes = b.add_work_boxes({})
    for _, name in ipairs({'ai-walled-yards', 'ai-flush-roof', 'ai-receiving'}) do
        for _, box in ipairs(reqscript(name).boxes()) do boxes[#boxes + 1] = box end
    end
    for _, box in ipairs(reqscript('ai-fire-deck').dry_front_boxes()) do boxes[#boxes + 1] = box end
    for _, box in ipairs(reqscript('ai-ready-bolts').boxes()) do boxes[#boxes + 1] = box end
    local receiving = reqscript('ai-receiving')
    local bay = receiving.wagon_blocker and receiving.wagon_blocker()
    local canopy = reqscript('ai-apron-canopy').pending_blocker()
    for _, project in ipairs(b.projects_read_only().list) do
        if late() then return nil, 'apron project search timed out' end
        if project.area and project.phase ~= 'cancelled' then
            local a = project.area
            boxes[#boxes + 1] = {x1 = a.x1, x2 = a.x2, y1 = a.y1, y2 = a.y2, z = project.z}
        end
    end
    local lane = {}
    for _, rec in pairs(reqscript('ai-feat-siege').records()) do
        for _, list in ipairs({rec.walls or {}, rec.floor or {}}) do
            for _, p in ipairs(list) do
                if late() then return nil, 'apron lane search timed out' end
                lane[g.key(p[1], p[2], p[3])] = true
            end
        end
    end
    local road, jobs = g.deep_road_keys(true), b.job_tiles()
    local seen, ground = {}, {}
    local function read(x, y, z)
        if late() or x < 0 or y < 0 or z < 0 or x >= w or y >= h or z >= d then return end
        local p, k = at(x, y, z), g.key(x, y, z)
        if seen[k] ~= nil then return seen[k] or nil end
        local t = tile(p)
        if not t then seen[k] = false; return end
        local here = building(p)
        t.bridge = here ~= nil and here:getType() == df.building_type.Bridge
        if t.material == 'CONSTRUCTION' and t.shape == 'FLOOR' then t.stone_paving = paving(p) ~= nil end
        t.building = (t.building or here ~= nil) and not (owned and same(p, owned))
        ground[k], seen[k] = here, t
        return t
    end
    local function walk(p)
        local t = read(p.x, p.y, p.z)
        if not dry(t) then return end
        local here = ground[g.key(p.x, p.y, p.z)]
        if t.bridge then return bridge_open(here) and 'FLOOR' or nil end
        if t.building then
            local kind = here and here:getType()
            if kind == df.building_type.Trap then
                local trap = here.trap_type
                if not standing(here) or (trap ~= df.trap_type.CageTrap
                    and trap ~= df.trap_type.StoneFallTrap
                    and trap ~= df.trap_type.WeaponTrap) then return end
            elseif (kind ~= df.building_type.Hatch and kind ~= df.building_type.Door)
                or not standing(here) or here.door_flags.forbidden ~= false or g.door_shut(here) ~= false then return end
        end
        return WALK[t.shape] and t.shape or nil
    end
    local function links(p, cuts, mode)
        if late() or next(cuts) or mode ~= 'live' then return nil, false end
        local shape, out = walk(p), {}
        if not shape then return out, true end
        for _, delta in ipairs(DIRS) do
            local q = at(p.x + delta[1], p.y + delta[2], p.z)
            if walk(q) then out[#out + 1] = q end
        end
        for _, delta in ipairs({1, -1}) do
            local q = at(p.x, p.y, p.z + delta)
            if ((delta == 1 and UP[shape]) or (delta == -1 and DOWN[shape]))
                and (delta == 1 and DOWN or UP)[walk(q)] then out[#out + 1] = q end
        end
        return out, not late()
    end
    local function claim(x, y, z, role)
        if late() then return nil end
        local p, k = at(x, y, z), g.key(x, y, z)
        if envelope[k] and role ~= 'approach' and role ~= 'bypass' then return 'the wagon envelope' end
        if bay and bay(x, y, z) then return 'the depot transfer bay' end
        if canopy and canopy(x, y, z) then return 'an apron tree is being felled' end
        if road[k] or lane[k] or bounds(boxes, p) or #b.zone_types(x, y, z) > 0 or b.work_at(x, y, z) then return 'competing work' end
        if jobs[id(p)] and not (owned and same(p, owned)) then return 'another job' end
        return false
    end
    local hpos = front.hatch
    return {tile = read, claim = claim, links = links, inside = {at(hpos.x, hpos.y, hpos.z - 1)}, outside = {exit},
            occupied_beds = sleepers(), done = done}
end

function GAME.ready(p, own)
    local t, under, above = tile(p), tile(at(p.x, p.y, p.z - 1)), tile(at(p.x, p.y, p.z + 1))
    if not (open_floor(t) and (own or not (t.building or building(p))) and dry(under) and STONE[under.material]
        and under.shape == 'WALL' and not (under.designated or under.building) and dry(above) and above.shape == 'EMPTY') then return false end
    local stand = p.stands[1]
    if not open_floor(tile(stand)) then return false end
    for _, u in ipairs(df.global.world.units.active) do
        local q, j = u.pos, u.job.current_job
        if not dfhack.units.isDead(u) then
            if q.x == p.x and q.y == p.y and math.abs(q.z - p.z) <= 1 then return false end
            if j and j.job_type == df.job_type.Sleep and dfhack.units.isCitizen(u)
                and math.max(math.abs(q.x - p.x), math.abs(q.y - p.y), math.abs(q.z - p.z)) <= 9 then return false end
        end
    end
    return true
end

function GAME.stone(p, deadline)
    local limit = math.min(deadline or math.huge, os.clock() + 0.15)
    for _, kind in ipairs({'BLOCKS', 'BOULDER'}) do
        for _, it in ipairs(df.global.world.items.other[kind]) do
            if os.clock() > limit then return end
            if U().item_free(it) and stone_material(it.mat_type, it.mat_index) then
                local x, y, z = dfhack.items.getPosition(it)
                if x and dfhack.maps.canWalkBetween(xyz2pos(x, y, z), pos(p.stands[1])) then
                    return {item = it.id, mat = it.mat_type, index = it.mat_index, kind = it:getType()}
                end
            end
        end
    end
end

function GAME.check(p)
    return B().qf_try('build', {{x = 0, y = 0, text = 'Cf'}}, p.z, p.x, p.y, true, 1, false)
end

function GAME.make(p, stone)
    local it = df.item.find(stone.item)
    if not it or not U().item_free(it) or not stone_material(it.mat_type, it.mat_index) or building(p) then return end
    local b = require('dfhack.buildings').constructBuilding{
        type = df.building_type.Construction, subtype = df.construction_type.Floor, pos = pos(p), items = {it}}
    return b and b.id
end

local function job_at(p, saved)
    local b = building(p)
    if not b then return end
    if b:getType() ~= df.building_type.Construction or b:getSubtype() ~= df.construction_type.Floor then return b end
    for _, j in ipairs(b.jobs) do
        if j.job_type == df.job_type.ConstructBuilding then
            if b.id == saved.id then return b, j end
            if not saved.id then
                for _, ref in ipairs(j.items) do if ref.item and ref.item.id == saved.item then return b, j end end
            end
        end
    end
    return b
end

function GAME.pending(p, saved)
    local t = tile(p)
    if not t then return 'blocked' end
    if t.material == 'CONSTRUCTION' then
        local c = t.shape == 'FLOOR' and paving(p)
        return c and c.mat_type == saved.mat and c.mat_index == saved.index and c.item_type == saved.kind and 'done' or 'blocked'
    end
    local b, j = job_at(p, saved)
    if j then return j.flags.suspend and 'paused' or 'pending' end
    return b and 'blocked' or 'none'
end

function GAME.pause(p, saved)
    local _, j = job_at(p, saved)
    if not j then return false end
    if dfhack.job.getWorker(j) then
        dfhack.job.removeWorker(j, 0)
        if dfhack.job.getWorker(j) then return false end
    end
    j.flags.suspend = true
    return j.flags.suspend == true
end

function GAME.resume(p, saved)
    local _, j = job_at(p, saved)
    if j and not dfhack.job.getWorker(j) then j.flags.suspend = false; return true end
    return false
end
