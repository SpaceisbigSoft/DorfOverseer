-- ai-goods-jobs (0.118f, 3.6): what the "Store item in bin" jobs are spent on. Reads only; called by ai-goods-piles.
--
-- `busy` read 0 of 38 to 46 bins in fort B's games of 27 Dec while 21 to 43 such jobs stood: it asked the bins for `in_job`, and a job's
-- target container never gets that flag (DFHack's Job::attachJobItem, after DF's own code). The jobs name their bin, so they are read here.
-- In 29 states of those games the jobs' number stayed at 21 to 43, and the shops' part of them fell from a third or two thirds to a tenth as
-- the clothes lying about rose from 71 to 2,418. An untaken one is dropped after 1,000 ticks (job.expire_timer) and made again.
--
--   filling(pile_of, groups)   pile_of: bin id -> goods pile id. Returns {jobs, taken, goods (into a goods pile's bin), bins (goods bins named
--                by a job), most (jobs on one bin), from = {place = {n, taken}}, kinds = {clothes, goods, other}, odd} and {pile id = busy bins}.
--                place, for the goods bins' jobs: shop, pile, inside, outside, cut_off (no citizen walks there), carried, forbidden
--   refusal(it, piles)         nil when one of these piles' settings takes the thing, else what refuses it: kind, material, quality
--@ module = true

local GOODS = {FIGURINE = true, AMULET = true, BRACELET = true, EARRING = true, RING = true, CROWN = true, SCEPTER = true, GOBLET = true,
               TOY = true, INSTRUMENT = true, TOTEM = true}
local CLOTHES = {ARMOR = true, PANTS = true, SHOES = true, HELM = true, GLOVES = true}

-- (as ai-goods-piles counts them: a helm of armour in a mixed pile's bin is no clothing)
local function clothing(it)
    local ok, level = pcall(function() return it.subtype.armorlevel end)
    return ok and level == 0
end

local function kind_of(it) return df.item_type[it:getType()] end

-- the job's bin and the thing for it
local function parts(job)
    local bin, thing
    for _, r in ipairs(job.items) do
        if r.item then
            if r.role == df.job_role_type.TargetContainer or not bin and kind_of(r.item) == 'BIN' then bin = r.item
            elseif not thing then thing = r.item end
        end
    end
    return bin, thing
end

local function place_of(it, worker, groups)
    if it.flags.forbid then return 'forbidden' end
    if worker and dfhack.items.getHolderUnit(it) then return 'carried' end
    local h = dfhack.items.getHolderBuilding(it)
    if h and h:getType() == df.building_type.Workshop then return 'shop' end
    local x, y, z = dfhack.items.getPosition(it)
    if not x then return 'unknown' end
    if groups and not groups[dfhack.maps.getWalkableGroup(xyz2pos(x, y, z))] then return 'cut_off' end
    local des = dfhack.maps.getTileFlags(x, y, z)
    if des and des.pile then return 'pile' end
    return des and des.outside and 'outside' or 'inside'
end

function filling(pile_of, groups)
    local out = {jobs = 0, taken = 0, goods = 0, bins = 0, most = 0, from = {}, kinds = {}}
    local on, busy = {}, {}
    local link = df.global.world.jobs.list.next
    while link do
        local job = link.item
        if job and df.job_type[job.job_type] == 'StoreItemInBin' then
            local worker = dfhack.job.getWorker(job)
            out.jobs = out.jobs + 1
            if worker then out.taken = out.taken + 1 end
            local bin, thing = parts(job)
            if not bin or not thing then out.odd = (out.odd or 0) + 1 end
            local pile = bin and pile_of[bin.id]
            if pile then
                out.goods = out.goods + 1
                if not on[bin.id] then out.bins, busy[pile] = out.bins + 1, (busy[pile] or 0) + 1 end
                on[bin.id] = (on[bin.id] or 0) + 1
                out.most = math.max(out.most, on[bin.id])
                if thing then
                    local where, k = place_of(thing, worker, groups), kind_of(thing)
                    local row = out.from[where] or {n = 0, taken = 0}
                    out.from[where] = row
                    row.n, row.taken = row.n + 1, row.taken + (worker and 1 or 0)
                    k = GOODS[k] and 'goods' or CLOTHES[k] and clothing(thing) and 'clothes' or 'other'
                    out.kinds[k] = (out.kinds[k] or 0) + 1
                end
            end
        end
        link = link.next
    end
    return out, busy
end

local RANK = {kind = 1, material = 2, quality = 3}

function refusal(it, piles)
    local kind, mat, worst = it:getType(), nil, nil
    for _, sp in ipairs(piles) do
        local fg, why = sp.settings.finished_goods, nil
        if not fg.type[kind] then why = 'kind'
        else
            local N = reqscript('ai-society')
            mat = mat or N.cup_material(it)
            local i = N.CUP_OTHER_MATS[mat.kind]
            -- (cloth, leather and the like are not told apart there: no refusal is claimed for them)
            if mat.kind == 'inorganic' and not fg.mats[mat.index] or i and not fg.other_mats[i] then why = 'material'
            elseif not fg.quality_core[it:getQuality()] or not fg.quality_total[it:getOverallQuality()] then why = 'quality' end
        end
        if not why then return nil end
        if not worst or RANK[why] > RANK[worst] then worst = why end
    end
    return worst
end
