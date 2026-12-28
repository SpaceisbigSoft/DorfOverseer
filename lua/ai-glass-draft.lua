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
        local glass, best = -1, 0                                     -- (0.118s) a beginner's 0 counts, as in getMoodSkill
        for _, sk in ipairs(u.status.current_soul.skills) do
            local name = df.job_skill[sk.id]
            if name == 'GLASSMAKER' then glass = sk.rating
            elseif IS[name] and sk.rating > best then best = sk.rating end
        end
        return glass >= best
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

-- --- (0.118) the pick ---------------------------------------------------------------------------
--
-- Where the fort drafts nobody (A 252, B 254, F 252) the glassmaker stayed one until his mood. The mood is of the highest
-- craft, so a glassmaker who digs is a miner's mood one day, and that asks for stone. He gets the miners' labour beside
-- his own, one at a time, while a pick lies free and there is something to dig (the brain asks: features/f_moods).
-- How long he needs is not known (no log has a glassmaker's level): report() is the measure.
local function mines(u) return u.status.labors[df.unit_labor.MINE] == true end

-- (0.119) may he be made a miner: no soldier, no noble, none kept to other work. One test for the count and the deed: 44 of 48 asks of
-- the night of 28 Dec were for a glassmaker who was a soldier or a bench's hand
local function may_dig(u, rec, bench)
    return not mines(u) and u.mood < 0 and u.military.squad_id < 0 and not rec[u.id] and not bench[u.id]
        and #(dfhack.units.getNoblePositions(u) or {}) == 0      -- (nil for one without an office)
end

-- {n, digging, free (0.119: who may be made a miner now), list = {{id, glass, mining}}}: whose mood would be a glassmaker's (six at most in the list)
function report()
    local out = {n = 0, digging = 0, list = {}}
    local okl, rec, bench = pcall(function() local L = reqscript('ai-labor') return L.rec_member_ids(), L.bench_ids() end)
    if okl then out.free = 0 end
    for _, u in ipairs(U.citizens(true)) do
        if dfhack.units.isAdult(u) and risk(u) then
            local r = {id = u.id, glass = 0, mining = 0}
            for _, sk in ipairs(u.status.current_soul.skills) do
                local name = df.job_skill[sk.id]
                if name == 'GLASSMAKER' then r.glass = sk.rating elseif name == 'MINING' then r.mining = sk.rating end
            end
            out.n = out.n + 1
            if mines(u) then out.digging = out.digging + 1 end
            if okl then
                local okf, yes = pcall(may_dig, u, rec, bench)
                if okf and yes then out.free = out.free + 1 end
            end
            if #out.list < 6 then table.insert(out.list, r) end
        end
    end
    return out
end

-- glass_mine{dry_run}: one of them, no soldier, no noble, none kept to other work, made a miner too
function to_mine(a)
    local L = reqscript('ai-labor')
    local rec, bench = L.rec_member_ids(), L.bench_ids()
    for _, u in ipairs(U.citizens(true)) do
        if dfhack.units.isAdult(u) and risk(u) and may_dig(u, rec, bench) then
            if a.dry_run ~= true and not L.give_labor(u, 'MINE') then
                return {ok = false, error = 'the game did not give the glassmaker the mining labour'}
            end
            return {ok = true, unit_id = u.id, name = U.name_of_raw(u, dfhack.df2utf), dry_run = a.dry_run or nil}
        end
    end
    return {ok = false, rejected = true, error = 'no glassmaker free to be a miner'}
end
