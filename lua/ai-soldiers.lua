-- ai-soldiers (0.111; packages 1.7, 6.2, 1.8): what the soldiers carry to drink, how many of a squad train at a
-- time, what each of them does just now, and clothes for the men sent home. Brain: planner_squad_life.
--
--   drink(a)     {drink = true|false}: the AI's squads fill their flasks with any drink, not with water alone (false:
--                those this file changed carry water again)
--   share(a)     {squad_id, train = n}: n of the squad follow the month's order to train, the others live and work in
--                uniform; full = true: all of them again
--   clothes(a)   {units = {ids}}: a man just sent home who wears no shoes, trousers or shirt owns a free one; no units (0.118):
--                any citizen in no squad who wears none. One who has his own put away is made to look for it (TOLD_TICKS)
--   bare_row(out, u, has)  (0.118) who goes bare, for the clothing census: out.civil, out.squad by kind; out.own: civilians who own such
--                a piece in their walk and don't wear it; (0.119) out.ask: those clothes() can do something for now; out.told: told
--                lately to look for their own; out.none: nothing for them lies in reach (out.who: six of these by name, and why)
--   report()     the section `soldiers` (reads only)
--@module = true

local U = reqscript('ai-util')

DRINK_KEY = 'ai-overseer/squad-drink'       -- squad id (text) -> true: carried water till this file changed it
SHARE_KEY = 'ai-overseer/squad-share'       -- squad id (text) -> how many train
-- df-structures squad_water_level_type (53.17): NoWater 0, Water 1, AnyDrink 2. DFHack's makeSquad sets Water.
WATER, ANY_DRINK = 1, 2
MONTH = 33600

local function mil() return reqscript('ai-military') end
local function no(why) return {ok = false, rejected = true, error = why} end
local function int(v) return type(v) == 'number' and math.floor(v) == v and v or nil end

-- the squads in the AI's uniform: {squad id, squad}
local function ours()
    local out, fort = {}, U.fort_entity()
    local names = mil().ai_uniforms()
    for _, sid in ipairs(fort and fort.squads or {}) do
        local sq = names[tostring(sid)] and df.squad.find(sid)
        if sq then table.insert(out, {id = sid, sq = sq}) end
    end
    return out
end

-- supplies.carry_water: nil where it can't be read
function water_of(sq)
    local ok, v = pcall(function() return sq.supplies.carry_water end)
    if ok and type(v) == 'string' then v = ({NoWater = 0, Water = 1, AnyDrink = 2})[v] end
    return ok and int(v) or nil
end

-- soldiers sent to hold a place carry something (the shelter's and the station's orders): what was put right, or nil
function carry_some(sq)
    local done
    pcall(function() if water_of(sq) == 0 then sq.supplies.carry_water = WATER; done = 'water' end end)
    pcall(function()
        if sq.supplies.carry_food == 0 then sq.supplies.carry_food = 2; done = done and (done .. ', food') or 'food' end
    end)
    return done
end

function drink(a)
    if type(a.drink) ~= 'boolean' then return no('squad_drink needs drink: true or false') end
    local marks, n = U.site_get(DRINK_KEY, {}), 0
    for _, r in ipairs(ours()) do
        local k, w = tostring(r.id), water_of(r.sq)
        -- a squad set to carry nothing, or put back on water by the player after this file's change, stays so
        if a.drink and w == WATER and not marks[k] or not a.drink and marks[k] and w == ANY_DRINK then
            if not a.dry_run then
                local ok = pcall(function() r.sq.supplies.carry_water = a.drink and ANY_DRINK or WATER end)
                if not ok or water_of(r.sq) ~= (a.drink and ANY_DRINK or WATER) then
                    return {ok = false, error = 'the game kept what the squad carries'}
                end
                marks[k] = a.drink or nil
            end
            n = n + 1
        end
    end
    if n == 0 then return no(a.drink and 'no squad of the AI\'s carries water alone' or 'no squad to put back on water') end
    if a.dry_run then return {ok = true, dry_run = true, squads = n} end
    if not a.drink then marks = {} end
    U.site_put(DRINK_KEY, marks)
    return {ok = true, squads = n}
end

