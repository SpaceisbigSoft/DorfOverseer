-- ai-siege-wild: a wild animal near the dwarves: is it at grips with one, does it only defend
-- itself, is it wildlife at all, where can a squad stand against one that flies. And (0.118, for room) engines_use, engine_set.
--
-- (0.110) A part of ai-siege (split off when it neared its size limit), not a script of its own:
-- ai-siege.lua loads it into its own environment; field_watch there asks these.

if not PART_LOCALS then qerror('ai-siege-wild is a part of ai-siege; run ai-siege') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-siege-wild'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local is = PART_LOCALS.is

-- (0.105.47, I7d 2e) A wild animal at grips with a citizen: C's giant
-- coyote and E's giant chipmunks killed four fisherdwarves and planters with
-- no alarm and no squad. They are neither large predators nor "agitated", so
-- hostile_wild (and so the field watch and the hunt) never saw them. DF keeps
-- the unit a creature last went for in unit.opponent.unit_id: a wild animal
-- (not the fort's, not tame) whose last target is a citizen is listed as a
-- hostile wild one (`attacking`). Not when that citizen is out hunting it (a
-- deer turning on the hunter is the hunter's affair). `cits`: {[id] = unit}.
function wild_attacking(u, cits)
    if type(cits) ~= 'table' then return false end
    if not is(dfhack.units.isAnimal, u) or is(dfhack.units.isFortControlled, u) then return false end
    local okt, tid = pcall(function() return u.opponent.unit_id end)
    if not okt or type(tid) ~= 'number' or tid < 0 then return false end
    local c = cits[tid]
    if not c then return false end
    local okh, hunting = pcall(function()
        local j = c.job.current_job
        return j ~= nil and j.job_type == df.job_type.Hunt
    end)
    if okh and hunting then return false end
    return true
end

-- (0.106.2) Neither a large predator nor agitated, both read and both "no": a
-- grazer that at most defended itself. unit.opponent is the LAST one it went
-- for and stays set long after (B, 23 Dec: a Giant Hoary Marmot "attacking"
-- 39 tiles from the nearest dwarf), so the brain asks one of these to be near.
-- nil when either could not be read: the brain then takes it for an attacker.
function grazer(u)
    local ok, v = pcall(function()
        return u.flags4.agitated_wilderness_creature == false
            and df.creature_raw.find(u.race).caste[u.caste].flags.LARGE_PREDATOR == false
    end)
    return ok and v == true or nil
end

-- (0.105.48, K1) a wild animal DF calls a danger (agitated) that is no
-- invader, great danger, night creature or undead: wildlife, not an enemy
function wild_animal(u)
    if not is(dfhack.units.isAnimal, u) or is(dfhack.units.isFortControlled, u) then return false end
    if is(dfhack.units.isInvader, u) or is(dfhack.units.isGreatDanger, u) then return false end
    if is(dfhack.units.isNightCreature, u) or is(dfhack.units.isUndead, u) then return false end
    return true
end

-- (0.109.1) Where a squad can stand against a flier: by the citizen it went for (within 10 tiles),
-- else on the ground under it (15 levels down), on a tile the citizens can walk to. nil: none.
function flier_spot(u, pos, cits, groups)
    local function stands(p)
        local ok, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z))
        return ok and g and g ~= 0 and groups[g] == true
    end
    local okc, c = pcall(function() return cits[u.opponent.unit_id] end)
    if okc and c and math.max(math.abs(c.pos.x - pos.x), math.abs(c.pos.y - pos.y)) <= 10 then
        local p = {x = c.pos.x, y = c.pos.y, z = c.pos.z}
        if stands(p) then return p end
    end
    for z = pos.z, math.max(0, pos.z - 15), -1 do
        local p = {x = pos.x, y = pos.y, z = z}
        if stands(p) then return p end
    end
end

