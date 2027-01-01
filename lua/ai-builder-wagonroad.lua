-- ai-builder-wagonroad: the deep depot's built road, checked for the wagons and mended;
-- the depot's steps and status.
--
-- A part of ai-builder, not a script of its own (r8, split out of
-- ai-builder-surface.lua when it was 126 KB): ai-builder.lua loads it into its
-- own environment right after ai-builder-deepdepot, so every name here is
-- reqscript('ai-builder').name and the helpers defined there (info,
-- quickfort_apply, ...) are in reach. The local helpers it shares
-- with ai-builder-deepdepot come from DEPOT_PART_LOCALS.

if not PARTS then qerror('ai-builder-wagonroad is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-wagonroad'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local info, ez = info, ez
local save_deep_depot, deep_now, wagon_ground, building_blocks = DEPOT_PART_LOCALS.save_deep_depot, DEPOT_PART_LOCALS.deep_now, DEPOT_PART_LOCALS.wagon_ground, DEPOT_PART_LOCALS.building_blocks
local wagon_look, deep_dir, deep_depot_building = DEPOT_PART_LOCALS.wagon_look, DEPOT_PART_LOCALS.deep_dir, DEPOT_PART_LOCALS.deep_depot_building
local deep_tile_done = DEPOT_PART_LOCALS.deep_tile_done
local any_depot, depot_built, deep_dig_left = DEPOT_PART_LOCALS.any_depot, DEPOT_PART_LOCALS.depot_built, DEPOT_PART_LOCALS.deep_dig_left

-- --- (0.105.30) the built road, checked for the wagons ---------------------------
--
-- deep_wagon_check(d): the AI's best guess at what stops the wagons, along
-- its own road in the order a wagon drives it: the two rows of ground in
-- front of the mouth, the channel's open tops, the ramps, the road's floor,
-- the hall; then the way over the surface from the mouth to the map's edge.
-- {state = 'clear'|'blocked'|'unknown', block = {x, y, z, what, text, fix,
-- key, id, pending, tiles}, opens = {x, y, z}}. fix: 'fell' (a tree),
-- 'smooth' (a boulder), 'redig' (key: h channel, r ramp, d floor), 'remove'
-- (a door, hatch, trap... on the AI's own road), or nil (a Needs you).
-- opens: where the hall or road opens into the fort (it shouldn't: then a
-- door there guards the fort, and is not the AI's to take away).
local DEEP_WANT = {h = 'the ramp\'s open top', ramp = 'a ramp', d = 'dug floor'}
DEEP_REMOVING = DEEP_REMOVING or {}      -- building id -> true: its removal was ordered
DEEP_CHECK = DEEP_CHECK or {}            -- {tick, at, res}: the report's last check
local DRY_FRONT = 'the dry front'
local function road_dry_front()
    local ok, claims = pcall(reqscript, 'ai-dry-front-claims')
    return ok and claims.blocker() or nil
end

local function overlaps(reserved, x1, y1, x2, y2, z)
    if not reserved then return false end
    for x = x1, x2 do
        for y = y1, y2 do if reserved(x, y, z) then return true end end
    end
    return false
end

local function road_claim(tiles)
    local reserved = road_dry_front()
    if reserved then
        for _, p in ipairs(tiles or {}) do
            if reserved(p.x, p.y, p.z) then return true end
        end
    end
    return false
end

-- (tests replace this) take a building down: DFHack's own call
function remove_building(id)
    local ok, r = pcall(function()
        local b = df.building.find(id)
        if not b then return false end
        if overlaps(road_dry_front(), b.x1, b.y1, b.x2, b.y2, b.z) then return false end
        dfhack.buildings.deconstruct(b)
        return true
    end)
    return ok and r == true
end

-- (0.118v; tests replace this) does its removal still wait for a dwarf? nil: not read. A cancelled one was waited for for ever.
function removal_waits(id)
    local ok, r = pcall(function()
        local b = df.building.find(id)
        if not b then return false end
        for _, j in ipairs(b.jobs) do if j.job_type == df.job_type.DestroyBuilding then return true end end
        return false
    end)
    if ok then return r end
    return nil
end

local function shape_words(t)
    if not t then return 'off the map' end
    if is_tree(t) then return 'a tree' end
    local s = tostring(t.shape)
    if s == 'WALL' then return t.material == 'CONSTRUCTION' and 'a built wall' or 'solid rock' end
    if s == 'EMPTY' then return 'open space' end
    if s == 'RAMP_TOP' then return 'a ramp\'s open top' end
    return s:lower():gsub('_', ' ')
end

function deep_wagon_check(d)
    local cache = {}
    local function info(x, y, z)
        local k = (z * 4096 + y) * 4096 + x
        local v = cache[k]
        if v == nil then v = tile_info(x, y, z) or false; cache[k] = v end
        return v or nil
    end
    local look = wagon_look(info)
    local dir = d and deep_dir(d)
    if not (dir and d.start and d.tiles and d.depot) then
        return {state = 'unknown', why = 'the road\'s plan is not in the save'}
    end
    local function k3(x, y, z) return (z * 4096 + y) * 4096 + x end
    local px, py = -dir[2], dir[1]
    local sx, sy, sz = d.start.x, d.start.y, d.start.z
    local plan = {}
    for _, p in ipairs(d.tiles) do plan[k3(p.x, p.y, p.z)] = p.r end
    -- where the hall or road opens into anything walkable that isn't its own
    local opens
    for _, p in ipairs(d.tiles) do
        if p.z < sz and not opens then
            for dx = -1, 1 do
                for dy = -1, 1 do
                    local x, y = p.x + dx, p.y + dy
                    if not opens and (dx ~= 0 or dy ~= 0) and not plan[k3(x, y, p.z)] and look.group(x, y, p.z) ~= 0 then
                        local t = info(x, y, p.z)
                        -- (the rock round the ramps' foot is walked over from the surface: not an opening)
                        if t and t.shape ~= 'WALL' then opens = {x = x, y = y, z = p.z} end
                    end
                end
            end
        end
    end
    -- (0.105.30 fixes) and up or down from it: a stair (or a ramp, or a
    -- channel) out of the hall or road to a level that isn't the road's own
    -- (a stair down from the hall's floor into the fort)
    local UP = {STAIR_UP = true, STAIR_UPDOWN = true}
    local DOWN = {STAIR_DOWN = true, STAIR_UPDOWN = true}
    local function walk_tile(x, y, z)
        if plan[k3(x, y, z)] then return nil end
        local t = info(x, y, z)
        if not t or t.shape == 'WALL' or t.shape == 'EMPTY' then return nil end
        return t
    end
    for _, p in ipairs(d.tiles) do
        if opens then break end
        if p.z < sz then
            local t = info(p.x, p.y, p.z)
            local shape = t and t.shape
            if shape and DOWN[shape] then
                local dn = walk_tile(p.x, p.y, p.z - 1)
                if dn and UP[dn.shape] then opens = {x = p.x, y = p.y, z = p.z - 1} end
            end
            if not opens and shape and UP[shape] and p.z + 1 < sz then
                local up = walk_tile(p.x, p.y, p.z + 1)
                if up and DOWN[up.shape] then opens = {x = p.x, y = p.y, z = p.z + 1} end
            end
            if not opens and (shape == 'RAMP_TOP' or shape == 'EMPTY') and p.r ~= 'h' then
                -- the hall's floor channelled or holed: what is under it
                if walk_tile(p.x, p.y, p.z - 1) then opens = {x = p.x, y = p.y, z = p.z - 1} end
            end
            if not opens and shape == 'RAMP' and p.z + 1 < sz then
                -- a ramp of the road leads up beside it: to a level of the fort?
                for dx = -1, 1 do
                    for dy = -1, 1 do
                        if not opens and (dx ~= 0 or dy ~= 0) then
                            local up = walk_tile(p.x + dx, p.y + dy, p.z + 1)
                            if up and not up.outside and up.shape ~= 'RAMP_TOP' then
                                opens = {x = p.x + dx, y = p.y + dy, z = p.z + 1}
                            end
                        end
                    end
                end
            end
        end
    end
    local function block(x, y, z, what, fix, extra)
        local b = {x = x, y = y, z = z, elevation = ez(z), what = what, fix = fix}
        for k, v in pairs(extra or {}) do b[k] = v end
        local at = b.at or b                    -- (0.118v) the repair may be under the blocking tile
        local protected = fix and look.dry_front and (look.dry_front(x, y, z) or look.dry_front(at.x, at.y, at.z))
        if fix == 'remove' and look.dry_front and b.id then
            local live = df.building.find(b.id)
            if live then protected = protected or overlaps(look.dry_front, live.x1, live.y1, live.x2, live.y2, live.z) end
        end
        if protected then b.what, b.fix, b.text, fix = DRY_FRONT, nil, nil, nil end
        what = b.what
        b.text = b.text or ('%s at x%d y%d elevation %d on the depot road'):format(what, x, y, ez(z))
        local t = info(at.x, at.y, at.z)
        if fix == 'fell' or fix == 'redig' then
            b.pending = t ~= nil and t.designated == true
        elseif fix == 'smooth' then
            b.pending = t ~= nil and (t.smoothing == true or t.designated == true)
        elseif fix == 'remove' then
            b.pending = b.id ~= nil and DEEP_REMOVING[b.id] == true and removal_waits(b.id) ~= false
        end
        return {state = 'blocked', block = b, opens = opens}
    end
    -- what a building on the AI's road does: removed only when the hall and
    -- road are found sealed from the fort on every level (no `opens`, above:
    -- the same level, stairs, ramps and holes). Opening into the fort,
    -- anything there may be closing the fort's passage (a door, hatch,
    -- floodgate, grate, bars, a bridge...): never the AI's to take away,
    -- a Needs you. (0.105.30 fixes) A bridge never: the wagon drawbridge
    -- the gates put on the road is raised at an alarm, and a raised one is
    -- the gate doing its work.
    local function building_fix(b)
        if opens or not b or not b.id then return nil end
        if b.kind == 'Bridge' or b.kind == 'Lever' then return nil end
        if b.kind == 'Trap' then
            local ok, removable = pcall(function()
                local live = df.building.find(b.id)
                local lever = df.trap_type.Lever
                return live and lever ~= nil and live.trap_type ~= nil
                    and live.trap_type ~= lever and live.trap_type ~= 'Lever'
            end)
            if not ok or not removable then return nil end
        end
        return 'remove'
    end
    -- 1. the ground in front of the mouth (u = -1, 0)
    for u = -1, 0 do
        for v = -1, 1 do
            local x, y = sx + u * dir[1] + v * px, sy + u * dir[2] + v * py
            if look.dry_front and look.dry_front(x, y, sz, true) then return block(x, y, sz, DRY_FRONT) end
            local claim = look.surface_block and look.surface_block(x, y, sz)
            if claim then return block(x, y, sz, claim) end
            local t = info(x, y, sz)
            local winter = look.winter and wagon_winter_block(t, x, y, sz)
            if winter then return block(x, y, sz, winter) end
            local b = look.building(x, y, sz)
            local bb = building_blocks(b, t)
            if bb and bb ~= 'floored' then
                return block(x, y, sz, bb, nil, {id = b.id,
                    text = ('%s at x%d y%d elevation %d, in front of the depot road\'s mouth'):format(bb, x, y, ez(sz))})
            end
            local why = t and wagon_ground(t) or (not t and 'off the map') or nil
            if not why and t and (t.shape == 'WALL' or is_tree(t)) then why = shape_words(t) end
            if why then
                local fix = (t and is_tree(t)) and 'fell' or (t and t.shape == 'BOULDER') and 'smooth' or nil
                return block(x, y, sz, why, fix,
                    {text = ('%s at x%d y%d elevation %d, in front of the depot road\'s mouth'):format(why, x, y, ez(sz))})
            end
        end
    end
    -- 2. the road and the hall, as dug (the plan's own order: down the road)
    for _, p in ipairs(d.tiles) do
        if look.dry_front and look.dry_front(p.x, p.y, p.z, true) then return block(p.x, p.y, p.z, DRY_FRONT) end
        local claim = look.surface_block and look.surface_block(p.x, p.y, p.z)
        if claim then return block(p.x, p.y, p.z, claim) end
        local t = info(p.x, p.y, p.z)
        local winter = look.winter and wagon_winter_block(t, p.x, p.y, p.z)
        if winter then return block(p.x, p.y, p.z, winter) end
        local b = look.building(p.x, p.y, p.z)
        local bb = building_blocks(b, t)
        if bb and bb ~= 'floored' then
            return block(p.x, p.y, p.z, bb, building_fix(b), {id = b.id, kind = b.kind})
        end
        local shape = t and t.shape
        if p.r == 'h' then
            if shape == 'EMPTY' then
                local dn = info(p.x, p.y, p.z - 1)
                return block(p.x, p.y, p.z, 'open space where a ramp\'s top should be (no ramp under it)',
                    -- (0.120) rock under it: dug to a ramp; bare floor, its ramp gone: one is built there
                    dn and (dn.shape == 'WALL' and 'redig' or dn.shape == 'FLOOR' and not look.building(p.x, p.y, p.z - 1) and 'ramp') or nil,
                    {key = 'r', at = {x = p.x, y = p.y, z = p.z - 1}})
            elseif shape ~= 'RAMP_TOP' then
                return block(p.x, p.y, p.z, ('%s where %s should be'):format(shape_words(t), DEEP_WANT.h),
                    (shape == 'WALL' or GROUND[shape or '']) and 'redig' or nil, {key = 'h'})
            end
        elseif p.r == 'ramp' then
            if shape ~= 'RAMP' then
                local good = 0
                for _, q in ipairs(d.tiles) do
                    if q.r == 'ramp' and q.z == p.z then
                        local qt = info(q.x, q.y, q.z)
                        if qt and qt.shape == 'RAMP' then good = good + 1 end
                    end
                end
                return block(p.x, p.y, p.z, ('%s where a ramp should be'):format(shape_words(t)),
                    shape == 'WALL' and 'redig' or nil, {key = 'r',
                    text = ('the ramp at x%d y%d elevation %d is %s, so the ramp row is %d wide (a wagon needs 3)')
                        :format(p.x, p.y, ez(p.z), shape_words(t), good)})
            end
        else
            if shape == 'WALL' then
                return block(p.x, p.y, p.z, 'solid rock where the road\'s floor should be', 'redig', {key = 'd'})
            end
            local why = t and wagon_ground(t) or (not t and 'off the map') or nil
            if why then
                return block(p.x, p.y, p.z, why, shape == 'BOULDER' and 'smooth' or nil)
            end
        end
    end
    -- 3. from the mouth over the surface to the map's edge
    local g = look.group(sx, sy, sz)
    if g == 0 then
        return block(sx, sy, sz, ('%s at the road\'s start'):format(shape_words(info(sx, sy, sz))), nil)
    end
    local seeds, skip = {}, {}
    for v = -1, 1 do table.insert(seeds, {x = sx + v * px, y = sy + v * py, z = sz}) end
    for _, p in ipairs(d.tiles) do skip[k3(p.x, p.y, p.z)] = true end
    local res = wagon_reaches_edge(look, seeds, g, skip)
    if res.reached then return {state = 'clear', opens = opens} end
    if res.cut then return {state = 'unknown', opens = opens, why = 'the way to the map\'s edge is too long to check'} end
    local first = res.blocks and res.blocks[1]
    if not first then
        return block(sx, sy, sz, 'no room to turn', nil, {text = ('no 3-wide way for wagons from the depot road\'s '
            .. 'mouth at x%d y%d elevation %d to the map\'s edge'):format(sx, sy, ez(sz))})
    end
    local tiles = {}
    for _, b in ipairs(res.blocks) do
        if b.fix == first.fix and first.fix and #tiles < DEEP_FIX_MAX then
            table.insert(tiles, {x = b.x, y = b.y, z = b.z})
        end
    end
    return block(first.x, first.y, first.z, first.what, first.fix, {id = first.b and first.b.id,
        tiles = #tiles > 0 and tiles or nil,
        text = ('%s at x%d y%d elevation %d, on the wagons\' way from the depot road\'s mouth (x%d y%d) to the '
                .. 'map\'s edge (no 3-wide way past it)'):format(first.what, first.x, first.y, ez(first.z), sx, sy)})
end

-- The block for the report: {x, y, elevation, what, text, fix, pending}.
local function block_report(b)
    if not b then return nil end
    return {x = b.x, y = b.y, elevation = b.elevation, what = b.what, text = b.text, fix = b.fix,
            pending = b.pending or nil}
end

-- Clear a block: the number of tiles marked (or buildings taken down).
local function deep_fix(b)
    local function reserved(p)
        local block = road_dry_front()
        return block and block(p.x, p.y, p.z)
    end
    local n = 0
    if reserved(b) or b.at and reserved(b.at) then return n end
    if b.fix == 'fell' then
        for _, p in ipairs(b.tiles or {b}) do
            local t = tile_info(p.x, p.y, p.z)
            if t and is_tree(t) and not t.designated and not reserved(p) and fell_tree(p.x, p.y, p.z) then n = n + 1 end
        end
    elseif b.fix == 'smooth' then
        for _, p in ipairs(b.tiles or {b}) do
            if not reserved(p) then
                local ok, r = pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 's'}}, p.z, p.x, p.y)
                if ok and stat(r, 'dig_designated') > 0 then n = n + 1 end     -- (0.118v) what the game took
            end
        end
    elseif b.fix == 'redig' then
        local at = b.at or b
        local ok, r = pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = b.key or 'd'}}, at.z, at.x, at.y)
        if ok and stat(r, 'dig_designated') > 0 then n = 1 end
    elseif b.fix == 'ramp' then
        if qf_try('build', {{x = 0, y = 0, text = 'Cr'}}, b.at.z, b.at.x, b.at.y) then n = 1 end
    elseif b.fix == 'remove' and b.id then
        if remove_building(b.id) then DEEP_REMOVING[b.id] = true; n = 1 end
    end
    return n
