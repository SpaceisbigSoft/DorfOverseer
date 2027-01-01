-- ai-weres-vaults: the vaults dug and shut: a new site, the digging, the wall; the locks of the door cells watched;
-- nobody else left in one (others_out, strangers_out); the beasts loose now.
--
-- (0.113) A part of ai-feat-weres, not a script of its own: ai-feat-weres.lua loads it into its own environment, so
-- every name here is reqscript('ai-feat-weres').name and the names defined there are in reach. Split off ai-feat-weres.

if not WERES_PART_LOCALS then qerror('ai-weres-vaults is a part of ai-feat-weres; run ai-feat-weres') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-weres-vaults'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local W, T, U, is, say, unit_name, user_of, at, move = WERES_PART_LOCALS.W, WERES_PART_LOCALS.T, WERES_PART_LOCALS.U, WERES_PART_LOCALS.is, WERES_PART_LOCALS.say, WERES_PART_LOCALS.unit_name, WERES_PART_LOCALS.user_of, WERES_PART_LOCALS.at, WERES_PART_LOCALS.move   -- the locals of ai-feat-weres

-- Verify the exact native drop inside the vault control call. The old job pointer may be freed.
local function haul_released(u, id)
    local current = u.job.current_job
    if current and current.id == id then return nil end
    local node = df.global.world.jobs.list.next
    while node do
        local j = node.item
        if j and j.id == id then
            local worker = dfhack.job.getWorker(j)
            return (not worker or worker.id ~= u.id) and 'released' or nil
        end
        node = node.next
    end
    return 'cancelled'
end

function admit_move(u, p)
    local probe = watch().probe_haul
    local matches = false
    if probe and probe.unit == u.id and not probe.receipt then
        local read, match = pcall(function()
            local j = u.job.current_job
            if not j or j.id ~= probe.job or df.job_type.attrs[j.job_type].type ~= df.job_type_class.Hauling then return false end
            local worker = dfhack.job.getWorker(j)
            return worker and worker.id == u.id
        end)
        matches = read and match
    end
    local moved, why, dropped = move(u, p)
    if matches and moved and dropped then
        local read, release, phase, tick = pcall(function() return haul_released(u, probe.job), phase_now(), GAME.tick() end)
        if read and release then
            probe.receipt = {job = probe.job, unit = u.id, release = release, phase = phase, tick = tick,
                             arrived = {x = p.x, y = p.y, z = p.z}}
        end
    end
    return moved, why
end

local function new_site(d, list, near)
    local taken = {}
    for _, v in pairs(d.vaults) do taken[W().side_key(v)] = true end
    pcall(function() for key in pairs(T().load_state().digs) do taken[key] = true end end)
    local home, best = {}, nil
    for _, u in ipairs(list) do
        local g = GAME.group(u.pos.x, u.pos.y, u.pos.z)
        if g then home[g] = (home[g] or 0) + 1; if not best or home[g] > home[best] then best = g end end
    end
    if not best then return nil end
    local spots = {}
    if near and near.pos then table.insert(spots, {x = near.pos.x, y = near.pos.y, z = near.pos.z}) end
    local oka, anchors = pcall(GAME.anchors)
    for _, a in ipairs(oka and anchors or {}) do table.insert(spots, a) end
    -- (0.106.2) first where the alarm's shelter reaches, then anywhere
    local okm, margin = pcall(GAME.margin)
    local function by_gate(x, y, z)
        local ok, yes = pcall(margin, x, y, z)
        return ok and yes == true
    end
    for _, skip in ipairs(okm and type(margin) == 'function' and {by_gate, false} or {false}) do
        local seen = {}
        for key in pairs(taken) do seen[key] = true end
        for _, pos in ipairs(spots) do
            for _ = 1, 6 do
                local s = W().side_site(pos, seen, skip or nil)
                if not s then break end
                seen[W().side_key(s)] = true
                s.out = {x = 2 * s.door.x - s.x, y = 2 * s.door.y - s.y, z = s.z}
                local up = GAME.shape(s.x, s.y, s.z + 1)
                local okb, b = pcall(GAME.building, s.out)
                if up and not OPEN_ABOVE[up] and okb and not b and GAME.group(s.out.x, s.out.y, s.z) == best
                    and not (skip and skip(s.out.x, s.out.y, s.z)) then return s end
            end
        end
    end
    return nil
