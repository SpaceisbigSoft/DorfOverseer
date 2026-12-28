-- ai-trade-feel (0.118, 4.2): what the peoples hold against the fort's trade, by DF's own record.
-- When a caravan has gone (home or not at all) DF writes one event in the world's history (history_event_merchantst): whose
-- it was, at which site, what its goods were worth as it came and as it left, and whether all of it died on the way
-- (vanished), it suffered (hardship), was robbed (seized) or left offended (DFHack 53.17, df.history_event.xml). The word a
-- people sends with its next caravan ("trade sentiments are terrible") falls by these and by a small gain; nothing read why.
-- report(): {civs = {[civ id] = {n, lost, hard, seized, offended, less, desire, visits, last = {year, from, to, desire}}}, done, since,
-- home_sites}.
-- (0.118y) desire: DF's own count of what a visit did to that people's wish to trade (the event's `trade_desire`, DFHack's
-- getHappinessModifier): 110 arrivals of 24 to 27 Dec fell by the years alone, whether we gave 0 or 15% over; nobody knows yet from
-- what gain on DF counts one. visits: the last VISITS of them, "253: 4013 to 4816 = 0".
-- The history is walked a slice a look, both ways from where the last look stood; the sums are kept in the save.
--@module = true

PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

KEY = 'ai-overseer/trade-record'
STEP = 3000            -- events a look, each way
BACK_MAX = 150000      -- events walked back in all
YEARS_MAX = 20         -- ...and years, where the fort's age can't be read
HOME_MAX, HOME_DAYS = 3, 28
VISITS = 8
FORM = 2               -- (0.118y) sums kept in a save by an older form are counted anew
FLAGS = {[0] = 'lost', [1] = 'hard', [2] = 'seized', [3] = 'offended'}     -- history_event_merchant_flags, in its order

local function floor_year()
    local now = df.global.cur_year
    local ok, age = pcall(function() return df.global.plotinfo.fortress_age * 10 // (336 * 1200) end)
    return now - (ok and age > 0 and age + 1 or YEARS_MAX)
end

-- DF's count of this visit, asked as DF asks it (the trader's civilisation, whose depot it was); nil: not read.
function desire(e)
    local ok, v = pcall(function() return e:getHappinessModifier(e.source, e.destination) end)
    return ok and tonumber(v) or nil
end

-- Pure: the visits' lines in the order of the events (the walk back meets the older ones last), the newest VISITS.
function keep_visit(c, e, d)
    local v = c.visits or {}
    c.visits = v
    local at = #v + 1
    while at > 1 and v[at - 1].id > e.id do at = at - 1 end
    table.insert(v, at, {id = e.id, t = ('%d: %d to %d = %s'):format(e.year, e.goods_value_initial, e.goods_value_end, d or '?')})
    while #v > VISITS do table.remove(v, 1) end
end

-- One of our caravans' events added to the sums; true if it was one.
function add(civs, e, site)
    if e.site ~= site then return false end
    local f, set = e.flags2, {}
    for i = 0, math.min(#f, 6) - 1 do set[i] = f[i] == true or f[i] == 1 end
    if set[5] then return false end                    -- a tribute's bearers, no merchants
    local k = tostring(e.source)
    local c = civs[k] or {n = 0}
    civs[k] = c
    c.n = c.n + 1
    for i, name in pairs(FLAGS) do if set[i] then c[name] = (c[name] or 0) + 1 end end
    local from, to = e.goods_value_initial, e.goods_value_end
    if not set[0] and from > 0 and to < from then c.less = (c.less or 0) + 1 end
    local d = desire(e)
    if d then c.desire = (c.desire or 0) + d end
    keep_visit(c, e, d)
    -- (0.118u) by the event's id: of two in one year the walk back met the older one last
    if not c.last or e.year > c.last.year or e.year == c.last.year and e.id > (c.last.id or -1) then c.last = {id = e.id, year = e.year, from = from, to = to, lost = set[0] or nil, desire = d} end
    return true
end

-- The first index whose event's id is over `id` (the list is in the order of the ids).
function after(ev, id)
    local a, b = 0, #ev
    while a < b do
        local m = (a + b) // 2
        if ev[m].id > id then b = m else a = m + 1 end
    end
    return a
end

-- Pure but for the list: one look's walk. k: {hi, lo, back, done, site, civs}, changed in place.
function walk(k, ev, site, oldest)
    local kind = df.history_event_merchantst
    if #ev == 0 then return k end
    if k.site ~= site or not k.hi or k.form ~= FORM then
        local top = ev[#ev - 1].id
        k.site, k.hi, k.lo, k.back, k.done, k.civs, k.since, k.form = site, top, top + 1, 0, false, {}, nil, FORM
    end
    -- (0.118u) the first year read stays: it moved for the days between the new year and the fort's own, and every people was told anew
    k.since = k.since or oldest
    oldest = k.since
    local i = after(ev, k.hi)
    for j = i, math.min(#ev, i + STEP) - 1 do
        local e = ev[j]
        if kind:is_instance(e) then add(k.civs, e, site) end
        k.hi = e.id
    end
    if k.done then return k end
    local top = after(ev, k.lo - 1) - 1
    for j = top, math.max(0, top - STEP + 1), -1 do
        local e = ev[j]
        if e.year >= 0 and e.year < oldest then k.done = true break end
        if kind:is_instance(e) then add(k.civs, e, site) end
        k.lo, k.back = e.id, k.back + 1
        if j == 0 then k.done = true end
    end
    if top < 0 or k.back >= BACK_MAX then k.done = true end
    return k
end

-- The nearest halls and towns of the fort's own civilisation on its landmass. The raids' list leaves them out (nobody
-- raids his own), so no messenger could ever be sent there.
KINDS = {Town = true, Hamlet = true, ForestRetreat = true, MountainHalls = true}
HOME = HOME or nil
function home_sites()
    local day = U.abs_tick() // U.TICKS_PER_DAY
    local M = reqscript('ai-missions')
    local civ, fort = df.global.plotinfo.civ_id, df.global.plotinfo.site_id
    if HOME and HOME.fort == fort and day >= HOME.day and day - HOME.day < HOME_DAYS then return HOME.rows end
    local fs = df.world_site.find(fort)
    local land, out = M.site_landmass(fs), {}
    for _, s in ipairs(df.global.world.world_data.sites) do
        if s.id ~= fort and KINDS[df.world_site_type[s.type] or ''] and not s.flag.HIDDEN and not s.flag.RUINED then
            local _, owner = M.site_owner(s)
            local l = owner == civ and M.site_landmass(s)
            if owner == civ and (l == nil or land == nil or l == land) then
                table.insert(out, {id = s.id, name = dfhack.translation.translateName(s.name, true), type = df.world_site_type[s.type],
                                   dist = math.max(math.abs(s.pos.x - fs.pos.x), math.abs(s.pos.y - fs.pos.y))})
            end
        end
    end
    table.sort(out, function(a, b) if a.dist ~= b.dist then return a.dist < b.dist end return a.id < b.id end)
    while #out > HOME_MAX do table.remove(out) end
    HOME = {fort = fort, day = day, rows = out}
    return out
end

function report()
    local site = df.global.plotinfo.site_id
    local k = U.site_get(KEY, {})
    local oldest = floor_year()
    walk(k, df.global.world.history.events, site, oldest)
    pcall(U.site_put, KEY, k, true)
    local out = {civs = k.civs, done = k.done, since = k.since}
    local ok, rows = pcall(home_sites)
    if ok and #rows > 0 then out.home_sites = rows elseif not ok then out.home_error = tostring(rows):sub(1, 120) end
    return out
end