end

local FIX_WORDS = {fell = 'tree(s) marked for felling', smooth = 'boulder(s) marked for smoothing',
                   redig = 'tile(s) marked for digging again', remove = 'building(s) taken down', ramp = 'ramp(s) to be built'}

-- The report's check, kept for an in-game day (the surface walk is not free).
local function deep_check_cached(d)
    local now = deep_now() or 0
    local at = d.depot and ('%s,%s,%s'):format(d.depot.x, d.depot.y, d.depot.z) or ''
    local c = DEEP_CHECK
    local winter = winter_roads_on()
    if c.res and c.at == at and c.winter == winter and c.tick and now >= c.tick and now - c.tick < DEEP_WAGON_CHECK_TICKS then
        return c.res
    end
    local ok, res = pcall(deep_wagon_check, d)
    res = ok and res or {state = 'unknown', why = tostring(res)}
    DEEP_CHECK = {tick = now, at = at, res = res, winter = winter}
    return res
end

function deep_winter_wagon_check(d)
    if winter_roads_on() then return deep_check_cached(d) end
end

-- (0.109) DFHack's wagon check answers for all the depots together (true when any is
-- reached): asked only while the hall's is the one there is.
local function dfhack_access_here()
    local ok, n = pcall(function() return #df.global.world.buildings.other.TRADE_DEPOT end)
    if ok and n == 1 then return dfhack_wagon_access() end
    return nil
end

-- (0.109) Is the inside depot's own drawbridge up (or going up)? nil: none there, or not read.
function deep_gate_up(d)
    local ok, up = pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(d.gate.x, d.gate.y, d.gate.z))
        return b.gate_flags.raised or b.gate_flags.raising
    end)
    if ok then return up == true end
    return nil
