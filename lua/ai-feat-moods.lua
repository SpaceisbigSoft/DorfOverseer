-- (0.105.152 moods) Failed strange moods near zero: what the fort can really
-- give a mood, the moods' own clocks, trees for a log, the moods' jobs first.
--
-- 5 Dec 2026, six forts: 58 moods, 9 failed (2 logs, 2 raw green glass, a bar,
-- leather, bone, silk, yarn), and every insanity of the run was one of them.
-- The counts were wrong: 62 "metal bars" with 32 of them coal and coke, "12
-- logs" with none in reach for a year, and nobody read DF's own mood clock.
--
--   section mood_stock (cached STOCK_TICKS):
--     {bars, pig_iron, plant, silk, yarn (whole cloths), leather, logs, bones,
--      shells, wool, rough, cut, blocks, glass, hides: each free, whole, in the
--      dwarves' walk, no trader's or hospital's item, counted to
--      STOCK_ENOUGH; far = {logs = n, ...}: usable but out of the walk;
--      clocks = {["unit id"] = ticks left};
--      trees = {near, marked}: trees in reach (counted to 20) while logs are
--      short; rush: jobs that would feed a mood and aren't done first;
--      careful: the counting's switch; error}
--   mood_fell {limit, unit_id}   the nearest trees in reach marked for felling
--   mood_rush {}                 those jobs' do_now set (DF: done before others)
--   mood_place_shop {kind}       WoodFurnace or Farmers on free floor
--   mood_opts {careful, imports} the careful counting, and what was bought counted as the fort's (kept in the save)
--@ module = true
PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

STOCK_TICKS = 300
STOCK_ENOUGH = 100
TREES_ENOUGH = 20
FELL_MAX = 5
DANGER_TILES = 25
MEMO = MEMO or {}

local function M() return reqscript('ai-moods') end

local function now_tick() return U.abs_tick() end

-- the walk group most citizens stand in (one shut out is no measure of the fort)
function fort_group()
    local n, best, bn = {}, nil, 0
    for _, u in ipairs(U.citizens(true)) do
        local ok, g = pcall(function()
            local x, y, z = dfhack.units.getPosition(u)
            return x and dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0
        end)
        if ok and type(g) == 'number' and g ~= 0 then
            n[g] = (n[g] or 0) + 1
            if n[g] > bn then best, bn = g, n[g] end
        end
    end
    return best
end

local function group_at(it)
    local x, y, z = dfhack.items.getPosition(it)
    return x and dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0
end

-- (0.118 speed) asked once a material in one count: a fort has hundreds of rough gems and bars of a few kinds
local TOKENS
local function token(it)
    local ok, mt, mi = pcall(function() return it:getActualMaterial(), it:getActualMaterialIndex() end)     -- (what decode goes by)
    local by = ok and TOKENS and type(mt) == 'number' and type(mi) == 'number' and TOKENS
    if by then
        by[mt] = by[mt] or {}
        if by[mt][mi] then return by[mt][mi] end
    end
    local m = dfhack.matinfo.decode(it)
    local t = m and m:getToken() or ''
    if by then by[mt][mi] = t end
    return t
end

-- each item list, and which counter an item of it adds to (nil: none). An
-- error in one is a failed read, never "none".
local LISTS = {
    {'BAR', function(it)
        local t = token(it)
        if not t:find('^INORGANIC:') then return nil end         -- coal, coke, soap, ash, potash
        return t == 'INORGANIC:PIG_IRON' and 'pig_iron' or 'bars'
    end, 'bars'},
    {'CLOTH', function(it, mood)
        if it:getTotalDimension() < mood.CLOTH_DIM then return nil end
        return mood.cloth_kind(it)
    end},
    {'SKIN_TANNED', function() return 'leather' end, 'leather'},
    {'WOOD', function() return 'logs' end, 'logs'},
    -- (0.109.1) green glass only: every glassmaker's mood of the night named it, and clear or crystal stood in for it
    {'ROUGH', function(it)
        local t = token(it)
        return t:find('^GLASS_GREEN') and 'glass' or t:find('^GLASS') and 'glass_other' or 'rough'
    end},
    {'SMALLGEM', function() return 'cut' end, 'cut'},
    {'BLOCKS', function() return 'blocks' end, 'blocks'},
    {'CORPSEPIECE', function(it)
        local c = it.corpse_flags
        if c.unbutchered then return nil end
        return c.bone and 'bones' or c.shell and 'shells' or c.yarn and 'wool' or nil
    end},
}
local COUNTERS = {'bars', 'pig_iron', 'plant', 'silk', 'yarn', 'leather', 'logs', 'bones', 'shells', 'wool',
                  'rough', 'cut', 'blocks', 'glass', 'glass_other'}

function count_stock(out)
    TOKENS = {}
    local mood = M()
    local group = fort_group()
    if not group then error('no citizen stands anywhere walkable') end
    for _, k in ipairs(COUNTERS) do out[k] = 0 end
    out.far = {}
    local okk, put_by = pcall(function() return reqscript('ai-mood-keep').ids() end)      -- (0.110) forbidden, but ours for a mood
    put_by = okk and put_by or {}
    for _, row in ipairs(LISTS) do
        for _, it in ipairs(df.global.world.items.other[row[1]]) do
            if row[3] and out[row[3]] >= STOCK_ENOUGH then break end
            local k = row[2](it, mood)
            if k and out[k] < STOCK_ENOUGH and (mood.item_standing(it) == 'free' or put_by[tostring(it.id)]) then
                local n = row[1] == 'CORPSEPIECE' and 1 or it:getStackSize()
                if group_at(it) == group then out[k] = out[k] + n
                else out.far[k] = (out.far[k] or 0) + n end
            end
        end
    end
    return group
end

-- --- trees ------------------------------------------------------------------------

local function beside(t, group)
    for dy = -1, 1 do for dx = -1, 1 do
        if (dx ~= 0 or dy ~= 0)
                and dfhack.maps.getWalkableGroup(xyz2pos(t.x + dx, t.y + dy, t.z)) == group then return true end
    end end
    return false
end

local function in_grove(g, t)
    return type(g) == 'table' and g.x1 and g.z == t.z and t.x >= g.x1 and t.x <= g.x2 and t.y >= g.y1 and t.y <= g.y2
end

-- the trees the fort's dwarves can stand beside, far from every danger, the
-- grove's left alone; caverns: only a layer with no danger near it
function trees_in_reach(group, fresh, stop)
    local F = reqscript('ai-forestry')
    local c = fresh and F.census(true) or F.census_sliced()
    local spots = U.danger_spots()
    local grove = U.site_get(F.FOREST_KEY, {}).grove
    local unsafe = F.unsafe_zs(c.trees, spots)
    local out = {}
    for _, t in ipairs(c.trees) do
        if not in_grove(grove, t) and not (t.where == 'cavern' and unsafe[t.z])
                and not U.near_danger(spots, t.x, t.y, t.z, DANGER_TILES) and beside(t, group) then
            table.insert(out, t)
            if stop and #out >= stop then break end
        end
    end
    return out
end

-- only near the gates while the civilians' surface work is kept there
local function near_gates()
    local ok, b = pcall(function()
        local N = reqscript('ai-near-gates')
        for _, x in ipairs(df.global.plotinfo.burrows.list) do
            if x.name == N.BURROW_NAME and #x.units > 0 then return x end
        end
    end)
    return ok and b or nil, ok
end

-- (cross round) A woodcutter the leash let go for scarce wood (lua/ai-feat-arrivals.lua):
-- an adult cutter on its list, in no burrow now, no full moon curfew: the trees
-- farther out can be felled. Not read: nobody.
local function cutter_free()
    local ok, yes = pcall(function()
        local a = reqscript('ai-feat-arrivals').report()
        if a.leash.on ~= true and a.leash.birds ~= true or a.leash.wood ~= true or a.moon.on ~= false then return false end
        for _, id in ipairs(a.leash.exempt or {}) do
            local u = df.unit.find(id)
            if u and #u.burrows == 0 and u.status.labors[df.unit_labor.CUTWOOD] == true
                    and not dfhack.units.isDead(u) then return true end
        end
        return false
    end)
    return ok and yes == true
end

local function alarm_down()
    local ok, idx = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx end)
    return ok and idx == 0
