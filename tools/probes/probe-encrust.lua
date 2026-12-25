-- probe-encrust: does gem setting work, and what does its order look like? READ ONLY, needs nothing but DFHack.
--     dfhack-run lua -f <this file>
-- 24 Dec: 66 orders to set gems, none "moved", all cancelled as stuck. The claim to test: the jewellers DID set them, and DF
-- never counts a decoration order down (its bug 10092). One JSON line:
--   set           things in the fort with a gem setting made by a citizen past or present ({n, settings, by_gem, samples}),
--                 merchants' goods left out. n > 0 settles it: the recipe works. `others`: settings made by strangers
--   orders        the encrust orders on the list: left/total, category flags, material, how many cut gems of it are free
--   jobs          the encrust jobs at the benches: worker, suspended, the inputs they ask for
--   setters       free civilians with the labour ENCRUST_GEM; shops: the jewellers' profile
--   goods         finished goods free for the job; words: DF's last lines on it
local json = require('json')
local out = {probe = 'encrust', errors = {}}
-- (each part stands alone: a name DFHack doesn't know costs that part or that one thing, and is told in `errors`)
local function get(f, ...) local ok, v = pcall(f, ...) if ok then return v end end
local function plain(s) return (tostring(s):gsub('[\128-\255%c]', '?')) end
local function part(name, f, ...)
    local ok, e = pcall(f, ...)
    if ok then return true end
    local r = out.errors[name] or {n = 0, first = plain(e):sub(1, 200)}
    r.n = r.n + 1
    out.errors[name] = r
end
local function each(name, list, f) for _, v in ipairs(list) do part(name, f, v) end end
part('date', function() out.year, out.tick, out.paused = df.global.cur_year, df.global.cur_year_tick, df.global.pause_state end)
local function on(bits) local l = {} for k, v in pairs(bits) do if v == true then l[#l + 1] = tostring(k) end end table.sort(l) return table.concat(l, ' ') end
local function token(mi) return mi and plain(mi:getToken()) or 'unknown' end
out.set, out.others, out.goods, out.setters = {n = 0, settings = 0, by_gem = {}, samples = {}}, 0, 0, 0
out.orders, out.jobs, out.shops, out.words, out.cut = {}, {}, {}, {}, {}
local T = df.job_type.EncrustWithGems
local ours = {}
part('makers', function()
    each('a maker', df.global.world.units.all, function(u)
        if u.hist_figure_id >= 0 and (dfhack.units.isCitizen(u, true) or dfhack.units.isOwnGroup(u)) then ours[u.hist_figure_id] = true end
    end)
end)
local GOODS = {FIGURINE = 1, AMULET = 1, SCEPTER = 1, CROWN = 1, RING = 1, EARRING = 1, BRACELET = 1, GOBLET = 1, TOY = 1, INSTRUMENT = 1,
               FLASK = 1, TOTEM = 1, BACKPACK = 1, QUIVER = 1, BOX = 1, BAG = 1}
local function free(it)
    local f = it.flags
    return not (f.forbid or f.dump or f.in_job or f.trader or f.removed or f.garbage_collect or f.owned or f.in_building or f.construction or f.artifact)
end
part('items', function()
    each('an item', df.global.world.items.all, function(it)
        local k = df.item_type[it:getType()]
        if k == 'SMALLGEM' and free(it) then
            local tok = token(dfhack.matinfo.decode(it))
            out.cut[tok] = (out.cut[tok] or 0) + it:getStackSize()
        end
        if GOODS[k] and free(it) then out.goods = out.goods + 1 end
        local imps = get(function() return it.improvements end)         -- (most kinds of item have none)
        if not imps or it.flags.trader then return end
        local mine = 0
        for _, im in ipairs(imps) do
            local mi = df.itemimprovement_coveredst:is_instance(im) and dfhack.matinfo.decode(im.mat_type, im.mat_index)
            if mi and mi.material.flags.IS_GEM then
                if ours[im.maker] then
                    mine = mine + 1
                    out.set.by_gem[token(mi)] = (out.set.by_gem[token(mi)] or 0) + 1
                else out.others = out.others + 1 end
            end
        end
        if mine > 0 then
            out.set.n, out.set.settings = out.set.n + 1, out.set.settings + mine
            if #out.set.samples < 8 then
                table.insert(out.set.samples, {id = it.id, kind = k, settings = mine,
                                               name = get(function() return plain(dfhack.df2utf(dfhack.items.getDescription(it, 0))):sub(1, 100) end)})
            end
        end
    end)
end)
part('orders', function()
    each('an order', df.global.world.manager_orders.all, function(o)
        if o.job_type ~= T then return end
        local tok = token(dfhack.matinfo.decode(o.mat_type, o.mat_index))
        table.insert(out.orders, {id = o.id, left = o.amount_left, total = o.amount_total, category = get(function() return on(o.specflag.encrust_flags) end),
                                  material = tok, cut = out.cut[tok] or 0, active = o.status.active, validated = o.status.validated})
    end)
end)
part('shops', function()
    each('a shop', df.global.world.buildings.other.WORKSHOP_JEWELER, function(b)
        table.insert(out.shops, {id = b.id, jobs = #b.jobs, permitted = get(function() return #b.profile.permitted_workers end),
                                 min = get(function() return b.profile.min_level end), max = get(function() return b.profile.max_level end),
                                 piles = get(function() return #b.profile.links.take_from_pile end)})
        each('a job', b.jobs, function(j)
            if j.job_type ~= T then return end
            local w, asks = dfhack.job.getWorker(j), {}
            part('what a job asks for', function()
                for _, q in ipairs(j.job_items.elements) do
                    asks[#asks + 1] = {item = df.item_type[q.item_type], mat = q.mat_type .. ':' .. q.mat_index, n = q.quantity,
                                       flags = on(q.flags1) .. ' ' .. on(q.flags2) .. ' ' .. on(q.flags3)}
                end
            end)
            table.insert(out.jobs, {id = j.id, order = j.order_id, worker = w and w.id or nil, suspended = j.flags.suspend,
                                    category = get(function() return on(j.specflag.encrust_flags) end), asks = asks})
        end)
    end)
end)
part('setters', function()
    each('a setter', dfhack.units.getCitizens(true), function(u)
        if u.military.squad_id == -1 and u.status.labors.ENCRUST_GEM then out.setters = out.setters + 1 end
    end)
end)
part('words', function()
    local r = df.global.world.status.reports
    for i = #r - 1, 0, -1 do
        local t = plain(dfhack.df2utf(r[i].text))
        if t:lower():find('encrust', 1, true) then out.words[#out.words + 1] = t:sub(1, 160) end
        if #out.words >= 40 then break end
    end
end)
print(json.encode(out, {pretty = false}))
