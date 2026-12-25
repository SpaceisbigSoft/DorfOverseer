--@module = true
-- ai-unit-kinds (0.110, 2.7): who is on the map, by kind, for the report's perf section (one row
-- a game day in perf.jsonl): what a slow fort is slow of. counts(): each unit of the active list in
-- one kind: citizens (residents too), visitors, animals (the fort's), foes (invaders, great dangers),
-- wild, others (merchants, diplomats), dead; `all`: every unit DF keeps, off the map too. A kind DF
-- can't be asked for is counted under others. Counted once a game day (KEEP_TICKS), not at every pulse.
-- Not a command of its own.

local function kind(u)
    local U = dfhack.units
    local function is(name, ...) return U[name] ~= nil and U[name](u, ...) == true end
    if is('isDead') then return 'dead' end
    if not is('isActive') then return nil end
    if is('isCitizen', true) or is('isResident', true) then return 'citizens' end
    if is('isInvader') or is('isGreatDanger') then return 'foes' end
    if is('isVisitor') then return 'visitors' end
    if is('isAnimal') then return is('isTame') and 'animals' or 'wild' end
    return 'others'
end

KEEP_TICKS = 1200
KEPT = nil          -- {t, site, out}

function counts()
    local okt, t, site = pcall(function() local U = reqscript('ai-util'); return U.abs_tick(), U.fort_id() end)
    if okt and KEPT and KEPT.site == site and t >= KEPT.t and t - KEPT.t < KEEP_TICKS then return KEPT.out end
    local out = count()
    KEPT = okt and {t = t, site = site, out = out} or nil
    return out
end

function count()
    local out = {citizens = 0, visitors = 0, animals = 0, foes = 0, wild = 0, others = 0, dead = 0}
    local okl, list = pcall(function() return reqscript('ai-util').units_active() end)
    for _, u in ipairs(okl and list or df.global.world.units.active) do
        local ok, k = pcall(kind, u)
        if not ok then k = 'others' end
        if k then out[k] = out[k] + 1 end
    end
    local oka, n = pcall(function() return #df.global.world.units.all end)
    out.all = oka and n or nil
    return out
end
