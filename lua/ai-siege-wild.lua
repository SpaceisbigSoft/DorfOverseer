-- ai-siege-wild: a wild animal near the dwarves: is it at grips with one, does it only defend
-- itself, is it wildlife at all, where can a squad stand against one that flies.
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
