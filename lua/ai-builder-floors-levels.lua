-- ai-builder-floors-levels: (0.120 w2, taken out of ai-builder-floors for size) which stairs a floor may hang on, and which of
-- their levels are tried, in order.
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-floors-levels'] = '0.110.0'   -- bumped with BRIDGE_VERSION

-- The hint's levels as a band for spine_first (where to look for the spine's stair), or the plan's.
function hint_band(hint, plan)
    local lo, hi, first
    for _, e in ipairs(type(hint.elevs) == 'table' and hint.elevs or {}) do
        local z = math.tointeger(e)
        if z then
            z = z - OFFSET
            first = first or z
            lo, hi = math.min(lo or z, z), math.max(hi or z, z)
        end
    end
    if first then return {lo = lo, hi = hi, target = first} end
    return plan_band(plan)
end

-- (r3 g1) The number of floors tried on each stair after the first (0: the old search, FLOORS_TRY
-- in all): the hint's stair_tries, else FLOOR_STAIR_TRIES.
function stair_tries(hint)
    local n = math.tointeger(hint.stair_tries)
    if n == nil then n = math.tointeger(FLOOR_STAIR_TRIES) or 0 end
    return math.max(0, math.min(3, n))
end

-- (r3 g1) The stair list with `st` ({x, y}, a stair the brain knows: a district's stairwell, the
-- survey's) in it, right after the first (the spine): spine_first finds it where the dwarves walk.
-- Returns the list and whether it was put in.
local function with_stair(list, st, band, at)
    local sx, sy = math.tointeger(type(st) == 'table' and st.x), math.tointeger(type(st) == 'table' and st.y)
    if not (sx and sy) then return list, false end
    for i, s in ipairs(list) do
        if s.x == sx and s.y == sy then
            if i < at then return list, false end
            if i == at then return list, true end          -- (0.111) in its place already: the next named goes after it, not before
            local out = {}
            for j = 1, at - 1 do out[#out + 1] = list[j] end
            out[#out + 1] = s
            for j = at, #list do if j ~= i then out[#out + 1] = list[j] end end
            return out, true
        end
    end
    local ok, l2 = pcall(spine_first, list, {spine = {x = sx, y = sy}}, band)
    if not (ok and type(l2) == 'table' and #l2 > #list and l2[1].x == sx and l2[1].y == sy) then return list, false end
    local out = {}
    for j = 1, at - 1 do out[#out + 1] = list[j] end
    out[#out + 1] = l2[1]
    for j = at, #list do out[#out + 1] = list[j] end
    return out, true
end

-- The stairs a floor may hang on, FLOOR_STAIRS at most: the hint's spine when it is a stair the
-- dwarves use, then the others in their own order. (r3 g1) With stair_tries on: the stairs the
-- hint names (`stairs`) right after the spine, and FLOOR_STAIRS_MORE at most when it names any;
-- one stair a stairwell (FLOOR_STAIRS_APART).
function floor_stairs(stairs, hint, plan)
    local list = stairs
    if type(hint.spine) == 'table' then
        local ok, l2 = pcall(spine_first, stairs, {spine = hint.spine}, hint_band(hint, plan))
        if ok and type(l2) == 'table' and #l2 > 0 then list = l2 end
    end
    local more = stair_tries(hint) > 0
    local named = 0
    if more and type(hint.stairs) == 'table' and #list > 0 then
        local band = hint_band(hint, plan)
        for i, st in ipairs(hint.stairs) do
            if i > 6 then break end
            local put
            list, put = with_stair(list, st, band, 2 + named)
            if put then named = named + 1 end
        end
    end
    local cap = FLOOR_STAIRS
    if named > 0 then cap = math.max(cap, math.min(math.tointeger(FLOOR_STAIRS_MORE) or cap, 1 + named)) end
    local apart = more and FLOOR_STAIRS_APART and (math.tointeger(STAIRWELL_APART) or 6) or 0
    local out = {}
    for _, s in ipairs(list) do
        if #out >= cap then break end
        local alone = true
        for _, k in ipairs(out) do
            if math.max(math.abs(k.x - s.x), math.abs(k.y - s.y)) < apart then alone = false break end
        end
        if alone then out[#out + 1] = s end
    end
    return out
end

-- One stair's levels to try, in order: {z, extend}. The hint's elevations in its order; else the
-- plan's band, nearest its target; else the stair's levels nearest the dwarves. A level under the
-- stair's bottom comes after every level the stair reaches, and only within the plan's reach.
function floor_levels(stair, hint, band, ceil_z)
    local reach = (band and band.extend) or PLAN_EXTEND
    local through, below, seen = {}, {}, {}
    local reached = stair_reach(stair)      -- (0.109.4) not under a shut hatch (ai-builder-halls)
    local function take(z, extend)
        if seen[z] or (ceil_z and z > ceil_z) or z < 1 then return end
        seen[z] = true
        if not reached(math.max(z, stair.z_bottom)) then return end
        if not extend and z >= stair.z_bottom and z <= stair.z_top then
            table.insert(through, {z = z, extend = false})
        elseif z < stair.z_bottom and z >= stair.z_bottom - reach then
            table.insert(below, {z = z, extend = true})
        end
    end
    local elevs = {}
    for _, e in ipairs(type(hint.elevs) == 'table' and hint.elevs or {}) do
        local z = math.tointeger(e)
        if z then table.insert(elevs, z - OFFSET) end
    end
    if #elevs > 0 then
        for _, z in ipairs(elevs) do take(z, false) end
    elseif band then
        for _, lv in ipairs(stair_levels(stair, band, true, 'near')) do take(lv.z, lv.extend) end
    else
        for _, lv in ipairs(stair_levels(stair, nil, false)) do take(lv.z, lv.extend) end
    end
    for _, lv in ipairs(below) do table.insert(through, lv) end
    -- (0.118 6.4) three new forts of six dug their first temple or tombs into the soil over their floor: the halls offered
    -- lay four levels under a stair that may grow by three
    if #through == 0 and hint.lasting then
        local near
        for _, z in ipairs(elevs) do
            if z < stair.z_bottom and z >= stair.z_bottom - FLOOR_LAST_REACH and z >= 1 and not (ceil_z and z > ceil_z)
                    and reached(stair.z_bottom) and (not near or z > near) then near = z end
        end
        if near then table.insert(through, {z = near, extend = true}) end
    end
    return through
end
