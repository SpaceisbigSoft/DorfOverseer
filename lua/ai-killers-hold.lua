-- ai-killers-hold: who has a killer's cell is in it (0.119, 0.119 n5): brought in, locked in, put back, fed behind the lock.
--
-- (0.119 n5) A part of ai-killers (cut out of ai-killers-cell at the size limit), not a script of its own: loaded before that part into
-- the same environment.

if not PART_LOCALS then qerror('ai-killers-hold is a part of ai-killers; run ai-killers') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-killers-hold'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, assign, changed, citizen, dead, in_zone, let_out, mood_name, need, now_tick, other_in_zone, resident, save, set_doors, zone_by_id = PART_LOCALS.U, PART_LOCALS.assign, PART_LOCALS.changed, PART_LOCALS.citizen, PART_LOCALS.dead, PART_LOCALS.in_zone, PART_LOCALS.let_out, PART_LOCALS.mood_name, PART_LOCALS.need, PART_LOCALS.now_tick, PART_LOCALS.other_in_zone, PART_LOCALS.resident, PART_LOCALS.save, PART_LOCALS.set_doors, PART_LOCALS.zone_by_id   -- the hub's locals

-- (0.119) The cell of one who is not in it. Old fort A, 28 Dec 2026: Shorast had a cell for most of two years and was seldom locked in
-- (report: "not locked yet"). No burrow leads a dwarf to his cell, but it does keep him from drink elsewhere: given the cell's burrow
-- alone, with nothing in it, he drank only once DF called him dehydrated (seven times past 50000), and let_out and fed_held both looked
-- at locked cells alone. Now: out of the burrow at the levels one locked in is let out at; at the very last hunger and thirst set back.
-- SURE false (the brain's cell_sure_on): as before.
if SURE == nil then SURE = true end
if HOLD == nil then HOLD = true end          -- (0.119 n5; the brain's cell_hold_on) kept in: put back by the watch, his stock set down by hand
THIRST_SURE, HUNGER_SURE = 47500, 72500      -- DF: dehydrated at 50000, starving at 75000
WAIT_IN = DAY                                -- so long he may come by himself; twice that while his pile has no drink
PATIENT_WAIT = 28 * DAY                      -- one up and about whose treatment DF still asks for is left to the doctors so long

-- (0.119) A killing by one with a cell, from the incidents themselves, before anything is decided about him: the brain's word of it
-- comes a cycle later, two game days at full speed. Its tick is kept: a day long he is not calm (urgent_now).
MARKED = nil
function mark_kills(d, t)
    if MARKED == t then return end
    MARKED = t
    local mem = {}
    for uid, c in pairs(d.cells) do
        local u = type(c) == 'table' and df.unit.find(tonumber(uid))
        if u and not dead(u) then mem[u.id] = u end
    end
    if next(mem) == nil then return end
    for id, k in pairs((killings(mem, t, DAY))) do
        if k.people and k.last then d.cells[tostring(id)].killed_at = k.last end
    end
end

-- hunger and thirst set back by hand, on record: the brain says it
local function set_back(c, u, t, tl, hl)
    local th, hu = need(u)
    if th < tl and hu < hl then return false end
    if th >= tl then u.counters2.thirst_timer = 0 end
    if hu >= hl then u.counters2.hunger_timer = 0 end
    c.fed = (tonumber(c.fed) or 0) + 1
    c.fed_last = {tick = t, thirst = th, hunger = hu, locked = c.locked and true or false}
    return true
end

-- one with a cell and not locked in it: true when something was done
function fed_loose(uid, c, u, t, memo)
    if not SURE or c.locked or c.kind == 'vault' or foodless(u) or mood_name(u) == 'Berserk' then return false end
    -- one who rages, has changed or killed within the day is not let go for it: his thirst is set back where he is
    if urgent_now(c, u, t) then return set_back(c, u, t, THIRST_LAST, HUNGER_LAST) end
    if set_back(c, u, t, THIRST_SURE, HUNGER_SURE) then return true end
    if c.out then return false end
    local tl, hl = THIRST_OUT, HUNGER_OUT
    local z = c.zone and zone_by_id(c.zone)
    if z and in_zone(z, u.pos.x, u.pos.y, u.pos.z) then tl, hl = out_levels(c, memo, t) end      -- (he has what his pile holds)
    local th, hu = need(u)
    if th < tl and hu < hl then return false end
    if c.restock then c.restock, c.restock_end = nil, t end
    assign(uid, u, false)
    c.out = t
    c.let_outs = (tonumber(c.let_outs) or 0) + 1
    return true
end

-- (0.119) the cells' piles a hauler may be sent to by hand (ai-store-watch give): the doors not locked by us, its killer calm
-- and no killing of his within the day.
-- He is not shut in: the lock waits until the killer is alone in it.
function open_piles()
    local out, d, t = {}, state(), now_tick()          -- (state() reads the switch)
    if not SURE then return out end
    pcall(mark_kills, d, t)
    for uid, c in pairs(d.cells) do
        local u = type(c) == 'table' and not c.locked and c.kind ~= 'vault' and df.unit.find(tonumber(uid)) or nil
        if u and not dead(u) and not urgent_now(c, u, t) then
            if c.pile then out[c.pile] = true end
            if type(c.meals) == 'table' and c.meals.pile then out[c.meals.pile] = true end
        end
    end
    return out
end

-- (0.119) the piles of those not calm now: a load of ours on its way there is called back (ai-store-watch)
function danger_piles()
    local out, d, t = {}, state(), now_tick()
    if not SURE then return out end
    pcall(mark_kills, d, t)
    for uid, c in pairs(d.cells) do
        local u = type(c) == 'table' and c.kind ~= 'vault' and df.unit.find(tonumber(uid)) or nil
        if u and not dead(u) and urgent_now(c, u, t) then
            if c.pile then out[c.pile] = true end
            if type(c.meals) == 'table' and c.meals.pile then out[c.meals.pile] = true end
        end
    end
    return out
end

-- (0.119 n5) Would locking the doors round this room shut somebody else in? One in a doorway, or in a space next to it whose only way out is
-- such a door (zone_doors takes every door on the room's rim, a neighbour's too). The words, or nil; what can't be read stops nothing.
BESIDE_MAX = 150               -- a space of so many tiles, or with a stair or ramp in it, is the open fort
local function person(o, u) return o.id ~= u.id and not dead(o) and (citizen(o) or resident(o)) end
local function beside(z, u)
    local ok, word = pcall(function()
        local people, shut, seen = {}, {}, {}
        for _, o in ipairs(U.units_active()) do if o.pos.z == z.z and person(o, u) then people[o.pos.x .. ',' .. o.pos.y] = true end end
        if next(people) == nil then return nil end
        for y = z.y1 - 1, z.y2 + 1 do for x = z.x1 - 1, z.x2 + 1 do
            local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z.z))
            if b and (b:getType() == df.building_type.Door or b:getType() == df.building_type.Hatch) then shut[x .. ',' .. y] = {x, y} end
        end end
        for k in pairs(shut) do if people[k] then return 'somebody stands in its door' end end
        -- each space beside a door by itself: a search begun on the door saw both its sides as one, the open fort beyond a closed workshop
        local starts = {}
        local function passable(x, y)                -- (walk groups run through a locked door: one that is no door of his room)
            local p = xyz2pos(x, y, z.z)
            if (dfhack.maps.getWalkableGroup(p) or 0) == 0 then return false end
            local okd, held = pcall(function() return dfhack.buildings.findAtTile(p).door_flags.forbidden end)
            return not (okd and held)
        end
        local function stairs(x, y)
            local shape = tostring(df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(x, y, z.z)].shape])
            return (shape:find('^STAIR') or shape:find('^RAMP')) ~= nil
        end
        for _, d in pairs(shut) do for dy = -1, 1 do for dx = -1, 1 do
            local x, y = d[1] + dx, d[2] + dy
            if not shut[x .. ',' .. y] and not in_zone(z, x, y, z.z) and passable(x, y) then table.insert(starts, {x, y}) end
        end end end
        for _, d in ipairs(starts) do
            local line, i, found, open = {d}, 1, people[d[1] .. ',' .. d[2]] == true, stairs(d[1], d[2])
            if seen[d[1] .. ',' .. d[2]] then line = {} end
            seen[d[1] .. ',' .. d[2]] = true
            while line[i] and not open do
                for dy = -1, 1 do for dx = -1, 1 do
                    local x, y = line[i][1] + dx, line[i][2] + dy
                    local k = x .. ',' .. y
                    if not seen[k] and not shut[k] and not in_zone(z, x, y, z.z) and passable(x, y) then
                        seen[k] = true
                        table.insert(line, {x, y})
                        found = found or people[k] == true
                        if stairs(x, y) then open = true end
                    end
                end end
                i = i + 1
                if #line > BESIDE_MAX then open = true end
            end
            if found and not open then return 'somebody would be shut in beside it' end
            if open then for k in pairs(seen) do if seen[k] then seen[k] = nil end end end      -- (cut short: another door's space may be a part of it)
        end
    end)
    return ok and word or nil
