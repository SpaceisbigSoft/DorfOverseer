--@ module = true
PART_VERSION = '0.109.2'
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
--   caverns = {{layer, counter, chance}...}}. Only read, never written; what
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
        caverns = caverns(),
    }
    out.chance = surface_chance(out)
    return out
end

FEATURE = {name = 'tree', actions = {}, dry_ok = {}, sections = {wild = report}}
