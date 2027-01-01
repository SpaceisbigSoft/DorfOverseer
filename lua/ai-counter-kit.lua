--@module = true
PART_VERSIONS = {['ai-counter-kit'] = '0.110.0'}

local U = reqscript('ai-util')
local KEY = 'ai-overseer/counter-kit'
local HAMMER, SPEAR = 'ITEM_WEAPON_HAMMER_WAR', 'ITEM_WEAPON_SPEAR'
local MAIL, PLATE = 'ITEM_ARMOR_MAIL_SHIRT', 'ITEM_ARMOR_BREASTPLATE'
local ITEM_TYPE = {[HAMMER] = 'WEAPON', [SPEAR] = 'WEAPON', [MAIL] = 'ARMOR', [PLATE] = 'ARMOR'}
local GRADE = {STEEL = true, IRON = true, BRONZE = true, BISMUTH_BRONZE = true, COPPER = true}
local FIELDS = {'item', 'item_type', 'item_subtype', 'material_class', 'mattype', 'matindex', 'color', 'choice'}
local SCAN_S, LIVE_S = 0.15, 0.9
local extra_guard
local ORPHAN_LIMIT, ORPHAN_AGE, ORPHAN_RETRY = 60, 33600, 8400

local function reject(why) return {ok = false, rejected = true, error = why} end

local function load_state()
    local b = U.site_get(KEY, {})
    b.done = b.done or {}
    if b.policy == nil then b.policy = next(b.done) ~= nil or b.pending ~= nil end
    return b
end

local function subtype(it)
    local def = it and it.subtype
    return def and def.id
end

local function socket(u, inv)
    if inv.body_part_id < 0 then return nil end
    local raw = u.body.body_plan.body_parts[inv.body_part_id]
    return raw and raw.flags.UPPERBODY and inv.body_part_id or nil
end

local function inventory(u)
    local out = {weapon = {}, worn = {}, core = {}, body = {}}
    local role = df.inv_item_role_type
    for _, inv in ipairs(u.inventory) do
        local it = inv.item
        local kind = it and it:getType()
        if kind == df.item_type.WEAPON and (inv.mode == role.Weapon or inv.mode == role.Strapped) then
            out.weapon[tostring(it.id)] = subtype(it)
        elseif kind and inv.mode == role.Worn then
            local name = df.item_type[kind]
            if name == 'ARMOR' or name == 'HELM' or name == 'PANTS' or name == 'SHOES' or name == 'GLOVES' then
                out.worn[tostring(it.id)] = inv.body_part_id
            end
            if name == 'ARMOR' then
                local part = socket(u, inv)
                if part ~= nil then
                    local token = subtype(it)
                    out.body[tostring(it.id)] = {part = part, kind = token}
                    if it.subtype.armorlevel > 0 then out.core[tostring(it.id)] = token end
                end
            end
        elseif kind == df.item_type.SHIELD and inv.mode == role.Strapped then
            out.worn[tostring(it.id)] = inv.body_part_id
        end
    end
    return out
end

local function terrain(u)
    local p = u.pos
    return p.z, dfhack.maps.getTileType(p.x, p.y, p.z)
end

local function mobility(u)
    local z, tile = terrain(u)
    local ok, speed = pcall(dfhack.units.computeMovementSpeed, u)
    if ok and type(speed) == 'number' and speed > 0 and tile ~= nil then return {z = z, tile = tile, value = speed} end
end

function witness(u)
    local inv = inventory(u)
    local st = reqscript('ai-feat-muster').soldier_state(u)
    inv.ready, inv.bolts, inv.ranged, inv.speed = st.ready, st.bolts, st.ranged, mobility(u)
    inv.job = u.job.current_job and u.job.current_job.id or -1
    return inv
end