end

-- his doors locked, he alone in there; false: one of them would not lock (the ones that did stay on his list, for `free`)
local function lock_in(c, u, z, t, memo)
    if SURE and next(zone_doors(z)) == nil then c.move_error = 'it has no door' return false end
    local near = beside(z, u)
    if near then c.move_error = near return false end
    local all = true
    for id, b in pairs(zone_doors(z)) do
        local okf, f = pcall(function() return b.door_flags.forbidden end)
        if okf and not f then
            local okl, _, done = pcall(U.lock_door, b, true, 'killers') -- (0.105.47) ai-util: the walk map redone
            if okl and done then
                local mine = false
                for _, have in ipairs(c.doors) do mine = mine or have == id end
                if not mine then table.insert(c.doors, id) end
            else all = false end
        end
    end
    if SURE and not all then c.move_error = 'a door of it will not lock' return false end
    c.locked, c.locked_at = true, t
    c.wait, c.vain, c.ask_at, c.move_error = nil, nil, nil, nil
    c.was_in = t                                   -- (0.119 n5) from now on nobody waits for him to come by himself (due)
    pcall(cell_stock, c, t, memo)
    return true
end

-- when he is set down in his cell: a day after he was given it, two while there is no drink in it and none to set down;
-- (0.119 n5) at once when he was in it before
local function due(c, memo)
    if HOLD and c.was_in then return tonumber(c.wait) or 0 end
    if not c.stock_error and stockable(memo) then return (tonumber(c.wait) or 0) + WAIT_IN end
    return (tonumber(c.wait) or 0) + ((larder_stock(c, memo) or 0) > 0 and 1 or 2) * WAIT_IN
