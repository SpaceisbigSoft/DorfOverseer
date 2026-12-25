-- ai-military-gear-fixes: the fixes for what the why report finds: stale ids off the places, weapon
-- materials loosened, spare gear unforbidden away from danger, shield
-- entries added (unforbid_spares, fix_gear_gaps).
--
-- (r8) A part of ai-military-gear, not a script of its own: ai-military-gear.lua
-- loads it into its own environment, so every name here is
-- reqscript('ai-military-gear').name (and ai-military's, through its forwarders)
-- and a name swapped there reaches this file.

if not GEAR_PART_LOCALS then qerror('ai-military-gear-fixes is a part of ai-military-gear; run ai-military-gear') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-military-gear-fixes'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, M, fort_squads, free_gear, vec_remove, vec_add, claim_map, item_stage = GEAR_PART_LOCALS.U, GEAR_PART_LOCALS.M, GEAR_PART_LOCALS.fort_squads, GEAR_PART_LOCALS.free_gear, GEAR_PART_LOCALS.vec_remove, GEAR_PART_LOCALS.vec_add, GEAR_PART_LOCALS.claim_map, GEAR_PART_LOCALS.item_stage   -- (r8) handed on by the files before

-- Fixes for what the why report finds:
--  * a soldier's place still listing an item that is back on the free list
--    (DF took it off the entry: "off the entry, still on the place" in the
--    0.104.80 ledger): the stale id is taken off the place;
--  * a weapon entry of a uniform the AI set asking for a material no free
--    weapon of its kind has: loosened to any material;
--  * a metal melee uniform the AI set with no shield entry, while shields
--    lie spare: a shield entry (any shield) on each place;
-- then the weapons are handed out (assign_weapons).
-- (0.111) kinds: others than weapons and shields; found: a table the ids are put into (a dry run's answer)
function stale_places(dry_run, kinds, found)
    local eq = equipment_lists()
    if not eq then return 0 end
    local una, asg = {}, {}
    for _, k in ipairs(kinds or {'WEAPON', 'SHIELD'}) do
        for id in pairs(id_set(eq.items_unassigned[k])) do una[id] = true end
        for id in pairs(id_set(eq.items_assigned[k])) do asg[id] = k end
    end
    -- (0.105.2) a place's stale id DF also keeps on its ASSIGNED list (no
    -- entry anywhere claims it, nobody holds it): DF never hands it out
    -- again. B (2 Nov): 7, then 24 places "stale on a soldier's list" and
    -- the fix refused 17 times, as it took only ids on the free list. Such
    -- an id comes off the place and goes back on the free list.
    local entry = claim_map()
    local work = id_set(eq.work_weapons)
    local moved = {}
    local function free_again(id)
        if una[id] or not asg[id] or entry[id] then return false end
        local okf, ok = pcall(function()
            local it = df.item.find(id)
            if not it then return false end
            -- (0.105.2 review) only what DF could hand out, and not mid-pickup
            if it.flags.in_job then return false end
            return free_gear(it, work)
        end)
        return okf and ok
    end
    local n = 0
    for _, sq in ipairs(fort_squads()) do
        for _, pos in ipairs(sq.positions) do
            pcall(function()
                local mine = {}
                for cat = 0, df.uniform_category._last_item do
                    for _, spec in ipairs(pos.equipment.uniform[cat]) do
                        for _, iid in ipairs(spec.assigned) do mine[iid] = true end
                    end
                end
                -- (0.105.0 review) an item the place's own soldier holds is not stale
                local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
                local uid = hf and hf.unit_id or nil
                local function held_by_occupant(id)
                    if not uid or uid == -1 then return false end
                    local okh, u = pcall(function()
                        local it = df.item.find(id)
                        return it and dfhack.items.getHolderUnit(it)
                    end)
                    return okh and u ~= nil and u.id == uid
                end
                local v = pos.equipment.assigned_items
                for i = #v - 1, 0, -1 do
                    local id = v[i]
                    if una[id] and not mine[id] and not held_by_occupant(id) then
                        if not dry_run then v:erase(i) end
                        if found then found[id] = true end
                        n = n + 1
                    elseif not mine[id] and not held_by_occupant(id) and free_again(id) then
                        if not dry_run then
                            v:erase(i)
                            if not moved[id] then
                                vec_remove(eq.items_assigned[asg[id]], id)
                                vec_add(eq.items_unassigned[asg[id]], id)
                                AW_LEDGER[id] = nil
                            end
                        end
                        moved[id] = true
                        if found then found[id] = true end
                        n = n + 1
                    end
                end
            end)
        end
    end
    return n
end

-- (0.107.4) One axe off a soldier's place and back on DF's free list, for the woodcutters: in an alarm
-- the reserve goes to the soldiers (axes_owed), and in a fort that can't forge another nothing gave it
-- back: no tree was felled again. The hand-out (assign_weapons) then keeps it back as theirs. Which: one
-- nobody holds first, then of a place that takes any weapon (a mace or a sword does for it), then the
-- least skilled soldier's. `cuts(item)`: can it fell a tree; `from`: where the woodcutters are.
function release_axe(dry_run, cuts, from)
    if not M.gear_mode() then return {ok = false, rejected = true, error = 'the gear rules are off: no axe would be kept'} end
    local eq = equipment_lists()
    if not eq then return {ok = false, rejected = true, error = 'this DF keeps its equipment lists elsewhere'} end
    local best
    for _, sq in ipairs(fort_squads()) do
        for _, pos in ipairs(sq.positions) do
            local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
            local u = hf and hf.unit_id ~= -1 and df.unit.find(hf.unit_id) or nil
            local fixed = {}                         -- id -> its entry asks for one kind of weapon
            for _, id in ipairs(pos.equipment.assigned_items) do fixed[id] = false end
            for _, spec in ipairs(pos.equipment.uniform[df.uniform_category.weapon]) do
                for _, id in ipairs(spec.assigned) do fixed[id] = spec.item_subtype ~= -1 end
            end
            for id, one_kind in pairs(fixed) do
                local it = df.item.find(id)
                if it and df.item_type.WEAPON == it:getType() and cuts(it) and not it.flags.artifact and not it.flags.forbid
                        and not it.flags.in_job then
                    local h = dfhack.items.getHolderUnit(it)
                    local x, y, z = dfhack.items.getPosition(it)
                    if (not h or (u and h.id == u.id)) and x and from and dfhack.maps.canWalkBetween(from, xyz2pos(x, y, z)) then
                        local rank = (h and 200 or 0) + (one_kind and 100 or 0)
                            + (u and dfhack.units.getNominalSkill(u, df.job_skill.AXE, true) or 0)
                        if not best or rank < best.rank or (rank == best.rank and id < best.id) then
                            best = {rank = rank, id = id, it = it, pos = pos, sid = sq.id, held = h ~= nil, at = xyz2pos(x, y, z)}
                        end
                    end
                end
            end
        end
    end
    if not best then return {ok = false, rejected = true, error = 'no soldier has an axe the woodcutters could walk to'} end
    if dry_run then return {ok = true, dry_run = true, item = best.id, squad_id = best.sid} end
    -- out of his hands first: if that fails nothing else has changed
    if best.held and not dfhack.items.moveToGround(best.it, best.at) then
        return {ok = false, error = 'the soldier\'s axe could not be put down'}
    end
    for _, spec in ipairs(best.pos.equipment.uniform[df.uniform_category.weapon]) do vec_remove(spec.assigned, best.id) end
    vec_remove(best.pos.equipment.assigned_items, best.id)
    vec_remove(eq.items_assigned.WEAPON, best.id)
    vec_add(eq.items_unassigned.WEAPON, best.id)
    AW_LEDGER[best.id] = nil
    -- (no equipment update asked of DF here: it would hand the axe to the place just emptied)
    return {ok = true, item = best.id, squad_id = best.sid, was_held = best.held}
end

-- This weapon alone on that entry of a place; what the entry had is free again. Returns the list it came from.
local function put_on_place(eq, pos, spec, id)
    for i = #spec.assigned - 1, 0, -1 do
        local old = spec.assigned[i]
        spec.assigned:erase(i)
        vec_remove(pos.equipment.assigned_items, old)
        vec_remove(eq.items_assigned.WEAPON, old)
        vec_add(eq.items_unassigned.WEAPON, old)
        AW_LEDGER[old] = nil
    end
    spec.assigned:insert('#', id)
    vec_add(pos.equipment.assigned_items, id)
    vec_remove(eq.items_unassigned.WEAPON, id)
    local okw, work = pcall(function() return vec_remove(eq.work_weapons, id) end)
    vec_add(eq.items_assigned.WEAPON, id)
    return okw and work and 'work' or 'free'
end

-- (0.109.1, ai-berserk) One just drafted keeps the axe or pick on him: put on his place's weapon entry
-- as assign_weapons puts one, so that DF does not have him lay it down and fetch the squad's (the bench,
-- 24 Dec: two drafted with an axe and a pick, none armed 500 ticks after). Not seen in a game yet: that
-- DF leaves a pick given so in his hands. Returns true, the item's id and the list it came from ('work': the
-- miners' and woodcutters', else 'free'), for return_weapon.
function keep_weapon(u)
    local eq = equipment_lists()
    local sq = eq and df.squad.find(u.military.squad_id)
    local pos = sq and sq.positions[u.military.squad_position]
    if not pos then return false, 'no place' end
    local held
    for _, inv in ipairs(u.inventory) do
        local how = inv_mode_name(inv.mode)
        if inv.item:getType() == df.item_type.WEAPON and (how == 'Weapon' or how == 'Strapped') then
            local def = weapon_def(inv.item)
            if not tostring(def and def.id):find('_TRAINING', 1, true) then held = held or inv.item end
        end
    end
    if not held then return false, 'no weapon' end
    local spec
    for _, sp in ipairs(pos.equipment.uniform[df.uniform_category.weapon]) do
        if sp.item_type == df.item_type.WEAPON and (sp.item_subtype == -1 or sp.item_subtype == held:getSubtype()) then spec = spec or sp end
    end
    if not spec then return false, 'no entry for it' end
    if #spec.assigned == 1 and spec.assigned[0] == held.id then return true end
    return true, held.id, put_on_place(eq, pos, spec, held.id)
