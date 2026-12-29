-- ai-killers-cell: the cell row's pile (larder_row, larder_remove), a held
-- killer kept apart (keep_apart), the cells (cell) and the `killers` report
-- (report).
--
-- (0.105.113) A part of ai-killers (split off when it reached the size
-- limit), not a script of its own: ai-killers.lua loads it into its own
-- environment, so every name here is reqscript('ai-killers').name and the
-- names defined there are in reach.

if not PART_LOCALS then qerror('ai-killers-cell is a part of ai-killers; run ai-killers') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-killers-cell'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, assign, burrow_named, changed, citizen, count_rooms, dead, free, in_zone, larder_by_name, larder_check, larder_low, let_out, mood_name, name_of, need, now_tick, other_in_zone, resident, restocking, save, taken_zones, zone_by_id = PART_LOCALS.U, PART_LOCALS.assign, PART_LOCALS.burrow_named, PART_LOCALS.changed, PART_LOCALS.citizen, PART_LOCALS.count_rooms, PART_LOCALS.dead, PART_LOCALS.free, PART_LOCALS.in_zone, PART_LOCALS.larder_by_name, PART_LOCALS.larder_check, PART_LOCALS.larder_low, PART_LOCALS.let_out, PART_LOCALS.mood_name, PART_LOCALS.name_of, PART_LOCALS.need, PART_LOCALS.now_tick, PART_LOCALS.other_in_zone, PART_LOCALS.resident, PART_LOCALS.restocking, PART_LOCALS.save, PART_LOCALS.taken_zones, PART_LOCALS.zone_by_id   -- (0.105.113) the hub's locals

-- the cell row's pile: pile (its id, or false), drink, food, pile_empty,
-- let_outs, stocking (the doors open for the haulers), pile_error
function larder_row(row, c, memo, u)
    if foodless(u) then row.foodless, row.let_outs = true, tonumber(c.let_outs) or 0 return end        -- (0.110) a vampire: no pile
    local drink, food = larder_stock(c, memo)
    row.pile = (drink ~= nil) and tonumber(c.pile) or false
    row.drink, row.food = drink, food
    if drink ~= nil and drink + food == 0 then row.pile_empty = true end
    row.let_outs = tonumber(c.let_outs) or 0
    row.fed = tonumber(c.fed)                    -- (0.115) hunger or thirst set back behind the lock (fed_held)
    row.fed_last = type(c.fed_last) == 'table' and c.fed_last or nil      -- (0.119)
    row.stocking = c.restock and true or nil
    -- (0.105.97, verifier) locked, empty, inside RESTOCK_GAP: the cell action
    -- can do nothing until the gap is over, so the brain doesn't ask each cycle
    local okt, t = pcall(now_tick)
    -- (fix148 X4) the doors open for the haulers: until when (game ticks), and
    -- stocking_ends when the cell action would end it now (stocked, the time up,
    -- the killer not calm), so the brain proposes the lock only then (it said
    -- "lock them in a cell" every cycle for 3 h while the doors stood open)
    if c.restock and okt and tonumber(c.restock) then
        row.stocking_until = tonumber(c.restock) + RESTOCK_TICKS
        local ends = (t - c.restock >= RESTOCK_TICKS) or not larder_low(c, memo)
        if not ends and u then
            local oku, urg = pcall(urgent_now, c, u, t)
            ends = oku and urg ~= nil
        end
        row.stocking_ends = ends and true or nil
    end
    if okt and c.locked and not c.restock and c.restock_end and drink ~= nil and larder_low(c, memo)
            and t - c.restock_end < RESTOCK_GAP then
        row.restock_wait = true
    end
    -- (item 5) the fort's free meals (capped), when the pile has none: the brain
    -- waits for meals as for drink; meals_out: no meal can reach it (let out hungry)
    if drink ~= nil and food <= 0 then
        row.fort_meals = fort_meals(memo)
        row.meals_out = (okt and meals_unreachable(c, t, memo)) or nil
    end
    row.pile_error = (drink == nil and c.pile_error) or nil
    row.stocked, row.stock_error = c.stocked, c.stock_error               -- (0.119 n5)
    row.feed_error = (drink ~= nil and (drink <= 0 or food <= 0)) and c.feed_error or nil      -- (0.109.2)
    row.pile_all_food = (drink ~= nil and c.pile_all_food) or nil
    -- (0.105.98) the settings put right after it was made; found again by its name; lost
    for _, k in ipairs({'pile_fixed', 'pile_refound', 'pile_lost'}) do
        local n = tonumber(c[k])
        row[k] = (n and n > 0) and n or nil
    end
end

-- (0.109.2) Why the drink never came. The cell's pile was linked to nothing, and a
-- hauler takes an item to a pile only while it lies loose: a barrel already in a
-- stockpile stays there unless a pile is linked to take from that one (quickfort's
-- guide, "feeder stockpile"; DF wiki, Stockpile: give / take). So only a barrel fresh
-- from the still, or a meal fresh from the kitchen, could come, and only when the cell's
-- pile was the one chosen, inside the 2 days in 5 its doors stand open: B, 24 Nov, 3
-- drink and no meal while the fort cooked ~110 a day. (0.109.2) linked it to the nearest
-- piles that hold what it lacks; the refuge's piles, linked the same way, got nothing in
-- 27 days (0.111's first game). (0.113) No link: one load of each is ordered while the
-- doors stand open (ai-defence-audit fill), out of the AI's own piles (feed_error: why
-- none can). LARDER_FEED_ON false: nothing ordered, as before.
LARDER_FEED_ON = true
LARDER_FEED_GAP = 300          -- ticks between two looks for a source