-- the orders to train in the routine named "Constant training": all twelve months'
local function train_orders(sq)
    local out = {}
    for i, r in ipairs(df.global.plotinfo.alerts.routines) do
        if tostring(r.name):lower():find('constant', 1, true) then
            local rt = sq.schedule.routine[i]
            for m = 0, 11 do
                for _, so in ipairs(rt.month[m].orders) do
                    if so.order:getType() == df.squad_order_type.TRAIN then table.insert(out, so) end
                end
            end
        end
    end
    return out
end

function share(a)
    local sq = int(a.squad_id) and mil().fort_squad(a.squad_id)
    if not sq then return no('no such squad in this fort') end
    if not mil().ai_uniforms()[tostring(sq.id)] then return no('not a squad in the AI\'s uniform: left alone') end
    local size, k, marks = #sq.positions, tostring(sq.id), U.site_get(SHARE_KEY, {})
    local n = a.full == true and size or int(a.train)
    if not n or n < 3 and n ~= size or n > size then return no('squad_share needs train: 3 to the squad\'s size, or full') end
    local ok, list = pcall(train_orders, sq)
    if not ok then return {ok = false, error = 'the squad\'s schedule can\'t be read'} end
    if #list == 0 then return no('no order to train in its schedule') end
    local change = false
    if a.full == true and marks[k] then                -- (0.117) a month the player set is his; the others are given back all the same
        local own = {}
        for _, so in ipairs(list) do if so.min_count == marks[k] or so.min_count >= size then table.insert(own, so) end end
        list = own
    end
    for _, so in ipairs(list) do
        if so.min_count ~= n then
            -- the player's own number is his: only DF's (all of them) or this file's is changed
            if so.min_count < size and so.min_count ~= marks[k] then return no('the player set how many of it train') end
            change = true
        end
    end
    if not change then return no('so many of it train already') end
    if a.dry_run then return {ok = true, dry_run = true, train = n} end
    for _, so in ipairs(list) do so.min_count = n end
    marks[k] = n < size and n or nil
    U.site_put(SHARE_KEY, marks)
    return {ok = true, squad_id = sq.id, train = n, months = #list}
end

-- (0.117, ai-feat-way_back) all of every squad train again; one whose number is the player's by now, or that is gone, is forgotten
function share_over(dry)
    local marks, last = U.site_get(SHARE_KEY, {}), {ok = true}
    for k in pairs(dry and {} or marks) do
        local r = share({squad_id = tonumber(k), full = true})
        if r.ok or r.rejected then marks[k] = nil else last = r end
    end
    if not dry then U.site_put(SHARE_KEY, marks) end
    return last
end

-- --- clothes for the men sent home ----------------------------------------------------------------

local PARTS = {'SHOES', 'PANTS', 'ARMOR'}
local WORD = {SHOES = 'shoes', PANTS = 'legs', ARMOR = 'body'}
TOLD_TICKS, GIVE_MAX = 7 * 1200, 12
TOLD = TOLD or {}           -- unit id -> when he was last made to look for his own clothes, since the script was loaded

-- DF's SHOES are socks too, and nobody walks in those (0.118: a man in socks was given no shoes, or socks for shoes)
local function sock(it)
    local ok, id = pcall(function() return it.subtype.id end)
    return ok and id == 'ITEM_SHOES_SOCKS'
end

-- lies where he can fetch it
local function his_reach(it, group)
    if not group then return true end
    local ok, yes = pcall(function()
        if it.flags.forbid or it.flags.dump or it.flags.in_job then return false end
        local x, y, z = dfhack.items.getPosition(it)
        local g = x and dfhack.maps.getWalkableGroup(xyz2pos(x, y, z))
        return g == group or g == 0 and dfhack.items.getHolderBuilding(it) ~= nil      -- (his own cabinet stands on a blocked tile)
    end)
    return ok and yes == true
end

-- how many of the kind he wears, or owns where he can fetch it (group), and one of them (9: it can't be read); how many he wears
local function has(u, kind, group)
    local seen, n, one, worn = {}, 0, nil, 0
    local function count(it)
        if it and not seen[it.id] and df.item_type[it:getType()] == kind and not sock(it) then seen[it.id], n, one = true, n + 1, it end
    end
    local ok = pcall(function()
        for _, inv in ipairs(u.inventory) do if inv.mode == df.inv_item_role_type.Worn then count(inv.item) end end
        worn = n
        for _, id in ipairs(u.owned_items) do
            local it = df.item.find(id)
            if it and (it.wear or 0) < 2 and his_reach(it, group) then count(it) end
        end
    end)
    return ok and n or 9, one, ok and worn or 9
end

local function walk_of(u)
    local x, y, z = dfhack.units.getPosition(u)
    return x and dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0
end

-- on the floor, or in a bin that stands there (`in_inventory` is set on a binned thing too)
local function lies_free(it)
    if it.flags.on_ground then return not it.flags.in_inventory end
    local ok, yes = pcall(function()
        local c = dfhack.items.getContainer(it)
        local f = c and df.item_type[c:getType()] == 'BIN' and c.flags
        return f and f.on_ground and not (f.forbid or f.dump or f.trader or f.in_job or f.hostile)
    end)
    return ok and yes or false
end

-- `mate`: the shoe it must match
local function free_piece(kind, u, group, taken, mate)
    for _, it in ipairs(df.global.world.items.other[kind]) do
        local f = it.flags
        if not (taken[it.id] or f.forbid or f.dump or f.owned or f.trader or f.in_job or f.in_building
                or f.removed or f.garbage_collect or f.hostile or f.artifact) and (it.wear or 0) == 0
                and (not mate or it:getSubtype() == mate:getSubtype()) and lies_free(it)
                and not dfhack.items.isSquadEquipment(it) and it.maker_race == u.race and not sock(it) then
            local cloth = pcall(function() assert(not (it.subtype.armorlevel > 0)) end)        -- no soldier's armour
            local x, y, z = dfhack.items.getPosition(it)
            if cloth and x and dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) == group then return it end
        end
    end
end

-- was he made to look for his own a short while ago?
local function told_lately(id, now)
    local at = TOLD[id]
    return at and now >= at and now - at < TOLD_TICKS or false
end

-- (0.119) why clothes() has nothing for him. The Monastery, 28 Dec: one went bare from 20 Obsidian 251 to the end beside up to 33
-- free pieces a kind, 16 asks of 16 refused, and no line said who or why.
local function why_none(u, group)
    if u.flags1.caged then return 'in a cage' end
    if u.flags1.chained then return 'on a chain' end
    if group == 0 then return 'where nobody can walk to' end
    if u.race ~= df.global.plotinfo.race_id then
        local ok, name = pcall(function() return df.creature_raw.find(u.race).name[0] end)
        return ('a %s: no clothes of that make lie free'):format(ok and tostring(name) or 'dweller of another race')
    end
    return 'nothing free lies where he can walk'
end

function bare_row(out, u, wears)
    local civil = u.military.squad_id == -1
    local row, own, group = civil and out.civil or out.squad, false, nil
    local gives = false
    for _, kind in ipairs(PARTS) do
        if not wears[kind] then
            row[WORD[kind]] = (row[WORD[kind]] or 0) + 1
            if civil then
                group = group or walk_of(u)
                local n = group > 0 and (has(u, kind, group)) or 0
                own = own or n > 0
                gives = gives or group > 0 and n == 0 and free_piece(kind, u, group, {}) ~= nil
            end
        end
    end
    if own then out.own = out.own + 1 end
    if not civil or group == nil then return end
    if gives or own and not told_lately(u.id, U.abs_tick and U.abs_tick() or 0) then out.ask = (out.ask or 0) + 1
    elseif own then out.told = (out.told or 0) + 1
    else
        out.none = (out.none or 0) + 1
        out.who = out.who or {}
        if #out.who < 6 then
            local okn, name = pcall(U.name_of_raw, u, dfhack.df2utf)
            local okw, why = pcall(why_none, u, group)
            table.insert(out.who, {id = u.id, name = okn and name or nil, why = okw and why or nil})
        end
    end
end

-- DF makes his list of what to put on anew (as ai-gear-far does for the soldiers)
local function look_again(u) return (pcall(function() u.uniform.pickup_flags.update = true end)) end

-- everybody in no squad (0.118): the men sent home, and whoever came or lost his clothes since
local function civilians()
    local ids = {}
    for _, u in ipairs(U.report_citizens(true)) do
        local ok, yes = pcall(function() return u.military.squad_id == -1 and not dfhack.units.isBaby(u) end)
        if ok and yes then table.insert(ids, u.id) end
    end
    return ids
end

function clothes(a)
    local taken, out, told, now = {}, {}, 0, U.abs_tick and U.abs_tick() or 0
    for _, id in ipairs(type(a.units) == 'table' and a.units or civilians()) do
        local u = int(id) and df.unit.find(id)
        if u and dfhack.units.isCitizen(u) and u.military.squad_id == -1 and #out < GIVE_MAX then
            local group = walk_of(u)
            local got, puts = false, false
            for _, kind in ipairs(PARTS) do
                local n, mate, worn = has(u, kind, group > 0 and group or nil)
                if worn == 0 and n > 0 and n < 9 then puts = true end
                for _ = n + 1, group > 0 and (kind == 'SHOES' and 2 or 1) or 0 do      -- a shoe is for one foot
                    local it = free_piece(kind, u, group, taken, mate)
                    if not it then break end
                    mate = it
                    taken[it.id] = true
                    local ok, r = true, true
                    if not a.dry_run then ok, r = pcall(dfhack.items.setOwner, it, u) end
                    if ok and r ~= false then got = true; table.insert(out, {unit_id = u.id, item_id = it.id, kind = kind}) end
                end
            end
            puts = puts and not told_lately(u.id, now)
            if got or puts then
                local looks = a.dry_run or look_again(u)
                if looks and not a.dry_run then TOLD[u.id] = now end
                if puts and looks then told = told + 1 end
            end
        end
    end
    if #out == 0 and told == 0 then return no('none of them lacks a piece that lies free') end
    return {ok = true, dry_run = a.dry_run or nil, given = out, told = told}
end

-- --- what they do now --------------------------------------------------------------------------------

-- 'work' (a civil job), 'live' (eat, drink, sleep, dress, tidy), 'drill', 'company' (tavern, temple, talk), 'idle'
function doing(u, idx)
    local j = u.job.current_job
    if j then
        local ok, c = pcall(function() return df.job_type.attrs[j.job_type].type end)
        if ok and type(c) == 'number' then c = df.job_type_class[c] end
        return (c == 'LifeSupport' or c == 'TidyUp' or c == 'Leisure') and 'live' or 'work'
    end
    if idx.units[u.id] then return 'drill' end
    local ok, busy = pcall(function()
        for _, id in ipairs(u.social_activities) do if idx.acts[id] then return 'drill' end end
        return #u.social_activities > 0 and 'company' or nil
    end)
    return ok and busy or 'idle'
end

-- the month's order to train: how many follow it, and the places DF put on it (nil: no such order now)
function month_train(sq)
    local ok, n, on = pcall(function()
        local mo = sq.schedule.routine[sq.cur_routine_idx].month[df.global.cur_year_tick // MONTH]
        for i, so in ipairs(mo.orders) do
            if so.order:getType() == df.squad_order_type.TRAIN then
                local c = 0
                for _, p in ipairs(mo.order_assignments) do if p.assigned_order_idx == i then c = c + 1 end end
                return so.min_count, c
            end
        end
    end)
    if ok then return n, on end
end

function report()
    local fort, out = U.fort_entity(), {squads = {}, doing = {}}
    if not fort then return out end
    local names, drinks, shares = mil().ai_uniforms(), U.site_get(DRINK_KEY, {}), U.site_get(SHARE_KEY, {})
    local oki, idx = pcall(function() return reqscript('ai-fights').training_index() end)
    if not oki or type(idx) ~= 'table' then idx = {acts = {}, units = {}} end
    local routines = df.global.plotinfo.alerts.routines
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        if sq then
            local n, on = month_train(sq)
            local k = tostring(sid)
            table.insert(out.squads, {id = sid, water = water_of(sq), ai = names[k] and true or nil, drink = drinks[k] and true or nil,
                                      share = shares[k], train = n, on_order = on})
            local okr, name = pcall(function() return tostring(routines[sq.cur_routine_idx].name):lower() end)
            local state = #sq.orders > 0 and 'order' or n and 'training' or okr and name == 'ready' and 'ready' or 'off'
            local row = out.doing[state] or {n = 0}
            for _, pos in ipairs(sq.positions) do
                local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
                local u = hf and df.unit.find(hf.unit_id)
                if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) then
                    local okd, d = pcall(doing, u, idx)
                    d = okd and d or 'unread'
                    row.n, row[d] = row.n + 1, (row[d] or 0) + 1
                end
            end
            if row.n > 0 then out.doing[state] = row end
        end
    end
    return out
end
