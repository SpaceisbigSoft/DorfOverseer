-- ai-field-clothes (0.118q, 3.11 and 10.1): the clothes armies leave, which nobody in the fort can wear, brought to an end.
--
-- Fort B, autumn 257 to spring 259, two games: clothes lying loose 95 -> 2,418 and 101 -> 1,223, forbidden things 43 -> 3,800,
-- all the map's items 22,000 -> 32,000. The dump took 16 things in that time (20 to 29 DumpItem jobs stood at every look, one or
-- two taken), and what isn't worn through is no junk for it. An army a season adds 600 to 1,900 more.
--
-- Taken (dfhack.items.remove, as empty_dump and clear-webs do): non-metal clothes (never armour) of another race's make, lying loose
-- outside every stockpile. Kept: the first KEEP of each kind and race (the fort's own goblins and humans, the trade), what is
-- fine (quality 3 and up), a squad's, an artifact or a named one, an owned one (its owner dead or alive), the fort's own dead's,
-- a trader's, one a job holds, one made here (somebody ordered it for another race), one lying at the depot or in a workshop,
-- one in the garbage dump, a hidden one, one near a danger, in a sealed cavern, forbidden for a reason that isn't the dead
-- enemy's (DF doesn't say who forbade it: one of an enemy's make forbidden by hand on the field reads the same). Nothing while a siege is on. Called by ai-disposal.empty_dump
-- {field = true} and counted by ai-census.
--@ module = true

local U = reqscript('ai-util')

KINDS = {'ARMOR', 'HELM', 'GLOVES', 'SHOES', 'PANTS'}
KEEP = 30

local function made_by(it)
    local ok, r = pcall(function() return it.maker_race end)
    return ok and type(r) == 'number' and r >= 0 and r or nil
end

local function plain(it)       -- clothing (0.118u: a leather or bone breastplate is armour, any race's), no metal, not fine; what can't be read is kept
    local ok, yes = pcall(function()
        local mi = dfhack.matinfo.decode(it)
        return it.subtype.armorlevel == 0 and mi.material.flags.IS_METAL ~= true and it:getQuality() < 3
    end)
    return ok and yes == true
end

local function squads(it)
    local ok, yes = pcall(function() return dfhack.items.isSquadEquipment(it) end)
    return not ok or yes ~= false
end

-- (0.118s) somebody's, or somebody's wish; what can't be read is kept
local function wanted(ctx, it, x, y, z)
    local ok, yes = pcall(function()
        local f = it.flags
        if f.owned or f.dead_dwarf or f.artifact or f.artifact_mood or f.hidden then return true end
        if not f.foreign and (it.maker or -1) >= 0 then return true end      -- made in the fort: its maker is on record
        local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        return dfhack.items.getHolderBuilding(it) ~= nil or b ~= nil and b:getType() == df.building_type.TradeDepot
            or ctx.in_dump(x, y, z)
    end)
    return not ok or yes ~= false
end

-- Every one that may go, handed to fn(item, kind); fn returns false to stop. all (0.118w): the KEEP that stay too.
local function each(D, ctx, fn, all)
    if ctx.race == nil then return end
    for _, kind in ipairs(KINDS) do
        local list, kept = {}, {}
        pcall(function() for _, it in ipairs(df.global.world.items.other[kind]) do list[#list + 1] = it end end)
        for _, it in ipairs(list) do          -- (a copy: fn takes items off the list)
            local race = made_by(it)
            if race and race ~= ctx.race and U.on_ground(it) and not it.flags.removed and plain(it) then
                local x, y, z = U.item_pos(it)
                if x and not D.in_stockpile(ctx, x, y, z) then
                    local why = U.forbidden_reason(it, ctx, kind, x, y, z)
                    if (why == 'free' or why == 'other_dead') and not D.blocked(it, x, y, z, why, ctx) and not squads(it)
                            and not wanted(ctx, it, x, y, z) then
                        kept[race] = (kept[race] or 0) + 1      -- (0.118u) of those that may go: what stays anyway is none of the KEEP
                        if (all or kept[race] > KEEP) and fn(it, kind) == false then return end
                    end
                end
            end
        end
    end
end

-- (0.118w) and how many of them all, the KEEP too, are forbidden
function count()
    local D = reqscript('ai-disposal')
    local ctx, n, forbidden = D.context({}), 0, 0
    each(D, ctx, function() n = n + 1 end)
    each(D, ctx, function(it) if it.flags.forbid then forbidden = forbidden + 1 end end, true)
    return n, forbidden
end

-- (0.118w) {id = true} of them all, for unforbid_items {field = false}: they stay forbidden while the rest is let go
function ids(ctx)
    local set = {}
    each(reqscript('ai-disposal'), ctx, function(it) set[it.id] = true end, true)
    return set
end

function clear(max, dry_run)
    local D = reqscript('ai-disposal')
    local ctx = D.context({})
    if ctx.siege.on then
        return {ok = false, rejected = true, siege = true, error = 'a siege is on: the clothes on the field stay'}
    end
    local res = {ok = true, dry_run = dry_run or nil, n = 0, failed = 0, by_type = {}}
    each(D, ctx, function(it, kind)
        if res.n >= max then res.more = true return false end
        if not dry_run then
            local ok, r = pcall(dfhack.items.remove, it)
            if not ok or r == false then res.failed = res.failed + 1 return end
        end
        res.n, res.by_type[kind] = res.n + 1, (res.by_type[kind] or 0) + 1
    end)
    res.removed = res.n
    if res.n == 0 and not dry_run then
        res.ok, res.rejected, res.error = false, true, 'no clothes of another race lie loose that may go'
    end
    return res
end