end

-- why he can't be taken where he is now, nil: he can. What can't be read keeps him where he is
local function not_now(c, u, t)
    local ok, word = pcall(function()
        if u.counters.unconscious > 0 then return 'he is unconscious' end
        if u.job and u.job.current_job and df.job_type[u.job.current_job.job_type] == 'Rest' then return 'he lies in a bed' end
        local care = reqscript('ai-health').under_care(u)
        if care == 'hospital' then return 'he is in a hospital' end
        if care and care ~= 'asked' then return 'he is being treated' end
        -- (asked for and nobody at it: left to the doctors a while. Old fort A's man was asked for all his days)
        c.care_at = care and (c.care_at or t) or nil
        if care and t - c.care_at < PATIENT_WAIT then return 'he waits for a doctor' end
    end)
    if not ok then return 'whether he is a patient could not be read' end
    if word then return word end
    local okd, dragged = pcall(function() return u.relationship_ids.Dragger ~= -1 end)
    if not okd then return 'whether he is carried could not be read' end
    if dragged then return 'he is being carried' end
    -- (one the moon cells' watch keeps, or in beast form: that watch's, never out of its cell into this one)
    if changed(u) then return 'he has changed: the moon cells\' watch has him' end
    local okk, kept = pcall(function() return reqscript('ai-feat-weres').kept_ids()[u.id] end)
    if not okk then return 'whether the moon cells keep him could not be read' end
    if kept then return 'the moon cells\' watch keeps him' end
end

-- he is set down in this room now: nil, or why not, and whether it is the room or the move that failed, not the moment
local function take(c, u, z, t)
    local why = not_now(c, u, t)
    if why then return why, false end
    if other_in_zone(z, u.id) then return 'someone else is in the cell', false end
    if urgent_now(c, u, t) == 'raging' then pcall(function() reqscript('makeown').remove_from_conflict(u) end) end      -- (as hold_mad does)
    local ok, err = pcall(move_in, u, z)
    if not ok or err then return tostring(err):sub(1, 100), true end
end

-- (0.119) he does not come by himself: set down in his cell, as the vampires and the moon cells' are. The day he is given is the
-- haulers' too: his pile is filled while the cell stands open and empty. true: he is in it now.
local function bring_in(c, u, z, t, memo)      -- second word: true when it is the room or the move that failed, not the moment
    local why = urgent_now(c, u, t)                                       -- (not calm: at once)
    c.wait = c.wait or t
    if next(zone_doors(z)) == nil then c.move_error = 'it has no door' return false, true end
    if not why and t < due(c, memo) then return false end
    local lasting
    c.move_error, lasting = take(c, u, z, t)
    return c.move_error == nil, lasting
end

-- (0.119) in vain: tried again the next day where the moment was wrong; where the room or the move is, further and further
-- apart, eight days at most. Before he is due nothing was tried, and nothing counts
local function in_vain(c, t, lasting, memo)
    if lasting then
        c.vain = (tonumber(c.vain) or 0) + 1
        c.ask_at = t + DAY * math.floor(math.min(8, 2 ^ c.vain))
    else c.ask_at = t >= due(c, memo) and t + DAY or nil end
end

-- the cell action can do nothing for him now: the brain does not ask
local function idle(c, u, t, memo)
    if not SURE or c.locked or c.restock or c.kind == 'vault' or foodless(u) then return false end
    if c.out then
        local th, hu = need(u)
        return th >= THIRST_OUT or hu >= HUNGER_OUT
    end
    if HOLD and c.was_in and c.move_error and c.back_at and t >= c.back_at and t - c.back_at < DAY then return true end      -- (0.119 n5: the watch is at it)
    local z = c.zone and zone_by_id(c.zone)
    if not z or next(zone_doors(z)) ~= nil and in_zone(z, u.pos.x, u.pos.y, u.pos.z) and not other_in_zone(z, u.id) then return false end
    if not c.wait or not c.pile and not c.pile_error then return false end
    if not c.ask_at then return t < due(c, memo) end
    return t < c.ask_at and c.ask_at - t <= 8 * DAY
end

-- (0.112) every WATCH_TICKS of ai-feat-weres: a door we locked and found unlocked is locked again, counted. (F, 24 Dec: bedroom
-- doors of the moon cells read unlocked seven times in four days with no write of ours.) (0.112 review) Only on him, alone: somebody else
-- in there gets out first.
-- (0.119 n5) He is out of it: until now "locked no more" in the books, and the cell action began anew with its days of waiting. Old fort A,
-- 29 Dec 2026: locked in 70 times in two and a half years, and out again by the next look, two days on, nearly each time, his door unlocked
-- with no write of ours (the season reports' count of our door writes leaves none over). What opens it is not proven; DF's own tracker has
-- one way (0004902): a creature that dodges into a forbidden door goes through and leaves it unlocked. Now one rule: whoever was locked in
-- and was not let out by us is to be in there, alone, behind locked doors, wherever his doors stand. He is not: set back in the same beat;
-- where that fails, tried again every SLIP_GAP. A room that has lost him SLIP_ROOM times in SLIP_FOR is given up for another by the cell
-- action (leaks, other_room: two in 28 days). One of the fort's own in there with him: opened until he is alone. c.slip: the last time.
SLIP_FOR, SLIP_ROOM, SLIP_GAP = 3 * DAY, 4, 600
local function slip_read(c, u, b, t, inside) pcall(function() c.slip = reqscript('ai-cell-stock').slip(U, c, u, b, t, inside) end) end
local function slippery(c, t)
    local at = type(c.slip_at) == 'table' and c.slip_at[SLIP_ROOM]
    return at ~= nil and at ~= false and t >= at and t - at < SLIP_FOR          -- (the newest first)
end
local function kept(c, u) return SURE and HOLD and not foodless(u) and mood_name(u) ~= 'Berserk' end
local function company(z, u)
    for _, o in ipairs(U.units_active()) do if person(o, u) and in_zone(z, o.pos.x, o.pos.y, o.pos.z) then return true end end
    return false
end
-- one of ours, not locked in, not let out: in again. true: something was tried
local function put_back(c, u, z, t)
    if c.locked or c.out or c.restock or not c.was_in or not kept(c, u) then return false end
    if c.back_at and t >= c.back_at and t - c.back_at < SLIP_GAP and c.move_error then return false end
    local okh, halted = pcall(function() return reqscript('ai-status').is_halted() end)
    if okh and halted then return false end
    local memo = {}
    c.back_at = t
    if in_zone(z, u.pos.x, u.pos.y, u.pos.z) and not other_in_zone(z, u.id) or bring_in(c, u, z, t, memo) then lock_in(c, u, z, t, memo) end
    return true
end
function doors_look(t)
    local d, changed = state(), false
    for uid, c in pairs(d.cells) do
        local u = type(c) == 'table' and c.kind ~= 'vault' and not c.restock and df.unit.find(tonumber(uid)) or nil
        local z = u and not dead(u) and c.zone and zone_by_id(c.zone)
        if z and c.locked then
            local inside, lost, seen = in_zone(z, u.pos.x, u.pos.y, u.pos.z), false, false
            for i = #(c.doors or {}), 1, -1 do
                local id = c.doors[i]
                pcall(function()
                    local b = df.building.find(id)
                    if not b then table.remove(c.doors, i); lost, seen = true, true; slip_read(c, u, nil, t, inside) return end      -- (0.118) broken or taken down: no cell, looked for anew
                    if b.door_flags.forbidden then return end
                    slip_read(c, u, b, t, inside)
                    seen = true
                    if not inside then lost = true return end
                    if not other_in_zone(z, u.id) and not beside(z, u) and select(2, U.lock_door(b, true, 'killers')) then
                        c.relocked, c.relocked_at, changed = (tonumber(c.relocked) or 0) + 1, t, true
                    end
                end)
            end
            if kept(c, u) and not inside then                  -- (out, and his doors read locked all the same)
                if not seen then slip_read(c, u, (c.doors or {})[1] and df.building.find(c.doors[1]) or nil, t, false) end
                lost = true
            end
            if lost then
                c.locked, changed = false, true
                if kept(c, u) then
                    c.slips, c.was_in = (tonumber(c.slips) or 0) + 1, c.was_in or t
                    c.slip_at = type(c.slip_at) == 'table' and c.slip_at or {}
                    table.insert(c.slip_at, 1, t)
                    c.slip_at[SLIP_ROOM + 1] = nil
                end
            elseif kept(c, u) and company(z, u) and not set_doors(c, false) then
                c.locked, c.doors, c.back_at, c.move_error, changed = false, {}, t, 'someone else is in the cell', true
            end
        end
        if z then
            local ok, tried = pcall(put_back, c, u, z, t)
            changed = changed or not ok or tried
        end
    end
    if changed then save(d) end
end

-- (0.119) the loads for a cell that stands open, with the report: the cell action, which ordered them, is not asked while he is out or waited for
local function feed_open(c, u, t, memo)
    if not SURE or c.locked or not c.pile or c.kind == 'vault' or foodless(u) or urgent_now(c, u, t) then return end
    if reqscript('ai-status').is_halted() then return end
    larder_feed(c, t, memo)
end

-- (0.115) Nobody starves behind our lock. The let-outs ran with the cell action alone, and the brain asks for it only while a
-- cell wants something: none for one not calm, for a cell with no floor for a pile, for a pile with drink when the fort has
-- no meal; and the loads ordered into a cell are taken by nobody. The watcher's (ai-feat-weres, every third beat), with no
-- brain and while halted: one calm goes out to eat and drink at the old levels; one who is not (a tantrum, a were form, the
-- full moon near, berserk) stays in and his hunger and thirst are set back at the last, as the walled cells do.
-- No hauler is sent in. How many it was.
function fed_held()
    local d, t, memo, n, dirty = state(), now_tick(), {}, 0, false
    pcall(mark_kills, d, t)
    for uid, c in pairs(d.cells) do
        local u = type(c) == 'table' and c.kind ~= 'vault' and df.unit.find(tonumber(uid)) or nil
        if u and not dead(u) and not c.locked then
            if fed_loose(uid, c, u, t, memo) then n, dirty = n + 1, true end
        elseif u and not dead(u) then
            local had, had_at = c.stocked, c.stock_at
            if not foodless(u) and mood_name(u) ~= 'Berserk' then pcall(cell_stock, c, t, memo) end        -- (0.119 n5) before anybody is let out for it
            dirty = dirty or c.stocked ~= had or c.stock_at ~= had_at
            local th, hu = need(u)
            if th < THIRST_OUT and hu < HUNGER_OUT then goto next_one end
            if SURE and urgent_now(c, u, t) or urgent_of(u) then
                if set_back(c, u, t, THIRST_LAST, HUNGER_LAST) then n, dirty = n + 1, true end
            elseif let_out(uid, c, u, t, false, memo) then n, dirty = n + 1, true end
        end
        ::next_one::
    end
    if dirty then save(d) end
    return n
end

-- (0.119) An ordinary killer's room that DF walks out of though all its doors are locked: seen twice, LEAK_WAIT apart, he goes to another
-- one, if there is one. The walk map's word on a locked door is not proven (ai-lurkers, 0.112), so LEAK_ROOMS rooms are given up in
-- LEAK_FOR at most: where it calls every locked room open he stays locked in the last.
LEAK_WAIT, LEAK_ROOMS, LEAK_FOR = 600, 2, 28 * DAY
local function leaks(uid, c, u, d, t)
    if c.kind ~= 'vault' and not c.out and kept(c, u) and slippery(c, t) then return true end      -- (0.119 n5) it lost him too often
    if not SURE or not c.locked or c.kind == 'vault' or foodless(u) or t - (tonumber(c.locked_at) or 0) < SHUT_WAIT then return false end
    local shut, why = cell_shut(c, u)
    if shut ~= false or why ~= WALKS_OUT then c.leak_at = nil return false end
    c.leak_at = c.leak_at or t
    return t - c.leak_at >= LEAK_WAIT
end
-- the rooms he can't be given: those taken, and those given up of late (how many)
local function not_for(uid, d, t, taken)
    local out, n = {}, 0
    for id in pairs(taken) do out[id] = true end
    for id, at in pairs(type(d.tried[uid]) == 'table' and d.tried[uid] or {}) do
        if t >= at and t - at < LEAK_FOR then out[tonumber(id) or id], n = true, n + 1 end
    end
    return out, n
end
local function other_room(uid, u, d, t, taken)
    local not_these, n = not_for(uid, d, t, taken)
    if n >= LEAK_ROOMS then return nil end
    return cell_room(u.pos, not_these, true)
end

for k, f in pairs({beside = beside, bring_in = bring_in, feed_open = feed_open, idle = idle, in_vain = in_vain, leaks = leaks, lock_in = lock_in, not_for = not_for, other_room = other_room, slippery = slippery, take = take}) do PART_LOCALS[k] = f end      -- for ai-killers-cell
