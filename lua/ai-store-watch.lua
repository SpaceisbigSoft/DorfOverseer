-- ai-store-watch (0.114): what comes into the stores the AI keeps for bad days, and what goes out of them, and why.
--
-- The fourth game's refuge (25 Dec, 0.112) lost 42 drinks between two game days, and 59 meals in under one, far more than
-- those inside eat and drink; and nobody could tell whether any load the AI had ordered there ever came. Here:
--   a load   followed from its order (ai-defence-audit FILL) to the pile, or to where it went instead, and why
--   a day    of each pile: what it began with, what came (ordered, by DF's own hauling, by the bench's hand), what went
--            (by the job that took it; to which pile; by whom). Start + came - out = now, always
-- Watched: the refuge's two piles and the cells' ones, by name. Reads only, but (0.115) it has a free
-- hauler given each load of the refuge's (ai-defence-audit hand_out). Read each BEAT ticks: a
-- barrel carried off is some hundred ticks in somebody's hands, so the job that took it is seen; `unseen` counts the
-- units nobody was seen taking (put down as drunk or eaten all the same). The hospital has no pile of the AI's own: it
-- uses the nearest of the fort's; what DF promised it is followed in ai-carry.
--
--   ordered(b, it, job, kind, units)  a load begun                hand(it)  the bench is about to put this down by hand
--   look()                            one reading; false: nothing to watch
--   report()                          {{pile, id, kind, have, heading, in_hand, other, today, last, total}}
--       today, last, total            {day, start, came = {ordered, own, hand}, out = {why = units}, alarm (units gone while
--                                     the alarm was up), unseen, to = {pile = units}, by = {name = units}, asked, arrived,
--                                     lost = {why = loads}, back (units carried to the very pile that still had their
--                                     barrel on its list when they came: DF takes its barrels home)}
--       other                         what else lies on its tiles: {n, kinds = {BARREL = n (empty ones)}}
--       (0.115) total, today and last also: given (loads the AI gave to a dwarf), taken (loads DF's own board gave out), posted
--                                     (loads ever seen on the board: posting_index), so which way a load came by is told
--       last_came                     {way = 'given' | 'taken', by, ticks (from the hand to the pile), units, tick}
--       fates                         the last FATES loads that were in a hand and did not come: {way, by, tick, ticks, flags (the
--                                     job's, the tick before), held (in his hands then), x, y, z (where the load was), said (DF's own
--                                     cancellation), why, how (the way he was sent), near, off (how near he came to the thing; how far
--                                     from its place in the pile he was at the end; tiles + levels), goal (his path's)}. Looked at each tick while a load is in hand
--   keeper()                          a function(item): true when it stands in one of these stores (the trade leaves it)
--@ module = true

KEY = 'ai-overseer/store-watch'
DAY = 1200
BEAT = 50
CLAIM_MAP_ON = true
SAVE_GAP = 300
UNTAKEN = 900                  -- a load nobody took for so long: DF drops such a job after some 1,000 ticks
NAMES = {'^AI refuge ', '^AI cell '}
ROWS_MAX, WHO_MAX = 8, 6
FATES = 4
HANDS_ALL = 4                  -- loads in hands at once
-- the job that has the thing: what became of it
WHY = {Eat = 'eaten', Drink = 'drunk', DrinkItem = 'drunk', FillWaterskin = 'flasks', FillWaterskinItem = 'flasks',
       GetProvisions = 'provisions', PrepareMeal = 'kitchen', BringItemToShop = 'kitchen', BringItemToDepot = 'trade', TradeAtDepot = 'trade',
       StoreItemInStockpile = 'pile', StoreItemInBarrel = 'pile', StoreItemInBin = 'pile', StoreItemInVehicle = 'pile',
       StoreItemInLocation = 'location', GiveWater = 'patients', GiveFood = 'patients', GiveWaterPet = 'patients', GiveFoodPet = 'patients',
       DumpItem = 'dump'}
CARRIED = {pile = true, trade = true, kitchen = true, location = true, dump = true}      -- whoever carries it off is named
USED = {DRINK = 'drunk', FOOD = 'eaten'}

local function U() return reqscript('ai-util') end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
local function add(t, k, n) t[k] = (t[k] or 0) + (n or 1) end

-- == The game (tests replace these) ==

GAME = GAME or {}
function GAME.tick() return U().abs_tick() end
function GAME.alarm() return try(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end) == true end
function GAME.load() local d = U().site_get(KEY, {}); return type(d) == 'table' and d or {} end
function GAME.save(d) U().site_put(KEY, d) end
function GAME.piles()
    local out = {}
    for _, b in ipairs(df.global.world.buildings.other.STOCKPILE) do
        local name = tostring(b.name or '')
        for _, p in ipairs(NAMES) do if name:find(p) then table.insert(out, {id = b.id, name = name, b = b}) break end end
    end
    return out
end
local function pile_at(x, y, z)
    local b = x and dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    return b and df.building_type[b:getType()] == 'Stockpile' and b or nil
end
local function pile_name(b)
    local n = tostring(b.name or '')
    return n ~= '' and n or ('stockpile at x%d y%d z%d'):format(b.x1, b.y1, b.z)
end
local function who(u) return u and U().name_of(u, dfhack.df2utf) or nil end
-- the job a thing (or what it lies in) is in: {id, type, by, to, to_id (the pile it goes to)}
local function job_of(it, box)
    for _, o in ipairs({it, box}) do
        if o.flags.in_job then
            local ref = dfhack.items.getSpecificRef(o, df.specific_ref_type.JOB)
            local j = ref and ref.data.job
            if j then
                local u = dfhack.job.getWorker(j)
                local out = {id = j.id, type = df.job_type[j.job_type], by = who(u), by_id = u and u.id or nil}
                if WHY[out.type] == 'pile' then
                    local b = try(pile_at, j.pos.x, j.pos.y, j.pos.z)
                    if b then out.to, out.to_id = pile_name(b), b.id end
                end
                return out
            end
        end
    end
end
-- (0.115) an ordered load's own job, as it is this tick; nil when the thing is in no such job any more
function GAME.trace(id, jid)
    local it = df.item.find(id)
    local ref = it and it.flags.in_job and dfhack.items.getSpecificRef(it, df.specific_ref_type.JOB)
    local j = ref and ref.data.job
    if not j or tostring(j.id) ~= jid then return nil end
    local u, on = dfhack.job.getWorker(j), {}
    for k, v in pairs(j.flags) do if v == true then table.insert(on, tostring(k)) end end
    if try(function() return j.items[0].flags.is_fetching end) == true then table.insert(on, 'is_fetching') end
    table.sort(on)
    local x, y, z = dfhack.items.getPosition(it)
    local function off(p) return u and p.x and math.max(math.abs(u.pos.x - p.x), math.abs(u.pos.y - p.y)) + math.abs(u.pos.z - p.z) or nil end
    return {by = who(u), near = try(off, {x = x, y = y, z = z}), off = try(off, j.pos), goal = u and try(function() return df.unit_path_goal[u.path.goal] end),
            id = u and u.id, posted = (try(function() return j.posting_index end) or -1) >= 0, flags = table.concat(on, ' '),
            held = u ~= nil and dfhack.items.getHolderUnit(it) == u, x = x, y = y, z = z}
end
-- what DF said when `by` gave a job up, within a tick or two of `t`
function GAME.said(by, t)
    local first = tostring(by or ''):match('^%S+')
    local list = df.global.world.status.reports
    for i = #list - 1, math.max(0, #list - 40), -1 do
        local r = list[i]
        local at = r.year * 403200 + r.time
        if at < t - 2 then return nil end
        if r.type == df.announcement_type.CANCEL_JOB and at <= t + 2 then
            local s = dfhack.df2utf(r.text)
            if first and s:find(first, 1, true) == 1 then return s:sub(1, 120) end
        end
    end
end
-- {[job's id] = {id, name, way}} of those given one
function GAME.hands(rows, ways) return reqscript('ai-defence-audit').hand_out(rows, ways) end
-- (0.116) the refuge's links and loads put away while the alarm is up
function GAME.alarm_step(t, list) return reqscript('ai-refuge-alarm').step(t, list) end
function GAME.open_cells() return reqscript('ai-killers').open_piles() end
function GAME.danger() return reqscript('ai-killers').danger_piles() end
-- (0.119) our load, if the thing is in that very job still and it still goes to that pile: the job off, whoever has it. True when gone
function GAME.call_off(id, jid, pile)
    local it = df.item.find(id)
    local ref = it and it.flags.in_job and dfhack.items.getSpecificRef(it, df.specific_ref_type.JOB)
    local j = ref and ref.data.job
    if not j or tostring(j.id) ~= jid or df.job_type[j.job_type] ~= 'StoreItemInStockpile' then return false end
    local b = pile_at(j.pos.x, j.pos.y, j.pos.z)
    return b ~= nil and b.id == pile and dfhack.job.removeJob(j) == true
end
function GAME.tired(id) return reqscript('ai-defence-audit').tired(id) end
-- what lies in a pile: {rows = {{id, kind, n, box, job}}, ids = {[id] = true: things and what they lie in}, other}
function GAME.contents(b)
    local out = {rows = {}, ids = {}, other = {n = 0, kinds = {}}}
    for _, it in ipairs(dfhack.buildings.getStockpileContents(b)) do
        local some = false
        local function one(x, box)
            local kind = df.item_type[x:getType()]
            if USED[kind] then
                some = true
                if not x.flags.forbid then table.insert(out.rows, {id = x.id, kind = kind, n = x:getStackSize(), box = box and box.id, job = job_of(x, box)}) end
            end
        end
        out.ids[it.id] = true
        one(it)
        for _, c in ipairs(dfhack.items.getContainedItems(it)) do out.ids[c.id] = true; one(c, it) end
        if not some then out.other.n = out.other.n + 1; add(out.other.kinds, df.item_type[it:getType()]) end
    end
    return out
end
-- where a thing is now: nil when it is no more; {forbid, job, held (by), pile, pile_id, depot, group}
function GAME.where(id)
    local it = df.item.find(id)
    if not it or it.flags.removed or it.flags.garbage_collect then return nil end
    local box = dfhack.items.getContainer(it)
    local out = {forbid = it.flags.forbid or box ~= nil and box.flags.forbid or false, rotten = it.flags.rotten, job = job_of(it, box),
                 held = who(dfhack.items.getHolderUnit(it) or box and dfhack.items.getHolderUnit(box))}
    local x, y, z = dfhack.items.getPosition(it)
    if x then
        local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        local t = b and df.building_type[b:getType()]
        if t == 'Stockpile' then out.pile, out.pile_id = pile_name(b), b.id elseif t == 'TradeDepot' then out.depot = true end
        out.group = dfhack.maps.getWalkableGroup(xyz2pos(x, y, z))
    end
    return out
end
function GAME.group(b) return dfhack.maps.getWalkableGroup(xyz2pos(b.x1, b.y1, b.z)) end
-- the pile that keeps this barrel in its own list, wherever it stands (does DF bring it back there?)
function GAME.claim(id)
    for _, o in ipairs(df.global.world.buildings.other.STOCKPILE) do
        for _, c in ipairs(o.storage.container_item_id) do if c == id then return o.id end end
    end
end
local default_claim = GAME.claim

local function claim_map()
    local owners = {}
    for _, pile in ipairs(df.global.world.buildings.other.STOCKPILE) do
        local owner = pile.id
        if owner == nil then return nil end
        for _, id in ipairs(pile.storage.container_item_id) do
            if owners[id] == nil then owners[id] = owner end
        end
    end
    return owners
end

local function claim_in_look(id, claims)
    if not CLAIM_MAP_ON or GAME.claim ~= default_claim then return try(GAME.claim, id), claims end
    -- nil: no demand. true: one direct lookup. false: the map could not be read.
    if claims == nil then return try(GAME.claim, id), true end
    if claims == true then claims = try(claim_map) or false end
    if claims then return claims[id], claims end
    -- A direct lookup can still find a match before an unreadable pile.
    return try(GAME.claim, id), claims
end

-- == The books ==

S, HAND, DIRTY, SAVED = S or nil, HAND or {}, false, nil

local function books()
    if not S then
        S = GAME.load()
        S.piles, S.loads = type(S.piles) == 'table' and S.piles or {}, type(S.loads) == 'table' and S.loads or {}
        S.ways = type(S.ways) == 'table' and S.ways or {}      -- (0.116) {[way a hauler was sent] = {n = loads, came}}
    end
    return S
end
local function save(t, now)
    if DIRTY and (now or not SAVED or t < SAVED or t - SAVED >= SAVE_GAP) then GAME.save(books()); DIRTY, SAVED = false, t end
end

local function fresh(day, start)
    return {day = day, start = start, came = {}, out = {}, lost = {}, to = {}, by = {}, asked = 0, arrived = 0, alarm = 0, unseen = 0}
end
local function count(t, k) local n = 0 for _, v in pairs(t) do n = n + (k and v[k] or 1) end return n end
local function book_of(P, name, t)
    local id = tostring(P)
    local p = books().piles[id]
    if not p or p.name ~= name then
        p = {name = name, seen = {}, today = fresh(t // DAY, 0), total = fresh(nil, 0)}
        S.piles[id] = p
    end
    return p
end
-- another day than its book's: that one is closed, before anything is written on it
local function roll(p, t)
    if not p.at or p.at > t or p.today.day == t // DAY then return end
    p.last, p.today = p.today, fresh(t // DAY, p.have or 0)
    DIRTY = true
end
-- written on the day and on the whole
local function note(p, f) f(p.today); f(p.total) end
local function came(p, how, n) note(p, function(d) add(d.came, how, n) end) end
local function named(t, k, n)
    if k and (t[k] or count(t) < WHO_MAX) then add(t, k, n) elseif k then add(t, 'others', n) end
end
local function went(p, why, n, o, alarm)
    note(p, function(d)
        add(d.out, why, n)
        if alarm then d.alarm = d.alarm + n end
        if o.unseen then d.unseen = d.unseen + n end
        if o.back then add(d, 'back', n) end
        if CARRIED[why] then named(d.by, o.by, n); named(d.to, o.to, n) end
    end)
end

-- Why `n` units left the pile. was: the thing as last seen in it ({job}); w: where it is now (nil: no more); left: some
-- of it still lies there. Answers why, {by, to, unseen}
function why_gone(kind, was, w, left)
    local j = not left and w and w.job or was.job
    local why = j and WHY[j.type]
    if left then
        -- (it lies there still: a hauler who has come for the barrel took no drink out of it)
        if not why or CARRIED[why] and why ~= 'kitchen' then return USED[kind], {unseen = true} end
        return why, {by = j.by}
    end
    if not w then
        if not why or CARRIED[why] and why ~= 'kitchen' then return was.rotten and 'rotten' or USED[kind], {unseen = true} end
        return why, {by = j.by}
    end
    if w.job and why then return why, {by = j.by, to = j.to} end
    if w.job then return w.job.type, {by = w.job.by} end              -- (a job without a word here: DF's own name for it)
    if w.depot then return 'trade', {by = j and j.by} end
    if w.pile then return 'pile', {by = j and WHY[j.type] == 'pile' and j.by or nil, to = w.pile} end
    if w.forbid then return 'forbidden', {} end
    if w.rotten then return 'rotten', {} end
    if w.held then
        if why and not CARRIED[why] then return why, {by = w.held} end
        return USED[kind], {by = w.held, unseen = true}
    end
    return 'floor', {by = j and j.by}
end

-- == The loads ==

function ordered(b, it, job, kind, units)
    local t, w = GAME.tick(), try(GAME.where, it.id) or {}
    local p = book_of(b.id, tostring(b.name or ''), t)
    roll(p, t)
    books().loads[tostring(job.id)] = {it = it.id, p = b.id, k = kind, n = units, at = t, from = w.pile_id, claim = try(GAME.claim, it.id)}
    note(p, function(d) d.asked = d.asked + 1 end)
    DIRTY = true
    ensure()
end
function hand(it, how) HAND[tostring(it.id)] = how or 'hand' end      -- how: 'set' (0.119 n5: ai-cell-stock)

-- what became of a load whose job is no more and that is not in its pile. l: the load; w: where the thing is
function why_lost(l, w, now)
    if not w then return 'used up' end
    if w.job then
        local why = WHY[w.job.type]
        if why == 'drunk' or why == 'eaten' then return 'somebody hungry or thirsty' end
        if why == 'pile' then return w.job.to_id == l.p and 'hauled anew' or 'another pile' end
        return why or w.job.type
    end
    if w.forbid then return 'forbidden' end
    if l.back then return 'called back' end
    if w.pile_id and l.from and w.pile_id ~= l.from then return 'another pile' end
    if now.gone then return 'its pile is gone' end
    if now.group and w.group and w.group ~= now.group then return 'cut off' end
    if now.alarm or l.alarm then return 'alarm' end
    if l.hand or l.had then return 'dropped' end
    return now.tick - l.at >= UNTAKEN and 'nobody took it' or 'cancelled'
end

local function look_loads(t, alarm, now)
    local here, ids = {}, {}                       -- [pile's id][thing's id]: came as ordered
    for jid in pairs(books().loads) do table.insert(ids, jid) end
    for _, jid in ipairs(ids) do
        local l = S.loads[jid]
        local P = now[l.p]
        local p = S.piles[tostring(l.p)]
        if not p then S.loads[jid] = nil; DIRTY = true
        elseif P and P.has.ids[l.it] then
            note(p, function(d) d.arrived = d.arrived + 1 end)
            if l.hand then p.last_came = {way = l.given and 'given' or 'taken', how = l.way, by = l.hand, ticks = (l.off or t) - (l.since or l.at), units = l.n, tick = t} end
            if l.way and S.ways[l.way] then add(S.ways[l.way], 'came') end
            here[l.p] = here[l.p] or {}
            here[l.p][l.it] = true
            S.loads[jid] = nil
            DIRTY = true
        else
            local w = GAME.where(l.it)
            if w and w.job and tostring(w.job.id) == jid then
                local same = l.hand and (l.hand == w.job.by or l.given and l.given == w.job.by_id)
                if l.hand and not same then      -- (he is off it and the job stands: another gets it. 0.115: also when DF had given it, or another has it)
                    if l.given then try(GAME.tired, l.given) end
                    l.had, l.hand, l.given, l.since, l.way = l.hand, nil, nil, nil, nil
                    l.seen, l.near, l.said = nil, nil, nil           -- (how near he came is not the next one's)
                    DIRTY = true
                end
                if w.job.by and not l.hand then
                    l.hand, l.since = w.job.by, t
                    note(p, function(d) add(d, 'taken') end)
                    DIRTY = true
                end
                l.off = nil
                if not l.posted then
                    local s = try(GAME.trace, l.it, jid)
                    if s and s.posted then l.posted = true; note(p, function(d) add(d, 'posted') end); DIRTY = true end
                end
                if alarm then l.alarm = true end
            else
                local why = why_lost(l, w, {tick = t, alarm = alarm, gone = not P, group = P and try(GAME.group, P.b)})
                if why == 'hauled anew' then       -- (DF made its own job of it to the same pile: followed on)
                    S.loads[jid], S.loads[tostring(w.job.id)] = nil, l
                    l.own, l.given, l.way, l.off, l.seen, l.near = true, nil, nil, nil, nil, nil      -- (0.116: DF's load now, on its own board)
                    l.hand, l.since = w.job.by, w.job.by and t or nil
                    note(p, function(d) add(d, 'anew'); if l.hand then add(d, 'taken') end end)
                else
                    note(p, function(d) add(d.lost, why) end)
                    if l.hand then
                        local s = l.seen or {}
                        p.fates = p.fates or {}
                        table.insert(p.fates, 1, {way = l.given and 'given' or 'taken', by = l.hand, tick = l.off or t, ticks = (l.off or t) - (l.since or l.at), why = why,
                                                  flags = s.flags, held = s.held or nil, how = l.way, near = l.near, off = s.off, goal = s.goal, x = s.x, y = s.y, z = s.z, said = l.said})
                        p.fates[FATES + 1] = nil
                        if l.given and not l.back then try(GAME.tired, l.given) end
                    end
                    p.lost_last = {why = why, tick = t, units = l.n, by = l.hand, posted = l.posted, to = w and (w.job and w.job.to or w.pile_id ~= l.from and w.pile) or nil,
                                   claimed = w and l.claim ~= nil and (w.pile_id == l.claim or w.job and w.job.to_id == l.claim) or nil}
                    S.loads[jid] = nil
                end
                DIRTY = true
            end
        end
    end
    return here
end

-- (0.115) the refuge's loads nobody has: a free hauler each. Not under an alarm (he would be sent into the danger), and never into
-- a locked cell; (0.119) into one that stands open, yes: nobody else ever took a load for a cell (old fort A, 28 Dec 2026: 128 ordered of
-- each, none came, none ever on DF's job board, which takes no load we make)
local function give(t, now)
    local rows, busy, cells = {}, 0, nil
    local function open(P)
        if P.name:find('^AI refuge') then return true end
        cells = cells or try(GAME.open_cells) or {}
        return cells[P.id] == true
    end
    for jid, l in pairs(books().loads) do
        if l.hand then busy = busy + 1
        elseif not l.own and now[l.p] and open(now[l.p]) then table.insert(rows, {id = tonumber(jid), it = l.it}) end
    end
    local most = HANDS_ALL - busy
    if #rows == 0 or most <= 0 then return end
    table.sort(rows, function(a, b) return a.id < b.id end)
    for i = #rows, most + 1, -1 do rows[i] = nil end
    for id, u in pairs(try(GAME.hands, rows, S.ways) or {}) do
        local l = S.loads[tostring(id)]
        if l then
            l.given, l.hand, l.since, l.way, l.near = u.id, u.name, t, u.way, nil
            if u.way then S.ways[u.way] = S.ways[u.way] or {n = 0, came = 0}; add(S.ways[u.way], 'n') end
            note(S.piles[tostring(l.p)], function(d) add(d, 'given') end)
            DIRTY = true
        end
    end
end

-- each tick, while a load is in somebody's hand: what its job was the tick before it ended. False: none is
function trace()
    local t, any = GAME.tick(), false
    for jid, l in pairs(S and S.loads or {}) do
        if l.hand and not l.off then
            local s = try(GAME.trace, l.it, jid)
            if s then l.seen, any, l.near = s, true, s.near and math.min(l.near or s.near, s.near) or l.near else l.off, l.said = t, try(GAME.said, l.hand, t) end
        end
    end
    return any
end

-- == One reading ==

local function look_pile(P, t, alarm, here, claims)
    local p, first = book_of(P.id, P.name, t), false
    if not p.at or p.at > t then                    -- (new to the books, or an older save: from now on)
        if p.at then p.today, p.total = fresh(t // DAY, 0), fresh(nil, 0) end
        first, p.seen = true, {}
    end
    local seen, have = {}, 0
    for _, r in ipairs(P.has.rows) do
        have = have + r.n
        local id = tostring(r.id)
        local was = p.seen[id]                  -- c: another pile that had it on its own list of barrels when it came here
        local c = was and was.c
        if not was then
            c, claims = claim_in_look(r.box or r.id, claims)
            if c == P.id then c = nil end
        end
        seen[id] = {n = r.n, k = r.kind, b = r.box, c = c, job = r.job}
    end
    if first then
        p.today.start, p.total.start, p.today.day = have, have, t // DAY
    else
        local grew, less = 0, {}
        for id, r in pairs(seen) do
            local was = p.seen[id]
            if not was then
                local box = r.b and tostring(r.b)
                local how = (HAND[id] or box and HAND[box]) or here and (here[tonumber(id)] or r.b and here[r.b]) and 'ordered' or 'own'
                came(p, how, r.n)
                HAND[id] = nil
                DIRTY = true
            elseif r.n > was.n then grew = grew + r.n - was.n
            elseif r.n < was.n then
                table.insert(less, {n = was.n - r.n, k = r.k, was = {job = was.job or r.job}, left = true})
            end
        end
        for id, was in pairs(p.seen) do
            if not seen[id] then
                local w = GAME.where(tonumber(id))
                if w and w.pile_id == P.id then w.pile = nil end          -- (it lies there still: forbidden)
                table.insert(less, {n = was.n, k = was.k, was = was, w = w, lone = true})
            end
        end
        table.sort(less, function(a, b) return (a.lone and not a.w and 0 or 1) < (b.lone and not b.w and 0 or 1) end)
        for _, l in ipairs(less) do                 -- (stacks put together in the pile: one goes, the other grows)
            local same = math.min(grew, l.n)
            grew, l.n = grew - same, l.n - same
            if l.n > 0 then
                local why, o = why_gone(l.k, l.was, l.w, l.left)
                if why == 'pile' and l.was.c and (l.w.job and l.w.job.to_id or l.w.pile_id) == l.was.c then o.back = true end
                went(p, why, l.n, o, alarm)
                if l.w and why == 'pile' then p.out_last = {to = o.to, by = o.by, units = l.n, tick = t} end
                DIRTY = true
            end
        end
        if grew > 0 then came(p, 'own', grew); DIRTY = true end
    end
    p.seen, p.have, p.at = seen, have, t
    p.kind = P.has.rows[1] and P.has.rows[1].kind or p.kind
    p.other = P.has.other
    return claims
end

FAST = nil
local function follow()
    if FAST ~= nil and try(dfhack.timeout_active, FAST) ~= nil then return end
    local mine = WATCH
    local function tick()
        FAST = nil
        if mine ~= WATCH then return end
        local ok, more = (dfhack.ai_watched or pcall)(function() return trace() end, 'stores')
        if ok and more then FAST = dfhack.timeout(1, 'ticks', tick) end
    end
    tick()
end

-- (0.119) the loads on their way to a killer who is not calm any more
local function call_back(now)
    local cells
    for jid, l in pairs(books().loads) do
        local P = now[l.p]
        if P and not l.own and not l.back and P.name:find('^AI cell ') then
            cells = cells or try(GAME.danger) or {}
            if cells[P.id] and try(GAME.call_off, l.it, jid, P.id) then l.back, DIRTY = true, true end
        end
    end
end

function look()
    local t, alarm, now, list = GAME.tick(), GAME.alarm(), {}, GAME.piles()
    if #list == 0 and next(books().piles) == nil then return false end
    for _, P in ipairs(list) do P.has = GAME.contents(P.b); now[P.id] = P end
    try(GAME.alarm_step, t, list)                   -- (its loads cancelled by this are read as lost to the alarm below)
    call_back(now)
    for _, p in pairs(books().piles) do roll(p, t) end
    local here = look_loads(t, alarm, now)
    local claims
    for _, P in ipairs(list) do claims = look_pile(P, t, alarm, here[P.id], claims) end
    if not alarm then give(t, now) end
    follow()
    HAND = {}
    for id in pairs(S.piles) do if not now[tonumber(id)] then S.piles[id] = nil; DIRTY = true end end
    save(t)
    return #list > 0
end

-- == The watch ==

WATCH, TIMER, ERROR = WATCH or 0, TIMER or nil, nil
function ensure()
    if TIMER ~= nil and try(dfhack.timeout_active, TIMER) ~= nil then return end
    WATCH = WATCH + 1
    local mine = WATCH
    local function beat()
        if mine ~= WATCH then return end
        local ok, more = (dfhack.ai_watched or pcall)(function() return look() end, 'stores')
        ERROR = not ok and tostring(more):sub(1, 160) or nil
        TIMER = (not ok or more) and dfhack.timeout(BEAT, 'ticks', beat) or nil
    end
    beat()
end
function unload(forget)       -- forget: another map's books, never written into this one
    try(function() reqscript('ai-refuge-alarm').unload() end)
    if S and not forget then DIRTY = true; try(save, try(GAME.tick) or 0, true) end
    WATCH, TIMER, S, HAND, SAVED = WATCH + 1, nil, nil, {}, nil
    DIRTY = false
end

-- == What others read ==

local function told(d)
    if not d then return nil end
    local out = {}
    for k, v in pairs(d) do if type(v) ~= 'table' and v ~= 0 or type(v) == 'table' and next(v) ~= nil then out[k] = v end end
    out.start, out.asked = d.start, d.asked
    return out
end
function report()
    pcall(ensure)
    local out = {}
    for id, p in pairs(books().piles) do
        if p.at then
            local r = {pile = p.name, id = tonumber(id), kind = p.kind, have = p.have, other = p.other and p.other.n > 0 and p.other or nil,
                       today = told(p.today), last = told(p.last), total = told(p.total), lost_last = p.lost_last, out_last = p.out_last,
                       last_came = p.last_came, fates = p.fates and #p.fates > 0 and p.fates or nil}
            for _, l in pairs(S.loads) do
                if l.p == r.id then add(r, 'heading'); if l.hand then add(r, 'in_hand') end end
            end
            table.insert(out, r)
        end
    end
    table.sort(out, function(a, b)
        local ra, rb = a.pile:find('^AI refuge') ~= nil, b.pile:find('^AI refuge') ~= nil
        if ra ~= rb then return ra end
        return a.id < b.id
    end)
    for i = #out, ROWS_MAX + 1, -1 do out[i] = nil end
    return {rows = out, ways = S.ways and next(S.ways) and S.ways or nil, error = ERROR, alarm = try(function() return reqscript('ai-refuge-alarm').report() end)}
end

function keeper()
    local boxes = {}
    local list = try(GAME.piles)
    for _, P in ipairs(list or {}) do table.insert(boxes, P.b) end
    return function(it)
        if list and #boxes == 0 then return false end
        return not list or try(function()                -- (not read, or a thing whose place is not known: kept)
            local x, y, z = dfhack.items.getPosition(it)
            if not x then return true end
            for _, b in ipairs(boxes) do
                if x and z == b.z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 then return true end
            end
            return false
        end) ~= false
    end
end
