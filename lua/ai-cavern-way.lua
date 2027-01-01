-- (item3) The guarded cavern way onto the first cavern: a stair under a hatch
-- on a lever (the GATE), a tunnel, a DOOR at its end, a DRAWBRIDGE on its first
-- tile. build_step builds it, set_gate opens it for a job, the watcher shuts it.
-- ai-cavern-plug walls it shut without a bridge; ai-cavern-ways guards the breach.
--@ module = true

local U = reqscript('ai-util')

SITE_KEY = 'ai-overseer/cavern-way'
SEARCH_SECONDS = 1.5
REFUSED_RETRY = 28 * 1200 -- a search that found nothing: tried again after (ticks)
REPORT_RADIUS = 40        -- dangers reported within this of the door
CLOSE_TILES = 12          -- a danger this near the door: shut, whoever is out
WATCH_NEAR = 20           -- ...this near with nobody beyond: shut
WATCH_TICKS = 100
SOON_TICKS, SOON_NEAR = 20, 45   -- (0.118g) a danger so near the door: looked at so often. The bridge takes 100 ticks to rise; a beast runs 12 tiles in them
BREACH_CLEAR = 25         -- no danger this near the far side before the breach
WEB_CHECKS = 20000
WEBS_ENOUGH = 5000
LEVER_NAME = 'AI cavern way lever'
GATE_NAME = 'AI cavern way gate'
DOOR_NAME = 'AI cavern way door'
BRIDGE_NAME = 'AI cavern way bridge'
BRIDGE_LEVER_NAME = 'AI cavern way bridge lever'
JOINED_MAX = 8            -- fort levels joined to the column reported at most
-- (fixway) the drawbridge's steps given up after these (bridge_progress)
BRIDGE_GIVEUP_TICKS = 15 * 1200
BRIDGE_MAX_FAILS = 3
BRIDGE_RETRY_TICKS = 84 * 1200
BRIDGE_RETRY_ROCK_TICKS = 7 * 1200   -- (0.110) ...before the last tile is dug
local DAY = 1200
local NB = {{-1, -1}, {0, -1}, {1, -1}, {-1, 0}, {1, 0}, {-1, 1}, {0, 1}, {1, 1}}
local STAIRS = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
CW_WATCH = CW_WATCH or {on = false}
WEB_MEMO = WEB_MEMO or nil

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-cavern-way'] = function(sc)
        if sc == SC_MAP_UNLOADED then CW_WATCH = {on = false}; WEB_MEMO = nil end
    end
end

