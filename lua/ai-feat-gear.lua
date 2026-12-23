--@module = true
PART_VERSION = '0.105.152'
-- ai-feat-gear (106 gear): the bridge's side of brain/features/f_gear.py.
--   gear_tools {jobs}                      soldiers off the miners', woodcutters' and hunters' work
--   gear_barracks_move {squad_id, from, to} one squad from a crowded barracks to another
-- (interface: build/INTERFACE.md; the counts live in ai-military-gear.lua and ai-military-draft.lua)

local JOB_LABOR = {mining = 'MINE', woodcutting = 'CUTWOOD', hunting = 'HUNT'}

local function reject(why) return {ok = false, rejected = true, error = why} end

local function whole(v)
    v = tonumber(v)
    return v and math.floor(v) == v and v or nil
end

-- Every soldier (never the training squad's: they wear no uniform) who still
-- has a labour done in a uniform of its own loses it. Hunters always; the
-- other jobs as asked.
function tools_off(a)
    local M = reqscript('ai-military')
    local fort = reqscript('ai-util').fort_entity()
    if not fort then return reject('no fort') end
    local tokens = {'HUNT'}
    for _, j in ipairs(type(a.jobs) == 'table' and a.jobs or {}) do
        if not JOB_LABOR[j] then return reject('gear_tools: no such job ' .. tostring(j)) end
        if j ~= 'hunting' then table.insert(tokens, JOB_LABOR[j]) end
    end
    local okt, TS = pcall(reqscript, 'ai-training-squad')
    local okm, marks = false, nil
    if okt then okm, marks = pcall(TS.marks) end
    marks = okm and type(marks) == 'table' and marks or {}
    local n, left = 0, 0
    for _, sid in ipairs(fort.squads) do
        local sq = not marks[tostring(sid)] and df.squad.find(sid) or nil
        for _, pos in ipairs(sq and sq.positions or {}) do
            local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
            local u = hf and df.unit.find(hf.unit_id)
            local has = {}
            for _, tok in ipairs(u and tokens or {}) do
                local ok, yes = pcall(function() return u.status.labors[df.unit_labor[tok]] end)
                if ok and yes == true then table.insert(has, tok) end
            end
            if #has > 0 then
                if a.dry_run or #M.drop_tools(u, has) == #has then n = n + 1 else left = left + 1 end
            end
        end
    end
    if n == 0 then
        return reject(left > 0 and ('%d soldier(s) keep the work (a detail everybody does)'):format(left)
                      or 'no soldier has a miner\'s, woodcutter\'s or hunter\'s work')
    end
    return {ok = true, dry_run = a.dry_run or nil, soldiers = n, left = left > 0 and left or nil}
end

local function uses(zone, squad_id)
    for _, info in ipairs(zone.squad_room_info) do
        if info.squad_id == squad_id then return true end
    end
    return false
end

-- can the squad get there: a standing member walks to some tile of the zone
local function reachable(sq, zone)
    for _, pos in ipairs(sq.positions) do
        local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
        local u = hf and df.unit.find(hf.unit_id)
        local x, y, z
        if u then x, y, z = dfhack.units.getPosition(u) end
        if x then
            for zx = zone.x1, zone.x2 do
                for zy = zone.y1, zone.y2 do
                    if dfhack.maps.canWalkBetween(xyz2pos(x, y, z), xyz2pos(zx, zy, zone.z)) then return true end
                end
            end
            return false
        end
    end
    return false
end

function barracks_move(a)
    local sid, from, to = whole(a.squad_id), whole(a.from), whole(a.to)
    if not (sid and from and to) or from == to then return reject('gear_barracks_move needs squad_id, from, to') end
    local M = reqscript('ai-military')
    local sq = M.fort_squad(sid)
    if not sq then return reject('no such squad in this fort') end
    local old, new = df.building.find(from), df.building.find(to)
    local okz, both = pcall(function()
        return old.type == df.civzone_type.Barracks and new.type == df.civzone_type.Barracks
    end)
    if not okz or not both then return reject('that is not a barracks zone') end
    if not uses(old, sid) then return reject('the squad does not use the first barracks') end
    if not reachable(sq, new) then return reject('the squad cannot walk to the other barracks (not dug or not joined yet)') end
    local r = M.assign_barracks(sid, to, a.dry_run == true)
    if a.dry_run or not (r and r.ok) then return r end
    -- the new one stands: out of the old (no use left: DF drops the row)
    local ok, err = pcall(dfhack.military.updateRoomAssignments, sid, from, 0)
    if not ok then ok, err = pcall(dfhack.military.updateRoomAssignments, sid, from, {}) end
    return {ok = true, squad_id = sid, zone_id = to, left_old = not uses(old, sid),
            error = not ok and tostring(err):sub(1, 160) or nil}
end

FEATURE = {
    name = 'gear',
    actions = {gear_tools = tools_off, gear_barracks_move = barracks_move},
    dry_ok = {'gear_tools', 'gear_barracks_move'},
    halted_ok = {},
    sections = {},
    pulse = {},
}
