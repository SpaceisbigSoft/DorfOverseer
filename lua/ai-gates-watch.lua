-- ai-gates-watch: the watcher's helpers: who is outside, closing and opening an entrance's
-- pieces, the lever links, the danger at a gate (the watcher's look, check(), arm(),
-- open_all(), planned gate buildings and doors are in ai-gates-watch-look).
--
-- (13e) A part of ai-gates, not a script of its own: ai-gates.lua loads it
-- into its own environment, so every name here is reqscript('ai-gates').name
-- and the helpers defined there (tile, building_at, key, ...) are in reach.
--
-- Two facts all bridge code rests on (looked up 26 Dec in the source of 53.17-r1):
--   a bridge's gate_flags: raised, raising, lowering, collapsing, has_support (df-structures df.building.xml:1166-1172,
--     building_bridge_flag). closed / closing / opening are a floodgate's; DFHack's scripts/lever.lua reads both so
--   unit.path.path: index 0 is the NEXT step, the last one the goal (DFHack plugins/remotefortressreader/
--     remotefortressreader.cpp:1805, a moving unit is drawn towards path.x[0]; plugins/siege-engine.cpp:1218-1220, walked
--     from 0 on; scripts/devel/unit-path.lua:80-85, the last one is path.dest)

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-gates-watch'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, key, unkey, gate_name = U, key, unkey, gate_name   -- (13e) the hub's and earlier parts' locals

-- (0.105.0 review) a cut entrance's porch (the open area above its hatches)
-- reads as inside on the map, but a dwarf there is shut out when the hatches
-- lock: counted as outside
function citizens_outside()
    if not GATES.inside then return 0 end
    local porches = {}
    for _, e in ipairs(GATES.entrances or {}) do
        if e.porch then table.insert(porches, e.porch) end
    end
    local n, kept = 0, nil
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local k = key(u.pos.x, u.pos.y, u.pos.z)
        local out = not GATES.inside[k]
        for _, p in ipairs(porches) do if p[k] then out = true end end
        if out and kept == nil then              -- (0.115) one walled in, a vampire for good: no gate waits for him
            local okk, ids = pcall(function() return reqscript('ai-feat-weres').kept_ids() end)
            kept = okk and type(ids) == 'table' and ids or {}
        end
        if out and not kept[u.id] then n = n + 1 end
    end
    return n
end

-- (0.105.3) B (2 Nov): one thief left inside after a siege kept the only
-- hatch shut for 2.5 real hours (1-3 FPS, 6 citizens and 51 visitors shut
-- out). DF's walk groups ignore locked doors and hatches, so "can reach the
-- dwarves" can't tell an enemy inside from one queued at a shut door; the
-- map of the inside can. Inside: on that map, not on a cut entrance's porch,
-- and more than INTRUDER_GATE_MARGIN tiles from every opening (the bit of
-- tunnel in front of a gate reads as inside). nil: no map yet (a reload).
INTRUDER_GATE_MARGIN = 10
function inside_fort(pos)
    if not GATES.scanned or not GATES.inside then return nil end
    local k = key(pos.x, pos.y, pos.z)
    if not GATES.inside[k] then return false end
    local okw, way = pcall(function() return reqscript('ai-siege-way').between(pos.x, pos.y, pos.z) end)      -- (0.114)
    if okw and way == true then return false end
    for _, e in ipairs(GATES.entrances or {}) do
        if e.porch and e.porch[k] then return false end
        for _, ik in ipairs(e.inside_list or {}) do
            local x, y, z = unkey(ik)
            if math.abs(z - pos.z) <= 2 and math.abs(x - pos.x) <= INTRUDER_GATE_MARGIN
                    and math.abs(y - pos.y) <= INTRUDER_GATE_MARGIN then
                return false
            end
        end
    end
    return true
end

-- (0.119) In the tunnel before a gate the watcher holds shut: on the map of the inside, and not in the fort. 28 Hematite 258:
-- a hammerman at x137 y124, five tiles before the raised bridge, was told as a breach "though every gate was shut".
function before_shut(pos)
    local k = key(pos.x, pos.y, pos.z)
    for _, e in ipairs(GATES.entrances or {}) do
        if e.porch and e.porch[k] and GATES.closed and GATES.closed[e.id] then return true end
    end
    return false
end

