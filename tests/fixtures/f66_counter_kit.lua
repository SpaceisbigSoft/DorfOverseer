local src, uniform_src = ...
local function clone(v)
    if type(v) ~= 'table' then return v end
    local out = {}
    for k, x in pairs(v) do out[k] = clone(x) end
    return out
end

local function vec(data)
    return setmetatable({data = data or {}}, {
        __len = function(v) return #v.data end,
        __index = function(v, k)
            if type(k) == 'number' then return v.data[k + 1] end
            if k == 'insert' then
                return function(_, at, a)
                    if v.fail then error('simulated insertion refusal') end
                    if at == '#' then table.insert(v.data, a) else table.insert(v.data, at + 1, a) end
                end
            end
            if k == 'erase' then
                return function(_, i)
                    if v.fail_erase then error('simulated removal refusal') end
                    table.remove(v.data, i + 1)
                end
            end
        end,
    })
end
local function items(v)
    if type(v) ~= 'table' or not v.data then return ipairs(v) end
    return function(_, k) local x = v[k + 1]; if x ~= nil then return k + 1, x end end, v, -1
end
local function spec()
    return {item = -1, item_type = 1, item_subtype = -1, material_class = -1, mattype = -1,
            matindex = -1, color = -1, indiv_choice = {whole = 0}, assigned = vec(), delete = function() end}
end
local function position(unit)
    return {occupant = unit, equipment = {uniform = {[0] = vec({spec()}), [1] = vec()}, assigned_items = vec()}}
end
local weapon, mail, plate = 'ITEM_WEAPON_HAMMER_WAR', 'ITEM_ARMOR_MAIL_SHIRT', 'ITEM_ARMOR_BREASTPLATE'
local function item(id, tok, ty)
    return {id = id, pos = {x = 1, y = 1, z = 1}, flags = {}, maker_race = 7,
            subtype = {id = tok, armorlevel = 1, minimum_size = 100},
            getType = function() return ty end, getSubtype = function() return id end}
end
local stock = {[50] = item(50, 'ITEM_WEAPON_AXE_BATTLE', 1),
               [51] = item(51, weapon, 1), [52] = item(52, mail, 2), [53] = item(53, plate, 2)}
local eq = {items_unassigned = {WEAPON = vec({51}), ARMOR = vec({52, 53})},
            items_assigned = {WEAPON = vec(), ARMOR = vec()}, update = {}}
local squads = {[10] = {id = 10, positions = vec({position(1)}), orders = vec(), ammo = {update = {}}, cur_routine_idx = 0},
                [20] = {id = 20, positions = vec({position(2), position(3), position(4)}), orders = vec(),
                        ammo = {update = {}}, cur_routine_idx = 1}}
local units = {}
for i = 1, 4 do
    units[i] = {id = i, military = {squad_id = i == 1 and 10 or 20}, job = {}, race = 7, pos = {x = 1, y = 1, z = 1},
                body = {size_info = {size_cur = 200}, body_plan = {body_parts = {[0] = {flags = {UPPERBODY = true}}}}},
                inventory = {}}
end
local function yes() return true end
local function no() return false end
local now, saved = 1000, {}
local refuse_save, fail_undo, mission = false, false, {}
local U = {site_get = function() return clone(saved) end,
           site_put = function(_, b)
               if refuse_save and b.pending and b.pending.phase == 'issued' then
                   if fail_undo then eq.items_assigned.WEAPON.fail_erase = true end
                   return false
               end
               saved = clone(b)
               return true
           end,
           abs_tick = function() return now end, report_units = function() return units end, report_citizens = function() return units end,
           fort_id = function() return 'test' end, fort_entity = function() return {squads = {10, 20}, uniforms = vec()} end,
           item_free = function(it) return not it.flags.forbid end, item_pos = function() return 1, 1, 1 end}
local M = {fort_squad = function(i) return squads[i] end, routine_names = function() return {'Off duty', 'Ready'} end,
           ai_uniforms = function() return {['10'] = 'Metal', ['20'] = 'Metal'} end,
           squad_is_ranged = no, station_marks = function() return {} end}
