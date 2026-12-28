--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-gear (106 gear): the bridge's side of brain/features/f_gear.py.
--   gear_tools {jobs}                      soldiers off the miners', woodcutters' and hunters' work
--   gear_mode {on}                        the config's gear_on, told to the bridge
--   gear_barracks_move {squad_id, from, to} one squad from a crowded barracks to another
--   gear_now {orders}                     (0.109) the waiting jobs of these orders of the AI's go before other work (ai-feat-donow's ledger)
--   orders_first {orders}                 (0.109) the same, asked by f_orders for any needed order (not the soldiers')
--   gear_flasks {limit}                   (0.111) free flasks and waterskins to the soldiers without one
--   gear_far_mode {far, rescue}           (0.109.1) gear lying far outside in a danger, the wounded there (ai-gear-far, ai-rescue-out)
--   gear_drill_zone {squad_id}            a small training ground on the floor of a hall the fort has, while no
--                                         barracks stands (0.107 x3)
--   gear_bolts_sort {squad_id, reserve}  (0.114) metal bolts on the squad's combat reserve, wood and bone on the range's entry
--                                         (0.118y) keep: a man's practice stack stays his; lend: who has none gets one of those he carries
--   gear_bow_barracks {squad_id, zone_id}  (0.113) a crossbow squad with a range no longer trains in this barracks; its gear stays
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
        if info.squad_id == squad_id then
            -- (0.109.5) a row with every use off is one DFHack left behind (ai-military-duty zone_squads)
            local ok, w = pcall(function() return info.mode.whole end)
            return not (ok and w == 0)
        end
    end
    return false
end

-- can the squad get there: a member on the map walks to some tile of the zone (of the box x1..y2 in it;
-- 0.107.4: any member, not the first alone, and the zone's own tiles, not its bounding box)
local function reachable(sq, zone, x1, y1, x2, y2)
    for _, pos in ipairs(sq.positions) do
        local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
        local u = hf and df.unit.find(hf.unit_id)
        local x, y, z
        if u then x, y, z = dfhack.units.getPosition(u) end
        if x then
            for zx = x1 or zone.x1, x2 or zone.x2 do
                for zy = y1 or zone.y1, y2 or zone.y2 do
                    if dfhack.buildings.containsTile(zone, zx, zy)
                            and dfhack.maps.canWalkBetween(xyz2pos(x, y, z), xyz2pos(zx, zy, zone.z)) then return true end
                end
            end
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
    local function leave(zid)
        local ok, err = pcall(dfhack.military.updateRoomAssignments, sid, zid, 0)
        if not ok then ok, err = pcall(dfhack.military.updateRoomAssignments, sid, zid, {}) end
        return not ok and tostring(err):sub(1, 160) or nil
    end
    local err = leave(from)
    if uses(old, sid) then
        -- the old one keeps it: out of the new again, so the squad isn't in two
        leave(to)
        return {ok = false, rejected = true, squad_id = sid, zone_id = to, in_both = uses(new, sid) or nil,
                error = 'the squad would not leave its old barracks' .. (err and (': ' .. err) or '')}
    end
    if not uses(new, sid) then return {ok = false, error = 'the squad is not in the new barracks'} end
    return {ok = true, squad_id = sid, zone_id = to, left_old = true}
end

-- (0.113) A crossbow squad that also trains in a barracks drills there and shoots little (brain/planner_bow_range).
-- The TRAIN use of its row goes off, what else it has there (gear, beds) stays. Only while a range has it.
function bow_barracks(a)
    local sid, zid = whole(a.squad_id), whole(a.zone_id)
    if not (sid and zid) then return reject('gear_bow_barracks needs squad_id and zone_id') end
    local M = reqscript('ai-military')
    local sq = M.fort_squad(sid)
    if not sq then return reject('no such squad in this fort') end
    local zone = df.building.find(zid)
    local okz, yes = pcall(function() return zone.type == df.civzone_type.Barracks end)
    if not okz or not yes then return reject('that is not a barracks zone') end
    local range = false
    for _, r in ipairs(M.ranges_report()) do
        for _, id in ipairs(r.squads) do
            if id == sid and not range then
                local okr, near = pcall(function() return reachable(sq, df.building.find(r.id)) end)
                range = okr and near
            end
        end
    end
    if not range then return reject('the squad trains at no archery range it can walk to') end
    local has
    for _, info in ipairs(zone.squad_room_info) do
        if info.squad_id == sid then
            local ok, w = pcall(function() return info.mode.whole end)
            if ok and type(w) == 'number' then has = w end
        end
    end
    if not has or has // 2 % 2 == 0 then return reject('the squad does not train there') end
    if a.dry_run then return {ok = true, dry_run = true} end
    local ok, err = pcall(dfhack.military.updateRoomAssignments, sid, zid, {whole = has - 2})   -- (0.115) flags: a table, never a number
    for _, info in ipairs(zone.squad_room_info) do
        if info.squad_id == sid and M.room_trains(info) then
            return {ok = false, error = 'the squad still trains there' .. (ok and '' or ': ' .. tostring(err):sub(1, 120))}
        end
    end
    return {ok = true, squad_id = sid, zone_id = zid, kept = has - 2}
end

-- (0.114) A crossbow squad's bolts: metal for combat, wood and bone for the range (ai-military sort_bolts).
function bolts_sort(a)
    local sid, n = whole(a.squad_id), whole(a.reserve)
    if not (sid and n) or n < 1 or n > 5000 then return reject('gear_bolts_sort needs squad_id and reserve 1-5000') end
    return reqscript('ai-military').sort_bolts(sid, n, a.dry_run == true, a.keep == true, a.lend == true)
end

-- (0.107 x3) A squad trains only in a barracks it is given, and the first was finished 5 to 20 months after
-- the first draft (six forts, 5 Dec; B none in 3 years): the soldiers' skill stood still (-0.04 a season
-- against +0.72). DF lets zones overlap: 3x3 to 5x5 tiles of a meeting or dining hall inside the fort
-- are a barracks zone too (to train in only: no gear kept, nobody sleeps there).
DRILL_NAME, DRILL_MIN, DRILL_MAX = 'AI drill', 3, 5

local function plain_floor(zone, x, y)
    if not dfhack.buildings.containsTile(zone, x, y) then return false end
    local f = dfhack.maps.getTileFlags(x, y, zone.z)
    if not f or f.hidden or f.outside or f.flow_size > 0 then return false end
    local tt = dfhack.maps.getTileType(x, y, zone.z)
    return tt ~= nil and df.tiletype_shape[df.tiletype.attrs[tt].shape] == 'FLOOR'
end

-- the widest square of floor in a hall: {x, y, z, size, free} (free: tiles without furniture)
function drill_spot(sq)
    local best
    for _, b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
        local t = df.civzone_type[b.type]
        if (t == 'MeetingHall' or t == 'DiningHall') and reachable(sq, b) then
            for size = DRILL_MAX, DRILL_MIN, -1 do
                if best and best.size > size then break end
                for y = b.y1, b.y2 - size + 1 do
                    for x = b.x1, b.x2 - size + 1 do
                        local free, ok = 0, true
                        for dy = 0, size - 1 do
                            for dx = 0, size - 1 do
                                if ok and plain_floor(b, x + dx, y + dy) then
                                    if not dfhack.buildings.findAtTile(xyz2pos(x + dx, y + dy, b.z)) then free = free + 1 end
                                else ok = false end
                            end
                        end
                        -- two thirds of it open: tables and statues leave no room to spar
                        if ok and free * 3 >= size * size * 2
                                and (not best or size > best.size or (size == best.size and free > best.free))
                                and reachable(sq, b, x, y, x + size - 1, y + size - 1) then
                            best = {x = x, y = y, z = b.z, size = size, free = free}
                        end
                    end
                end
            end
        end
    end
    return best
end

function drill_zone(a)
    local sid = whole(a.squad_id)
    local M = reqscript('ai-military')
    local sq = sid and M.fort_squad(sid)
    if not sq then return reject('gear_drill_zone needs a squad of this fort') end
    local mine
    for _, b in ipairs(M.barracks_report()) do
        if b.drill then mine = mine or b.id
        else
            -- (0.110) one the squad cannot walk to (cut off, not joined yet) teaches it nothing
            local ok, far = pcall(function() return not reachable(sq, df.building.find(b.id)) end)
            if not (ok and far) then return reject('the fort has a barracks zone') end
        end
    end
    if mine then                                     -- (0.107.4) made, and the assignment failed (or its squad is gone)
        local z = df.building.find(mine)
        if not z or not reachable(sq, z) then return reject('the squad cannot walk to the training ground') end
        return M.assign_barracks(sid, mine, a.dry_run == true)
    end
    local s = drill_spot(sq)
    if not s then return reject('no meeting or dining hall inside with 3x3 open floor the squad can walk to') end
    if a.dry_run then return {ok = true, dry_run = true, x = s.x, y = s.y, z = s.z, size = s.size} end
    local ok, stats = pcall(reqscript('quickfort').apply_blueprint,
        {mode = 'zone', pos = {x = 0, y = 0, z = 0}, command = 'run',
         data = {[s.z] = {[s.y] = {[s.x] = ('B{name="%s"}(%dx%d)'):format(DRILL_NAME, s.size, s.size)}}}})
    local zone
    for _, b in ipairs(M.barracks_report()) do if b.drill then zone = b.id end end
    if not zone then return {ok = false, error = 'the game made no training ground' .. (ok and '' or ': ' .. tostring(stats):sub(1, 120))} end
    local r = M.assign_barracks(sid, zone, false)
    if not (r and r.ok) then
        return {ok = false, zone_id = zone, error = 'the training ground stands, the squad did not get it: '
                                                    .. tostring(r and r.error)}
    end
    return {ok = true, zone_id = zone, squad_id = sid, assigned = true, x = s.x, y = s.y, z = s.z, size = s.size}
end

-- the config's gear_on, for the bridge's own part (ai-military gear_mode)
function gear_mode_set(a)
    if type(a.on) ~= 'boolean' then return reject('gear_mode needs on: true or false') end
    local M = reqscript('ai-military')
    if M.gear_mode() == a.on then return reject('the bridge is set so already') end
    if a.dry_run then return {ok = true, dry_run = true, on = a.on} end
    local ok, err = M.set_gear_mode(a.on)
    if not ok then return {ok = false, error = 'not saved: ' .. tostring(err)} end
    return {ok = true, on = a.on}
end

-- (0.109) The jobs already at the forge for these orders (the AI's own) done before others (DF's
-- "do now"): three soldiers without a weapon and a cyclops at the gate, their axes one order of six.
function gear_now(a)
    local want, any = {}, false
    local ok, mine = pcall(function() return reqscript('ai-bridge').ai_orders().ids end)
    if not ok or type(mine) ~= 'table' then return {ok = false, error = 'the AI\'s orders can\'t be read'} end
    for _, id in ipairs(type(a.orders) == 'table' and a.orders or {}) do
        if not whole(id) then return reject((a.type or 'gear_now') .. ' needs orders: order ids') end
        if mine[tostring(whole(id))] then want[whole(id)], any = true, true end
    end
    if not any then return reject('none of these orders is the AI\'s') end
    local jobs, meals, food = {}, {}, {}
    for _, id in ipairs(type(a.food) == 'table' and a.food or {}) do if whole(id) then food[whole(id)] = true end end
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and want[j.order_id] and not j.flags.suspend and not dfhack.job.getWorker(j) then
            table.insert(a.type == 'orders_first' and food[j.order_id] and meals or jobs, j)
        end
        link = link.next
    end
    local D, dry = reqscript('ai-feat-donow'), {dry = a.dry_run == true}
    local r = D.want(a.type == 'orders_first' and 'orders' or 'weapons', jobs, dry)
    if #meals > 0 then                       -- (0.109.1) the fort's meals and drink while short: a class of their own
        local m = D.want('food', meals, dry)
        r = {first = r.first + m.first, waiting = r.waiting + m.waiting, already = r.already + m.already}
    end
    if r.first + r.waiting == 0 then return reject('nothing to hurry: no job of these orders waits for a worker') end
    return {ok = true, dry_run = a.dry_run or nil, first = r.first, already = r.already,
            waiting = r.waiting > 0 and r.waiting or nil}
end

-- (0.111) the free flasks and waterskins DF leaves lying, to the soldiers without (assign_flasks)
local function flasks(a)
    local n = whole(a.limit or 10)
    if not n or n < 1 or n > 50 then return reject('gear_flasks: limit 1-50') end
    return reqscript('ai-military-gear').assign_flasks(a.dry_run == true, n)
end

FEATURE = {
    name = 'gear',
    actions = {gear_mode = gear_mode_set, gear_tools = tools_off, gear_barracks_move = barracks_move,
               gear_bow_barracks = bow_barracks, gear_bolts_sort = bolts_sort, gear_drill_zone = drill_zone, gear_now = gear_now, orders_first = gear_now, gear_flasks = flasks,
               gear_far_mode = function(a) return reqscript('ai-gear-far').mode(a) end,
               army_mode = function(a) return reqscript('ai-army').mode(a) end,
               squad_drink = function(a) return reqscript('ai-soldiers').drink(a) end,             -- (0.111)
               squad_share = function(a) return reqscript('ai-soldiers').share(a) end,
               clothes_home = function(a) return reqscript('ai-soldiers').clothes(a) end},
    dry_ok = {'gear_mode', 'gear_tools', 'gear_barracks_move', 'gear_bow_barracks', 'gear_bolts_sort', 'gear_drill_zone', 'gear_now', 'orders_first', 'gear_flasks', 'gear_far_mode', 'army_mode', 'squad_drink', 'squad_share', 'clothes_home'},
    halted_ok = {},
    sections = {gear_far = function() return reqscript('ai-gear-far').report() end,       -- (0.109.1)
                army = function() return reqscript('ai-army').report() end,              -- (0.110)
                soldiers = function() return reqscript('ai-soldiers').report() end},     -- (0.111)
    pulse = {'gear_far'},
    ensure = function() reqscript('ai-gear-far').start() end,
    on_unload = function() reqscript('ai-gear-far').stop() end,
}
