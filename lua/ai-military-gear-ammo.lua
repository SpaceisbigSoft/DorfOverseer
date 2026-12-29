-- ai-military-gear-ammo: quivers, flasks and waterskins, the squads' ammunition and the bolts handed
-- out (quiver_report, flask_report, assign_quivers, squad_ammo, free_bolts,
-- bolts_free_count, assign_bolts, squad_bolts, split_bolts).
--
-- (r8) A part of ai-military-gear, not a script of its own: ai-military-gear.lua
-- loads it into its own environment, so every name here is
-- reqscript('ai-military-gear').name (and ai-military's, through its forwarders)
-- and a name swapped there reaches this file.

if not GEAR_PART_LOCALS then qerror('ai-military-gear-ammo is a part of ai-military-gear; run ai-military-gear') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-military-gear-ammo'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, M, fort_squads, memo, eq_ids, gear_items, vec_remove, vec_add, is_ranged_spec = GEAR_PART_LOCALS.U, GEAR_PART_LOCALS.M, GEAR_PART_LOCALS.fort_squads, GEAR_PART_LOCALS.memo, GEAR_PART_LOCALS.eq_ids, GEAR_PART_LOCALS.gear_items, GEAR_PART_LOCALS.vec_remove, GEAR_PART_LOCALS.vec_add, GEAR_PART_LOCALS.is_ranged_spec   -- (r8) handed on by the files before

-- Quivers: each place with a ranged weapon entry and its quiver (the place's
-- own `quiver` field, df-structures squad_position_equipmentst), and the
-- free ones. {ranged_places, quivers_assigned, quivers_carried, quivers_free}
local function ranged_place(pos)
    local r = false
    pcall(function()
        for _, spec in ipairs(pos.equipment.uniform[df.uniform_category.weapon]) do
            if is_ranged_spec(spec, true) then r = true end
        end
    end)
    return r
end

local function quiver_claims()
    return memo('quivers', function()
    local c = {}
    for _, sq in ipairs(fort_squads()) do
        for _, pos in ipairs(sq.positions) do
            pcall(function() if pos.equipment.quiver ~= -1 then c[pos.equipment.quiver] = true end end)
        end
    end
    return c
    end)
end

-- (i10) a unit carries it: `in_inventory` is also set on an item in a bin,
-- so it alone kept every binned quiver off the free list (B: 25 on DF's
-- unassigned list, 23 of them in bins, `quivers_free` 1)
local function held_by_unit(it)
    local ok, u = pcall(dfhack.items.getHolderUnit, it)
    return ok and u ~= nil
end

local function free_quivers(claimed)
    local out = {}
    -- (0.105.0 review) only quivers on DF's unassigned list (as for weapons),
    -- never one built in or an artifact
    local eq = equipment_lists()
    local una = eq and eq_ids(eq, 'items_unassigned', 'QUIVER') or {}
    -- (0.105.113 item11) or on neither list, as free_bolts takes bolts: C's 12
    -- spare quivers (9 loose, 3 in bins) were on neither, quivers_free 0, and
    -- 5 of its 10 crossbow soldiers went without one (no bolts carried)
    local asg = eq and eq_ids(eq, 'items_assigned', 'QUIVER') or nil
    pcall(function()
        for _, it in ipairs(gear_items('QUIVER')) do
            local f = it.flags
            if (una[it.id] or (asg ~= nil and not asg[it.id])) and not (claimed[it.id] or f.forbid or f.owned or f.trader or f.removed or f.garbage_collect
                    or f.dump or f.hostile or f.in_job or f.construction
                    or f.in_building or f.artifact) and not (f.in_inventory and held_by_unit(it)) then
                table.insert(out, it)
            end
        end
    end)
    return out
end

-- (i10) The place's soldier is on the map (alive, active). DF clears the
-- quiver field of a place whose soldier is away, so one given there is lost
-- to the assigned list (B: the same 2 away soldiers' places given a quiver
-- 80 times in 2 hours, the free ones 3 -> 0). Unreadable: taken as there.
local function soldier_here(pos)
    local hf = df.historical_figure.find(pos.occupant)
    if not hf or hf.unit_id == nil or hf.unit_id == -1 then return false end
    local u = df.unit.find(hf.unit_id)
    if not u then return false end
    local okd, dead = pcall(dfhack.units.isDead, u)
    if okd and dead then return false end
    local oka, active = pcall(dfhack.units.isActive, u)
    if oka and active == false then return false end
    return true
end

-- (i10) Is the place's quiver on its own list of items to carry
-- (`assigned_items`)? A soldier fetches only what is there: in D and F
-- (24 Nov, both crossbow squads training) every quiver on the list was
-- carried and none of the 10 set on the place's field alone (as
-- assign_quivers set them). nil when the list can't be read.
local function quiver_listed(pos, qid)
    local ok, r = pcall(function()
        for _, id in ipairs(pos.equipment.assigned_items) do
            if id == qid then return true end
        end
        return false
    end)
    if ok then return r end
    return nil
end

