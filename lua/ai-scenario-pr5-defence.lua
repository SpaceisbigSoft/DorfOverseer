--@ module = true
PART_VERSIONS = {['ai-scenario-pr5-defence'] = '0.110.0'}

local function count(v) return v and 1 or 0 end
local function active(u) return u and dfhack.units.isActive(u) and dfhack.units.isAlive(u) end

local function id(a, k) return math.tointeger(a[k]) end

local function squad(id)
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if u.military.squad_id == id and active(u) then out[#out + 1] = u end
    end
    return out
end

local function same(a, b)
    for id, v in pairs(a) do if b[id] ~= v then return false end end
    for id, v in pairs(b) do if a[id] ~= v then return false end end
    return true
end

local function kept_kit(before, after)
    return before.ready == after.ready and before.ranged == after.ranged and after.bolts >= before.bolts
        and before.job == after.job and same(before.worn, after.worn) and same(before.weapon, after.weapon)
end

local function wagon()
    local only, g = nil, reqscript('ai-gates')
    for _, u in ipairs(df.global.world.units.active) do
        if active(u) and u.flags1.merchant and g.is_wagon(u) then
            if only then return nil, true end
            only = u
        end
    end
    return only, false
end

local function wagon_road()
    local end_at = os.clock() + 0.4 -- guess: cap the tile reads during a siege
    return reqscript('ai-wagon-way').checked_route(function() return os.clock() >= end_at end)
end

local function inside(p, b)
    return p and b and p.z == b.z and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2
end

local function enemy(id)
    local A = reqscript('ai-army-kinds')
    for _, u in ipairs(A.GAME.units()) do
        local role = A.kind_of(u)
        if (not id or u.id == id) and (role == 'digger' or role == 'ram' or role == 'engineer') then return u, role end
    end
end

local function care_at(p, wanted)
    if not p then return end
    for _, z in pairs(reqscript('ai-health').hospital_zones()) do
        if (not wanted or z.id == wanted) and inside(p, z) then return z.id end
    end
end

local function posted_dog(pen_id, dog_id)
    local pen, u = df.building.find(pen_id), df.unit.find(dog_id)
    if not (active(u) and pen and inside(u.pos, pen) and dfhack.units.isTame(u)
        and df.creature_raw.find(u.race).creature_id == 'DOG') then return false end
    for _, assigned in ipairs(pen.assigned_units) do if assigned == dog_id then return true end end
    return false
end

function anchor(trial, a, home, R)
    local p = R.point(a, 'tile')
    local v = {p = p}
    if trial == 'enemy_works' then
        local r = reqscript('ai-feat-siege_aftermath').report()
        if not (r and r.status == 'clear' and #r.candidates > 0) then
            return nil, 'no native construction candidates near the fort after a verified siege'
        end
    elseif trial == 'range' then
        local u, j
        if p then u, j = R.worker(p, {RangedPractice = true}) end
        if not u then return nil, 'no named archer doing native ranged practice at the surveyed target' end
        v.worker, v.job = u.id, j.id
    elseif trial == 'watchdog' then
        local pen = reqscript('ai-society').gate_dogs_report().pen
        local dog, thief = id(a, 'dog'), id(a, 'thief')
        local u = thief and df.unit.find(thief)
        if not (pen and dog and posted_dog(pen, dog) and active(u) and reqscript('ai-threats').unit_thief_kind(u)
            and dfhack.units.isHidden(u)) then return nil, 'a posted tame dog and a known hidden thief are needed' end
        v.pen, v.dog, v.thief = pen, dog, thief
    elseif trial == 'repair' then
        local r = reqscript('ai-defence-breach').report().open
        if not (r and type(r.x) == 'number') then return nil, 'no witnessed breach has been recorded by the defence watcher' end
        v.p = {x = r.x, y = r.y, z = r.z}
        local t = R.tile(v.p)
        if not t or t.hidden or t.shape == 'WALL' then return nil, 'the recorded breach is already patched or unreadable' end
    elseif trial == 'rear_post' then
        local care, sq = R.point(a, 'care'), id(a, 'squad')
        local hospital = care_at(care)
        if not p or not hospital or not sq or #squad(sq) == 0 then
            return nil, 'a surveyed post, care building and named squad are needed'
        end
        local t = R.tile(p)
        if not t or t.hidden or t.outside or t.liquid then return nil, 'the named post is not a dry occupied-fort tile' end
        v.care, v.care_id, v.squad, v.already = care, hospital, sq, {}
        for _, u in ipairs(squad(sq)) do
            if R.gap(u.pos, p) <= 1 then v.already[tostring(u.id)] = true end
        end
    elseif trial == 'kit' then
        local u, ready = df.unit.find(id(a, 'unit') or -1), df.unit.find(id(a, 'ready') or -1)
        local K, U = reqscript('ai-counter-kit'), dfhack.units
        local weapon = ({hammer = 'ITEM_WEAPON_HAMMER_WAR', spear = 'ITEM_WEAPON_SPEAR'})[a.weapon]
        if not (weapon and active(u) and active(ready) and U.isCitizen(u) and U.isCitizen(ready) and u.id ~= ready.id
            and u.military.squad_id >= 0 and ready.military.squad_id >= 0 and u.military.squad_id ~= ready.military.squad_id) then
            return nil, 'name two members of different squads and the expected weapon (hammer or spear)'
        end
        local before = K.witness(u)
        if before.ready or not before.speed or K.fitting_witness(u.military.squad_id) then
            return nil, 'the learner must be unreadied and measured before fitting begins'
        end
        v.unit, v.squad, v.control, v.weapon = u.id, u.military.squad_id, ready.military.squad_id, weapon
        v.keep, v.orders, v.before = {}, K.control(v.control), before
        for _, r in ipairs(squad(v.control)) do v.keep[tostring(r.id)] = K.witness(r) end
        local witness = v.keep[tostring(ready.id)]
        if not v.orders or not witness or not witness.ready or not next(witness.worn) or not next(witness.weapon) then
            return nil, 'the control member needs readable fighting equipment and worn armour'
        end
    elseif trial == 'ram' then
        local u, role = enemy(id(a, 'unit'))
        local w = reqscript('ai-wagon-way')
        local t = p and R.tile(p)
        if not (p and t and t.hidden == false and not t.liquid and u and wagon_road()) then
            return nil, 'no native ram or sapper in sight with a surveyed bend and current clear wagon road'
        end
        if w.claimed(p.x, p.y, p.z) then return nil, 'the named bend is inside the wagon envelope' end
        v.unit, v.attack, v.role, v.before = u.id, u.attack, role, {x = u.x, y = u.y, z = u.z}
    elseif trial == 'tunnel' then
        local d = reqscript('ai-builder').deep_depot_data()
        local u = wagon()
        local b = d and d.depot and R.building(d.depot)
        if not (p and d and d.joined and d.hall and b and b:getType() == df.building_type.TradeDepot and u
            and wagon_road()) then
            return nil, 'a surveyed tunnel mouth, joined live depot, one wagon and its verified road are needed'
        end
        if inside(u.pos, d.hall) then return nil, 'this wagon is already at the depot, so its entry cannot be observed' end
        v.wagon, v.depot, v.hall, v.unloads = u.id, b.id, d.hall, b.times_wagon_completed_dropoff
        v.road = {}
        for i, q in ipairs(d.tiles or {}) do
            if i > (d.road or 0) then break end
            if R.gap(p, q) <= 4 then v.road[#v.road + 1] = R.place(q) end
        end
        if #v.road < 3 or type(v.unloads) ~= 'number' then return nil, 'tunnel or native unload counter unreadable' end
    else return nil, 'unknown defence trial' end
    return v
end

function sample(trial, a, st, R)
    local n = {}
    if trial == 'enemy_works' then
        local r = reqscript('ai-feat-siege_aftermath').report()
        if not (r and r.status == 'clear') then return nil, 'the siege aftermath cannot be read safely now' end
        return {unattributed_candidates = #r.candidates}, 'no native provenance for exact enemy construction or its removal'
    elseif trial == 'range' then
        local u, j = R.worker(a.p, {RangedPractice = true})
        return {practice = count(u and u.id == a.worker and j.id == a.job)},
            'the launch, lower landing and return cannot be linked to the same bolt'
    elseif trial == 'watchdog' then
        local u = df.unit.find(a.thief)
        return {dog_posted = count(posted_dog(a.pen, a.dog)), thief_seen = count(active(u) and not dfhack.units.isHidden(u))},
            'the game does not attribute the sighting to the posted dog'
    elseif trial == 'repair' then
        local t = R.tile(a.p)
        if not t or t.hidden then return nil, 'the original breach tile was unreadable' end
        n.breach_before = 1
        n.patch_built = count(t.shape == 'WALL' and t.material == 'CONSTRUCTION')
    elseif trial == 'rear_post' then
        if not care_at(a.care, a.care_id) then return nil, 'the hospital changed' end
        local g, cg = R.group(a.p), R.group(a.care)
        if not (g and cg) then return nil, 'post or care walk group unreadable' end
        n.posted, n.armed, n.care_path = 0, 0, count(g > 0 and g == cg)
        local muster = reqscript('ai-feat-muster')
        for _, u in ipairs(squad(a.squad)) do
            if not a.already[tostring(u.id)] and R.gap(u.pos, a.p) <= 1 then
                n.posted = n.posted + 1
                n.armed = n.armed + count(muster.soldier_state(u).ready)
            end
        end
    elseif trial == 'kit' then
        local K, u = reqscript('ai-counter-kit'), df.unit.find(a.unit)
        local ctl = K.control(a.control)
        if not active(u) or u.military.squad_id ~= a.squad or not ctl then return nil, 'a witness or squad changed' end
        n.ready_lost = math.max(st.kit_ready_lost or 0, count(not same(ctl, a.orders)))
        local checked = 0
        for unit, pieces in pairs(a.keep) do
            local soldier = df.unit.find(tonumber(unit))
            checked = checked + 1
            if not active(soldier) or soldier.military.squad_id ~= a.control or not kept_kit(pieces, K.witness(soldier)) then
                n.ready_lost = math.max(n.ready_lost, 1)
            end
        end
        if checked ~= #squad(a.control) then n.ready_lost = math.max(n.ready_lost, 1) end
        st.kit_ready_lost = n.ready_lost
        local fitting = K.fitting_witness(a.squad)
        local inv = K.witness(u)
        local proof = K.dispatch_witness(st.run, a.squad, fitting and fitting.at, fitting and fitting.receipt)
        if proof and proof.early then st.kit_early_ready = true end
        n.exact_weapon, n.layered, n.mobile, n.worn_first, n.confirmed = 0, 0, 0, 0, 0
        n.dispatch_before, n.dispatch_after = count(proof and proof.before), count(proof and proof.worn_after)
        n.early_ready = count(st.kit_early_ready)
        if fitting and fitting.weapon == a.weapon and fitting.at >= st.start then
            for _, row in ipairs(fitting.rows) do
                if row.unit == a.unit and row.weapon and row.mail and row.plate then
                    if proof and proof.before and not proof.first_eligible and not fitting.done_at then
                        st.kit_identity = {squad = a.squad, unit = a.unit, at = fitting.at,
                                           weapon = row.weapon, mail = row.mail, plate = row.plate}
                    end
                    local mail, plate = inv.body[tostring(row.mail)], inv.body[tostring(row.plate)]
                    local speed, base = inv.speed, a.before.speed
                    n.exact_weapon = count(inv.weapon[tostring(row.weapon)] == a.weapon and not a.before.weapon[tostring(row.weapon)])
                    n.layered = count(mail and plate and mail.kind == 'ITEM_ARMOR_MAIL_SHIRT'
                        and plate.kind == 'ITEM_ARMOR_BREASTPLATE' and mail.part == plate.part)
                    if n.layered == 1 and (not speed or speed.tile ~= base.tile or speed.z ~= base.z) then
                        return nil, 'the same-ground mobility comparison is unreadable'
                    end
                    n.mobile = count(speed and speed.tile == base.tile and speed.z == base.z and speed.value <= base.value * 1.10)
                    n.weapon_id, n.mail_id, n.plate_id = row.weapon, row.mail, row.plate
                    n.worn_first = count(not st.kit_early_ready and st.checkpoint_pending and proof
                        and proof.before and proof.worn_after and proof.first_eligible and proof.before < proof.worn_after
                        and proof.worn_after < proof.first_eligible)
                    n.confirmed = count(fitting.worn and fitting.done_at and proof and proof.first_eligible)
                    break
                end
            end
        end
    elseif trial == 'ram' then
        local u, role = enemy(a.unit)
        if not u or u.attack ~= a.attack or role ~= a.role then return nil, 'the staged ram or sapper was not in sight' end
        local prev = st.ram_pos or a.before
        n.invader_moves = (st.numbers.invader_moves or 0) + count(R.gap(prev, u) > 0)
        st.ram_pos = R.place(u)
        n.bend_seen = math.max(st.numbers.bend_seen or 0, count(R.gap(a.p, u) == 0))
        n.wagon_clear = count(wagon_road())
        n.invader, n.invasion = u.id, u.attack
        n.ram_x, n.ram_y, n.ram_z = u.x, u.y, u.z
    elseif trial == 'tunnel' then
        local b = df.building.find(a.depot)
        local u, multiple = wagon()
        if not b or multiple or (u and u.id ~= a.wagon) then st.wagon_changed = true end
        if st.wagon_changed then return nil, 'the depot or the sole wagon witness changed' end
        local w, h = dfhack.maps.getTileSize()
        local position = u and u.pos
        local edge = position and (position.x <= 1 or position.y <= 1 or position.x >= w - 2 or position.y >= h - 2)
        n.covered, n.wagon_id = st.numbers.covered or 0, a.wagon
        st.covered = st.covered or {}
        for _, p in ipairs(a.road) do
            if position and R.gap(p, position) == 0 then
                local t = R.tile(p)
                local roof = R.tile({x = p.x, y = p.y, z = p.z + 1})
                if t and not (t.hidden or t.outside or t.liquid) and roof and not roof.hidden
                    and (roof.shape == 'FLOOR' or roof.shape == 'WALL') and roof.material ~= 'TREE' then
                    local key = p.x .. ':' .. p.y .. ':' .. p.z
                    if not st.covered[key] then st.covered[key] = true; n.covered = n.covered + 1 end
                end
            end
        end
        n.wagon_in = math.max(st.numbers.wagon_in or 0, count(n.covered >= 3 and inside(position, a.hall)))
        n.unloaded = count(n.wagon_in > 0 and b.times_wagon_completed_dropoff > a.unloads)
        n.wagon_out = math.max(st.numbers.wagon_out or 0, count(n.unloaded > 0 and edge and not inside(position, a.hall)))
    end
    return n
end

function pending_kit(a, expected, run)
    local K = reqscript('ai-counter-kit')
    local fit = K.fitting_witness(a.squad)
    local proof = fit and K.dispatch_witness(run, a.squad, expected.at, fit.receipt)
    if not fit or fit.at ~= expected.at or fit.weapon ~= a.weapon or fit.done_at
        or not proof or not proof.before or proof.first_eligible then return false end
    for _, row in ipairs(fit.rows) do
        if row.unit == a.unit and same(expected, {squad = a.squad, unit = a.unit, at = fit.at,
                                                 weapon = row.weapon, mail = row.mail, plate = row.plate}) then
            return true
        end
    end
    return false
end
