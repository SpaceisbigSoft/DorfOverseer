--@module = true
PART_VERSION = '0.105.152'   -- bumped with BRIDGE_VERSION
-- ai-feat-saga: what the fort's story needs from the game and no announcement
-- tells (brain/saga.py, docs/saga-format.md): who is married to whom, and who is
-- legendary at something. Reads only; no action, no watcher.
--
--   saga_people = {ok, ids = {citizens' unit ids}, couples = {{a, b, a_name, b_name}},
--                  legends = {{id, name, skill, craft}}, left_out = n}
--
-- ok is true only when every citizen could be read: the brain takes nothing
-- from half a list (a couple missing now would be a wedding next time).

LEGENDARY = 15           -- df.skill_rating Legendary
LEGENDS_MAX = 80         -- dwarves named in the report

local U = reqscript('ai-util')

local function name_of(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end

-- The skill a dwarf is best known for: the highest, a craft before a fighter's or a talker's.
local function legend_of(u)
    local soul = u.status.current_soul
    if not soul then return nil end
    local best, craft, top = nil, false, 0
    for _, s in ipairs(soul.skills) do
        if s.rating >= LEGENDARY then
            local okt, t = pcall(function() return df.job_skill.attrs[s.id].type end)
            local c = okt and (t == 'Normal' or (df.job_skill_class and t == df.job_skill_class.Normal)) or false
            if not best or (c and not craft) or (c == craft and s.rating > top) then
                best, craft, top = s.id, c, s.rating
            end
        end
    end
    if not best then return nil end
    local okn, noun = pcall(function() return df.job_skill.attrs[best].caption_noun end)
    return tostring(okn and noun and noun ~= '' and noun or df.job_skill[best]):lower(), craft
end

function report()
    local out = {ok = true, ids = {}, couples = {}, legends = {}, left_out = 0}
    local by, units = {}, U.report_citizens()
    for _, u in ipairs(units) do by[u.id] = u; table.insert(out.ids, u.id) end
    for _, u in ipairs(units) do
        local ok = pcall(function()
            local sp = assert(tonumber(u.relationship_ids.Spouse), 'no spouse id')   -- -1: unmarried
            if sp > u.id and by[sp] then
                table.insert(out.couples, {a = u.id, b = sp, a_name = name_of(u), b_name = name_of(by[sp])})
            end
            local skill, craft = legend_of(u)
            if skill then
                if #out.legends < LEGENDS_MAX then
                    table.insert(out.legends, {id = u.id, name = name_of(u), skill = skill, craft = craft or nil})
                else
                    out.left_out = out.left_out + 1
                end
            end
        end)
        if not ok then out.ok = false end
    end
    return out
end

FEATURE = {
    name = 'saga',
    sections = {saga_people = report},
}