-- (i10) `ranged_places` counts soldiers on the map only (`ranged_away` the
-- others); `quivers_unlisted` the quivers on a place's field and not on its
-- list of items to carry (assign_quivers puts them there).
function quiver_report()
    local out = {ranged_places = 0, quivers_assigned = 0, quivers_carried = 0, quivers_free = 0,
                 quivers_unlisted = 0, ranged_away = 0}
    local fort = U.fort_entity()
    if not fort then return out end
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        for _, pos in ipairs(sq and sq.positions or {}) do
            if pos.occupant ~= -1 and ranged_place(pos) and not soldier_here(pos) then
                out.ranged_away = out.ranged_away + 1
            elseif pos.occupant ~= -1 and ranged_place(pos) then
                out.ranged_places = out.ranged_places + 1
                local okq, qid = pcall(function() return pos.equipment.quiver end)
                if okq and qid ~= nil and qid ~= -1 then
                    out.quivers_assigned = out.quivers_assigned + 1
                    if quiver_listed(pos, qid) == false then out.quivers_unlisted = out.quivers_unlisted + 1 end
                    pcall(function()
                        local it = df.item.find(qid)
                        local u = it and dfhack.items.getHolderUnit(it)
                        local hf = df.historical_figure.find(pos.occupant)
                        if u and hf and u.id == hf.unit_id then out.quivers_carried = out.quivers_carried + 1 end
                    end)
                end
            end
        end
    end
    out.quivers_free = #free_quivers(quiver_claims())
    return out
end

-- (item14) Each crossbow soldier on the map, place by place: where the
-- crossbow on his weapon entry is, where his quiver is, the bolts in it, and
-- whether this month's schedule has him on duty. 5 Dec, A/B/E/F: 10-12
-- crossbows, 10 crossbow places, 4-8 quivers given, ranged_armed and
-- quivers_carried 0 (C and D, same code: 10 and 8-9), and the counts alone
-- can't say off duty (DF's staggered months off; gear put away) from gear
-- left on a raid, out of reach or never fetched.
-- where: 'held' (the soldier; ':Mode' when not wielded as a weapon), 'other
-- unit', 'in a bin', 'in a building', 'in a job', 'on the ground', 'off the
-- map' (removed), 'gone', else 'elsewhere'; '+forbidden', '+unreachable'.
local function item_where(it, u)
    if not it then return 'gone' end
    local f = it.flags or {}
    if f.removed then return 'off the map' end
    local w
    if f.in_inventory then
        local okh, h = pcall(dfhack.items.getHolderUnit, it)
        if okh and h then
            if u and h.id == u.id then
                w = 'held'
                pcall(function()
                    for _, inv in ipairs(u.inventory) do
                        if inv.item.id == it.id then
                            local m = inv_mode_name(inv.mode)
                            if m ~= 'Weapon' then w = 'held:' .. tostring(m) end
                        end
                    end
                end)
            else
                w = 'other unit'
            end
        else
            local okc, c = pcall(dfhack.items.getContainer, it)
            w = (okc and c) and 'in a bin' or 'elsewhere'
        end
    elseif f.in_building then w = 'in a building'
    elseif f.in_job then w = 'in a job'
    elseif f.on_ground then w = 'on the ground'
    else w = 'elsewhere' end
    if f.forbid then w = w .. '+forbidden' end
    if w:sub(1, 4) ~= 'held' and u then
        pcall(function()
            local ux, uy, uz = dfhack.units.getPosition(u)
            local ix, iy, iz = dfhack.items.getPosition(it)
            if ux and ix and not dfhack.maps.canWalkBetween(xyz2pos(ux, uy, uz), xyz2pos(ix, iy, iz)) then
                w = w .. '+unreachable'
            end
        end)
    end
    return w
end

