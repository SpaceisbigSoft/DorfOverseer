-- ai-army (0.110, packages 1.7, 1.8 and 7.4): who must stay at his work, a green squad sent home whole,
-- and what each squad trains in, can walk to and is good at. Brain: planner_army_size, planner_squads_train.
--
--   may_draft(u [, ctx])  true, or false and why. For every rule that wants a dwarf in a squad (or off his work).
--                         ctx: draft_ctx(), read once for many dwarves.
--   kept_trades()         {[unit id] = trade}: the best few outside the squads at each work the fort lives by.
--                         Fort A, 24 Dec: 69 of 101 adults soldiers, a weaponsmith, cooks and the smelters'
--                         best among them; every labour is everybody's, so a count of holders kept nobody.
--   disband(a)            every member of a green squad the AI made home, its veterans into its other squads.
--   report()              the section `army`
--@module = true

local U = reqscript('ai-util')

OFF_KEY = 'ai-overseer/army-off'       -- site data: {trades = true}: what the config switches off

-- {name, labour (off for him: not his work), skills, how many of the best stay}. One each in a small fort.
TRADES = {
    {'miner', 'MINE', {'MINING'}, 4},
    {'weaponsmith', 'FORGE_WEAPON', {'FORGE_WEAPON'}, 1},
    {'armorer', 'FORGE_ARMOR', {'FORGE_ARMOR'}, 2},
    {'smelter', 'SMELT', {'SMELT'}, 2},
    {'fuel maker', 'BURN_WOOD', {'WOOD_BURNING'}, 2},
    {'mason', 'STONE_CARVER', {'CARVE_STONE', 'MASONRY'}, 2},
    {'cook', 'COOK', {'COOK'}, 2},
    -- (round 2) the healers by skill too: where every labour is everybody's, ai-military-draft's count of
    -- hospital hands is never short, and the only surgeon was as free to go as anyone
    {'doctor', 'DIAGNOSE', {'DIAGNOSE'}, 2, heals = true},
    {'surgeon', 'SURGERY', {'SURGERY'}, 2, heals = true},
    {'bone doctor', 'BONE_SETTING', {'SET_BONE'}, 1, heals = true},
    {'suturer', 'SUTURING', {'SUTURE'}, 1, heals = true},
}
ADULTS_EACH = 15          -- so many adults for each one kept of a trade

-- (0.119) A healer of so much skill counts whatever his labours: a surgeon off the road has none switched on yet.
-- War-hold, 27 Moonstone 251: Lolor, Surgeon, was drafted 173 ticks after the migrants came, and the fort had no other
HEALER_LEVEL = 3

local function mil() return reqscript('ai-military') end

function trades_on() return U.site_get(OFF_KEY, {}).trades ~= true end

local function level(u, name)
    local ok, v = pcall(function()
        local sk = df.job_skill[name]
        return sk ~= nil and dfhack.units.getNominalSkill(u, sk, true) or 0
    end)
    return ok and tonumber(v) or 0
end

local function does(u, labor)
    local ok, yes = pcall(function() return u.status.labors[df.unit_labor[labor]] end)
    return ok and yes == true
end

