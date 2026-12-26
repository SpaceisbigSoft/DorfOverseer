-- (0.105.46, I6) The deep section's caverns: which sample tiles of each found
-- cavern the dwarves have seen, and whether any of them joins the fort's
-- ground (the walk groups the citizens stand in).
--
-- Why: get_deep read 16 sample tiles of every block of every found cavern
-- (~1,300 blocks a cavern) each report, nearly all still hidden in a sealed
-- fort: most of the deep section's 265 ms (run check 12-13 Nov). A tile once
-- seen is never hidden again, so the seen samples are kept (per map) and
-- only the blocks with samples still hidden are read again:
--   * every report: the seen samples' walk groups (the "open" test, up to
--     OPEN_CHECKS a cavern, as before), and the blocks in the columns round
--     each citizen (NEAR_MAX at most: where a breach from the fort shows
--     first);
--   * the rest of the hidden blocks in slices (lua/ai-slices.lua), a whole
--     pass every few reports; the first pass for a map (or after a cavern is
--     found) is walked whole, as before.
-- (0.114) fort_groups: the walk groups the "open" test may go by. One dwarf lost
-- on a sealed cavern's floor made his ground the fort's, and Cavern1 read open
-- (game 4, 28 Galena 257: a messenger climbed down, every way shut or none).
-- Pure reads; nothing is changed in the game.
--@module = true

SCAN_MS = 30          -- a report's slice of the hidden blocks
SCAN_ITEMS = nil      -- and its count of blocks (nil: time only; the tests set it)
NEAR_MAX = 300        -- blocks round the citizens read every report
OPEN_CHECKS = 4000    -- seen samples whose walk group is looked at, a cavern (as before)
FULL = 0xFFFF         -- all 16 samples of a block seen

CAVERN_SCAN = CAVERN_SCAN or nil   -- {key, caverns = {[name] = state}}

local function slices()
    local ok, S = pcall(reqscript, 'ai-slices')
    return ok and type(S) == 'table' and S.run and S or nil
end

