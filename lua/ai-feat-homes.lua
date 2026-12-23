--@module = true
PART_VERSION = '0.105.152'
-- ai-feat-homes (0.106): what the homes feature (brain/planner_comfort.py)
-- needs from the game.
--   action stress_release {unit_id}   a soldier near breaking out of the squad
--       before the tantrum, whatever they long for (squad_release refuses one
--       who longs to fight, which kept fort B's Obok a soldier for two years
--       of rising stress). Checked here again: miserable, or very unhappy with
--       DANGER_LONGTERM long-term stress and up; a sane adult citizen; never a
--       squad's leader; never while the squad is out on orders; never under
--       MIN_SOLDIERS left. What can't be read refuses it.

DANGER_LONGTERM = 10000
MIN_SOLDIERS = 3

local function no(why) return {ok = false, rejected = true, error = why} end

-- near breaking, and in what words; nil when not, false when unreadable
function in_danger(u)
    local ok, cat = pcall(dfhack.units.getStressCategory, u)
    if not ok or type(cat) ~= 'number' then return false end
    if cat == 0 then return 'miserable' end
    if cat ~= 1 then return nil end
    local okl, lt = pcall(function() return u.status.current_soul.personality.longterm_stress end)
    if not okl or type(lt) ~= 'number' then return false end
    return lt >= DANGER_LONGTERM and ('very unhappy, long-term stress %d'):format(lt) or nil
end

function soldiers()
    local n = 0
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if u.military.squad_id ~= -1 then n = n + 1 end
    end
    return n
end

function stress_release(a)
    local id = math.tointeger(a.unit_id)
    if not id then return no('stress_release needs unit_id') end
    if not (dfhack.military and type(dfhack.military.removeFromSquad) == 'function') then
        return no('this DFHack cannot take a dwarf out of a squad')
    end
    local u = df.unit.find(id)
    if not u or not dfhack.units.isCitizen(u) then return no('no such citizen') end
    if u.military.squad_id == -1 then return no('not in a squad') end
    if u.military.squad_position == 0 then return no('a squad leader stays') end
    local why = in_danger(u)
    if why == false then return no('their stress could not be read') end
    if not why then return no('not near breaking') end
    local sq = df.squad.find(u.military.squad_id)
    if not sq then return no('their squad could not be read') end
    if #sq.orders > 0 then return no('the squad is out on orders') end
    if soldiers() - 1 < MIN_SOLDIERS then return no(('fewer than %d soldiers would be left'):format(MIN_SOLDIERS)) end
    local name = dfhack.df2utf(dfhack.units.getReadableName(u))
    local out = {ok = true, unit_id = id, name = name, squad_id = sq.id, why = why}
    if a.dry_run then out.dry_run = true return out end
    if not dfhack.military.removeFromSquad(id) then return {ok = false, error = 'the game kept ' .. name .. ' in the squad'} end
    return out
end

FEATURE = {
    name = 'homes',
    actions = {stress_release = stress_release},
    dry_ok = {'stress_release'},
}