end

local function dig(v, t, now)                                   -- now: someone is cursed (0.115: or a vampire has no wall yet), before all other digging
    local old = now and v.dug and not v.first
    v.dug, v.first = t, now or nil
    local text = now and 'd1' or 'd2'
    local ok, n = pcall(GAME.dig, {{x = v.door.x, y = v.door.y, text = text}, {x = v.x, y = v.y, text = text}}, v.z)
    if old then pcall(GAME.renew, v) end                        -- (marked before the curse: its job waits at 2)
    if now then pcall(GAME.to_shelter) end                      -- (the alarm up: its miners may go there)
    return ok and (tonumber(n) or 0) or 0
end

function build(d, list, want, near, t)
    for key, v in pairs(d.vaults) do
        local door, room = GAME.shape(v.door.x, v.door.y, v.z), GAME.shape(v.x, v.y, v.z)
        if v.phase == 'dig' then
            if door == 'FLOOR' and room == 'FLOOR' then
                v.phase = 'wall'
            elseif t - (v.tick or t) >= DIG_GIVE_UP then
                v.phase, v.why = 'bad', 'not dug in 60 days'
                say('gave_up', key .. ': not dug in 60 days, another place')
            elseif t - (v.dug or 0) >= REDIG_TICKS or near and not d.no_first and not v.first then
                dig(v, t, near ~= nil)
            end
        end
        if v.phase == 'open' and not user_of(d, key) then
            if door == 'FLOOR' and t - (v.opened or v.removing or t) >= REDIG_TICKS then
                v.phase, v.removing, v.opened = 'wall', nil, nil
            elseif door == 'WALL' then
                wall_down(v, 'opened')
            end
        end
        if v.phase == 'wall' then
            if door == 'WALL' then
                local ok, why = shut(v)
                if ok then
                    v.phase, v.why = 'ready', nil
                    say('ready', key .. ' ready')
                elseif ok == false then
                    v.phase, v.why = 'bad', why       -- its rock was dug away since, or DF walks through
                    say('lost', key .. ': ' .. tostring(why) .. ': another place')
                else
                    v.why = why
                end
            elseif door == 'FLOOR' and t - (v.walled or 0) >= REWALL_TICKS and not GAME.occupied(v.door) and not GAME.occupied(v) then
                local okb, b = pcall(GAME.building, v.door)
                if okb and not b then
                    v.walled = t
                    local okw, done = pcall(GAME.order_wall, {x = v.door.x, y = v.door.y, z = v.z})
                    if not (okw and done) then say('wall_wait', key .. ': its wall could not be ordered yet') end
                end
            end
        elseif v.phase == 'ready' and not user_of(d, key) then
            local ok, why = shut(v)
            if ok == false then v.phase, v.why = 'wall', why end
        end
    end
    -- (0.109) someone cursed: all that are wanted begun in one look, other digging behind them
    local first = near and not d.no_first
    watch().no_site = nil
    for _ = 1, first and VAULT_MAX or 1 do
        if standing(d, near and t) >= math.min(want, VAULT_MAX) or standing(d) >= 3 * VAULT_MAX then break end
        local s = new_site(d, list, near)
        if not s then watch().no_site = true break end
        local v = {x = s.x, y = s.y, z = s.z, door = s.door, out = s.out, tick = t, phase = 'dig'}
        d.vaults[key_of(v)] = v
        save_state(d)                    -- (the next site and the shelter read the save's record)
        say('dig', key_of(v) .. ': ' .. dig(v, t, near ~= nil) .. ' tiles marked')
    end
    local _, ready = standing(d)
    _, watch().jobs = pcall(GAME.hurry, d.vaults, first and want - ready or 0, t, DIG_LATE)
    -- (one late, DIG_LATE, holds nobody up: others are begun for it)
    local n = 0
    for _, v in pairs(d.vaults) do if v.phase == 'dig' and t - (v.tick or t) < DIG_LATE then n = n + 1 end end
    watch().digging = first and n or 0
    local ok, ids = pcall(GAME.others_wait, watch().digging)
    if not ok then say('dig_yield_failed', tostring(ids):sub(1, 120))
    elseif #ids > 0 then say('dig_yields', 'levels ' .. table.concat(ids, ', ') .. ' dug after the vaults now') end
end

-- (0.118) A cursed one's cell no longer shut (its rock dug away; it was only said, and he counted as walled in): into another
-- that is ready, his days counted on; none: off the record, so that this very beat takes him as one with no cell.
-- true: he is on this record no more. (The berserk: mad_look; a vampire: ai-killers-cell; one in beast form is not moved.)
function breached(d, uid, u, r, v, why, t, p)
    say('not_shut', r.key .. ': ' .. tostring(why))
    if r.mad or r.pen or danger(p) == false or changed(u) then return false end
    v.phase, v.why = 'bad', why
    local key = WERES_PART_LOCALS.nearest_ready(d, u)
    local list = GAME.citizens()
    local ok = key and enter(d, uid, u, key, list, t)
    if ok then
        d.inside[uid].tick = r.tick
    else
        d.inside[uid] = nil
        WERES_PART_LOCALS.mirror(uid, nil)
    end
    return true
end

-- --- nobody else in one ------------------------------------------------------------
-- (0.115) Everybody but `uid` out of a vault (an enemy or a beast stays behind the rock). One who can't be moved: its wall
-- comes down. true: nobody else is in it. The caller saves.
function others_out(d, key, uid)
    local v, all = d.vaults[key], true
    for _, u in ipairs(df.global.world.units.active) do
        if tostring(u.id) ~= uid and at(u, v) and not is(dfhack.units.isDead, u) then
            local p, ok, err = nil, false, 'an enemy'
            if not changed(u) and not is(dfhack.units.isDanger, u) then
                p, err = way_out_tile(v), 'no corridor tile to stand on'
                if p then ok, err = move(u, p) end
                if not ok then wall_down(v, 'someone else is shut in it') end
            end
            all = all and ok
            say('other_out', unit_name(u) .. ' stood in ' .. key .. (ok and ': put out' or ': ' .. tostring(err)))
        end
    end
    return all
end

-- (0.116) someone is kept in it: on our record, or a vampire on the killers' (the wall stays, whoever else is in there)
local function keeps(d, key, v)
    if user_of(d, key) then return true end
    for _, u in ipairs(df.global.world.units.active) do
        if at(u, v) and not is(dfhack.units.isDead, u) then
            local ok, vamp = pcall(GAME.lost_record, u, key)
            if changed(u) or ok and vamp then return true end
        end
    end
    return false
end

-- (0.115) an animal or a guest: no citizen, so nobody saw them in there
function strangers_out(d, list)
    local own, doors = {}, {}
    for _, u in ipairs(list) do own[u.id] = true end
    for key, v in pairs(d.vaults) do
        if v.phase ~= 'dig' and GAME.shape(v.door.x, v.door.y, v.z) == 'WALL' then doors[tile_no(v)] = v end
    end
    for _, u in ipairs(next(doors) and df.global.world.units.active or {}) do
        local v = not own[u.id] and doors[tile_no(u.pos)]
        if v and not d.inside[tostring(u.id)] and not is(dfhack.units.isDead, u) and not changed(u) and not is(dfhack.units.isDanger, u) then
            local okv, vamp = pcall(GAME.lost_record, u, key_of(v))             -- (a walled vampire off our record, no citizen to DF: he stays)
            if not (okv and vamp) then
                local out = way_out_tile(v)
                local ok = out and move(u, out)
                say('builder', unit_name(u) .. ' was walled in ' .. key_of(v) .. (ok and ': put out' or ': could not be moved'))
                if not ok and not keeps(d, key_of(v), v) then wall_down(v, 'someone walled in could not be moved') end      -- (else tried again each look)
            end
        end
    end
end

-- The beasts loose now: {id, name, own, outside, x, y, z}
function loose_beasts()
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do
        if changed(u) and not is(dfhack.units.isDead, u) then
            local okc, held = pcall(function() return u.flags1.caged or u.flags1.chained end)
            if not (okc and held) and not holds(u.id, u) then
                local row = {id = u.id, name = unit_name(u), own = is(dfhack.units.isCitizen, u), x = u.pos.x, y = u.pos.y, z = u.pos.z}
                -- the fort's own who aren't soldiers within 10 tiles: a beast in a courtyard is no beast far off
                local okn, near = pcall(function()
                    local n = 0
                    for _, c in ipairs(GAME.citizens()) do
                        if c.id ~= u.id and c.pos.z == u.pos.z and math.abs(c.pos.x - u.pos.x) <= 10
                                and math.abs(c.pos.y - u.pos.y) <= 10 and c.military.squad_id == -1 then n = n + 1 end
                    end
                    return n
                end)
                if okn then row.near = near end
                local okf, fl = pcall(function() return dfhack.maps.getTileFlags(u.pos.x, u.pos.y, u.pos.z).outside end)
                if okf then row.outside = fl == true end           -- unread: no word (the brain takes it as indoors)
                table.insert(out, row)
            end
        end
    end
    return out
end

-- the tiles of the vaults still being made, for the alarm's shelter (ai-werecells add_to_shelter)
function open_tiles()
    local out = {}
    for _, v in pairs(load_state().vaults) do
        if v.phase == 'dig' or v.phase == 'wall' then
            table.insert(out, {{x = v.out.x, y = v.out.y, z = v.z}, {x = v.door.x, y = v.door.y, z = v.z}, {x = v.x, y = v.y, z = v.z}})
        end
    end
    return out
end

-- --- the locks of the door cells ----------------------------------------------------------
-- F, 5 Dec: a jail door read unlocked at every look with no door write of ours
-- since it was locked: DF or another script opens it, which is not known. Each
-- lock is read every beat; one gone is logged, with the AI's door writes since the last
-- beat (0: not ours), and locked again.
function lock_watch(t)
    local S = watch()
    local td = T().load_state()
    local ok, rep = pcall(function() return U().repath_summary() end)
    rep = ok and type(rep) == 'table' and rep or {}
    local writes = tonumber(rep.writes)
    local seen, relocked = {}, 0
    for uid, c in pairs(td.cells) do
        if type(c) == 'table' and c.locked and c.kind ~= 'were' and c.kind ~= 'vault' then
            local u = GAME.find(tonumber(uid))
            for _, id in ipairs(type(c.doors) == 'table' and c.doors or {}) do
                local b = df.building.find(tonumber(id) or id)
                local okf, f = pcall(function() return b.door_flags.forbidden end)
                local state = (not b and 'gone') or (okf and (f and 'locked' or 'unlocked')) or 'unread'
                local k = tostring(id)
                local was = S.locks[k]
                seen[k] = {state = state, tick = t}
                if state ~= 'locked' and state ~= 'unread' and (not was or was.state == 'locked') then
                    S.counts.lock_lost = S.counts.lock_lost + 1
                    local n = writes and S.writes and writes - S.writes or nil
                    local who = n == nil and 'not known (first look)' or n > 0 and ('the AI wrote ' .. n .. ' door flag(s), the last for ' .. tostring(rep.why))
                        or 'not the AI (no door write of ours)'
                    local fl = {}
                    pcall(function()
                        for _, nme in ipairs({'closed', 'taken_by_invaders', 'used_by_intruder', 'operated_by_mechanisms'}) do
                            if b.door_flags[nme] then table.insert(fl, nme) end
                        end
                    end)
                    local inside
                    pcall(function() inside = T().cell_has(c, u) end)
                    say('lock_lost', ('door %s of %s (%s): %s; by %s; flags: %s; the dwarf is %s'):format(k, u and unit_name(u) or uid,
                        tostring(c.kind), state, who, #fl > 0 and table.concat(fl, '+') or 'none',
                        inside == nil and 'unread' or inside and 'inside' or 'outside'))
                end
                if state == 'unlocked' and u and not is(dfhack.units.isDead, u) and danger((phase_now())) then
                    local okh, inside = pcall(function() return T().cell_has(c, u) end)
                    if okh and inside == true and select(2, U().lock_door(b, true, 'cell')) then
                        relocked = relocked + 1
                        seen[k].state = 'locked'
                    end
                end
            end
        end
    end
    S.counts.relocked = S.counts.relocked + relocked
    S.locks = seen
    pcall(function() reqscript('ai-killers').doors_look(t) end)          -- (0.112) the killers' cells too
end
