-- ai-carry (0.109.2): the goods DF has promised to a location and nobody carries there.
--
-- DF makes one job for each thing a hospital, tavern, temple or library wants (StoreItemInLocation) and counts the thing
-- at once: `count_powder` 750 of 750 in fort A from 255 to 257 with 0 of its 5 bags in the hospital (night of 24 Dec),
-- and every new tavern's 15 goods "there" the day its 15 jobs began to wait. The jobs are sound (B's plaster came in
-- after two years); they were done only while nearly nothing else waited to be hauled (B, winter 250: 2 jobs in all),
-- never beside the 50-180 a grown fort always has. An artifact given to a display waits the same way (PutItemOnDisplay).
--
--   section carry        {waiting, by = {what = n}, show, held, fresh_show, away, tried, came, gone, plain, plain_came}
--       by               powder, soap, thread, cloth, splints, crutches, buckets (a hospital's), goblets, instruments,
--                        library, other: waiting, with nobody on them
--       held             asked for in the last HOLD_DAYS and still waiting; fresh_show: displays' jobs not asked for yet
--       away             waiting where no citizen could walk, or suspended, at the last call (for HOLD_DAYS): not asked
--                        for, so no reason to call again (one artifact behind a shut gate was: twice a day for good)
--       tried / came / gone      jobs seen marked "do now" by us; those of them whose thing then lay elsewhere; those
--                        ended with the thing where it was. plain / plain_came: ended without the mark, and moved.
--                        Since the script was loaded: whether the mark helps at all is read from these
--   action carry_first   up to CARRY_MAX of them before other work (ai-feat-donow, class stores): those asked for lately
--                        keep their place, then the hospital's, the displays', the taverns' and temples'. The library's
--                        have a call of their own (ai-paper library_first). Only what a citizen can walk to.
--   loose_instruments    (0.109.5) hand-held instruments that lie in the fort and belong to no location yet
--@module = true

--   (0.111) shop         {waiting, held, came, gone}: haul jobs for things that lie in a workshop. carry_first{shops = true}
--                        asks for those too, last, up to SHOP_MAX in all. Fort B, 25 Dec: 296 finished goods in the shops,
--                        25 tiles free, some 25 jobs at a time: DF drops one untaken after 1,000 ticks and makes it again
--   (0.116) shop.meals   {waiting, held}: cooked meals lain MEAL_DAYS in a workshop, nobody on their haul job. carry_first{meals =
--                        true} asks for the longest lain, MEALS_MAX of them, in the class `food`. The new forts of 25 and 26
--                        Dec lost whole stacks 16 to 18 days after they were cooked (a stew of 15 rotten in the kitchen's middle)
CARRY_MAX, SHOP_MAX, MEALS_MAX, MEAL_DAYS, LAIN_GAP = 3, 6, 2, 2, 8
HOLD_DAYS = 7
DAY = 1200
HOSPITAL = {'powder', 'thread', 'cloth', 'splints', 'crutches', 'soap', 'buckets'}
ASKED = ASKED or {}         -- job id -> {n = times asked for, at = when last begun}, since the script was loaded
AWAY = AWAY or {ids = {}}   -- job id -> true: those the last call at `at` had to leave out
AWAY_MEALS = AWAY_MEALS or {ids = {}}   -- the same of the meals' call, by the meal's item id (its job gets a new number every day)
LAST_MEALS = LAST_MEALS or false        -- (0.116e) the last call was the meals' (the others' turn comes before their next)
LAIN = LAIN or {}           -- a meal's item id -> {from, last}: looks at which it waited in a workshop (its job is made anew every 1,000 ticks)
SEEN = SEEN or {}           -- job id -> {item, x, y, z, mark}
TALLY = TALLY or {tried = 0, came = 0, gone = 0, plain = 0, plain_came = 0}

local U = reqscript('ai-util')

local RANK = {show = 8, goblets = 9, instruments = 9, shop = 20}
local STORE = {StoreItemInStockpile = true, StoreItemInBin = true, StoreItemInBarrel = true}

local function in_shop(it)
    local ok, yes = pcall(function()
        local b = dfhack.items.getHolderBuilding(it)
        return b ~= nil and b:getType() == df.building_type.Workshop
    end)
    return ok and yes == true
end
for i, k in ipairs(HOSPITAL) do RANK[k] = i end

KINDS = {SPLINT = 'splints', CRUTCH = 'crutches', BUCKET = 'buckets', THREAD = 'thread', CLOTH = 'cloth', BAR = 'soap',
         POWDER_MISC = 'powder', BAG = 'powder', BOX = 'powder', GOBLET = 'goblets', INSTRUMENT = 'instruments',
         BOOK = 'library', SHEET = 'library'}
LIBRARY_TOOLS = {ITEM_TOOL_QUIRE = true, ITEM_TOOL_SCROLL = true, ITEM_TOOL_CODEX = true}

function what_of(it)
    local k = df.item_type[it:getType()]
    if k == 'TOOL' and it.subtype and LIBRARY_TOOLS[it.subtype.id] then return 'library' end
    return KINDS[k] or 'other'
end

-- another save's job numbers mean nothing here (ai-feat-built, on_load and on_unload)
function forget()
    ASKED, SEEN, TALLY = {}, {}, {tried = 0, came = 0, gone = 0, plain = 0, plain_came = 0}
    AWAY, AWAY_MEALS, LAIN, LAST_MEALS = {ids = {}}, {ids = {}}, {}, false
end

-- {{j, id, what, item, x, y, z}}: every such job, taken ones with `taken`
function jobs()
    local out, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        local t = j and df.job_type[j.job_type]
        if t == 'StoreItemInLocation' or t == 'PutItemOnDisplay' then
            pcall(function()
                local it = j.items[0].item
                local x, y, z = dfhack.items.getPosition(it)
                table.insert(out, {j = j, id = j.id, item = it.id, x = x, y = y, z = z,
                                   what = t == 'PutItemOnDisplay' and 'show' or what_of(it),
                                   taken = dfhack.job.getWorker(j) ~= nil or nil})
            end)
        end
        if STORE[t] then
            pcall(function()
                local it = j.items[0].item
                if not in_shop(it) then return end
                local x, y, z = dfhack.items.getPosition(it)
                table.insert(out, {j = j, id = j.id, item = it.id, x = x, y = y, z = z, what = 'shop',
                                   meal = df.item_type[it:getType()] == 'FOOD' or nil,
                                   taken = dfhack.job.getWorker(j) ~= nil or nil})
            end)
        end
        link = link.next
    end
    return out
end

local function mark(e)
    if not e.mark then e.mark = true; if not e.shop then TALLY.tried = TALLY.tried + 1 end end
end

local function moved(e)
    local it = df.item.find(e.item)
    if not it then return false end
    local x, y, z = dfhack.items.getPosition(it)
    return x ~= nil and (x ~= e.x or y ~= e.y or z ~= e.z)
end

-- What became of the jobs of the last look. A taken job keeps the place its thing was first seen at.
local function follow(list)
    local now = {}
    for _, r in ipairs(list) do
        local e = SEEN[r.id] or {item = r.item, x = r.x, y = r.y, z = r.z, shop = r.what == 'shop' or nil}
        if r.j.flags.do_now and ASKED[r.id] then mark(e) end
        now[r.id] = e
    end
    for id, e in pairs(SEEN) do
        if not now[id] then
            local ok, came = pcall(moved, e)
            came = ok and came
            if e.shop then             -- (a count of their own: DF drops these by itself, and that says nothing of a hospital's)
                if e.mark then
                    local k = came and 'shop_came' or 'shop_gone'
                    TALLY[k] = (TALLY[k] or 0) + 1
                end
            elseif e.mark then
                local k = came and 'came' or 'gone'
                TALLY[k] = TALLY[k] + 1
            else
                TALLY.plain = TALLY.plain + 1
                if came then TALLY.plain_came = TALLY.plain_came + 1 end
            end
            ASKED[id] = nil
        end
    end
    SEEN = now
end

local function young(id, t)
    local a = ASKED[id]
    return a and t >= a.at and t - a.at < HOLD_DAYS * DAY or false
end

-- How long each cooked meal has waited in its workshop; one not seen there for 8 days was carried off or is gone
-- (a grown fort's whole report comes every 4 days or so).
local function lie(list, t)
    for _, r in ipairs(list) do
        if r.meal then
            local e = LAIN[r.item]
            if not e or t < e.last or t - e.last > LAIN_GAP * DAY then e = {from = t}; LAIN[r.item] = e end
            e.last = t
        end
    end
    for id, e in pairs(LAIN) do if t < e.last or t - e.last > LAIN_GAP * DAY then LAIN[id] = nil end end
end

local function stale_meal(r, t)
    local e = r.meal and LAIN[r.item]
    return e and t - e.from >= MEAL_DAYS * DAY or false
end

function report()
    local list, t = jobs(), U.abs_tick()
    follow(list)
    lie(list, t)
    local out = {waiting = 0, by = {}, show = 0, held = 0, fresh_show = 0, away = 0, shop = {waiting = 0, held = 0, meals = {waiting = 0, held = 0, last = LAST_MEALS or nil}}}
    local function fresh(a) return a.at and t >= a.at and t - a.at < HOLD_DAYS * DAY and a.ids or {} end
    local away, away_meals = fresh(AWAY), fresh(AWAY_MEALS)
    for _, r in ipairs(list) do
        if r.what == 'shop' then
            if not r.taken and not away[r.id] then
                out.shop.waiting = out.shop.waiting + 1
                if young(r.id, t) then out.shop.held = out.shop.held + 1 end
                if stale_meal(r, t) and not away_meals[r.item] then
                    out.shop.meals.waiting = out.shop.meals.waiting + 1
                    if young(r.id, t) then out.shop.meals.held = out.shop.meals.held + 1 end
                end
            end
        elseif not r.taken then
            out.waiting = out.waiting + 1
            if away[r.id] then out.away = out.away + 1 end
            if r.what == 'show' then
                out.show = out.show + 1
                if not ASKED[r.id] and not away[r.id] then out.fresh_show = out.fresh_show + 1 end
            else out.by[r.what] = (out.by[r.what] or 0) + 1 end
            if young(r.id, t) then out.held = out.held + 1 end
        end
    end
    for k, v in pairs(TALLY) do
        if k:find('^shop_') then out.shop[k:sub(6)] = v else out[k] = v end
    end
    if next(out.by) == nil then out.by = nil end          -- (an empty table reaches Python as a list)
    return out
end

function carry_first(a)
    local t, list, away, away_meals = U.abs_tick(), {}, {}, {}
    local okg, groups = pcall(function() return reqscript('ai-builder').citizen_groups() end)
    okg = okg and type(groups) == 'table' and next(groups) ~= nil      -- (nobody's place could be read: nothing is out of reach)
    for _, r in ipairs(jobs()) do
        local rank = RANK[r.what]
        local want
        if a.meals == true then want = stale_meal(r, t)
        else want = (r.what ~= 'shop' or a.shops == true) and (r.what == 'shop' or a.goods ~= false) end
        if rank and not r.taken and want then
            local ok, there = pcall(function()
                return not r.j.flags.suspend and (not okg or groups[dfhack.maps.getWalkableGroup(xyz2pos(r.x, r.y, r.z))] ~= nil)
            end)
            if not (ok and there) then away[r.id], away_meals[r.item] = true, true
            else
                r.rank, r.n, r.young = rank, (ASKED[r.id] or {n = 0}).n, young(r.id, t)
                table.insert(list, r)
            end
        end
    end
    if not a.dry_run then      -- (the meals' call looks at no others)
        LAST_MEALS = a.meals == true
        if a.meals == true then AWAY_MEALS = {at = t, ids = away_meals} else AWAY = {at = t, ids = away} end
    end
    if #list == 0 then return {ok = false, rejected = true, error = 'nothing within reach waits to be carried to a location or a display'} end
    table.sort(list, function(p, q)
        if a.meals == true then
            local pf, qf = LAIN[p.item].from, LAIN[q.item].from
            if pf ~= qf then return pf < qf end
            return p.id < q.id
        end
        -- a display's job is the shortest-lived: DF drops an untaken one and makes it again
        local ps, qs = p.what == 'show' and p.n == 0, q.what == 'show' and q.n == 0
        if ps ~= qs then return ps end
        if (p.what == 'shop') ~= (q.what == 'shop') then return q.what == 'shop' end
        if p.young ~= q.young then return p.young end
        if p.n ~= q.n then return p.n < q.n end
        if p.rank ~= q.rank then return p.rank < q.rank end
        return p.id < q.id
    end)
    local take, names = {}, {}
    for i = 1, math.min(#list, a.meals == true and MEALS_MAX or a.shops == true and SHOP_MAX or CARRY_MAX) do take[i], names[i] = list[i].j, list[i].meal and a.meals and 'meal' or list[i].what end
    local D, dry = reqscript('ai-feat-donow'), a.dry_run == true or nil
    local r
    if a.meals == true then r = D.want('food', take, {dry = dry})       -- (not whole: the kitchen's own jobs stand there too)
    else r = D.want('stores', take, {whole = true, dry = dry}) end
    if not a.dry_run then
        for i = 1, #take do
            local e = list[i]
            if not e.young then ASKED[e.id] = {n = e.n + 1, at = t} end
            if e.j.flags.do_now then              -- (now: it may be done before the next report)
                SEEN[e.id] = SEEN[e.id] or {item = e.item, x = e.x, y = e.y, z = e.z, shop = e.what == 'shop' or nil}
                mark(SEEN[e.id])
            end
        end
    end
    return {ok = true, dry_run = a.dry_run or nil, asked = #take, what = names, first = r.first, waiting = r.waiting, left = #list - #take}
end

-- (0.109.5) Hand-held instruments made, within a citizen's walk and in no location's keeping: not in a chest or any
-- other building, not promised (a StoreItemInLocation job: DF counts those as there), not lying in a location's zone
-- (played and put down: `zones` are the locations' zone buildings). Fort A's temples read 0 of 5 for five years with
-- some 280 of these in the fort, and one more order of 5 went out each month. nil: the game can't say.
function loose_instruments(zones)
    local ok, n = pcall(function()
        local bound = {}
        for _, r in ipairs(jobs()) do if r.what ~= 'show' then bound[r.item] = true end end
        local okg, groups = pcall(function() return reqscript('ai-builder').citizen_groups() end)
        groups = okg and type(groups) == 'table' and next(groups) ~= nil and groups or nil
        local n = 0
        for _, it in ipairs(df.global.world.items.other.INSTRUMENT) do
            local okp, placed = pcall(function() return it.subtype.flags.PLACED_AS_BUILDING end)
            if not bound[it.id] and not (okp and placed) and U.item_free(it, {in_job = true})
                    and not dfhack.items.getHolderBuilding(it) then
                local x, y, z = dfhack.items.getPosition(it)
                local inside = false
                for _, b in ipairs(x and zones or {}) do
                    if z == b.z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 then inside = true end
                end
                if x and not inside and (not groups or groups[dfhack.maps.getWalkableGroup(xyz2pos(x, y, z))]) then n = n + 1 end
            end
        end
        return n
    end)
    return ok and n or nil
end
