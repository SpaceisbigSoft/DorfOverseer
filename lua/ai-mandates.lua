-- ai-mandates (0.110, 4.1): the work orders a noble's mandate may ask for that the AI had
-- no recipe for. The night of 23-24 Dec: coins (10 notes), scepters (18), figurines (3) and
-- anvils (2) asked and "no approved recipe yet"; each unmet one jails a dwarf of the fort.
--
-- ai-bridge-orders adds these to its ORDER_RECIPES (never over one of its own). Every job
-- and material here is one DF's own manager offers (DFHack plugins/lua/stockflow.lua lists
-- them: "Make Figurine" of rock and wood, "Mint Coins" of any hard metal, "Make Toy"...).
-- Same shape as ORDER_RECIPES: job, kind ('stone' | 'metal'), material_category, item_subtype.
--@module = true

RECIPES = {
    metal_coins = {job = 'MintCoins', kind = 'metal'},
    wooden_animal_trap = {job = 'MakeAnimalTrap', material_category = {'wood'}},
    wooden_pipe = {job = 'MakePipeSection', material_category = {'wood'}},
    wooden_blocks = {job = 'ConstructBlocks', material_category = {'wood'}},
    wooden_grate = {job = 'ConstructGrate', material_category = {'wood'}},
    wooden_floodgate = {job = 'ConstructFloodgate', material_category = {'wood'}},
    wooden_hatch_cover = {job = 'ConstructHatchCover', material_category = {'wood'}},
    metal_statue = {job = 'ConstructStatue', kind = 'metal'},
    metal_goblet = {job = 'MakeGoblet', kind = 'metal'},
    metal_flask = {job = 'MakeFlask', kind = 'metal'},
    metal_bin = {job = 'ConstructBin', kind = 'metal'},
    metal_bucket = {job = 'MakeBucket', kind = 'metal'},
    metal_barrel = {job = 'MakeBarrel', kind = 'metal'},
    metal_cage = {job = 'MakeCage', kind = 'metal'},
    metal_floodgate = {job = 'ConstructFloodgate', kind = 'metal'},
    metal_hatch_cover = {job = 'ConstructHatchCover', kind = 'metal'},
    metal_grate = {job = 'ConstructGrate', kind = 'metal'},
    metal_splint = {job = 'ConstructSplint', kind = 'metal'},
    metal_crutch = {job = 'ConstructCrutch', kind = 'metal'},
    leather_backpack = {job = 'MakeBackpack', material_category = {'leather'}},
    leather_shield = {job = 'MakeShield', item_subtype = 'ITEM_SHIELD_SHIELD', material_category = {'leather'}},
    leather_buckler = {job = 'MakeShield', item_subtype = 'ITEM_SHIELD_BUCKLER', material_category = {'leather'}},
    metal_buckler = {job = 'MakeShield', item_subtype = 'ITEM_SHIELD_BUCKLER', kind = 'metal'},
    metal_low_boots = {job = 'MakeShoes', item_subtype = 'ITEM_SHOES_BOOTS_LOW', kind = 'metal'},
    metal_cap = {job = 'MakeHelm', item_subtype = 'ITEM_HELM_CAP', kind = 'metal'},
    metal_leggings = {job = 'MakePants', item_subtype = 'ITEM_PANTS_LEGGINGS', kind = 'metal'},
    leather_helm = {job = 'MakeHelm', item_subtype = 'ITEM_HELM_HELM', material_category = {'leather'}},
    metal_short_sword = {job = 'MakeWeapon', item_subtype = 'ITEM_WEAPON_SWORD_SHORT', kind = 'metal'},
    metal_war_hammer = {job = 'MakeWeapon', item_subtype = 'ITEM_WEAPON_HAMMER_WAR', kind = 'metal'},
    metal_serrated_discs = {job = 'MakeTrapComponent', item_subtype = 'ITEM_TRAPCOMP_LARGESERRATEDDISC', kind = 'metal'},
    wooden_corkscrews = {job = 'MakeTrapComponent', item_subtype = 'ITEM_TRAPCOMP_ENORMOUSCORKSCREW', material_category = {'wood'}},
    wooden_menacing_spikes = {job = 'MakeTrapComponent', item_subtype = 'ITEM_TRAPCOMP_MENACINGSPIKE', material_category = {'wood'}},
}

-- the craftsdwarf's single pieces, in rock, wood and metal
for item, job in pairs({figurine = 'MakeFigurine', scepter = 'MakeScepter', crown = 'MakeCrown', toy = 'MakeToy'}) do
    RECIPES['stone_' .. item] = {job = job, kind = 'stone'}
    -- (the wooden toy is ai-bridge-orders' own, for the children)
    if item ~= 'toy' then RECIPES['wooden_' .. item] = {job = job, material_category = {'wood'}} end
    RECIPES['metal_' .. item] = {job = job, kind = 'metal'}
end
for item, job in pairs({amulet = 'MakeAmulet', bracelet = 'MakeBracelet', ring = 'MakeRing', earring = 'MakeEarring'}) do
    RECIPES['wooden_' .. item] = {job = job, material_category = {'wood'}}
end

-- clothes the tailor's plugin doesn't make to a noble's word
for name, r in pairs({
    gloves = {'MakeGloves', 'ITEM_GLOVES_GLOVES'}, mittens = {'MakeGloves', 'ITEM_GLOVES_MITTENS'},
    hood = {'MakeHelm', 'ITEM_HELM_HOOD'}, cap = {'MakeHelm', 'ITEM_HELM_CAP'},
    cloak = {'MakeArmor', 'ITEM_ARMOR_CLOAK'}, tunic = {'MakeArmor', 'ITEM_ARMOR_TUNIC'},
    robe = {'MakeArmor', 'ITEM_ARMOR_ROBE'}, vest = {'MakeArmor', 'ITEM_ARMOR_VEST'},
    coat = {'MakeArmor', 'ITEM_ARMOR_COAT'}, dress = {'MakeArmor', 'ITEM_ARMOR_DRESS'},
}) do
    RECIPES['cloth_' .. name] = {job = r[1], item_subtype = r[2], material_category = {'cloth'}}
end

-- Pure: the recipes added to a table that lacks them; how many.
function add_to(recipes)
    local n = 0
    for name, r in pairs(RECIPES) do
        if recipes[name] == nil then recipes[name] = r; n = n + 1 end
    end
    return n
end
