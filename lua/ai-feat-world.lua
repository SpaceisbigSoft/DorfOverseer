--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-world (0.111): who could follow the fort's last masters, and whether anybody is left at home. Read only.
--   section heirs    {year, trades = {smith = {n, top = {{id, name, level, soldier, left}}}, ...}}: of each trade the three
--                    best (level: DF's skill rating, 15 legendary; left: years to a natural death, only when under
--                    OLD_YEARS), n: how many are at LEARNED or better. Read once a game day.
--   section homeland {civ, sites, people, read}: the fort's own civilisation: its other sites and the souls DF counts there.
--                    Read once in 28 days.
-- The rules are in brain/planner_heirs.py and brain/planner_homeland.py.

local U = reqscript('ai-util')
DAY = 1200
OLD_YEARS = 10
LEARNED = 3
TRADES = {
    smith = {'FORGE_WEAPON', 'FORGE_ARMOR', 'FORGE_FURNITURE', 'METALCRAFT'},
    mason = {'CARVE_STONE', 'CUT_STONE', 'MASONRY'},
    cook = {'COOK', 'BREWING'},
    weaver = {'WEAVING', 'CLOTHESMAKING'},
    doctor = {'DIAGNOSE', 'SURGERY', 'SET_BONE', 'SUTURE'},
    broker = {'APPRAISAL', 'NEGOTIATION'},
    manager = {'ORGANIZATION'},
}
KEPT = KEPT or {}

local function cached(name, days, fn)
    local now = U.abs_tick()
    local site = df.global.plotinfo.site_id
    local k = KEPT[name]
    if k and k.site == site and now >= k.at and now - k.at < days * DAY then return k.v end
    local v = fn()
    KEPT[name] = {at = now, site = site, v = v}
    return v
end

-- years until a citizen dies of old age (DF writes the year on his figure); nil: not soon, or not told
local function years_left(u, year)
    local ok, y = pcall(function() return df.historical_figure.find(u.hist_figure_id).old_year end)
    if ok and type(y) == 'number' and y >= year and y - year < OLD_YEARS then return y - year end
    return nil
end

function read_heirs()
    local year = df.global.cur_year
    local out = {year = year, trades = {}}
    local people = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if not dfhack.units.isChild(u) and not dfhack.units.isBaby(u) then table.insert(people, u) end
    end
    for trade, skills in pairs(TRADES) do
        local rows, n = {}, 0
        for _, u in ipairs(people) do
            local best = 0
            for _, s in ipairs(skills) do
                local id = df.job_skill[s]
                if id then best = math.max(best, tonumber(dfhack.units.getNominalSkill(u, id, true)) or 0) end
            end
            if best > 0 then table.insert(rows, {u = u, level = best}) end
            if best >= LEARNED then n = n + 1 end
        end
        table.sort(rows, function(a, b) if a.level ~= b.level then return a.level > b.level end return a.u.id < b.u.id end)
        local top = {}
        for i = 1, math.min(3, #rows) do
            local u = rows[i].u
            table.insert(top, {id = u.id, name = U.name_of_raw(u, dfhack.df2utf), level = rows[i].level,
                               soldier = u.military.squad_id >= 0 or nil, left = years_left(u, year)})
        end
        out.trades[trade] = {n = n, top = top}
    end
    return out
end

function read_homeland()
    local civ, site = df.global.plotinfo.civ_id, df.global.plotinfo.site_id
    local out = {civ = civ, sites = 0, people = 0, read = true}
    if type(civ) ~= 'number' or civ < 0 then return {civ = -1, read = false} end
    for _, s in ipairs(df.global.world.world_data.sites) do
        if s.civ_id == civ and s.id ~= site then
            out.sites = out.sites + 1
            local n = tonumber(s.resident_count) or 0
            if n <= 0 then
                n = #s.populace.nemesis
                for _, p in ipairs(s.populace.inhabitants) do n = n + math.max(0, tonumber(p.count) or 0) end
            end
            out.people = out.people + n
        end
    end
    return out
end

FEATURE = {
    name = 'world',
    sections = {heirs = function() return cached('heirs', 1, read_heirs) end,
                homeland = function() return cached('homeland', 28, read_homeland) end},
    on_load = function() KEPT = {} end,
    on_unload = function() KEPT = {} end,
}