local function B() return reqscript('ai-builder') end
local function S() return reqscript('ai-cavern-site') end      -- (0.110) where the way fits
local function O() return reqscript('ai-cavern-open') end      -- (0.110) what kept it shut for years
local function open_on() local ok, v = pcall(function() return O().on() end); return ok and v == true end
-- (0.110) nothing comes through the rock: the undug way asks for no seal, guard or watcher (r2: only while no other hole joins it)
local function rock_holds(d, st) return st.breached == false and open_on() and O().isolated(d) end
-- (0.110) the way's cells dug before the fort's other digs
local function first(cells)
    if not open_on() then return cells end
    local out = {}
    for _, c in ipairs(cells) do out[#out + 1] = {x = c.x, y = c.y, text = O().prio(c.text)} end
    return out
end
local function okey(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

-- == The plan (pure: reads tiles through read only) ==

-- The cells of a plan, in digging order: {x, y, z, text, part}
function plan_cells(plan)
    local out = {}
    local t = plan.top
    for _, p in ipairs(plan.spur or {}) do table.insert(out, {x = p.x, y = p.y, z = p.z, text = 'd', part = 'spur'}) end
    table.insert(out, {x = t.x, y = t.y, z = t.z, text = 'j', part = 'top'})
    for z = t.z - 1, plan.bottom_z, -1 do
        table.insert(out, {x = t.x, y = t.y, z = z, text = z == plan.bottom_z and 'u' or 'i',
                           part = z == plan.bottom_z and 'bottom' or 'column'})
    end
    for i, p in ipairs(plan.tunnel) do
        table.insert(out, {x = p.x, y = p.y, z = p.z, text = 'd', part = i == #plan.tunnel and 'door' or 'tunnel'})
    end
    return out
end

-- The drawbridge's spot: the tunnel's first tile {x, y, z, dir}
local BRIDGE_DIR = {['1,0'] = 'gd', ['-1,0'] = 'ga', ['0,1'] = 'gx', ['0,-1'] = 'gw'}
function bridge_spot(plan)
    if type(plan) ~= 'table' or type(plan.tunnel) ~= 'table' or #plan.tunnel < 3 then return nil end
    local p, n = plan.tunnel[1], plan.tunnel[2]
    if type(p) ~= 'table' or type(n) ~= 'table' then return nil end
    local dx, dy = (n.x or 0) - (p.x or 0), (n.y or 0) - (p.y or 0)
    dx = dx > 0 and 1 or (dx < 0 and -1 or 0)
    dy = dy > 0 and 1 or (dy < 0 and -1 or 0)
    return {x = p.x, y = p.y, z = p.z, dir = BRIDGE_DIR[dx .. ',' .. dy] or 'gw'}
end

-- Fort levels a dwarf walks from onto the column: {{z, x, y}}
function column_joins(read, plan)
    local out = {}
    if type(plan) ~= 'table' or type(plan.top) ~= 'table' then return out end
    local ours = {}
    for _, c in ipairs(plan_cells(plan)) do ours[okey(c.x, c.y, c.z)] = true end
    local t = plan.top
    for z = t.z - 1, plan.bottom_z or t.z, -1 do
        for _, n in ipairs(NB) do
            local x, y = t.x + n[1], t.y + n[2]
            if not ours[okey(x, y, z)] then
                local s = read(x, y, z)
                if s and s.shape ~= nil and s.shape ~= 'WALL' and s.shape ~= 'EMPTY' and not s.feature then
                    table.insert(out, {z = z, x = x, y = y})
                    break
                end
            end
        end
        if #out >= JOINED_MAX then break end
    end
    local ok, w = pcall(function() return reqscript('ai-defence-audit').walked(out, t) end)
    return ok and w or out
end

-- 'done', 'marked' or 'open'
function cell_state(read, c)
    local t = read(c.x, c.y, c.z)
    if not t then return 'open' end
    if c.text == 'j' then
        if t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN' then return 'done' end
    elseif c.text == 'u' then
        if t.shape == 'STAIR_UP' or t.shape == 'STAIR_UPDOWN' then return 'done' end
    elseif c.text == 'i' then
        if t.shape == 'STAIR_UPDOWN' then return 'done' end
    elseif t.shape ~= 'WALL' or (c.part == 'tunnel' and t.material == 'CONSTRUCTION') then
        return 'done'     -- (G1) the plug's wall too
    end
    return t.designated and 'marked' or 'open'
end

-- == The game side ==

local function load() local d = U.site_get(SITE_KEY, {}); return type(d) == 'table' and d or {} end
local function save(d) U.site_put(SITE_KEY, d); pcall(function() reqscript('ai-feat-works_finish').forget() end) end
local function now() local ok, t = pcall(U.abs_tick); return ok and t or 0 end

local function offset()
    local ok, v = pcall(function() return B().elevation_offset() end)
    return ok and tonumber(v) or 0
end

local function read(x, y, z)
    local ok, t = pcall(function() return B().tile_info(x, y, z) end)
    pcall(function() reqscript('ai-cavern-dig').jobbed(t, x, y, z) end)
    return ok and t or nil
end

local function forbid(x, y, z)
    local ok, why = pcall(function() return U.dig_forbidden(x, y, z) or reqscript('ai-cavern-dig').blocked(x, y, z) end)
    return ok and why or nil
end

local function walk(x, y, z)
    local ok, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z))
    return ok and tonumber(g) or 0
end

local function at(p, kind)
    if not p then return nil end
    local ok, b = pcall(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))
    if not ok or not b then return nil end
    local okt, ty = pcall(function() return df.building_type[b:getType()] end)
    if not okt or ty ~= kind then return nil end
    if kind == 'Trap' then
        local okl, lever = pcall(function() return b.trap_type == df.trap_type.Lever end)
        if not (okl and lever) then return nil end
    end
    local built = false
    pcall(function() built = b:getBuildStage() >= b:getMaxBuildStage() end)
    return {id = b.id, b = b, built = built}
end

local function door_flags(b)
    local out = {}
    pcall(function() out.closed = b.door_flags.closed == true end)
    pcall(function() out.locked = b.door_flags.forbidden == true end)
    return out
end

local function name_it(b, name)
    pcall(function() if b and tostring(b.name or '') == '' then b.name = name end end)
end

local function gates() local ok, G = pcall(reqscript, 'ai-gates'); return ok and G or nil end

local function linked(G, lever_id, target_id)
    local ok, links = pcall(G.lever_links)
    if not ok or type(links) ~= 'table' then return false end
    for _, l in ipairs(links[target_id] or {}) do if l == lever_id then return true end end
    return false
end

local function job_on(id, jt)
    local ok, yes = pcall(function()
        local b = df.building.find(id)
        for _, j in ipairs(b and b.jobs or {}) do if j.job_type == jt then return true end end
        return false
    end)
    return ok and yes
end

-- (0.111) ai-cavern-apart's answer, false when it can't say
local function apart(f, ...)
    local a = {...}
    local ok, v = pcall(function() return reqscript('ai-cavern-apart')[f](table.unpack(a)) end)
    return ok and v or false
end
local function sealed()
    local ok, v = pcall(function() return next(reqscript('ai-threats').load_state().sealed or {}) ~= nil end)
    return ok and v == true and not apart('free', load())      -- (0.111) or only against beasts parted from this cavern by rock
end

local function halted()
    local ok, yes = pcall(function() return reqscript('ai-status').is_halted() end)
    return ok and yes == true
end

-- the layer by name, or the first cavern ({name, z_top, z_bottom, discovered})
local function layer_of(layers, name)
    local out
    pcall(function()
        for _, l in ipairs(layers.list) do
            if l.z_top and ((name and l.name == name) or (not name and l.name == 'Cavern1')) then
                out = {name = l.name, z_top = l.z_top, z_bottom = l.z_bottom, discovered = l.discovered}
            end
        end
    end)
    return out
end

-- Every tile of the way below its top (the column and the tunnel): "x,y,z" -> true
local function way_tiles(plan)
    local out = {}
    if type(plan) ~= 'table' then return out end
    for _, c in ipairs(plan_cells(plan)) do
        if c.part ~= 'top' and c.part ~= 'spur' then out[okey(c.x, c.y, c.z)] = true end
    end
    return out
end

-- (0.118y) a danger on the way's stair, inside the drawbridge: it came over while that rose
function on_stair(plan)
    local tiles = {}
    for _, c in ipairs(plan_cells(plan)) do
        if c.part == 'column' or c.part == 'bottom' then tiles[okey(c.x, c.y, c.z)] = true end
    end
    return dangers_near(plan.top, -1, tiles)[1] ~= nil
end

-- the citizens' main walk group (where most of them stand)
function main_group()
    local count, best, bn = {}, 0, 0
    pcall(function()
        for _, u in ipairs(U.citizens(true)) do
            local g = walk(u.pos.x, u.pos.y, u.pos.z)
            if g ~= 0 then
                count[g] = (count[g] or 0) + 1
                if count[g] > bn then best, bn = g, count[g] end
            end
        end
    end)
    return best
end

-- a free floor tile for the lever: 2-3 tiles from the top, in its walk group
local function lever_spot(top)
    local g = walk(top.x, top.y, top.z)
    for _, r in ipairs({2, 3}) do
        for dy = -r, r do
            for dx = -r, r do
                if math.max(math.abs(dx), math.abs(dy)) == r then
                    local x, y = top.x + dx, top.y + dy
                    local t = read(x, y, top.z)
                    if t and t.shape == 'FLOOR' and not t.building and not t.designated and not t.liquid
                            and walk(x, y, top.z) ~= 0 and (g == 0 or walk(x, y, top.z) == g) then
                        return {x = x, y = y, z = top.z}
                    end
                end
            end
        end
    end
end

local function hostile(u)
    local Bm = B()
    if dfhack.units.isDead(u) or not dfhack.units.isActive(u) or dfhack.units.isCitizen(u, true) then return false end
    if u.flags1.caged or u.flags1.chained then return false end
    local okf, fort = pcall(dfhack.units.isFortControlled, u)
    if okf and fort then return false end
    local okt, tame = pcall(dfhack.units.isTame, u)
    if okt and tame then return false end
    local okd, d = pcall(dfhack.units.isDanger, u)
    if okd and d then return true end
    local okw, w = pcall(Bm.hostile_wild, u)
    return okw and w == true
end

-- The dangers near the door or on the way: {{id, name, d, great, flier}} nearest first
function dangers_near(p, radius, tiles)
    local out = {}
    if not p then return out end
    local way = load()
    pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            pcall(function()
                local q = u.pos
                local d = math.max(math.abs(q.x - p.x), math.abs(q.y - p.y), math.abs(q.z - p.z))
                local inway = tiles and tiles[okey(q.x, q.y, q.z)]
                if (d <= radius or inway) and hostile(u) and (inway or not apart('beast', {x = q.x, y = q.y, z = q.z}, way)) then
                    local okg, great = pcall(dfhack.units.isGreatDanger, u)
                    local okn, nm = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
                    local okfl, fl = pcall(function() return u.enemy.caste_flags.FLIER end)
                    table.insert(out, {id = u.id, name = okn and nm or ('unit ' .. u.id), d = inway and 0 or d,
                                       great = (okg and great) or nil, flier = (okfl and fl) or nil, in_way = inway or nil})
                end
            end)
        end
    end)
    table.sort(out, function(a, b) return a.d < b.d end)
    return out