-- a cavern's state for its block positions: mask (per block, the samples
-- seen), seen (the seen samples, in the order found), cols (block column ->
-- block indexes)
local function cavern_state(blocks)
    local c = {blocks = blocks, mask = {}, seen = {}, cols = {}}
    for i, p in ipairs(blocks) do
        local k = (p[1] // 16) .. ',' .. (p[2] // 16)
        local l = c.cols[k]
        if not l then l = {}; c.cols[k] = l end
        l[#l + 1] = i
    end
    return c
end

-- read block i's hidden samples again; returns true when the block was read
function scan_block(c, i)
    local m = c.mask[i] or 0
    if m == FULL then return false end
    local p = c.blocks[i]
    local block = dfhack.maps.getTileBlock(p[1], p[2], p[3])
    if not block then
        c.mask[i] = FULL            -- no block there: nothing to see
        return false
    end
    local des = block.designation
    for sx = 0, 3 do
        local row = des[sx * 5]
        for sy = 0, 3 do
            local bit = 1 << (sx * 4 + sy)
            if m & bit == 0 and not row[sy * 5].hidden then
                m = m | bit
                c.seen[#c.seen + 1] = {x = p[1] + sx * 5, y = p[2] + sy * 5, z = p[3]}
            end
        end
    end
    c.mask[i] = m
    return true
end

-- The state for this map (`key`) and these caverns: rows = {{name, blocks =
-- {{x, y, z}, ...}}, ...} (the block positions, as the deep section keeps them)
function state_for(key, rows)
    local st = CAVERN_SCAN
    if not st or st.key ~= key then
        st = {key = key, caverns = {}}
        CAVERN_SCAN = st
    end
    for _, r in ipairs(rows) do
        local c = st.caverns[r.name]
        if not c or (c.blocks ~= r.blocks and #c.blocks ~= #r.blocks) then
            st.caverns[r.name] = cavern_state(r.blocks)
        end
    end
    return st
end

-- == Whose ground is the fort's? (0.114) ==

-- A building that shows somebody lives there: anything but a locked door, hatch or the like (that is the barrier
-- itself), a trap (it guards the way) and what is only ordered or half built. Unread: it shows it.
local TRAPS = {CageTrap = true, StoneFallTrap = true, WeaponTrap = true}
local function shows_fort(b)
    local oko, ordered = pcall(function() return b:getBuildStage() < b:getMaxBuildStage() end)
    if oko and ordered == true then return false end
    local okt, trap = pcall(function()
        return b:getType() == df.building_type.Trap and TRAPS[df.trap_type[b.trap_type]]
    end)
    if okt and trap then return false end
    local ok, locked = pcall(function() return b.door_flags.forbidden end)
    return not (ok and locked == true)
end

-- Is a building of the fort's in one of these walk groups? Marks them false in `cand`.
local function drop_built(cand)
    for _, b in ipairs(df.global.world.buildings.all) do
        local g = dfhack.maps.getWalkableGroup({x = b.centerx, y = b.centery, z = b.z})
        if cand[g] and shows_fort(b) then cand[g] = nil end
        if next(cand) == nil then return end
    end
end

-- fort_groups(cits, groups, gids) -> groups', lost
--   cits: the citizens' {x, y, z}; groups: the walk groups they stand in; gids: {[global feature] = a cavern's name}.
--   groups' leaves out a group only when ALL of this is sure: everybody in it stands on a cavern's own tiles, it is
--   neither the fort's inside (ai-gates fort_interior) nor where most citizens are, and nothing of the fort's is
--   built in it. So the cavern reads as it would had they never gone down. Any doubt, any error: groups as they came
--   (a cavern too many read open costs a look; one too few costs the fort).
--   lost: {[cavern's name] = how many citizens stand in the groups left out}, nil for none.
function fort_groups(cits, groups, gids)
    local ok, kept, lost = pcall(function()
        local cand, n, by = {}, {}, {}
        local bad = {}
        for _, p in ipairs(cits) do
            local g = dfhack.maps.getWalkableGroup({x = p.x, y = p.y, z = p.z})
            if g and g ~= 0 then
                n[g] = (n[g] or 0) + 1
                local name
                local des = dfhack.maps.getTileFlags(p.x, p.y, p.z)
                if des and des.feature_global then      -- (feature_local: the block's other feature, no cavern of its)
                    local block = dfhack.maps.getTileBlock(p.x, p.y, p.z)
                    name = block and gids[block.global_feature]
                end
                if name then
                    cand[g] = true
                    by[g] = by[g] or {}
                    by[g][name] = (by[g][name] or 0) + 1
                else
                    bad[g] = true
                end
            end
        end
        for g in pairs(bad) do cand[g] = nil end
        if next(cand) == nil then return groups end
        local most = 0
        for _, k in pairs(n) do most = math.max(most, k) end
        for g, k in pairs(n) do if k == most then cand[g] = nil end end     -- (a tie: both are kept)
        if next(cand) == nil then return groups end
        if reqscript('ai-cavern-ways').switch('lost') ~= true then return groups end
        local inside = reqscript('ai-gates').fort_interior()
        if not (inside and type(inside.group) == 'number' and inside.group ~= 0) then return groups end
        cand[inside.group] = nil
        if next(cand) ~= nil then drop_built(cand) end
        if next(cand) == nil then return groups end
        local out, who = {}, {}
        for g, v in pairs(groups) do if not cand[g] then out[g] = v end end
        for g in pairs(cand) do for name, k in pairs(by[g]) do who[name] = (who[name] or 0) + k end end
        return out, who
    end)
    if ok and kept then return kept, lost end
    return groups, nil
end

-- scan(rows, groups, positions, key, now) -> {[name] = {seen, open, open_at}}
--   groups: the citizens' walk groups ({[g] = true}); positions: the citizens' {x, y, z}
function scan(rows, groups, positions, key, now)
    local st = state_for(key, rows)
    local names = {}
    for _, r in ipairs(rows) do names[#names + 1] = tostring(r.name) end
    -- the columns round the citizens, each cavern's blocks there
    local near = 0
    local cols = {}
    for _, p in ipairs(positions or {}) do
        local bx, by = p.x // 16, p.y // 16
        for dx = -1, 1 do
            for dy = -1, 1 do cols[(bx + dx) .. ',' .. (by + dy)] = true end
        end
    end
    for _, r in ipairs(rows) do
        local c = st.caverns[r.name]
        for k in pairs(cols) do
            for _, i in ipairs(c.cols[k] or {}) do
                if near >= NEAR_MAX then break end
                if scan_block(c, i) then near = near + 1 end
            end
        end
    end
    -- the rest, in slices
    local S = slices()
    local function items()
        local out = {}
        for _, r in ipairs(rows) do
            local c = st.caverns[r.name]
            for i = 1, #c.blocks do
                if (c.mask[i] or 0) ~= FULL then out[#out + 1] = {c, i} end
            end
        end
        return out
    end
    local function visit(_, it) scan_block(it[1], it[2]) end
    local status
    if S then
        local _, s2, done, total = S.run('cavern_scan', {key = key .. '|' .. table.concat(names, ','), now = now,
                                                         ttl = 0, whole_first = true, items = items,
                                                         init = function() return true end, visit = visit,
                                                         max_ms = SCAN_MS, max_items = SCAN_ITEMS})
        status = {state = s2, done = done, total = total, near = near}
    else
        for _, it in ipairs(items()) do pcall(visit, nil, it) end
        status = {state = 'done', near = near}
    end
    -- the open test: the seen samples' walk groups. (r9, A4 23) OPEN_CHECKS a
    -- report, from where the last report stopped (round the list), so a cavern
    -- with more seen samples than that is looked at whole over a few reports
    -- (only the first 4000 were read: a later breach far from them was never
    -- found); an open sample is looked at first again the next report
    local out = {}
    for _, r in ipairs(rows) do
        local c = st.caverns[r.name]
        local row = {seen = #c.seen, open = false}
        local total = #c.seen
        local start = math.tointeger(c.open_next) or 1
        if start < 1 or start > total then start = 1 end
        local i = start
        for _ = 1, math.min(total, OPEN_CHECKS) do
            local p = c.seen[i]
            local g = dfhack.maps.getWalkableGroup({x = p.x, y = p.y, z = p.z})
            if g ~= 0 and groups[g] then
                row.open = true
                row.open_at = {x = p.x, y = p.y, z = p.z}
                break
            end
            i = i % total + 1
        end
        c.open_next = i
        out[r.name] = row
    end
    LAST_STATUS = status
    return out, status
end
