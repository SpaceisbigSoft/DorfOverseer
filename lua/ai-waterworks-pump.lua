-- ai-waterworks-pump (0.112, 8.3): the pump stack's plan, and its emergency stop.
--
-- A part of ai-waterworks (see ai-waterworks-steps): every name here is reqscript('ai-waterworks').name.
--
-- How a screw pump works (the wiki's Screw pump page; DFHack's own pump_stack.csv is built so): two tiles, the input
-- one walked on by whoever works it, the output one closed to all. It takes its water from ONE LEVEL UNDER THE TILE
-- BESIDE ITS INPUT (that tile must be open), and puts it on the tile beside its output, on its own level, no higher.
-- The stack planned before 0.112 had two tiles a level: no open tile beside any input, nothing beside any output. Not
-- one of its pumps could have drawn a drop, and its stair was locked, so nobody could have worked them either.
--
-- Now four tiles a level in a line, H I O E, the pumps one over the other and turned about each level:
--
--   level 2   [H: water] [I: output] <- [O: input] [E: open]        walkway beside O, two tiles
--   level 1   [H: open]  [I: input] -> [O: output] [E: water]       walkway beside I
--   zs  lake ~ plug - gate - [H: the sump]                          stair C two tiles beside I, on every level
--
-- Under each output (but the lowest) the floor is open: the pumps pass their power on there. No walkway, input or
-- stair touches a water tile of its level, not by a corner, so whoever works the pumps stands dry and the hatch over
-- the stair needs no lock. The open tiles are cut by DFHack once nobody is near: a miner could be left behind one.

if not WATERWORKS_PART_LOCALS then qerror('ai-waterworks-pump is a part of ai-waterworks; run ai-waterworks') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-waterworks-pump'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local key, rock, still_water, N4, N8, dug, undug, fort_box = WATERWORKS_PART_LOCALS.key, WATERWORKS_PART_LOCALS.rock, WATERWORKS_PART_LOCALS.still_water, WATERWORKS_PART_LOCALS.N4, WATERWORKS_PART_LOCALS.N8, WATERWORKS_PART_LOCALS.dug, WATERWORKS_PART_LOCALS.undug, WATERWORKS_PART_LOCALS.fort_box

local function step_to(c, d, n) return {x = c.x + d[1] * n, y = c.y + d[2] * n} end
local function roofed(t) return t ~= nil and (t.shape == 'WALL' or t.shape == 'FLOOR') and not t.outside end

