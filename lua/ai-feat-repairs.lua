--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-repairs (0.113, brain/features/f_repairs.py): DFHack's own repairs: which run in this fort, and two of them at once.
--
-- DFHack's control panel starts thirteen small repairs by itself in every fort (scripts/internal/control-panel/registry.lua,
-- 53.17-r1), through repeat-util, by the name 'control-panel/<command>', unless somebody switched them off; what a fort has is
-- kept in its save. Nothing of ours ever read which run. This only reads that; it starts and stops none of them.
--
--   section repairs {known, on = {names}, off = {names}, custom = n, water = {left, clogged}, lost = {{id, name}}, home}
--       known = false: the control panel could not be read. off: on by default and not running here
--       water: buckets nobody carries with water left in them, and how many of these hang in a well (what fix/dry-buckets empties)
--       lost: our squads whose army has lost its controller (what fix/stuck-squad mends); home: 'returning' (one is on its way
--       home and can bring them), 'out' (one is out and not yet on its way home), or nothing
--   action dfhack_repair {fix = 'dry-buckets' | 'stuck-squad', dry_run}: that script now, only when there is something for it

local U = reqscript('ai-util')
local PANEL = 'control-panel/'

GAME = GAME or {}
GAME.registry = function() return reqscript('internal/control-panel/registry').COMMANDS_BY_IDX end
GAME.running = function() return require('repeat-util').listScheduled() end
GAME.has = function(name) return dfhack.findScript(name) ~= nil end
GAME.squads = function() return reqscript('fix/stuck-squad').scan_fort_armies() end
GAME.squad_name = function(id) return dfhack.df2utf(dfhack.military.getSquadName(id)) end
GAME.run = function(name) return dfhack.run_command_silent(name) end

-- the script's own test (fix/dry-buckets.lua), read only
function water_left()
    local water, left, clogged = dfhack.matinfo.find('WATER').type, 0, 0
    for _, item in ipairs(df.global.world.items.other.BUCKET) do
        if not item.flags.in_job then
            local well = dfhack.items.getHolderBuilding(item)
            local drawing = well and well:getType() == df.building_type.Well and well.well_tag.whole ~= 0
            for _, c in ipairs(drawing and {} or dfhack.items.getContainedItems(item)) do
                if not c.flags.in_job and c:getMaterial() == water and c:getType() == df.item_type.LIQUID_MISC then
                    left = left + 1
                    if item.flags.in_building or c.flags.in_building then clogged = clogged + 1 end
                    break
                end
            end
        end
    end
    return {left = left, clogged = clogged}
end

function lost_squads()
    local stuck, out, back = GAME.squads()
    local rows = {}
    for _, r in ipairs(stuck or {}) do
        local ok, name = pcall(GAME.squad_name, r.squad.id)
        table.insert(rows, {id = r.squad.id, name = ok and name or nil})
    end
    return rows, back and 'returning' or out and 'out' or nil
end

function section()
    local out = {known = false, on = {}, off = {}, custom = 0}
    pcall(function()
        local set, ours = {}, {}
        for _, name in ipairs(GAME.running()) do set[name] = true end
        for _, c in ipairs(GAME.registry()) do
            if c.mode == 'repeat' then
                ours[PANEL .. c.command] = true
                if set[PANEL .. c.command] then table.insert(out.on, c.command)
                elseif c.default then table.insert(out.off, c.command) end
            end
        end
        for name in pairs(set) do if not ours[name] then out.custom = out.custom + 1 end end
        out.known = true
    end)
    if not out.known then out.on, out.off = {}, {} end
    if GAME.has('fix/dry-buckets') then
        local ok, w = pcall(water_left)
        out.water = ok and w or nil
    end
    if GAME.has('fix/stuck-squad') then
        local ok, rows, home = pcall(lost_squads)
        if ok then out.lost, out.home = rows, home end
    end
    return out
end

function repair(a)
    local function no(why) return {ok = false, rejected = true, error = why} end
    if a.fix ~= 'dry-buckets' and a.fix ~= 'stuck-squad' then return no("dfhack_repair: fix is 'dry-buckets' or 'stuck-squad'") end
    local name = 'fix/' .. a.fix
    if not GAME.has(name) then return no('this DFHack has no ' .. name) end
    local before
    if a.fix == 'dry-buckets' then
        before = water_left().left
        if before == 0 then return no('no bucket has water left in it') end
    else
        local rows, home = lost_squads()
        before = #rows
        if before == 0 then return no('no squad of ours is lost') end
        -- (the script itself throws then: it needs an army on its way home to put them in)
        if home ~= 'returning' then return no('no squad or messenger is on its way home to bring them') end
    end
    if a.dry_run then return {ok = true, dry_run = true, fix = a.fix, n = before} end
    local out, rv = GAME.run(name)
    if rv ~= CR_OK then return {ok = false, error = name .. ' failed: ' .. tostring(out):sub(1, 160)} end
    local left = a.fix == 'dry-buckets' and water_left().left or #(lost_squads())
    return {ok = left < before, fix = a.fix, n = before - left, left = left, error = left >= before and 'it changed nothing' or nil}
end

FEATURE = {
    name = 'repairs',
    actions = {dfhack_repair = repair},
    dry_ok = {'dfhack_repair'},
    sections = {repairs = section},
}
