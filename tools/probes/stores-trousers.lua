-- (0.110 stores) Read only, changes nothing. Why do citizens go bare beside full piles? And what keeps
-- the animal trainers idle? Run on a loaded copy of a save:  stores-trousers
-- Expected if the uniforms are the cause: every bare row says soldier, replace=true, given=0; "civilians bare" 0.
local function get(f, d) local ok, v = pcall(f) if ok and v ~= nil then return v end return d end
local MODE = get(function() return df.inv_item_role_type.Worn end) or get(function() return df.unit_inventory_item.T_mode.Worn end, 2)
local PARTS = {{'PANTS', 'pants'}, {'SHOES', 'shoes'}, {'ARMOR', 'body'}}
local bare, civ, other = 0, 0, 0
for _, u in ipairs(dfhack.units.getCitizens(true)) do
    if not get(function() return dfhack.units.isBaby(u) end, false) then
        local worn = {}
        for _, inv in ipairs(u.inventory) do if inv.mode == MODE then worn[df.item_type[inv.item:getType()]] = true end end
        local sq = df.squad.find(u.military.squad_id)
        local pos = sq and sq.positions[u.military.squad_position]
        for _, p in ipairs(PARTS) do
            if not worn[p[1]] then
                bare = bare + 1
                if not pos then civ = civ + 1 end
                local entries, given = 0, 0
                if pos then
                    for _, s in ipairs(pos.equipment.uniform[df.uniform_category[p[2]]]) do
                        entries, given = entries + 1, given + (#s.assigned > 0 and 1 or 0)
                    end
                    if given > 0 then other = other + 1 end
                end
                print(('bare %s: unit %d, race %d, adult %s, %s, replace=%s, entries=%d, given=%d, burrows=%d, job=%s'):format(
                    p[1], u.id, u.race, tostring(dfhack.units.isAdult(u)), pos and 'soldier' or 'civilian',
                    tostring(pos and get(function() return pos.equipment.flags.replace_clothing end, '?')), entries, given,
                    #u.burrows, u.job.current_job and df.job_type[u.job.current_job.job_type] or '-'))
            end
        end
    end
end
print(('bare rows %d; civilians bare %d; soldiers with the piece given and not worn %d'):format(bare, civ, other))
local grounds = 0
for _, z in ipairs(df.global.world.buildings.other.ANY_ZONE) do if z.type == df.civzone_type.AnimalTraining then grounds = grounds + 1 end end
print('animal training zones: ' .. grounds)
for _, a in ipairs(get(function() return df.global.plotinfo.training.training_assignments end, {})) do
    local u = df.unit.find(a.animal_id)
    print(('training order: animal %d, %s, war=%s hunt=%s, level %s'):format(a.animal_id,
        not u and 'gone' or dfhack.units.isDead(u) and 'dead' or not dfhack.units.isActive(u) and 'off the map' or 'alive',
        tostring(a.flags.train_war), tostring(a.flags.train_hunt), u and get(function() return df.animal_training_level[u.training_level] end, '?') or '-'))
end
for _, r in ipairs(df.global.world.raws.reactions.reactions) do
    for _, g in ipairs(r.reagents) do
        if get(function() return g.has_material_reaction_product end) == 'FIRED_MAT' then
            local p = r.products[0]
            print('kiln reaction ' .. r.code .. ' makes ' .. tostring(get(function() return df.item_type[p.item_type] end, '?')))
        end
    end
end