local marked
local req = {['ai-util'] = U, ['ai-military'] = M, ['ai-military-gear'] = {
                equipment_lists = function() return eq end, metal_token = function() return 'IRON' end,
                put_piece = function(eq, p, sp, it)
                    local ty = it:getType() == 1 and 'WEAPON' or 'ARMOR'
                    sp.assigned:insert('#', it.id)
                    p.equipment.assigned_items:insert('#', it.id)
                    local free = eq.items_unassigned[ty]
                    for i = #free - 1, 0, -1 do if free[i] == it.id then free:erase(i) end end
                    eq.items_assigned[ty]:insert('#', it.id)
                end},
             ['ai-bridge'] = {citizen_anchor = function() return units[1].pos end},
             ['ai-scenario-pr5'] = {kit_watch = function() return marked and clone(marked) end},
             ['ai-army'] = {on_mission = function(sq) if mission[sq.id] == 'unread' then return nil end; return mission[sq.id] == true end},
             ['ai-training-squad'] = {marks = function() return {} end},
             ['ai-feat-muster'] = {soldier_state = function(u) return {ready = u.id ~= 1, ranged = false, bolts = 0} end}}
local df = {global = {plotinfo = {race_id = 7, alerts = {civ_alert_idx = 0}, equipment = eq},
                      world = {raws = {itemdefs = {weapons = vec({{id = weapon, subtype = 51}})}}}},
            item = {find = function(id) return stock[id] end}, unit = {find = function(id) return units[id] end},
            historical_figure = {find = function(id) return {unit_id = id} end},
            uniform_category = {weapon = 0, body = 1, _last_item = 1},
            item_type = {WEAPON = 1, ARMOR = 2, [1] = 'WEAPON', [2] = 'ARMOR'},
            inv_item_role_type = {Weapon = 1, Worn = 2, Strapped = 3, Hauled = 4},
            unit_labor = {FORGE_WEAPON = 1, FORGE_ARMOR = 2},
            squad_uniform_spec = {new = spec}}
local hack = {units = {isActive = yes, isAlive = yes, isDead = no, isCitizen = yes,
                      isInvader = no, isGreatDanger = no, computeMovementSpeed = function() return 1000 end},
              maps = {getTileType = function() return 1 end, canWalkBetween = yes}}
local function kit()
    local env = setmetatable({ipairs = items, df = df, dfhack = hack, reqscript = function(k) return assert(req[k], k) end,
                              xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end}, {__index = _G})
    assert(load(src, 'counter-kit', 't', env))()
    return env
end
local K = kit()
local a = {mode = 'issue', squad_id = 10, weapon = weapon, plate = true, members = 1, controls = {20}, minimum = 3, required = 3, seen = now,
           dry_run = true, signature = 'test fitting'}