end

-- The citizens beyond the gate: {n, first, us}
BEYOND_TILES = 60
function beyond(d, shut)
    local us, first = {}, nil
    local plan = d.plan
    if type(plan) ~= 'table' then return {n = 0} end
    local tiles = way_tiles(plan)
    local lo, hi = tonumber(d.z_bottom) or plan.bottom_z, tonumber(d.z_top) or plan.bottom_z
    local g = shut and walk(plan.out.x, plan.out.y, plan.out.z) or 0
    -- the cavern side in the fort's own walk area: nobody is cut off
    if shut and (g == 0 or g == main_group()) then return {n = 0, joined = g ~= 0 or nil} end
    local door = plan.door
    pcall(function()
        for _, u in ipairs((U.ours or U.citizens)(true)) do
            local q = u.pos
            local out
            if shut then
                out = g ~= 0 and walk(q.x, q.y, q.z) == g
            else
                out = tiles[okey(q.x, q.y, q.z)]
                if not out and q.z >= lo and q.z <= hi
                        and math.max(math.abs(q.x - door.x), math.abs(q.y - door.y)) <= BEYOND_TILES then
                    local des = dfhack.maps.getTileFlags(q.x, q.y, q.z)
                    out = des and des.feature_global
                end
            end
            if out then
                table.insert(us, u)
                if not first then
                    local ok, nm = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
                    first = ok and nm or ('unit ' .. u.id)
                end
            end
        end
    end)
    return {n = #us, first = first, us = us}
end

-- loose webs on the cavern side (the far tile's group), daily, read shut
local function webs_beyond(out_tile, shut)
    if not out_tile then return nil end
    if not shut then return WEB_MEMO and WEB_MEMO.n or nil end
    local t = now()
    if WEB_MEMO and WEB_MEMO.key == okey(out_tile.x, out_tile.y, out_tile.z) and t - WEB_MEMO.at >= 0
            and t - WEB_MEMO.at < DAY then
        return WEB_MEMO.n
    end
    local g = walk(out_tile.x, out_tile.y, out_tile.z)
    if g == 0 then return nil end
    if g == main_group() then
        WEB_MEMO = {key = okey(out_tile.x, out_tile.y, out_tile.z), at = t, n = 0}
        return 0
    end
    local n, checks = 0, 0
    local okm, M = pcall(reqscript, 'ai-mood-help')
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.ANY_WEBS) do
            if checks >= WEB_CHECKS or n >= WEBS_ENOUGH then break end
            if okm and M.web_loose(it) then
                checks = checks + 1
                local okg, wg = pcall(function() return dfhack.maps.getWalkableGroup(it.pos) end)
                if okg and wg == g then n = n + 1 end
            end
        end
    end)
    WEB_MEMO = {key = okey(out_tile.x, out_tile.y, out_tile.z), at = t, n = n}
    return n
end

-- (fb round) The drawbridge's step (out: its fields), or nil (built, linked)
local function bridge_state(d, out, bs, G)
    local br = at(bs, 'Bridge')
    out.bridge = br
    if not br then return 'bridge' end
    if not br.built then return 'bridge_building' end
    out.bridge_up = bridge_up(br.b)
    out.bridge_risen = out.bridge_up and bridge_risen(br.b)
    local bl = d.bridge_lever and at(d.bridge_lever, 'Trap') or nil
    out.bridge_lever = bl
    if not bl then return 'bridge_lever' end
    if not bl.built then return 'bridge_lever_building' end
    out.bridge_linked = G and linked(G, bl.id, br.id) or false
    if not out.bridge_linked then
        return job_on(bl.id, df.job_type.LinkBuildingToTrigger) and 'bridge_linking' or 'bridge_link'
    end
    if job_on(bl.id, df.job_type.PullLever) then out.gate = 'pulling' end
    out.closed = out.hatch_closed == true and out.bridge_up == true
    if out.gate ~= 'pulling' then out.gate = out.closed and 'closed' or 'open' end
    return nil
end

