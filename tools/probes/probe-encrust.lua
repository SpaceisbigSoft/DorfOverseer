-- probe-encrust: does gem setting work, and what does its order look like? READ ONLY.
--
--     probe-encrust
--
-- 24 Dec: 66 orders to set gems, none "moved", all cancelled as stuck. The claim to test: the jewellers DID set them, and DF
-- never counts a decoration order down (its bug 10092). One JSON line:
--   set           finished goods in the fort with a gem setting made by a citizen past or present ({n, settings, by_gem, samples}).
--                 n > 0 with merchants' and visitors' goods left out settles it: the recipe works. `others`: the same made by strangers
--   orders        the encrust orders on the list: left/total, category flags, material, how many cut gems of it are free
--   jobs          the encrust jobs at the benches: worker, suspended, the two inputs they ask for
--   setters       free civilians with the labour ENCRUST_GEM; shops: the jewellers' profile
--   goods         improvable finished goods free for the job; words: DF's last lines on it
local json = require('json')
local function try(fn, ...) local r = table.pack(pcall(fn, ...)); if r[1] then return table.unpack(r, 2, r.n) end end
local function on(bits) local l = {}; for k, v in pairs(bits) do if v == true then l[#l + 1] = tostring(k) end end; table.sort(l); return table.concat(l, ' ') end
local out = {set = {n = 0, settings = 0, by_gem = {}, samples = {}}, others = 0, orders = {}, jobs = {}, shops = {}, goods = 0, setters = 0, words = {}}
local T = df.job_type.EncrustWithGems
local ours = {}
for _, u in ipairs(df.global.world.units.all) do
    if try(dfhack.units.isCitizen, u, true) or try(dfhack.units.isOwnGroup, u) then ours[u.hist_figure_id] = true end
end
local GOODS = {FIGURINE = 1, AMULET = 1, SCEPTER = 1, CROWN = 1, RING = 1, EARRING = 1, BRACELET = 1, GOBLET = 1, TOY = 1, INSTRUMENT = 1,
               FLASK = 1, TOTEM = 1, BACKPACK = 1, QUIVER = 1, BOX = 1, BAG = 1}
local function free(it)
    local f = it.flags
    return not (f.forbid or f.dump or f.in_job or f.trader or f.removed or f.garbage_collect or f.owned or f.in_building or f.construction or f.artifact)
end
local cut = {}
for _, it in ipairs(df.global.world.items.all) do
    local k = df.item_type[it:getType()]
    if k == 'SMALLGEM' and free(it) then
        local tok = dfhack.matinfo.decode(it):getToken()
        cut[tok] = (cut[tok] or 0) + it:getStackSize()
    end
    if GOODS[k] and free(it) then out.goods = out.goods + 1 end
    local imps = try(function() return it.improvements end)
    if imps and not it.flags.trader then
        local mine = false
        for _, im in ipairs(imps) do
            local mi = df.itemimprovement_coveredst:is_instance(im) and dfhack.matinfo.decode(im.mat_type, im.mat_index)
            if mi and mi.material.flags.IS_GEM then
                if ours[im.maker] then
                    mine = true
                    out.set.settings = out.set.settings + 1
                    out.set.by_gem[mi:getToken()] = (out.set.by_gem[mi:getToken()] or 0) + 1
                else out.others = out.others + 1 end
            end
        end
        if mine then
            out.set.n = out.set.n + 1
            if #out.set.samples < 8 then
                table.insert(out.set.samples, {id = it.id, kind = k, name = dfhack.df2utf(dfhack.items.getDescription(it, 0)):sub(1, 100), settings = #imps})
            end
        end
    end
end
for _, o in ipairs(df.global.world.manager_orders.all) do if o.job_type == T then
    local mi = dfhack.matinfo.decode(o.mat_type, o.mat_index)
    local tok = mi and mi:getToken()
    table.insert(out.orders, {id = o.id, left = o.amount_left, total = o.amount_total, category = try(on, o.specflag.encrust_flags), material = tok,
                              cut = tok and cut[tok] or 0, active = o.status.active, validated = o.status.validated})
end end
for _, b in ipairs(df.global.world.buildings.other.WORKSHOP_JEWELER) do
    table.insert(out.shops, {id = b.id, jobs = #b.jobs, permitted = #b.profile.permitted_workers, min = b.profile.min_level, max = b.profile.max_level,
                             piles = try(function() return #b.profile.links.take_from_pile end)})
    for _, j in ipairs(b.jobs) do if j.job_type == T then
        local w, asks = dfhack.job.getWorker(j), {}
        try(function()
            for _, q in ipairs(j.job_items.elements) do
                asks[#asks + 1] = {item = df.item_type[q.item_type], mat = q.mat_type .. ':' .. q.mat_index, n = q.quantity,
                                   flags = on(q.flags1) .. ' ' .. on(q.flags2) .. ' ' .. on(q.flags3)}
            end
        end)
        table.insert(out.jobs, {id = j.id, order = j.order_id, worker = w and w.id, suspended = j.flags.suspend, category = try(on, j.specflag.encrust_flags), asks = asks})
    end end
end
for _, u in ipairs(dfhack.units.getCitizens(true)) do
    if u.military.squad_id == -1 and u.status.labors.ENCRUST_GEM then out.setters = out.setters + 1 end
end
for _, r in ipairs(df.global.world.status.reports) do
    local t = dfhack.df2utf(r.text)
    if t:lower():find('encrust', 1, true) and #out.words < 40 then out.words[#out.words + 1] = t:sub(1, 160) end
end
out.cut = cut
print(json.encode(out))
