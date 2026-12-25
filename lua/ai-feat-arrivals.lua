--@module = true
PART_VERSION = '0.109.3'
-- ai-feat-arrivals: the watch for great beasts, semi-megabeasts and weres, the
-- standing work leash's burrow, and the full moon's evening curfew.
--
-- Why (the 5 Dec run): dwarves died outside or in the caverns when a beast came,
-- none behind a shut gate. C's Cyclops killed four, 55-123 tiles from the gate;
-- C's forgotten beast three in the caverns; E's weregiraffe one 120 tiles out,
-- 284 ticks after it came. All 8 wild weres came 14-48 ticks into moon phase 27.
--
-- The watch: a beat every BEAT ticks. A beat reads the length and the last id of
-- units.active and the few beasts it follows; the whole list is walked only when
-- that changed, every FULL_BEATS beats, and more often at the full moon (a
-- visitor who changes). On a beast that came, or came into sight, once each:
--   on the surface, seen (a were or night creature hidden too, as the brain's
--     stalker rule has it): the alarm (the bridge's own civ_alert), the
--     civilians' jobs far outside dropped, the gate watcher armed (ai-gates);
--     for a great beast (megabeast, titan, forgotten beast) each gate shut on
--     arrival (the owner's rule), kept open while a citizen who can still get in
--     before it is on the way;
--   in a cavern, or a hidden forgotten beast: the cavern recall alone;
--   in the magma sea or the underworld: nothing (demons come there all year).
-- Then the planner's: a gate it opens again is not shut again by this.
-- A beast there already at the first look after a load is the planner's too.
--
-- Armed invaders (0.106.3; the bench's goblins, 23 Dec: placed beside the workers,
-- alarm 96 ticks later by the brain's next cycle, two dead 148 and 307 ticks
-- after that): armed ones in sight, new to the watch, within INVADER_NEAR tiles
-- of a dwarf outside whom they can walk to: the same alarm, call in and arming,
-- once for all that are about. Every other raid is the planner's, as before.
-- (0.109.4) An invader within the walls: written down and answered (ai-breach-watch).
-- (0.109.2) An agitated bird at a civilian or near one outside: the alarm alone (ai-birds-watch).
--
-- The leash and the curfew use the "AI near gates" burrow (ai-near-gates). The
-- curfew tightens it from phase 26 to the end of phase 1 by taking the surface
-- tiles past the tight radius out, and puts them back; the gates stay open.
-- While the AI is halted or its brain away nothing is begun, and the leash and
-- the curfew are let go.

local U = reqscript('ai-util')
local utils = require('utils')

BEAT = 50                    -- ticks between looks (a second of play or less)
FULL_BEATS = 20              -- the whole unit list at least this often (beats)
MOON_FULL_BEATS = 2          -- ...in phases 27 and 0
CLOSE = 25                   -- tiles: a citizen this near a gate is waited for
MARGIN = 24                  -- tiles nearer than the beast a citizen must be to get in before it
WAIT_FAR = 1500              -- ticks a gate waits for those farther out than CLOSE
ALARM_TRIES = 20
RETRY = 100                  -- ticks between tries of the alarm or the arming
TRACK_MAX = 12000            -- ticks an arrival's "all inside" is looked for
KEEP = 10                    -- arrivals kept for the report
INVADER_NEAR = 60            -- tiles: armed invaders this near a dwarf outside (some 600 ticks' walk)
ARM_NOW = 20                 -- tiles from a gate: nearer than this it is armed before their pace is known
CURFEW_FROM, CURFEW_LAST = 26, 1
EXEMPT_CUTTERS, EXEMPT_HAULERS = 4, 4
-- a member of the leash this thirsty or hungry (DF's own marks: 25000 and 50000) and
-- not at it is let out at once; how many in PARCHED_TICKS goes to the brain, which
-- ends a leash that starves people (f_arrivals leash_stop)
LEASH_THIRST, LEASH_HUNGER = 35000, 60000
PARCHED_TICKS = 3 * 1200
CANCEL_SCAN = 600            -- announcements read back at most for a day's cancelled jobs
SITE_KEY = 'ai-overseer/arrivals'
local G_KEY = 'ai_feat_arrivals_state'
local CODE = {}              -- this load of the file: a newer load takes the loop over

-- --- small reads ----------------------------------------------------------------

local function mod(name)
    local ok, m = pcall(reqscript, name)
    return ok and type(m) == 'table' and m or nil
end

local function is(name, u)
    local ok, v = pcall(function() return dfhack.units[name](u) end)
    return ok and v == true
end

local function now_tick() return U.now_tick(nil) end

local function short(e) return tostring(e):sub(1, 160) end

local function state()
    local S = rawget(_G, G_KEY)
    if type(S) ~= 'table' then
        S = {}
        rawset(_G, G_KEY, S)
    end
    return S
end

local function fresh(S)
    S.known, S.eps, S.list = {}, {}, {}
    S.beats, S.walks, S.ms, S.ms_max, S.errors = 0, 0, 0, 0, 0
    S.sig, S.started, S.alarm, S.layers = nil, nil, nil, nil
    S.foes, S.foe_pos, S.foe_tick, S.birds, S.breach = {}, nil, nil, nil, nil
end

DEFAULTS = {watch = false, birds = 'off', breach = 'off', invaders = true, curfew = false, gates = true, curfew_min = 30, curfew_radius = 25}

local function saved()
    local d = U.site_get(SITE_KEY, {})
    if type(d) ~= 'table' then d = {} end
    for k, v in pairs(DEFAULTS) do if d[k] == nil then d[k] = v end end
    d.leash = type(d.leash) == 'table' and d.leash or {}
    return d
end

local function save(d) return U.site_put(SITE_KEY, d) end

-- DF's moon: 13 turns of 28 phases a year (107 of the run's 124 season reports
-- agree, the other 17 were read at a phase's very edge).
function moon_phase(year_tick) return (year_tick * 364) // 403200 % 28 end
function curfew_phase(p) return p >= CURFEW_FROM or p <= CURFEW_LAST end

-- Why nothing may be begun (nil: nothing in the way), and whether that could be read.
local function ai_off()
    local okh, h = pcall(function() return reqscript('ai-status').is_halted() end)    -- (ai-gates' own reads a failure as no)
    if not okh or type(h) ~= 'boolean' then return nil, false end
    if h then return 'the AI is halted', true end
    local oka, a = pcall(function() return reqscript('ai-gates').brain_away() end)
    if not oka or type(a) ~= 'boolean' then return nil, false end
    return a and 'the overseer is away' or nil, true
end

-- --- who and where ---------------------------------------------------------------

local function changed(u)
    local ok, v = pcall(function() return u.enemy.normal_race ~= -1 and u.enemy.normal_race ~= u.race end)
    return ok and v == true
end

-- What a unit is to this watch: its kind and whether it is a great beast, or nil.
function kind_of(u)
    if is('isDead', u) or is('isFortControlled', u) or is('isTame', u) then return nil end
    local okh, held = pcall(function() return u.flags1.caged or u.flags1.chained end)
    if okh and held then return nil end                          -- (looked at again: it may break loose)
    local okc, citizen = pcall(dfhack.units.isCitizen, u, true)
    if okc and citizen then return nil end
    if is('isForgottenBeast', u) then return 'forgotten beast', true end
    if is('isTitan', u) then return 'titan', true end
    if is('isMegabeast', u) then return 'megabeast', true end
    if is('isGreatDanger', u) then return is('isDemon', u) and 'demon' or 'great beast', true end
    if not is('isDanger', u) then return nil end
    if is('isSemiMegabeast', u) then return 'semi-megabeast', false end
    if changed(u) then return 'were', false end
    local T = mod('ai-threats')
    local okw, cursed = pcall(function() return T.were_cursed(u) end)
    if okw and cursed then return 'were', false end
    if is('isNightCreature', u) then return 'night creature', false end
    return nil
end

-- A weapon in its hands? (what can't be read counts as one)
local function armed(u)
    local ok, v = pcall(function()
        for _, it in ipairs(u.inventory) do
            if it.mode == df.inv_item_role_type.Weapon and it.item:getType() == df.item_type.WEAPON then return true end
        end
        return false
    end)
    return not ok or v
end

-- An invader still on the loose: no citizen, no guest, trader or envoy, no
-- prisoner, nothing tame, no beast of burden or wild animal.
local function invader(u)
    if not is('isInvader', u) or not is('isActive', u) or is('isDead', u) or is('isFortControlled', u) or is('isTame', u) or is('isAnimal', u)
            or is('isMerchant', u) or is('isDiplomat', u) or is('isOwnCiv', u) then return false end
    local okc, citizen = pcall(dfhack.units.isCitizen, u, true)
    if okc and citizen then return false end
    local ok, out = pcall(function()
        return u.flags1.caged or u.flags1.chained or u.flags2.visitor and not u.flags2.visitor_uninvited
    end)
    return not (ok and out)
end

local function layers(S)
    if S.layers and #S.layers > 0 then return S.layers end
    local ok, l = pcall(function() return reqscript('ai-bridge').layers_summary() end)
    S.layers = ok and type(l) == 'table' and l or nil
    return S.layers or {}
end

-- 'cavern', 'deep' (magma sea, underworld), 'outside', 'under' (the fort's rock
-- or a roof), or nil when it can't be read.
local function place_of(S, p)
    local ok, des = pcall(dfhack.maps.getTileFlags, xyz2pos(p.x, p.y, p.z))
    if not ok or not des then return nil end
    if des.feature_global then
        for _, l in ipairs(layers(S)) do
            if l.z_top and l.z_bottom and p.z <= l.z_top and p.z >= l.z_bottom then
                return tostring(l.name):find('^Cavern') and 'cavern' or 'deep'
            end
        end
        return 'cavern'          -- a world layer, which one unread: the recall harms nobody
    end
    return des.outside and 'outside' or 'under'
end

local function gate_module()
    local G = mod('ai-gates')
    if G and type(G.GATES) == 'table' and G.GATES.scanned then return G, G.GATES end
    return G, nil
end

local function soldier(u)
    local ok, sq = pcall(function() return u.military.squad_id end)
    return ok and type(sq) == 'number' and sq >= 0
end

-- The citizens outside the fort (the gate scan's map of the inside, as
-- ai-gates' citizens_outside; the tile's own flag with no map):
-- {{u, d (tiles to the nearest way in, nil unknown), soldier, recruit (no weapon yet)}}.
local function outsiders()
    local N = mod('ai-near-gates')
    local _, GT = gate_module()
    local inside = GT and GT.inside
    local gates = GT and N and N.gate_list(GT.entrances) or {}
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local p = u.pos
        local yes
        if inside then
            local k = (p.z * 4096 + p.y) * 4096 + p.x             -- ai-gates' key()
            yes = not inside[k]
            if not yes then
                for _, e in ipairs(GT.entrances or {}) do if e.porch and e.porch[k] then yes = true end end
            end
        else
            local ok, des = pcall(dfhack.maps.getTileFlags, xyz2pos(p.x, p.y, p.z))
            yes = ok and des and des.outside
        end
        if yes then
            local d = #gates > 0 and N.reach({x = p.x, y = p.y, z = p.z}, gates, 0) or nil
            local s = soldier(u)
            table.insert(out, {u = u, d = d, soldier = s, recruit = s and not armed(u)})
        end
    end
    return out
end

-- --- the answers -----------------------------------------------------------------

-- Jobs never taken from a dwarf by call_in.
local KEEP_JOBS = {'Rest', 'Sleep', 'Wounded', 'Patient', 'Water', 'Food', 'Strange', 'Lever', 'Drink', 'Eat'}

-- The outdoor civilians' jobs farther out than `far` dropped, so they choose
-- again at once (inside, by the alarm or the burrow) instead of finishing. The count.
-- recruits: soldiers with no weapon too.
local function call_in(outs, far, recruits)
    local n = 0
    for _, o in ipairs(outs) do
        if (not o.soldier or recruits and o.recruit) and (o.d == nil or o.d > far) then
            pcall(function()
                local job = o.u.job.current_job
                if not job or o.u.mood >= 0 then return end
                local name = tostring(df.job_type[job.job_type])
                for _, k in ipairs(KEEP_JOBS) do if name:find(k, 1, true) then return end end
                if not U.fetching_gear(o.u) and U.drop_job(o.u, true) then n = n + 1 end
            end)
        end
    end
    return n
end

local function sound(S, ep, now)
    if ep.alarm_tick or ep.alarm_tries >= ALARM_TRIES or now < (ep.alarm_next or 0) then return end
    local okr, on = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    if okr and on then
        ep.alarm_tick, ep.alarm_by = now, 'already on'
        return
    end
    ep.alarm_tries, ep.alarm_next = ep.alarm_tries + 1, now + RETRY
    local ok, r = pcall(function() return reqscript('ai-bridge').act_civ_alert({on = true}) end)
    if ok and type(r) == 'table' and r.ok and r.on ~= false then
        ep.alarm_tick, ep.alarm_by, ep.alarm_why = now, r.already_on and 'already on' or 'the watch', nil
        if not r.already_on then S.alarm = {tick = now, id = ep.id, name = ep.name, kind = ep.kind} end
    else
        ep.alarm_why = short(ok and type(r) == 'table' and r.error or r)
    end
end

-- Pure: may a gate shut on a beast db tiles from it now? outs: {{d}}, waited:
-- ticks since the beast came. false while one of the fort's own can still get in,
-- or while a distance is unknown (the gate watcher still shuts at 12 tiles).
function may_shut(outs, db, waited)
    if type(db) ~= 'number' then return false end
    for _, o in ipairs(outs) do
        if type(o.d) ~= 'number' then return false end
        if o.d + MARGIN < db and (o.d <= CLOSE or waited <= WAIT_FAR) then return false end
    end
    return true
end

-- (0.109.2) Why a gate still stands open for a great beast on the surface: how many of the
-- fort's own it waits for, at most, civilians and soldiers apart, and until when.
-- 24 Dec: two titans, no gate shut, and the record did not say it was the squads going out
function note_open(ep, outs, now)
    local o = ep.open_for or {civilians = 0, soldiers = 0}
    local civ, sol = 0, 0
    for _, r in ipairs(outs) do if r.soldier then sol = sol + 1 else civ = civ + 1 end end
    o.civilians, o.soldiers = math.max(o.civilians, civ), math.max(o.soldiers, sol)
    if civ > 0 then o.civilians_until = now - ep.surface_tick end
    if sol > 0 then o.soldiers_until = now - ep.surface_tick end
    ep.open_for = o
end

-- The gate watcher armed; for a great beast each surface gate shut.
local function gates_step(S, ep, outs, now)
    if ep.gates_over or now < (ep.gates_next or 0) then return end
    local G, GT = gate_module()
    if not GT then ep.gates_why, ep.gates_next = 'the entrances are not scanned yet', now + RETRY; return end
    if not GT.armed then
        if ep.armed_tick then ep.gates_over = 'the planner opened the gates'; return end
        local ok, r = pcall(G.arm)
        if not (ok and type(r) == 'table' and r.ok) then
            ep.gates_why = short(ok and type(r) == 'table' and r.error or r)
            ep.gates_next = now + RETRY
            return
        end
    end
    ep.armed_tick, ep.gates_why = ep.armed_tick or now, nil
    if not ep.great or ep.place ~= 'outside' then
        ep.gates_over = 'left to the gate watcher'       -- 12 tiles, or coming with nobody outside
        return
    end
    local N = mod('ai-near-gates')
    local lure = G.lure_holds()
    local left, shut = 0, 0
    ep.closed_once = ep.closed_once or {}
    for _, e in ipairs(GT.entrances or {}) do
        local unread = false
        -- being opened: it still reads shut, the pull that opens it on its way
        local opening = GT.opening and GT.opening[e.id]
        local skip = e.kind ~= 'surface' or #(e.equipment or {}) == 0
        if not skip and next(lure) then
            for id in pairs(G.entrance_gate_ids(e)) do if lure[id] then skip = true end end
        end
        if not skip then
            local okh, held = pcall(function() return reqscript('ai-mission-way').mission_held(e.id) end)
            if okh and held == true then skip = true end          -- travellers going out: the gate watcher's 12 tiles
            unread = not okh
        end
        if unread then
            left = left + 1                                       -- who goes out by it can't be read: looked at again
        elseif ep.closed_once[e.id] then
            -- shut once for this beast: opened since, that was the planner's word
        elseif skip or not opening and G.open_pieces(e) == 0 then
            -- nothing of this entrance to shut
        elseif opening or not GT.closed[e.id] then
            local db = N.reach({x = ep.x, y = ep.y, z = ep.z}, {{x = e.x, y = e.y, z = e.z}}, 0)
            if may_shut(outs, db, now - ep.surface_tick) then
                if opening then GT.opening[e.id] = nil end
                G.set_entrance(e, true, opening)                  -- (its opening pull taken away)
                if GT.closed[e.id] then
                    shut = shut + 1
                    ep.closed_once[e.id] = true
                    table.insert(ep.gates, {id = e.id, tick = now, beast = db, outside = #outs})
                else
                    left = left + 1
                end
            else
                left = left + 1
                ep.waited_for = #outs
                note_open(ep, outs, now)
            end
        end
    end
    if shut > 0 then
        pcall(G.gates_persist)
        pcall(dfhack.gui.showAnnouncement, ('AI Overseer: %d gate(s) shut, %s has come'):format(shut, ep.name),
              COLOR_YELLOW, true)
    end
    if left == 0 then ep.shut_tick, ep.gates_over = now, 'shut' end
end

local function cavern_levels(S)
    local z1, z2
    for _, l in ipairs(layers(S)) do
        if tostring(l.name):find('^Cavern') and l.z_top and l.z_bottom then
            z1, z2 = math.min(z1 or l.z_bottom, l.z_bottom), math.max(z2 or l.z_top, l.z_top)
        end
    end
    return z1, z2
end

local free_from_leash                -- below

local function recall(S, ep, now)
    if ep.recall_tick or now < (ep.recall_next or 0) then return end
    local z1, z2 = cavern_levels(S)
    local T = mod('ai-threats')
    local okb, below = pcall(function() return T.citizens_in_caverns(z1, z2) end)
    if okb and #below == 0 then
        ep.recall_tick, ep.below = now, 0
        return
    end
    -- the recall takes nobody who is in another burrow: out of the leash first
    if okb then free_from_leash(below) end
    below = okb and #below
    -- the planner's own action (planner_unseen): nothing locked, nobody shut out
    local ok, r = pcall(function()
        return reqscript('ai-bridge').act_seal_cavern({layer = 'all caverns', openings = true, recall = true,
                                                       recall_only = true, z1 = z1, z2 = z2})
    end)
    if ok and type(r) == 'table' and (r.ok or r.nothing_to_do) then
        ep.recall_tick, ep.below, ep.recall_why = now, r.below or below or nil, nil
    else
        ep.recall_next, ep.recall_why = now + RETRY, short(ok and type(r) == 'table' and r.error or r)
    end
end

-- --- the look --------------------------------------------------------------------

local function begin(S, u, kind, great, now)
    local okn, name = pcall(U.name_of, u)
    local ep = {id = u.id, kind = kind, great = great, name = okn and tostring(name):sub(1, 60) or kind,
                came = now, gates = {}, alarm_tries = 0, at_start = not S.started or nil}
    S.eps[u.id] = ep
    return ep
end

local function follow(S, ep, now, outs_now)
    local u = df.unit.find(ep.id)
    if not u or is('isDead', u) then
        local L = not u and mod('ai-last-seen')
        ep.over, ep.over_why = now, u and 'dead' or L and L.gone(ep.id) or 'gone'      -- ('left': seen at the edge)
        return
    end
    if u.flags1.caged or u.flags1.chained then ep.over, ep.over_why = now, 'held'; return end
    if is('isTame', u) or is('isFortControlled', u) then ep.over, ep.over_why = now, 'no longer hostile'; return end
    ep.x, ep.y, ep.z = u.pos.x, u.pos.y, u.pos.z
    local place = place_of(S, ep)
    ep.place = place or ep.place
    if not place or place == 'deep' then return end
    if not ep.tracked and place ~= 'cavern' then
        ep.tracked = true
        pcall(function() reqscript('ai-last-seen').follow({ep.id}) end)
    end
    local hidden = is('isHidden', u)
    ep.hidden = hidden or nil
    if place == 'cavern' or (hidden and ep.kind == 'forgotten beast') then
        if not ep.at_start then
            if not ep.listed then ep.listed = true; table.insert(S.list, ep) end
            recall(S, ep, now)
        end
        return
    end
    if hidden and ep.great then return end                       -- unseen on the surface: only once it shows
    if ep.at_start and not ep.looked then ep.planner = true end   -- there already when the watch began
    if ep.planner then return end
    if not ep.surface_tick then
        ep.surface_tick, ep.sx, ep.sy, ep.sz = now, ep.x, ep.y, ep.z
        if not ep.listed then ep.listed = true; table.insert(S.list, ep) end
    end
    sound(S, ep, now)
    if ep.inside_tick and ep.gates_over then return end
    if now - ep.surface_tick > TRACK_MAX then ep.gates_over = ep.gates_over or 'given up'; return end
    local outs = outs_now()
    if not ep.outside_at then
        ep.outside_at = #outs
        ep.called_in = call_in(outs, 0, true)                    -- (0.109) unarmed soldiers too, whatever came
    end
    if S.cfg.gates then gates_step(S, ep, outs, now) else ep.gates_over = 'the Rules keep the AI off the gates' end
    if not ep.inside_tick then
        local civ = 0
        for _, o in ipairs(outs) do if not o.soldier then civ = civ + 1 end end
        ep.outside_now = #outs
        if civ == 0 then ep.civilians_tick = ep.civilians_tick or now end
        if #outs == 0 then ep.inside_tick = now end
    end
end

local function walk(S, now)
    S.walks = S.walks + 1
    local seen = {}
    for _, u in ipairs(df.global.world.units.active) do
        local id = u.id
        seen[id] = true
        if S.known[id] == nil then
            local kind, great = kind_of(u)
            S.known[id] = kind and true or false
            if kind and not S.eps[id] then begin(S, u, kind, great, now) end
            -- (those here when the watch began are the planner's: told already)
            if not kind and S.cfg.invaders and S.foes[id] == nil and invader(u) and armed(u) then
                S.foes[id] = S.started and 'new' or 'told'
            end
        end
    end
    for id in pairs(S.known) do if not seen[id] then S.known[id] = nil end end
end

-- Can p be walked to from q? (unread, or no walk group at either: it can)
local function walks(p, q)
    local ok, v = pcall(function()
        local a, b = dfhack.maps.getWalkableGroup(p), dfhack.maps.getWalkableGroup(q)
        return a == 0 or b == 0 or a == b
    end)
    return not ok or v
end

-- The armed invaders: once new ones in sight are near a dwarf outside, one
-- episode for all of them, followed as a beast's is (a semi-megabeast's: the
-- gates are the gate watcher's). Where they stood a beat ago is given to the
-- gate watcher, so its first look knows their pace and need not guess it (a
-- guess shuts a hatch while they are still 32 tiles off, on whoever is out).
local function invaders_step(S, now, outs_now)
    local _, GT = gate_module()
    if GT and not GT.armed and S.foe_pos and next(S.foe_pos) then
        GT.danger_prev, GT.danger_prev_tick = S.foe_pos, S.foe_tick
    end
    local new, pos, n = {}, {}, 0
    for id, told in pairs(S.foes) do
        local u = df.unit.find(id)
        if not u or not invader(u) then
            S.foes[id] = nil
        elseif not is('isHidden', u) then
            n = n + 1
            pos[id] = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
            if told == 'new' then table.insert(new, u) end
        end
    end
    S.foe_pos, S.foe_tick = pos, now
    if GT and n > 0 then GT.foe_watch = now end
    if #new == 0 then return end
    local N = mod('ai-near-gates')
    if not N then return end
    local first, best
    for _, u in ipairs(new) do
        local place = place_of(S, pos[u.id])
        if place == 'outside' or place == 'under' then
            for _, o in ipairs(outs_now()) do
                if not o.soldier or o.recruit then
                    local d = N.reach(pos[u.id], {o.u.pos}, 0)
                    if d <= INVADER_NEAR and (not best or d < best) and walks(u.pos, o.u.pos) then first, best = u, d end
                end
            end
        end
    end
    if not first then return end
    for id in pairs(pos) do S.foes[id] = 'told' end
    local ep = begin(S, first, 'invaders', false, now)
    ep.count, ep.near = n, best
    if n > 1 then ep.name = ('%s and %d more'):format(ep.name, n - 1) end
    local gates = GT and N.gate_list(GT.entrances) or {}
    local dg = #gates > 0 and N.reach(pos[first.id], gates, 0)
    if dg and dg > ARM_NOW then ep.gates_next = now + BEAT end
end

local function sig_of(active)
    local n = #active
    local ok, last = pcall(function() return active[n - 1].id end)
    return n * 1000003 + (ok and last or 0)
end

local function near_state()
    local N = mod('ai-near-gates')
    if not N then return nil end
    local d = U.site_get(N.STATE_KEY, {})
    return N, type(d) == 'table' and d or {}
end

local curfew_step, let_go, sweep            -- below

-- One look. Returns nothing; what it did stands in the report.
function look()
    local S = state()
    local now = now_tick()
    if not now then return end
    if S.last and now < S.last then fresh(S) end                 -- an older save loaded
    S.last = now
    S.beats = S.beats + 1
    local off, readable = ai_off()
    if not readable then S.off = "can't read whether the AI is halted: nothing done"; return end
    S.off = off
    if S.off then let_go(S, S.off); return end
    local phase = moon_phase(df.global.cur_year_tick)
    S.phase = phase
    if S.cfg.watch then
        local full = (phase == 27 or phase == 0) and MOON_FULL_BEATS or FULL_BEATS
        local sig = sig_of(df.global.world.units.active)
        if S.beats % full == 0 then
            for id, v in pairs(S.known) do if v == false then S.known[id] = nil end end   -- looked at afresh
            S.sig = nil
        end
        if sig ~= S.sig then walk(S, now); S.sig = sig end
        local outs
        local function outs_now() outs = outs or outsiders(); return outs end
        if S.cfg.invaders and next(S.foes) then
            local ok, err = pcall(invaders_step, S, now, outs_now)
            if not ok then S.errors, S.error = S.errors + 1, short(err) end
        end
        if S.beats % 2 == 0 then
            local W, N = mod('ai-birds-watch'), mod('ai-near-gates')
            local ok, err = pcall(function()
                if not W or not N then return end                -- (nothing of it in the report: the brain knows)
                W.look(S, now, {mode = S.cfg.birds, sig = sig, outs = outs_now, reach = N.reach,
                                sound = function(ep, t) sound(S, ep, t) end, call_in = function(o) return call_in(o, 0, true) end})
            end)
            if not ok then S.errors, S.error = S.errors + 1, short(err) end
        end
        if S.beats % 2 == 0 then                                 -- (0.109.4)
            local W = mod('ai-breach-watch')
            local ok, err = pcall(function()
                if W then W.look(S, now, {mode = S.cfg.breach, sig = sig, invader = invader, sound = function(ep, t) sound(S, ep, t) end}) end
            end)
            if not ok then S.errors, S.error = S.errors + 1, short(err) end
        end
        for id, ep in pairs(S.eps) do
            local ok, err = pcall(follow, S, ep, now, outs_now)
            if not ok then S.errors, S.error = S.errors + 1, short(err) end
            ep.looked = true
            if ep.over then S.eps[id], S.known[id] = nil, nil end
        end
        while #S.list > KEEP do table.remove(S.list, 1) end
        S.started = true
    end
    curfew_step(S, phase, now)
    if S.beats % 4 == 0 and (S.cfg.leash.on or S.cfg.cur) then
        local N, nd = near_state()
        if N and S.cfg.leash.on and not S.cfg.cur and nd.on ~= true then
            S.cfg.leash = {}                                     -- let go by the planner's near_gates
            save(S.cfg)
        else
            sweep(S)
        end
    end
end

-- --- the leash -------------------------------------------------------------------

local function burrow_of(N)
    local A = mod('ai-society')
    local ok, b = pcall(function() return A.find_burrow(N.BURROW_NAME) end)
    return ok and b or nil
end

local function has_labor(u, name)
    local ok, v = pcall(function() return u.status.labors[df.unit_labor[name]] end)
    return ok and v == true
end

-- Places past the radius the fort has a reason to go to: the trade depot, what
-- is being built or dug, its wells and water zones (nobody goes thirsty for the
-- leash), one of its own wounded lying there, or dead not yet buried. {{x1, y1, x2, y2, z}}
local function lies_wounded(u)
    local ok, yes = pcall(function()
        return u.flags1.on_ground and u.health and u.health.flags.needs_healthcare and not dfhack.units.isDead(u)
    end)
    return ok and yes == true
end

local function reasons(N, gates, radius)
    local out = {}
    local function add(x1, y1, x2, y2, z)
        if #out >= 40 then return end
        local okf, des = pcall(dfhack.maps.getTileFlags, xyz2pos(x1, y1, z))
        if not (okf and des and (des.outside or des.light)) then return end
        local _, near = N.reach({x = x1, y = y1, z = z}, gates, radius)
        if not near then table.insert(out, {x1 - 2, y1 - 2, x2 + 2, y2 + 2, z}) end
    end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if lies_wounded(u) then add(u.pos.x, u.pos.y, u.pos.x, u.pos.y, u.pos.z) end
    end
    for _, b in ipairs(df.global.world.buildings.all) do
        pcall(function()
            local kind = b:getType()
            if kind == df.building_type.TradeDepot or kind == df.building_type.Well
                    or kind == df.building_type.Civzone and b.type == df.civzone_type.WaterSource
                    or b:getBuildStage() < b:getMaxBuildStage() then
                add(b.x1, b.y1, b.x2, b.y2, b.z)
            end
        end)
    end
    for _, b in ipairs(df.global.world.buildings.all) do      -- (0.109.1) a field with a crop set this season
        pcall(function()
            if b:getType() == df.building_type.FarmPlot and b.plant_id[df.global.cur_year_tick // 100800] >= 0 then
                add(b.x1, b.y1, b.x2, b.y2, b.z)
            end
        end)
    end
    pcall(function()
        for _, job in utils.listpairs(df.global.world.jobs.list) do
            if #out >= 40 then break end
            if df.job_type.attrs[job.job_type].type == df.job_type_class.Digging then
                add(job.pos.x, job.pos.y, job.pos.x, job.pos.y, job.pos.z)
            end
        end
    end)
    for _, it in ipairs(df.global.world.items.other.CORPSE) do
        pcall(function()
            local u = it.flags.on_ground and df.unit.find(it.unit_id)
            if u and dfhack.units.isOwnCiv(u) and not dfhack.units.isAnimal(u) then
                add(it.pos.x, it.pos.y, it.pos.x, it.pos.y, it.pos.z)
            end
        end)
    end
    return out
end

-- (keep: {gates, radius}: tiles within it are left as they are; taken out: only the
-- open surface, never a tile of the inside that lies under the box)
local function each_box_tile(b, boxes, on, keep)
    local sx, sy = dfhack.maps.getTileSize()
    local N = keep and mod('ai-near-gates')
    local n = 0
    for _, r in ipairs(boxes or {}) do
        for y = math.max(0, r[2]), math.min(sy - 1, r[4]) do
            for x = math.max(0, r[1]), math.min(sx - 1, r[3]) do
                local near = false
                if N then local _; _, near = N.reach({x = x, y = y, z = r[5]}, keep[1], keep[2]) end
                if not near and not on then
                    local okf, des = pcall(dfhack.maps.getTileFlags, xyz2pos(x, y, r[5]))
                    near = okf and des and not des.outside and not des.light
                end
                if not near and pcall(dfhack.burrows.setAssignedTile, b, xyz2pos(x, y, r[5]), on) then n = n + 1 end
            end
        end
    end
    return n
end

local function gate_points()
    local N = mod('ai-near-gates')
    local _, GT = gate_module()
    return N and GT and N.gate_list(GT.entrances) or {}
end

-- ai-near-gates' burrow holds the dug fort and the boxes round the gates: right for
-- an alarm, but as a standing burrow it would stop every dig (a wall to be dug is
-- not in it) and all cavern work. So the leash's and the curfew's hold everything
-- under the ground (by the map's own flags): what is inside, less what is lit (under
-- trees), and the boxes. Only the open surface past the radius is left out.
-- (0.109.1) By the burrow plugin's own functions and the burrow itself: its command
-- takes any text for a NAME (an id as text found nothing: 108 of 108 leashes failed
-- in the night of 24 Dec). In C++, some 0.2 s for a whole map; the shelter's fill, drawn
-- first and then covered by this, took 1-2 s. N.set's drawer: a number, or nil and why.
local function underground(N, b, gates, radius)
    local okp, P = pcall(require, 'plugins.burrow')
    if not okp or type(P) ~= 'table' or not P.burrow_tiles_add then return nil, "DFHack's burrow plugin is not there" end
    local ok, err = pcall(function()
        P.burrow_tiles_add(b, {'INSIDE'})
        P.burrow_tiles_remove(b, {'LIGHT'})
        local sx, sy, sz = dfhack.maps.getTileSize()
        for _, g in ipairs(gates) do
            P.burrow_tiles_box_add(b, {
                x1 = math.max(0, g.x - radius), x2 = math.min(sx - 1, g.x + radius),
                y1 = math.max(0, g.y - radius), y2 = math.min(sy - 1, g.y + radius),
                z1 = math.max(0, g.z - N.NEAR_Z), z2 = math.min(sz - 1, g.z + N.NEAR_Z)})
        end
    end)
    if not ok then return nil, 'the burrow plugin failed: ' .. short(err) end
    -- seen to be so: a tile of rock well under the gate
    local g = gates[1]
    for dz = 10, 40, 5 do
        local pos = xyz2pos(g.x, g.y, g.z - dz)
        local ok, des = pcall(dfhack.maps.getTileFlags, pos)
        if ok and des and not des.outside and not des.light then
            local oka, has = pcall(dfhack.burrows.isAssignedTile, b, pos)
            if oka and has then return #b.block_x * 256 end      -- (its blocks' tiles, at most)
            return nil, 'the rock under the fort did not join the burrow'
        end
    end
    return nil, 'no rock under the gate could be read'
end

local function drawer(N) return function(b, gates, radius) return underground(N, b, gates, radius) end end

-- Free logs a leashed dwarf may use: in the fort, or within radius of a way in.
function logs_near(radius)
    local N = mod('ai-near-gates')
    local gates = gate_points()
    if not N or #gates == 0 then return nil end
    local n = 0
    for _, it in ipairs(df.global.world.items.other.WOOD) do
        pcall(function()
            if not U.item_free(it) then return end
            local x, y, z = dfhack.items.getPosition(it)
            if not x then return end
            local des = dfhack.maps.getTileFlags(xyz2pos(x, y, z))
            local _, near = N.reach({x = x, y = y, z = z}, gates, radius)
            if near or (des and not des.outside and not des.light) then n = n + it:getStackSize() end
        end)
    end
    return n
end

-- Is the leash what the burrow holds now? (the planner's danger leash redraws it;
-- the brain keeps the two radii apart)
local function leash_live(d, nd)
    return d.leash.on == true and nd.on == true and nd.radius == d.leash.radius and (d.leash.sig == nil or d.leash.sig == nd.sig)
end

-- Is the burrow this file's: the leash, or a curfew's own? (never the danger's)
local function burrow_ours(d, nd)
    return leash_live(d, nd) or (d.cur ~= nil and d.cur.mode == 'own')
end

-- Who the moon's ring took in though the list has them free (the wood cutters):
-- unit id (text) -> true. Let go as the members are.
local function ring_guests(d, nd)
    return leash_live(d, nd) and d.cur and type(d.cur.temp) == 'table' and d.cur.temp or {}
end

-- These out of the near-gates burrow and its list, if it is this file's. How many.
free_from_leash = function(units)
    local N, nd = near_state()
    if not N or type(nd.members) ~= 'table' then return 0 end
    local d = state().cfg
    if not burrow_ours(d, nd) then return 0 end
    local guests, sent = ring_guests(d, nd), false
    local b, n = burrow_of(N), 0
    for _, u in ipairs(b and units or {}) do
        local id = tostring(u.id)
        if (nd.members[id] or guests[id]) and pcall(dfhack.burrows.setAssignedUnit, b, u, false) then
            if guests[id] then guests[id], sent = nil, true end
            nd.members[id] = nil
            n = n + 1
        end
    end
    if n > 0 then U.site_put(N.STATE_KEY, nd) end
    if sent then save(d) end
    return n
end

-- Thirsty or hungry past the marks, and not drinking, eating or asleep just now.
local function dry(u)
    local ok, yes = pcall(function()
        if u.counters2.thirst_timer < LEASH_THIRST and u.counters2.hunger_timer < LEASH_HUNGER then return false end
        if not dfhack.units.isSane(u) then return false end
        local job = u.job.current_job
        local name = job and tostring(df.job_type[job.job_type]) or ''
        return not (name:find('Drink', 1, true) or name:find('Eat', 1, true) or name:find('Sleep', 1, true)
                    or name:find('Rest', 1, true))
    end)
    return ok and yes == true
end

-- The last days' let out thirsty or hungry: how many.
local function parched(S, now)
    local n = 0
    for id, t in pairs(S.parched or {}) do
        if now - t > PARCHED_TICKS or now < t then S.parched[id] = nil else n = n + 1 end
    end
    return n
end

-- Jobs called off in the last day, but for those an enemy broke off ("Interrupted by
-- ..."). For want of a material ("Needs ...") too: it may lie where nobody may go.
local function cancels(now)
    local ok, n = pcall(function()
        local list, n = df.global.world.status.announcements, 0
        for i = #list - 1, math.max(0, #list - CANCEL_SCAN), -1 do
            local r = list[i]
            local t = r.year * 403200 + r.time
            if now - t > 1200 then break end
            if t <= now and r.type == df.announcement_type.CANCEL_JOB and not r.flags.continuation then
                if not tostring(r.text):lower():find('interrupted', 1, true) then
                    n = n + 1 + math.max(0, r.repeat_count or 0)
                end
            end
        end
        return n
    end)
    return ok and n or nil
end

-- The other burrows take nobody who is already in one (the hospital's, the calm
-- rooms', the cavern recall), a dwarf in two may go to either (the recreation
-- burrow then keeps nobody), and a mood gathers only inside its burrows. Harmless
-- for the days of a danger, not for a standing leash: so whoever another burrow
-- wants or has, the sick, the raging, the moody, and those in the caverns while a
-- great beast is down there, come out of the leash within 200 ticks. The next look
-- over the leash (days later) takes them back.
sweep = function(S)
    local N, nd = near_state()
    if not N or type(nd.members) ~= 'table' or not burrow_ours(S.cfg, nd) then return end
    local guests = ring_guests(S.cfg, nd)
    if next(nd.members) == nil and next(guests) == nil then return end
    local b = burrow_of(N)
    if not b then return end
    local A, T = mod('ai-society'), mod('ai-tantrums')
    local out, hurt = {}, {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if lies_wounded(u) then                                  -- where nobody leashed could fetch him: his place joins
            local x, y, z = u.pos.x, u.pos.y, u.pos.z
            local ok, has = pcall(dfhack.burrows.isAssignedTile, b, xyz2pos(x, y, z))
            if ok and not has then table.insert(hurt, {x - 2, y - 2, x + 2, y + 2, z}) end
        end
        if nd.members[tostring(u.id)] or guests[tostring(u.id)] then
            local free = false
            pcall(function()
                free = u.mood >= 0
                for _, id in ipairs(u.burrows) do if id ~= b.id then free = true end end
            end)
            if not free then local ok, v = pcall(function() return A.is_patient(u) end); free = ok and v == true end
            if not free then local ok, v = pcall(function() return T.in_tantrum(u) end); free = ok and v == true end
            if not free and dry(u) then
                free, S.parched = true, S.parched or {}
                S.parched[u.id] = now_tick()
            end
            if free then table.insert(out, u) end
        end
    end
    for _, ep in pairs(S.eps) do
        if ep.place == 'cavern' and ep.great then
            local ok, below = pcall(function() return mod('ai-threats').citizens_in_caverns(cavern_levels(S)) end)
            for _, u in ipairs(ok and below or {}) do table.insert(out, u) end
            break
        end
    end
    if #hurt > 0 then
        each_box_tile(b, hurt, true)
        if leash_live(S.cfg, nd) then                            -- (taken out again by the look over the leash)
            S.cfg.leash.boxes = S.cfg.leash.boxes or {}
            for _, r in ipairs(hurt) do table.insert(S.cfg.leash.boxes, r) end
            save(S.cfg)
        end
    end
    if #out > 0 then S.freed = (S.freed or 0) + free_from_leash(out) end
end

-- The leash (action arrivals_leash): the civilians' work outside kept within
-- `radius` of the gates. wood: the cutters and a few haulers of wood go free.
-- birds: the same burrow for birds that stay (planner_near_gates), told apart in the
-- report: the leash itself is off then.
function leash(on, radius, wood, dry_run, birds)
    local N, nd = near_state()
    if not N then return {ok = false, error = 'ai-near-gates could not be loaded'} end
    local d = saved()
    if d.cur then return {ok = false, rejected = true, waiting = true, error = 'the full moon curfew holds the burrow'} end
    if not on then
        local r = N.set(false, nil, dry_run)
        if not dry_run and r.ok then d.leash = {}; save(d) end
        return r
    end
    local c0 = os.clock()
    local was = leash_live(d, nd)
    local r = N.set(true, radius, dry_run, nil, drawer(N))
    if dry_run or r.rejected then return r end
    local function failed(why)                   -- never a standing burrow that stops the digging
        N.set(false, nil, false)
        d.leash = {failed = why, tick = now_tick()}
        save(d)
        return {ok = false, error = why}
    end
    if not r.ok then return failed(r.error) end
    N, nd = near_state()
    local b = burrow_of(N)
    if not b then return failed('the near-gates burrow was not found') end
    local gates = gate_points()
    if not r.drawn and not was then
        local ok, why = underground(N, b, gates, radius)
        if not ok then return failed(why) end
    end
    local boxes = reasons(N, gates, radius)
    if not r.drawn then each_box_tile(b, d.leash.boxes, false, {gates, radius}) end
    each_box_tile(b, boxes, true)
    local exempt = {}
    if wood then
        local cut, haul = 0, 0
        nd.members = type(nd.members) == 'table' and nd.members or {}
        local people = dfhack.units.getCitizens(true)
        for pass = 1, 2 do
            for _, u in ipairs(people) do
                local id = tostring(u.id)
                if nd.members[id] and not is('isChild', u) and not is('isBaby', u) then
                    local take = pass == 1 and cut < EXEMPT_CUTTERS and has_labor(u, 'CUTWOOD')
                        or pass == 2 and haul < EXEMPT_HAULERS and has_labor(u, 'HAUL_WOOD')
                    if take and pcall(dfhack.burrows.setAssignedUnit, b, u, false) then
                        nd.members[id] = nil
                        table.insert(exempt, u.id)
                        if pass == 1 then cut = cut + 1 else haul = haul + 1 end
                    end
                end
            end
        end
        U.site_put(N.STATE_KEY, nd)
        r.cutters, r.haulers = cut, haul
    end
    d.leash = {on = true, radius = radius, wood = wood and true or false, exempt = exempt, boxes = boxes,
               birds = birds or nil, sig = nd.sig, tick = now_tick(), ms = math.floor((os.clock() - c0) * 1000)}
    save(d)
    r.exempt, r.reasons = #exempt, #boxes
    return r
end

-- --- the full moon's curfew ------------------------------------------------------

-- The surface tiles between the two radii round each way in, put in or taken out.
local function ring(N, b, gates, radius, tight, on)
    local sx, sy, sz = dfhack.maps.getTileSize()
    local n = 0
    for _, g in ipairs(gates) do
        for z = math.max(0, g.z - N.NEAR_Z), math.min(sz - 1, g.z + N.NEAR_Z) do
            for y = math.max(0, g.y - radius), math.min(sy - 1, g.y + radius) do
                for x = math.max(0, g.x - radius), math.min(sx - 1, g.x + radius) do
                    local own = math.abs(x - g.x) <= tight and math.abs(y - g.y) <= tight
                    local pos = not own and xyz2pos(x, y, z)
                    local des = pos and dfhack.maps.getTileFlags(pos)
                    if des and (des.outside or des.light) then
                        local _, near = N.reach(pos, gates, tight)
                        if not near then
                            dfhack.burrows.setAssignedTile(b, pos, on)
                            n = n + 1
                        end
                    end
                end
            end
        end
    end
    return n
end

local function curfew_begin(S, d, now)
    local N, nd = near_state()
    if not N then return end
    local c0 = os.clock()
    local cur = {since = now, radius = d.curfew_radius}
    local gates = gate_points()
    if #gates == 0 then return end
    local b = nd.on and burrow_of(N) or nil
    if b and type(nd.radius) == 'number' and nd.radius <= d.curfew_radius then
        cur.mode = 'as it is'                                    -- a danger holds them nearer already
    elseif b then
        cur.mode, cur.from, cur.gates = 'ring', nd.radius, gates
        cur.sig, cur.temp = nd.sig, {}
        ring(N, b, gates, nd.radius, d.curfew_radius, false)
        each_box_tile(b, d.leash.boxes, false, {gates, d.curfew_radius})
    else
        local r = N.set(true, d.curfew_radius, false, nil, drawer(N))
        if not r.ok then
            S.curfew_why = short(r.error)
            if not r.rejected then S.curfew_next = now + 28 * 1108 end
            return
        end
        cur.mode = 'own'
    end
    for _, id in ipairs(b and leash_live(d, nd) and d.leash.exempt or {}) do      -- the free cutters home for the nights
        local u = df.unit.find(id)
        cur.temp = cur.temp or {}
        if u and pcall(dfhack.burrows.setAssignedUnit, b, u, true) then cur.temp[tostring(id)] = true end
    end
    local outs = outsiders()
    cur.outside, cur.called_in = #outs, call_in(outs, d.curfew_radius)
    cur.ms = math.floor((os.clock() - c0) * 1000)
    d.cur, S.curfew_why = cur, nil
    save(d)
end

local function curfew_end(S, d, now, why)
    local cur = d.cur
    local N, nd = near_state()
    if not N then return end
    local c0 = os.clock()
    if cur.mode ~= 'own' then
        local b = nd.on and burrow_of(N) or nil
        if b then
            for _, id in ipairs(d.leash.exempt or {}) do
                local u = df.unit.find(id)
                if u and not (nd.members or {})[tostring(id)] then pcall(dfhack.burrows.setAssignedUnit, b, u, false) end
            end
            if cur.mode == 'ring' and nd.sig == cur.sig then
                ring(N, b, cur.gates, cur.from, cur.radius, true)
                each_box_tile(b, d.leash.boxes, true)
            end
        end
    elseif cur.mode == 'own' then
        local danger = false
        for _, ep in pairs(S.eps or {}) do if ep.surface_tick then danger = true end end
        -- (a danger, or a burrow the planner has drawn anew since: the planner's to let go)
        if nd.on and nd.radius == cur.radius and (not danger or why) then N.set(false, nil, false) end
    end
    S.last_curfew = {since = cur.since, till = now, mode = cur.mode, outside = cur.outside,
                     called_in = cur.called_in, all_near = cur.all_near, why = why,
                     ms = (cur.ms or 0) + math.floor((os.clock() - c0) * 1000)}
    d.cur = nil
    save(d)
end

curfew_step = function(S, phase, now)
    local d = S.cfg
    if d.cur then
        if not curfew_phase(phase) or now - d.cur.since > 5 * 1108 or now < d.cur.since or not d.curfew then
            curfew_end(S, d, now)
        elseif not d.cur.all_near and S.beats % 4 == 0 then
            local far = 0
            for _, o in ipairs(outsiders()) do
                if not o.soldier and (o.d == nil or o.d > d.cur.radius) then far = far + 1 end
            end
            if far == 0 then d.cur.all_near = now; save(d) end
        end
    elseif d.curfew and curfew_phase(phase) and phase ~= CURFEW_LAST and now >= (S.curfew_next or 0) then
        S.curfew_next = now + 10 * BEAT
        if #dfhack.units.getCitizens(true) >= d.curfew_min then curfew_begin(S, d, now) end
    end
end

-- Halted or the brain away: the curfew ended, the leash let go (never the
-- danger's own burrow, which is another radius).
let_go = function(S, why)
    local d = S.cfg
    if d.cur then curfew_end(S, d, S.last, why) end
    if d.leash.on then
        local N, nd = near_state()
        if N and leash_live(d, nd) then N.set(false, nil, false) end
        d.leash = {let_go = why}
        save(d)
    end
end

-- --- the loop --------------------------------------------------------------------

local function alive(S)
    if not S.timer then return false end
    if type(dfhack.timeout_active) ~= 'function' then return true end
    local ok, active = pcall(dfhack.timeout_active, S.timer)
    return ok and active ~= nil and active ~= false
end

-- Is there anything to beat for?
local function needed(d) return (d.watch or d.curfew or d.cur or d.leash.on) and true or false end

local function make_beat(token)
    local beat
    beat = function()
        local S = state()
        if S.token ~= token then return end                      -- stopped, or a newer load runs
        S.timer = nil
        local c0 = os.clock()
        local ok, err = pcall(look)
        if not ok then S.errors, S.error = S.errors + 1, short(err) end
        local ms = (os.clock() - c0) * 1000
        S.ms, S.ms_max = S.ms + ms, math.max(S.ms_max, ms)
        if not needed(S.cfg) then return end                     -- switched off and the leash let go
        local okt, id = pcall(dfhack.timeout, BEAT, 'ticks', beat)
        S.timer = okt and id or nil
    end
    return beat
end

function stop()
    local S = state()
    if S.timer and type(dfhack.timeout_active) == 'function' then pcall(dfhack.timeout_active, S.timer, nil) end
    S.timer, S.token = nil, nil
end

function start()
    local S = state()
    if not dfhack.isMapLoaded() then return false end
    if S.code == CODE and alive(S) then return true end
    stop()
    if not S.known then fresh(S) end
    S.foes = S.foes or {}                    -- (a state left by an older load)
    S.code, S.token = CODE, {}
    S.cfg = saved()
    if not needed(S.cfg) then return false end
    local ok, id = pcall(dfhack.timeout, BEAT, 'ticks', make_beat(S.token))
    S.timer = ok and id or nil
    if not ok then S.error = short(id) end
    return S.timer ~= nil
end

-- The file taken away (or broken) on a live map: nothing would end the curfew or
-- let the sick out of the leash any more, so both are let go, a moment later,
-- unless a newer load of the file has taken over by then.
local function unload()
    local S = state()
    stop()
    rawset(_G, G_KEY, nil)
    if not dfhack.isMapLoaded() then return end          -- the save keeps them for the next load
    local function gone()
        local now = rawget(_G, G_KEY)
        if type(now) == 'table' and now.code or not dfhack.isMapLoaded() then return end
        S.cfg, S.eps, S.last = saved(), S.eps or {}, now_tick()
        let_go(S, 'the feature was taken away')
    end
    local ok, id = pcall(dfhack.timeout, BEAT, 'ticks', function() pcall(gone) end)
    if not ok or not id then gone() end
end

-- --- the bridge's side -----------------------------------------------------------

local function whole(v, lo, hi)
    if type(v) ~= 'number' or v ~= math.floor(v) or v < lo or v > hi then return nil end
    return math.floor(v)
end

local function act_set(a)
    for _, k in ipairs({'watch', 'curfew', 'gates'}) do
        if type(a[k]) ~= 'boolean' then return {ok = false, rejected = true, error = k .. ' must be true or false'} end
    end
    local min, radius = whole(a.curfew_min, 1, 1000), whole(a.curfew_radius, 5, 60)
    if not min or not radius then
        return {ok = false, rejected = true, error = 'curfew_min and curfew_radius are whole numbers'}
    end
    if a.invaders ~= nil and type(a.invaders) ~= 'boolean' then
        return {ok = false, rejected = true, error = 'invaders must be true or false'}
    end
    if a.birds ~= nil and a.birds ~= 'on' and a.birds ~= 'attack' and a.birds ~= 'off' then
        return {ok = false, rejected = true, error = "birds must be 'on', 'attack' or 'off'"}
    end
    if a.breach ~= nil and a.breach ~= 'watch' and a.breach ~= 'send' and a.breach ~= 'off' then
        return {ok = false, rejected = true, error = "breach must be 'watch', 'send' or 'off'"}
    end
    if a.dry_run then return {ok = true, dry_run = true} end
    local S = state()
    local d = saved()
    d.breach = a.breach or 'off'
    d.invaders, d.birds = a.invaders ~= false, a.birds or 'off'
    d.watch, d.curfew, d.gates, d.curfew_min, d.curfew_radius = a.watch, a.curfew, a.gates, min, radius
    save(d)
    S.cfg = d
    if not S.known then fresh(S) end
    if d.cur and not d.curfew then curfew_end(S, d, now_tick(), 'switched off') end
    stop()
    local on = start()
    return {ok = on or not (d.watch or d.curfew), on = on, error = not on and S.error or nil}
end

local function act_leash(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'on must be true or false'} end
    local radius = whole(a.radius or 40, 5, 60)
    if not radius then return {ok = false, rejected = true, error = 'radius 5-60'} end
    local ok, r = pcall(leash, a.on, radius, a.wood == true, a.dry_run == true, a.birds == true)
    if not ok then                                               -- half done: nobody left in it
        r = {ok = false, error = short(r)}
        if not a.dry_run then
            local d = saved()
            pcall(function() if not d.cur then near_state().set(false, nil, false) end end)
            d.leash = {failed = r.error, tick = now_tick()}
            save(d)
        end
    end
    if not a.dry_run then
        state().cfg = saved()
        if state().cfg.leash.on then start() end                 -- (the leash alone needs the looks too)
    end
    return r
end

local ROW = {'id', 'name', 'kind', 'count', 'near', 'great', 'came', 'place', 'hidden', 'surface_tick', 'sx', 'sy', 'sz', 'alarm_tick', 'alarm_by',
             'alarm_why', 'outside_at', 'called_in', 'armed_tick', 'gates', 'gates_over', 'gates_why', 'waited_for', 'open_for',
             'shut_tick', 'civilians_tick', 'inside_tick', 'outside_now', 'recall_tick', 'recall_why', 'below', 'over', 'over_why'}

function report()
    local S = state()
    local d = saved()
    local _, nd = near_state()
    local out = {on = alive(S), watch = d.watch, invaders = d.invaders, curfew = d.curfew, gates = d.gates, curfew_min = d.curfew_min,
                 curfew_radius = d.curfew_radius, beats = S.beats, walks = S.walks, errors = S.errors, error = S.error,
                 ms_avg = (S.beats or 0) > 0 and math.floor(S.ms / S.beats * 1000) / 1000 or nil,
                 ms_max = S.ms_max and math.floor(S.ms_max * 100) / 100 or nil, off = S.off, seen = {}}
    local okb, birds = pcall(function() return reqscript('ai-birds-watch').report(S, d.birds) end)
    out.birds = okb and birds.mode or nil                        -- (no such file: the brain asks for nothing)
    out.birds_watch = okb and birds or nil
    local okw, breach = pcall(function() return reqscript('ai-breach-watch').report(S, d.breach) end)
    out.breach = okw and breach.mode or nil
    out.breach_watch = okw and breach or nil
    out.moon = {phase = moon_phase(df.global.cur_year_tick), on = d.cur ~= nil, now = d.cur and
                {since = d.cur.since, radius = d.cur.radius, mode = d.cur.mode, outside = d.cur.outside, called_in = d.cur.called_in,
                 all_near = d.cur.all_near} or nil, last = S.last_curfew, why = S.curfew_why}
    local live = nd and leash_live(d, nd) or false
    out.leash = {on = live and not d.leash.birds, birds = live and d.leash.birds or nil, radius = live and d.leash.radius or nil, wood = live and d.leash.wood or false,
                 exempt = live and d.leash.exempt or nil, reasons = live and #(d.leash.boxes or {}) or nil,
                 tick = d.leash.tick, ms = d.leash.ms, let_go = d.leash.let_go, freed = S.freed, failed = d.leash.failed}
    local now = now_tick()
    if now then out.leash.parched, out.leash.cancels = parched(S, now), cancels(now) end
    out.logs_near = logs_near(live and d.leash.radius or 40)
    local okm, mine = pcall(function() return reqscript('ai-society').ai_alarm_mine() end)
    if okm and mine and S.alarm then out.alarm = S.alarm end
    for _, ep in ipairs(S.list or {}) do
        local row = {}
        for _, k in ipairs(ROW) do row[k] = ep[k] end
        table.insert(out.seen, row)
    end
    return out
end

FEATURE = {
    name = 'arrivals',
    actions = {arrivals_set = act_set, arrivals_leash = act_leash},
    dry_ok = {'arrivals_set', 'arrivals_leash'},
    halted_ok = {},
    sections = {arrivals = function() return report() end},
    pulse = {'arrivals'},
    on_load = function() start() end,
    on_unload = unload,
}