-- What stands of the way (state: none, dig..link, bridge.., breach, door.., ready)
function status(d)
    local plan = d.plan
    if type(plan) ~= 'table' then return {state = 'none'} end
    local out = {}
    local cells = plan_cells(plan)
    local marked = false
    for _, c in ipairs(cells) do
        if c.part ~= 'door' then
            local s = cell_state(read, c)
            if s == 'open' then out.state = 'dig'; return out end
            if s == 'marked' then marked = true end
        end
    end
    if marked then out.state = 'digging'; return out end
    local lv = d.lever and at(d.lever, 'Trap') or nil
    out.lever = lv
    if not lv then out.state = 'lever'; return out end
    if not lv.built then out.state = 'lever_building'; return out end
    local h = at(plan.top, 'Hatch')
    out.hatch = h
    if not h then out.state = 'hatch'; return out end
    if not h.built then out.state = 'hatch_building'; return out end
    out.closed = door_flags(h.b).closed == true
    out.hatch_closed = out.closed
    out.gate = out.closed and 'closed' or 'open'
    local G = gates()
    out.linked = G and linked(G, lv.id, h.id) or false
    if not out.linked then
        out.state = job_on(lv.id, df.job_type.LinkBuildingToTrigger) and 'linking' or 'link'
        return out
    end
    if job_on(lv.id, df.job_type.PullLever) then out.gate = 'pulling' end
    local ds = cell_state(read, cells[#cells])
    local bs = bridge_spot(plan)
    out.breached = ds == 'done'
    if not out.breached and open_on() then      -- (0.110 r2) a job of any age can still be dug
        out.door_job = (read(plan.door.x, plan.door.y, plan.door.z) or {}).job
        if out.door_job then ds = 'marked' end
    end
    if not out.breached then
        -- (G1) the cavern opened only once the drawbridge is built and linked
        local s = bs and bridge_state(d, out, bs, G)
        if s then
            out.bridge_given_up = type(d.bridge_given_up) == 'table' and d.bridge_given_up or nil
            out.state = (ds == 'marked' and 'breach_unmark') or (out.bridge_given_up and 'bridge_given_up') or s
        else
            out.state = ds == 'marked' and 'breaching' or 'breach'
        end
        return out
    end
    pcall(function() out.plug = reqscript('ai-cavern-plug').look(d) end)
    local plugged = type(out.plug) == 'table' and out.plug.built   -- (G1) walled shut: the bridge first, the door after
    local door = at(plan.door, 'Door')
    out.door = door
    if not plugged and not (door and door.built) then
        if bs then bridge_state(d, out, bs, G) end      -- (0.106) read before the door stands: the seal, the watcher
        out.state = door and 'door_building' or 'door'
        return out
    end
    if bs and type(d.bridge_given_up) == 'table' then
        -- (fixway) given up: ready on its door (a bridge finished, and linked, meanwhile counts)
        local br0 = at(bs, 'Bridge')
        if not (br0 and br0.built) or bridge_state(d, out, bs, G) then out.bridge_given_up = d.bridge_given_up; bs = nil end
    end
    local s = bs and bridge_state(d, out, bs, G)
    if s then out.state = s; return out end
    if not (door and door.built) then out.state = door and 'door_building' or 'door'; return out end
    out.state = 'ready'
    return out
end

-- (fb round) A drawbridge raised (or rising): shut
function bridge_up(b)
    local ok, up = pcall(function() local f = b.gate_flags; return (f.raised and not f.lowering) or f.raising end)
    return (ok and up) and true or false
end
-- (0.118w) ...and no longer moving: until then it is walked over (it takes 100 ticks)
function bridge_risen(b)
    local ok, moving = pcall(function() return b.gate_flags.raising end)
    return ok and not moving
end

local function free_doors()
    local n = 0
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.DOOR) do
            local okf, free = pcall(U.item_free, it)
            if okf and free then n = n + 1 end
        end
        if reqscript('ai-way-guard').kept_door() then n = n + 1 end      -- (0.119) the one kept for the way
    end)
    return n
end

local function mechanisms()
    local G = gates()
    local ok, n = pcall(function() return G.free_mechanism_count(30) end)
    return ok and tonumber(n) or 0
end

local function place(mode, text, p)
    local ok, st = pcall(B().quickfort_apply, mode, {{x = 0, y = 0, text = text}}, p.z, p.x, p.y)
    return ok and B().stat(st, mode .. '_designated') >= 1
end

local function pull(lever_id)
    local G = gates()
    local ok, done = pcall(G.pull_instant, lever_id)
    return ok and done == true
end

-- (fb round) The pieces set shut (close) or open by their levers: {ok, pulled, waits}
local function set_pieces(st, close, dry_run)
    local out = {ok = true, pulled = 0}
    local G = gates()
    if st.bridge and st.bridge_lever and st.bridge_linked and (st.bridge_up == true) ~= close then
        local okh, held, why = pcall(function() return G.bridge_hold(st.bridge.b, close) end)
        if not okh or held then         -- (fixway) a failing check never pulls (fail closed)
            out.ok, out.waits = false, 'the way\'s drawbridge waits: ' .. tostring(why)
        elseif not dry_run then
            if pull(st.bridge_lever.id) then out.pulled = out.pulled + 1
            else out.ok, out.error = false, 'the bridge lever pull failed' end
        else
            out.pulled = out.pulled + 1
        end
    end
    if st.lever and st.hatch and st.linked and (st.hatch_closed == true) ~= close then
        -- opening: the bridge first
        if close or out.ok then
            if not dry_run then
                if pull(st.lever.id) then out.pulled = out.pulled + 1
                else out.ok, out.error = false, out.error or 'the lever pull failed' end
            else
                out.pulled = out.pulled + 1
            end
        end
    end
    return out
end

-- (0.116) the bridge to be raised for a danger: one of ours lying on it set down above the way's hatch first
local function clear_bridge(d, st)
    if not (st.bridge and st.bridge_linked) or st.bridge_up then return end
    pcall(function()
        local own = {}
        for _, c in ipairs(plan_cells(d.plan)) do own[okey(c.x, c.y, c.z)] = true end
        reqscript('ai-lying-clear').cavern(st.bridge.b, d.plan.top, main_group(), function(x, y, z) return own[okey(x, y, z)] end)
    end)
end

-- == The watcher: an open gate shut at once for a danger ==

local function watch_alive()
    if not (CW_WATCH.on and CW_WATCH.timer) then return false end
    if type(dfhack.timeout_active) ~= 'function' then return true end
    local ok, active = pcall(dfhack.timeout_active, CW_WATCH.timer)
    return (ok and active) and true or false
end