-- one stack: its water at src, the line running off in direction d, its stair on the side q. The plan, or nil, why
local function stack_plan(src, d, q, zs, zt)
    local lift = zt - zs
    local P, G, H, I, O, E = step_to(src, d, 1), step_to(src, d, 2), step_to(src, d, 3), step_to(src, d, 4), step_to(src, d, 5), step_to(src, d, 6)
    local C = step_to(I, q, 2)
    local p = {kind = 'pump', shape = 4, dig = {}, dig2 = {}, dig_now2 = true, builds = {}, tiles = {}, wet = {}, dry = {}, down = {}, stops = {},
               gate = {x = G.x, y = G.y, z = zs}, plug = {x = P.x, y = P.y, z = zs, text = 'd'}, lift = lift, power = 'dwarf',
               source = {x = src.x, y = src.y, z = zs}, src = {x = src.x, y = src.y, z = zs}}
    local own = {}
    local function put(list, c, z, text) table.insert(list, {x = c.x, y = c.y, z = z, text = text}); own[key(c.x, c.y, z)] = true end
    local function wet(c, z) table.insert(p.wet, {x = c.x, y = c.y, z = z}); own[key(c.x, c.y, z)] = true end
    local function dry(c, z) table.insert(p.dry, {x = c.x, y = c.y, z = z}) end
    wet(P, zs); wet(G, zs); wet(H, zs)
    local below
    for z = zs + 1, zt do
        local odd = (z - zs) % 2 == 1
        local input, output, open, water = odd and I or O, odd and O or I, odd and H or E, odd and E or H
        put(p.dig2, open, z, 'h'); dry(open, z)
        put(p.dig, input, z, 'd'); dry(input, z)
        if z > zs + 1 then put(p.dig, output, z, 'd'); table.insert(p.dig2, {x = output.x, y = output.y, z = z, text = 'h'})
        else put(p.dig, output, z, 'd') end
        dry(output, z)
        p.stops[key(output.x, output.y, z)] = true                    -- (the pump itself closes this tile)
        put(p.dig, water, z, 'd'); wet(water, z)
        put(p.dig, C, z, z == zs + 1 and 'u' or 'i'); dry(C, z)
        put(p.dig, step_to(input, q, 1), z, 'd'); dry(step_to(input, q, 1), z)
        if not odd then put(p.dig, step_to(O, q, 2), z, 'd'); dry(step_to(O, q, 2), z) end
        local fx, fy = input.x - output.x, input.y - output.y         -- quickfort's Msu k m h: water from north, east, south, west
        table.insert(p.builds, {x = math.min(input.x, output.x), y = math.min(input.y, output.y), z = z, kind = 'ScrewPump', after = below,
                                text = ('Ms%s(%dx%d)'):format(fy == -1 and 'u' or fx == 1 and 'k' or fy == 1 and 'm' or 'h', fx ~= 0 and 2 or 1, fy ~= 0 and 2 or 1)})
        below = #p.builds
        p.down[key(input.x, input.y, z)] = true
    end
    put(p.dig2, G, zs, 'd')
    -- the reservoir beside the top pump's water tile, away from the pumps
    local top, away = lift % 2 == 1 and E or H, lift % 2 == 1 and 1 or -1
    local R = step_to(top, d, 2 * away)
    p.reservoir = {x = R.x, y = R.y, z = zt}
    p.test = {mode = 'rise', x = R.x, y = R.y, z = zt, want = 4}
    for dx = -1, 1 do for dy = -1, 1 do
        local c = {x = R.x + dx, y = R.y + dy}
        put(p.dig, c, zt, 'd'); wet(c, zt)
        if not roofed(T(c.x, c.y, zt + 1)) then return nil, 'the floor over the reservoir is open' end
    end end
    if not roofed(T(top.x, top.y, zt + 1)) then return nil, 'the floor over the top pump\'s water is open' end
    for _, c in ipairs(p.wet) do table.insert(p.tiles, {x = c.x, y = c.y, z = c.z}) end
    -- whole rock everywhere, and all round it: the stack joins nothing but its water and its stair's top
    for _, l in ipairs({p.wet, p.dry}) do for _, c in ipairs(l) do
        if not rock(T(c.x, c.y, c.z)) then return nil, ('no solid rock for the stack at x%d y%d, elevation %d'):format(c.x, c.y, ez(c.z)) end
        for _, n in ipairs(N8) do
            local x, y = c.x + n[1], c.y + n[2]
            local t = not own[key(x, y, c.z)] and T(x, y, c.z)
            if t and t.shape ~= 'WALL' and not (c.x == P.x and c.y == P.y and c.z == zs and t.liquid) then
                return nil, ('the stack would open into something at x%d y%d, elevation %d'):format(x, y, ez(c.z))
            end
        end
    end end
    local ctop, rtop = T(C.x, C.y, zt + 1), T(R.x, R.y, zt + 1)
    for _, t in ipairs({ctop or false, rtop or false}) do
        if not (t and t.shape == 'FLOOR' and not t.outside and not t.building) then return nil, 'no free fort floor over the stack\'s stair and its reservoir' end
    end
    table.insert(p.dig, 1, {x = C.x, y = C.y, z = zt + 1, text = 'j'})
    table.insert(p.builds, {x = C.x, y = C.y, z = zt + 1, text = 'H', kind = 'Hatch'})
    p.stair = {x = C.x, y = C.y, z = zt + 1}
    return p
end