function control(sid)
    local M = reqscript('ai-military')
    local sq = M.fort_squad(sid)
    if not sq then return nil end
    local orders = {}
    for _, o in ipairs(sq.orders) do
        local bits = {tostring(o._type)}
        if df.squad_order_kill_listst:is_instance(o) then
            for _, target in ipairs(o.units) do bits[#bits + 1] = tostring(target) end
        elseif df.squad_order_movest:is_instance(o) then
            local p = o.pos
            bits[#bits + 1] = ('%d,%d,%d'):format(p.x, p.y, p.z)
        end
        orders[#orders + 1] = table.concat(bits, ':')
    end
    return {routine = sq.cur_routine_idx, orders = table.concat(orders, '|')}
end

local function ready(u, row, weapon)
    local inv = inventory(u)
    local shirt = inv.body[tostring(row.mail)]
    local plate = row.plate and inv.body[tostring(row.plate)]
    if inv.weapon[tostring(row.weapon)] ~= weapon or not shirt or shirt.kind ~= MAIL then return false end
    if not row.plate then return true end
    if not plate or plate.kind ~= PLATE or plate.part ~= shirt.part then return false end
    local before, after = row.speed, mobility(u)
    -- Guess: a rise of ten percent is the largest acceptable delay until P5.14 measures real movement.
    return before and after and before.z == after.z and before.tile == after.tile and after.value <= before.value * 1.10 or false
end

local function members(sq)
    local out = {}
    for slot, pos in ipairs(sq.positions) do
        if pos.occupant ~= -1 then
            local hf = df.historical_figure.find(pos.occupant)
            local u = hf and df.unit.find(hf.unit_id)
            if not (u and dfhack.units.isActive(u) and dfhack.units.isAlive(u)
                    and dfhack.units.isCitizen(u) and u.military.squad_id == sq.id) then return nil end
            out[#out + 1] = {slot = slot, pos = pos, unit = u}
        end
    end
    return out
end

local function routine(M, sq)
    return tostring(M.routine_names()[sq.cur_routine_idx + 1] or ''):lower()
end

local function quiet(deadline)
    if df.global.plotinfo.alerts.civ_alert_idx ~= 0 then return false end
    for _, u in ipairs(U.report_units()) do
        if os.clock() > deadline then return false end
        if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not dfhack.units.isCitizen(u)
            and not (u.flags1.caged or u.flags1.chained)
            and (dfhack.units.isInvader(u) or dfhack.units.isGreatDanger(u)) then return false end
    end
    return true
end

local function occupied(G, deadline)
    local claimed = {}
    local fort = U.fort_entity()
    if not fort then return nil end
    local function claim(id, p)
        if not claimed[id] then claimed[id] = p
        elseif claimed[id] ~= p then claimed[id] = true end
    end
    for _, sid in ipairs(fort.squads) do
        local sq = G.fort_squad(sid)
        if not sq then return nil end
        for _, p in ipairs(sq.positions) do
            if os.clock() > deadline then return nil end
            for _, id in ipairs(p.equipment.assigned_items) do claim(id, p) end
            for cat = 0, df.uniform_category._last_item do
                for _, spec in ipairs(p.equipment.uniform[cat]) do
                    if spec.item >= 0 then claim(spec.item, p) end
                    for _, id in ipairs(spec.assigned) do claim(id, p) end
                end
            end
        end
    end
    return claimed
end

local function available(it, G, claimed)
    if not it or claimed[it.id] or it.flags.melt or not U.item_free(it) or not GRADE[G.metal_token(it)] then return nil end
    if it.flags.in_inventory and dfhack.items.getHolderUnit(it) then return nil end
    local x, y, z = U.item_pos(it)
    if x then return xyz2pos(x, y, z) end
end

local scan
function unload() scan = nil end

local function scan_stock(M, G, eq, now)
    local deadline = os.clock() + SCAN_S
    local lists = {eq.items_unassigned.WEAPON, eq.items_unassigned.ARMOR}
    local site = U.fort_id()
    if not scan or site ~= scan.site or now < scan.at or now - scan.at > 300
        or scan.sizes[1] ~= #lists[1] or scan.sizes[2] ~= #lists[2] then
        local claimed = occupied(M, deadline)
        if not claimed then return nil end
        for _, ty in ipairs({'WEAPON', 'ARMOR'}) do
            for _, id in ipairs(eq.items_assigned[ty]) do
                if os.clock() > deadline then return nil end
                if not claimed[id] then claimed[id] = true end
            end
        end
        local home = reqscript('ai-bridge').citizen_anchor()
        if not home then return nil end
        scan = {site = site, at = now, sizes = {#lists[1], #lists[2]}, list = 1, index = 0,
                free = {[HAMMER] = 0, [SPEAR] = 0, [MAIL] = 0, [PLATE] = 0}, claims = claimed, home = home}
    end
    while scan.list <= #lists do
        if os.clock() > deadline then return nil end
        local v = lists[scan.list]
        if scan.index >= #v then
            scan.list, scan.index = scan.list + 1, 0
        else
            local it = df.item.find(v[scan.index])
            local token = subtype(it)
            if token and scan.free[token] ~= nil then
                local p = available(it, G, scan.claims)
                if p and dfhack.maps.canWalkBetween(scan.home, p)
                    and (ITEM_TYPE[token] == 'WEAPON' or it.maker_race == df.global.plotinfo.race_id) then
                    scan.free[token] = scan.free[token] + 1
                end
            end
            scan.index = scan.index + 1
        end
    end
    local free, claims = scan.free, scan.claims
    scan = nil
    return free, claims
end

local function fit_stock(G, eq, tok, u, claimed, taken, deadline)
    local ty = ITEM_TYPE[tok]
    for _, id in ipairs(eq.items_unassigned[ty]) do
        if os.clock() > deadline then return nil end
        local it = not taken[id] and df.item.find(id)
        if it and subtype(it) == tok and (ty ~= 'ARMOR' or it.maker_race == u.race) then
            local p = available(it, G, claimed)
            if p and dfhack.maps.canWalkBetween(u.pos, p) then
                if ty ~= 'WEAPON' or it.subtype.minimum_size <= u.body.size_info.size_cur then
                    taken[id] = true
                    return it
                end
            end
        end
    end
end

local function spec_state(sp)
    local out = {}
    for _, k in ipairs(FIELDS) do
        if k == 'choice' then out[k] = sp.indiv_choice.whole else out[k] = sp[k] end
    end
    return out
end

local function exact_spec(it)
    return {item = it.id, item_type = it:getType(), item_subtype = it:getSubtype(),
            material_class = -1, mattype = -1, matindex = -1, color = -1, choice = 0}
end

local function same_spec(sp, data)
    if not sp or not data then return not sp and not data end
    local now = spec_state(sp)
    for _, key in ipairs(FIELDS) do if now[key] ~= data[key] then return false end end
    return true
end

local function slot_kind(ty) return df.uniform_category[ty == 'weapon' and 'weapon' or 'body'] end

local function has(v, id)
    for _, k in ipairs(v) do if k == id then return true end end
    return false
end

local function available_to_rebind(it)
    if not it or it.flags.melt or not U.item_free(it) or it.flags.in_job then return false end
    if not it.flags.in_inventory then return true end
    local ok, holder = pcall(dfhack.items.getHolderUnit, it)
    return ok and holder == nil
end

local function usable(G, it, token, u, inv)
    if not it or it.flags.melt or subtype(it) ~= token or not GRADE[G.metal_token(it)]
        or not U.item_free(it, {held = true}) then return false end
    local armour = ITEM_TYPE[token] == 'ARMOR'
    if armour and it.maker_race ~= u.race then return false end
    if not armour and it.subtype.minimum_size > u.body.size_info.size_cur then return false end
    local id = tostring(it.id)
    if inv.core[id] == token or inv.weapon[id] == token then return true end
    local p = available(it, G, {})
    return p and dfhack.maps.canWalkBetween(u.pos, p) or false
end

local function healthy(u)
    return u.health == nil or u.health.flags.needs_healthcare == false
end

local function fit_row(m, G, eq, a, claimed, taken, deadline, off)
    local u, p = m.unit, m.pos
    local old = inventory(u)
    if u.job.current_job or not healthy(u) or next(old.weapon) then return nil end
    local row = {unit = u.id, occupant = p.occupant, slot = m.slot, speed = mobility(u), weapon_changes = {}, body_changes = {}}
    if a.plate and not row.speed then return nil end
    local v, body = p.equipment.uniform[df.uniform_category.weapon], p.equipment.uniform[df.uniform_category.body]
    if #v > 1 or #body > (a.plate and 2 or 1) then return nil end
    for _, token in pairs(old.core) do if token ~= MAIL and (not a.plate or token ~= PLATE) then return nil end end
    local function choose(changes, vec, idx, token)
        local sp = idx < #vec and vec[idx]
        local previous, ty = nil, ITEM_TYPE[token]
        if sp and #sp.assigned > 0 then
            if #sp.assigned ~= 1 then return nil end
            local id = sp.assigned[0]
            previous = df.item.find(id)
            if not previous or claimed[id] ~= p or not has(eq.items_assigned[ty], id)
                or has(eq.items_unassigned[ty], id) or not has(p.equipment.assigned_items, id) then return nil end
            if subtype(previous) ~= token and not (off and ty == 'WEAPON' and available_to_rebind(previous)) then return nil end
        end
        local keep = previous and subtype(previous) == token
        local it = keep and previous or fit_stock(G, eq, token, u, claimed, taken, deadline)
        if not usable(G, it, token, u, old) or (not keep and has(eq.items_assigned[ty], it.id)) then return nil end
        changes[#changes + 1] = {index = idx, before = sp and spec_state(sp), after = exact_spec(it),
                                bind = not keep, previous = not keep and previous and previous.id or nil}
        return it.id
    end
    row.weapon = choose(row.weapon_changes, v, 0, a.weapon)
    row.mail = choose(row.body_changes, body, 0, MAIL)
    if a.plate then row.plate = choose(row.body_changes, body, 1, PLATE) end
    for id, token in pairs(old.core) do
        if (token == MAIL and row.mail ~= tonumber(id)) or (token == PLATE and row.plate ~= tonumber(id)) then return nil end
    end
    if not row.weapon or not row.mail or a.plate and not row.plate then return nil end
    return row
end

local function position(sq, row)
    return sq.positions[row.slot]
end

local function unit_of(sq, row)
    local p = position(sq, row)
    local hf = p and p.occupant ~= -1 and df.historical_figure.find(p.occupant)
    local u = hf and df.unit.find(hf.unit_id)
    return u and u.id == row.unit and u
end

local function changes(sq, rec, visit)
    for _, row in ipairs(rec.rows) do
        for _, k in ipairs({'weapon', 'body'}) do
            local v = position(sq, row).equipment.uniform[slot_kind(k)]
            if not visit(v, row[k .. '_changes'], row) then return false end
        end
    end
    return true
end

local function matches(sq, rec)
    for _, row in ipairs(rec.rows) do if not unit_of(sq, row) then return false end end
    return changes(sq, rec, function(v, edits)
        if #v ~= #edits then return false end
        for _, e in ipairs(edits) do if not same_spec(v[e.index], e.after) then return false end end
        return true
    end)
end

local function transaction(sq, rec, eq, reverse, save)
    local undo, discard = {}, {}
    local function revert(f) undo[#undo + 1] = f end
    local function write_spec(sp, data)
        for _, k in ipairs(FIELDS) do
            local obj, key = sp, k
            if k == 'choice' then obj, key = sp.indiv_choice, 'whole' end
            local old = obj[key]
            if old ~= data[k] then
                revert(function() obj[key] = old end)
                obj[key] = data[k]
            end
        end
    end
    local function toggle(v, id, yes)
        for i = 0, #v - 1 do
            if v[i] == id then
                if not yes then
                    revert(function() if not has(v, id) then v:insert(i, id) end end)
                    v:erase(i)
                end
                return
            end
        end
        if yes then
            local at = #v
            revert(function() if at < #v and v[at] == id then v:erase(at) end end)
            v:insert('#', id)
        end
    end
    local function binding(p, sp, id, ty, yes)
        if sp then toggle(sp.assigned, id, yes) end
        toggle(p.equipment.assigned_items, id, yes)
        toggle(eq.items_assigned[ty], id, yes)
        toggle(eq.items_unassigned[ty], id, not yes)
    end
    local ok, err = pcall(function()
        changes(sq, rec, function(v, edits, row)
            local p = position(sq, row)
            for i = reverse and #edits or 1, reverse and 1 or #edits, reverse and -1 or 1 do
                local e = edits[i]
                local at, ty = e.index, df.item_type[e.after.item_type]
                local sp = at < #v and v[at]
                if reverse then
                    if e.bind then binding(p, sp, e.after.item, ty, false) end
                    if e.previous then binding(p, sp, e.previous, ty, true) end
                    if e.before then write_spec(sp, e.before) elseif sp then
                        revert(function() if at >= #v or v[at] ~= sp then v:insert(at, sp) end end)
                        v:erase(at)
                        discard[#discard + 1] = sp
                    end
                else
                    if not sp then
                        sp = df.squad_uniform_spec:new()
                        revert(function()
                            if at < #v and v[at] == sp then v:erase(at) end
                            sp:delete()
                        end)
                        v:insert('#', sp)
                    end
                    if e.previous then binding(p, sp, e.previous, ty, false) end
                    write_spec(sp, e.after)
                    if e.bind then binding(p, sp, e.after.item, ty, true) end
                end
            end
            return true
        end)
        save()
    end)
    if ok then
        for _, sp in ipairs(discard) do pcall(function() sp:delete() end) end
        return true
    end
    local restored = true
    for i = #undo, 1, -1 do if not pcall(undo[i]) then restored = false end end
    return false, tostring(err), restored
end

local function dirty(sq)
    for _, k in ipairs({'weapon', 'armor'}) do
        pcall(function()
            sq.ammo.update[k] = true
            df.global.plotinfo.equipment.update[k] = true
        end)
    end
end

local function still_owned(rec, M, sq)
    return matches(sq, rec) and M.ai_uniforms()[tostring(sq.id)] == rec.uniform
end

local function all_worn(sq, rec)
    local roster = members(sq)
    if not roster or #roster ~= #rec.rows then return false end
    for _, row in ipairs(rec.rows) do
        if not ready(unit_of(sq, row), row, rec.weapon) then return false end
    end
    return true
end

local function roster_lost(sq, rec)
    if not sq then
        local fort = U.fort_entity()
        return fort and fort.squads and not has(fort.squads, rec.squad) or false
    end
    for _, row in ipairs(rec.rows) do
        local p = row.slot < #sq.positions and position(sq, row)
        if not p or p.occupant == -1 then return true end
        if row.occupant ~= nil and p.occupant ~= row.occupant then return true end
        if row.occupant == nil then
            local hf = df.historical_figure.find(p.occupant)
            if hf and hf.unit_id >= 0 and hf.unit_id ~= row.unit then return true end
        end
    end
    return false
end

function protected(sid)
    local b, M = load_state(), reqscript('ai-military')
    local rec = b.pending and b.pending.squad == sid and b.pending
    if rec and rec.phase == 'prepared' then return not roster_lost(M.fort_squad(sid), rec) end
    rec = rec or (b.policy and b.done[tostring(sid)])
    local sq = rec and M.fort_squad(sid)
    return sq and still_owned(rec, M, sq) or false
end

local function orphan_ok(eq, claims, row)
    local id, ty = row.id, row.kind
    local assigned, free = eq.items_assigned[ty], eq.items_unassigned[ty]
    if claims[id] then
        -- A live uniform now owns the item. Never change that slot or its assignment here.
        return has(assigned, id) and not has(free, id)
    end
    local it = df.item.find(id)
    if not it then return not has(assigned, id) end
    if not available_to_rebind(it) then return false end
    if not has(free, id) then free:insert('#', id) end
    for i = #assigned - 1, 0, -1 do if assigned[i] == id then assigned:erase(i) end end
    return not has(assigned, id)
end

local function sweep_orphans(b, M, G, now, deadline)
    local eq = G.equipment_lists()
    local claims = eq and quiet(deadline) and occupied(M, deadline)
    local remaining = {}
    for _, row in ipairs(b.orphans or {}) do
        if now >= row.at and now - row.at <= ORPHAN_AGE and #remaining < ORPHAN_LIMIT then
            local ok, clear = false, false
            if claims and os.clock() < deadline then ok, clear = pcall(orphan_ok, eq, claims, row) end
            if not (ok and clear) then remaining[#remaining + 1] = row end
        end
    end
    b.orphans = #remaining > 0 and remaining or nil
    b.orphan_again = b.orphans and now + ORPHAN_RETRY or nil
end

local function abandon_prepared(a, b, M, now, deadline)
    if a.dry_run then return {ok = true, dry_run = true} end
    local orphans = {}
    for _, row in ipairs(b.pending.rows) do
        for _, edits in ipairs({row.weapon_changes, row.body_changes}) do
            for _, e in ipairs(edits) do
                if e.bind then orphans[#orphans + 1] = {id = e.after.item, kind = df.item_type[e.after.item_type], at = now} end
            end
        end
    end
    for _, row in ipairs(b.orphans or {}) do
        if #orphans == ORPHAN_LIMIT then break end
        orphans[#orphans + 1] = row
    end
    b.pending, b.orphans, b.orphan_again = nil, orphans, now
    if a.retire then b.policy, b.done = false, {} end
    if not U.site_put(KEY, b) then return reject('could not release the changed roster') end
    -- The item receipts survive a failed reconciliation or save.
    sweep_orphans(b, M, reqscript('ai-military-gear'), now, deadline)
    U.site_put(KEY, b)
    return {ok = true, abandoned = true}
end

local function baseline(sq, rec, eq)
    return changes(sq, rec, function(v, edits, row)
        if not unit_of(sq, row) then return false end
        local original, p = 0, position(sq, row)
        for _, e in ipairs(edits) do
            local sp = e.index < #v and v[e.index] or nil
            if not same_spec(sp, e.before) then return false end
            if e.before then original = original + 1 end
            local ty, id = df.item_type[e.after.item_type], e.after.item
            if e.bind and (has(eq.items_assigned[ty], id) or not has(eq.items_unassigned[ty], id)
                or has(p.equipment.assigned_items, id) or sp and has(sp.assigned, id)) then return false end
            local was = e.previous or (not e.bind and id)
            if was and (not sp or #sp.assigned ~= 1 or sp.assigned[0] ~= was
                or not has(p.equipment.assigned_items, was) or not has(eq.items_assigned[ty], was)
                or has(eq.items_unassigned[ty], was)) then return false end
        end
        return #v == original
    end)
end

local function recoverable(sq, rec, eq, M, deadline)
    local claims = eq and occupied(M, deadline)
    if not claims then return false end
    local blank = df.squad_uniform_spec:new()
    local defaults = spec_state(blank)
    blank:delete()
    return changes(sq, rec, function(v, edits, row)
        local u, p = unit_of(sq, row), position(sq, row)
        if not u or u.job.current_job or #v > #edits then return false end
        local inv = inventory(u)
        for _, e in ipairs(edits) do
            local sp = e.index < #v and v[e.index] or nil
            if e.before and not sp then return false end
            if sp then
                local state, before = spec_state(sp), e.before or defaults
                for _, key in ipairs(FIELDS) do
                    if state[key] ~= before[key] and state[key] ~= e.after[key] then return false end
                end
                for _, id in ipairs(sp.assigned) do
                    if id ~= e.previous and id ~= e.after.item then return false end
                end
            end
            if e.bind then
                local id, old = e.after.item, e.previous
                if (claims[id] and claims[id] ~= p) or not available_to_rebind(df.item.find(id))
                    or inv.weapon[tostring(id)] or inv.worn[tostring(id)] then return false end
                if old and ((claims[old] and claims[old] ~= p) or not available_to_rebind(df.item.find(old))) then return false end
            end
        end
        return true
    end)
end

local function may_rollback(sq, rec, eq, M, deadline)
    local claims = eq and occupied(M, deadline)
    if not claims then return false end
    -- Once the new pieces are being fetched or worn, leave the ordinary kit owner their use.
    return changes(sq, rec, function(v, edits, row)
        local u = unit_of(sq, row)
        if not u or u.job.current_job then return false end
        local worn = inventory(u)
        for _, e in ipairs(edits) do
            if e.bind then
                local sp, it = v[e.index], df.item.find(e.after.item)
                local ty = df.item_type[e.after.item_type]
                local p = position(sq, row)
                if not available_to_rebind(it) or worn.worn[tostring(e.after.item)] or worn.weapon[tostring(e.after.item)]
                    or #sp.assigned ~= 1 or sp.assigned[0] ~= it.id or claims[it.id] ~= p
                    or not has(p.equipment.assigned_items, it.id) or not has(eq.items_assigned[ty], it.id) then
                    return false
                end
                if e.previous and (claims[e.previous] or not available_to_rebind(df.item.find(e.previous))
                    or not has(eq.items_unassigned[ty], e.previous) or has(eq.items_assigned[ty], e.previous)) then return false end
            end
        end
        return true
    end)
end

local function receipt(rec)
    local out = {}
    for _, row in ipairs(rec.rows) do
        out[#out + 1] = table.concat({row.unit, row.weapon, row.mail, row.plate or -1}, '/')
    end
    return table.concat(out, '|')
end

local function view(rec)
    local rows = {}
    for _, r in ipairs(rec.rows) do rows[#rows + 1] = {unit = r.unit, weapon = r.weapon, mail = r.mail, plate = r.plate, speed = r.speed} end
    return {squad = rec.squad, weapon = rec.weapon, rows = rows, at = rec.at, done_at = rec.done_at,
            signature = rec.signature, phase = rec.phase or 'issued', receipt = receipt(rec)}
end

function fitting_witness(sid)
    local b, M = load_state(), reqscript('ai-military')
    local rec = b.done[tostring(sid)] or (b.pending and b.pending.squad == sid and b.pending)
    local sq = rec and M.fort_squad(sid)
    if not sq or rec.phase == 'prepared' or not still_owned(rec, M, sq) then return nil end
    local seen = view(rec)
    local now = U.abs_tick()
    seen.worn = now > rec.at and all_worn(sq, rec)
    return seen
end

local function probe_watch()
    local ok, p = pcall(function() return reqscript('ai-scenario-pr5').kit_watch() end)
    return ok and p or nil
end

function dispatch_witness(run, sid, at, fitted_receipt)
    local d = load_state().dispatch
    if d and d.run == run and d.squad == sid and (at == nil or d.at == at and d.receipt == fitted_receipt) then return d end
end

local function remember_dispatch(b, a, now)
    local p, d = probe_watch(), a.dispatch
    if not p or type(d) ~= 'table' or d.run ~= p.run or d.squad ~= p.squad or a.squad_id ~= p.squad then return false end
    local fit = b.pending and b.pending.squad == p.squad and b.pending or b.done[tostring(p.squad)]
    local at = math.tointeger(d.seen)
    if not fit or fit.phase == 'prepared' or fit.at ~= d.at or d.at ~= a.at or d.at < p.start or d.receipt ~= receipt(fit)
        or not at or at < fit.at or at > now or now - at > 300
        or type(d.worn) ~= 'boolean' or type(d.eligible) ~= 'boolean' then return false end
    local first = math.tointeger(d.first_eligible)
    if d.first_eligible ~= nil and (not first or first < fit.at or first > at) then return false end
    local log = b.dispatch
    if not log or log.run ~= p.run or log.squad ~= p.squad or log.at ~= fit.at or log.receipt ~= d.receipt then
        log = {run = p.run, squad = p.squad, at = fit.at, receipt = d.receipt}
        b.dispatch = log
    end
    if log.seen and at <= log.seen then return true end
    log.seen, log.worn, log.eligible, log.reloaded = at, d.worn, d.eligible, p.reloaded
    if first then
        log.first_eligible = math.min(log.first_eligible or first, first)
        if d.early == true then log.early = true end
    end
    if d.eligible then
        log.early = log.early or not d.worn
        log.first_eligible = log.first_eligible or at
    elseif not p.reloaded then
        log.before = log.before or at
    elseif d.worn then
        log.worn_after = log.worn_after or at
    end
    return true
end

local function existing_kits(M, G, eq, claims, deadline)
    local out, fort = {}, U.fort_entity()
    for _, sid in ipairs(fort and fort.squads or {}) do
        local sq = M.fort_squad(sid)
        if os.clock() > deadline then error('counter-kit assignment scan incomplete') end
        if sq and #sq.orders == 0 and routine(M, sq) ~= 'ready' then
            local counts = {}
            for _, m in ipairs(members(sq) or {}) do
                if os.clock() > deadline then error('counter-kit assignment scan incomplete') end
                local p, u, seen = m.pos, m.unit, {}
                local inv = inventory(u)
                for _, k in ipairs({'weapon', 'body'}) do
                    for _, sp in ipairs(p.equipment.uniform[df.uniform_category[k]]) do
                        local id = #sp.assigned == 1 and sp.assigned[0]
                        local it = id and claims[id] == p and df.item.find(id)
                        local tok = subtype(it)
                        if tok and ITEM_TYPE[tok] and not seen[tok] and usable(G, it, tok, u, inv) then
                            local ty = ITEM_TYPE[tok]
                            if has(p.equipment.assigned_items, id) and has(eq.items_assigned[ty], id)
                                and not has(eq.items_unassigned[ty], id) then
                                counts[tok] = (counts[tok] or 0) + 1
                                seen[tok] = true
                            end
                        end
                    end
                end
            end
            if next(counts) then out[tostring(sid)] = counts end
        end
    end
    return out
end

local function idle_smiths()
    local smiths = {FORGE_WEAPON = 0, FORGE_ARMOR = 0}
    for _, u in ipairs(U.report_citizens(true)) do
        if not u.job.current_job and u.military.squad_id == -1 then
            for name, n in pairs(smiths) do
                if u.status.labors[df.unit_labor[name]] then smiths[name] = n + 1 end
            end
        end
    end
    return smiths
end

function report()
    local M, G = reqscript('ai-military'), reqscript('ai-military-gear')
    local b, now = load_state(), U.abs_tick()
    local eq = G.equipment_lists()
    local ok, free, claims = pcall(function() if eq then return scan_stock(M, G, eq, now) end end)
    local out = {ok = false, done = {}, policy = b.policy == true, orphan_again = b.orphan_again}
    local probe = probe_watch()
    if probe then
        local d = b.dispatch
        if d and d.run == probe.run and d.squad == probe.squad then probe.dispatch = d end
        out.probe = probe
    end
    if not ok then scan = nil end
    if ok and free then
        local assigned_ok, assigned = pcall(existing_kits, M, G, eq, claims, os.clock() + SCAN_S)
        if assigned_ok then out.ok, out.free, out.assigned = true, free, assigned end
        local smiths_ok, smiths = pcall(idle_smiths)
        if smiths_ok then out.smiths = smiths end
    end
    for k, rec in pairs(b.policy and b.done or {}) do
        local sq = M.fort_squad(rec.squad)
        local read, owns = false, false
        if sq and rec.phase ~= 'prepared' then read, owns = pcall(still_owned, rec, M, sq) end
        if read and owns then
            out.done[k] = view(rec)
            if probe and probe.squad == rec.squad then
                local seen, worn = pcall(all_worn, sq, rec)
                if seen then out.done[k].worn = worn end
            end
        end
    end
    local rec = b.pending
    if rec then
        local sq = M.fort_squad(rec.squad)
        out.pending = view(rec)
        if rec.phase == 'prepared' then
            local checked, lost = pcall(roster_lost, sq, rec)
            out.pending.lost = checked and lost
        end
        local read, owns = false, false
        if sq and rec.phase ~= 'prepared' then read, owns = pcall(still_owned, rec, M, sq) end
        out.pending.owns = read and owns
        local checked, worn = false, false
        if out.pending.owns and now > rec.at then checked, worn = pcall(all_worn, sq, rec) end
        if checked then out.pending.worn = worn end
    end
    return out
end

local function finish(a, b, M, sq, now, deadline)
    local rec = b.pending
    if not rec or rec.squad ~= a.squad_id then return {ok = true, noop = true} end
    if a.at ~= rec.at then return reject('the fitting attempt changed') end
    if rec.phase == 'prepared' then
        if a.mode == 'cancel' and roster_lost(sq, rec) then return abandon_prepared(a, b, M, now, deadline) end
        local eq = reqscript('ai-military-gear').equipment_lists()
        if a.mode ~= 'cancel' or not (sq and eq and #sq.orders == 0 and quiet(deadline)) then
            return reject('the prepared fitting still needs recovery')
        end
        local clean = baseline(sq, rec, eq)
        if not clean and not recoverable(sq, rec, eq, M, deadline) then return reject('the prepared bindings cannot be recovered safely') end
        if a.dry_run then return {ok = true, dry_run = true} end
        b.pending = nil
        if a.retire then b.policy, b.done = false, {} end
        local function save()
            assert(baseline(sq, rec, eq), 'original equipment could not be verified')
            assert(U.site_put(KEY, b), 'could not close the prepared fitting')
        end
        if clean then return U.site_put(KEY, b) and {ok = true} or reject('could not close the prepared fitting') end
        local ok = transaction(sq, rec, eq, true, save)
        if not ok then return reject('could not restore the prepared fitting') end
        dirty(sq)
        return {ok = true, restored = true}
    end
    local own = sq and still_owned(rec, M, sq)
    local calm = quiet(deadline)
    if a.mode == 'finish' then
        if not (own and calm and now > rec.at and #sq.orders == 0 and reqscript('ai-army').on_mission(sq) == false
            and all_worn(sq, rec) and extra_guard(M, a, deadline)) then
            return reject('the exact kit, squad and defending squads must still be ready')
        end
        for _, m in ipairs(members(sq) or {}) do
            if not healthy(m.unit) then return reject('a fitted soldier is unavailable') end
        end
    end
    if a.dry_run then return {ok = true, dry_run = true} end
    b.pending = nil
    if a.retire then b.policy, b.done = false, {} end
    local function save() assert(U.site_put(KEY, b), 'could not save the fitting') end
    if a.mode == 'finish' then
        rec.done_at = now
        for k, prior in pairs(b.done) do
            if not M.fort_squad(prior.squad) then b.done[k] = nil end
        end
        b.done[tostring(sq.id)] = rec
    elseif own and calm and #sq.orders == 0 then
        local eq = reqscript('ai-military-gear').equipment_lists()
        if may_rollback(sq, rec, eq, M, deadline) then
            local ok, err, restored = transaction(sq, rec, eq, true, save)
            if not ok then
                if restored and U.site_put(KEY, b) then
                    return {ok = true, restored = false, reason = 'kept the installed kit after the rollback was refused'}
                end
                return {ok = false, error = 'the fitting cancellation failed: ' .. err:sub(1, 120), restored = restored}
            end
            dirty(sq)
            return {ok = true, restored = true}
        end
    end
    return U.site_put(KEY, b) and {ok = true} or reject('the fitting record could not be saved')
end

extra_guard = function(M, a, deadline)
    local minimum, required = math.tointeger(a.minimum), math.tointeger(a.required)
    if not minimum or minimum < 3 or not required or required < minimum or type(a.controls) ~= 'table' then return false end
    local mu, army = reqscript('ai-feat-muster'), reqscript('ai-army')
    local total, seen = 0, {}
    for _, sid in ipairs(a.controls) do
        local sq = math.tointeger(sid) and M.fort_squad(sid)
        if not sq or sid == a.squad_id or seen[sid] or #sq.orders ~= 0 or army.on_mission(sq) ~= false
            or reqscript('ai-training-squad').marks()[tostring(sid)] then return false end
        local r = routine(M, sq)
        if r == '' or r:find('off duty', 1, true) or r:find('staggered', 1, true) then return false end
        local n = 0
        for _, m in ipairs(members(sq) or {}) do
            if os.clock() > deadline or not healthy(m.unit) then return false end
            local state = mu.soldier_state(m.unit)
            if state.ready and not state.ranged then n = n + 1 end
        end
        if n < minimum then return false end
        seen[sid], total = true, total + n
    end
    return total >= required
end

function act(a)
    local M, G = reqscript('ai-military'), reqscript('ai-military-gear')
    local deadline, now, b = os.clock() + LIVE_S, U.abs_tick(), load_state()
    if a.mode == 'orphans' then
        if a.dry_run then return {ok = true, dry_run = true} end
        if now < (b.orphan_again or now) then return {ok = true, noop = true} end
        sweep_orphans(b, M, G, now, deadline)
        return U.site_put(KEY, b) and {ok = true} or reject('could not update the orphan claims')
    end
    if a.mode == 'retire' then
        if b.pending then return reject('cancel the pending fitting before retiring ownership') end
        if a.dry_run then return {ok = true, dry_run = true} end
        b.policy, b.done = false, {}
        return U.site_put(KEY, b) and {ok = true} or reject('could not retire the counter-kit ownership')
    end
    if not math.tointeger(a.squad_id) then return reject('a squad id is needed') end
    if a.mode == 'observe' then
        if not remember_dispatch(b, a, now) then return reject('the dispatch witness did not match the live fitting trial') end
        if a.dry_run then return {ok = true, dry_run = true} end
        return U.site_put(KEY, b) and {ok = true} or reject('could not save the dispatch witness')
    end
    local sq = M.fort_squad(a.squad_id)
    if a.mode == 'finish' or a.mode == 'cancel' then
        local observed = a.dispatch and remember_dispatch(b, a, now)
        if a.mode == 'finish' then
            local p = probe_watch()
            if p and p.squad == a.squad_id and not (observed and p.reloaded and a.dispatch.worn and not a.dispatch.eligible
                and b.dispatch.before and b.dispatch.worn_after and b.dispatch.before < b.dispatch.worn_after) then
                return reject('the reloaded fitting needs a dispatch observation before confirmation')
            end
        end
        return finish(a, b, M, sq, now, deadline)
    end
    if a.mode ~= 'issue' or (a.weapon ~= HAMMER and a.weapon ~= SPEAR) or type(a.plate) ~= 'boolean' then
        return reject('a fitting needs a weapon and torso kit')
    end
    if b.pending then
        if sq and b.pending.phase ~= 'prepared' and a.signature and b.pending.squad == sq.id and b.pending.signature == a.signature
            and still_owned(b.pending, M, sq) then
            return {ok = true, dry_run = a.dry_run or nil, replayed = true, kit = view(b.pending)}
        end
        return reject('a fitting is already open')
    end
    if not sq or #sq.orders ~= 0 or b.done[tostring(sq.id)] or not quiet(deadline)
        or not extra_guard(M, a, deadline) or reqscript('ai-army').on_mission(sq) ~= false then return reject('no safe fitting window') end
    if not math.tointeger(a.seen) or now < a.seen or now - a.seen > 300 then return reject('the report has aged') end
    local r = routine(M, sq)
    local off = r:find('off duty', 1, true) ~= nil
    local newly_made = math.tointeger(a.created) and 0 <= now - a.created and now - a.created <= 8400
    local own = M.ai_uniforms()[tostring(sq.id)]
    if r == '' or r == 'ready' or not (newly_made or off)
        or own and M.squad_is_ranged(sq, own) or reqscript('ai-training-squad').marks()[tostring(sq.id)]
        or M.station_marks()[tostring(sq.id)] then return reject('the squad is already on military duty') end
    local roster, eq = members(sq), G.equipment_lists()
    if not roster or #roster == 0 or #roster > 10 or #roster ~= a.members or not eq then
        return reject('the roster or equipment changed')
    end
    local claimed, rows, taken = occupied(M, deadline), {}, {}
    if not claimed then return reject('could not check every equipment claim') end
    for _, m in ipairs(roster) do
        if not own and M.uniform_set(m.pos) then return reject('the squad has a player uniform') end
        local row = fit_row(m, G, eq, a, claimed, taken, deadline, off)
        if not row then return reject('a place has conflicting equipment or no complete free kit') end
        rows[#rows + 1] = row
    end
    if a.dry_run then return {ok = true, dry_run = true, kit = view({squad = sq.id, rows = rows, weapon = a.weapon, at = now})} end
    if os.clock() > deadline or not quiet(deadline) or #sq.orders ~= 0 or routine(M, sq) ~= r
        or reqscript('ai-army').on_mission(sq) ~= false or not extra_guard(M, a, deadline) then
        return reject('the fitting window closed')
    end
    local fresh = members(sq)
    if not fresh or #fresh ~= #rows or M.ai_uniforms()[tostring(sq.id)] ~= own then return reject('the roster changed') end
    for i, m in ipairs(fresh) do
        if m.unit.id ~= rows[i].unit or not healthy(m.unit) or m.unit.job.current_job or next(inventory(m.unit).weapon) then
            return reject('a candidate became unavailable')
        end
    end
    local rec = {squad = sq.id, rows = rows, weapon = a.weapon, uniform = own, at = now, phase = 'prepared',
                 controls = a.controls, required = a.required, minimum = a.minimum,
                 signature = type(a.signature) == 'string' and a.signature:sub(1, 160) or nil}
    b.pending = rec
    if not U.site_put(KEY, b) then return reject('could not prepare the fitting') end
    local ok, err, restored = transaction(sq, rec, eq, false, function()
        rec.phase, b.policy = 'issued', true
        assert(U.site_put(KEY, b), 'could not save the fitting')
    end)
    if not ok then
        local failed = reject('the uniform change failed: ' .. err:sub(1, 120))
        failed.restored = restored and baseline(sq, rec, eq)
        if failed.restored then
            local prepared = load_state()
            prepared.pending = nil
            U.site_put(KEY, prepared)
        end
        return failed
    end
    dirty(sq)
    return {ok = true, kit = view(rec)}
end