-- (fix41) At the fort's walls: on the same level and within AT_GATE_REACH
-- tiles of one of an entrance's own tiles (its inside line, the tiles just
-- outside it, its porch): at a shut door, before a raised bridge, in the
-- tunnel in front of a gate. (fix41-ff) Measured against the entrances, not
-- every inside tile (an enemy outside a solid wall of the fort is not at a
-- gate), and the same z only (a flier over the roof isn't either). The
-- crossbows shoot at a fire breather only there (brain/planner_firebreath.py):
-- one that "can reach the dwarves" behind shut gates away from them has a
-- way in nobody mapped, and the marksdwarves would walk out along it.
AT_GATE_REACH = 2
function at_fort_walls(pos)
    if not GATES.scanned or not GATES.inside then return nil end
    local function near(k)
        local x, y, z = unkey(k)
        return z == pos.z and math.abs(x - pos.x) <= AT_GATE_REACH and math.abs(y - pos.y) <= AT_GATE_REACH
    end
    for _, e in ipairs(GATES.entrances or {}) do
        for _, k in ipairs(e.inside_list or {}) do if near(k) then return true end end
        for k in pairs(e.outs or {}) do if near(k) then return true end end
        for k in pairs(e.porch or {}) do if near(k) then return true end end
    end
    return false
end

-- The ids of live, loose enemies standing inside the fort (at most 50), or
-- nil without a map of the inside
function intruders_inside()
    if not GATES.scanned or not GATES.inside then return nil end
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do
        local ok, yes = pcall(function()
            return dfhack.units.isAlive(u) and not u.flags1.caged and not u.flags1.chained
                and not dfhack.units.isCitizen(u) and (dfhack.units.isDanger(u) or dfhack.units.isInvader(u))
                and inside_fort(u.pos) == true
        end)
        if ok and yes then table.insert(out, u.id) end
        if #out >= 50 then break end
    end
    return out
end

-- (fix41) The ids of live, loose enemies at the fort's walls (not inside;
-- at most 50), or nil without a map of the inside. (fix41-ff) `ids`: only
-- these units looked at (the fire breathers: the only ones asked about).
function intruders_at_walls(ids)
    if not GATES.scanned or not GATES.inside then return nil end
    local out = {}
    local units = {}
    if type(ids) == 'table' then
        for _, id in ipairs(ids) do
            local u = df.unit.find(id)
            if u then units[#units + 1] = u end
        end
    else
        units = df.global.world.units.active
    end
    for _, u in ipairs(units) do
        local ok, yes = pcall(function()
            return dfhack.units.isAlive(u) and not u.flags1.caged and not u.flags1.chained
                and not dfhack.units.isCitizen(u) and (dfhack.units.isDanger(u) or dfhack.units.isInvader(u))
                and inside_fort(u.pos) ~= true and at_fort_walls(u.pos) == true
        end)
        if ok and yes then table.insert(out, u.id) end
        if #out >= 50 then break end
    end
    return out
end

-- (0.105.4 review) visitors outside the map of the inside (or on a cut
-- entrance's porch): the ones a shut gate keeps out. nil without a map
function visitors_outside()
    if not GATES.scanned or not GATES.inside then return nil end
    local n = 0
    for _, u in ipairs(df.global.world.units.active) do
        local ok, yes = pcall(function()
            if not (dfhack.units.isAlive(u) and dfhack.units.isVisitor(u) and not dfhack.units.isCitizen(u)) then
                return false
            end
            local k = key(u.pos.x, u.pos.y, u.pos.z)
            if not GATES.inside[k] then return true end
            for _, e in ipairs(GATES.entrances or {}) do
                if e.porch and e.porch[k] then return true end
            end
            return false
        end)
        if ok and yes then n = n + 1 end
    end
    return n
end

-- (0.105.48, K2) the absolute tick (nil if unread), for the watcher's own marks
function now_tick_abs()
    local ok, t = pcall(U.abs_tick)
    return ok and t or nil
end

-- (0.105.48, K2) The PullLever jobs waiting at a lever taken away: how many.
function remove_pulls(lever_id)
    local n = 0
    pcall(function()
        local lv = df.building.find(lever_id)
        local jobs = {}
        for _, j in ipairs(lv and lv.jobs or {}) do
            if j.job_type == df.job_type.PullLever then table.insert(jobs, j) end
        end
        for _, j in ipairs(jobs) do
            if pcall(dfhack.job.removeJob, j) then n = n + 1 end
        end
    end)
    return n
end

-- A pull job waiting at this lever?
local function lever_pull_pending(lever_id)
    local okp, pending = pcall(function()
        local lv = df.building.find(lever_id)
        for _, j in ipairs(lv and lv.jobs or {}) do
            if j.job_type == df.job_type.PullLever then return true end
        end
        return false
    end)
    return okp and pending
end

local function pull(lever_id)
    -- (0.100, review) a pull already waiting at the lever: a second would undo it
    if lever_pull_pending(lever_id) then return false end
    local held, why = bridge_pull_hold(lever_id)             -- (0.115) the one look, and again until the bridge moves
    if held then return false, why end
    local out, rv = dfhack.run_command_silent('lever', 'pull', '--id', tostring(lever_id))
    if rv == CR_OK then bridge_pull_sent(lever_id) end
    if rv == CR_OK then pcall(function() reqscript('ai-feat-donow').lever(lever_id) end) end    -- (0.109) before other work
    return rv == CR_OK
end

-- (0.100, review) a lowering drawbridge crushes whatever stands where it
-- comes down: it isn't lowered while a creature is on its tiles
function bridge_occupied(b)
    local ok, yes = pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            if not dfhack.units.isDead(u) and u.pos.z == b.z and u.pos.x >= b.x1 and u.pos.x <= b.x2
                    and u.pos.y >= b.y1 and u.pos.y <= b.y2 then
                return true
            end
        end
        return false
    end)
    return not ok or yes       -- can't tell: treat it as occupied
end

-- (item2, E 26 Nov: a were-cell bridge killed 3 passers-by despite an exact-tile
-- check) u.pos changes only on arrival: a unit stepping onto the bridge, or
-- whose next steps cross it, reads as off it. bridge_watch(b): one pass over
-- units.active (bounding boxes first, each unit read on its own) giving
--   on      one of the fort's own (a citizen, a tame animal, a peaceful guest of
--           the fort's civ; not a danger) on the bridge's tiles (0.105.120's rule)
--   near    one of them beside the footprint (its z, or the ramp levels z-1/z+1
--           beside it, not under it), or cross (on counts as near)
--   lies    one of them beside it who lies there and goes nowhere: holds a lowering alone
--   cross   one of them whose path's next BRIDGE_PATH_STEPS steps or destination are on it, and who gets on (no_headway)
--   person  one of them on it who is no animal (0.115)
--   walk    (0.119) steps to the bridge of the nearest of ours on his way over it; foe, foes: the nearest such enemy's tiles
--           from it, and how many; fierce: one of them great, a flier, or not read
--   enemy   a live, loose danger or invader (not the fort's) within IMMINENT of
--           the bridge (|dz| <= 3): true / false, nil when the units can't be read
--   unknown a unit standing within NEAR_BOX (one level), not hostile, whose isCitizen can't be read
--           and whose civ isn't the fort's (fix3: never a danger or invader)
-- (0.115) DF moves a bridge 100 ticks after the pull (the wiki's Bridge and Lever pages): 3 steps was the
-- next 30 ticks. Game 6: the scene shut a gate again some 100 ticks before a child on the way in stood on its
-- bridge. 20 steps: 100 ticks at 5 ticks a tile, twice as quick as a dwarf walks.
BRIDGE_PATH_STEPS = 20
-- (0.109) of a caravan: a merchant, its guard, pack animal or wagon
function trader_unit(u)
    local ok, yes = pcall(function() return u.flags1.merchant end)
    return ok and yes == true
end
-- (0.115) A path over the bridge holds it only while its walker gets on: `steps` left to it. One who has stood on the same
-- tile for CROSS_STILL ticks (20 steps take a healthy dwarf 200), or come no nearer for CROSS_LONG, holds it no more until
-- he does: a goal on the bridge that nobody walks to kept a gate open for ever. Who stands ON it is another matter (w.on).
CROSS_STILL, CROSS_LONG = 300, 1200
CROSS_GAP = 300          -- not seen on his way for longer, and elsewhere now: a new walk
CROSSING = CROSSING or {}
function no_headway(b, u, steps)
    local ok, yes = pcall(function()
        local t, p = now_tick_abs(), u.pos
        if not t or not u.id then return false end
        local k = b.id .. ':' .. u.id
        local r = CROSSING[k]
        local same = r and r.x == p.x and r.y == p.y and r.z == p.z
        if not r or t < r.seen or (t - r.seen > CROSS_GAP and not same) then
            for i, o in pairs(CROSSING) do if t < o.seen or t - o.seen > 2 * CROSS_LONG then CROSSING[i] = nil end end
            r = {since = t, still = t, best = steps}
            CROSSING[k] = r
        elseif not same then
            r.still = t
            if steps < r.best then r.best, r.since = steps, t end
        end
        r.x, r.y, r.z, r.seen = p.x, p.y, p.z, t
        return t - r.still >= CROSS_STILL or t - r.since >= CROSS_LONG
    end)
    return ok and yes == true
end
local NEAR_BOX = 4     -- tiles: one standing nearer whose fields can't be read counts as can't tell
function bridge_watch(b, but)          -- but: {[unit id]}, not looked at
    local w = {on = false, near = false, enemy = false, unknown = false, blind = false, merchant = false, trader_on = false, coming = false, cross = false, person = false}
    -- (fix2) the fort's civ unread: own by isCitizen alone; the units list
    -- unread: blind (nothing seen: bridge_hold doesn't hold, as before item2)
    local okc, civ = pcall(function() return df.global.plotinfo.civ_id end)
    if not okc then civ = nil end
    local oku, units = pcall(function() return df.global.world.units.active end)
    if not oku or not units then
        w.enemy, w.blind = nil, true
        return w
    end
    local x1, x2, y1, y2, z = b.x1, b.x2, b.y1, b.y2, b.z
    local reach = IMMINENT or 12
    local wide = math.max(reach, WIDE or reach)
    -- (fix3) each of a unit's reads on its own: a danger or invader is never
    -- own and never can't-tell (an enemy whose isDead or isCitizen can't be
    -- read still counts as the enemy); can't-tell is only a unit read standing
    -- at the bridge, not hostile, whose isCitizen can't be read and whose civ
    -- isn't the fort's
    local okl = pcall(function()
        for _, u in ipairs(units) do
            local okp, d, dz = pcall(function()
                local p = u.pos
                return math.max(x1 - p.x, p.x - x2, y1 - p.y, p.y - y2, 0), math.abs(p.z - z)
            end)
            if but and but[u.id] then okp = false end
            -- (fix2) a unit whose position can't be read is no evidence: not counted
            if okp and not w.coming and (dz > 3 or d > reach) and dz <= 10 and d <= wide then
                -- (0.109) an enemy on its way: no caravan holds the gate for it
                local okx, foe = pcall(function()
                    return not dfhack.units.isDead(u) and (dfhack.units.isDanger(u) or dfhack.units.isInvader(u))
                        and not u.flags1.caged and not u.flags1.chained
                end)
                if okx and foe then w.coming = true end
            end
            local close_by = okp and dz <= 3 and d <= reach
            -- (0.116) farther off he counts only by his way over it: that first, who he is after
            local steps = not close_by and okp and dz <= BRIDGE_PATH_STEPS and d <= BRIDGE_PATH_STEPS and bridge_steps(u, b)
            if close_by or steps then
                local okdead, dead = pcall(function() return dfhack.units.isDead(u) end)
                if not (okdead and dead) then
                    local okd, danger = pcall(function() return dfhack.units.isDanger(u) end)
                    local oki, invader = pcall(function() return dfhack.units.isInvader(u) end)
                    local hostile = (okd and danger == true) or (oki and invader == true)
                    local okc, citizen = pcall(function() return dfhack.units.isCitizen(u, true) end)
                    local okv, same_civ = pcall(function() return civ ~= nil and u.civ_id == civ end)
                    local own = (okc and citizen == true) or (okv and same_civ == true)
                    local function crosses()
                        steps = steps or bridge_steps(u, b)
                        return steps and not no_headway(b, u, steps)
                    end
                    if hostile then
                        -- one of the fort's own turned dangerous (a were) is neither own nor the enemy, as before
                        if not own and close_by then
                            local okf, loose = pcall(function() return not u.flags1.caged and not u.flags1.chained end)
                            if not okf or loose then
                                w.enemy, w.foes, w.foe = true, (w.foes or 0) + 1, math.min(w.foe or d, d)
                                local okt, tame = pcall(function()
                                    return not dfhack.units.isGreatDanger(u) and u.enemy.caste_flags.FLIER == false
                                end)
                                if not okt or not tame then w.fierce = true end
                            end
                        end
                    elseif own then
                        if dz == 0 and d == 0 then
                            w.on = true
                            if not w.person then
                                local oka, beast = pcall(function() return dfhack.units.isAnimal(u) end)
                                w.person = not (oka and beast == true)
                            end
                        end
                        -- on it or beside it (the ramp levels: beside only)
                        local lies = d == 1 and dz <= 1 and lies_beside(u)          -- (0.116)
                        if lies then w.lies = true elseif dz <= 1 and d <= 1 and (dz == 0 or d == 1) then w.near = true end
                        if dz == 0 and d == 0 then CROSSING[b.id .. ':' .. tostring(u.id)] = nil     -- (there: the next way over is a new one)
                        elseif not lies and crosses() then
                            w.cross, w.near = true, true        -- (each one's own clock runs)
                            w.walk = math.min(w.walk or steps, steps)
                        end
                    elseif trader_unit(u) then
                        -- (0.109) a merchant, a pack animal or a wagon on it or beside it; (0.115) or on its way over it
                        if dz == 0 and d == 0 then w.trader_on = true; CROSSING[b.id .. ':' .. tostring(u.id)] = nil end
                        if dz <= 1 and d <= 1 and (dz == 0 or d == 1) or crosses() then w.merchant = true end
                    elseif not okc and dz <= 1 and d <= NEAR_BOX then
                        w.unknown = true               -- at the bridge, not hostile, who it is unread
                    end
                end
            end
            if w.person and w.enemy then break end
        end
    end)
    if not okl then w.enemy, w.blind = nil, true end
    return w
end

-- (0.105.120, B 25 Nov 19:42: a stoneworker killed by the surface gate's bridge as
-- it closed for a weresheep) one of the fort's own on the bridge's tiles. A raise
-- flings them, a lowering crushes them: the bridge waits for them either way.
-- true / false, nil when it can't be told.
function own_on_bridge(b)
    local w = bridge_watch(b)
    if w.on then return true end
    if w.unknown then return nil end
    return false
end

-- (item2) Does the AI's pull of this gate bridge wait (close: a raise, else a
-- lowering)? true and why, or false.
--   on the bridge's tiles: always waits (0.105.120); (0.115) an animal alone on it doesn't
--     keep a gate open with an enemy within IMMINENT
--   the units list unreadable (blind): not held, raise or lowering (fix2: as
--     before item2; only positive evidence holds a gate)
--   close with an enemy within IMMINENT: the near and can't-tell rules don't
--     hold it (a siege gate must still close)
--   else one of the fort's own near, or a unit read standing at the bridge
--     whose other fields can't be read: waits
--   (0.109) one of a caravan's on it: waits, but not a close with an enemy within WIDE
--   a lowering also waits while anyone at all is on its tiles (bridge_occupied)
--   (0.119) close with an enemy within IMMINENT, and one of ours ahead of it: waits, AHEAD_FOR ticks at most (ours_ahead)
--
-- (0.119) 28 Dec, armies, 23 and 24 Sandstone 258: two soldiers stepped on the wagon road's bridge between the signal and
-- its move 105 ticks later. With an enemy within 12 tiles only who stood ON it was waited for. Now also one so near that he
-- would be on it as it moves, and nearer than every enemy by AHEAD_MARGIN. Never for long, nor with a pack at the gate, a
-- great beast or a flier, nor with an enemy within AHEAD_NEVER tiles.
AHEAD_STEPS, AHEAD_MARGIN, AHEAD_NEVER, AHEAD_PACK, AHEAD_FOR, AHEAD_REST = 10, 4, 5, 3, 100, 1200
AHEAD = AHEAD or {}         -- [bridge id] = the tick such a wait began
function ours_ahead(b, w)
    if not (w.enemy and w.walk and w.foe) or w.fierce or w.foes > AHEAD_PACK or w.walk > AHEAD_STEPS
            or w.foe <= AHEAD_NEVER or w.walk + AHEAD_MARGIN > w.foe then return false end
    local t = now_tick_abs()
    if not t then return false end
    local since = AHEAD[b.id]
    if not since or t < since or t - since >= AHEAD_REST then AHEAD[b.id] = t; return true end
    return t - since < AHEAD_FOR
end

function bridge_hold(b, close, but)
    local w = bridge_watch(b, but)
    if w.on and (w.person or not (close and w.enemy)) then return true, 'own on it' end
    if close and ours_ahead(b, w) then return true, 'own ahead of the enemy' end
    if not w.blind and not (close and w.enemy) then
        if w.near or w.lies and not close then return true, 'own near' end
        -- (0.109) a caravan rolling over the inside depot's gate: it waits a look,
        -- never with an enemy in sight within WIDE (the fort first; those outside go home)
        if w.merchant and not (close and w.coming) then return true, 'merchants on it' end
        if w.unknown then return true, "can't tell" end
    end
    if not close and bridge_occupied(b) then return true, 'occupied' end
    return false
end

-- (0.115) The one look every pull of a lever goes through, whoever asks (pull and pull_instant here, ai-builder's
-- pull, ai-stuck's, the brain's pull_gate): true and why while a bridge this lever works must not move. As
-- bridge_hold, but for those only standing beside it: a refuge's or a cell's own people stand there for good, and
-- each caller asks bridge_hold where that counts. Nor while it moves: DF takes no signal then (the wiki, Lever),
-- and the lever would be out of step with its bridge. The two dangers weighed: with an enemy within IMMINENT
-- (12 tiles, about the 100 ticks a bridge takes) a raise waits only for a person ON it now, and for one ahead of the
-- enemy (0.119, ours_ahead); with none so near it waits for whoever comes too, and is asked again at the next look. urgent (a flood being
-- shut off, ai-builder's pull): up or down it waits for nobody who comes either, only for somebody ON it.
function lever_bridges(lever_id)
    local out = {}
    pcall(function()
        for _, m in ipairs(df.building.find(lever_id).linked_mechanisms) do
            pcall(function()
                local b = dfhack.items.getGeneralRef(m, df.general_ref_type.BUILDING_HOLDER):getBuilding()
                if b:getType() == df.building_type.Bridge then table.insert(out, b) end
            end)
        end
    end)
    return out
end

-- One lever may work several bridges, one signal for all: with an enemy at ANY of them that is down, whoever is on the way
-- over another one, or beside it, keeps none open; a person ON one of them still does.
function bridge_pull_hold(lever_id, urgent)
    local bridges, looks, enemy, coming = lever_bridges(lever_id), {}, false, false
    for i, b in ipairs(bridges) do
        local w = bridge_watch(b)
        looks[i] = w
        local ok, up = pcall(function() return b.gate_flags.raised end)
        if ok and not up then enemy, coming = enemy or w.enemy == true, coming or w.coming end
    end
    for i, b in ipairs(bridges) do
        local ok, up, moving = pcall(function() local f = b.gate_flags return f.raised, f.raising or f.lowering end)
        if not ok then return true, 'its bridge can\'t be read' end
        if moving then return true, 'its bridge is moving' end
        local close, w = not up, looks[i]
        local why
        if enemy then why = w.on and w.person and 'own on it' or close and not urgent and ours_ahead(b, w) and 'own ahead of the enemy' or nil
        elseif w.on and (w.person or not (close and urgent)) then why = 'own on it'
        elseif urgent and w.trader_on then why = 'merchants on it'
        elseif not w.blind and not urgent then
            why = w.cross and 'own on the way over it'
                or w.merchant and not (close and coming) and 'merchants on it' or nil
        end
        if not why and not enemy and up and bridge_occupied(b) then why = 'occupied' end
        if why then
            GATES.pulls_refused = (GATES.pulls_refused or 0) + 1
            return true, why
        end
    end
    return false, nil, enemy
end

-- (0.115) A pull was made or asked for: its bridge is looked at until it has moved (ai-span-safe).
function bridge_pull_sent(lever_id)
    pcall(function() if #lever_bridges(lever_id) > 0 then reqscript('ai-span-safe').follow(lever_id) end end)
end

-- (0.105.23, 14.1 step 4a) A lever pulled at once (DFHack's `lever pull
-- --instant`: no dwarf runs to it), as ai-builder's shaft gate does. A pull
-- a dwarf is on the way to make is called off first: arriving late it would
-- toggle the gate back. Tests replace this.
function pull_instant(lever_id)
    local held, why = bridge_pull_hold(lever_id)             -- (0.115) the one look every pull of a bridge goes through
    if held then
        -- (a dwarf already on his way to pull it is no way round the look: the span watch takes his job off, or watches it)
        if lever_pull_pending(lever_id) then bridge_pull_sent(lever_id) end
        return false, why
    end
    pcall(function()
        local lv = df.building.find(lever_id)
        local jobs = {}
        for _, j in ipairs(lv and lv.jobs or {}) do
            if j.job_type == df.job_type.PullLever then table.insert(jobs, j) end
        end
        for _, j in ipairs(jobs) do dfhack.job.removeJob(j) end
    end)
    local ok, out, rv = pcall(dfhack.run_command_silent, 'lever', 'pull', '--id', tostring(lever_id), '--instant')
    -- (0.105.47, J16) an instant pull sets the gate from Lua, not by DF's
    -- own pull (E, 0.105.32: the walk map stayed split after one): redone
    if ok and rv == CR_OK then pcall(repath) end
    if ok and rv == CR_OK then bridge_pull_sent(lever_id) end
    return ok and rv == CR_OK
end

-- (0.105.23) Is this door or hatch shut now (DF's `closed`)? nil if unread.
function door_shut(b)
    local ok, c = pcall(function() return b.door_flags.closed end)
    if ok then return c == true end
    return nil
end

-- (0.105.26 seal fix) What the cavern seal (ai-threats) holds: {ids =
-- {building id = true}, levers = {lever id = true}}. While it stands the
-- watcher opens none of them (F lost 54 and C 12 to forgotten beasts that
-- came up through the caverns): not by its reopen, open_all or a lever's
-- hatch. Empty when it can't be read. Tests replace this.
function seal_holds()
    local ok, r = pcall(function() return reqscript('ai-threats').seal_holds() end)
    if ok and type(r) == 'table' and type(r.ids) == 'table' then
        r.levers = type(r.levers) == 'table' and r.levers or {}
        return r
    end
    return {ids = {}, levers = {}}
end

-- (0.105.45) The pieces of the lure pockets (lua/ai-lure.lua: the cavern door
-- it opens, the pocket's gates): {building id = true}. An entrance with one
-- of these is the lure's: the watcher neither shuts nor opens it. Tests replace this.
function lure_holds()
    local ok, r = pcall(function() return reqscript('ai-lure').held_ids() end)
    r = ok and type(r) == 'table' and r or {}
    pcall(function() for id in pairs(reqscript('ai-siege-way').held_ids()) do r[id] = true end end)      -- (0.114) a siege's one open way
    return r
end

-- Is this gate held by the seal (h: seal_holds())?
function seal_has(h, g)
    if not h or not g then return false end
    return (h.ids[g.id] or (g.drive_lever ~= nil and h.levers[g.drive_lever])
        or (g.lever_id ~= nil and h.levers[g.lever_id])) and true or false
end

-- Does the seal hold any gate of this entrance?
function sealed_entrance(e, h)
    h = h or seal_holds()
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            if seal_has(h, g) then return true end
        end
    end
    return false
end

-- (0.105.47, live 14 Nov 17:23) A door or hatch locked or unlocked by a
-- bare door_flags.forbidden write: DF doesn't redo its walk groups for it
-- (the hatches read open, the messenger's walk group 6712 still apart from
-- the outside's 1), so DF is asked to redo its walk map
-- (world.reindex_pathfinding, ai-gates-stuck reindex_paths) after each one.
-- (0.105.47, J16) one helper for the whole AI: ai-util's repath (once a
-- tick); GATES.repaths counts the gates' own. lock_gate: a gate piece locked
-- or unlocked through ai-util's lock_door (which repaths), counted the same.
function repath()
    local ok, done = pcall(function() return reindex_paths() end)
    if ok and done then GATES.repaths = (GATES.repaths or 0) + 1 end
    return ok and done or false
end

function lock_gate(b, locked)
    local changed, ok = U.lock_door(b, locked, 'gate')
    if changed then GATES.repaths = (GATES.repaths or 0) + 1 end
    return changed, ok
end

-- (0.105.23) A door or hatch on a lever, set by its lever: true if it was
-- pulled. Without a lever of this entrance's own to pull, it's only locked
-- (as before 0.105.23). `pulled` keeps one pull per lever per call.
local function set_lever_door(g, b, close, pulled)
    if not g.drive_lever then
        return (lock_gate(b, close))
    end
    if not close then lock_gate(b, false) end   -- (a lock left from before the link)
    local shut = door_shut(b)
    if shut == nil or shut == close or pulled[g.drive_lever] then return false end
    pulled[g.drive_lever] = true
    local ok = pull_instant(g.drive_lever)
    -- (0.105.32) E: an instant pull opened the hatch, and DF's walk map stayed split at it
    if ok and not close then pcall(note_split_after_open, g, b) end
    return ok
end

-- (item2) one pull per lever per call (`pulled`, as set_lever_door): a lever
-- working two of the entrance's bridges would otherwise be pulled twice and
-- the second pull undo the first
-- (0.106.3) at_once: opened by Lua's own pull (citizens are outside), a dwarf's
-- queued pull taken off first; not again within OPEN_PULL_WAIT ticks (the bridge
-- may read raised a while yet, and a second pull would send it back up)
OPEN_PULL_WAIT = 200
function just_pulled(id, shut)
    local by = GATES[shut and 'shut_pulled' or 'open_pulled']
    local t, now = by and by[id], now_tick_abs()
    return t ~= nil and now ~= nil and now >= t and now - t < OPEN_PULL_WAIT
end

local function set_bridge(g, b, close, pulled, at_once)
    if at_once and just_pulled(g.id, close) then return false end   -- (0.118) the same way only
    local ok, c = pcall(function() return b.gate_flags.raised end)   -- (13c) not `closed`
    -- (0.105.33) nor while it moves (a pull now would send it back)
    local okm, moving = pcall(function() return b.gate_flags.raising or b.gate_flags.lowering end)
    -- lowering (opening) waits while anyone stands where it comes down;
    -- (0.105.120) raising waits while one of the fort's own stands on it (a
    -- hostile on it is raised under); (item2) both wait while one of the
    -- fort's own is beside it or about to step on it, or the units can't be
    -- read, unless it is a close with an enemy within IMMINENT (bridge_hold)
    if not (ok and c ~= close and not (okm and moving) and g.lever_id and #b.jobs == 0) then return false end
    if pulled[g.lever_id] then return false end
    local held, why = bridge_hold(b, close)
    if held then
        GATES.bridge_holds = (GATES.bridge_holds or 0) + 1
        if why == 'own ahead of the enemy' then pcall(function() reqscript('ai-span-safe').ask_again(g.id) end) end
        return false
    end
    pulled[g.lever_id] = true
    -- (0.105.153) a gate opened briefly and shut again: at once
    local done = ((GATES.pull_now or at_once) and pull_instant or pull)(g.lever_id) or false
    GATES.open_pulled, GATES.shut_pulled = GATES.open_pulled or {}, GATES.shut_pulled or {}
    local t = done and at_once and now_tick_abs() or nil
    GATES.open_pulled[g.id], GATES.shut_pulled[g.id] = not close and t or nil, close and t or nil
    -- (0.105.48, K2) a close pull is a dwarf's job: the bridge reads down until
    -- it is done, which is not "found open" (the watcher's own pull on its way)
    if done and close then
        GATES.close_pulled = GATES.close_pulled or {}
        GATES.close_pulled[g.id] = now_tick_abs()
    end
    return done
end

-- (item2) A gate bridge's pull is a dwarf's PullLever job (pull(): the
-- watcher's K2 bookkeeping, close_pulled, the repull and the cancelled
-- opening pulls are all built on it), so the bridge moves when the dwarf gets
-- to the lever, maybe much later than the checks above. Each look, a pull
-- still queued at the lever of one of the AI's gate bridges is looked at
-- again by bridge_hold and taken away while it holds (the dwarf sent off; the
-- watcher's next look pulls again, checked again). A close pull's K2 mark is
-- dropped with it, so the next look repulls it rather than waiting 10 looks.
-- skip: building ids not looked at (the lure's). The count taken away.
function hold_queued_bridge_pulls(skip)
    local n = 0
    skip = skip or {}
    for _, e in ipairs(GATES.entrances or {}) do
        for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
            for _, g in ipairs(list) do
                local b = g.kind == 'bridge' and g.lever_id and not skip[g.id] and df.building.find(g.id)
                if b and ai_piece(e, g) and lever_pull_pending(g.lever_id) then
                    local ok, up, moving = pcall(function()
                        local f = b.gate_flags
                        return f.raised, f.raising or f.lowering
                    end)
                    local held = ok and not moving and bridge_hold(b, not up)
                    if held then                       -- (0.115) an enemy at another bridge of this lever: its one look decides
                        local pull_held, _, enemy = bridge_pull_hold(g.lever_id)
                        if enemy and not pull_held then held = false end
                    end
                    if held then
                        local k = remove_pulls(g.lever_id)
                        if k > 0 then
                            n = n + k
                            if not up and GATES.close_pulled then GATES.close_pulled[g.id] = nil end
                            if GATES.repulled then GATES.repulled[g.id] = nil end
                        end
                    end
                end
            end
        end
    end
    if n > 0 then GATES.bridge_pulls_held = (GATES.bridge_pulls_held or 0) + n end
    return n
end

-- (0.105.36 fix) Is this gate piece shut now, as the AI shuts it (a bridge
-- raised or rising; a hatch or door on its lever shut; any other door
-- locked)? nil if unread.
function piece_shut(g, b)
    if g.kind == 'bridge' then
        local ok, up = pcall(function()
            local f = b.gate_flags
            return (f.raised and not f.lowering) or f.raising
        end)
        if ok then return up and true or false end
        return nil
    end
    if g.lever_driven and g.drive_lever then return door_shut(b) end
    local ok, f = pcall(function() return b.door_flags.forbidden end)
    if ok then return f == true end
    return nil
end

-- (0.105.36 fix) The pieces the AI itself shut (GATES.mine, by building id:
-- a rescan keeps them). A piece found already shut when the AI closes its
-- entrance is the player's: the AI never books, opens or re-pulls it. An
-- entrance booked closed with none of its pieces in the record (a save or a
-- test from before) counts all of them, as before.
function ai_piece(e, g)
    local mine = GATES.mine
    if type(mine) ~= 'table' then return true end
    if mine[g.id] then return true end
    for id in pairs(entrance_gate_ids(e)) do
        if mine[id] then return false end
    end
    return true
end

-- (0.105.36 fix) An entrance's pieces open now (to be shut by the AI), and
-- whether it has any: what close_threatened_gates acts on.
function open_pieces(e)
    local n = 0
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local b = not g.well_shaft and df.building.find(g.id)      -- (r9, A4 26) the well's own
            if b and piece_shut(g, b) == false then n = n + 1 end
        end
    end
    return n
end

-- (0.105.36 fix) An entrance being opened shut again: a PullLever job still
-- queued on a raised bridge's lever (the opening's, a dwarf on the way) is
-- taken away, or it lowers the bridge with the danger at it. The count.
local function cancel_opening_pulls(e)
    local n = 0
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local b = g.kind == 'bridge' and g.lever_id and df.building.find(g.id)
            if b and ai_piece(e, g) then
                local ok, up = pcall(function() return b.gate_flags.raised and not b.gate_flags.lowering end)
                if ok and up and lever_pull_pending(g.lever_id) then
                    n = n + remove_pulls(g.lever_id)
                end
            end
        end
    end
    if n > 0 then GATES.pulls_cancelled = (GATES.pulls_cancelled or 0) + n end
    return n
end

-- (0.105.48, K2) The reverse: an entrance opened or let go while the
-- watcher's close pull (a dwarf on the way) is still queued at a bridge that
-- reads down. Done late it would raise the bridge with no danger and nobody
-- left to lower it (the watcher works booked entrances only): taken away.
function cancel_closing_pulls(e)
    local n = 0
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local b = g.kind == 'bridge' and g.lever_id and df.building.find(g.id)
            if b and ai_piece(e, g) then
                local ok, down = pcall(function()
                    local f = b.gate_flags
                    return not f.raised and not f.raising and not f.lowering
                end)
                if ok and down and lever_pull_pending(g.lever_id) then
                    n = n + remove_pulls(g.lever_id)
                end
                if ok and down and GATES.close_pulled then GATES.close_pulled[g.id] = nil end
            end
        end
    end
    if n > 0 then GATES.close_pulls_cancelled = (GATES.close_pulls_cancelled or 0) + n end
    return n
end

-- One that breaks doors and hatches is about, for this entrance? (0.109.1) One shut in
-- the caverns: for a cavern's own only.
function smasher_at(e)
    return GATES.smasher == true or (e.kind == 'cavern' and GATES.smasher_below == true)
end

-- Close (or open) one entrance's gates. (0.105.23) A gatehouse's outer
-- drawbridge is raised before the hatch shuts, and lowered after it opens.
-- (0.105.36 fix) Closing books as the AI's only the pieces it found open (and
-- those it shut before); one already shut is the player's and stays so:
-- the entrance is booked closed only with a piece of the AI's. Opening
-- touches only the AI's pieces. was_opening: the entrance was being opened
-- (its queued pulls taken away first).
local function set_entrance(e, close, was_opening)
    local done, pulled = 0, {}
    GATES.mine = type(GATES.mine) == 'table' and GATES.mine or {}
    local ours = {}                 -- this entrance's pieces that are the AI's
    if close then
        if was_opening then cancel_opening_pulls(e) end
        local booked = GATES.closed and GATES.closed[e.id]
        for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
            for _, g in ipairs(list) do
                local b = df.building.find(g.id)
                local shut = b and piece_shut(g, b)
                if g.well_shaft then
                    -- (r9, A4 26) a cavern well's shaft hatch: its own watcher's, never the gate's
                elseif shut == false or (booked and ai_piece(e, g)) or GATES.mine[g.id] then
                    ours[g.id] = true
                end
            end
        end
        for id in pairs(ours) do GATES.mine[id] = true end
    else
        pcall(cancel_closing_pulls, e)       -- (0.105.48, K2) a close pull still queued: taken away
        for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
            for _, g in ipairs(list) do if ai_piece(e, g) and not g.well_shaft then ours[g.id] = true end end
        end
    end
    -- (0.105.26 seal fix) opening: what the cavern seal holds stays shut
    -- (and keeps the entrance closed: tried again once the seal is gone)
    local held, kept = not close and seal_holds() or nil, 0
    -- (0.106.3) opened with citizens outside: its bridges at once too. A test fort
    -- (23 Dec): the hatch opened, the bridge left to a dwarf's pull nobody came to
    -- do; two days later it was still up and five citizens were out
    -- (0.107.1) shut against a building destroyer: at once too. The hatch shut by an
    -- instant pull while the bridge in front of it waited for a dwarf (under the alarm,
    -- in the shelter): the hatch is all there is then, and such a beast breaks it
    local at_once = close and (smasher_at(e) or e.deep_road == true)     -- (0.109: the wagon road, 3 wide, waits for no dwarf)
    if not close then
        local okc, n = pcall(citizens_outside)
        at_once = GATES.out_now == true or okc and type(n) == 'number' and n > 0      -- (0.119) out_now: open_all's
    end
    local function outer()
        for _, g in ipairs(e.outer or {}) do
            local b = df.building.find(g.id)
            if not ours[g.id] then
                -- (0.105.36 fix) the player's: left as it is
            elseif b and held and seal_has(held, g) then
                kept = kept + 1
            elseif b and set_bridge(g, b, close, pulled, at_once) then done = done + 1 end
        end
    end
    if close then outer() end
    for _, g in ipairs(e.equipment) do
        local b = df.building.find(g.id)
        if not ours[g.id] then
            -- (0.105.36 fix) the player's: left as it is
        elseif b and held and seal_has(held, g) then
            kept = kept + 1
        elseif b then
            if g.kind == 'bridge' then
                if set_bridge(g, b, close, pulled, at_once) then done = done + 1 end
            elseif g.lever_driven then
                if set_lever_door(g, b, close, pulled) then done = done + 1 end
            else
                if lock_gate(b, close) then
                    done = done + 1
                    if not close then pcall(watch_open, g, b) end      -- (0.105.153)
                end
            end
        end
    end
    if not close then outer() end
    -- (0.100, review) a bridge left up (someone on it, a pull waiting) keeps
    -- the entrance closed, so opening tries it again; (0.105.23) so does a
    -- lever's hatch still shut, and the gatehouse's bridge
    local waiting, moving = kept, 0
    if not close then
        for _, list in ipairs({e.equipment, e.outer or {}}) do
            for _, g in ipairs(list) do
                local b = df.building.find(g.id)
                if not ours[g.id] then
                    -- (0.105.36 fix) the player's: never waited for
                elseif b and held and seal_has(held, g) then
                    -- (counted above)
                elseif b and g.kind == 'bridge' then
                    local ok, raised = pcall(function()
                        local f = b.gate_flags
                        return f.raised or f.lowering or f.raising      -- (0.105.48, K2) rising too
                    end)
                    if ok and raised then waiting, moving = waiting + 1, moving + 1 end
                elseif b and g.lever_driven and g.drive_lever and door_shut(b) then
                    waiting, moving = waiting + 1, moving + 1
                end
            end
        end
    end
    -- (0.105.36 fix) closing: booked only with a piece of the AI's (one it
    -- found open, or shut before); an entrance all of whose gates the player
    -- shut stays theirs, unbooked
    GATES.closed[e.id] = ((close and next(ours) ~= nil) or (not close and waiting > 0)) or nil   -- (a pull on its way still reads raised: retried harmlessly)
    if not close then
        -- the AI's pieces that are open again are no longer its shut ones
        for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
            for _, g in ipairs(list) do
                local b = ours[g.id] and df.building.find(g.id)
                if b and piece_shut(g, b) == false then GATES.mine[g.id] = nil end
            end
        end
        if not GATES.closed[e.id] then
            for id in pairs(ours) do
                local b = df.building.find(id)
                if not b then GATES.mine[id] = nil end
            end
        end
    end
    -- (0.105.33) opening, a gate not down yet (a dwarf's pull on its way, someone
    -- on the bridge): the entrance is being opened, not held shut. The watcher's
    -- look then neither re-pulls it as a lost close nor counts clear looks again;
    -- it tries the opening again (what the cavern seal keeps is the old wait)
    GATES.opening = GATES.opening or {}
    GATES.opening[e.id] = (not close and moving > 0) or nil
    if GATES.closed[e.id] then pcall(let_in_start) end      -- (0.106.3) looked after with no watcher armed too
    return done
end

-- (0.105.23, 14.1 step 4a) A hatch (or door) its lever's link shut: DF
-- shuts a door or hatch when a lever is linked to it, and the founding
-- stair's hatch is every fort's way in, so it would stay shut with the
-- dwarves on either side of it. Opened at once by its lever wherever the
-- watcher doesn't hold the entrance shut. Only the surface's gates, and
-- only by an "AI gate..." lever that works nothing outside this entrance (a
-- cavern well's shaft hatch is its own rule's; the player's own levers are
-- theirs). only_e: that entrance alone. Returns how many were opened.
function open_lever_hatches(only_e)
    local opened = 0
    for _, e in ipairs(only_e and {only_e} or GATES.entrances or {}) do
        if e.kind == 'surface' and not (GATES.closed and GATES.closed[e.id]) then
            local pulled, held = {}, nil
            for _, g in ipairs(e.equipment or {}) do
                if g.lever_driven and g.drive_lever and g.drive_ai and not pulled[g.drive_lever] then
                    local b = df.building.find(g.id)
                    held = (b and door_shut(b)) and (held or seal_holds()) or held   -- (0.105.26 seal fix)
                    if b and door_shut(b) and not seal_has(held, g) then
                        pulled[g.drive_lever] = true
                        if pull_instant(g.drive_lever) then
                            opened = opened + 1
                            pcall(note_split_after_open, g, b)      -- (0.105.32)
                        end
                    end
                end
            end
        end
    end
    if opened > 0 then
        GATES.lever_opened = (GATES.lever_opened or 0) + opened
        pcall(dfhack.gui.showAnnouncement, ('AI Overseer: %d gate(s) on a lever opened (no danger near)'):format(opened),
              COLOR_GREEN, false)
    end
    return opened
end

-- (0.105.23) A link the mechanic has just made: the gate takes the lever at
-- once (no wait for the weekly scan), so the watcher can work it and the
-- hatch the link shut is opened; a full rescan is asked for too (the
-- report's `rescan`). Returns how many gates took a lever.
function attach_links()
    local levers, pos = lever_links()
    local n = 0
    for _, e in ipairs(GATES.entrances or {}) do
        for _, g in ipairs(e.equipment or {}) do
            if g.kind ~= 'bridge' and levers[g.id] then
                local have = {}
                for _, l in ipairs(g.levers or {}) do have[l.id] = true end
                local new = false
                for _, lid in ipairs(levers[g.id]) do
                    if not have[lid] and pos[lid] then
                        g.levers = g.levers or {}
                        local p = pos[lid]
                        table.insert(g.levers, {id = lid, x = p.x, y = p.y, z = p.z, name = p.name,
                                                targets = lever_targets(levers, lid)})
                        new = true
                    end
                end
                if new then
                    g.lever_driven = true
                    g.lever_id = g.lever_id or g.levers[1].id
                    n = n + 1
                end
            end
        end
    end
    if n > 0 then
        drive_levers(GATES.entrances)
        GATES.rescan = true
    end
    return n
end

-- A link job waiting at an "AI gate..." lever?
function link_jobs_pending()
    local ok, yes = pcall(function()
        for _, b in ipairs(df.global.world.buildings.other.TRAP) do
            if b.trap_type == df.trap_type.Lever and ai_lever_name(b.name) then
                for _, j in ipairs(b.jobs) do
                    if j.job_type == df.job_type.LinkBuildingToTrigger then return true end
                end
            end
        end
        return false
    end)
    return ok and yes
end

-- The link watch: while a link job waits at an AI lever, every CHECK_TICKS
-- the new links are taken up and a hatch they shut is opened.
LINK_WATCH = LINK_WATCH or {}
local function link_watch_tick()
    LINK_WATCH.timer = nil
    if ai_halted() then          -- (0.105.48, K3) halted: no link taken up, no lever pulled; looked at again later
        LINK_WATCH.timer = dfhack.timeout(CHECK_TICKS, 'ticks', link_watch_tick)
        return
    end
    (dfhack.ai_watched or pcall)(function() attach_links() end, 'gate_links')
    if not GATES.armed then pcall(open_lever_hatches) end
    if link_jobs_pending() then
        LINK_WATCH.timer = dfhack.timeout(CHECK_TICKS, 'ticks', link_watch_tick)
    end
end

function link_watch_start()
    local ok, active = pcall(function() return LINK_WATCH.timer and dfhack.timeout_active(LINK_WATCH.timer) end)
    if ok and active then return false end
    LINK_WATCH.timer = dfhack.timeout(CHECK_TICKS, 'ticks', link_watch_tick)
    return true
end

-- (0.105.3) A (2 Nov, 09:36): "The Human Swordsman was spotted sneaking
-- around!", the hatch shut with 9 citizens outside, then he hid again and
-- nothing visible was left, yet the hatch stayed shut (1 FPS). Only VISIBLE
-- dangers count now (a hidden one isn't seen by anyone; the brain's report
-- leaves them out too): {pos, invader}. Tests replace this.
-- (0.105.48, K1) Small wildlife is no reason to shut a gate: an agitated
-- animal (no invader, no great danger, no night creature or undead) under
-- WILD_GATE_SIZE (the brain's wildlife_alarm_size) is left to the hunting
-- squads (War-hold: a falcon kept the gates armed for 30 days).
WILD_GATE_SIZE = 200000
function small_wildlife(u)
    local ok, yes = pcall(function()
        if not dfhack.units.isAnimal(u) or dfhack.units.isInvader(u) or dfhack.units.isGreatDanger(u)
                or dfhack.units.isNightCreature(u) or dfhack.units.isUndead(u) then
            return false
        end
        local size = u.body.size_info.size_cur
        return type(size) == 'number' and size < WILD_GATE_SIZE
    end)
    return ok and yes == true
end

-- (0.105.51) A pack is no small wildlife: C (R3, winter 251) lost 10 of 14
-- dwarves to 9 giant dingoes, large predators DF never calls a danger, and
-- no gate shut. The wild animals (agitated, or hostile: ai-builder
-- hostile_wild) of WILD_PACK_SIZE or more, free, seen, not the fort's and not
-- in a cavern (the cavern alarm is its own): WILD_PACK_MIN or more on the map
-- are all dangers here (the brain's wild_pack sounds the alarm for them).
-- {[id] = true}. `list`: the units (all active ones by default).
WILD_PACK_MIN = 3
WILD_PACK_SIZE = 2500           -- a wolf is ~4,000, a dwarf ~6,000 (size_cur: a tenth of the raws' size)
function wild_pack_ids(list)
    list = list or df.global.world.units.active
    local hw
    pcall(function() hw = reqscript('ai-builder').hostile_wild end)
    local members = {}
    for _, u in ipairs(list) do
        local ok, yes = pcall(function()
            local U = dfhack.units
            if not U.isAnimal(u) or u.flags1.caged or u.flags1.chained then return false end
            if not U.isAlive(u) or U.isHidden(u) or U.isCitizen(u) or U.isFortControlled(u) then return false end
            if U.isInvader(u) or U.isGreatDanger(u) or U.isNightCreature(u) or U.isUndead(u) then return false end
            local okt, tame = pcall(U.isTame, u)
            if okt and tame then return false end
            local size = u.body.size_info.size_cur
            if type(size) ~= 'number' or size < WILD_PACK_SIZE then return false end
            if not U.isDanger(u) and not (type(hw) == 'function' and hw(u) == true) then return false end
            local des = dfhack.maps.getTileFlags(u.pos.x, u.pos.y, u.pos.z)
            if not des or des.hidden or des.feature_local or des.feature_global then return false end
            return true
        end)
        if ok and yes then table.insert(members, u.id) end
    end
    local out = {}
    if #members >= WILD_PACK_MIN then
        for _, id in ipairs(members) do out[id] = true end
    end
    pcall(function() reqscript('ai-wild-folk').add(out) end)     -- (0.118)
    return out
end

-- (0.109.1) A danger shut in the caverns is none to the surface: F's forgotten beast,
-- in cavern 1 since y255 with no way up, barred each gate and each tree's felling as "a
-- great danger is on the map". Sealed: no invader (they dig), known not to fly, on a
-- revealed cavern tile, its walk group read and shared by no citizen outside the
-- caverns and by no surface entrance's outside. Whatever
-- isn't read: a danger, as before. Judged anew at each look: a door it breaks down
-- joins its walk group to theirs. Off: gates_sealed_on.
-- refs: what surface_groups() gave, once a look.
function surface_groups(gids)
    local T = reqscript('ai-threats')
    local out, n = {}, 0
    local function add(x, y, z)
        local g = dfhack.maps.getWalkableGroup(xyz2pos(x, y, z))
        if type(g) ~= 'number' then error('a walk group unread') end
        if g ~= 0 and not out[g] then out[g] = true; n = n + 1 end
    end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if not T.on_cavern_tile(u.pos.x, u.pos.y, u.pos.z, gids) then add(u.pos.x, u.pos.y, u.pos.z) end
    end
    for _, e in ipairs(GATES.entrances or {}) do
        if e.kind ~= 'cavern' then for k in pairs(e.outs or {}) do add(unkey(k)) end end
    end
    if n == 0 then return nil end
    return out
end

function sealed_below(u, refs)
    local ok, yes = pcall(function()
        local F = gates_feat()
        if not F or F.SWITCH.sealed == false then return false end
        if dfhack.units.isInvader(u) or df.unit.find(u.id).enemy.caste_flags.FLIER ~= false then return false end
        local des = dfhack.maps.getTileFlags(u.pos.x, u.pos.y, u.pos.z)
        if not des or des.hidden or des.outside or not (des.feature_global or des.feature_local) then return false end
        local T = reqscript('ai-threats')
        if refs.gids == nil then refs.gids = T.cavern_gids() or false end
        if not refs.gids or T.on_cavern_tile(u.pos.x, u.pos.y, u.pos.z, refs.gids) ~= true then return false end
        local g = dfhack.maps.getWalkableGroup(xyz2pos(u.pos.x, u.pos.y, u.pos.z))
        if type(g) ~= 'number' or g == 0 then return false end
        if refs.groups == nil then
            local okg, set = pcall(surface_groups, refs.gids)
            refs.groups = okg and set or false
        end
        return refs.groups ~= false and not refs.groups[g]
    end)
    return ok and yes == true
end

-- (0.105.153) also how many creatures could not be read (never taken as "no
-- danger" by ai-feat-gates; the watcher goes on with the ones it can read)
-- (0.107.1) great: a semi-megabeast too (a Cyclops, a giant: DFHack's isGreatDanger
-- leaves them out, so a gate was opened for the shut out with one 13 tiles off).
-- smash: it breaks doors and hatches (its caste's raws), false when not read.
-- (0.109.1) sealed: shut in the caverns (sealed_below); great and smash are then false,
-- great_below and smash_below say it is one: for a cavern's own entrance it counts as before.
-- (0.114) one walk for all who ask in the same look or report (ai-util look_memo), each with rows of his own
function visible_dangers()
    local function walk()
        local out, unread, refs = {}, 0, {}
        local okp, pack = pcall(wild_pack_ids)
        if not okp or type(pack) ~= 'table' then pack, unread = {}, 1 end
        for _, u in ipairs(df.global.world.units.active) do
            local ok, yes = pcall(function()
                if pack[u.id] then return true end
                return dfhack.units.isAlive(u) and not u.flags1.caged and not u.flags1.chained
                    and not dfhack.units.isCitizen(u) and not dfhack.units.isHidden(u)
                    and (dfhack.units.isDanger(u) or dfhack.units.isInvader(u))
                    and not small_wildlife(u)
            end)
            if not ok then unread = unread + 1 end
            if ok and yes then
                local oki, inv = pcall(dfhack.units.isInvader, u)
                local okg, great = pcall(dfhack.units.isGreatDanger, u)      -- (0.105.4 review)
                -- (R32 d) id: the watcher's look reads each one's step since the last
                local oks, semi = pcall(dfhack.units.isSemiMegabeast, u)
                local okb, level = pcall(function() return df.creature_raw.find(u.race).caste[u.caste].misc.buildingdestroyer end)
                local row = {id = u.id, pos = u.pos, invader = oki and inv or false,
                             great = (okg and great or false) or (oks and semi == true),
                             smash = okb and type(level) == 'number' and level > 0}
                if oki and okg and not row.invader and sealed_below(u, refs) then
                    row.sealed, row.great_below, row.smash_below = true, row.great or nil, row.smash or nil
                    row.great, row.smash = false, false
                end
                table.insert(out, row)
                if not okg then unread = unread + 1 end
            end
        end
        return out, unread
    end
    if type(U) ~= 'table' or not U.look_memo then return walk() end
    local r = U.look_memo('visible_dangers', function() return {walk()} end)
    local rows = {}
    for i, d in ipairs(r[1]) do
        rows[i] = {}
        for k, v in pairs(d) do rows[i][k] = v end
    end
    return rows, r[2]
end

-- (0.105.3) A gate the watcher shut opens again (the watcher stays armed and
-- shuts it again if danger comes) once, for REOPEN_CHECKS looks in a row
-- (half a day), no visible invader is on the map and no other visible
-- danger is within REOPEN_CLEAR tiles of it. A siege in sight keeps it shut.
-- (0.105.4 review) Not while a great danger (titan, forgotten beast) is in
-- sight, however far; not after more than REOPEN_PEAK_MAX dangers were seen
-- at once since the watcher was armed (a bigger ambush that hid again keeps
-- the brain's normal quiet wait; unknown after a reload: kept shut too); and
-- the clear distance is WIDE, the same the watcher shuts at, so no band
-- between them flips the gate every half day.
REOPEN_CHECKS = 6
REOPEN_PEAK_MAX = 2
function may_reopen(nearest, invaders, great, peak)
    return invaders == 0 and (great or 0) == 0 and type(peak) == 'number' and peak <= REOPEN_PEAK_MAX
        and nearest > WIDE
end

function distance_to(e, pos)
    local best = math.huge
    local function near(x, y, z)
        if math.abs(z - pos.z) <= 3 then
            local d = math.max(math.abs(x - pos.x), math.abs(y - pos.y))
            if d < best then best = d end
        end
    end
    for k in pairs(e.outs) do near(unkey(k)) end
    -- (0.105.0 review) a cut entrance: its hatches too (a beast deep in a big
    -- porch is far from the opening but close to the way down)
    for _, k in ipairs(e.hatch_keys or {}) do near(unkey(k)) end
    -- (0.118) and its gates: an outer bridge up to 5 tiles before the hatch, one moved in at a long tunnel's end
    for _, l in ipairs({e.outer or {}, e.equipment or {}}) do for _, b in ipairs(l) do
        if b.x1 and b.z then near(math.max(b.x1, math.min(pos.x, b.x2 or b.x1)), math.max(b.y1, math.min(pos.y, b.y2 or b.y1)), b.z) end
    end end
    return best
end

-- Close an entrance now? Danger right at it, or danger coming and nobody
-- left outside.
function should_close(nearest, outside)
    return nearest <= IMMINENT or (nearest <= WIDE and outside == 0)
end

-- (r9) this file's locals ai-gates-watch-look uses, as module names (it takes
-- them back as locals of its own)
_ENV.lever_pull_pending, _ENV.pull, _ENV.set_entrance = lever_pull_pending, pull, set_entrance