-- Pure: shut for these dangers? (nearest first) and who is out (n)
function watch_verdict(dangers, out_n)
    local dz = dangers and dangers[1]
    if not dz then return nil end
    if dz.d <= CLOSE_TILES then return dz end
    if dz.d <= WATCH_NEAR and (out_n or 0) == 0 then return dz end
    return nil
end

local function watch_tick()
    CW_WATCH.timer = nil
    if not CW_WATCH.on then return end
    local soon
    local ok, err = (dfhack.ai_watched or pcall)(function()
        if halted() then return end
        local d = load()
        if not d.plan or not d.lever_id or not d.hatch_id then CW_WATCH.on = false; return end
        local h = df.building.find(d.hatch_id)
        if not h then CW_WATCH.on = false; return end
        local okc, held = pcall(function() return reqscript('ai-choke').holds() end)      -- (0.110 5.9) its hatch open for the gallery, the bridge up
        if okc and held == true then return end
        if d.open_for == 'let_out' and O().shut_in(d, main_group()).stair + beyond(d, false).n > 0 and status(d).bridge_risen
                and not on_stair(d.plan) then return end   -- (0.111; 0.118y: risen, and no danger inside it)
        -- (fb round) open while either piece is
        local st = status(d)
        if st.closed or (door_flags(h).closed and not (st.bridge_linked and not st.bridge_up)) then
            CW_WATCH.on = false
            return
        end
        -- (0.110) still rock before the cavern: no danger comes through it to the builders
        if st.state ~= 'breaching' and rock_holds(d, st) then return end
        if st.state == 'breaching' and open_on() then       -- (r2) the last tile's job taken back first, the gate after
            local r = O().breaching(d, st, set_pieces, true, sealed)
            if type(r) == 'table' and O().CALL_OFF[r.stage] then
                r = O().breaching(d, st, set_pieces, false, sealed)
                if type(r) == 'table' and r.shut then CW_WATCH.on = false end
                return
            end
        end
        local near = dangers_near(d.plan.door, SOON_NEAR, way_tiles(d.plan))
        soon = #near > 0
        local hit = watch_verdict(near, soon and beyond(d, false).n or 0)
        if hit and not job_on(d.lever_id, df.job_type.PullLever) then
            clear_bridge(d, st)
            local r = set_pieces(st, true, false)
            if r.ok and r.pulled > 0 then
                d.open_for, d.shut_tick, d.shut_why = nil, now(), 'danger: ' .. tostring(hit.name)
                save(d)
                CW_WATCH.last = {tick = now(), unit = hit.id}
                pcall(function()
                    dfhack.gui.showAnnouncement(('AI Overseer: the cavern way shut (%s near its door)'):format(
                        tostring(hit.name)), COLOR_YELLOW, true)
                end)
                CW_WATCH.on = false
            end
        end
    end, 'cavern_way')
    CW_WATCH.error = (not ok) and tostring(err):sub(1, 160) or nil
    if CW_WATCH.on then CW_WATCH.timer = dfhack.timeout(soon and SOON_TICKS or WATCH_TICKS, 'ticks', watch_tick) end
end

function watch_start()
    if watch_alive() then return false end
    CW_WATCH.on = true
    CW_WATCH.timer = dfhack.timeout(SOON_TICKS, 'ticks', watch_tick)      -- (0.118o) the first look soon: nobody knows yet what is near
    return true
end

-- == The actions ==

local function wait(why, extra)
    local r = {ok = false, rejected = true, waiting = true, nothing_to_do = true, error = why}
    for k, v in pairs(extra or {}) do r[k] = v end
    return r
end

