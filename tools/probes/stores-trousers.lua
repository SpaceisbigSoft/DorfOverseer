-- stores-trousers (0.110 stores): why do citizens go bare beside full piles, and what keeps the animal trainers idle?
-- READ ONLY, needs nothing but DFHack.
--     dfhack-run lua -f <this file>
-- One JSON line. Expected if the uniforms are the cause: every row of `rows` says soldier, replace true, given 0; civilians 0.
local json = require('json')
local out = {probe = 'stores-trousers', errors = {}}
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
local WORN = df.inv_item_role_type.Worn
local PARTS = {{'PANTS', 'pants'}, {'SHOES', 'shoes'}, {'ARMOR', 'body'}}
out.bare = {n = 0, civilians = 0, soldiers = 0, given_not_worn = 0, none_given = 0, replace = 0, by_piece = {}}
out.rows, out.training = {}, {zones = 0, orders = {}}
out.kilns = {}
part('citizens', function()
    each('a citizen', dfhack.units.getCitizens(true), function(u)
        if dfhack.units.isBaby(u) then return end
        local worn = {}
        for _, inv in ipairs(u.inventory) do
            if inv.mode == WORN and inv.item then worn[df.item_type[inv.item:getType()]] = true end
        end
        local sq = u.military.squad_id >= 0 and df.squad.find(u.military.squad_id) or nil
        local pos = sq and sq.positions[u.military.squad_position] or nil
        for _, p in ipairs(PARTS) do if not worn[p[1]] then
            local b, row = out.bare, {piece = p[1], unit = u.id, race = u.race, adult = dfhack.units.isAdult(u), soldier = pos ~= nil,
                                      burrows = #u.burrows, job = u.job.current_job and df.job_type[u.job.current_job.job_type] or nil}
            b.n = b.n + 1
            b.by_piece[p[1]] = (b.by_piece[p[1]] or 0) + 1
            if pos then
                b.soldiers = b.soldiers + 1
                part('a uniform', function()
                    row.entries, row.given = 0, 0
                    for _, s in ipairs(pos.equipment.uniform[df.uniform_category[p[2]]]) do
                        row.entries, row.given = row.entries + 1, row.given + (#s.assigned > 0 and 1 or 0)
                    end
                    row.replace = pos.equipment.flags.replace_clothing
                    if row.given > 0 then b.given_not_worn = b.given_not_worn + 1 else b.none_given = b.none_given + 1 end
                    if row.replace then b.replace = b.replace + 1 end
                end)
            else b.civilians = b.civilians + 1 end
            if #out.rows < 300 then out.rows[#out.rows + 1] = row end
        end end
    end)
end)
part('training zones', function()
    each('a zone', df.global.world.buildings.other.ANY_ZONE, function(z)
        if z.type == df.civzone_type.AnimalTraining then out.training.zones = out.training.zones + 1 end
    end)
end)
part('training orders', function()
    each('a training order', df.global.plotinfo.training.training_assignments, function(a)
        local u = df.unit.find(a.animal_id)
        table.insert(out.training.orders, {animal = a.animal_id, war = a.flags.train_war, hunt = a.flags.train_hunt,
            state = not u and 'gone' or dfhack.units.isDead(u) and 'dead' or not dfhack.units.isActive(u) and 'off the map' or 'alive',
            level = u and tostring(df.animal_training_level[u.training_level]) or nil})
    end)
end)
part('kiln reactions', function()
    each('a reaction', df.global.world.raws.reactions.reactions, function(r)
        for _, g in ipairs(r.reagents) do
            if get(function() return g.has_material_reaction_product end) == 'FIRED_MAT' then
                table.insert(out.kilns, {code = plain(r.code), makes = #r.products > 0 and get(function() return df.item_type[r.products[0].item_type] end) or nil})
            end
        end
    end)
end)
print(json.encode(out, {pretty = false}))
