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
function engines_use(on, fire)
    local set = PART_LOCALS.U.site_get(USE_KEY, {}) or {}
    if not on and next(set) == nil then return 0 end
    local want, n = on and (fire and 'FireAtWill' or 'KeepLoaded') or 'NotInUse', 0
    for id in pairs(PART_LOCALS.engine_ids()) do
        local b, k = df.building.find(id), tostring(id)
        if b and b:getType() == df.building_type.SiegeEngine and (b.type == df.siegeengine_type.BoltThrower or b.type == df.siegeengine_type.Ballista)      -- (0.118: a ballista too)
                and b:getBuildStage() >= b:getMaxBuildStage() then
            local now = df.siegeengine_action[b.action]
            if set[k] ~= want and now == (set[k] or 'NotInUse') then
                b.action, set[k], n = df.siegeengine_action[want], want, n + 1
            end
        end
    end
    if not on then set = {} end
    if n > 0 or not on then PART_LOCALS.U.site_put(USE_KEY, set) end
    return n
end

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
