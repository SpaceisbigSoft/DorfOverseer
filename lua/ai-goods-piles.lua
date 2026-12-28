-- ai-goods-piles (0.118, 3.6): why goods stay in the workshops. Reads only.
--
-- Fort B, games 7 and 8, 110 days: 300 to 380 finished goods and clothes in the workshops all the time, 25 to 32 of the goods piles' 81
-- tiles free, and only 3 to 7 haul jobs for them at a time. And 2,516 jobs "Store item in bin" called off for "Drop-off inaccessible"
-- within three days (game 8, `refuge`), 113 in the other scene, both while the work leash held the civilians in its burrow. Which pile, which
-- bin, no log could say. (Since found: no bin, a dwarf in a burrow with his hands full: ai-full-hands. Of the trinkets in haul jobs in
-- the saved states of four forts, 9 in 10 go to a bin, not to a free tile: so the bins and their jobs count, not the tiles.)
--
--   report()     stores_watch.goods:
--     piles      each finished-goods pile (not the refuse, food or stone ones too): {id, x, y, z, tiles, free (no item on it), bins, busy (of them, named by a "Store item in bin" job: ai-goods-jobs), boxed (things
--                in them), max_bins, only (takes from its links alone), far (true: no citizen's walk leads there), out (tiles outside the
--                work burrow while that holds anybody), lit (of those, how many are roofed: dug or built, lit all the same)}, ROWS_MAX of them
--     shops      {n, oldest (days), refused = {kind = n} (no pile with a free tile or a bin takes that kind), jobs (haul jobs on them now), by = {job = n},
--                 unfit = {kind, material, quality = n} (of UNFIT_MAX without a job: what every such pile's settings refuse them for), fit (the rest),
--                 no_pile (without a job, and no pile at all is open to them)}
--     filling    (0.118f) what the jobs into the bins are spent on: ai-goods-jobs
--     bins_out   {n, at = {x, y, z}}: bins in any stockpile that the leashed can't be sent to, and one of them
--@ module = true

local U = reqscript('ai-util')

ROWS_MAX, ITEMS_MAX, UNFIT_MAX = 12, 4000, 200
-- DF's age counter goes up once in ten ticks: B's oldest piece read 147, 155, 163 at looks 82 and 87 days apart (it was taken for ticks till 0.118f)
AGE_DAY = 120
KINDS = {'FIGURINE', 'AMULET', 'BRACELET', 'EARRING', 'RING', 'CROWN', 'SCEPTER', 'GOBLET', 'TOY', 'INSTRUMENT', 'TOTEM', 'ARMOR', 'PANTS',
         'SHOES', 'HELM', 'GLOVES'}
CLOTHES = {ARMOR = true, PANTS = true, SHOES = true, HELM = true, GLOVES = true}

local function goods_pile(sp)
    local f = sp.settings.flags
    return f.finished_goods and not (f.food or f.stone or f.wood or f.refuse or f.corpses)
end

-- the leash's, the danger's or the curfew's burrow, while somebody is in it
local function work_burrow()
    local ok, b = pcall(function() return reqscript('ai-society').find_burrow(reqscript('ai-near-gates').BURROW_NAME) end)
    if not ok or not b then return nil end
    local okn, n = pcall(function() return #b.units end)
    return okn and n > 0 and b or nil
end

local function outside_of(b, x, y, z)
    local ok, has = pcall(dfhack.burrows.isAssignedTile, b, xyz2pos(x, y, z))
    return ok and has == false
end

local function home_groups()
    local ok, g = pcall(function() return reqscript('ai-bridge').main_walk_groups() end)
    return ok and type(g) == 'table' and next(g) ~= nil and g or nil
end

local function row_of(sp, b, groups, pile_of)
    local r = {id = sp.id, x = sp.x1, y = sp.y1, z = sp.z, tiles = 0, free = 0, bins = 0, boxed = 0, max_bins = sp.storage.max_bins}
    if sp.stockpile_flag.use_links_only then r.only = true end
    for _, it in ipairs(dfhack.buildings.getStockpileContents(sp)) do
        if df.item_type[it:getType()] == 'BIN' then
            pile_of[it.id] = sp.id
            r.bins, r.boxed = r.bins + 1, r.boxed + #dfhack.items.getContainedItems(it)
        end
    end
    local near = groups == nil
    for x = sp.x1, sp.x2 do for y = sp.y1, sp.y2 do
        if dfhack.buildings.containsTile(sp, x, y) then
            local des, occ = dfhack.maps.getTileFlags(x, y, sp.z)
            r.tiles = r.tiles + 1
            if occ and not occ.item then r.free = r.free + 1 end
            if not near and groups[dfhack.maps.getWalkableGroup(xyz2pos(x, y, sp.z))] then near = true end
            if b and outside_of(b, x, y, sp.z) then
                r.out = (r.out or 0) + 1
                if des and not des.outside then r.lit = (r.lit or 0) + 1 end
            end
        end
    end end
    if not near then r.far = true end
    return r
end

-- does an open pile (a free tile, or a bin) take this kind at all? (its material and quality are not looked at)
local function taken(rows, kind)
    for _, r in ipairs(rows) do
        if not r.r.only and not r.r.far and (r.r.free > 0 or r.r.bins > 0) then
            local ok, yes = pcall(function() return r.sp.settings.finished_goods.type[df.item_type[kind]] end)
            if not ok or yes then return true end
        end
    end
    return false
end

local function shops(rows)
    local out, refused, seen = {n = 0, oldest = 0, jobs = 0}, {}, 0
    local open, looked = {}, 0
    for _, r in ipairs(rows) do
        if not r.r.only and not r.r.far and (r.r.free > 0 or r.r.bins > 0) then open[#open + 1] = r.sp end
    end
    for _, kind in ipairs(KINDS) do
        local takes
        for _, it in ipairs(df.global.world.items.other[kind]) do
            seen = seen + 1
            if seen > ITEMS_MAX then out.cut = true break end
            local h = dfhack.items.getHolderBuilding(it)
            if h and h:getType() == df.building_type.Workshop and U.item_free(it, {in_job = true, held = true}) then
                local okl, level = pcall(function() return it.subtype.armorlevel end)
                if not CLOTHES[kind] or okl and level == 0 then
                    out.n = out.n + 1
                    local oka, age = pcall(function() return it.age end)
                    if oka and type(age) == 'number' then out.oldest = math.max(out.oldest, age // AGE_DAY) end
                    if it.flags.in_job then
                        out.jobs = out.jobs + 1
                        pcall(function()
                            local ref = dfhack.items.getSpecificRef(it, df.specific_ref_type.JOB)
                            local t = df.job_type[ref.data.job.job_type]
                            out.by = out.by or {}
                            out.by[t] = (out.by[t] or 0) + 1
                        end)
                    elseif #open == 0 then out.no_pile = (out.no_pile or 0) + 1
                    elseif looked < UNFIT_MAX then
                        looked = looked + 1
                        local okr, why = pcall(function() return reqscript('ai-goods-jobs').refusal(it, open) end)
                        if not okr then out.unread = (out.unread or 0) + 1
                        elseif why then
                            out.unfit = out.unfit or {}
                            out.unfit[why] = (out.unfit[why] or 0) + 1
                        else out.fit = (out.fit or 0) + 1 end
                    end
                    if takes == nil then takes = taken(rows, kind) end
                    if not takes then refused[kind] = (refused[kind] or 0) + 1 end
                end
            end
        end
        if out.cut then break end
    end
    if next(refused) then out.refused = refused end
    return out
end

local function bins_out(b)
    local out = {n = 0}
    for _, it in ipairs(df.global.world.items.other.BIN) do
        local x, y, z = dfhack.items.getPosition(it)
        if x and it.flags.on_ground and outside_of(b, x, y, z) then
            local p = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
            if p and p:getType() == df.building_type.Stockpile then
                out.n = out.n + 1
                out.at = out.at or {x = x, y = y, z = z}
            end
        end
    end
    return out
end

function report()
    local rows, out, b, groups, pile_of = {}, {piles = {}}, work_burrow(), home_groups(), {}
    for _, sp in ipairs(df.global.world.buildings.other.STOCKPILE) do
        if goods_pile(sp) then table.insert(rows, {sp = sp, r = row_of(sp, b, groups, pile_of)}) end
    end
    local okf, fill, busy = pcall(function() return reqscript('ai-goods-jobs').filling(pile_of, groups) end)
    out.filling = okf and fill or {error = tostring(fill):sub(1, 120)}
    if okf then for _, row in ipairs(rows) do row.r.busy = busy[row.sp.id] or 0 end end
    for i = 1, math.min(#rows, ROWS_MAX) do out.piles[i] = rows[i].r end
    out.shops = shops(rows)
    if b then out.bins_out = bins_out(b) end
    return out
end