end

function act_fell(a)
    if not alarm_down() then
        return {ok = false, rejected = true, error = 'mood_fell: the alarm is up (or could not be read): no tree outside'}
    end
    local limit = math.floor(math.max(1, math.min(FELL_MAX, tonumber(a.limit) or 3)))
    local group = fort_group()
    if not group then return {ok = false, rejected = true, error = 'mood_fell: no citizen stands anywhere walkable'} end
    local ok, trees = pcall(trees_in_reach, group, true)
    if not ok then return {ok = false, error = 'mood_fell: the trees could not be read: ' .. tostring(trees):sub(1, 120)} end
    if #trees == 0 then
        return {ok = false, rejected = true, error = 'no tree the dwarves can reach away from danger'}
    end
    local x, y, z
    pcall(function()
        local u = a.unit_id and df.unit.find(math.floor(tonumber(a.unit_id)))
        if u then x, y, z = dfhack.units.getPosition(u) end
    end)
    if not x then
        for _, u in ipairs(U.citizens(true)) do
            x, y, z = dfhack.units.getPosition(u)
            if x then break end
        end
    end
    local b, read = near_gates()
    if not read then return {ok = false, rejected = true, error = 'mood_fell: the burrows could not be read'} end
    local rows, free = {}, b ~= nil and cutter_free()
    for _, t in ipairs(trees) do
        local kept = true                -- surface work kept near the gates: no tree farther out
        if b then
            local oki, inside = pcall(dfhack.burrows.isAssignedTile, b, xyz2pos(t.x, t.y, t.z))
            kept = oki and inside == true
        end
        if kept or free then table.insert(rows, {t = t, out = kept and 0 or 1, d = math.abs(t.x - x) + math.abs(t.y - y) + 3 * math.abs(t.z - z)}) end
    end
    table.sort(rows, function(p, q)
        if p.out ~= q.out then return p.out < q.out end          -- near the gates first
        if p.d ~= q.d then return p.d < q.d end
        if p.t.x ~= q.t.x then return p.t.x < q.t.x end
        return p.t.y < q.t.y
    end)
    if #rows == 0 then
        return {ok = false, rejected = true, error = 'no tree in reach near the gates, where the surface work is kept'}
    end
    local marked, standing, at = 0, 0, nil
    for i = 1, math.min(limit, #rows) do
        local t = rows[i].t
        if t.marked then
            standing = standing + 1
        elseif a.dry_run == true then
            marked = marked + 1
        else
            local okm, done = pcall(function()
                local plant = dfhack.maps.getPlantAtTile(t.x, t.y, t.z)
                return plant ~= nil and dfhack.designations.markPlant(plant) ~= false
            end)
            if okm and done then marked = marked + 1; t.marked = true end
        end
        at = at or {x = t.x, y = t.y, z = t.z, d = rows[i].d}
    end
    MEMO = {}
    if marked == 0 then
        return {ok = false, rejected = true, waiting = standing > 0 or nil,
                error = standing > 0 and ('the %d nearest tree(s) are marked for felling already'):format(standing)
                    or 'no tree could be marked'}
    end
    return {ok = true, marked = marked, standing = standing, in_reach = #rows, at = at, dry_run = a.dry_run or nil}
end

-- --- the moods' jobs first ------------------------------------------------------------

-- what a request needs -> DF's jobs that bring it (or bring what it is made of)
local FIBRE_JOBS = {'WeaveCloth', 'CollectWebs', 'SpinThread', 'ShearCreature', 'ProcessPlants'}
local JOBS = {CLOTH = FIBRE_JOBS, THREAD = FIBRE_JOBS,
              SKIN_TANNED = {'SlaughterAnimal', 'ButcherAnimal', 'TAN_A_HIDE'},
              CORPSEPIECE = {'SlaughterAnimal', 'ButcherAnimal'}, NONE = {'SlaughterAnimal', 'ButcherAnimal'},
              BAR = {'SmeltOre', 'MakeCharcoal'}, SMALLGEM = {'CutGems'}, BLOCKS = {'ConstructBlocks'},
              WOOD = {'FellTree'}, ROUGH = {'MakeRawGlass', 'CollectSand'}}

-- the units gathering for a mood, and what they still lack in reach: {job names}
local function wanted_jobs()
    local out, any = {}, false
    local H, mood = reqscript('ai-mood-help'), M()
    for _, u in ipairs(H.gathering_moods()) do
        for _, e in ipairs(mood.mood_report(u.job.current_job, u)) do
            if e.avail and not e.avail.enough then
                for _, j in ipairs(JOBS[e.item] or {}) do out[j] = true; any = true end
            end
        end
    end
    return any and out or nil
end

function rush(dry_run)
    local want = wanted_jobs()
    if not want then return 0, {} end
    local D = reqscript('ai-feat-donow')
    local n, names, jobs, held = 0, {}, {}, D.held()
    for _, j in require('utils').listpairs(df.global.world.jobs.list) do
        local name = df.job_type[j.job_type]
        if name == 'CustomReaction' then name = j.reaction_name end
        if want[name] and not j.flags.do_now and not j.flags.suspend and not held[tostring(j.id)] then
            n = n + 1
            names[name] = (names[name] or 0) + 1
            table.insert(jobs, j)
        end
    end
    if not dry_run and n > 0 then D.want('moods', jobs) end      -- (0.109) as many as there is room for, the rest in turn
    return n, names
end

function act_rush(a)
    local ok, n, names = pcall(rush, a.dry_run == true)
    if not ok then return {ok = false, error = 'mood_rush: ' .. tostring(n):sub(1, 160)} end
    MEMO = {}
    if n == 0 then return {ok = false, rejected = true, error = 'no job for a waiting mood to be done first'} end
    return {ok = true, jobs = n, kinds = names, dry_run = a.dry_run or nil}
end

-- --- shops the older place_mood_shop doesn't know -----------------------------------------

SHOPS = {WoodFurnace = 'ew', Farmers = 'ww'}      -- quickfort's keys (lua/ai-layouts.lua)

function act_place_shop(a)
    local key = SHOPS[a.kind or '']
    if not key then return {ok = false, rejected = true, error = 'mood_place_shop: kind WoodFurnace or Farmers'} end
    local furnace = a.kind == 'WoodFurnace'
    local ok, waits = pcall(function()
        for _, b in ipairs(df.global.world.buildings.other[furnace and 'FURNACE_ANY' or 'WORKSHOP_ANY']) do
            local t = furnace and df.furnace_type[b.type] or df.workshop_type[b.type]
            if t == a.kind and b:getBuildStage() < b:getMaxBuildStage() then return true end
        end
        return false
    end)
    if not ok then return {ok = false, error = 'mood_place_shop: the workshops could not be read'} end
    if waits then
        return {ok = false, rejected = true, waiting = true,
                error = ('a %s is placed already and waits to be built'):format(a.kind)}
    end
    local S = reqscript('ai-siege')
    S.MOOD_SHOP_KEYS[a.kind] = key
    return S.place_mood_shop(a.kind, a.dry_run == true)
end

-- --- the section ------------------------------------------------------------------------------

function mood_clocks()
    local out = {}
    for _, u in ipairs(reqscript('ai-mood-help').gathering_moods()) do
        local t = tonumber(u.job.mood_timeout)
        if t then out[tostring(u.id)] = t end
    end
    return out
end

function stock_report()
    local now = now_tick()
    local out
    if MEMO.stock and now - MEMO.stock.at >= 0 and now - MEMO.stock.at < STOCK_TICKS then
        out = U.deep_copy(MEMO.stock.v)
    else
        out = {}
        local ok, group = pcall(count_stock, out)
        if not ok then
            out = {error = tostring(group):sub(1, 160)}          -- unknown, never "none"
        else
            local okt, trees = pcall(trees_in_reach, group, false, TREES_ENOUGH)
            if okt then
                -- (0.118) no more than mood_fell will mark: near the gates only while the surface work is kept there
                -- (3 refusals in the night, and the trees inside the fort were not asked for while any stood outside)
                local b = near_gates()
                if b and not cutter_free() then
                    local kept = {}
                    local oka, all = pcall(trees_in_reach, group, false)
                    for _, t in ipairs(oka and all or {}) do
                        local oki, inside = pcall(dfhack.burrows.isAssignedTile, b, xyz2pos(t.x, t.y, t.z))
                        if oki and inside == true then table.insert(kept, t) end
                        if #kept >= TREES_ENOUGH then break end
                    end
                    trees = kept
                end
                local m = 0
                for _, t in ipairs(trees) do if t.marked then m = m + 1 end end
                out.trees = {near = #trees, marked = m}
            end
            local okg, g = pcall(function() return reqscript('ai-glass-draft').report() end)       -- (0.118)
            if okg then out.glassers = g end
        end
        MEMO.stock = {at = now, v = U.deep_copy(out)}
    end
    local okc, clocks = pcall(mood_clocks)
    out.clocks = okc and clocks or nil
    if okc and next(clocks) ~= nil then
        local okr, n = pcall(rush, true)
        out.rush = okr and n or nil
    end
    local oko, on = pcall(function() return M().careful() end)
    if oko then out.careful = on end
    oko, on = pcall(function() return M().imports_ours() end)
    if oko then out.imports = on end
    return out
end

function act_opts(a)
    if type(a.careful) ~= 'boolean' and type(a.imports) ~= 'boolean' then
        return {ok = false, rejected = true, error = 'mood_opts needs careful or imports, true or false'}
    end
    if a.dry_run ~= true then
        if a.careful ~= nil then M().set_careful(a.careful) end
        if a.imports ~= nil then M().set_imports(a.imports) end
        MEMO = {}
    end
    return {ok = true, careful = a.careful, imports = a.imports, dry_run = a.dry_run or nil}
end

FEATURE = {
    name = 'moods',
    actions = {mood_fell = act_fell, mood_rush = act_rush, mood_place_shop = act_place_shop, mood_opts = act_opts,
               glass_mine = function(a) return reqscript('ai-glass-draft').to_mine(a) end},
    dry_ok = {'mood_fell', 'mood_rush', 'mood_place_shop', 'mood_opts', 'glass_mine'},
    halted_ok = {},
    sections = {mood_stock = stock_report},
    pulse = {'mood_stock'},
    on_load = function() MEMO = {} end,
    on_unload = function() MEMO = {} end,
}