-- this month's orders for the place: 'train', 'order' (another), 'none'
-- (no order takes him: off duty this month), nil unreadable
local function month_duty(sq, pi)
    local ok, r = pcall(function()
        local idx = sq.cur_routine_idx
        local month = math.floor(df.global.cur_year_tick / 33600)
        local mo = nil
        pcall(function() mo = sq.schedule.routine[idx].month[month] end)
        if mo == nil then mo = sq.schedule[idx][month] end
        local r = 'none'
        -- (0.118) who is on it: DF's own hand-out of the month's orders (order_assignments); `positions` names only those
        -- asked for by place, none on "Constant training" (games 7, 8: 10 of 10 'duty none' while they trained)
        local oka, on = pcall(function() return pi < #mo.order_assignments and mo.order_assignments[pi].assigned_order_idx end)
        for oi, so in ipairs(mo.orders) do
            local okp, mine = pcall(function() return so.positions[pi] end)
            if oka and type(on) == 'number' and on >= 0 then okp, mine = true, on == oi end
            if not okp or mine ~= false then
                local okt, ty = pcall(function() return so.order:getType() end)
                r = (okt and ty == df.squad_order_type.TRAIN and r ~= 'order') and 'train' or 'order'
            end
        end
        return r
    end)
    return ok and r or nil
end

-- (106 gear) Does this month of the squad's routine put it in uniform? false:
-- civilian clothes (df.squad.xml: squad_schedule_entry.uniform_mode, None -1,
-- Regular 0, Civilian 1: "Staggered training" has blocks of such months, "Off
-- duty" all twelve); true: the uniform; nil: unreadable.
CIVILIAN_MODE = 1
function month_dressed(sq)
    local ok, mode = pcall(function()
        local month = math.floor(df.global.cur_year_tick / 33600)
        return sq.schedule.routine[sq.cur_routine_idx].month[month].uniform_mode
    end)
    if not ok or mode == nil then return nil end
    if type(mode) == 'string' then return mode ~= 'Civilian' end
    if type(mode) ~= 'number' then return nil end
    return mode ~= CIVILIAN_MODE
end

function ranged_report()
    local out = {why = {}, detail = {}}
    local fort = U.fort_entity()
    if not fort then return out end
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        local units = 0
        pcall(function()
            for _, a in ipairs(sq.ammo.ammunition) do
                for _, id in ipairs(a.assigned) do
                    pcall(function() units = units + (df.item.find(id):getStackSize() or 1) end)
                end
            end
        end)
        for pi, pos in ipairs(sq and sq.positions or {}) do
            if pos.occupant ~= -1 and ranged_place(pos) and soldier_here(pos) then
                local hf = df.historical_figure.find(pos.occupant)
                local u = hf and df.unit.find(hf.unit_id)
                local xb = 'none given'
                pcall(function()
                    for _, spec in ipairs(pos.equipment.uniform[df.uniform_category.weapon]) do
                        if is_ranged_spec(spec, true) then
                            for _, id in ipairs(spec.assigned) do xb = item_where(df.item.find(id), u) end
                        end
                    end
                end)
                local qv, bolts = 'none given', nil
                pcall(function()
                    local qid = pos.equipment.quiver
                    if qid ~= nil and qid ~= -1 then
                        local it = df.item.find(qid)
                        qv = item_where(it, u)
                        bolts = 0
                        for _, a in ipairs(dfhack.items.getContainedItems(it)) do
                            bolts = bolts + (a:getStackSize() or 1)
                        end
                    end
                end)
                local duty = month_duty(sq, pi) or '?'
                for _, k in ipairs({'crossbow ' .. xb, 'quiver ' .. qv, 'duty ' .. duty}) do
                    out.why[k] = (out.why[k] or 0) + 1
                end
                if #out.detail < 12 then
                    table.insert(out.detail, ('squad %d place %d: duty %s, crossbow %s, quiver %s, %s bolts in it, squad bolts %d')
                        :format(sid, pi, duty, xb, qv, tostring(bolts or '-'), units))
                end
            end
        end
    end
    return out
end

-- (0.105.26) Flasks and waterskins: a squad set to carry water (carry_water,
-- ai-military) fills nothing without one. Each soldier's place and its
-- `flask` (df-structures squad_position_equipmentst), and the free ones
-- (DF hands those out itself, but not all: assign_flasks).
-- {flask_places, flasks_assigned, flasks_carried, flasks_free, flasks_fillable}
function flask_report()
    local out = {flask_places = 0, flasks_assigned = 0, flasks_free = 0}
    local fort = U.fort_entity()
    if not fort then return out end
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        for _, pos in ipairs(sq and sq.positions or {}) do
            if pos.occupant ~= -1 then
                out.flask_places = out.flask_places + 1
                local okf, fid = pcall(function() return pos.equipment.flask end)
                if okf and fid ~= nil and fid ~= -1 then
                    out.flasks_assigned = out.flasks_assigned + 1
                    pcall(function()                                   -- (0.111) on him, as quivers_carried
                        local u, hf = dfhack.items.getHolderUnit(df.item.find(fid)), df.historical_figure.find(pos.occupant)
                        if u and hf and u.id == hf.unit_id then out.flasks_carried = (out.flasks_carried or 0) + 1 end
                    end)
                end
            end
        end
    end
    local eq = equipment_lists()
    local una = eq and eq_ids(eq, 'items_unassigned', 'FLASK') or {}
    pcall(function()
        for _, it in ipairs(gear_items('FLASK')) do
            local f = it.flags
            if una[it.id] and not (f.forbid or f.owned or f.trader or f.removed or f.garbage_collect or f.dump
                    or f.hostile or f.in_job or f.construction or f.in_building or f.artifact)
                    and not (f.in_inventory and held_by_unit(it)) then     -- (i10) one in a bin is free
                out.flasks_free = out.flasks_free + 1
            end
        end
    end)
    -- (0.111) DF's own hand-out leaves some out (17 soldiers without one for 21 days, 13 free): what assign_flasks could give
    if out.flasks_free > 0 and out.flasks_assigned < out.flask_places then
        local okd, r = pcall(assign_flasks, true, 50)
        out.flasks_fillable = okd and type(r) == 'table' and r.would_assign or 0
    end
    return out
end

-- (0.111) A free flask or waterskin, the nearest he can walk to, for each soldier on the map without one: the
-- place's `flask` and its list of items to carry, as DF's own are kept (probe-squads, 25 Dec: each given one
-- stands in assigned_items) and as assign_quivers does. A squad set to carry no water is left alone.
function assign_flasks(dry_run, limit)
    local fort, eq = U.fort_entity(), equipment_lists()
    if not fort or not eq then return {ok = false, rejected = true, error = 'no fort, or no equipment lists'} end
    limit = limit or 10
    local una, claimed, pool = eq_ids(eq, 'items_unassigned', 'FLASK'), {}, {}
    local places = {}
    for _, sq in ipairs(fort_squads()) do
        local okc, water = pcall(function() return sq.supplies.carry_water end)
        for _, pos in ipairs(sq.positions) do
            local okf, fid = pcall(function() return pos.equipment.flask end)
            if okf and type(fid) == 'number' and fid ~= -1 then claimed[fid] = true end
            pcall(function() for _, id in ipairs(pos.equipment.assigned_items) do claimed[id] = true end end)
            if okf and fid == -1 and pos.occupant ~= -1 and not (okc and water == 0) and soldier_here(pos) then
                table.insert(places, {pos = pos, sq = sq})
            end
        end
    end
    for _, it in ipairs(#places > 0 and gear_items('FLASK') or {}) do
        local f = it.flags
        if una[it.id] and not claimed[it.id] and not (f.forbid or f.owned or f.trader or f.removed or f.garbage_collect
                or f.dump or f.melt or f.hostile or f.in_job or f.construction or f.in_building or f.artifact)
                and not (f.in_inventory and held_by_unit(it)) then
            local x, y, z = dfhack.items.getPosition(it)
            if x then table.insert(pool, {it = it, pos = xyz2pos(x, y, z)}) end
        end
    end
    local had, n, squads, far = #pool, 0, {}, far_test(true)
    for i = #pool, 1, -1 do
        local p = pool[i].pos
        if far(p.x, p.y, p.z) then table.remove(pool, i) end
    end
    for _, r in ipairs(places) do
        if n >= limit or #pool == 0 then break end
        local u = df.unit.find(df.historical_figure.find(r.pos.occupant).unit_id)
        local x, y, z = dfhack.units.getPosition(u)
        local best, bd
        for i, c in ipairs(x and pool or {}) do
            local d = math.abs(c.pos.x - x) + math.abs(c.pos.y - y) + 3 * math.abs(c.pos.z - z)
            if (not bd or d < bd) and dfhack.maps.canWalkBetween(xyz2pos(x, y, z), c.pos) then best, bd = i, d end
        end
        if best then
            local id = table.remove(pool, best).it.id
            if not dry_run then
                r.pos.equipment.flask = id
                vec_add(r.pos.equipment.assigned_items, id)
                vec_remove(eq.items_unassigned.FLASK, id)
                vec_add(eq.items_assigned.FLASK, id)
                squads[r.sq] = true
            end
            n = n + 1
        end
    end
    if dry_run then return {ok = true, dry_run = true, would_assign = n} end
    if n == 0 then
        return {ok = false, rejected = true, error = #places == 0 and 'every soldier here has a flask or waterskin'
                or had == 0 and 'no free flask or waterskin' or 'no soldier without one can walk to a free flask'}
    end
    for sq in pairs(squads) do pcall(function() sq.ammo.update.flask = true end) end
    pcall(function() df.global.plotinfo.equipment.update.flask = true end)
    return {ok = true, assigned = n, left = #pool}
end

-- (0.118s) The nearest free quiver this place's soldier can walk to, taken out of the pool; nil for none (then the
-- first of the list, fetched once the way opens). That was always given, wherever it lay, beside others in reach: one
-- in a cavern stays on his place for good, and he carries no bolts.
local function near_quiver(pool, pos)
    local u = df.unit.find(df.historical_figure.find(pos.occupant).unit_id)
    local x, y, z = dfhack.units.getPosition(u)
    local best, bd
    for i, it in ipairs(x and pool or {}) do
        local qx, qy, qz = dfhack.items.getPosition(it)
        local d = qx and math.abs(qx - x) + math.abs(qy - y) + 3 * math.abs(qz - z)
        if d and (not bd or d < bd) and dfhack.maps.canWalkBetween(xyz2pos(x, y, z), xyz2pos(qx, qy, qz)) then best, bd = i, d end
    end
    return best and table.remove(pool, best) or nil
end

-- Give each crossbow soldier without one a free quiver: the place's quiver
-- field and (i10) its list of items to carry (`assigned_items`, where DF's
-- own hand-out puts it and the soldier fetches from), and DF told to look
-- at quivers again (its own update flags). (i10) A place whose quiver is on
-- the field alone gets it put on the list (`relisted`); a soldier away
-- from the map is given none (DF clears the field: the quiver was lost).
function assign_quivers(dry_run, limit)
    local fort = U.fort_entity()
    if not fort then return {ok = false, rejected = true, error = 'no fort'} end
    limit = limit or 10
    local pool = free_quivers(quiver_claims())
    local eq = equipment_lists()
    local n, relisted, squads, err = 0, 0, {}, nil
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        for _, pos in ipairs(sq and sq.positions or {}) do
            if n + relisted >= limit or err then break end
            local okq, qid = pcall(function() return pos.equipment.quiver end)
            local here = pos.occupant ~= -1 and ranged_place(pos) and soldier_here(pos)
            if here and okq and qid ~= nil and qid ~= -1 and quiver_listed(pos, qid) == false
                    and df.item.find(qid) ~= nil then            -- (never a quiver that is gone)
                if not dry_run then
                    local okl = pcall(function()
                        vec_add(pos.equipment.assigned_items, qid)
                        if eq then
                            vec_remove(eq.items_unassigned.QUIVER, qid)
                            vec_add(eq.items_assigned.QUIVER, qid)
                        end
                    end)
                    if okl then squads[sid] = true; relisted = relisted + 1 end
                else
                    relisted = relisted + 1
                end
            elseif here and okq and qid == -1 and #pool > 0 then
                local it = near_quiver(pool, pos) or table.remove(pool, 1)
                if not dry_run then
                    -- (0.105.0 review) the field's name is read from df-structures, not
                    -- seen in 53.16: a wrong one is reported, not raised; the quiver
                    -- moves to the assigned list as assign_weapons moves a weapon
                    local okw, werr = pcall(function()
                        pos.equipment.quiver = it.id
                        vec_add(pos.equipment.assigned_items, it.id)
                        if eq then
                            vec_remove(eq.items_unassigned.QUIVER, it.id)
                            vec_add(eq.items_assigned.QUIVER, it.id)
                        end
                    end)
                    if okw then squads[sid] = true
                    else err = tostring(werr):sub(1, 160) end
                end
                if not err then n = n + 1 end
            end
        end
    end
    if err and n == 0 and relisted == 0 then
        return {ok = false, error = "this DF's squad places take no quiver this way: " .. err}
    end
    if n == 0 and relisted == 0 then
        return {ok = false, rejected = true, error = #pool == 0 and 'no free quiver' or 'every crossbow soldier has a quiver'}
    end
    if dry_run then return {ok = true, dry_run = true, would_assign = n, would_relist = relisted} end
    for sid in pairs(squads) do
        pcall(function() df.squad.find(sid).ammo.update.quiver = true end)      -- (0.105.0 review: in a pcall)
    end
    pcall(function() df.global.plotinfo.equipment.update.quiver = true end)
    return {ok = true, assigned = n, relisted = relisted, left = #pool, error = err}
end

-- (r2h4) the bolts a list of item ids holds (stack sizes summed; an id
-- that is gone counts nothing)
local function stack_units(ids)
    local n = 0
    for _, id in ipairs(ids) do
        pcall(function()
            local it = df.item.find(id)
            if it then n = n + (it:getStackSize() or 1) end
        end)
    end
    return n
end

-- (0.118y) {bolt stack id = the man's place} of what the squad's men carry in their quivers
local function in_quivers(sq)
    local out = {}
    for p, pos in ipairs(sq.positions) do
        local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
        local u = hf and df.unit.find(hf.unit_id)
        for _, inv in ipairs(u and u.inventory or {}) do
            if inv.item:getType() == df.item_type.QUIVER then
                for _, it in ipairs(dfhack.items.getContainedItems(inv.item)) do out[it.id] = p end
            end
        end
    end
    return out
end

-- A crossbow squad's bolts: its ammunition entries, the bolts wanted and
-- those DF has assigned. nil for a squad that doesn't shoot.
-- (r2h4) `units`: the bolts on the entries' assigned lists (`assigned` counts
-- stacks: 25 bolts are one item), so wanted and units compare
function squad_ammo(sq)
    local shoots = false
    for _, pos in ipairs(sq.positions) do
        if ranged_place(pos) then shoots = true break end
    end
    if not shoots then return nil end
    -- (item2) reserve / reserve_units: the combat-only entries (0: none; said so the brain knows the bridge splits)
    local out = {specs = 0, wanted = 0, assigned = 0, items = 0, units = 0, reserve = 0, reserve_units = 0,
                 raises = true}     -- (0.109.1) split_bolts raises a reserve that is there
    local kinds = {train = 0, reserve = 0}     -- (0.114) the metal among them; not said when a stack can't be read
    local whole = pcall(function()
        for _, a in ipairs(sq.ammo.ammunition) do
            out.specs = out.specs + 1
            out.wanted = out.wanted + (a.amount or 0)
            out.assigned = out.assigned + #a.assigned
            out.units = out.units + stack_units(a.assigned)
            -- (item2) a combat-only entry (split_bolts): the bolts kept from the range
            local okf, co = pcall(function() return a.flags.use_combat and not a.flags.use_training end)
            if okf and co then
                out.reserve = out.reserve + (a.amount or 0)
                out.reserve_units = out.reserve_units + stack_units(a.assigned)
            end
            local k = okf and co and 'reserve' or 'train'
            for _, id in ipairs(a.assigned) do
                local it = kinds and df.item.find(id)
                if it then
                    local okm, m = pcall(metal_token, it)
                    if not okm then kinds = nil
                    elseif m then kinds[k] = kinds[k] + (it:getStackSize() or 1) end
                end
            end
        end
        out.items = #sq.ammo.ammo_items
    end)
    if whole and kinds then out.train_metal, out.reserve_metal = kinds.train, kinds.reserve end
    -- (0.118y) the metal bolts among the range's that a man carries: he may shoot with them in a fight too
    local okq, lent = pcall(function()
        local held, n = in_quivers(sq), 0
        for _, a in ipairs(sq.ammo.ammunition) do
            for _, id in ipairs(a.flags.use_training and a.assigned or {}) do
                local it = held[id] and df.item.find(id)
                if it and metal_token(it) then n = n + (it:getStackSize() or 1) end
            end
        end
        return n
    end)
    if okq and out.train_metal then out.lent = lent end
    return out
end

-- (r2h4) Bolts DF never hands out. The 15-16 Nov run (0.105.55): every
-- crossbow squad had its bolts entry (set_bolts, 500 wanted) and none
-- assigned (A with 500 bolts in stock, C 508, D 304, E 449: `ammo.assigned`
-- 0), so no soldier ever had a bolt in his quiver (`power.ranged` 0 in all
-- 14 squads). DF fills an entry only when its equipment update runs (the
-- update flags), and the entry was set before the bolts were made: B's
-- squad, set while 11 stacks lay free, got those 11 and no more. Weapons
-- had the same lazy hand-out (assign_weapons, 0.104.60). Here the free bolts
-- go onto the entries as DF's own assignment puts them: the entry's
-- `assigned` list, from DF's unassigned list to its assigned one; then the
-- update flags, so DF has the soldiers fetch them into their quivers.
BOLTS_ID = 'ITEM_AMMO_BOLTS'

local function is_bolts(it)
    local ok, id = pcall(function() return it.subtype.id end)
    return ok and id == BOLTS_ID
end

-- every bolt stack an ammunition entry claims (any squad's, the hunters')
local function ammo_claims()
    local c = {}
    for _, sq in ipairs(fort_squads()) do
        pcall(function()
            for _, a in ipairs(sq.ammo.ammunition) do
                for _, id in ipairs(a.assigned) do c[id] = true end
            end
        end)
    end
    pcall(function()
        for _, a in ipairs(df.global.plotinfo.equipment.hunter_ammunition) do
            for _, id in ipairs(a.assigned) do c[id] = true end
        end
    end)
    return c
end

-- The free bolt stacks no entry claims: {it, units, listed} (listed: on
-- DF's unassigned list; else on no list at all, as a new stack DF has not
-- filed). Never one forbidden, for the dump or to melt, in a job, carried,
-- a trader's or an enemy's, or one waiting on the "unmanifested" list.
local BOLT_OK = {}
function free_bolts()
    local out = {}
    local eq = equipment_lists()
    local una, asg, unm = {}, {}, {}
    if eq then
        pcall(function() una = id_set(eq.items_unassigned.AMMO) end)
        pcall(function() asg = id_set(eq.items_assigned.AMMO) end)
        pcall(function() unm = id_set(eq.items_unmanifested.AMMO) end)
    end
    local claimed, far = ammo_claims(), far_test(false)
    pcall(function() for id in pairs(reqscript('ai-thrower-feed').held()) do claimed[id] = true end end)      -- (0.118n2) the bolt thrower's
    pcall(function() for id in pairs(reqscript('ai-bolt-store').held()) do claimed[id] = true end end)
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.AMMO) do
            local f = it.flags
            if is_bolts(it) and not claimed[it.id] and not unm[it.id] and not f.melt
                    and U.item_free(it, BOLT_OK) and (una[it.id] or not asg[it.id])
                    and not (f.on_ground and far(dfhack.items.getPosition(it))) then     -- (0.109.1) a hauler's first
                table.insert(out, {it = it, units = it:getStackSize() or 1, listed = una[it.id] and true or false})
            end
        end
    end)
    return out
end

-- the bolts the fort's free stacks hold, for the gear report
function bolts_free_count()
    local n = 0
    for _, b in ipairs(free_bolts()) do n = n + b.units end
    return n
end

-- (0.118t) The bolts counted in the fort that no squad lists and free_bolts leaves out, by why: {why = bolts}. B, 258-259: 640 of 805
-- for five seasons, and no report said what held them (they came with 32 loose quivers after a goblin army).
function bolts_idle_why()
    local out, free = {}, {}
    for _, b in ipairs(free_bolts()) do free[b.it.id] = true end
    local claimed, eq, unm, asg = ammo_claims(), equipment_lists(), {}, {}
    if eq then
        pcall(function() unm = id_set(eq.items_unmanifested.AMMO) end)
        pcall(function() asg = id_set(eq.items_assigned.AMMO) end)
    end
    for _, it in ipairs(df.global.world.items.other.AMMO) do
        local f = it.flags
        if is_bolts(it) and not claimed[it.id] and not free[it.id]
                and not (f.forbid or f.garbage_collect or f.trader or f.removed or f.dump or f.hostile) then
            local why = U.item_unfree(it, BOLT_OK) or f.melt and 'melt' or unm[it.id] and 'unmanifested'
                or asg[it.id] and 'assigned, on no list' or 'far or kept'
            local okq, box = pcall(dfhack.items.getContainer, it)
            if okq and box and df.item_type[box:getType()] == 'QUIVER' then why = why .. ', in a quiver' end
            out[why] = (out[why] or 0) + (it:getStackSize() or 1)
        end
    end
    return out
end

-- Hand free bolts to the crossbow squads' entries short of their amount (at
-- most `limit` stacks a call). {ok, stacks, bolts, squads} or a refusal.
function assign_bolts(dry_run, limit)
    local fort = U.fort_entity()
    if not fort then return {ok = false, rejected = true, error = 'no fort'} end
    limit = limit or 20
    local pool = free_bolts()
    local eq = equipment_lists()
    local stacks, units, squads, short = 0, 0, {}, 0
    local order, here = {}, {}
    for _, sid in ipairs(fort.squads) do here[sid] = true end
    local ok, priority = pcall(function() return reqscript('ai-bolt-store').priority() end)
    for _, sid in ipairs(ok and priority or {}) do
        if here[sid] then
            order[#order + 1] = sid
            here[sid] = nil
        end
    end
    for _, sid in ipairs(fort.squads) do if here[sid] then order[#order + 1] = sid end end
    for _, sid in ipairs(order) do
        local sq = df.squad.find(sid)
        local okv, specs = pcall(function() return sq.ammo.ammunition end)
        for _, a in ipairs((sq and okv and specs) or {}) do
            local okt, fits = pcall(function()
                return a.item_type == df.item_type.AMMO
            end)
            local have = stack_units(a.assigned)
            local want = tonumber(a.amount) or 0
            if okt and fits and have < want then
                short = short + 1
                while have < want and stacks < limit and #pool > 0 do
                    local b = table.remove(pool, 1)
                    if not dry_run then
                        vec_add(a.assigned, b.it.id)      -- (0.114) in id order: df-structures marks the list 'binary'
                        if eq then
                            pcall(function()
                                vec_remove(eq.items_unassigned.AMMO, b.it.id)
                                vec_add(eq.items_assigned.AMMO, b.it.id)
                            end)
                        end
                    end
                    have, stacks, units = have + b.units, stacks + 1, units + b.units
                    squads[sid] = (squads[sid] or 0) + b.units
                end
            end
        end
    end
    if stacks == 0 then
        return {ok = false, rejected = true,
                error = short == 0 and 'every crossbow squad has its bolts' or 'no free bolts in a stockpile'}
    end
    local by = {}
    for sid, n in pairs(squads) do by[tostring(sid)] = n end
    if dry_run then return {ok = true, dry_run = true, would_assign = units, stacks = stacks, squads = by} end
    for sid in pairs(squads) do
        pcall(function()
            local sq = df.squad.find(sid)
            sq.ammo.update.ammo = true
            sq.ammo.update.quiver = true
        end)
    end
    pcall(function()
        df.global.plotinfo.equipment.update.ammo = true
        df.global.plotinfo.equipment.update.quiver = true
    end)
    return {ok = true, stacks = stacks, bolts = units, squads = by, left = #pool}
end

-- Bolts for a crossbow squad with no ammunition entry (a uniform the player
-- or an older AI set): one entry, BOLTS_PER_SOLDIER each.
function squad_bolts(squad_id, dry_run)
    local sq = M.fort_squad(squad_id)
    if not sq then return {ok = false, rejected = true, error = 'no such squad in this fort'} end
    local a = squad_ammo(sq)
    if not a then return {ok = false, rejected = true, error = 'the squad has no crossbows'} end
    if a.specs > 0 then return {ok = false, rejected = true, error = 'the squad already has bolts set'} end
    local n = M.BOLTS_PER_SOLDIER * math.max(1, #sq.positions)
    if dry_run then return {ok = true, dry_run = true, bolts = n} end
    local ok, err = M.set_bolts(sq, n)
    if not ok then return {ok = false, error = tostring(err)} end
    return {ok = true, bolts = n}
end

-- (0.109.1) The combat-only entry raised by `more` bolts, taken from the training entry: a reserve is split off once, for
-- the soldiers of that day (B: 25 bolts for one, and still 25 with ten soldiers six years on).
function raise_reserve(sq, more, dry_run)
    local res, src
    for _, e in ipairs(sq.ammo.ammunition) do
        pcall(function()
            if e.item_type ~= df.item_type.AMMO then return end
            if not e.flags.use_training then res = res or (e.flags.use_combat and e or nil)
            elseif (e.amount or 0) > more then src = src or e end
        end)
    end
    if not res or not src then
        return {ok = false, rejected = true, error = 'no training entry with more than ' .. more .. ' bolts to take them from'}
    end
    local want = res.amount + more
    if dry_run then return {ok = true, dry_run = true, reserve = want, training = src.amount - more} end
    res.amount, src.amount = want, src.amount - more
    local moved, units, have = 0, 0, stack_units(res.assigned)
    for i = #src.assigned - 1, 0, -1 do
        if have + units >= want then break end
        local id = src.assigned[i]
        local n = stack_units({id})
        if n > 0 then
            src.assigned:erase(i)
            vec_add(res.assigned, id)      -- (0.114) in id order, as DF searches it
            units, moved = units + n, moved + 1
        end
    end
    pcall(function()
        sq.ammo.update.ammo = true
        sq.ammo.update.quiver = true
        df.global.plotinfo.equipment.update.ammo = true
        df.global.plotinfo.equipment.update.quiver = true
    end)
    return {ok = true, reserve = want, training = src.amount, moved_stacks = moved, moved_bolts = units, raised = more}
end

-- (item2) A war stock the range doesn't shoot away. A, the War-hold (25 Nov):
-- 10 crossbow soldiers training at their range with live bolts, 125 -> 61 ->
-- 19 -> 0 in an hour, the squad's one entry (combat and training) emptied
-- while the goblins were at war with the fort. Here the squad's entry is
-- split: a combat-only entry of `reserve` bolts first (assign_bolts fills the
-- entries in order, so the reserve is filled before the range's), and the old
-- entry keeps the rest of the amount for combat and training. The stacks
-- already on the old entry move to the reserve until it is full. DF's own
-- squad ammunition flags (df.squad_ammo_spec use_combat / use_training).
function split_bolts(squad_id, reserve, dry_run)
    local sq = M.fort_squad(squad_id)
    if not sq then return {ok = false, rejected = true, error = 'no such squad in this fort'} end
    local a = squad_ammo(sq)
    if not a then return {ok = false, rejected = true, error = 'the squad has no crossbows'} end
    reserve = tonumber(reserve) or 0
    if a.reserve > 0 then
        if reserve > a.reserve then return raise_reserve(sq, reserve - a.reserve, dry_run) end
        return {ok = false, rejected = true, error = 'the squad already keeps a combat-only reserve'}
    end
    local v = sq.ammo.ammunition
    local src
    for i = 0, #v - 1 do
        local e = v[i]
        local ok, fits = pcall(function()
            return e.item_type == df.item_type.AMMO and e.flags.use_training and (e.amount or 0) > reserve
        end)
        if ok and fits then src = e break end
    end
    if not src then
        return {ok = false, rejected = true, error = 'no training entry with more than ' .. reserve .. ' bolts to split'}
    end
    if dry_run then return {ok = true, dry_run = true, reserve = reserve, training = src.amount - reserve} end
    local spec = df.squad_ammo_spec:new()
    spec.item_type = src.item_type
    spec.item_subtype = src.item_subtype
    pcall(function() spec.material_class = src.material_class end)
    spec.mattype, spec.matindex = src.mattype, src.matindex
    spec.amount = reserve
    spec.flags.use_combat = true
    spec.flags.use_training = false
    -- the stacks the old entry holds, onto the reserve until it is full
    local moved, units = 0, 0
    for i = #src.assigned - 1, 0, -1 do
        if units >= reserve then break end
        local id = src.assigned[i]
        local n = stack_units({id})
        if n > 0 then
            src.assigned:erase(i)
            vec_add(spec.assigned, id)
            units, moved = units + n, moved + 1
        end
    end
    src.amount = src.amount - reserve
    v:insert(0, spec)
    pcall(function()
        sq.ammo.update.ammo = true
        sq.ammo.update.quiver = true
        df.global.plotinfo.equipment.update.ammo = true
        df.global.plotinfo.equipment.update.quiver = true
    end)
    return {ok = true, reserve = reserve, training = src.amount, moved_stacks = moved, moved_bolts = units}
end

-- (0.114 bolts) The reserve set to `reserve` bolts and the stacks put right: metal on it first, then the wood and bone
-- it holds already until it is full; the range's entry has the rest (of its own wood and bone only what fills the
-- reserve to its half). B, 25 Dec: DF filled the range's entry alone, and 27 lots of iron were shot there in 127 days
-- while the reserve stood at 283-320 of 400. Both lists written anew in id order: DF searches them by halves
-- (df-structures: 'binary'), and split_bolts had written them the other way round.
-- (0.118y) A man whose quiver holds the fight's bolts alone fetches none to practise with and never stands at the target (B, 27 Dec: the
-- first sort took 8 of 10 men's practice stacks; 0 points in 83 days with 270 bolts on the range's list; in the scene `archers` 1.5 points
-- a man a day, and 20.4 once the stacks they carried counted as the range's). `keep`: a stack of the range's that a man carries
-- stays his; `lend`: a man who carries only the fight's has one of them for the range (soft before metal). Metal so carried counts as the
-- reserve's (squad_ammo's `lent`): the range's entry is for a fight too.
function sort_bolts(squad_id, reserve, dry_run, keep, lend)
    local sq = M.fort_squad(squad_id)
    if not sq then return {ok = false, rejected = true, error = 'no such squad in this fort'} end
    if not squad_ammo(sq) then return {ok = false, rejected = true, error = 'the squad has no crossbows'} end
    local res, src
    for _, e in ipairs(sq.ammo.ammunition) do
        pcall(function()
            if e.item_type ~= df.item_type.AMMO then return end
            if e.flags.use_training then src = src or e elseif e.flags.use_combat then res = res or e end
        end)
    end
    if not res or not src then return {ok = false, rejected = true, error = 'the squad keeps no combat-only reserve yet'} end
    local all = (res.amount or 0) + (src.amount or 0)
    local held = {}
    if keep or lend then
        local okq, h = pcall(in_quivers, sq)
        if not okq then return {ok = false, error = 'the quivers are unread: ' .. tostring(h):sub(1, 120)} end
        held = h
    end
    if reserve < 1 or reserve >= all then return {ok = false, rejected = true, error = 'the reserve must be under the ' .. all .. ' bolts it asks for'} end
    local rows, seen, err = {}, {}, nil
    local lists = {reserve = {}, range = {}}
    for k, e in pairs({reserve = res, range = src}) do
        for _, id in ipairs(e.assigned) do
            local again = seen[id]
            local it = not again and df.item.find(id)
            seen[id] = true
            if not it and not again then
                table.insert(lists[k], id)       -- (a stack not in sight, with a squad off the map: it stays where DF has it)
            elseif it then
                local okm, m = pcall(metal_token, it)
                if not okm then err = tostring(m) end
                table.insert(rows, {id = id, n = it:getStackSize() or 1, metal = m ~= nil, was = k})
            end
        end
    end
    if err then return {ok = false, error = 'the bolts\' material is unread: ' .. err:sub(1, 120)} end
    local his, given, lent = {}, 0, 0             -- {place = a practice stack he carries}
    for _, r in ipairs(rows) do
        if held[r.id] and r.was == 'range' then r.his, his[held[r.id]] = true, r end
    end
    if lend then
        local best = {}
        for _, r in ipairs(rows) do
            local p = held[r.id]
            local b = p and best[p]
            if p and not his[p] and (not b or (r.metal and 1 or 0) < (b.metal and 1 or 0)
                                     or r.metal == b.metal and r.n < b.n) then best[p] = r end
        end
        for _, r in pairs(best) do r.his, given = true, given + 1 end
    end
    for _, r in ipairs(rows) do if r.his and r.metal then lent = lent + r.n end end
    local rank = function(r) return r.metal and 0 or r.was == 'reserve' and 1 or 2 end
    table.sort(rows, function(a, b)
        local ra, rb = rank(a), rank(b)
        if ra ~= rb then return ra < rb end
        if a.n ~= b.n then return a.n > b.n end
        return a.id < b.id
    end)
    local kept, moved, metal_left = lent, 0, 0
    for _, r in ipairs(rows) do
        local to = not r.his and kept < (rank(r) == 2 and reserve / 2 or reserve) and 'reserve' or 'range'
        if to == 'reserve' then kept = kept + r.n elseif r.metal and not r.his then metal_left = metal_left + r.n end
        if to ~= r.was then moved = moved + r.n end
        table.insert(lists[to], r.id)
    end
    if dry_run then return {ok = true, dry_run = true, reserve = reserve, would_move = moved} end
    for k, e in pairs({reserve = res, range = src}) do
        table.sort(lists[k])
        for i = #e.assigned - 1, 0, -1 do e.assigned:erase(i) end
        for _, id in ipairs(lists[k]) do e.assigned:insert('#', id) end
    end
    -- (what is lent is asked for on the range's entry: DF and assign_bolts would fill the reserve with it a second time)
    if lent > 0 then res.amount = math.min(reserve, math.max(25, reserve - lent)) else res.amount = reserve end
    src.amount = all - res.amount
    pcall(function()
        sq.ammo.update.ammo = true
        sq.ammo.update.quiver = true
        df.global.plotinfo.equipment.update.ammo = true
        df.global.plotinfo.equipment.update.quiver = true
    end)
    return {ok = true, reserve = reserve, training = src.amount, moved_bolts = moved, reserve_units = kept, metal_left = metal_left,
            lent = (keep or lend) and lent or nil, men_given = lend and given or nil}
end
