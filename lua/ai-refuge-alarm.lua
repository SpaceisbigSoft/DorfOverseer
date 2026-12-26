-- ai-refuge-alarm (0.116): the refuge's stores while the alarm is up.
--
-- (0.115) A refuge whose ordered loads never came is linked to four of the fort's own food piles, for two weeks at most
-- (ai-defence-audit FILL.open). Nothing took those links down when the alarm went up: DF went on wanting the refuge's piles filled
-- from piles all over the fort, and whoever walks there over the refuge's bridge keeps it from being raised (ai-defence-works
-- GAME.hold: one of ours about to step on it). The loads ordered by hand stood on too, and counted as "none came" when they ended.
-- That a dwarf kept to the shelter really walks out for such a load no game has shown (DF's wiki, Burrow: a job whose item lies
-- outside is cancelled, and taken again): links and loads are put away all the same, it costs nothing.
--
--   step(t, piles)    each look of ai-store-watch (50 ticks), before it reads the loads. piles {{id, name, b}}
--       the alarm goes up: every link into a refuge pile written down and taken off, its empty barrels asked for no more, and
--           each load on its way there that nobody has in his hands yet is cancelled (one carried already comes in).
--           The links stay on while they can't be written down: tried again at each look (`d.again`)
--       the alarm is down for HOLD ticks without a break: the links put back, from those piles that still stand.
--       The alarm can't be read: nothing is done.
--   may_link()        false from the alarm on until the links went back: nothing is linked anew meanwhile
--   alarm()           true, false, or nil when it can't be read
--   forget(b)         the fill took this pile's links off for good (it is full, or the fort needs its own)
--   bare(b)           true: nothing gives to it (links put away or lost)
--   called_off(b)     how many of its loads were cancelled so since the last asking: they are no loads that "came to nothing"
--   report()          {up, down = links put away now, calm = ticks, last = {tick, links, loads}, back = {tick, links}, error}
--@ module = true

KEY = 'ai-overseer/refuge-alarm'
HOLD = 1200                    -- the alarm of a flock of birds comes and goes within a day

local function U() return reqscript('ai-util') end
local function PL() return reqscript('ai-pile-links') end

GAME = GAME or {}
function GAME.alarm() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end
function GAME.on() return reqscript('ai-defence-audit').switch('refuge') == true end
function GAME.load() local d = U().site_get(KEY, {}); return type(d) == 'table' and d or {} end
-- keep: what it tells of is done already, a record that can't be written now goes with the next one (ai-util site_put)
function GAME.save(d, keep) return U().site_put(KEY, d, keep) == true end
function GAME.pile(id)
    local b = df.building.find(id)
    return b and b:getType() == df.building_type.Stockpile and b or nil
end
-- the ids of the piles it takes from
function GAME.from(b)
    local out = {}
    for i = 0, #b.links.take_from_pile - 1 do
        local s = b.links.take_from_pile[i]
        if s then table.insert(out, s.id) end
    end
    return out
end
-- the hauls to this pile that nobody has in his hands
function GAME.loads(b)
    local out, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        link = link.next
        if j and df.job_type[j.job_type] == 'StoreItemInStockpile' and j.pos.z == b.z and j.pos.x >= b.x1 and j.pos.x <= b.x2
                and j.pos.y >= b.y1 and j.pos.y <= b.y2 then
            local held = false
            for _, r in ipairs(j.items) do held = held or r.item ~= nil and dfhack.items.getHolderUnit(r.item) ~= nil end
            if not held then table.insert(out, j) end
        end
    end
    return out
end
function GAME.cancel(j) return dfhack.job.removeJob(j) ~= false end

S, ERROR = S or nil, ERROR or nil
local function books()
    if not S then
        S = GAME.load()
        S.down, S.off = type(S.down) == 'table' and S.down or {}, type(S.off) == 'table' and S.off or {}
    end
    return S
end
function unload() S, ERROR = nil, nil end

function alarm()
    local ok, v = pcall(GAME.alarm)
    if ok then return v == true end
end

local function rises(d, t, piles)
    local links, loads, first = 0, 0, not d.again
    d.again = nil
    for _, P in ipairs(piles) do
        if P.name:find('^AI refuge ') then
            local k = tostring(P.id)
            local from = GAME.from(P.b)
            if #from > 0 then
                d.down[k] = {from = from, barrels = P.b.storage.max_barrels}
                if GAME.save(d) then                        -- (written before they come off: a crash between leaves them known)
                    PL().unlink_pile(P.b)
                    P.b.storage.max_barrels = 0
                    links = links + #from
                else d.down[k], d.again = nil, true end
            end
            local jobs, n = first and GAME.loads(P.b) or {}, 0
            for _, j in ipairs(jobs) do if GAME.cancel(j) then n = n + 1 end end
            if n > 0 then d.off[k], loads = (d.off[k] or 0) + n, loads + n end
        end
    end
    -- (a second alarm within the hold adds to the first one's word)
    if links + loads > 0 or not d.last then d.last = {tick = t, links = links, loads = loads} end
end

local function back(d, t)
    local n = 0
    for k, r in pairs(d.down) do
        local b = GAME.pile(tonumber(k))
        if b and tostring(b.name or ''):find('^AI refuge ') and GAME.on() then
            local some = false
            for _, id in ipairs(r.from) do
                local s = GAME.pile(id)
                if s and s.settings.flags.food and PL().link_piles(s, b) then n, some = n + 1, true end
            end
            -- (none to link again: no barrels either, only empty ones would come; the fill sees it and orders by hand, FILL.unfed)
            if some and type(r.barrels) == 'number' then b.storage.max_barrels = r.barrels end
        end
    end
    if next(d.down) then d.back = {tick = t, links = n} end
    d.down = {}
end

function step(t, piles)
    local ok, err = pcall(function()
        local on = alarm()
        if on == nil then return end
        local d = books()
        if on then
            if d.up and not d.again then return end
            d.up, d.calm = true, nil
            GAME.save(d, true)
            rises(d, t, piles)
        elseif d.up then d.up, d.again, d.calm = nil, nil, t
        elseif d.calm then
            if d.calm > t then d.calm = t                   -- (an older save)
            elseif t - d.calm < HOLD then return
            else d.calm = nil; back(d, t) end
        else return end
        GAME.save(d, true)
    end)
    ERROR = not ok and tostring(err):sub(1, 160) or nil
end

function may_link()
    local d = books()
    return alarm() == false and not d.up and not d.calm
end
function forget(b)
    local d, k = books(), tostring(b.id)
    if d.down[k] then d.down[k] = nil; GAME.save(d, true) end
end
function bare(b) local ok, l = pcall(GAME.from, b); return ok and #l == 0 end
function called_off(b)
    local d, k = books(), tostring(b.id)
    local n = d.off[k] or 0
    if n > 0 then d.off[k] = nil; GAME.save(d, true) end
    return n
end

function report()
    local d, n = books(), 0
    for _, r in pairs(d.down) do n = n + #r.from end
    if not (d.last or d.up or ERROR) then return nil end
    return {up = d.up, down = n > 0 and n or nil, calm = d.calm and math.max(0, U().abs_tick() - d.calm) or nil, last = d.last, back = d.back, error = ERROR}
end