-- (0.114) A bolt thrower is built "not in use": nobody ever loads it. Ours are set to be kept loaded, or with `fire` to fire
-- at enemies; one already set some other way is the player's and stays his. on = false: ours back to not in use.
USE_KEY = 'ai-overseer/siege-use'
ENGINE_USE_GAME = {}
function ENGINE_USE_GAME.load() return PART_LOCALS.U.site_get(USE_KEY, {}) end
function ENGINE_USE_GAME.save(set) return PART_LOCALS.U.site_put(USE_KEY, set) end
function ENGINE_USE_GAME.ids() return PART_LOCALS.engine_ids() end
function ENGINE_USE_GAME.engine(id)
    local b = df.building.find(id)
    if b and b:getType() == df.building_type.SiegeEngine
            and (b.type == df.siegeengine_type.BoltThrower or b.type == df.siegeengine_type.Ballista)
            and b:getBuildStage() >= b:getMaxBuildStage() then
        local now = df.siegeengine_action[b.action]
        assert(type(now) == 'string', 'engine action unread')
        return b, now
    end
end
function ENGINE_USE_GAME.write(b, want)
    local action = df.siegeengine_action[want]
    assert(type(action) == 'number', 'engine action unavailable')
    b.action = action
end

local use_set, dirty

function engines_use_unload()
    use_set, dirty = nil, false
end

local function copy_use(set)
    local out = {}
    for k, v in pairs(set) do out[k] = v end
    return out
end

local function save_use()
    if not dirty then return true end
    local ok, saved = pcall(ENGINE_USE_GAME.save, copy_use(use_set))
    if not ok or saved == false then return false end
    dirty = false
    return true
end

local function change_use(b, k, want)
    local old = use_set[k]
    if want == 'FireAtWill' then
        -- A save made while firing must say who set the engine.
        use_set[k], dirty = want, true
        if not save_use() then
            use_set[k], dirty = old, true
            return false
        end
    end
    if not pcall(ENGINE_USE_GAME.write, b, want) then
        if want == 'FireAtWill' then use_set[k], dirty = old, true end
        return false
    end
    -- Apply the brake even if the record needs another try.
    if want ~= 'FireAtWill' then use_set[k], dirty = want, true end
    return true
end

-- The watch stops taking up engines when loading is off. Its firing engines still need the brake.
function engines_set(on, fire, watched)
    if not use_set then
        local ok, set = pcall(ENGINE_USE_GAME.load)
        if not ok or type(set) ~= 'table' then return 0, false end
        use_set = copy_use(set)
    end
    if not on and next(use_set) == nil then return 0, save_use(), {} end
    local ok, ids = pcall(ENGINE_USE_GAME.ids)
    if not ok or type(ids) ~= 'table' then return 0, false end
    local want = 'NotInUse'
    if on then want = fire and 'FireAtWill' or 'KeepLoaded'
    elseif watched then want = 'KeepLoaded' end
    local n, complete, shooting = 0, true, {}
    for id in pairs(ids) do
        local read, b, now = pcall(ENGINE_USE_GAME.engine, id)
        local k = tostring(id)
        if not read then
            complete = false
        elseif b then
            local target = watched and now == 'NotInUse' and want == 'FireAtWill' and 'KeepLoaded' or want
            local mine = use_set[k] or 'NotInUse'
            if now ~= mine then
                if mine ~= 'player' then use_set[k], dirty = 'player', true end
            elseif (on or not watched or mine == 'FireAtWill') and now ~= target then
                if change_use(b, k, target) then
                    n, now = n + 1, target
                else
                    complete = false
                end
            end
            if watched and now == 'FireAtWill' and use_set[k] == now then shooting[id] = b end
        end
    end
    if not on and not watched and complete then
        for k, v in pairs(use_set) do
            if v ~= 'player' then use_set[k], dirty = nil, true end
        end
    end
    local saved = save_use()
    return n, complete and saved, shooting
end
-- how many were set another way
function engines_use(on, fire) return (engines_set(on, fire)) end

-- (0.110) A new engine named, kept as the AI's and turned (its resting way too) to shoot along {dx, dy}
ENGINE_WAY = {Up = {0, -1}, Down = {0, 1}, Left = {-1, 0}, Right = {1, 0}}
function engine_set(b, way, name)
    pcall(function() b.name = name end)
    PART_LOCALS.note_engine(b.id)
    local o = way and (way[1] > 0 and 'East' or way[1] < 0 and 'West' or way[2] > 0 and 'South' or 'North')
    local v = o and df.siegeengine_orientation[o]
    local okf = type(v) == 'number' and pcall(function() b.facing = v end)
    if okf then pcall(function() b.resting_orientation = v end) end
    return okf or nil
end