-- W4: still water from a level below lifted to a 3x3 reservoir under the fort's lowest level (a well goes over it
-- later), first by dwarves (the pump operator labour), then by the power (ai-waterworks-power).
function pump_at(src, fb, w, far)
    local groups = far and citizen_groups() or nil     -- (0.105.38 review) a far stack: its top where the dwarves walk
    local zt, zs = fb.z_low - 1, src.z
    local lift = zt - zs
    if lift < 1 then return nil, 'the water is not below the reservoir level' end
    if lift > PUMP_MAX_LIFT then return nil, ('the water is %d levels under the fort (%d at most)'):format(lift, PUMP_MAX_LIFT) end
    if not still_water(T(src.x, src.y, zs)) then return nil, 'the water under the fort is not still and fresh' end
    local stands, whole = water_top(src)
    if not whole then return nil, ('the water under the fort is too big to look at whole (over %d tiles): how high it stands is not known'):format(HEAD_TILES) end
    if stands > zs then
        return nil, ('the water stands %d level(s) over the stack\'s sump and would push up into it'):format(stands - zs)
    end
    local why
    for _, d in ipairs(N4) do for _, s in ipairs({1, -1}) do
        local p, w1 = stack_plan(src, d, {-d[2] * s, d[1] * s}, zs, zt)
        if p and far and not (groups[walk_group(p.reservoir.x, p.reservoir.y, zt + 1)] == true and groups[walk_group(p.stair.x, p.stair.y, zt + 1)] == true) then
            p, w1 = nil, ('the far reservoir\'s site at x%d y%d is not where the dwarves can walk'):format(p.reservoir.x, p.reservoir.y)
        end
        if p then
            local taken = {[key(p.stair.x, p.stair.y, zt + 1)] = true, [key(p.reservoir.x, p.reservoir.y, zt + 1)] = true}
            local lv = lever_spot(p.stair.x, p.stair.y, zt + 1, taken)
            if not lv then return nil, 'no free floor for the pump\'s lever' end
            lv.name = 'AI pump'
            p.lever = lv
            for _, b in ipairs(w.bodies or {}) do if b.kind == 'river' then p.wheel = 'possible on the river' end end
            local by = bypass(p)
            w1 = by and by.why or far and (far_route_check(p, false) or stage_plan(p)) or dry_try(p)
            if not w1 then return p end
        end
        why = why or w1
    end end
    return nil, why
end

function plan_pump()
    local fb = fort_box()
    if not fb then return nil, 'no citizens' end
    local w = water_survey()
    if not w then return nil, 'no water survey yet' end
    local src
    for _, b in ipairs(w.bodies or {}) do
        if b.kind == 'pool' and b.nearest and b.nearest.z < fb.z_low then src = b.nearest end
    end
    -- (0.105.38) the whole map's other underground pools under the fort, the
    -- cheapest first (the stack stands beside its water, under a fort floor)
    local far = far_sources(w, function(b)
        return b.underground == true and b.nearest.z < fb.z_low and (tonumber(b.salt_share) or 0) == 0 end, src)
    if not src and #far == 0 then
        return nil, 'no still water under the fort outside the caverns (cavern water is not tunnelled to)'
    end
    local why
    if src then
        local p, w1 = pump_at(src, fb, w)
        if p then return p end
        why = w1
    end
    for _, b in ipairs(far) do
        local p, w2 = pump_at(b.nearest, fb, w, true)
        if p then p.far = {d = tonumber(b.d) or 0, kind = 'pool'} return p end
        why = why or w2
    end
    return nil, why
end
PLANNERS.pump = plan_pump

-- The open tiles (dig2), cut by DFHack all at once while nobody stands in the stack. nil: cut; or what it waits for
function pump_cut(p)
    local left = undug(p.dig2)
    if #left == 0 then return nil end
    local at = {}
    for _, l in ipairs({p.dry, p.wet}) do for _, c in ipairs(l) do at[key(c.x, c.y, c.z)] = true end end
    for _, c in ipairs(citizens() or {}) do if at[key(c.x, c.y, c.z)] then return 'somebody is still in the stack: its floors are opened when it is empty' end end
    for _, c in ipairs(left) do
        if designate({{x = c.x, y = c.y, text = c.text}}, c.z, 'dig') then dig_now(c.x, c.y, c.z) end
        if not dug(T(c.x, c.y, c.z), c.text) then undesignate({c}); cancel_dig_jobs({c}) end
    end
    left = #undug(p.dig2)
    return left > 0 and ('DFHack left %d of the stack\'s floors shut'):format(left) or nil
end

-- the pumps stand still at once: nobody works them, the power's gear is let go (its state in st, saved by the caller)
function pumps_stop(st)
    local pw, pr = st.works.pump, st.works.power
    for _, b in ipairs(type(pw) == 'table' and type(pw.plan) == 'table' and pw.plan.builds or {}) do
        local bb = b.kind == 'ScrewPump' and building(b.x, b.y, b.z, 'ScrewPump')
        if bb and bb.built then set_pump_manual(bb.id, false) end
    end
    if type(pw) == 'table' then pw.manual, pw.manual_since = nil, nil end
    local sw = type(pr) == 'table' and pr.lever_id and type(pr.plan) == 'table' and pr.plan.switch and pr.plan.builds[pr.plan.switch]
    if not sw then return end
    cancel_pulls(pr.lever_id)
    local g = building(sw.x, sw.y, sw.z, 'GearAssembly')
    if g and g.built and gear_engaged(g.id) ~= false then pull(pr.lever_id, true); pr.engaged = false end
end
