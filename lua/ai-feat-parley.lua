--@module = true
PART_VERSION = '0.109.5'   -- bumped with BRIDGE_VERSION
-- ai-feat-parley (0.109.4): an army that came to talk. An invasion with DF's own flag want_parley sends a
-- petition and waits at the map's edge (24 Dec 2026: 49 invaders, 14 days, nobody within 135 tiles of a gate).
-- Reads only: nothing here answers the petition, frees an envoy or touches an artifact.
--
--   parley = {ok, armies = {{id, civ, name, ids = {its units alive on the map}, n,
--             demand = {id, name},      the artifact, only where DF has written it down (unit.status.parleys)
--             size,                     how many set out (they walk in over a while: 16 of 49 at the announcement)
--             waits,                    those of n DF itself marks as waiting for the parley (invader_waits_for_parley)
--             refused,                  true: the demand was refused (the record's refused_demand_start_year)
--             petition, asked, until_}}} ticks (year * 403200 + the year's tick) of the petition
--
-- Every field but id, ids and n may be missing (not read). An army with nobody left on the map is not listed: DF
-- keeps its record. ok is false when the list or the units could not be read: the brain then knows of no parley.

IDS_MAX = 300
YEAR = 403200

local function try(fn, ...)
    local ok, v = pcall(fn, ...)
    if ok then return v end
end

local function words(name)
    local s = try(function() return dfhack.df2utf(dfhack.translation.translateName(name, true)) end)
    return type(s) == 'string' and s ~= '' and s or nil
end

local function tick_of(year, tick)
    if type(year) ~= 'number' or year < 0 or type(tick) ~= 'number' or tick < 0 then return nil end
    return year * YEAR + tick
end

local function has(vec, v)
    for _, x in ipairs(vec) do if x == v then return true end end
    return false
end

-- the parley petitions waiting: {id, asked, until_, ents = {entities of whoever asks}}
local function petitions()
    local out = {}
    try(function()
        for _, id in ipairs(df.global.plotinfo.petitions) do
            try(function()
                local a = df.agreement.find(id)
                local d = a and #a.details > 0 and a.details[0]
                if not d or df.agreement_details_type[d.type] ~= 'Parley' then return end
                local p, e = d.data.Parley, {id = id, ents = {}}
                e.asked = try(function() return tick_of(d.year, d.year_tick) end)
                e.until_ = try(function() return tick_of(p.end_year, p.end_season_tick) end)
                try(function()
                    for _, pt in ipairs(a.parties) do
                        if pt.id == p.asker then e.ents = pt.entity_ids end
                    end
                end)
                table.insert(out, e)
            end)
        end
    end)
    return out
end

function report()
    local out, by = {ok = true, armies = {}}, {}
    local okl = pcall(function()
        for _, v in ipairs(df.global.plotinfo.invasions.list) do
            if try(function() return v.flags.want_parley end) == true then
                local r = {id = v.id, ids = {}, n = 0, civ = try(function() return v.civ_id end),
                           size = try(function() return v.size end),
                           refused = try(function() return v.refused_demand_start_year > 0 end) or nil}
                by[v.id] = r
                table.insert(out.armies, r)
            end
        end
    end)
    if not okl then return {ok = false, armies = {}} end
    if #out.armies == 0 then return out end
    local oku = pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            local r = by[u.invasion_id]
            if r and not dfhack.units.isDead(u) and dfhack.units.isActive(u) then
                r.n = r.n + 1
                local w = try(function() return u.flags4.invader_waits_for_parley end)
                if w ~= nil then r.waits = (r.waits or 0) + (w and 1 or 0) end
                if #r.ids < IDS_MAX then table.insert(r.ids, u.id) end
                if not r.demand then
                    r.demand = try(function()
                        for _, p in ipairs(u.status.parleys) do
                            if p.invasion == r.id and p.artifact >= 0 then
                                local a = df.artifact_record.find(p.artifact)
                                return {id = p.artifact, name = a and words(a.name) or nil}
                            end
                        end
                    end)
                end
            end
        end
    end)
    if not oku then return {ok = false, armies = {}} end
    local here = {}
    for _, r in ipairs(out.armies) do if r.n > 0 then table.insert(here, r) end end
    out.armies = here
    if #here == 0 then return out end
    local pets = petitions()
    for _, r in ipairs(here) do
        r.name = try(function() return words(df.historical_entity.find(r.civ).name) end)
        for _, p in ipairs(pets) do
            -- its own entity among those who ask; else the only petition of the only army
            if not p.taken and (try(has, p.ents, r.civ) == true or (#pets == 1 and #here == 1)) then
                p.taken = true       -- (two armies of one people: a petition each)
                r.petition, r.asked, r.until_ = p.id, p.asked, p.until_
                break
            end
        end
    end
    return out
end

FEATURE = {
    name = 'parley',
    sections = {parley = report},
    pulse = {'parley'},
}
