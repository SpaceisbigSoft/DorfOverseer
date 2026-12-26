-- ai-glass-draft (0.117): on a map without sand the glassmakers go to the squads first, before a mood takes them.
--
-- The night of 24 Dec 2026, four forts, 62 strange moods: 3 were glassmakers' (A 252, F 252, B 254), all three wanted
-- 2 raw green glass, all three went mad and died of it, a third of the deaths no bird did. Nothing the fort does in the
-- mood's 41 days helps: no sand on the map, and the humans' caravan alone sells raw green glass, 10 pieces in 18
-- visits, none of it before those three. (Every glassmaker of C was drafted by chance, and C had no such mood.)
-- DF (as DFHack's strangemood has it): the mood is of the dwarf's highest craft, one of them by lot when equal; it
-- takes nobody whose profession is a soldier's (of the 62 one was, though two in three grown dwarves were soldiers).
-- A recruit may still be taken till he has learnt a weapon: this makes the mood rarer, it doesn't rule it out.
--
-- The brain asks for it with a draft it wants anyway (squad_fill `glass_first`, features/f_moods): the same number of
-- soldiers, other dwarves. Who was drafted for this is kept, and no trim sends him back to his craft (squad_trim).
--@module = true

local U = reqscript('ai-util')

SITE_KEY = 'ai-overseer/glass-draft'
KEEP_MAX = 20
-- DF's moodable crafts (strangemood.cpp getMoodSkill)
CRAFTS = {'MINING', 'CARPENTRY', 'ENGRAVE_STONE', 'MASONRY', 'TANNER', 'WEAVING', 'CLOTHESMAKING', 'FORGE_WEAPON', 'FORGE_ARMOR',
          'FORGE_FURNITURE', 'CUTGEM', 'ENCRUSTGEM', 'WOODCRAFT', 'STONECRAFT', 'METALCRAFT', 'GLASSMAKER', 'LEATHERWORK', 'BONECARVE',
          'BOWYER', 'MECHANICS', 'CUT_STONE', 'CARVE_STONE'}
local IS = {}
for _, k in ipairs(CRAFTS) do IS[k] = true end

-- Would a strange mood of his be a glassmaker's? A reading that fails is a no.
function risk(u)
    local ok, yes = pcall(function()
        if u.flags1.had_mood or u.mood >= 0 then return false end      -- (nobody has two)
        local glass, best = 0, 0
        for _, sk in ipairs(u.status.current_soul.skills) do
            local name = df.job_skill[sk.id]
            if name == 'GLASSMAKER' then glass = sk.rating
            elseif IS[name] and sk.rating > best then best = sk.rating end
        end
        return glass > 0 and glass >= best
    end)
    return ok and yes == true
end

-- The draft's queue with them in front, else in its own order.
function first(queue)
    local out, rest = {}, {}
    for _, c in ipairs(queue) do table.insert(risk(c.unit) and out or rest, c) end
    for _, c in ipairs(rest) do table.insert(out, c) end
    return out
end

local function read()
    local ok, d = pcall(U.site_get, SITE_KEY, {})
    return ok and type(d) == 'table' and type(d.ids) == 'table' and d.ids or {}
end

-- Those of the drafted (ids) it was done for, remembered. How many.
function note(ids)
    local list, n = {}, 0
    for _, id in ipairs(read()) do
        local u = df.unit.find(id)
        if u and risk(u) then table.insert(list, id) end               -- (dead, or another craft of his is the best now)
    end
    for _, id in ipairs(ids) do
        local u = df.unit.find(id)
        if u and risk(u) then table.insert(list, id) n = n + 1 end
    end
    while #list > KEEP_MAX do table.remove(list, 1) end
    if n > 0 then pcall(U.site_put, SITE_KEY, {ids = list}) end
    return n
end

-- {[unit id] = true}: whom no trim sends home.
function kept()
    local out = {}
    for _, id in ipairs(read()) do
        local u = df.unit.find(id)
        if u and risk(u) then out[id] = true end
    end
    return out
end