end

-- (0.109.1) DF's own look for better weapons (equip_infost NEED_UPGRADE_CHECK_WEAPON). addToSquad asks for one
-- each time, and it may give one just drafted another weapon than the pick he holds. weapon_check(sid): is it
-- asked for already (the fort's, the squad's)? weapon_check(sid, was): as it was before.
function weapon_check(squad_id, was)
    local eq, sq = equipment_lists(), df.squad.find(squad_id)
    if not eq or not sq then return nil end
    if not was then return {fort = eq.update.weapon, squad = sq.ammo.update.weapon} end
    eq.update.weapon, sq.ammo.update.weapon = was.fort, was.squad
    return true
end

-- (0.109.1) Is the weapon kept for him (keep_weapon) still his? The bench of 24 Dec 16:0x: five of six drafted
-- with a pick had empty hands within 100 ticks of the kill order, two of them at the weapon store. Taken off
-- his place it is put on again, and DF told to make his list anew. Returns 'hand', 'down' (his, not in his
-- hands), 'swapped' (he holds another instead), 'taken' (another's now) or 'gone'; and true if put on again.
function hold_weapon(u, id)
    local eq = equipment_lists()
    local sq = eq and df.squad.find(u.military.squad_id)
    local pos = sq and sq.positions[u.military.squad_position]
    local it = df.item.find(id)
    if not pos or not it then return 'gone' end
    local holder = dfhack.items.getHolderUnit(it)
    local mine = holder ~= nil and holder.id == u.id
    if holder and not mine then return 'taken' end
    local spec
    for _, sp in ipairs(pos.equipment.uniform[df.uniform_category.weapon]) do
        for _, a in ipairs(sp.assigned) do if a == id then return mine and 'hand' or 'down' end end
        if sp.item_type == df.item_type.WEAPON and (sp.item_subtype == -1 or sp.item_subtype == it:getSubtype()) then spec = spec or sp end
    end
    if not mine then
        for _, inv in ipairs(u.inventory) do
            local how = inv_mode_name(inv.mode)
            if inv.item:getType() == df.item_type.WEAPON and (how == 'Weapon' or how == 'Strapped') then return 'swapped' end
        end
    end
    local other = false
    for _, q in ipairs(fort_squads()) do
        for _, o in ipairs(q.positions) do
            if o ~= pos then for _, sp in ipairs(o.equipment.uniform[df.uniform_category.weapon]) do
                for _, a in ipairs(sp.assigned) do other = other or a == id end
            end end
        end
    end
    if not spec or other or it.flags.in_job then return 'taken' end
    put_on_place(eq, pos, spec, id)
    pcall(function() u.uniform.pickup_flags.update = true end)
    return mine and 'hand' or 'down', true
end

-- (0.109.1) ...and when he has gone home (or died): off the squad's place, back on the list it came from. Left
-- there, a fort's one pick stayed the empty place's, and no miner might take it. One no place of that squad
-- claims any more was given elsewhere since: left alone.
function return_weapon(squad_id, id, from)
    local eq = equipment_lists()
    local sq = eq and df.squad.find(squad_id)
    local found = false
    for _, pos in ipairs(sq and sq.positions or {}) do
        for _, sp in ipairs(pos.equipment.uniform[df.uniform_category.weapon]) do
            if vec_remove(sp.assigned, id) then
                found = true
                vec_remove(pos.equipment.assigned_items, id)
            end
        end
    end
    if not found then return false end
    vec_remove(eq.items_assigned.WEAPON, id)
    AW_LEDGER[id] = nil
    if df.item.find(id) then vec_add(from == 'work' and eq.work_weapons or eq.items_unassigned.WEAPON, id) end
    return true
end

local function loosen_material(dry_run)
    local fort = U.fort_entity()
    local eq = equipment_lists()
    if not fort or not eq then return 0 end
    local mine = M.ai_uniforms()
    local entry, place = claim_map()
    local ctx = {entry = entry, place = place, work = id_set(eq.work_weapons), una = id_set(eq.items_unassigned.WEAPON)}
    local n = 0
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        if sq and mine[tostring(sid)] then
            for _, pos in ipairs(sq.positions) do
                pcall(function()
                    for _, spec in ipairs(pos.equipment.uniform[df.uniform_category.weapon]) do
                        -- (0.105.0 review) a named weapon kind only: "any" loosened took anything
                        if #spec.assigned == 0 and spec.item_subtype ~= -1
                                and (spec.material_class ~= -1 or spec.mattype ~= -1) then
                            -- only when some item of its kind fails on the material alone
                            local best = 0
                            for _, it in ipairs(df.global.world.items.other.WEAPON) do
                                local st = item_stage(spec, it, true, ctx, nil)
                                if st > best then best = st end
                            end
                            if best == 2 then
                                if not dry_run then
                                    spec.material_class, spec.mattype, spec.matindex = -1, -1, -1
                                end
                                n = n + 1
                            end
                        end
                    end
                end)
            end
        end
    end
    return n
end

-- (0.105.2) A forbidden or dumped weapon an empty weapon entry wants is let
-- go again: B (2 Nov) had 20-23 places "forbidden, dumped or to melt" after
-- the human siege (a dead dwarf's things are forbidden by DF's standing
-- order) and every soldier unarmed. Only the forbid and dump marks are
-- cleared (a weapon set to melt is the player's call: left, and counted),
-- one weapon per empty entry, the nearest the soldier can walk to, and none
-- lying within UNFORBID_DANGER_TILES of a live enemy (a field of the dead
-- under fire is no place to send a dwarf for a sword).
UNFORBID_DANGER_TILES = U.DANGER_TILES or 20

-- (0.105.27) danger_spots / near_danger moved to ai-util (the disposal
-- actions use them too); these forward to it.
local function danger_spots()
    return U.danger_spots()
end

local function near_danger(spots, x, y, z)
    return U.near_danger(spots, x, y, z, UNFORBID_DANGER_TILES)
end

function unforbid_spares(dry_run, limit)
    limit = limit or 10
    local fort = U.fort_entity()
    local eq = equipment_lists()
    if not fort or not eq then return {n = 0, melt = 0, danger = 0} end
    local entry, place = claim_map()
    local ctx = {entry = entry, place = place, work = id_set(eq.work_weapons), una = id_set(eq.items_unassigned.WEAPON)}
    local spots, far = danger_spots(), far_test(true)
    local taken, out = {}, {n = 0, melt = 0, danger = 0, items = {}}
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        for _, pos in ipairs(sq and sq.positions or {}) do
            if out.n >= limit then return out end
            local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
            local u = hf and df.unit.find(hf.unit_id)
            local ux, uy, uz
            if u then ux, uy, uz = dfhack.units.getPosition(u) end
            if ux then
                local upos = xyz2pos(ux, uy, uz)
                local specs = {}
                pcall(function()
                    for _, sp in ipairs(pos.equipment.uniform[df.uniform_category.weapon]) do
                        if #sp.assigned == 0 then table.insert(specs, sp) end
                    end
                end)
                for _, spec in ipairs(specs) do
                    if out.n >= limit then break end
                    local best, bd, melt_seen, danger_seen = nil, nil, false, false
                    for _, it in ipairs(df.global.world.items.other.WEAPON) do
                        if not taken[it.id] then
                            local f = it.flags
                            if (f.forbid or f.dump or f.melt) and not f.in_job then
                                local ok, st = pcall(item_stage, spec, it, true, ctx, upos)
                                -- stage 7 here: only the mark stands between it and the entry
                                if ok and st == 7 then
                                    local x, y, z = dfhack.items.getPosition(it)
                                    if f.melt then
                                        melt_seen = true
                                    elseif x and (near_danger(spots, x, y, z) or far(x, y, z)) then
                                        danger_seen = true
                                    elseif x then
                                        local okw, walk = pcall(dfhack.maps.canWalkBetween, upos, xyz2pos(x, y, z))
                                        if okw and walk then
                                            local d = math.abs(x - ux) + math.abs(y - uy) + 3 * math.abs(z - uz)
                                            if not bd or d < bd then best, bd = it, d end
                                        end
                                    end
                                end
                            end
                        end
                    end
                    if best then
                        taken[best.id] = true
                        if not dry_run then
                            best.flags.forbid = false
                            best.flags.dump = false
                        end
                        out.n = out.n + 1
                        local okd, d = pcall(function()
                            return (dfhack.df2utf or tostring)(dfhack.items.getDescription(best, 0, true))
                        end)
                        if #out.items < 6 then table.insert(out.items, okd and d or ('#' .. best.id)) end
                    elseif melt_seen then
                        out.melt = out.melt + 1
                    elseif danger_seen then
                        out.danger = out.danger + 1
                    end
                end
            end
        end
    end
    return out
end

local function add_shields(dry_run)
    local fort = U.fort_entity()
    if not fort then return 0 end
    local mine = M.ai_uniforms()
    local n = 0
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        local name = mine[tostring(sid)]
        if sq and tostring(name or ''):lower():find('metal', 1, true) and not M.squad_is_ranged(sq, name) then
            for _, pos in ipairs(sq.positions) do
                pcall(function()
                    local v = pos.equipment.uniform[df.uniform_category.shield]
                    if #v == 0 then
                        if not dry_run then
                            local spec = df.squad_uniform_spec:new()
                            spec.item = -1
                            spec.item_type = df.item_type.SHIELD
                            spec.item_subtype = -1
                            spec.material_class, spec.mattype, spec.matindex = -1, -1, -1
                            pcall(function() spec.color = -1 end)
                            v:insert('#', spec)
                        end
                        n = n + 1
                    end
                end)
            end
        end
    end
    return n
end

function fix_gear_gaps(dry_run, shields)
    local out = {stale = stale_places(dry_run), loosened = loosen_material(dry_run),
                 shields_added = shields and add_shields(dry_run) or 0}
    -- (0.105.2) forbidden or dumped weapons the entries want, let go
    local oku, uf = pcall(unforbid_spares, dry_run, 10)
    uf = oku and type(uf) == 'table' and uf or {n = 0, melt = 0, danger = 0}
    out.unforbidden = uf.n
    if uf.items and #uf.items > 0 then out.unforbidden_items = uf.items end
    if uf.melt > 0 then out.left_to_melt = uf.melt end
    if uf.danger > 0 then out.left_near_enemies = uf.danger end
    if not dry_run and out.stale + out.loosened + out.shields_added > 0 then
        for _, f in ipairs({'weapon', 'shield'}) do
            pcall(function() df.global.plotinfo.equipment.update[f] = true end)
        end
    end
    local okw, w = pcall(assign_weapons, dry_run, 10)
    out.weapons = okw and type(w) == 'table' and (w.assigned or w.would_assign) or 0
    out.colours_fixed = okw and type(w) == 'table' and w.colours_fixed or nil       -- (0.111) entries mended are no refusal
    if out.stale + out.loosened + out.shields_added + out.weapons + out.unforbidden + (out.colours_fixed or 0) == 0 then
        local why = 'nothing to fix (see the report\'s weapon_gaps_why)'
        -- (0.105.2 review) enemies or melt marks: looked at again in 2 days,
        -- no back-off (a long siege's waits kept the dead's weapons forbidden
        -- after it, and later gaps waited too)
        local waiting = nil
        if (out.left_near_enemies or 0) > 0 then
            why, waiting = out.left_near_enemies .. ' wanted weapon(s) lie near enemies: left forbidden until they go', true
        elseif (out.left_to_melt or 0) > 0 then
            why, waiting = out.left_to_melt .. ' wanted weapon(s) are set to melt: left for the player', true
        end
        return {ok = false, rejected = true, waiting = waiting, error = why}
    end
    out.ok, out.dry_run = true, dry_run or nil
    return out
end