-- (0.119 n5) What a locked cell's pile lacks set down in it (ai-cell-stock). true: it holds drink. Nobody goes in, so it is done for one who
-- rages too. It fails: the loads and the open doors as before. HOLD false (the brain's cell_hold_on): never.
function cell_stock(c, t, memo)
    if not (SURE and HOLD) or not c.locked or c.kind == 'vault' then return false end
    local ok, has = pcall(function() return reqscript('ai-cell-stock').give(_ENV, c, t, memo) end)
    if not ok then c.stock_error = tostring(has):sub(1, 100) end
    return ok and has == true
end
-- drink there is that could be set down (read once a call)
function stockable(memo)
    if not (SURE and HOLD) then return false end
    if memo and memo.stockable ~= nil then return memo.stockable end
    local ok, yes = pcall(function() return reqscript('ai-cell-stock').ready() end)
    if memo then memo.stockable = ok and yes == true end
    return ok and yes == true
end

-- the links into a pile of the cell off, both sides
local function unfeed(sp) return reqscript('ai-pile-links').unlink_pile(sp) end

function larder_feed(c, t, memo)
    if not LARDER_FEED_ON then return end
    local sp = larder_pile(c)
    local drink, food = larder_stock(c, memo)
    if not sp or drink == nil or (drink > 0 and food > 0) then c.feed_error = nil; return end
    if t and c.feed_at and t >= c.feed_at and t - c.feed_at < LARDER_FEED_GAP then return end
    if not c.stock_error and stockable(memo) then c.feed_error = nil return end          -- (0.119 n5) no load: set down once he is locked in
    c.feed_at = t
    local meals = type(c.meals) == 'table' and larder_pile(c.meals) or sp
    pcall(unfeed, sp); pcall(unfeed, meals)                -- (an older version's links)
    if c.locked and not c.restock then c.feed_at = nil return end          -- (nobody is sent to a shut door; at once when it opens)
    local rows = {}
    if drink <= 0 then table.insert(rows, {n = 'drink', kind = 'DRINK', b = sp, want = 1, keep = 0, bare = true}) end
    if food <= 0 and fort_meals(memo) > 0 then table.insert(rows, {n = 'meals', kind = 'FOOD', b = meals, want = 1, keep = 0, bare = true}) end
    local ok, r = pcall(function() return reqscript('ai-defence-audit').fill(c, rows, false, 'cells') end)
    if not ok then c.feed_error = tostring(r):sub(1, 100) else c.feed_error = r.made + r.heading == 0 and r.why or nil end
end

-- the meals' own pile kept right, as the drink's (larder_keep_right, larder_barrels)
function larder_meals_right(c)
    if type(c.meals) ~= 'table' then return end
    local m = larder_pile(c.meals)
    if not m then
        if not c.meals.pile then c.meals = nil end        -- gone: the other takes both again
        return
    end
    larder_keep_right(c.meals, m, false)
    larder_barrels(m)
end

function larder_remove(c)
    local sp = larder_pile(c)
    local m = type(c.meals) == 'table' and larder_pile(c.meals) or nil     -- (0.109.2) and the meals' pile
    if m then pcall(unfeed, m); pcall(dfhack.buildings.deconstruct, m) end
    c.meals = nil
    if sp then pcall(unfeed, sp) end
    if sp then pcall(dfhack.buildings.deconstruct, sp) end   -- a pile goes at once; its items stay
    -- (0.105.98) and any other pile of the cell's name (one made again after its id was lost)
    for _ = 1, 4 do
        local more = c.pile_name and larder_by_name(c.pile_name)
        if not more or more == sp then break end
        if not pcall(dfhack.buildings.deconstruct, more) then break end
        sp = more
    end
end

-- (0.115) The civil offices the fort fills itself taken off a vampire in his cell: the brain sees them vacant and appoints
-- another (never one held here: ai-nobles candidates). An elected, inherited or leader's post is DF's to pass on.
function offices_off(u, did, dry)
    pcall(function()
        if not reqscript('ai-lurkers').walls_on() then return end
        local N, ent = reqscript('ai-nobles'), U.fort_entity()
        local hf = df.historical_figure.find(u.hist_figure_id)
        if not (ent and hf) then return end
        for _, a in ipairs(ent.positions.assignments) do
            if a.histfig == hf.id then
                for _, p in ipairs(ent.positions.own) do
                    if p.id == a.position_id and not N.MILITARY_OFFICES[p.code] and N.appointable(ent, p) then
                        if not dry then
                            N.undo_appointment(a, hf, ent)
                            pcall(N.sync_held, ent, true)
                        end
                        table.insert(did, 'off the ' .. (tostring(p.code):lower():gsub('_', ' ')))
                        break
                    end
                end
            end
        end
    end)
end

-- Unit `u` (in cell burrow `cell_b`) out of every other burrow, out of
-- their squad and out of any military office (as ai-threats' moon_cell's
-- unsquad does for the cursed). Nothing is kept to restore: a killer let
-- go is a civilian again, the fill and the offices find their own.
-- Returns the words of what was done, or nil.
function keep_apart(u, cell_b, dry)
    local did = {}
    pcall(function()
        local keep = cell_b and cell_b.id or nil
        local others = {}
        for _, bid in ipairs(u.burrows or {}) do
            if bid ~= keep then table.insert(others, bid) end
        end
        for _, bid in ipairs(others) do
            local okf, b = pcall(df.burrow.find, bid)
            if not okf then b = nil end
            if not b then
                for _, x in ipairs(df.global.plotinfo.burrows.list) do if x.id == bid then b = x break end end
            end
            -- a werebeast's moon cell (ai-threats) stays: it is a cell too
            if b and tostring(b.name):sub(1, #'AI moon cell ') ~= 'AI moon cell ' then
                if not dry then dfhack.burrows.setAssignedUnit(b, u, false) end
                table.insert(did, 'out of burrow ' .. tostring(b.name ~= '' and b.name or bid))
            end
        end
    end)
    local oksq, sq = pcall(function() return u.military.squad_id end)
    if oksq and type(sq) == 'number' and sq >= 0 then
        if dry then
            table.insert(did, 'out of squad ' .. sq)
        else
            -- DFHack's removeFromSquad also takes a squad leader's office link off
            local oks, done = pcall(function() return dfhack.military.removeFromSquad(u.id) end)
            table.insert(did, 'out of squad ' .. sq .. ((oks and done) and '' or ' (the game kept them in it)'))
        end
    end
    -- a militia commander or captain's post still held (one leading no squad)
    pcall(function()
        local N = reqscript('ai-nobles')
        local ent = U.fort_entity()
        local hf = df.historical_figure.find(u.hist_figure_id)
        if not (ent and hf) then return end
        for _, a in ipairs(ent.positions.assignments) do
            if a.histfig == hf.id then
                local p
                for _, pp in ipairs(ent.positions.own) do if pp.id == a.position_id then p = pp break end end
                if p and N.MILITARY_OFFICES[p.code] then
                    if not dry then
                        N.undo_appointment(a, hf, ent)
                        pcall(N.sync_held, ent, true)
                    end
                    table.insert(did, 'off the ' .. tostring(p.code):lower():gsub('_', ' '))
                end
            end
        end
    end)
    if LURKERS and foodless(u) then offices_off(u, did, dry) end
    if #did == 0 then return nil end
    return name_of(u) .. ': ' .. table.concat(did, ', ')
end

-- (0.111) A vampire has no needs, so nothing leads him to his cell but its burrow: a day after he was given it he is
-- set down in it, as the moon cells do and hold_mad does. Never beside somebody else. nil, or why not.
if LURKERS == nil then LURKERS = true end
function move_in(u, z)
    if other_in_zone(z, u.id) then return 'someone else is in the cell' end
    local held = true
    pcall(function() held = u.flags1.caged or u.flags1.chained end)
    if held then return 'he is held' end
    local spot = reqscript('ai-threats').cell_spot(z)
    if not spot then return 'no floor in the cell to stand on' end
    pcall(function() reqscript('ai-util').drop_job(u, true) end)
    local ok, done = pcall(dfhack.units.teleport, u, spot)
    if not ok or done == false then return 'the move was refused' end
    pcall(function() reqscript('ai-threats').drop_path(u) end)
end

-- (0.112) Is he shut in now? true; false and why; nil: DF's walk map was not read. `locked` said only that the AI had
-- turned a key: the vampire of 25 Dec 2026 read locked for twelve days in a jail cell DF walked out of all the while.
WALKS_OUT = 'its doors are locked, yet DF walks out of it'
function cell_shut(c, u)
    if c.kind == 'vault' then
        local ok, yes = pcall(function() return reqscript('ai-lurkers').in_wall(u) end)
        if not ok or yes == nil then return nil end
        return yes, not yes and 'he is not behind the wall' or nil
    end
    if not c.locked then return false, 'not locked yet' end
    local z = c.zone and zone_by_id(c.zone)
    if not z then return false, 'its room is gone' end
    if not in_zone(z, u.pos.x, u.pos.y, u.pos.z) then return false, 'he is not in it' end
    local n = 0
    for _, b in pairs(zone_doors(z)) do
        n = n + 1
        if b.door_flags.forbidden ~= true then return false, 'a door of it stands unlocked' end
    end
    if n == 0 then return false, 'it has no door' end
    local ok, apart = pcall(function() return reqscript('ai-lurkers').apart(u) end)
    if not ok or apart == nil then return nil end
    return apart, not apart and WALKS_OUT or nil
end

-- (0.118y) counted as locked in a room with no door to lock
local function no_door(c)
    local z = (c.locked or SURE) and c.kind ~= 'vault' and c.zone and zone_by_id(c.zone)      -- (0.119: he is never locked in there now)
    return z and next(zone_doors(z)) == nil or false
end

-- (0.118y) A door put into his room after he was locked in stood unlocked for good: on no list of ours, so doors_look never saw it.
-- Locked as its own once he is in there alone (the caller saves).
local function new_doors(c, u)
    local z = c.locked and not c.restock and c.kind ~= 'vault' and c.zone and zone_by_id(c.zone)
    if not z or not in_zone(z, u.pos.x, u.pos.y, u.pos.z) then return end
    c.doors = c.doors or {}
    local mine, alone = {}, nil
    for _, id in ipairs(c.doors) do mine[id] = true end
    for id, b in pairs(zone_doors(z)) do
        local okx, built = pcall(function() return b.flags.exists end)      -- (one not built yet is left to its builder)
        if not mine[id] and not b.door_flags.forbidden and not (okx and built == false) then
            if alone == nil then alone = not other_in_zone(z, u.id) end
            if alone and select(2, U.lock_door(b, true, 'killers')) then table.insert(c.doors, id) end
        end
    end
end

-- (0.115) behind his wall for good: whoever does not ask for him any more, he stays (ai-lurkers walled says when not)
local function stays(c, u)
    if c.kind ~= 'vault' or not u then return false end
    local ok, yes = pcall(function()
        local L = reqscript('ai-lurkers')
        return L.walls_on() and L.walled(u) and L.walled_ids()[u.id]
    end)
    return ok and yes == true
end

SHUT_WAIT = 300               -- ticks after the lock before DF's walk map is held against it

-- (0.112) The vampire behind rock, if a walled cell can be spared; true: nothing more to do for him
local function behind_rock(uid, u, d, t, dry, out)
    local c = d.cells[uid]
    if c and c.kind == 'vault' then
        if cell_shut(c, u) ~= false then return true end
        d.cells[uid], c = nil, nil
    end
    if dry then return false end
    local ok, key, why = pcall(function() return reqscript('ai-lurkers').wall_in(u) end)
    if not ok or not key then
        out.no_wall = tostring(ok and why or key):sub(1, 120)
        return false
    end
    if c then free(uid, c, u, false, true) end               -- (he stands behind his wall by now: a lock left keeps nobody in)
    d.cells[uid] = {zone = key, kind = 'vault', tick = t, doors = {}, locked = true}
    pcall(keep_apart, u, nil, false)
    table.insert(out.locked, name_of(u))
    return true
end

-- (0.115) The watcher's (ai-feat-weres, every third beat): a vampire in a cell with a door goes behind his wall as soon as
-- one is ready. How many went.
function to_walls(t)
    local d, ids, out, n = state(), {}, {locked = {}, apart = {}}, 0
    for uid, c in pairs(d.cells) do if type(c) == 'table' and c.kind ~= 'vault' then table.insert(ids, uid) end end
    for _, uid in ipairs(ids) do
        local u = df.unit.find(tonumber(uid))
        if u and not dead(u) and foodless(u) and behind_rock(uid, u, d, t, false, out) then n = n + 1 end
    end
    if n > 0 then save(d) end
    for uid, c in pairs(d.cells) do                            -- (an office he had that could not be taken off him the day he went in)
        local u = type(c) == 'table' and c.kind == 'vault' and df.unit.find(tonumber(uid))
        if u and not dead(u) and stays(c, u) then offices_off(u, {}, false) end
    end
    return n
end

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

-- his doors locked, he alone in there; false: one of them would not lock (the ones that did stay on his list, for `free`)
local function lock_in(c, z, t, memo)
    if SURE and next(zone_doors(z)) == nil then c.move_error = 'it has no door' return false end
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

-- (0.119) he does not come by himself: set down in his cell, as the vampires and the moon cells' are. The day he is given is the
-- haulers' too: his pile is filled while the cell stands open and empty. true: he is in it now.
local function bring_in(c, u, z, t, memo)      -- second word: true when it is the room or the move that failed, not the moment
    local why = urgent_now(c, u, t)                                       -- (not calm: at once)
    c.wait = c.wait or t
    if next(zone_doors(z)) == nil then c.move_error = 'it has no door' return false, true end
    if not why and t < due(c, memo) then return false end
    c.move_error = not_now(c, u, t)
    if c.move_error then return false end
    if other_in_zone(z, u.id) then c.move_error = 'someone else is in the cell' return false end
    if why == 'raging' then pcall(function() reqscript('makeown').remove_from_conflict(u) end) end      -- (as hold_mad does)
    local ok, err = pcall(move_in, u, z)
    c.move_error = err and tostring(err):sub(1, 100) or nil
    return ok and err == nil, true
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
-- one way (0004902): a creature that dodges into a forbidden door goes through and leaves it unlocked. Now he is set back in the same beat;
-- a room that lost him SLIP_ROOM times in SLIP_FOR is given up for another (leaks, other_room: two in 28 days), and in one that must do
-- all the same he is set back every SLIP_GAP at most, else at the next ask. c.slip: what the last time looked like.
SLIP_FOR, SLIP_ROOM, SLIP_GAP = 3 * DAY, 4, 600
local function slip_read(c, u, b, t, inside) pcall(function() c.slip = reqscript('ai-cell-stock').slip(U, c, u, b, t, inside) end) end
local function slipped(c, u, z, t)
    if not (SURE and HOLD) or foodless(u) or mood_name(u) == 'Berserk' then return end
    c.slips = (tonumber(c.slips) or 0) + 1
    if not c.slip_from or t < c.slip_from or t - c.slip_from >= SLIP_FOR then c.slip_from, c.slip_n = t, 0 end
    c.slip_n = c.slip_n + 1
    if c.slip_n >= SLIP_ROOM then c.slippery = true end
    c.wait, c.was_in = t, c.was_in or t
    if c.slip_n > SLIP_ROOM and c.back_at and t >= c.back_at and t - c.back_at < SLIP_GAP then return end
    local okh, halted = pcall(function() return reqscript('ai-status').is_halted() end)
    if okh and halted then return end
    local memo = {}
    local came, lasting = bring_in(c, u, z, t, memo)
    if came and lock_in(c, z, t, memo) then c.back_at = t else in_vain(c, t, lasting, memo) end
end
function doors_look(t)
    local d, changed = state(), false
    for uid, c in pairs(d.cells) do
        local u, z, lost = df.unit.find(tonumber(uid)), nil, false
        if type(c) == 'table' and c.locked and not c.restock and u and not dead(u) then z = c.zone and zone_by_id(c.zone) end
        if z then
            for i = #(c.doors or {}), 1, -1 do
                local id = c.doors[i]
                pcall(function()
                    local b = df.building.find(id)
                    if not b then table.remove(c.doors, i); lost = true; slip_read(c, u, nil, t, in_zone(z, u.pos.x, u.pos.y, u.pos.z)) return end      -- (0.118) broken or taken down: no cell, looked for anew
                    if b.door_flags.forbidden then return end
                    local inside = in_zone(z, u.pos.x, u.pos.y, u.pos.z)
                    slip_read(c, u, b, t, inside)
                    if not inside then lost = true return end
                    if not other_in_zone(z, u.id) and select(2, U.lock_door(b, true, 'killers')) then
                        c.relocked, c.relocked_at, changed = (tonumber(c.relocked) or 0) + 1, t, true
                    end
                end)
            end
            if lost then
                c.locked, changed = false, true
                pcall(slipped, c, u, z, t)
            end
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
            local had = c.stocked
            if not foodless(u) and mood_name(u) ~= 'Berserk' then pcall(cell_stock, c, t, memo) end        -- (0.119 n5) before anybody is let out for it
            dirty = dirty or c.stocked ~= had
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
    if SURE and HOLD and c.slippery and not c.out and c.kind ~= 'vault' and not foodless(u) then return true end      -- (0.119 n5) it lost him too often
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

-- his room can't be shut: given up, another one next (d.tried[uid] = {zone = tick})
local function no_cell(uid, u, d, t, dry, out)
    local c = d.cells[uid]
    if not c or not c.locked or dry then return end
    local shut, why = cell_shut(c, u)
    if shut ~= false then return end
    if t - (tonumber(c.locked_at) or 0) < SHUT_WAIT then return end
    out.not_shut = why
    if why == 'he is not in it' or why == 'a door of it stands unlocked' then
        c.locked = false                                  -- set down in it, or locked, once more
        return
    end
    d.tried[uid] = type(d.tried[uid]) == 'table' and d.tried[uid] or {}
    d.tried[uid][tostring(c.zone)] = t
    if free(uid, c, u, false) ~= false then d.cells[uid] = nil end
end

-- --- the cell action ---------------------------------------------------------

function cell(o, dry)
    o = o or {}
    local d = state()
    local t = now_tick()
    local want = {}
    for _, id in ipairs(o.units or {}) do want[tostring(id)] = true end
    local out = {ok = true, placed = {}, locked = {}, waiting = {}, out = {}, released = {}, stocking = {},
                 apart = {}, dry_run = dry or nil}
    local memo = {}             -- (0.105.97) each cell's pile read once a call
    -- (0.105.114) the brain's urgent ones (a werebeast, a killing within a
    -- day): locked at once, the doors not opened for the haulers (urgent_now)
    local urg = {}
    for _, id in ipairs(o.urgent or {}) do urg[tostring(id)] = true end
    if not o.release_only then
        RARE = o.rare ~= false                      -- (0.110) the brain's switch
        LURKERS = o.lurkers ~= false                -- (0.111) and its other one: a vampire's cell has a door, and he is in it
        if o.sure ~= nil then SURE = o.sure ~= false end      -- (0.119)
        if o.sure ~= nil or o.hold ~= nil then HOLD = SURE and o.hold ~= false end      -- (0.119 n5)
        if not dry then d.rare_off, d.sure_off, d.hold_off = not RARE or nil, not SURE or nil, SURE and not HOLD or nil end
        for uid, c in pairs(d.cells) do
            if type(c) == 'table' and not dry and (urg[uid] or not o.keep_urgent) then c.urgent_brain = urg[uid] and t or nil end
        end
    end
    out.urgent = {}
    pcall(mark_kills, d, t)
    -- let out: those not wanted (unless only the let-outs run), the dead and
    -- gone, and the thirsty or hungry
    for uid, c in pairs(d.cells) do
        if type(c) == 'table' then
            local u = df.unit.find(tonumber(uid))
            if not u or dead(u) or (not o.release_only and not want[uid] and not stays(c, u)) then
                if free(uid, c, u, dry) ~= false then
                    if not dry then d.cells[uid] = nil end
                    table.insert(out.released, u and name_of(u) or uid)
                else                                       -- (0.118) not out: said so, and fed as one kept
                    out.error = 'the door of ' .. (u and name_of(u) or uid) .. '\'s cell will not be unlocked: kept, and tried again'
                    if u and not dead(u) and let_out(uid, c, u, t, dry, memo) then table.insert(out.out, name_of(u)) end
                end
            elseif let_out(uid, c, u, t, dry, memo) then
                table.insert(out.out, name_of(u))
            end
        end
    end
    if not o.release_only then
        local taken = taken_zones(d)
        for uid in pairs(want) do
            local u = df.unit.find(tonumber(uid))
            if u and not dead(u) then
                local vamp = LURKERS and foodless(u)               -- (0.112)
                local done = vamp and behind_rock(uid, u, d, t, dry, out)
                -- (0.115) one berserk who hungered behind his wall stays there, fed as any berserk (ai-feat-weres): no room for him
                if not done and mood_name(u) == 'Berserk' and d.cells[uid] and d.cells[uid].kind == 'vault' then done = cell_shut(d.cells[uid], u) ~= false end
                if vamp and not done then no_cell(uid, u, d, t, dry, out) end
                if done then goto next_one end
                local c = d.cells[uid]
                local z = c and c.zone and zone_by_id(c.zone)
                -- (0.105.97) the cell's pile made, and a locked cell opened for the haulers when it runs low
                local why = (c and urgent_now(c, u, t)) or (urg[uid] and 'brain') or nil
                if why then table.insert(out.urgent, {name = name_of(u), why = why}) end
                local lk = z and c and larder_check(uid, c, z, t, dry, memo, u)
                if lk == 'wait' or (lk == 'open' and dry) then table.insert(out.stocking, name_of(u)) end
                -- (0.118) no door to lock: another room, if one with a door is free (0.118w: also once he counts as locked in)
                if z and c and not vamp and c.kind ~= 'vault' and next(zone_doors(z)) == nil and cell_room(u.pos, taken, true) then z = nil end
                if z and c and not dry and leaks(uid, c, u, d, t) and other_room(uid, u, d, t, taken) then
                    d.tried[uid] = type(d.tried[uid]) == 'table' and d.tried[uid] or {}
                    d.tried[uid][tostring(c.zone)] = t
                    out.not_shut, z = c.slippery and 'its door does not hold him' or WALKS_OUT, nil
                end
                local placed, old = false, HOLD and SURE and c or nil      -- (0.119 n5: from one room to the next: no new days of waiting)
                if not z then
                    local kind
                    -- (0.118) its room gone, or no good: its doors, burrow and piles given back (the new room took the old one's pile for its own)
                    if c and c.kind ~= 'vault' and not dry then
                        if free(uid, c, u, false) == false then goto next_one end
                        d.cells[uid] = nil
                    end
                    local not_these = SURE and not vamp and not_for(uid, d, t, taken) or taken
                    if vamp then
                        not_these = {}
                        for id in pairs(taken) do not_these[id] = true end
                        for id in pairs(d.tried[uid] or {}) do not_these[tonumber(id) or id] = true end
                    end
                    z, kind = cell_room(u.pos, not_these, true)                 -- (0.118: a room with a door first, for a murderer too)
                    if not z and not (mood_name(u) == 'Berserk' or vamp) then z, kind = cell_room(u.pos, not_these) end
                    if not z and vamp then d.tried[uid] = nil end                -- all of them tried: from the first again, next time
                    if not z then
                        out.error = 'no jail zone or free bedroom for a cell' .. (foodless(u) and ' (with a door, and empty)' or '')
                    elseif not dry then
                        local okb, eb = pcall(function()
                            local b = burrow_named(CELL_PREFIX .. uid, true)
                            dfhack.burrows.clearTiles(b)
                            for y = z.y1, z.y2 do
                                for x = z.x1, z.x2 do
                                    if in_zone(z, x, y, z.z) then dfhack.burrows.setAssignedTile(b, xyz2pos(x, y, z.z), true) end
                                end
                            end
                            dfhack.burrows.setAssignedUnit(b, u, true)
                        end)
                        if okb then
                            d.cells[uid] = {zone = z.id, kind = kind, tick = t, wait = t, doors = {},
                                            urgent_brain = urg[uid] and t or nil}
                            if old then
                                local n = d.cells[uid]
                                n.was_in, n.slips, n.slip, n.since = old.was_in, old.slips, old.slip, old.since or old.tick
                            end
                            taken[z.id] = true
                        else
                            out.error = 'the cell\'s burrow could not be made: ' .. tostring(eb):sub(1, 100)
                            z = nil
                        end
                    end
                    if z then table.insert(out.placed, name_of(u)) end
                    -- (0.119) one not calm is taken in now, not at the next ask
                    placed, c = true, d.cells[uid]
                    why = c and urgent_now(c, u, t) or nil
                end
                if z and c and not c.locked and (not placed or SURE and (why or HOLD and c.was_in) and not vamp and not dry) then
                    local th, hu = need(u)
                    -- (0.105.94) back once under the levels that let them out:
                    -- the timers only fall by drinking and eating. Live 23 Nov,
                    -- B: Led Siguntat drank just after she was let out, her
                    -- thirst passed 3000 again before a cycle saw it, and she
                    -- stayed out ten days ("waiting" 60 times an hour)
                    if SURE and c.out and why and not dry and not foodless(u) then      -- (0.119) not calm now: taken back at once, his thirst set back in there
                        assign(uid, u, true)
                        c.out = nil
                    end
                    if c.out and (th >= THIRST_OUT or hu >= HUNGER_OUT) then
                        table.insert(out.waiting, name_of(u))        -- still out to eat and drink
                    elseif c.out then
                        if not dry then assign(uid, u, true); c.out, c.vain, c.ask_at = nil, nil, nil end
                        table.insert(out.waiting, name_of(u))        -- back to the cell
                    elseif restocking(c, t, dry, memo, u) then
                        table.insert(out.stocking, name_of(u))       -- (0.105.97) the doors open for the haulers
                    elseif in_zone(z, u.pos.x, u.pos.y, u.pos.z) and not other_in_zone(z, u.id) then
                        if dry or lock_in(c, z, t, memo) then table.insert(out.locked, name_of(u))
                        else
                            in_vain(c, t, true, memo)
                            out.move_error = c.move_error
                            table.insert(out.waiting, name_of(u))
                        end
                    else
                        local ours = SURE and not dry and not foodless(u)
                        local came, lasting = false, nil
                        if ours then came, lasting = bring_in(c, u, z, t, memo) end
                        if came and lock_in(c, z, t, memo) then
                            c.restock_end = t                    -- (the haulers had their days: not opened again at the next ask)
                            table.insert(out.locked, name_of(u))
                            goto kept_in
                        end
                        if ours then in_vain(c, t, lasting, memo); out.move_error = c.move_error end
                        if LURKERS and foodless(u) and not dry then out.move_error = move_in(u, z) end
                        table.insert(out.waiting, name_of(u))
                        ::kept_in::
                    end
                end
                -- (0.105.97) a killer with a cell is in no other burrow, squad
                -- or military office (B, 23 Nov): each cycle, as other rules
                -- (or the player) may have put them back
                if z and (dry or d.cells[uid]) then
                    local okk, kept = pcall(keep_apart, u, burrow_named(CELL_PREFIX .. uid, false), dry)
                    if okk and kept then table.insert(out.apart, kept) end
                end
                ::next_one::
            end
        end
    end
    if not dry then save(d) end
    if #out.urgent == 0 then out.urgent = nil end
    local any = #out.placed + #out.locked + #out.released + #out.waiting + #out.out + #out.stocking + #out.apart
    if any == 0 and not out.error then
        return {ok = false, rejected = true, nothing_to_do = true, error = 'every cell is as it should be'}
    end
    if out.error and #out.placed + #out.locked == 0 and #out.waiting + #out.stocking == 0 then out.ok = false end
    return out
end

-- (0.109) A berserk dwarf is killed, not kept (ai-berserk): out of the cell he was given
-- under the old rule, its doors open for the soldiers. true when he had one.
function let_berserk_go(u)
    local d, uid = state(), tostring(u.id)
    local c = d.cells[uid]
    if type(c) ~= 'table' or stays(c, u) then return false end
    if free(uid, c, u, false) ~= false then d.cells[uid] = nil end
    save(d)
    return true
end

-- (0.107.1) A dwarf gone berserk put into a cell now (ai-feat-safety, when no were
-- vault was free): no burrow leads the insane, so the cell above waited for them for
-- ever. The room is one with a door and nobody in it; the move is DFHack's teleport,
-- as the moon cells'; the doors are locked by cell() once they stand in it. The other
-- cells' list goes along whole (one left out is let go). true, or nil and why not.
function hold_mad(u)
    if mood_name(u) ~= 'Berserk' or dead(u) then return nil, 'not berserk' end
    local okc, bound = pcall(function() return u.flags1.caged or u.flags1.chained end)
    if not okc or bound then return nil, 'caged or chained' end
    local uid = tostring(u.id)
    local function ask()
        local ids = {u.id}
        for id in pairs(state().cells) do if id ~= uid then table.insert(ids, tonumber(id)) end end
        local r = cell({units = ids, urgent = {u.id}, keep_urgent = true}, false)          -- (0.118: the others' own word stands)
        local c = state().cells[uid]
        return c, c and c.zone and zone_by_id(c.zone), r
    end
    local d = state()
    local c = d.cells[uid]
    local z = c and c.zone and zone_by_id(c.zone)
    if z and c.locked then
        if in_zone(z, u.pos.x, u.pos.y, u.pos.z) then return true end
        c.locked = false                                   -- got out: in again
        save(d)
    end
    if not z then
        local r
        c, z, r = ask()
        if not z then return nil, r and r.error or 'no cell' end
    end
    if not in_zone(z, u.pos.x, u.pos.y, u.pos.z) then
        if other_in_zone(z, u.id) then return nil, 'someone else in the cell' end
        local spot = reqscript('ai-threats').cell_spot(z)
        if not spot then return nil, 'no floor in the cell to stand on' end
        pcall(function() reqscript('makeown').remove_from_conflict(u) end)
        pcall(function() reqscript('ai-util').drop_job(u, true) end)
        local ok, done = pcall(dfhack.units.teleport, u, spot)
        if not ok or done == false then return nil, 'the move was refused' end
        pcall(function() reqscript('ai-threats').drop_path(u) end)
    end
    c = ask()
    if c and c.locked then return true end
    return nil, 'in the cell, its doors not locked yet'
end

-- --- the report --------------------------------------------------------------

function report()
    local t = now_tick()
    local d = state()
    local mem = members()
    local kills, scanned = killings(mem, t)
    for uid, c in pairs(d.cells) do                            -- (0.119) before anything below lets out, feeds or sends
        local k = kills[tonumber(uid)]
        if type(c) == 'table' and k and k.people and k.last then c.killed_at = k.last end
    end
    local crime = crimes(mem)
    local out = {list = {}, cells = {}, scanned = scanned}
    local memo = {}             -- (0.105.97) each cell's pile read once
    local seen = {}
    -- (0.105.98) each cell's pile known by its name too, and its settings put
    -- right with the report: the brain asks for the cell action only while a
    -- cell needs something (a locked, stocked cell is left alone), and the
    -- report runs each cycle
    for uid, c in pairs(d.cells) do
        if type(c) == 'table' and c.pile then
            c.pile_name = c.pile_name or (LARDER_PREFIX .. uid)
            pcall(function() larder_keep_right(c, larder_pile(c), false) end)
            pcall(function() larder_barrels(larder_pile(c)) end)   -- (item 5)
            pcall(larder_meals_right, c)                           -- (0.109.2)
        end
    end
    local ids = {}
    for id in pairs(mem) do table.insert(ids, id) end
    table.sort(ids)
    for _, id in ipairs(ids) do
        local u = mem[id]
        local tags = curse_tags(u)
        local kind = curse_kind(u, tags)
        local k, cr = kills[id], crime[id]
        local conf = confidence(kind, k, cr)
        -- (item21) the law that beat a convict to death: a row (weak), so its office can go to a calm dwarf
        if not conf and k and (k.punished or 0) >= LAW_PUNISHED and law(u) then conf = 'weak' end
        if conf then
            local key = tostring(id)
            local s = type(d.seen[key]) == 'table' and d.seen[key] or {tick = t}
            s.confidence = conf
            seen[key] = s
            local tl = {}
            for tag in pairs(tags) do table.insert(tl, tag) end
            table.sort(tl)
            local row = {id = id, name = name_of(u), kind = kind or 'killer', confidence = conf,
                         citizen = citizen(u) or nil, resident = (not citizen(u) and resident(u)) or nil,
                         tags = #tl > 0 and tl or nil, seen_ticks = t - (tonumber(s.tick) or t),
                         berserk = mood_name(u) == 'Berserk' or nil, changed = changed(u) or nil}
            if k then
                row.kills, row.brawls, row.lawful, row.drained = k.kills, k.brawls, k.lawful, k.drained or nil
                row.victims, row.causes = k.victims, k.causes
                row.people, row.last_ago = k.people, k.last and t - k.last
                if (k.punished or 0) > 0 then row.punished = k.punished end
            end
            if cr then row.crimes = cr end
            pcall(function() if dfhack.units.isAdult(u) == false then row.child = true end end)
            pcall(function()                      -- (0.111) a vampire in office, or one sent off in vain, is for a cell
                if row.kind ~= 'vampire' then return end
                local L = reqscript('ai-lurkers')
                row.office, row.kept = L.office(u) or nil, L.kept(id) or nil
                row.hungered = L.hungered(id) or nil                -- (0.115)
            end)
            pcall(function() row.stress = dfhack.units.getStressCategory(u) end)   -- (0.105.112)
            pcall(function() if u.military.squad_id ~= -1 then row.squad_id = u.military.squad_id end end)
            if law(u) then
                row.law, row.law_codes = true, law_codes(u)
                -- (0.105.99) killings outside a lawful punishment (fights): at
                -- LAW_KILLS the office may go to a calmer dwarf (ai-nobles-swap)
                row.law_kills = k and (k.kills + k.brawls) or 0
                if row.law_kills >= LAW_KILLS and row.kind == 'killer' then row.law_killer = true end
                -- (item21) B and D, 25 Nov: four convicts strangled in DF's beatings by the guard
                if (row.punished or 0) >= LAW_PUNISHED and row.kind == 'killer' then row.law_killer = true end
            end
            s.law_killer = row.law_killer
            s.exempt = (row.child or (row.law and row.kind == 'killer')) or nil   -- (0.105.97) held_ids: never held
            pcall(function() row.x, row.y, row.z = u.pos.x, u.pos.y, u.pos.z end)
            local c = d.cells[key]
            if type(c) == 'table' then
                row.cell = {locked = c.locked or nil, out = c.out and true or nil, kind = c.kind}
                pcall(function() larder_row(row.cell, c, memo, u) end)     -- (0.105.97)
            end
            table.insert(out.list, row)
        end
    end
    -- the surest first (a vampire never pushed off the list by brawlers), then the most killings
    local RANK = {certain = 0, strong = 1, weak = 2}
    table.sort(out.list, function(a, b)
        if RANK[a.confidence] ~= RANK[b.confidence] then return RANK[a.confidence] < RANK[b.confidence] end
        if (a.kills or 0) ~= (b.kills or 0) then return (a.kills or 0) > (b.kills or 0) end
        return a.id < b.id
    end)
    out.total = #out.list
    for i = #out.list, 1, -1 do                                -- (0.118) never one in a cell: off the list he read as let go of
        if #out.list <= MAX_ROWS then break end
        if not out.list[i].cell then table.remove(out.list, i) end
    end
    d.seen = seen          -- the ones no longer suspected are forgotten
    -- the let-outs run with the report too (a halted brain never shuts a dwarf in to die)
    for uid, c in pairs(d.cells) do
        if type(c) == 'table' then
            local u = df.unit.find(tonumber(uid))
            if u and not dead(u) then
                if c.pile then pcall(larder_meal_track, c, t, memo) end      -- (item 5)
                if c.locked and not foodless(u) and mood_name(u) ~= 'Berserk' then pcall(cell_stock, c, t, memo) end        -- (0.119 n5)
                let_out(uid, c, u, t, false, memo)
                pcall(fed_loose, uid, c, u, t, memo)                          -- (0.119)
                pcall(feed_open, c, u, t, memo)
            end
            local crow = {unit_id = tonumber(uid), locked = c.locked or nil, out = c.out and true or nil,
                          kind = c.kind, days = c.tick and (t - c.tick) // DAY or nil, since_days = c.since and (t - c.since) // DAY or nil}
            if u and not dead(u) then
                crow.urgent = urgent_of(u)    -- (0.105.114) the unit's own, live
                pcall(new_doors, c, u)
                pcall(function() crow.shut, crow.why = cell_shut(c, u) end)              -- (0.112)
                crow.relocked = c.relocked
                crow.slips, crow.slip, crow.slippery = c.slips, c.slip, c.slippery           -- (0.119 n5)
                crow.idle, crow.move_error = idle(c, u, t, memo) or nil, c.move_error  -- (0.119)
                pcall(function() crow.stress = dfhack.units.getStressCategory(u) end)     -- (0.118y) no row in the list once the killing is old
                if no_door(c) and not (LURKERS and foodless(u)) then       -- (0.118w) the brain asks for the move; (0.118y) also while he is out of it
                    pcall(function() crow.door_free = cell_room(u.pos, taken_zones(d), true) ~= nil or nil end)
                end
                pcall(function() crow.leaks = leaks(uid, c, u, d, t) and other_room(uid, u, d, t, taken_zones(d)) ~= nil or nil end)      -- (0.119)
            end
            pcall(function() larder_row(crow, c, memo, (u and not dead(u)) and u or nil) end)                 -- (0.105.97)
            table.insert(out.cells, crow)
        end
    end
    out.rooms = count_rooms(taken_zones(d))
    out.hold_off = SURE and not HOLD or nil
    out.sure_off = not SURE or nil                       -- (0.119) the brain puts it right where its own switch says otherwise
    pcall(function() out.leaving = reqscript('ai-lurkers').leaving(name_of) end)      -- (0.111) sent away and still here
    pcall(function() out.sent = reqscript('ai-lurkers').tally() end)                    -- (0.113) and how many ever went
    save(d)
    return out
end