local v, b = squads[10].positions[0].equipment.uniform[0], squads[10].positions[0].equipment.uniform[1]
assert(K.report().free[weapon] == 1)
stock[51].flags.melt = true
assert(K.report().free[weapon] == 0 and not K.act(a).ok)
stock[51].flags.melt = false
mission[20] = true
assert(not K.act(a).ok)
mission[10], mission[20] = 'unread', nil
assert(not K.act(a).ok)
mission[10] = nil
a.required = 4
assert(not K.act(a).ok)
a.required = 3
eq.items_unassigned.ARMOR = vec({52})
assert(not K.act(a).ok and v[0].item == -1 and #b == 0)
eq.items_unassigned.ARMOR = vec({52, 53})
assert(K.act(a).ok and v[0].item == -1 and #b == 0 and not next(saved))
a.dry_run, b.fail = false, true
assert(not K.act(a).ok and v[0].item == -1 and #b == 0 and not saved.pending)
b.fail = nil
local candidate = squads[10].positions[0]
eq.items_assigned.WEAPON:insert('#', 50)
candidate.equipment.assigned_items:insert('#', 50)
v[0].assigned:insert('#', 50)
v[0].item = 50
refuse_save = true
assert(not K.act(a).ok and v[0].item == 50 and v[0].assigned[0] == 50 and #b == 0)
assert(eq.items_assigned.WEAPON[0] == 50 and eq.items_unassigned.WEAPON[0] == 51)
refuse_save = false
-- A second persistence failure plus a failed vector undo must survive a Lua reload.
refuse_save, fail_undo = true, true
local torn = K.act(a)
assert(not torn.ok and not torn.restored and saved.pending.phase == 'prepared')
eq.items_assigned.WEAPON.fail_erase, refuse_save, fail_undo = false, false, false
K = kit()
assert(K.report().pending.phase == 'prepared' and not K.act(a).ok)
assert(K.act({squad_id = 10, mode = 'cancel', at = 1000}).restored)
assert(not saved.pending and v[0].item == 50 and #eq.items_assigned.WEAPON == 1 and eq.items_assigned.WEAPON[0] == 50)

local function torn_write()
    refuse_save, fail_undo, a.seen = true, true, now
    local r = K.act(a)
    assert(not r.ok and not r.restored and saved.pending.phase == 'prepared')
    eq.items_assigned.WEAPON.fail_erase, refuse_save, fail_undo = false, false, false
end

-- A vacancy independently proves that the old roster no longer owns the slot.
torn_write()
local started = now
candidate.occupant, now, K = -1, now + 18000, kit()
assert(K.report().pending.lost and not K.protected(10))
assert(K.act({squad_id = 10, mode = 'cancel', at = started, retire = true}).abandoned)
assert(not saved.pending and not saved.orphans and not K.protected(10) and not saved.policy)
assert(eq.items_assigned.WEAPON[0] == 50 and #eq.items_assigned.WEAPON == 1 and eq.items_unassigned.WEAPON[0] == 51)
candidate.occupant = 1

-- A successor can legitimately claim one of the torn IDs. Leave its kit and that binding to the ordinary owner.
torn_write()
local successor = position(9)
successor.equipment.uniform[0][0].item = 51
successor.equipment.uniform[0][0].assigned.data = {51}
successor.equipment.assigned_items.data = {51}
squads[10].positions.data[1] = successor
started, now, K = now, now + 18000, kit()
assert(K.report().pending.lost and not K.protected(10))
assert(K.act({squad_id = 10, mode = 'cancel', at = started, retire = true}).abandoned)
assert(not saved.pending and not K.protected(10) and #saved.orphans == 1 and saved.orphans[1].id == 51)
assert(K.act({mode = 'retire'}).ok and successor.equipment.uniform[0][0].item == 51)
assert(successor.equipment.assigned_items[0] == 51 and successor.equipment.uniform[0][0].assigned[0] == 51)
eq.items_unassigned.WEAPON.data, now = {}, now + 8400
assert(K.act({mode = 'orphans'}).ok and not saved.orphans)
squads[10].positions.data[1] = candidate
a.seen = now

-- A forbidden retained hammer must neither count as assigned stock nor pass the issue preflight.
v[0].assigned.data, v[0].item, candidate.equipment.assigned_items.data = {51}, 51, {51}
eq.items_assigned.WEAPON.data, eq.items_unassigned.WEAPON.data = {51}, {50}
stock[51].flags.forbid = true
assert(not (K.report().assigned['10'] or {})[weapon] and not K.act(a).ok)
stock[51].flags.forbid = false
v[0].assigned.data, v[0].item, candidate.equipment.assigned_items.data = {50}, 50, {50}
eq.items_assigned.WEAPON.data, eq.items_unassigned.WEAPON.data = {50}, {51}
assert(K.act(a).ok and K.act(a).replayed and v[0].item == 51 and eq.items_unassigned.WEAPON[0] == 50)
assert(K.act({squad_id = 10, mode = 'cancel', at = now}).restored)
assert(v[0].item == 50 and v[0].assigned[0] == 50 and #b == 0 and eq.items_assigned.WEAPON[0] == 50)
assert(K.act(a).ok)
b.fail_erase = true
local cancel = K.act({squad_id = 10, mode = 'cancel', at = now})
assert(cancel.ok and cancel.restored == false and not saved.pending)
assert(v[0].item == 51 and v[0].assigned[0] == 51 and b[0].item == 52 and b[1].item == 53)
b.fail_erase = nil
-- Start a fresh, identical scenario once the ordinary owner has put the old kit back.
v[0].assigned.data, v[0].item, b.data = {50}, 50, {}
candidate.equipment.assigned_items.data = {50}
eq.items_assigned.WEAPON.data, eq.items_unassigned.WEAPON.data = {50}, {51}
eq.items_assigned.ARMOR.data, eq.items_unassigned.ARMOR.data = {}, {52, 53}
assert(K.act(a).ok and v[0].item == 51 and b[0].item == 52 and b[1].item == 53)
started = now
K, now = kit(), now + 100
assert(K.report().pending.worn == false and K.report().assigned['10'][weapon] == 1 and K.protected(10) and not K.protected(20))
local u = units[1]
u.inventory = {{item = stock[51], mode = 4}, {item = stock[52], mode = 2, body_part_id = 0},
               {item = stock[53], mode = 2, body_part_id = 0}}
assert(K.report().pending.worn == false)
u.inventory[1].mode = 1
assert(K.report().pending.worn == true)
local finish = {squad_id = 10, mode = 'finish', at = started, controls = {20}, minimum = 3, required = 3}
mission[20] = true
assert(not K.act(finish).ok and saved.pending and not saved.done['10'])
mission[20], mission[10] = nil, 'unread'
assert(not K.act(finish).ok and saved.pending and not saved.done['10'])
mission[10] = nil
marked = {run = 'probe', squad = 10, start = started - 1, reloaded = false}
local kit_receipt = K.report().pending.receipt
local decision = {run = 'probe', squad = 10, at = started, seen = now, receipt = kit_receipt, worn = true, eligible = false}
local wrong = clone(decision)
wrong.receipt = 'another kit'
assert(not K.act({mode = 'observe', squad_id = 10, at = started, dispatch = wrong}).ok)
assert(K.act({mode = 'observe', squad_id = 10, at = started, dispatch = decision}).ok)
assert(K.dispatch_witness('probe', 10, started, kit_receipt).before == now)
assert(not K.act(finish).ok and saved.pending)
marked.reloaded, now = true, now + 100
decision.seen, finish.dispatch = now, decision
assert(K.act(finish).ok)
K, now = kit(), now + 100
assert(K.dispatch_witness('probe', 10, started, kit_receipt).worn_after == now - 100)
decision.seen, decision.eligible = now, true
assert(K.act({mode = 'observe', squad_id = 10, at = started, dispatch = decision}).ok)
assert(K.dispatch_witness('probe', 10, started, kit_receipt).first_eligible == now)
assert(K.report().pending == nil and K.report().done['10'].rows[1].weapon == 51)
assert(squads[20].positions[0].equipment.uniform[0][0].item == -1)
local E = setmetatable({MILITARY_PART_LOCALS = {U = U}, fort_squad = M.fort_squad, ai_uniforms = M.ai_uniforms,
                        df = df, dfhack = hack, ipairs = items,
                        reqscript = function() return K end}, {__index = _G})
assert(load(uniform_src, 'uniforms', 't', E))()
assert(E.set_uniform(10, 'metal', true).error == 'the squad has its own counter-kit')
assert(E.set_uniform_weapon(10, weapon, true).error == 'the squad has its own counter-kit')
assert(K.act({mode = 'retire'}).ok and not K.protected(10))
assert(E.set_uniform(10, 'metal', true).error:find('no uniform templates', 1, true))
assert(E.set_uniform_weapon(10, weapon, true).ok)
assert(v[0].item == 51 and v[0].assigned[0] == 51 and b[1].item == 53)