-- kept_trades()'s table, and {[unit id] = true}: those of them who are the last at it (no other outside the
-- squads ever did it): not even for the guard of 3
function trades_read()
    local out, last = {}, {}
    if not trades_on() then return out, last end
    local free = {}
    for _, u in ipairs(U.report_citizens(true)) do
        local ok, yes = pcall(function() return dfhack.units.isAdult(u) and u.military.squad_id == -1 end)
        if ok and yes then table.insert(free, u) end
    end
    local healers, n_heal, sole = {}, 0, {}          -- (r3) of the four healers' works one hand is left for the guard's sake
    for _, t in ipairs(TRADES) do
        local rows, hands = {}, 0
        for _, u in ipairs(free) do
            local best = 0
            for _, sk in ipairs(t[3]) do best = math.max(best, level(u, sk)) end
            if does(u, t[2]) or t.heals and best >= HEALER_LEVEL then
                hands = hands + 1
                table.insert(rows, {id = u.id, s = best})
            end
        end
        table.sort(rows, function(a, b) if a.s ~= b.s then return a.s > b.s end return a.id < b.id end)
        local keep = math.min(t[4], math.max(1, #free // ADULTS_EACH))
        for i = 1, math.min(keep, #rows) do
            -- one who never did it is no loss, unless hardly anybody has the work at all
            if rows[i].s > 0 or hands <= keep then
                out[rows[i].id] = out[rows[i].id] or t[1]
                if t.heals and not healers[rows[i].id] then healers[rows[i].id], n_heal = true, n_heal + 1 end
                if hands == 1 or i == 1 and (not rows[2] or rows[2].s == 0) and rows[1].s > 0 then
                    (t.heals and sole or last)[rows[i].id] = true
                end
            end
        end
    end
    -- four healers, each alone at his own work, were four more the guard of 3 could never have
    for id in pairs(sole) do if n_heal == 1 then last[id] = true end end
    return out, last
end

function kept_trades() return (trades_read()) end

function draft_ctx()
    local M, c = mil(), {}
    c.mothers = M.nursing_mothers()
    local okc, care = pcall(M.care_need); c.care = okc and care or nil
    local okh, hands = pcall(M.last_hands); c.hands = okh and hands or nil
    local okk, kept = pcall(kept_trades); c.kept = okk and kept or {}
    return c
end

function may_draft(u, ctx)
    if not u then return false, 'no such dwarf' end
    local M, c = mil(), ctx or draft_ctx()
    if u.military.squad_id ~= -1 then return false, 'a soldier already' end
    if not M.draftable(u, c.mothers or {}, false) then
        return false, 'no fit adult, an office, a baby, a mood, a curse or a wound'
    end
    local why = M.draft_bar(u) or M.post_bar(u, c.care)
    if why then return false, why end
    if M.is_last_hand(c.hands, u.id) then return false, 'one of the last at his work' end
    if c.kept and c.kept[u.id] then return false, 'one of the best at his work (' .. c.kept[u.id] .. ')' end
    return true
end

function mode(a)
    if type(a.trades) ~= 'boolean' then return {ok = false, rejected = true, error = 'army_mode needs trades: true or false'} end
    if trades_on() == a.trades then return {ok = false, rejected = true, error = 'the bridge is set so already'} end
    if a.dry_run then return {ok = true, dry_run = true, trades = a.trades} end
    local ok, err = U.site_put(OFF_KEY, {trades = not a.trades or nil})
    if ok == false then return {ok = false, error = 'not saved: ' .. tostring(err)} end
    return {ok = true, trades = a.trades}
end

-- --- the squads and where they train --------------------------------------------------------------

local function members(sq)
    local out, away = {}, 0
    for i, pos in ipairs(sq.positions) do
        if pos.occupant ~= -1 then
            local hf = df.historical_figure.find(pos.occupant)
            local u = hf and df.unit.find(hf.unit_id)
            local ok, here = pcall(function() return dfhack.units.isActive(u) and not dfhack.units.isDead(u) end)
            if u and ok and here then table.insert(out, {u = u, at = i}) else away = away + 1 end
        end
    end
    return out, away
end

-- has DF given it a mission, set out or still assembling (then nobody of it is away yet)? Its men stay in it.
-- true, false; nil: not read
function on_mission(sq)
    local ok, c = pcall(function() return sq.assigned_army_controller_id end)
    if not ok or type(c) ~= 'number' then return nil end
    return c >= 0
end

-- the office that leads a squad: MILITIA_COMMANDER, MILITIA_CAPTAIN, CAPTAIN_OF_THE_GUARD...
function office_of(sq)
    local ok, code = pcall(function()
        local fort = U.fort_entity()
        for _, a in ipairs(fort.positions.assignments) do
            if a.id == sq.leader_assignment then
                for _, p in ipairs(fort.positions.own) do if p.id == a.position_id then return p.code end end
            end
        end
    end)
    return ok and code or nil
end

-- can any of them walk to some tile of the zone? nil: nobody of them stands on the map
function walks(men, zone)
    local groups, any = {}, false
    for _, m in ipairs(men) do
        local x, y, z = dfhack.units.getPosition(m.u)
        local g = x and dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0
        if g > 0 then groups[g], any = true, true end
    end
    if not any then return nil end
    for zx = zone.x1, zone.x2 do
        for zy = zone.y1, zone.y2 do
            if dfhack.buildings.containsTile(zone, zx, zy)
                    and groups[dfhack.maps.getWalkableGroup(xyz2pos(zx, zy, zone.z))] then return true end
        end
    end
    return false
end

function squad_walks(sq, zone) return walks((members(sq)), zone) end

-- the melee skills of a squad: {AXE = {n = 4, sum = 31}}, each man by his best
local function arms_of(men)
    local M, out = mil(), {}
    for _, m in ipairs(men) do
        local best, kind = 0, nil
        for _, k in ipairs(M.MELEE_SKILLS) do
            local v = level(m.u, k)
            if v > best then best, kind = v, k end
        end
        if kind then
            local r = out[kind] or {n = 0, sum = 0}
            out[kind] = {n = r.n + 1, sum = r.sum + best}
        end
    end
    return next(out) and out or nil
end

function report()
    local M, fort = mil(), U.fort_entity()
    local out = {trades = trades_on(), kept = {}, squads = {}, zones = {}}
    if not fort then return out end
    -- the recruits a warlike fort's trim could take now, by the trim's own look (the brain's guess from
    -- `skilled_ids` counted a training squad's volunteers among them, and the veterans' turn never came)
    local okg, g = pcall(function() return M.trim(9999, true, function() return '' end, true, true, {}) end)
    if okg and type(g) == 'table' and (g.ok or g.rejected) and type(M.skilled_soldiers) == 'function' then
        out.green = #(g.removed or {})
    end
    local okk, kept = pcall(kept_trades)
    for id, t in pairs(okk and kept or {}) do table.insert(out.kept, {id = id, trade = t}) end
    table.sort(out.kept, function(a, b) return a.id < b.id end)
    local rooms, glass = {}, glass_kept()
    for kind, list in pairs({barracks = M.barracks_report(), range = M.ranges_report()}) do
        for _, z in ipairs(list) do
            local b = df.building.find(z.id)
            if b then
                table.insert(rooms, {id = z.id, b = b})
                table.insert(out.zones, {id = z.id, kind = kind, drill = z.drill, squads = z.squads})
            end
        end
    end
    table.sort(out.zones, function(a, b) return a.id < b.id end)
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        if sq then
            local men, away = members(sq)
            local vets = 0
            for _, m in ipairs(men) do if veteran(m.u) or glass[m.u.id] then vets = vets + 1 end end
            local row = {id = sid, office = office_of(sq), here = #men, away = away > 0 and away or nil,
                         mission = on_mission(sq) or nil, vets = vets, arms = arms_of(men), walks = {}, no_walk = {}}
            for _, r in ipairs(#men > 0 and rooms or {}) do
                local okw, w = pcall(walks, men, r.b)
                if okw and w == true then table.insert(row.walks, r.id)
                elseif okw and w == false then table.insert(row.no_walk, r.id) end
            end
            table.insert(out.squads, row)
        end
    end
    return out
end

-- --- a green squad home ---------------------------------------------------------------------------

function veteran(u)
    local M = mil()
    for _, k in ipairs(M.MELEE_SKILLS) do if level(u, k) >= M.SKILL_FLOOR then return true end end
    return level(u, 'CROSSBOW') >= M.SHOT_FLOOR
end

-- (0.117) the glassmakers drafted before a mood takes them (ai-glass-draft): with the veterans, or they stay where they are
function glass_kept()
    local ok, k = pcall(function() return reqscript('ai-glass-draft').kept() end)
    return ok and type(k) == 'table' and k or {}
end

local function no(why) return {ok = false, rejected = true, error = why} end

-- the squad's own rooms given up, so that a barracks nobody uses reads as one
-- (0.115: DFHack takes the uses as a table; a number raised "complex object" and nobody heard: how many it kept)
local function leave_rooms(sid)
    local M, stuck, why = mil(), 0, nil
    for _, list in ipairs({M.barracks_report(), M.ranges_report()}) do
        for _, z in ipairs(list) do
            for _, s in ipairs(z.squads) do
                if s == sid then
                    local ok, err = pcall(dfhack.military.updateRoomAssignments, sid, z.id, {whole = 0})
                    if not ok then stuck, why = stuck + 1, tostring(err):sub(1, 120) end
                end
            end
        end
    end
    if stuck > 0 then return stuck .. ' room(s) of the squad not given up: ' .. why end
end

-- {disband = squad id, into = {squad ids for its veterans}, most = how many may go home}
-- join (0.111): a squad too small to spar: every man of it into the others, nobody home
function disband(a, txt)
    local M, sid = mil(), tonumber(a.disband)
    local sq = sid and M.fort_squad(sid)
    if not sq then return no('no such squad in this fort') end
    if not (dfhack.military and type(dfhack.military.removeFromSquad) == 'function') then
        return no('this DFHack cannot take a dwarf out of a squad')
    end
    if #sq.orders > 0 then return no('the squad is out on orders') end
    if on_mission(sq) then return no('the squad has a mission') end
    local okt, marks = pcall(function() return reqscript('ai-training-squad').marks() end)
    if okt and type(marks) == 'table' and marks[tostring(sid)] then return no('the training squad') end
    if not M.ai_uniforms()[tostring(sid)] then return no('not a squad in the AI\'s uniform: left alone') end
    if office_of(sq) ~= 'MILITIA_CAPTAIN' then return no('no militia captain leads it') end
    local men, away = members(sq)
    if away > 0 then return no('some of the squad are away') end
    if #men == 0 then return no('nobody is in it') end
    local vets, glass = {}, glass_kept()
    for _, m in ipairs(men) do if a.join == true or veteran(m.u) or glass[m.u.id] then vets[m.u.id] = true end end
    -- the open places for the veterans, never a leader's
    local places = {}
    for _, to in ipairs(type(a.into) == 'table' and a.into or {}) do
        local t = tonumber(to) ~= sid and M.fort_squad(tonumber(to)) or nil
        if t and #t.positions > 0 and t.positions[0].occupant ~= -1 and #t.orders == 0 and not on_mission(t) then
            for i, pos in ipairs(t.positions) do
                if i > 0 and i < 10 and pos.occupant == -1 then table.insert(places, {sid = t.id, at = i}) end
            end
        end
    end
    local nv = 0
    for _ in pairs(vets) do nv = nv + 1 end
    if a.join == true and #places < #men then return no('no places enough for them in the other squads') end
    local most = a.join == true and 0 or tonumber(a.most)
    local open_n = #places
    -- (0.117) a glassmaker has his place before the other veterans; none for him: he stays, and his captain with him
    local place, stays = {}, false
    for _, first in ipairs({true, false}) do
        for i = #men, 1, -1 do
            local id = men[i].u.id
            if vets[id] and (glass[id] == true) == first then place[id] = table.remove(places, 1) end
            if first and glass[id] and not place[id] then stays = true end
        end
    end
    if most and #men - math.min(nv, open_n) > most then
        return no('more of them would go home than the fort can spare (no places for its veterans)')
    end
    -- the leader's seat is no place addToSquad fills
    local function back(u, at)
        if at == 0 then return M.seat_leader(u, sq) end
        return dfhack.military.addToSquad(u.id, sid, at)
    end
    local home, moved, kept = {}, {}, 0
    -- the leader last: his office stands while the others go
    table.sort(men, function(x, y) return x.at > y.at end)
    for _, m in ipairs(men) do
        local u = m.u
        local name = (txt or tostring)(dfhack.units.getReadableName(u))
        local to = place[u.id]
        -- (r3) a veteran neither squad would have back went home too: then one fewer of the others
        local gone = (to or not glass[u.id] and not (stays and m.at == 0) and (not most or #home < most)) and (a.dry_run or dfhack.military.removeFromSquad(u.id))
        if not gone then kept = kept + 1
        elseif to and (a.dry_run or dfhack.military.addToSquad(u.id, to.sid, to.at)) then
            table.insert(moved, {unit_id = u.id, squad_id = to.sid, name = name})
        elseif to and back(u, m.at) then kept = kept + 1           -- the other squad would not have him: not sent home
        else table.insert(home, {unit_id = u.id, squad_id = sid, name = name, veteran = vets[u.id]}) end
    end
    if a.dry_run then return {ok = true, dry_run = true, disbanded = kept == 0 and sid or nil, kept = kept > 0 and kept or nil, removed = home, moved = moved} end
    if #home + #moved == 0 then return {ok = false, error = 'the game kept them all in the squad'} end
    local rooms_kept = kept == 0 and leave_rooms(sid) or nil
    return {ok = true, rooms_kept = rooms_kept, disbanded = kept == 0 and sid or nil, removed = home, moved = #moved > 0 and moved or nil,
            kept = kept > 0 and kept or nil}
end
