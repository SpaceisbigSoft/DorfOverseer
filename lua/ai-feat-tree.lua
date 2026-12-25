--@ module = true
PART_VERSION = '0.109.5'
-- ai-feat-tree: how angry the wild is at the felling (brain/planner_tree.py).
--
-- DF keeps a counter (plotinfo.outdoor_irritation). DFHack's docs
-- (agitation-rebalance.rst) and four forts of 24 Dec 2026: +100 a tree felled on
-- the surface, less wild_irritate_decay each new year. Over wild_irritate_min
-- each new group of wildlife may come agitated, a chance that reaches 100% at
-- wild_irritate_min + wild_sens; only on savage land (savagery over 65).
-- Each cavern layer has a counter of its own (feature.irritation_level) that
-- never falls; an invasion's chance a season is counter / 10,000.
--
--   section `wild`: {counter, trees, min, sens, decay, savagery, chance (%),
--   caverns = {{layer, counter, chance}...}}. The counter is only read, never written; what
--   could not be read is left out.

SAVAGE_OVER = 65            -- DFHack: Maps::describeSurroundings, agitation-rebalance
CAVERN_FULL = 10000

SAVAGERY = SAVAGERY         -- {site, value}: the land doesn't change

local function get(fn)
    local ok, v = pcall(fn)
    if ok and type(v) == 'number' then return v end
end

-- % for the next group of wildlife, nil when a number is missing (as DFHack's get_surface_attack_chance).
function surface_chance(w)
    if w.savagery and w.savagery <= SAVAGE_OVER then return 0 end
    if not w.counter or not w.min or not w.sens then return nil end
    local over = w.counter - w.min
    if over <= 0 then return 0 end
    if w.sens <= 0 then return 100 end
    return math.min(100, math.floor(over * 100 / w.sens))
end

-- The savagery at the map's corner, from the ground level down (as DFHack's get_savagery).
local function savagery()
    local site = get(function() return df.global.plotinfo.site_id end)
    if SAVAGERY and site and SAVAGERY.site == site then return SAVAGERY.value end
    local v = get(function()
        local world = df.global.world
        for z = (world.map.z_count - 2) - world.worldgen.worldgen_parms.levels_above_ground, 0, -1 do
            local x, y = dfhack.maps.getTileBiomeRgn(0, 0, z)
            if x then return dfhack.maps.getRegionBiome(x, y).savagery end
        end
    end)
    if v and site then SAVAGERY = {site = site, value = v} end
    return v
end

local function caverns()
    local out = {}
    pcall(function()
        for _, f in ipairs(df.global.world.features.map_features) do
            if df.feature_init_subterranean_from_layerst:is_instance(f) then
                local depth = f.start_depth
                if depth >= df.layer_type.Cavern1 and depth <= df.layer_type.Cavern3 then
                    local n = f.feature.irritation_level
                    table.insert(out, {layer = df.layer_type[depth], counter = n,
                                       chance = math.min(100, math.floor(n * 100 / CAVERN_FULL))})
                end
            end
        end
    end)
    if #out > 0 then return out end
end

function report()
    local p = function() return df.global.plotinfo end
    local d = function() return df.global.plotinfo.main.custom_difficulty end
    local out = {
        counter = get(function() return p().outdoor_irritation end),
        trees = get(function() return p().trees_removed end),
        min = get(function() return d().wild_irritate_min end),
        sens = get(function() return d().wild_sens end),
        decay = get(function() return d().wild_irritate_decay end),
        savagery = savagery(),
        caverns = caverns(), v = 2,         -- (0.110: tree_far)
    }
    out.chance = surface_chance(out)
    return out
end

-- (0.110) The marks the AI made for a reason of its own, wherever they stand: a building's ground (`site`,
-- ai-builder-surface) or the nearest tree of a bare fort (`wide`, ai-feat-wood). {'x,y,z' = {k, tick}}, two years long.
OWN_KEY = 'ai-overseer/tree-own'
OWN_TICKS = 2 * 403200

function own()
    local d = reqscript('ai-util').site_get(OWN_KEY, {})
    return type(d) == 'table' and d or {}
end

function own_add(x, y, z, kind)
    local U, d = reqscript('ai-util'), own()
    local k, now = ('%d,%d,%d'):format(x, y, z), U.now_tick(0)
    if d[k] then return end
    for i, r in pairs(d) do
        if type(r) ~= 'table' or now - (tonumber(r.tick) or 0) > OWN_TICKS or now < (tonumber(r.tick) or 0) then d[i] = nil end
    end
    d[k] = {kind = kind, tick = now}
    U.site_put(OWN_KEY, d)
end

-- One of those, or a tree somebody is up in or right beside (marked to bring him down).
local function meant(mine, people, j)
    if mine[('%d,%d,%d'):format(j.x, j.y, j.z)] then return true end
    for _, u in ipairs(people) do
        local p = u.pos
        if math.max(math.abs(p.x - j.x), math.abs(p.y - j.y)) <= 5 and p.z >= j.z - 1 and p.z <= j.z + 20 then return true end
    end
    return false
end

-- (0.110) The felling marks past ai-feat-wood's FAR_TILES from every way in lifted: autochop's, which picks over
-- the whole map. A tree being cut stays, the caverns' too, and (`moods`) all of them while a dwarf is in a mood.
function far(a)
    local ok, moody = pcall(function()
        for _, u in ipairs(dfhack.units.getCitizens(true)) do if u.mood >= 0 then return true end end
        return false
    end)
    if not ok or moody then return {ok = false, rejected = true, error = 'a dwarf is in a mood: its trees may be among them'} end
    local W, F = reqscript('ai-feat-wood'), reqscript('ai-forestry')
    local sp, jobs = W.spots(), W.fell_jobs()
    if not jobs or #sp == 0 then return {ok = false, rejected = true, error = 'the marks could not be read'} end
    local n, left = 0, 0
    local mine, people = own(), dfhack.units.getCitizens(true)
    for _, j in ipairs(jobs) do
        local d = W.dist(sp, j)
        local _, where = F.tile_class(j.x, j.y, j.z)
        if d and d > W.FAR_TILES and where == 'surface' and not j.taken and not meant(mine, people, j) then
            local done = a.dry_run == true
            if not done then
                pcall(function()
                    local plant = dfhack.maps.getPlantAtTile(j.x, j.y, j.z)
                    done = plant ~= nil and dfhack.designations.unmarkPlant(plant) ~= false
                end)
            end
            if done then n = n + 1 else left = left + 1 end
        end
    end
    if n == 0 then return {ok = false, rejected = true, error = left > 0 and 'no mark could be lifted' or 'no mark that far out'} end
    return {ok = true, unmarked = n, left = left, dry_run = a.dry_run or nil}
end

FEATURE = {name = 'tree', actions = {tree_far = far}, dry_ok = {'tree_far'}, sections = {wild = report}}
