-- probe-trade-desire.lua: what does DF count for and against the fort's trade?
-- READ-ONLY. It changes nothing in the game or the save: it asks DF's own events of the fort's years for their
-- `trade_desire` (DFHack's getHappinessModifier) and prints one JSON object.
--
-- Why (0.118y, 4.2): our own people's word on the fort falls to "terrible" by the sixth year, whether they go home with 2% or
-- 15% more than they brought. From what gain on does DF count one, and what else counts (an envoy, a liaison left unhappy)?
-- A people's caravans stand in `visits` (goods as it came, goods as it left, the count); every other kind of event
-- with a count that is not 0 stands in `others`. An old fort answers at once: load it, keep it paused.
--
--     dfhack-run lua -f probe-trade-desire.lua

local json = require('json')
local out = {probe = 'trade-desire', read_only = true, visits = {}, others = {}, sums = {}}
local p, ev = df.global.plotinfo, df.global.world.history.events
local years = p.fortress_age * 10 // (336 * 1200) + 1
local oldest = df.global.cur_year - years
local targets = {p.group_id, p.civ_id}
out.year, out.since, out.home_civ = df.global.cur_year, oldest, p.civ_id

-- whose caravans came
local civs = {[p.civ_id] = true}
local first = #ev
while first > 0 and (ev[first - 1].year < 0 or ev[first - 1].year >= oldest) do first = first - 1 end
for i = first, #ev - 1 do
    local e = ev[i]
    if df.history_event_merchantst:is_instance(e) and e.site == p.site_id then civs[e.source] = true end
end
local function count(e, civ)
    for _, t in ipairs(targets) do
        if t ~= civ then
            local ok, v = pcall(function() return e:getHappinessModifier(civ, t) end)
            if not ok then out.error = tostring(v):sub(1, 160) elseif v ~= 0 then return v, t end
        end
    end
    return 0
end
for i = first, #ev - 1 do
    local e = ev[i]
    local caravan = df.history_event_merchantst:is_instance(e) and e.site == p.site_id
    for civ in pairs(civs) do
        local v, to = count(e, civ)
        if v ~= 0 then out.sums[tostring(civ)] = (out.sums[tostring(civ)] or 0) + v end
        if caravan and e.source == civ then
            local f = {}
            for k = 0, math.min(#e.flags2, 6) - 1 do if e.flags2[k] == true or e.flags2[k] == 1 then table.insert(f, df.history_event_merchant_flags[k]) end end
            table.insert(out.visits, {civ = civ, year = e.year, from = e.goods_value_initial, to = e.goods_value_end, count = v, as = to,
                                      destination = e.destination, flags = f})
        elseif v ~= 0 and #out.others < 200 then
            table.insert(out.others, {kind = df.history_event_type[e:getType()], year = e.year, civ = civ, count = v, as = to})
        end
    end
end
out.events = #ev - first
print(json.encode(out))
