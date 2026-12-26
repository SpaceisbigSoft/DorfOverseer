-- ai-bush-leaves (0.117): the plants a farmer's workshop threshes into a bag (quarry bushes), and their leaves.
--
-- Fort B held 212 to 218 quarry bushes in every report of the seventh game, and hardly a seed: nobody eats the bush, no still
-- or quern takes it, and the AI had no order for it. Threshed
-- ("process plant to bag": DFHack's own data/orders/basic.json, PROCESS_PLANT_TO_BAG on BAG_ITEM) a bush gives five leaves the
-- cooks take, worth twice a plump helmet and more, and its rock nut: the only way to another crop.
--   counts()   {plants, stacks, seeds, leaves}: units and stacks free for the thresher, their seeds, their leaves; nil when this
--              game's raws have no such reaction or plant. Read by the report's supplies (`bush`). Reads only.
--@ module = true

REACTION, PRODUCT = 'PROCESS_PLANT_TO_BAG', 'BAG_ITEM'
KINDS, OF = nil, nil              -- {plants = {[key] = true}, leaves =, seeds =} of the raws OF; false: they have none

local function key(t, i) return t .. ':' .. i end

-- once a game: which plant goes into a bag, what comes out, and its seed (the raws don't change)
function kinds()
    local raws, out, any = df.global.world.raws, {plants = {}, leaves = {}, seeds = {}}, false
    local of = #raws.plants.all .. '/' .. #raws.reactions.reactions
    if OF == of then return KINDS or nil end                  -- (another world's raws: read anew)
    local known = false
    for _, r in ipairs(raws.reactions.reactions) do if r.code == REACTION then known = true break end end
    for _, p in ipairs(known and raws.plants.all or {}) do
        for _, m in ipairs(p.material) do
            for i, id in ipairs(m.reaction_product.id) do
                if (type(id) == 'string' and id or id.value) == PRODUCT then
                    local mt, mi = m.reaction_product.material.mat_type[i], m.reaction_product.material.mat_index[i]
                    local info = dfhack.matinfo.decode(mt, mi)
                    local own = dfhack.matinfo.find(p.id, m.id)
                    if own and info and info.material.flags.EDIBLE_COOKED then
                        any = true
                        out.plants[key(own.type, own.index)] = true
                        out.leaves[key(mt, mi)] = true
                        out.seeds[key(p.material_defs.type.seed, p.material_defs.idx.seed)] = true
                    end
                end
            end
        end
    end
    KINDS, OF = any and out or false, of
    return KINDS or nil
end

local function free(it)
    local f = it.flags
    return not (f.forbid or f.dump or f.rotten or f.trader or f.in_job or f.in_building or f.removed or f.garbage_collect)
end

function counts()
    local k = kinds()
    if not k then return nil end
    local out, other = {plants = 0, stacks = 0, seeds = 0, leaves = 0}, df.global.world.items.other
    local function each(list, set, name, stacks)
        for _, it in ipairs(list) do
            if set[key(it:getActualMaterial(), it:getActualMaterialIndex())] and free(it) then
                out[name] = out[name] + it:getStackSize()
                if stacks then out.stacks = out.stacks + 1 end
            end
        end
    end
    each(other.PLANT, k.plants, 'plants', true)
    each(other.PLANT_GROWTH, k.leaves, 'leaves')
    each(other.SEEDS, k.seeds, 'seeds')
    return out
end
