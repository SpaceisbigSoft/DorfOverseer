-- ai-builder-ruler: the ruler's own building place (0.109, docs/ruler-catalog.md).
--
-- A lease of the ruler (brain/ruler_catalog.py) builds beside the fort's own
-- projects, never in one of their places: ONE unfinished project marked `ruler`
-- (kept in the project's own record, so it survives a save and a reload) that
-- slot_cap gives a place back for. Refused while one is open, and in danger;
-- what can't be read counts as danger. Its digging has a lower priority than
-- the fort's, so the miners take the fort's tiles first.
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its
-- own environment (PARTS), after the projects' parts.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-ruler'] = '0.109.2'   -- (0.105.26) bumped with BRIDGE_VERSION

RULER_HALL_DIG = 5        -- a floor's new hall first, then the rooms (DF's own: 4, 1 first)
RULER_DIG = 6

function is_ruler(p)
    return type(p) == 'table' and p.ruler == true
end

-- The ruler's unfinished project, or nil.
function ruler_project(open)
    for _, p in ipairs(open or {}) do
        if is_ruler(p) then return p end
    end
    return nil
end

-- One unit: is it a danger to the fort's people? (true too when it can't be read)
local function unit_danger(u, groups)
    local ok, bad = pcall(function()
        local un = dfhack.units
        if u.flags1.inactive or un.isDead(u) then return false end
        if un.isCitizen(u, true) or u.mood == df.mood_type.Berserk and reqscript('ai-berserk').was_own(u) then
            if u.mood == df.mood_type.Berserk then return true end
            return u.enemy.normal_race ~= -1 and u.enemy.normal_race ~= u.race      -- a werebeast's shape
        end
        if u.flags1.caged or u.flags1.chained then return false end
        if un.isInvader(u) then return true end
        if un.isHidden(u) or not un.isDanger(u) then return false end
        -- (one sealed in a cavern is no danger here; one that flies may come in anywhere)
        local x, y, z = un.getPosition(u)
        if not x then return true end
        local g = walk_group(x, y, z)
        return g == 0 or groups[g] == true or u.enemy.caste_flags.FLIER == true
    end)
    return not ok or bad == true
end

-- Why the ruler's place is shut for danger, or nil.
function ruler_danger()
    local oka, alert = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    if not oka then return 'the civilian alert could not be read' end
    if alert then return 'the civilian alert is up' end
    local okg, groups = pcall(citizen_groups)
    if not okg or type(groups) ~= 'table' then return 'where the dwarves are could not be read' end
    local oku, found = pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            if unit_danger(u, groups) then return true end
        end
        return false
    end)
    if not oku then return 'the creatures about could not be read' end
    return found and 'a danger is about' or nil
end

-- The refusal for a start marked `ruler`, or nil: it may take the ruler's place.
-- `waiting` in danger: the brain looks again in two days, with no back-off.
function ruler_refusal(open)
    local p = ruler_project(open)
    if p then
        return {ok = false, rejected = true, waiting = true, ruler = true,
                error = ('the ruler\'s own building place is taken (project %s, %s)'):format(tostring(p.id), tostring(p.kind))}
    end
    local ok, why = pcall(ruler_danger)
    if not ok then why = 'the danger could not be judged' end
    if why then
        return {ok = false, rejected = true, waiting = true, ruler = true,
                error = 'the ruler\'s building waits: ' .. why}
    end
    return nil
end

-- The dig cells at the ruler's priority, tile by tile as an urgent level's are
-- (prioritized): a hall dug first (d1) still goes before its rooms.
function ruler_dig(cells)
    local out = {}
    for _, c in ipairs(cells or {}) do
        local pri, w, h = tostring(c.text):match('^d(%d?)%((%d+)x(%d+)%)$')
        if not pri then pri, w, h = tostring(c.text):match('^d(%d?)$'), 1, 1 end
        if pri then
            local text = 'd' .. ((pri ~= '' and tonumber(pri) < 4) and RULER_HALL_DIG or RULER_DIG)
            for dx = 0, tonumber(w) - 1 do
                for dy = 0, tonumber(h) - 1 do table.insert(out, {x = c.x + dx, y = c.y + dy, text = text}) end
            end
        else
            table.insert(out, c)
        end
    end
    return out
end

-- The mark, put on once the project exists (start_project's paths are several: a
-- new level, a floor, a standing level's free room or extension). Shops that went
-- into a level still being dug have no project of their own: nothing to mark.
function mark_ruler(r)
    if type(r) ~= 'table' or r.ok ~= true or r.dry_run or not math.tointeger(r.project_id) or r.project_id == r.joined then
        return false
    end
    local ok, done = pcall(function()
        local data = load_projects()
        for _, q in ipairs(data.list) do
            if q.id == r.project_id then
                q.ruler = true
                return save_projects(data) and true or false
            end
        end
        return false
    end)
    r.ruler = ok and done == true
    return r.ruler
end
