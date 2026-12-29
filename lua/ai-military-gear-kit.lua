-- ai-military-gear-kit: every armour slot: why each empty entry stays empty, the kit report, the
-- armour handed out (kit_report, assign_kit), core_metal and army_gear (the why, the
-- shields, the kit, the quivers, flasks and bolts for gear_report).
--
-- (r8) A part of ai-military-gear, not a script of its own: ai-military-gear.lua
-- loads it into its own environment, so every name here is
-- reqscript('ai-military-gear').name (and ai-military's, through its forwarders)
-- and a name swapped there reaches this file.

if not GEAR_PART_LOCALS then qerror('ai-military-gear-kit is a part of ai-military-gear; run ai-military-gear') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-military-gear-kit'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, M, fort_squads, eq_ids, gear_items, claimed_items, free_gear, vec_remove, vec_add, item_fits = GEAR_PART_LOCALS.U, GEAR_PART_LOCALS.M, GEAR_PART_LOCALS.fort_squads, GEAR_PART_LOCALS.eq_ids, GEAR_PART_LOCALS.gear_items, GEAR_PART_LOCALS.claimed_items, GEAR_PART_LOCALS.free_gear, GEAR_PART_LOCALS.vec_remove, GEAR_PART_LOCALS.vec_add, GEAR_PART_LOCALS.item_fits   -- (r8) handed on by the files before

-- (0.105.8) Every armour slot, as for weapons and shields: why each empty
-- entry stays empty, and how a pair is kept on an entry. E (2 Nov): 10 spare
-- metal gauntlets and boots, 1 soldier gloved; "untangle the uniforms" twice
-- changed nothing, and nothing else looked at armour. Read only; built at
-- most once a game day (the military section is the report's slowest).
KIT_SLOTS = {{'body', 'body', 'ARMOR'}, {'helms', 'head', 'HELM'}, {'pants', 'pants', 'PANTS'},
             {'gloves', 'gloves', 'GLOVES'}, {'boots', 'shoes', 'SHOES'}}
KIT_CACHE = KIT_CACHE or {}

local function glove_side(it)
    local r, l
    pcall(function() r, l = it.handedness[0], it.handedness[1] end)
    if r == nil and l == nil then return '?' end
    local rv = (r == true or (type(r) == 'number' and r ~= 0))
    local lv = (l == true or (type(l) == 'number' and l ~= 0))
    return (rv and lv) and 'both' or rv and 'right' or lv and 'left' or 'none'
end

-- (0.107 x3) soldiers and their armour entries: a squad filled or dressed since the count makes it stale (b2,
-- 23 Dec: the day's old count, 0 armour places, had shields and boots forged before the first shirt)
local function kit_sig()
    local n, e, t = 0, 0, 0
    pcall(function()
        for _, sq in ipairs(fort_squads()) do
            for _, pos in ipairs(sq.positions) do
                if pos.occupant ~= -1 then
                    n = n + 1
                    for _, spec in ipairs(pos.equipment.uniform[df.uniform_category.body]) do
                        e, t = e + 1, t + (tonumber(spec.material_class) or 0)
                    end
                end
            end
        end
    end)
    return n .. ':' .. e .. ':' .. t
end

-- (0.118v) how many pieces lie on DF's free lists: with places still empty, a helm made or let go is seen after a quarter of a
-- day and not at the day's end (the hand-out waits a day more; in a danger it waits for nothing but this count)
local function free_count()
    local n, eq = 0, equipment_lists()
    for _, l in ipairs({'ARMOR', 'HELM', 'PANTS', 'GLOVES', 'SHOES', 'SHIELD'}) do
        pcall(function() n = n + #eq.items_unassigned[l] end)
    end
    return n
end

function kit_report()
    local sig, free = kit_sig(), free_count()
    local now = df.global.cur_year_tick or 0
    local year = df.global.cur_year or 0
    if KIT_CACHE.out and KIT_CACHE.sig == sig and KIT_CACHE.year == year and now - (KIT_CACHE.tick or -1e9) >= 0
            and now - KIT_CACHE.tick < 1200
            and not (KIT_CACHE.gaps and KIT_CACHE.free ~= free and now - KIT_CACHE.tick >= 300) then
        return KIT_CACHE.out
    end
    local out, gaps = {}, false
    for _, slot in ipairs(KIT_SLOTS) do
        local key, cat, list = slot[1], slot[2], slot[3]
        local ok, g = pcall(gaps_why, cat, list)
        if ok and g then
            local r = {entries = g.entries, given = g.given, no_entry = g.no_entry,
                       why = next(g.why) and g.why or nil}
            if #g.detail > 0 then r.detail = {table.unpack(g.detail, 1, math.min(3, #g.detail))} end
            -- how many items a given entry holds (a pair: 1 or 2?), and the
            -- sides of free gloves
            if key == 'gloves' or key == 'boots' then
                local hist = {}
                pcall(function()
                    local c = df.uniform_category[cat]
                    for _, sq in ipairs(fort_squads()) do
                        for _, pos in ipairs(sq.positions) do
                            if pos.occupant ~= -1 then
                                for _, spec in ipairs(pos.equipment.uniform[c]) do
                                    local n = tostring(#spec.assigned)
                                    hist[n] = (hist[n] or 0) + 1
                                end
                            end
                        end
                    end
                end)
                r.per_entry = next(hist) and hist or nil
                if key == 'gloves' then
                    local sides, worn = {}, {}
                    local eq = equipment_lists()
                    local una = eq and eq_ids(eq, 'items_unassigned', 'GLOVES') or {}
                    pcall(function()
                        for _, it in ipairs(gear_items('GLOVES')) do
                            if metal_token(it) then
                                local sd = glove_side(it)
                                if una[it.id] and not it.flags.in_inventory then
                                    sides[sd] = (sides[sd] or 0) + 1
                                elseif it.flags.in_inventory then
                                    worn[sd] = (worn[sd] or 0) + 1
                                end
                            end
                        end
                    end)
                    r.free_sides = next(sides) and sides or nil
                    r.carried_sides = next(worn) and worn or nil
                end
            end
            out[key] = r
            gaps = gaps or g.given < g.entries
        else
            out[key] = {error = tostring(g):sub(1, 120)}
        end
    end
    local okd, dr = pcall(assign_kit, true, 50)
    out.fillable = okd and type(dr) == 'table' and (dr.would_assign or 0) or nil
    KIT_CACHE = {out = out, tick = now, year = year, sig = sig, free = free, gaps = gaps}
    return out
end

-- (0.105.8) The armour DF won't hand out, put on the soldiers' entries as
-- assign_weapons does for weapons: each empty body, helm, greaves, shield,
-- gloves or boots entry of a soldier on the map gets the nearest free item
-- that fits it (its kind and material, on DF's unassigned list, nobody's,
-- not forbidden, in a job or to melt, reachable). A pair entry takes two, as
-- DF fills one (the six forts: every given gloves or boots entry holds 2):
-- gloves one left and one right; nothing is given until the pair is found.
-- E (2 Nov): 7 of 9 gloves entries empty, 5 left and 5 right free.
KIT_GIVE = {{'body', 'ARMOR', 'armor', 1}, {'head', 'HELM', 'helm', 1}, {'pants', 'PANTS', 'pants', 1},
            {'shield', 'SHIELD', 'shield', 1}, {'gloves', 'GLOVES', 'gloves', 2}, {'shoes', 'SHOES', 'shoes', 2}}

-- (0.119) The metal cap a soldier's head entry holds covers half a head, a helm the whole one (28 Dec, the armies' forts: "31 of 43 with
-- helms", 10 of the 12 others in a metal cap DF had given them, 199 spare). Each such entry gets the nearest free metal helm of
-- no worse a metal, the cap goes back on DF's list; SWAPS_MOST a hand-out, none under a civilian alert (he walks to the store).
SWAPS_MOST = 5
local function is_cap(it)
    local ok, yes = pcall(function() return it.subtype.armorlevel == 0 end)
    return ok and yes == true
end

local function metal_rank(it)
    local m = metal_token(it)
    for i, name in ipairs(GEAR_METALS) do if name == m then return i end end
    return nil
end

local function caps_for_helms(eq, pool, dry_run, most)
    local oka, alert = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    if not oka or alert or not M.gear_mode() then return 0 end
    local n = 0
    for _, sq in ipairs(fort_squads()) do
        for _, pos in ipairs(sq.positions) do
            pcall(function()
                local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
                local u = hf and df.unit.find(hf.unit_id)
                local ux, uy, uz
                if u then ux, uy, uz = dfhack.units.getPosition(u) end
                for _, spec in ipairs(ux and pos.equipment.uniform[df.uniform_category.head] or {}) do
                    local cap = n < most and #spec.assigned == 1 and df.item.find(spec.assigned[0])
                    local rank = cap and is_cap(cap) and metal_rank(cap)
                    local best, bd
                    for i, c in ipairs(rank and pool or {}) do
                        local r = not is_cap(c.it) and metal_rank(c.it)
                        if r and r <= rank and item_fits(spec, c.it, false) then
                            local d = math.abs(c.pos.x - ux) + math.abs(c.pos.y - uy) + 3 * math.abs(c.pos.z - uz)
                            if (not bd or d < bd) and dfhack.maps.canWalkBetween(xyz2pos(ux, uy, uz), c.pos) then best, bd = i, d end
                        end
                    end
                    if best then
                        local helm = table.remove(pool, best).it
                        n = n + 1
                        if not dry_run then
                            spec.assigned:erase(0)
                            vec_remove(pos.equipment.assigned_items, cap.id)
                            vec_remove(eq.items_assigned.HELM, cap.id)
                            vec_add(eq.items_unassigned.HELM, cap.id)
                            put_piece(eq, pos, spec, helm)
                        end
                    end
                end
            end)
        end
    end
    return n
end

function assign_kit(dry_run, limit)
    local eq = equipment_lists()
    if not eq then return {ok = false, rejected = true, error = "this DF keeps its equipment lists elsewhere"} end
    local fort = U.fort_entity()
    if not fort then return {ok = false, rejected = true, error = 'no fort'} end
    limit = limit or 10
    -- (0.111) armour left on a place's list with no entry behind it (a squad gone from leather to metal), as for weapons
    local stale = {}
    if M.gear_mode() then pcall(stale_places, dry_run, {'ARMOR', 'HELM', 'PANTS', 'GLOVES', 'SHOES'}, stale) end
    local claimed, work = claimed_items(), eq_ids(eq, 'work_weapons')
    if next(stale) then                                    -- (a copy: the report shares its own)
        local c = {}
        for id in pairs(claimed) do if not stale[id] then c[id] = true end end
        claimed = c
    end
    local far = M.gear_mode() and far_test(true) or function() return false end      -- (0.111) nothing out in a danger
    local done, out, by, own_by, mine = 0, {}, {}, {}, own_ctx()
    -- (0.118) what a soldier wears already, on no entry: his own first
    for _, slot in ipairs(M.gear_mode() and KIT_GIVE or {}) do
        for _, sq in ipairs(fort_squads()) do
            for _, pos in ipairs(sq.positions) do
                local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
                local u = hf and df.unit.find(hf.unit_id)
                pcall(function()
                    for _, spec in ipairs(u and pos.equipment.uniform[df.uniform_category[slot[1]]] or {}) do
                        local it = slot[4] == 1 and #spec.assigned == 0 and done < limit and in_his_hands(u, spec, mine) or nil
                        if it then
                            if not dry_run then put_piece(eq, pos, spec, it) end
                            done, own_by[slot[3]] = done + 1, (own_by[slot[3]] or 0) + 1
                            table.insert(out, ('squad %d: his own %s'):format(sq.id, slot[3]))
                        end
                    end
                end)
            end
        end
    end
    local helms
    for _, slot in ipairs(KIT_GIVE) do
        local cat_name, list_name, flag, need = slot[1], slot[2], slot[3], slot[4]
        local cat = df.uniform_category[cat_name]
        local una = eq_ids(eq, 'items_unassigned', list_name)
        local pool = {}
        for _, it in ipairs(df.global.world.items.other[list_name] or {}) do
            local f = it.flags
            if (una[it.id] or stale[it.id]) and not claimed[it.id] and free_gear(it, work) and not f.forbid and not f.in_job
                    and not f.dump and not f.melt then
                local x, y, z = dfhack.items.getPosition(it)
                if x and not far(x, y, z) then table.insert(pool, {it = it, pos = xyz2pos(x, y, z),
                                              side = list_name == 'GLOVES' and glove_side(it) or nil}) end
            end
        end
        local given = 0
        for _, sid in ipairs(fort.squads) do
            local sq = df.squad.find(sid)
            for _, pos in ipairs(sq and sq.positions or {}) do
                if done >= limit or #pool == 0 then break end
                if pos.occupant ~= -1 then
                    local hf = df.historical_figure.find(pos.occupant)
                    local u = hf and df.unit.find(hf.unit_id)
                    local ux, uy, uz
                    if u then ux, uy, uz = dfhack.units.getPosition(u) end
                    local specs = {}
                    pcall(function() for _, sp in ipairs(pos.equipment.uniform[cat]) do table.insert(specs, sp) end end)
                    for _, spec in ipairs(ux and specs or {}) do
                        if done >= limit or #pool == 0 then break end
                        -- (0.111) one boot or gauntlet given and no second (one or two men a report): the other one too
                        local short, sides = need - #spec.assigned, {}
                        if #spec.assigned > 0 and (need == 1 or not M.gear_mode()) then short = 0 end
                        for _, id in ipairs(short > 0 and spec.assigned or {}) do
                            local it = df.item.find(id)
                            if not it then short = 0 elseif list_name == 'GLOVES' then sides[glove_side(it)] = true end
                        end
                        if short > 0 then
                            local upos = xyz2pos(ux, uy, uz)
                            -- the nearest fitting items, one per side for gloves
                            local picks, took = {}, {}
                            for k = 1, short do
                                local best, bd
                                for i, c in ipairs(pool) do
                                    local side_ok = not (c.side and sides[c.side])
                                    if c.side and need == 2 and c.side ~= '?' then
                                        for _, j in ipairs(picks) do
                                            if pool[j].side == c.side then side_ok = false end
                                        end
                                    end
                                    if not took[i] and side_ok and item_fits(spec, c.it, false) then
                                        local d = math.abs(c.pos.x - ux) + math.abs(c.pos.y - uy) + 3 * math.abs(c.pos.z - uz)
                                        if list_name == 'HELM' and is_cap(c.it) then d = d + 10000 end      -- (0.119) a cap only where no helm is
                                        if (not bd or d < bd) and dfhack.maps.canWalkBetween(upos, c.pos) then
                                            best, bd = i, d
                                        end
                                    end
                                end
                                if not best then break end
                                took[best] = true
                                table.insert(picks, best)
                            end
                            if #picks == short then
                                table.sort(picks, function(a, b) return a > b end)
                                for _, i in ipairs(picks) do
                                    local c = table.remove(pool, i)
                                    if not dry_run then
                                        spec.assigned:insert('#', c.it.id)
                                        vec_add(pos.equipment.assigned_items, c.it.id)
                                        vec_remove(eq.items_unassigned[list_name], c.it.id)
                                        vec_add(eq.items_assigned[list_name], c.it.id)
                                    end
                                end
                                done, given = done + 1, given + 1
                                table.insert(out, ('squad %d: %s'):format(sid, flag))
                            end
                        end
                    end
                end
            end
        end
        if list_name == 'HELM' then helms = pool end
        given = given + (own_by[flag] or 0)
        if given > 0 then
            by[flag] = given
            if not dry_run then pcall(function() df.global.plotinfo.equipment.update[flag] = true end) end
        end
    end
    -- (0.119) after the empty places, of every slot: five caps changed took the last five places of a hand-out from bare legs
    local swapped = helms and caps_for_helms(eq, helms, dry_run, math.min(dry_run and 50 or SWAPS_MOST, limit - done)) or 0
    if swapped > 0 then
        done, by.helm = done + swapped, (by.helm or 0) + swapped
        table.insert(out, ('%d metal cap(s) changed for a helm'):format(swapped))
        if not dry_run then pcall(function() df.global.plotinfo.equipment.update.helm = true end) end
    end
    if not dry_run and done > 0 then KIT_CACHE = {} end
    if dry_run then return {ok = true, dry_run = true, would_assign = done, by = by} end
    if done == 0 then
        return {ok = false, rejected = true, error = 'no free armour fits the empty armour places'}
    end
    return {ok = true, assigned = done, by = by, items = out}
end

-- (0.118) {[squad id] = {body, helms}}: a squad's places whose shirt or helm entry holds a metal one. DF gives iron mail to a
-- leather uniform's places, and a change of uniform leaves it with them (keep_given): brain/planner_dress.core_metal
function core_metal()
    local out = {}
    for _, sq in ipairs(fort_squads()) do
        local row = {body = 0, helms = 0}
        for _, pos in ipairs(sq.positions) do
            for key, cat in pairs(pos.occupant ~= -1 and {body = 'body', helms = 'head'} or {}) do
                pcall(function()
                    local ty = key == 'body' and df.item_type.ARMOR or df.item_type.HELM
                    local has = false
                    for _, spec in ipairs(pos.equipment.uniform[df.uniform_category[cat]]) do
                        for _, id in ipairs(spec.assigned) do
                            local it = df.item.find(id)
                            if it and it:getType() == ty and metal_token(it) ~= nil then has = true end
                        end
                    end
                    if has then row[key] = row[key] + 1 end
                end)
            end
        end
        if row.body + row.helms > 0 then out[tostring(sq.id)] = row end
    end
    return next(out) and out or nil
end

-- For gear_report: the why of the gaps, the shields, the quivers.
function army_gear(out)
    pcall(function() out.core_metal = core_metal() end)
    local okw, w = pcall(gaps_why, 'weapon', 'WEAPON')
    if okw and w then
        if next(w.why) then
            out.weapon_gaps_why, out.weapon_gaps_detail = w.why, w.detail
            out.weapon_gaps_ranged = w.ranged
            if next(w.wanted) then out.weapon_gaps_wanted = w.wanted end
        end
    else
        out.weapon_gaps_why = {error = tostring(w):sub(1, 120)}
    end
    local oks, sh = pcall(gaps_why, 'shield', 'SHIELD')
    if oks and sh then
        out.shields = {places = sh.places, no_entry = sh.no_entry, entries = sh.entries, given = sh.given,
                       no_entry_squads = next(sh.no_entry_squads) and sh.no_entry_squads or nil,   -- (0.105.0 review)
                       why = next(sh.why) and sh.why or nil, detail = #sh.detail > 0 and sh.detail or nil}
    end
    local okk, kit = pcall(kit_report)
    out.kit = okk and kit or {error = tostring(kit):sub(1, 120)}
    local okq, q = pcall(quiver_report)
    if okq and q then
        for k, v in pairs(q) do out[k] = v end
    end
    local okr, rr = pcall(ranged_report)         -- (item14) each crossbow place's crossbow, quiver, duty
    if okr and rr and next(rr.why) then
        out.ranged_why, out.ranged_detail = rr.why, rr.detail
    end
    local okf, fl = pcall(flask_report)          -- (0.105.26)
    if okf and fl then
        for k, v in pairs(fl) do out[k] = v end
    end
    local okb, nb = pcall(bolts_free_count)      -- (r2h4) the bolts assign_bolts can hand out
    if okb and type(nb) == 'number' then out.bolts_free = nb end
    local oks, store = pcall(function() return reqscript('ai-bolt-store').report() end)
    if oks then out.bolt_store = store end
    local okw, why = pcall(bolts_idle_why)       -- (0.118t) what holds the rest
    if okw and type(why) == 'table' and next(why) then out.bolts_idle = why end
end