end

-- The report's view, once begun: {stage, x, y, elevation, levels, road,
-- tiles_left, stalled, depot = none|building|built, wagon_access, why}.
-- (0.105.30) built and the wagons not known to get there: dfhack_wagon_access
-- (DFHack's own check), wagon_check (clear|blocked|unknown), wagon_block
-- ({x, y, elevation, what, text, fix, pending}), opens_fort ({x, y, elevation}).
function deep_depot_status()
    local d = deep_depot_data()
    if not d then return nil end
    if d.stage == 'no_road' then
        local now = deep_now()
        if now and d.tick and now - d.tick >= DEEP_DEPOT_RETRY_TICKS then return nil end
        return {stage = 'no_road', why = d.why}
    end
    local out = {stage = d.stage, levels = d.levels, road = d.road}
    if d.depot then out.x, out.y, out.elevation = d.depot.x, d.depot.y, ez(d.depot.z) end
    local left, stalled = deep_dig_left(d)
    out.tiles_left, out.stalled = left, #stalled
    if d.stage == 'digging' then out.pri = d.pri or 4 end      -- (0.116) DF's own level is 4
    if d.stage == 'placed' then
        -- (0.109) its own gate up (a siege, or while the passage is dug): nothing to clear on the road
        if d.gate then out.gate_up = deep_gate_up(d) or nil end
        local b = deep_depot_building(d)
        if not b then
            out.depot = 'none'
        else
            local built = depot_built(b)
            out.depot = built == false and 'building' or 'built'
            if built ~= false then out.wagon_access = depot_wagon_access(b) end
            if built ~= false and out.wagon_access ~= true and not out.gate_up then
                out.dfhack_wagon_access = dfhack_access_here()
                if out.dfhack_wagon_access ~= true then
                    local chk = deep_check_cached(d)
                    out.wagon_check = chk.state
                    out.wagon_block = block_report(chk.block)
                    if chk.opens and not d.joined then      -- (0.109: joined on purpose, behind its gate)
                        out.opens_fort = {x = chk.opens.x, y = chk.opens.y, elevation = ez(chk.opens.z)}
                    end
                end
            end
        end
    end
    return out
end

-- (0.116) The road and hall still to dig, at a sooner level: the marks, and the jobs nobody holds made anew at it.
-- The Deep mine of 26 Dec: the road's three channels lay at DF's own level 4 with a job each and no miner for over 68 days,
-- the 87 tiles behind them out of reach, while the levels were raised to 2 and 1; the watch over stale digging
-- (ai-dig-stale) leaves channels alone, and this ground was searched for water, warm stone and caverns when it was chosen.
local function hurry_road(d, n, dry_run)
    local was = d.pri or 4
    if n >= was then return {ok = false, rejected = true, stage = 'digging', pri = was, error = ('it goes at level %d already'):format(was)} end
    local jobs, at, tiles = job_tiles(), {}, {}
    for _, p in ipairs(d.tiles or {}) do
        local t = tile_info(p.x, p.y, p.z)      -- (a ramp's tile has a mark or a job only where its rock stayed and was dug by itself)
        local k = ('%d,%d,%d'):format(p.x, p.y, p.z)
        if t and not deep_tile_done(t, p.r) and (t.designated or jobs[k]) then
            at[k] = p.r == 'ramp' and 'r' or p.r
            table.insert(tiles, p)
        end
    end
    if dry_run then return {ok = true, stage = 'digging', pri = n, tiles = #tiles, dry_run = true} end
    local set = reqscript('ai-dig-stale').GAME.set_level
    for _, p in ipairs(tiles) do set(math.tointeger(p.x), math.tointeger(p.y), math.tointeger(p.z), n) end
    d.pri = n
    save_deep_depot(d)
    return {ok = true, stage = 'digging', pri = n, tiles = #tiles, renewed = renew_dig_at(at, n)}
end

-- One step of the underground depot (see above). (0.109) opts, from ai-feat-depot:
-- inside = true: the depot of a fort that has one outside already (it goes once this
-- one is proven); accept: find_deep_depot's.
function place_deep_depot(dry_run, opts)
    OFFSET = elevation_offset()
    opts = opts or {}
    local d = deep_depot_data()
    local beside = opts.inside == true or (d ~= nil and d.inside == true)
    if d and d.stage == 'no_road' then
        local now = deep_now()
        if not (now and d.tick and now - d.tick >= DEEP_DEPOT_RETRY_TICKS) then
            return {ok = false, rejected = true, no_road = true,
                    error = 'no wagon road down was found (' .. tostring(d.why) .. '): the depot goes on the surface'}
        end
        d = nil
    end
    if not d then
        if any_depot() and not beside then
            return {ok = false, rejected = true, error = 'a trade depot already stands'}
        end
        -- (0.109 w2) spread over several calls: nothing is kept until the search has its answer
        local state, plan, why = deep_depot_hunt(opts.accept)
        if state == 'looking' then
            return {ok = false, rejected = true, searching = true, dry_run = dry_run or nil,
                    error = 'a way for a wagon road down to a depot is being looked for'}
        elseif state == 'changed' then
            return {ok = false, rejected = true, error = 'the ground changed while a way for a wagon road was looked for'}
        elseif state == 'late' then why = 'the search took too long' end
        if not plan then
            if not dry_run then save_deep_depot({stage = 'no_road', why = why, tick = deep_now()}) end
            return {ok = false, rejected = true, no_road = true, error = why, dry_run = dry_run or nil}
        end
        if road_claim(plan.tiles) then return {ok = false, error = 'the dry front claims part of the planned depot road'} end
        local out = {ok = true, stage = 'digging', x = plan.depot.x, y = plan.depot.y,
                     elevation = ez(plan.depot.z), levels = plan.levels, road = plan.road,
                     tiles = #plan.tiles, start = {x = plan.start.x, y = plan.start.y, elevation = ez(plan.start.z)},
                     dry_run = dry_run or nil}
        if dry_run then return out end
        -- designated level by level, the surface first (the miners come down the road)
        local by_z, zs = {}, {}
        for _, p in ipairs(plan.tiles) do
            if p.r ~= 'ramp' then
                if not by_z[p.z] then by_z[p.z] = {}; table.insert(zs, p.z) end
                table.insert(by_z[p.z], {x = p.x, y = p.y, text = p.r})
            end
        end
        table.sort(zs, function(a, b) return a > b end)
        for _, z in ipairs(zs) do
            local okd, dry = pcall(quickfort_apply, 'dig', by_z[z], z, 0, 0, 'run', true)
            if not okd or stat(dry, 'dig_designated') < #by_z[z] then
                return {ok = false, error = ('the game would not designate the wagon road at elevation %d'):format(ez(z))}
            end
        end
        for _, z in ipairs(zs) do
            if road_claim(plan.tiles) then return {ok = false, error = 'the dry front claims part of the planned depot road'} end
            pcall(quickfort_apply, 'dig', by_z[z], z, 0, 0)
        end
        save_deep_depot({stage = 'digging', tiles = plan.tiles, depot = plan.depot, hall = plan.hall,
                         levels = plan.levels, road = plan.road, start = plan.start,
                         dir = {plan.dir[1], plan.dir[2]}, inside = opts.inside == true or nil,
                         way_boxes = plan.way_boxes, tick = deep_now()})
        return out
    end
    if d.stage == 'digging' then
        if road_claim(d.tiles) then return {ok = false, error = 'the dry front claims part of the depot road'} end
        local left, stalled = deep_dig_left(d)
        if left > 0 then
            local n = opts.pri ~= nil and math.tointeger(tonumber(opts.pri)) or nil
            if #stalled == 0 and n and n >= 1 and n <= 7 then return hurry_road(d, n, dry_run) end
            if #stalled == 0 then
                return {ok = false, rejected = true, waiting = true, stage = 'digging', tiles_left = left,
                        error = ('the wagon road and depot hall are being dug: %d tile(s) left'):format(left)}
            end
            if dry_run then return {ok = true, stage = 'digging', redig = #stalled, dry_run = true} end
            local n, now, refused = 0, deep_now(), type(d.refused) == 'table' and d.refused or {}
            for i = 1, math.min(#stalled, DEEP_REDIG_MAX) do
                local s = stalled[i]
                local reserved = road_dry_front()
                if not (reserved and reserved(s.x, s.y, s.z)) then
                    local ok, r = pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = s.key .. (d.pri or '')}}, s.z, s.x, s.y)
                    local took = ok and stat(r, 'dig_designated') > 0
                    if took then n = n + 1 end
                    refused[('%d,%d,%d'):format(s.x, s.y, s.z)] = not took and now or nil
                end
            end
            d.refused = next(refused) and refused or nil
            save_deep_depot(d)
            return {ok = n > 0, stage = 'digging', redig = n, tiles_left = left,
                    error = n == 0 and 'the game would not designate the road\'s lost tiles again' or nil}
        end
        d.stage = 'placed'          -- dug: the depot goes in (below)
    end
    -- placed: the depot in the hall's middle (again if it was taken down)
    local b = deep_depot_building(d)
    if b then
        local built, acc = depot_built(b), depot_wagon_access(b)
        local out = {ok = false, rejected = true, done = true, stage = 'placed',
                     depot = built == false and 'building' or 'built', wagon_access = acc,
                     error = 'the underground trade depot is placed'}
        -- (0.105.30) built, and the game doesn't say the wagons get there:
        -- the first thing in their way, cleared when the AI can
        if built == false or acc == true or (d.gate and deep_gate_up(d)) then return out end
        out.dfhack_wagon_access = dfhack_access_here()
        if out.dfhack_wagon_access == true then return out end
        local okc, chk = pcall(deep_wagon_check, d)
        if not okc then out.error = 'the wagons\' way could not be checked: ' .. tostring(chk) return out end
        DEEP_CHECK = {}                            -- the report looks again
        out.wagon_check = chk.state
        out.wagon_block = block_report(chk.block)
        if chk.state ~= 'blocked' then
            if chk.state == 'clear' then
                out.error = 'the underground trade depot is placed; the AI finds nothing in the wagons\' way'
            end
            return out
        end
        local blk = chk.block
        if blk.fix and not blk.pending then
            if dry_run then
                return {ok = true, stage = 'placed', fix = blk.fix, wagon_block = out.wagon_block, dry_run = true}
            end
            local n = deep_fix(blk)
            return {ok = n > 0, stage = 'placed', fixed = blk.fix, marked = n, wagon_block = out.wagon_block,
                    wagon_access = acc,
                    error = n == 0 and ('the game would not take the fix for ' .. blk.text) or nil,
                    note = n > 0 and ('%d %s: %s'):format(n, FIX_WORDS[blk.fix] or blk.fix, blk.text) or nil}
        elseif blk.fix then
            out.waiting = true
            out.error = 'the wagons\' way is being cleared: ' .. blk.text
        else
            out.needs_you = true
            out.error = 'the wagons can\'t reach the underground depot: ' .. blk.text .. ' (not the AI\'s to clear)'
        end
        return out
    end
    if any_depot() and not beside then return {ok = false, rejected = true, error = 'a trade depot already stands'} end
    local c = d.depot
    if road_claim(d.tiles) or overlaps(road_dry_front(), c.x - 2, c.y - 2, c.x + 2, c.y + 2, c.z) then
        return {ok = false, error = 'the dry front claims part of the depot or its road'}
    end
    local good, failed = qf_try('build', {{x = 0, y = 0, text = 'D'}}, c.z, c.x, c.y, dry_run)
    if failed == 'dry' and opts and opts.mend then        -- (0.110 4.2) why not, and what can be done: lua/ai-depot-spot.lua
        local okh, h = pcall(function()
            return reqscript('ai-depot-spot').help(d, {info = info, built = wagon_building, remove = remove_building,
                box = function(id) local b = df.building.find(id) return b and {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2} end,
                try = function(x, y, z)
                    if overlaps(road_dry_front(), x - 2, y - 2, x + 2, y + 2, z) then return false end
                    return (qf_try('build', {{x = 0, y = 0, text = 'D'}}, z, x, y, true))
                end,
                dig = function(x, y, z, k)
                    local reserved = road_dry_front()
                    if reserved and reserved(x, y, z) then return false end
                    return (qf_try('dig', {{x = 0, y = 0, text = k}}, z, x, y))
                end}, dry_run)
        end)
        h = okh and type(h) == 'table' and h or {error = 'its floor could not be read: ' .. tostring(h):sub(1, 120)}
        if h.ok then return {ok = true, stage = 'placed', fixed = h.fixed, note = h.note, dry_run = dry_run or nil} end
        if h.waiting then return {ok = false, rejected = true, waiting = true, stage = 'placed', error = h.error} end
        if h.spot then
            d.depot = {x = h.spot.x, y = h.spot.y, z = c.z}
            c = d.depot
            if overlaps(road_dry_front(), c.x - 2, c.y - 2, c.x + 2, c.y + 2, c.z) then
                return {ok = false, error = 'the dry front claims part of the depot'}
            end
            good, failed = qf_try('build', {{x = 0, y = 0, text = 'D'}}, c.z, c.x, c.y, dry_run)
        end
        if failed == 'dry' then
            return {ok = false, why = h.error, error = ('the game would not place the trade depot in the hall at x%d y%d elevation %d: %s')
                        :format(c.x, c.y, ez(c.z), tostring(h.error))}
        end
    end
    if failed == 'dry' then
        return {ok = false, error = ('the game would not place the trade depot in the hall at x%d y%d elevation %d')
                    :format(c.x, c.y, ez(c.z))}
    elseif not good then
        return {ok = false, error = ('the game refused the trade depot at x%d y%d'):format(c.x, c.y)}
    end
    local out = {ok = true, stage = 'placed', x = c.x, y = c.y, elevation = ez(c.z), dry_run = dry_run or nil}
    if dry_run then return out end
    save_deep_depot(d)
    return out
end