-- (finished: its pieces' ids on record)
local function adopt(d, st)
    if st.state ~= 'ready' then return false end
    if d.door_id == st.door.id and d.lever_id == st.lever.id and d.hatch_id == st.hatch.id and d.built
            and (not st.bridge or d.bridge_id == st.bridge.id) then
        return false
    end
    d.door_id, d.lever_id, d.hatch_id = st.door.id, st.lever.id, st.hatch.id
    d.bridge_id = st.bridge and st.bridge.id or d.bridge_id
    d.bridge_lever_id = st.bridge_lever and st.bridge_lever.id or d.bridge_lever_id
    d.built = d.built or now()
    name_it(st.door.b, DOOR_NAME)
    save(d)
    return true
end

-- (fixway) The bridge's steps timed: 'gave_up', 'retry', 'started', 'cleared' or nil.
function bridge_progress(d, state, t)
    if type(d.bridge_given_up) == 'table' then
        -- (0.105.146) given up for a trap on its tile (C): retried now
        local bs = bridge_spot(d.plan)
        local okc, trap = pcall(function() return bs and reqscript('ai-way-guard').clear_trap(bs, true) end)
        local wait_ticks = BRIDGE_RETRY_TICKS
        if open_on() then       -- (0.110) the rock still holds the cavern: soon again
            local okd, ds = pcall(function() return cell_state(read, {x = d.plan.door.x, y = d.plan.door.y, z = d.plan.door.z, text = 'd', part = 'door'}) end)
            if okd and ds ~= 'done' then wait_ticks = BRIDGE_RETRY_ROCK_TICKS end
        end
        if t - (tonumber(d.bridge_given_up.tick) or t) >= wait_ticks or (okc and trap) then
            d.bridge_given_up, d.bridge_try = nil, nil
            return 'retry'
        end
        return nil
    end
    local s = tostring(state or '')
    if not s:match('^bridge') then
        if d.bridge_try ~= nil then d.bridge_try = nil; return 'cleared' end
        return nil
    end
    if type(d.bridge_try) ~= 'table' then d.bridge_try = {since = t, fails = 0}; return 'started' end
    local fails = tonumber(d.bridge_try.fails) or 0
    local long = t - (tonumber(d.bridge_try.since) or t) >= BRIDGE_GIVEUP_TICKS
    if long or fails >= BRIDGE_MAX_FAILS then
        local why
        if long then
            why = ('its steps took over %d days (it stood at %s)'):format(BRIDGE_GIVEUP_TICKS // 1200, (s:gsub('_', ' ')))
        else
            why = ('placing it failed %d times (%s)'):format(fails, tostring(d.bridge_try.last or '?'))
        end
        d.bridge_given_up = {tick = t, state = s, why = why}
        d.bridge_try = nil
        return 'gave_up'
    end
    return nil
end

-- (fixway) a failed drawbridge step counted (not on a dry run)
local function bridge_failed(d, why, t)
    if type(d.bridge_try) ~= 'table' then d.bridge_try = {since = t, fails = 0} end
    d.bridge_try.fails = (tonumber(d.bridge_try.fails) or 0) + 1
    d.bridge_try.last = tostring(why):sub(1, 100)
    save(d)
end

-- The gate opened for the bridge's builders if no level joins
local function open_for_bridge(d, st, plan, dry_run, t)
    if not st.hatch_closed or not st.lever then return nil end
    local okj, joins = pcall(column_joins, read, plan)
    local new = open_on()
    -- (0.110) a level the citizens can't walk to brings no builder (A: 1,800 days)
    if okj and type(joins) == 'table' and #joins > 0 and not (new and O().joined(joins) == false) then return nil end
    if st.gate == 'pulling' then return wait('the gate is being pulled') end
    local rock = rock_holds(d, st)
    if not rock and sealed() then return wait('the caverns are sealed against a great beast: the drawbridge waits') end
    local okg, why = pcall(function() local G = reqscript('ai-way-guard')     -- (fix2way) no flapping
        if rock then return nil end
        return G.blocked(st) or G.paused_wait(d, t) end)
    if not okg or why then return wait(okg and why or 'the way guard failed: the drawbridge waits') end
    local near = rock and {} or dangers_near(plan.out, BREACH_CLEAR)
    if #near > 0 then return wait(('%s is near the cavern side: the drawbridge waits'):format(near[1].name)) end
    if dry_run then return {ok = true, dry_run = true, stage = 'open_for_bridge'} end
    if not pull(st.lever.id) then return {ok = false, error = 'the gate would not open for the drawbridge\'s builders'} end
    d.open_for, d.opened_tick, d.build_paused = 'build', t, nil
    save(d)
    watch_start()
    return {ok = true, stage = 'open_for_bridge'}
end

-- (0.112) build_step is in ai-cavern-way-build.lua, loaded at this file's end.

-- The gate opened for a job (why) or shut (release_only: shut only).
function set_gate(open, why, dry_run, release_only)
    if open and release_only then return {ok = false, rejected = true, halted = true, error = 'the AI is halted'} end
    local d = load()
    if type(d.plan) ~= 'table' then return {ok = false, rejected = true, error = 'no cavern way'} end
    local st = status(d)
    if not st.lever or not st.hatch or not st.linked then
        return {ok = false, rejected = true, error = 'the way\'s gate is not linked yet (' .. st.state .. ')'}
    end
    -- (fixway) the drawbridge's steps: the way works on its hatch and door meanwhile
    if open and st.state ~= 'ready' and not tostring(st.state):match('^bridge') then
        return {ok = false, rejected = true, error = 'the cavern way is not finished (' .. st.state .. ')'}
    end
    if open then   -- (0.106) no job through a sealed or unguarded way
        local P = reqscript('ai-cavern-plug')
        local w = P.no_job and P.no_job(st, why, sealed)
        if w then return wait(w) end
    end
    if open and type(st.plug) == 'table' and st.plug.built then return {ok = false, rejected = true, plugged = true, error = 'the way is walled shut (the plug) until its drawbridge works'} end
    pcall(adopt, d, st)
    local want = open and 'open' or 'closed'
    if open then
        local near = dangers_near(d.plan.door, CLOSE_TILES * 2, way_tiles(d.plan))
        if why ~= 'lure' and #near > 0 then
            return {ok = false, rejected = true, waiting = true, error = ('%s is near its door'):format(near[1].name)}
        end
        if st.door and why ~= 'lure' and not dry_run and door_flags(st.door.b).locked then apart('unlock_door', d) end   -- (0.111)
        local dr = st.door and door_flags(st.door.b) or {}
        if why == 'lure' and not dr.locked then
            return {ok = false, rejected = true, error = 'for the lure the door must be locked first (the seal locks it)'}
        end
        if why ~= 'lure' and dr.locked then
            return {ok = false, rejected = true, error = 'the way\'s door is locked (the seal or a lure holds it)'}
        end
        local okl, held = pcall(function() return reqscript('ai-lure').held_open() end)
        if okl and type(held) == 'table' and st.door and held[st.door.id] then
            return {ok = false, rejected = true, error = 'a lure holds the way\'s door open: the gate stays shut'}
        end
    end
    -- (fb round) open = the hatch open and the drawbridge lowered
    local fully_open = not st.hatch_closed and not (st.bridge_linked and st.bridge_up)
    local cur = st.closed and 'closed' or (fully_open and 'open' or 'between')
    if cur == want then
        if open then watch_start() end
        if not dry_run and d.open_for ~= (open and why or nil) and open then d.open_for = why; save(d) end
        return {ok = false, rejected = true, nothing_to_do = true, error = 'the gate is ' .. want .. ' already'}
    end
    if dry_run then return {ok = true, dry_run = true, gate = want} end
    local r = set_pieces(st, not open, false)
    if not r.ok then
        if r.waits then return {ok = false, rejected = true, waiting = true, error = r.waits} end
        return {ok = false, error = r.error or 'the lever pull failed'}
    end
    local t = now()
    if open then
        d.open_for, d.opened_tick = why or 'job', t
        watch_start()
    else
        d.open_for, d.shut_tick, d.shut_why = nil, t, why or 'job done'
    end
    save(d)
    return {ok = true, gate = want, why = why}
end

-- == What other modules read ==

-- The door's tile on ai-threats' openings record, once built: {x, y, z} or nil
function door_opening()
    local d = load()
    if type(d.plan) ~= 'table' or not d.door_id then return nil end
    return {x = d.plan.door.x, y = d.plan.door.y, z = d.plan.door.z, door_id = d.door_id}
end

-- The way's gate (its hatch) as ai-gates keys: the gate watcher leaves it to this module
function own_keys()
    local d = load()
    if type(d.plan) ~= 'table' then return {} end
    local t = d.plan.top
    local out = {[(t.z * 4096 + t.y) * 4096 + t.x] = true}
    -- (fb round) the tunnel's drawbridge too
    local bs = bridge_spot(d.plan)
    if bs then out[(bs.z * 4096 + bs.y) * 4096 + bs.x] = true end
    return out
end

-- (fb round) The seal's call: the drawbridge raised. {raised, failed, id, lever, waits, none}
function shut_bridge(dry_run, layer)
    local d = load()
    if type(d.plan) ~= 'table' then return {raised = 0, failed = 0, none = 'no cavern way'} end
    if layer and layer ~= 'all caverns' and d.layer and layer ~= d.layer then
        return {raised = 0, failed = 0, none = 'another layer'}
    end
    local st = status(d)
    if not (st.bridge and st.bridge_lever and st.bridge_linked) then
        return {raised = 0, failed = 0, none = 'no linked drawbridge yet (' .. tostring(st.state) .. ')'}
    end
    if st.bridge_up then return {raised = 0, failed = 0, id = st.bridge.id, up = true} end
    if apart('free', d) then return {raised = 0, failed = 0, id = st.bridge.id, none = 'rock parts every beast from its cavern'} end
    if not dry_run then clear_bridge(d, st) end
    local G = gates()
    local okh, held, why = pcall(function() return G.bridge_hold(st.bridge.b, true) end)
    if not okh or held then return {raised = 0, failed = 1, id = st.bridge.id, waits = tostring(why)} end
    if dry_run then return {raised = 1, failed = 0, id = st.bridge.id, lever = st.bridge_lever.id, dry_run = true} end
    if not pull(st.bridge_lever.id) then return {raised = 0, failed = 1, id = st.bridge.id} end
    d.open_for, d.shut_tick, d.shut_why = nil, now(), 'the seal: a great beast'
    save(d)
    return {raised = 1, failed = 0, id = st.bridge.id, lever = st.bridge_lever.id}
end

-- (fixway) Is the cavern way a way back for the citizens in walk group g?
local function way_to(g)
    local d = load()
    if type(d.plan) ~= 'table' or not d.hatch_id or not g or g == 0 then return false end
    local p = d.plan.out
    if p == nil or walk(p.x, p.y, p.z) ~= g then return false end
    -- (0.118y) nor with its last tile still rock (nobody comes in by it, for years maybe) or a piece of it gone
    if not status(d).breached then return false end
    -- (0.118w) not while the plug stands: its gate is not opened then
    local ok, plug = pcall(function() return reqscript('ai-cavern-plug').look(d) end)
    -- (0.118z) second answer: the plug alone is in the way
    local walled = type(plug) == 'table' and plug.built == true
    return ok and not walled, ok and walled
end

function reaches_group(g) return (way_to(g)) end
-- (0.118z) only its plug between him and the fort: it comes down for whoever is beyond it
function plugged_for(g) return select(2, way_to(g)) == true end

function is_way_door(id)
    local d = load()
    return id ~= nil and d.door_id ~= nil and d.door_id == id
end

-- The `cavern_way` section.
function report(layers)
    local d = load()
    local off = offset()
    if type(d.plan) ~= 'table' then
        local out = {state = 'none'}
        if d.refused then
            out.state, out.why = 'refused', d.refused.why
            out.retry_ticks = math.max(0, REFUSED_RETRY - (now() - (tonumber(d.refused.tick) or 0)))
        end
        return out
    end
    local plan = d.plan
    local st = status(d)
    pcall(adopt, d, st)
    do      -- (fixway) the bridge's steps, no brain call
        local okp, pr = pcall(bridge_progress, d, st.state, now())
        if okp and pr then
            save(d)
            if pr == 'gave_up' or pr == 'retry' then st = status(d) end
        end
        local okg, over = pcall(function() return reqscript('ai-way-guard').over(d, now()) end)  -- (fix2way) capped
        if okg and over and not rock_holds(d, st) and tostring(st.state):match('^bridge_') and beyond(d, false).n == 0
                and set_pieces(st, true, false).ok then
            d.open_for, d.build_paused, d.shut_tick, d.shut_why = nil, now(), now(), 'build opening capped'
            save(d)
            st = status(d)
        end
    end
    -- (0.110) a seal or a great beast while the last tile's job waits: taken back now, not at the brain's next turn
    if st.state == 'breaching' and open_on() and not halted() then
        local okc, r = pcall(function() return O().breaching(d, st, set_pieces, true, sealed) end)
        if okc and type(r) == 'table' and O().CALL_OFF[r.stage] then
            pcall(function() O().breaching(d, st, set_pieces, false, sealed) end)
            st = status(d)
        end
    end
    local side = st.breached == false and st.hatch and open_on() and not O().isolated(d) or nil
    local function el(p) return p and {x = p.x, y = p.y, z = p.z, elevation = p.z + off} or nil end
    local out = {state = st.state, layer = d.layer, top = el(plan.top), door = el(plan.door), out = el(plan.out),
                 depth = plan.depth, length = plan.length, gate = st.gate, linked = st.linked or nil,
                 lever_id = st.lever and st.lever.id or nil, hatch_id = st.hatch and st.hatch.id or nil,
                 door_id = st.door and st.door.id or nil, open_for = d.open_for, opened_tick = d.opened_tick,
                 shut_tick = d.shut_tick, shut_why = d.shut_why, built = d.built,
                 side_open = side}       -- (r2) not dug, and yet open to the cavern by another hole beside it
    if st.door and st.door.built then   -- (G1) a planned door locks nothing
        local f = door_flags(st.door.b)
        out.door_locked = f.locked or nil
    end
    -- the drawbridge, the levels joined
    local bs = bridge_spot(plan)
    out.bridge = el(bs)
    out.bridge_id = st.bridge and st.bridge.id or nil
    out.bridge_lever_id = st.bridge_lever and st.bridge_lever.id or nil
    out.bridge_up = st.bridge and st.bridge_up or nil
    out.bridge_linked = st.bridge_linked or nil
    out.hatch_closed = st.hatch_closed
    out.guard = (st.bridge_linked and 'bridge') or 'door only'
    pcall(function() reqscript('ai-cavern-plug').report(out, d, st, off) end)   -- (G1) plug, breached, guard
    pcall(function() reqscript('ai-cavern-ways').report(out, d, st) end)        -- (0.106) out.ways
    out.bridge_given_up = type(d.bridge_given_up) == 'table' and d.bridge_given_up or nil   -- (fixway)
    if type(d.bridge_try) == 'table' then
        out.bridge_try = {since = d.bridge_try.since, fails = d.bridge_try.fails, last = d.bridge_try.last}
    end
    local okj, joins = pcall(column_joins, (reqscript('ai-cavern-ways').rock_first or function() return read end)(read), plan)
    if okj and #joins > 0 then
        out.joined = {}
        for _, j in ipairs(joins) do table.insert(out.joined, {x = j.x, y = j.y, z = j.z, elevation = j.z + off}) end
        pcall(function() out.joined_reach = O().joined(joins) end)      -- (0.110) false: none the citizens walk
    end
    if st.state == 'bridge_link' then out.mechanisms = mechanisms() end
    if (st.state == 'dig' or st.state == 'digging') and open_on() then      -- (0.110) is it getting on?
        local left, queued = 0, 0
        for _, c in ipairs(plan_cells(plan)) do
            if c.part ~= 'door' and cell_state(read, c) ~= 'done' then
                left = left + 1
                local t = read(c.x, c.y, c.z)
                if t and t.queued then queued = queued + 1 end
            end
        end
        local days, new, due = O().dig_watch(d, left, now())
        local stalled = due or nil
        if new or stalled ~= d.dig_stalled then d.dig_stalled = stalled; save(d) end
        out.dig_left, out.dig_queued, out.dig_idle_days, out.dig_stalled = left, queued, days, stalled
    end
    local list = dangers_near(plan.door, REPORT_RADIUS, way_tiles(plan))
    out.dangers = {}
    for i = 1, math.min(5, #list) do table.insert(out.dangers, list[i]) end
    local by = beyond(d, st.closed == true)
    out.beyond, out.beyond_first = by.n, by.first
    -- (0.111) those the gate shut in the way itself: off the stair by its hatch alone, whatever is below (the drawbridge
    -- up, or rock); in the tunnel beyond the bridge they wait as those in the cavern do
    if st.hatch_closed and st.linked and open_on() then
        local oki, inn = pcall(function() return O().shut_in(d, main_group()) end)
        if oki and inn.stair + inn.tunnel > 0 then
            out.beyond, out.beyond_first, out.shut_in = by.n + inn.tunnel, by.first or inn.first, inn.stair + inn.tunnel
            if inn.stair > 0 and (st.bridge_risen or rock_holds(d, st)) and st.gate ~= 'pulling'
                    and not on_stair(plan) and not halted() and pull(st.lever.id) then
                d.open_for, d.opened_tick = 'let_out', now()
                save(d)
                watch_start()
                st = status(d)
                out.open_for, out.gate, out.hatch_closed, out.beyond = 'let_out', st.gate, st.hatch_closed, beyond(d, false).n
            end
        end
    end
    if st.state == 'ready' or st.state == 'door' or st.state == 'door_building' then out.webs = webs_beyond(plan.out, st.closed == true) end
    -- (item6, R32 e) the parts a waiting step wants, for the brain to order
    if st.state == 'link' then out.mechanisms = mechanisms() end
    if not halted() then pcall(function() reqscript('ai-way-guard').keep_door(st.state) end) end      -- (0.119)
    if st.state == 'breach' or st.state == 'breaching' or st.state == 'door' or st.state == 'door_building' then
        out.doors_free = free_doors()
    end
    out.apart = apart('report', d) or nil                           -- (0.111) the beasts rock parts from its cavern
    if out.apart and out.apart.free and out.door_locked then out.door_seal = apart('unlock_door', d, true) or nil end
    out.watch = watch_alive() or nil
    out.watch_error = CW_WATCH.error
    -- an open gate (a reload, the brain's open): the watcher on
    if st.gate == 'open' and (st.state == 'ready' or st.state == 'breaching' or st.state == 'door'
            or st.state == 'door_building' or tostring(st.state):match('^bridge')) and not out.watch then
        pcall(watch_start)
        out.watch = watch_alive() or nil
    end
    return out
end

-- (0.112) this file's locals the part uses, handed on (it takes them back as locals of its own): all
-- functions, tables and fixed values, set once here
CAVERN_WAY_LOCALS = {B = B, S = S, O = O, open_on = open_on, first = first, okey = okey, load = load, save = save, now = now, offset = offset, read = read, forbid = forbid, at = at, name_it = name_it, gates = gates, sealed = sealed, layer_of = layer_of, lever_spot = lever_spot, free_doors = free_doors, mechanisms = mechanisms, place = place, set_pieces = set_pieces, wait = wait, bridge_failed = bridge_failed, open_for_bridge = open_for_bridge}

-- (0.112) The rest is in parts beside this file (ai-cavern-way-<part>.lua), ai-gates' way: each runs in this module's
-- own environment, so its names stay reqscript('ai-cavern-way').name. DFHack reloads a module when its own file
-- changes: a change to a part alone is picked up once ai-cavern-way.lua is touched too, or the game restarts.
PARTS = {'build'}
PART_VERSIONS = {['ai-cavern-way'] = '0.110.0'}   -- bumped with BRIDGE_VERSION

local function part_path(name)
    local dir = debug.getinfo(1, 'S').source:match('^@(.*[/\\])')
    if dir then
        local f = io.open(dir .. name .. '.lua', 'r')
        if f then f:close() return dir .. name .. '.lua' end
    end
    return dfhack.findScript and dfhack.findScript(name) or nil
end

-- a test that loads this file from its text hands the parts' texts in PART_SOURCES (tests/lua_modules_util.py)
for _, part in ipairs(PARTS) do
    local name = 'ai-cavern-way-' .. part
    local src = type(PART_SOURCES) == 'table' and PART_SOURCES[name] or nil
    if src then
        assert(_ENV.load(src, name, 't', _ENV))()     -- (Lua's: `load` is this file's own local)
    else
        local path = part_path(name)
        if not path then error('ai-cavern-way: ' .. name .. '.lua is missing (it goes beside ai-cavern-way.lua)') end
        assert(loadfile(path, 't', _ENV))()
    end
end
