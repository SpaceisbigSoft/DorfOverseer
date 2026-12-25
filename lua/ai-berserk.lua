-- ai-berserk: one of the fort's own gone berserk is killed (the owner, 23 Dec 21:39:
-- "it sounds like he should just be killed"; until then no insane dwarf ever was).
-- Berserk only. The melancholy, the stark raving, the catatonic, a dwarf in a tantrum and
-- a sane one in a fight are as untouchable as before; a werebeast in beast form and a
-- visitor have their own rules (ai-military-duty kill_target_ok).
--
-- Why (the bench, 23 Dec 20:28): alarm 135 ticks after, first death 333 ticks after, five
-- dead and a dog in 740; the brain looks once in 300 ticks at best. So it runs in the
-- game, on ai-feat-safety's look (every 25 ticks). Each look:
--   1. the mood read on the unit itself; at the first reading the alarm sounds and the
--      shelter's tiles round him are taken out of the burrow (put back as he moves on);
--   2. read on two looks (CONFIRM, the second 3 ticks after), so never on one bad read: the soldiers
--      go TOGETHER (0.109.1): those with a weapon on them who stand at one spot or would reach him
--      within SPAN tiles of each other, and only when they are strong enough (`enough`, by
--      ai-military's own power of a soldier). The others stay where they are. In a crowd the
--      crossbows stay out of it while a melee squad can go. (The bench, 24 Dec 01:40: sent as
--      "2 armed" who dropped their tools for the squad's gear, two dwarves met his pick one at a
--      time, 600 ticks apart, and died);
--   3. until then they gather at a spot SPOT_MIN tiles from him, and the doors of the room he stands
--      in are locked, if doors are all that lead out of it and nobody else is in there; opened when
--      they go. Their strength lost before they reach him: back to the spot;
--   4. no soldier holds a weapon, or the armed are too few for him: the best-armed fighters are
--      drafted (they keep the weapon they have), free
--      weapons handed to the empty places, and the empty-handed freed from their haul or sleep
--      to fetch them. Empty hands go along with one armed or three together while his are
--      empty too, five together where he is armed and nobody is;
--   5. dead, calm or gone: doors open, tiles back, the drafted home. The alarm is the
--      brain's to lower (`alarm` in the report: the AI's own).
-- ai-fights leaves his fights alone (left_alone), so those defending themselves can.
-- Before: a strange mood in its last day is guarded by ai-mood-guard, run by the same look.
-- Halted, or the switch off (berserk_kill{on = false}): no order; doors opened, tiles back.
--@ module = true

local U = reqscript('ai-util')

CONFIRM = 2                      -- looks that read him berserk before any order
LOOK_GAP = 100                   -- ticks between two such looks, at most
AT_TILES = 2                     -- a dwarf this near: he is at somebody
CROWD_TILES, CROWD = 4, 2        -- this many dwarves this near him: a crowd
CUT_TILES, CUT_MOVE = 10, 3      -- the shelter left out round him; drawn anew once he moved this far
CUT_LEAVE = 40                   -- never fewer shelter tiles left than this
CUT_EVERY = 300                  -- (a shelter drawn afresh holds them again)
ROOM_MAX = 150                   -- tiles of a room that can be shut
ALARM_RETRY, ALARM_TRIES = 100, 20
DRAFT_RETRY, DRAFT_N, DRAFT_MAX, DRAFT_MAX_OLD = 300, 2, 6, 4      -- (OLD: safety_berserk_together_on off)
WIN, CLEAR, HOLD = 1, 2, 0.75    -- their power against his: three or more go at WIN, two at CLEAR (the brain's fight_even_ratio, fight_ratio); under HOLD they come back
SPAN, SPAN_HELP = 5, 12          -- tiles between the first and the last to reach him (he is at somebody)
SPOT_MIN, SPOT_LEAVE = 12, 7     -- the spot to gather: this far from him; left when he comes this near
RING, RING_TILES = 18, 800       -- the spot looked for: steps from him, tiles
READY, CONTACT = 4, 6            -- at the spot; at him (not called back any more)
REARM = 200                      -- his weapon gone from his hands just now: he is waited for this long, not sent bare
BACK_TICKS = 100                 -- called back: not sent again before
LATE, LATE_N = 600, 3            -- half a day and still not enough for him: this many go together all the same, picks or bare hands...
LATE_MORE = 300                  -- ...this long after wherever each stands; too few even so and he shut in: the drafted go home
TRACE_EVERY, TRACE_MAX = 100, 25 -- where each soldier is, in the log
POSTS_KEY = 'ai-overseer/berserk-posts'      -- {rows = {{squad, x, y, z}}}: the squads gathering, by our order
ARM_TRIES = 3
BARE_LEAST, BARE_ARMED = 3, 5    -- soldiers with empty hands sent only so many together: his hands empty; he armed
MOOD_NEAR = 150                  -- a failing mood's clock (ticks) this low: looked at closely (safety CLOSE_TICKS)
DOORS_KEY = 'ai-overseer/berserk-doors'
DRAFT_KEY = 'ai-overseer/berserk-drafted'    -- {rows = {{id, squad, item, from}}}: a save loaded again still sends them home
local FIGHT = {'AXE', 'SWORD', 'SPEAR', 'MACE', 'HAMMER', 'PIKE', 'WRESTLING', 'MINING', 'MELEE_COMBAT'}
local KEY = 'ai_berserk_state'   -- outlives a reload of this file

local function fresh() return {seen = {}, rows = {}, cut = {}, cut_at = {}, drafted = {}, log = {}, sent = 0} end

function state()
    local S = rawget(_G, KEY)
    if type(S) ~= 'table' then S = fresh(); rawset(_G, KEY, S) end
    return S
end

function on() return state().off ~= true end
function together_on() return state().alone_ok ~= true end      -- (safety_berserk_together_on)

local function M() return reqscript('ai-military') end
-- (0.109.2) ai-berserk-near, the people round him; nil when it is not there or fails: as before it
local function near(what, ...)
    local ok, v = pcall(function(...) return reqscript('ai-berserk-near')[what](...) end, ...)
    if ok then return v end
    state().near_error = tostring(v):sub(1, 160)
end
local function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end

local function is(f, ...)
    local ok, v = pcall(f, ...)
    return ok and v == true
end

local function name_of(u) return U.name_of(u, dfhack.df2utf) end   -- (r6) ai-util's

local function say(what, text)
    local S = state()
    table.insert(S.log, {tick = now(), what = what, text = text})
    while #S.log > 60 do table.remove(S.log, 1) end
end

local function far(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end
local function group(p) return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end

-- (0.109.1) DF ends a berserk dwarf's membership at once: his link to the fort turns from
-- MEMBER into FORMER_MEMBER, so DFHack's isOwnGroup and isCitizen both say no (24 Dec: A, C and F
-- in one night, no order given); his civ stays. (The dead raving kept MEMBER.) Of our civ with that
-- link to the fort's own group, and no guest: a visitor or merchant of our civ never had it.
function was_own(u)
    local ok, yes = pcall(function()
        local un, p = dfhack.units, df.global.plotinfo
        if u.civ_id ~= p.civ_id or un.isMerchant(u) or un.isDiplomat(u) then return false end
        if un.isVisiting and un.isVisiting(u) or un.isForest and un.isForest(u) then return false end
        local hf = df.historical_figure.find(u.hist_figure_id)
        for _, l in ipairs(hf and hf.entity_links or {}) do
            if l.entity_id == p.group_id and l:getType() == df.histfig_entity_link_type.FORMER_MEMBER then return true end
        end
        return false
    end)
    return ok and yes == true
end

-- One of the fort's own, living, in their own form, berserk by DF's own flag. Anything
-- unread: false (then it is insane like the others, and spared).
function berserk_own(u)
    local ok, yes = pcall(function()
        if u.mood ~= df.mood_type.Berserk or dfhack.units.isDead(u) then return false end
        if u.enemy.normal_race ~= -1 and u.enemy.normal_race ~= u.race then return false end
        if dfhack.units.isMerchant(u) or dfhack.units.isDiplomat(u) then return false end
        return dfhack.units.isCitizen(u, true) or dfhack.units.isOwnGroup(u) or was_own(u)
    end)
    return ok and yes == true
end

-- May a kill order name him? Read now, and on CONFIRM looks before.
function killable(u)
    if not on() or not berserk_own(u) then return false end
    local r = state().seen[u.id]
    return r ~= nil and r.n >= CONFIRM
end

-- somebody read as berserk once and not yet twice?
function unsure()
    for _, r in pairs(state().seen) do if r.n < CONFIRM then return true end end
    return on() and state().near == true
end

-- A strange mood whose clock is nearly out: at 0 DF drives him mad (D and F, 5 Dec: berserk
-- after a failed mood). Watched closely, so the first reading is 3 ticks after, not up to 25.
function failing(u)
    local ok, yes = pcall(function()
        local m, left = u.mood, u.job.mood_timeout
        return m >= df.mood_type.Fey and m <= df.mood_type.Fell and left > 0 and left <= MOOD_NEAR
    end)
    return ok and yes == true
end

-- (ai-fights) his fights are not the watcher's: from the first reading on
function left_alone(u) return on() and berserk_own(u) end

-- the living others of the fort's own, soldiers or not
local function others(u)
    local out = {}
    for _, c in ipairs(dfhack.units.getCitizens(true, true)) do
        if c.id ~= u.id and not dfhack.units.isDead(c) and not berserk_own(c) then table.insert(out, c) end
    end
    return out
end

local function civilians_near(u, list, tiles)
    local n = 0
    for _, c in ipairs(list) do
        if c.pos.z == u.pos.z and far(c.pos, u.pos) <= tiles and c.military.squad_id == -1 then n = n + 1 end
    end
    return n
end

-- --- the alarm, and the shelter's tiles round him ---------------------------------------
local function sound(S, u, t)
    if S.alarm_done or t < (S.alarm_next or 0) or (S.alarm_tries or 0) >= ALARM_TRIES then return end
    local on_now = false
    pcall(function() on_now = df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    if on_now then S.alarm_done = true return end
    S.alarm_tries, S.alarm_next = (S.alarm_tries or 0) + 1, t + ALARM_RETRY
    local ok, r = pcall(function() return reqscript('ai-bridge').act_civ_alert({on = true}) end)
    if ok and type(r) == 'table' and r.ok and r.on ~= false then
        S.alarm_done = true
        if not r.already_on then S.alarm = {tick = t, id = u.id, name = name_of(u), kind = 'berserk'} end
        say('alarm', name_of(u) .. ' has gone berserk')
    else
        S.alarm_why = tostring(ok and type(r) == 'table' and r.error or r):sub(1, 120)
    end
end

-- the AI's shelter while it is the alarm's burrow (a player's own is never touched)
local function shelter()
    local So = reqscript('ai-society')
    local b = So.find_burrow(So.SHELTER_NAME)
    if not b then return nil end
    for _, id in ipairs(df.global.plotinfo.alerts.list[1].burrows) do if id == b.id then return b, So end end
end

local function put_back(S, b, keep)
    for k, p in pairs(S.cut) do
        if not (keep and keep[k]) then
            pcall(dfhack.burrows.setAssignedTile, b, xyz2pos(p.x, p.y, p.z), true)
            S.cut[k] = nil
        end
    end
end

local function clear_round(S, list, t)
    local moved = not S.cut_tick or t - S.cut_tick >= CUT_EVERY or t < S.cut_tick
    for _, u in ipairs(list) do
        local at = S.cut_at[u.id]
        if not at or at.z ~= u.pos.z or far(at, u.pos) >= CUT_MOVE then moved = true end
    end
    if not moved then return end
    local b, So = shelter()
    if not b then return end
    S.cut_tick, S.cut_at = t, {}
    local want, take = {}, {}
    for _, u in ipairs(list) do
        S.cut_at[u.id] = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
        for dz = -1, 1 do
            for dy = -CUT_TILES, CUT_TILES do
                for dx = -CUT_TILES, CUT_TILES do
                    local p = {x = u.pos.x + dx, y = u.pos.y + dy, z = u.pos.z + dz}
                    local k = p.x .. ',' .. p.y .. ',' .. p.z
                    if not want[k] and dfhack.maps.isValidTilePos(p.x, p.y, p.z) then
                        want[k] = p
                        if dfhack.burrows.isAssignedTile(b, xyz2pos(p.x, p.y, p.z)) then table.insert(take, k) end
                    end
                end
            end
        end
    end
    put_back(S, b, want)
    if #take == 0 then return end
    local all = So.shelter_snapshot(b)
    if type(all) ~= 'table' or #all - #take < CUT_LEAVE then return end      -- too little left to send them to
    for _, k in ipairs(take) do
        local p = want[k]
        if pcall(dfhack.burrows.setAssignedTile, b, xyz2pos(p.x, p.y, p.z), false) then S.cut[k] = p end
    end
end

-- --- the doors of the room he stands in ---------------------------------------------------
local function door_at(x, y, z)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    if b and b:getType() == df.building_type.Door then return b end
end

-- The doors that alone lead out of where he stands: {door = pos}; nil and why not.
function room_doors(u, list)
    local z, seen, queue, doors, n = u.pos.z, {}, {{x = u.pos.x, y = u.pos.y}}, {}, 0
    local at = {}
    for _, c in ipairs(list) do if c.pos.z == z then at[c.pos.x .. ',' .. c.pos.y] = true end end
    seen[u.pos.x .. ',' .. u.pos.y] = true
    while #queue > 0 do
        local p = table.remove(queue)
        n = n + 1
        if n > ROOM_MAX then return nil, 'no room, a hall or a corridor' end
        if at[p.x .. ',' .. p.y] then return nil, 'somebody is in there with him' end
        local a = df.tiletype.attrs[dfhack.maps.getTileType(p.x, p.y, z)]
        if df.tiletype_shape.attrs[a.shape].basic_shape ~= df.tiletype_shape_basic.Floor then
            return nil, 'a stair or a ramp leads out of there'
        end
        for dy = -1, 1 do
            for dx = -1, 1 do
                local x, y = p.x + dx, p.y + dy
                local k = x .. ',' .. y
                if not seen[k] and (group({x = x, y = y, z = z}) ~= 0 or door_at(x, y, z)) then
                    seen[k] = true
                    local d = door_at(x, y, z)
                    if d then
                        if at[k] or (x == u.pos.x and y == u.pos.y) then return nil, 'somebody stands in the door' end
                        doors[d.id] = {x = x, y = y, z = z}
                    else
                        table.insert(queue, {x = x, y = y})
                    end
                end
            end
        end
    end
    if next(doors) == nil then return nil, 'no door leads there' end
    return doors
end

local function doors_saved()
    local d = U.site_get(DOORS_KEY, {})
    return type(d) == 'table' and type(d.ids) == 'table' and d.ids or {}
end

-- any on record? (read from the save once, then kept)
local function doors_held()
    local S = state()
    if S.doors_n == nil then S.doors_n = #doors_saved() end
    return S.doors_n > 0
end

-- every door this module locked, open again
function open_doors(why)
    local S, ids, n = state(), doors_saved(), 0
    S.shut = nil
    if #ids == 0 then return 0 end
    local left = {}
    for _, id in ipairs(ids) do
        local b = df.building.find(id)
        if b then
            local ok, _, done = pcall(U.lock_door, b, false, 'berserk')
            if ok and done then n = n + 1 else table.insert(left, id) end
        end
    end
    S.doors_n = #left
    U.site_put(DOORS_KEY, {ids = left})                          -- (one that would not open: tried again each look)
    if n > 0 then say('opened', n .. ' door(s): ' .. why) end
    return n
end

local function shut_in(S, u, list)
    local doors, why = room_doors(u, list)
    if not doors then S.shut = nil return false, why end      -- (he slipped out: he is loose, though the doors stay locked)
    local ids, new = {}, {}
    for id in pairs(doors) do
        local b = df.building.find(id)
        if not b.door_flags.forbidden then table.insert(new, id) end      -- (one locked already is not ours to open)
    end
    for _, id in ipairs(doors_saved()) do table.insert(ids, id) end
    for _, id in ipairs(new) do table.insert(ids, id) end
    S.doors_n = #ids
    if #new > 0 and U.site_put(DOORS_KEY, {ids = ids}) ~= true then return false, 'the doors could not be put on record' end
    for _, id in ipairs(new) do
        local ok, _, done = pcall(U.lock_door, df.building.find(id), true, 'berserk')
        if not ok or not done then
            open_doors('one of them would not lock')
            return false, 'a door would not lock'
        end
    end
    S.shut = {id = u.id, doors = doors}
    if #new > 0 then say('shut', name_of(u) .. ' shut in behind ' .. #new .. ' door(s) until a squad can go') end
    return true
end

-- the doors locked by this module, all of them: {{x, y, z}}
local function our_doors()
    local out = {}
    for _, id in ipairs(doors_held() and doors_saved() or {}) do
        local b = df.building.find(id)
        if b then table.insert(out, {x = b.centerx, y = b.centery, z = b.z}) end
    end
    return out
end

-- The walk groups he can be got at from, as if every door of ours stood open. (Not only those of the room
-- he is in: the bench, 24 Dec 15:44: two doors shut, he slipped through one of them, a third shut; the
-- place outside the third was still behind the first, so "no soldier can walk to him" for 14 days, by our
-- own locks. Another's lock counts as a wall: we don't open it.)
local function groups_of(S, u)
    local g, sides = {[group(u.pos)] = true}, {}
    for _, p in ipairs(our_doors()) do
        local s = {}
        for dy = -1, 1 do for dx = -1, 1 do s[group({x = p.x + dx, y = p.y + dy, z = p.z})] = true end end
        s[0] = nil
        table.insert(sides, s)
    end
    g[0] = nil
    local more = true
    while more do
        more = false
        for i = #sides, 1, -1 do
            local touches = false
            for k in pairs(sides[i]) do touches = touches or g[k] end
            if touches then
                for k in pairs(sides[i]) do g[k] = true end
                table.remove(sides, i)
                more = true
            end
        end
    end
    return g
end

-- --- the soldiers ----------------------------------------------------------------------------
local function occupant(pos)
    local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
    return hf and hf.unit_id ~= -1 and df.unit.find(hf.unit_id) or nil
end

-- a weapon on him: in his hand, or strapped to him (a soldier on Ready at work carries his
-- axe on his back: ai-military-gear weapon_on); a miner's pick does too
local function weapon_of(u)
    local got
    pcall(function()
        local R = df.inv_item_role_type
        for _, inv in ipairs(u.inventory) do
            if inv.item:getType() == df.item_type.WEAPON and (inv.mode == R.Weapon or R.Strapped and inv.mode == R.Strapped) then
                local id = inv.item.subtype.id
                if not id:find('_TRAINING', 1, true) then
                    if id ~= 'ITEM_WEAPON_PICK' then got = 'weapon' elseif not got then got = 'pick' end
                end
            end
        end
    end)
    return got
end

-- How well one fights as they are now: ai-military's own power of a soldier, by what is ON them.
function power(u)
    local w = weapon_of(u)
    local ok, p = pcall(function() return M().fighter_power(u, w) end)
    if ok and type(p) == 'number' then return p end
    local skill = 0
    for _, k in ipairs(FIGHT) do
        local oks, s = pcall(dfhack.units.getNominalSkill, u, df.job_skill[k], true)
        if oks and s and s > skill then skill = s end
    end
    return (1 + math.min(skill, 20) / 3) * (w and 1 or 0.4)
end

-- Are these ({w = weapon or nil, p = power} each) enough for him? armed: he has a weapon.
function enough(men, his, armed, at_somebody)
    local p, n, bare = 0, #men, 0
    for _, m in ipairs(men) do p = p + m.p; if not m.w then bare = bare + 1 end end
    if n == 0 then return false, p end
    if bare > 0 then
        return n >= (armed and BARE_ARMED or n > bare and 2 or BARE_LEAST) and p >= WIN * his, p
    end
    if n == 1 then return at_somebody and p >= CLEAR * his, p end
    return p >= CLEAR * his or n >= 3 and p >= WIN * his, p
end

local function fit(v)
    return is(function()
        return not dfhack.units.isDead(v) and v.mood == -1 and not v.flags1.caged and not v.flags1.chained
            and not v.flags1.inactive and v.counters.unconscious <= 0
    end)
end

-- each squad with an armed soldier who can walk to him, the nearest first; and how many
-- soldiers the fort has, and how many of them hold a weapon anywhere. bare: those with empty
-- hands count as well. (23 Dec 22:52, two drafted with nothing on them were "2 armed", and the
-- squad's order for its unarmed to stay held them too: nobody went, three died.)
function squads_for(S, u, bare)
    local Mi, rows, all, armed = M(), {}, 0, 0
    local groups = groups_of(S, u)
    S.empty, S.asleep = {}, {}
    for _, sid in ipairs(U.fort_entity().squads) do
        local sq = Mi.fort_squad(sid)
        local row = {id = sid, sq = sq, n = 0, shooters = 0, bare = nil, kill = {}, go = {}, men = {}}
        for _, o in ipairs(sq and sq.orders or {}) do
            if not Mi.ai_order(o, sid) then row.players = true
            elseif df.squad_order_kill_listst:is_instance(o) then
                for _, id in ipairs(o.units) do
                    if id == u.id then row.has = true end
                    local v = df.unit.find(id)
                    if v and not dfhack.units.isDead(v) then table.insert(row.kill, id) end
                end
            end
        end
        for _, pos in ipairs(sq and sq.positions or {}) do
            local v = occupant(pos)
            if v and v.id ~= u.id and fit(v) then
                all = all + 1
                local w = weapon_of(v)
                if w or bare then
                    if w then armed = armed + 1 end
                    if groups[group(v.pos)] then
                        row.n = row.n + 1
                        row.go[v.id] = true
                        local d = far(v.pos, u.pos) + 3 * math.abs(v.pos.z - u.pos.z)
                        if not row.d or d < row.d then row.d = d end
                        if (Mi.squad_power({positions = {pos}}).ranged or 0) > 0 then row.shooters = row.shooters + 1 end
                        table.insert(row.men, {u = v, w = w, d = d})
                    end
                else
                    row.bare = row.bare or {x = v.pos.x, y = v.pos.y, z = v.pos.z, go = row.go}
                end
                if not w and near('may_fetch', v, S.found) ~= false then table.insert(S.empty, v) end
            elseif v and v.id ~= u.id and not row.players and groups[group(v.pos)] then table.insert(S.asleep, v)   -- (0.109.4) or unfit: ai-berserk-wake looks
            end
        end
        if row.n > 0 and not row.players then table.insert(rows, row) end
    end
    table.sort(rows, function(a, b) return a.d < b.d or a.d == b.d and a.id < b.id end)
    return rows, all, armed
end

-- who of these go: none (too few, and he is at nobody), all, or in a crowd the melee alone.
-- One sent already is not called back for being alone
function who_goes(rows, at_somebody, crowd)
    local total, melee, m = 0, {}, 0
    for _, r in ipairs(rows) do
        total = total + r.n
        at_somebody = at_somebody or r.has
        if r.shooters * 2 <= r.n then table.insert(melee, r); m = m + r.n end
    end
    local least = at_somebody and 1 or 2
    if total < least then return {}, total end
    if crowd and m >= least then return melee, m end
    return rows, total
end

local function send(S, u, rows)
    local Mi, names, n, why = M(), {}, 0, nil
    for _, r in ipairs(rows) do
        local ok = r.has and not r.anew
        -- one told to stay for his empty hands has his weapon now: ordered anew, with him
        if ok then
            local okl, late = pcall(function() return reqscript('ai-feat-muster').ready_now(r.id, r.go) end)
            if okl and late == true then ok = false end
        end
        if not ok then
            local kill = {u.id}
            for _, id in ipairs(r.kill) do if id ~= u.id then table.insert(kill, id) end end
            -- the unarmed stay where they are; where they can't be kept, the squad goes all the same
            local got = Mi.orders(r.id, kill, false, r.bare)
            if not got.ok and r.bare then got = Mi.orders(r.id, kill, false) end
            ok, why = got.ok, got.error or why
            if ok then
                S.sent = S.sent + 1
                near('went', S, u, now())
                -- those sent with empty hands: an earlier order's stay holds them no more
                pcall(function() reqscript('ai-feat-muster').free(r.id, r.go) end)
                say('sent', ('squad %d (%d armed, %d tiles) at %s'):format(r.id, r.n, r.d, name_of(u)))
            end
        end
        if ok then table.insert(names, r.id); n = n + r.n end
    end
    return names, n, why
end

-- --- no soldier with a weapon: the two best-armed adults ----------------------------------------
local function arms_old(u)
    local w = weapon_of(u)
    local v = w == 'weapon' and 100 or w == 'pick' and 60 or 0
    for _, k in ipairs(FIGHT) do
        local ok, s = pcall(dfhack.units.getNominalSkill, u, df.job_skill[k], true)
        if ok and s then v = v + math.min(s, 15) end
    end
    return v
end

local function arms(u)
    if not together_on() then return arms_old(u) end
    local office = is(function() return #dfhack.units.getNoblePositions(u) > 0 end)
        or is(function() return M().post_bar(u) ~= nil end)
    return (weapon_of(u) and 100 or 0) + 10 * power(u) * (office and 0.8 or 1)
end

-- S.drafted [unit id] = the squad he was put in; on the save's record as well
local function drafted_keep(S)
    local rows = {}
    for id, sid in pairs(S.drafted) do
        local k = S.kept and S.kept[id] or {}
        table.insert(rows, {id = id, squad = sid, item = k.item, from = k.from})
    end
    U.site_put(DRAFT_KEY, {rows = rows})
end

local function drafted_read(S)
    if S.drafted_known then return end
    S.drafted_known = true
    local d = U.site_get(DRAFT_KEY, {})
    for _, r in ipairs(type(d) == 'table' and type(d.rows) == 'table' and d.rows or {}) do
        if S.drafted[r.id] == nil then
            S.drafted[r.id] = r.squad
            S.kept = S.kept or {}
            S.kept[r.id] = r.item and {item = r.item, from = r.from} or nil
        end
    end
end

-- all its orders the AI's? (one on the player's could neither be sent nor let the drafted go)
local function no_players_order(Mi, q)
    for _, o in ipairs(q.orders) do if not Mi.ai_order(o, q.id) then return false end end
    return true
end

-- men: the armed there are already ({w, p} each), too few for him: only those with a weapon join them
-- (need: this many of anybody, armed or not)
local function draft(S, u, t, men, need)
    if S.draft_next and t < S.draft_next then return end
    local had = 0
    for _ in pairs(S.drafted) do had = had + 1 end
    local least = need or men and #men > 0 and 0 or DRAFT_N
    local most = together_on() and DRAFT_MAX or DRAFT_MAX_OLD
    if had + math.max(least, 1) > most then return end
    S.draft_next = t + DRAFT_RETRY
    local Mi, groups, cands = M(), groups_of(S, u), {}
    local mothers = Mi.nursing_mothers()
    -- an office holder too: in a fort of eleven nearly everybody is one
    for _, c in ipairs(others(u)) do
        local okh, held = pcall(function() return reqscript('ai-killers').is_held(c) end)
        local okw, cursed = pcall(function() return reqscript('ai-threats').were_cursed(c) end)
        if fit(c) and dfhack.units.isAdult(c) and c.military.squad_id == -1 and not mothers[c.id] and groups[group(c.pos)]
                and okh and not held and okw and not cursed and not Mi.draft_bar(c) then
            table.insert(cands, {u = c, v = arms(c), d = far(c.pos, u.pos) + 3 * math.abs(c.pos.z - u.pos.z)})
        end
    end
    -- (0.109.1) the best fighters first; of two alike the one without an office
    table.sort(cands, function(a, b) return a.v > b.v or a.v == b.v and (a.d < b.d or a.d == b.d and a.u.id < b.u.id) end)
    if #cands < least then S.draft_why = 'fewer than two adults fit for it' return end
    -- how many: two, and more with a weapon on them while they are too weak for him
    local want = least
    if together_on() and berserk_own(u) then
        local all, his = {}, power(u)
        for _, m in ipairs(men or {}) do table.insert(all, m) end
        for i, c in ipairs(cands) do
            local w = weapon_of(c.u)
            if i > least and (not w or had + i > most or enough(all, his, weapon_of(u) ~= nil, false)) then break end
            table.insert(all, {w = w, p = power(c.u)})
            want = math.max(want, i)
        end
    end
    if want == 0 then return end
    local sq, unled
    for _, sid in ipairs(U.fort_entity().squads) do
        local q = Mi.fort_squad(sid)
        if q and #q.positions > DRAFT_N and not sq and no_players_order(Mi, q) then
            if q.positions[0].occupant ~= -1 then sq = q
            elseif together_on() then for _, pos in ipairs(q.positions) do if occupant(pos) then unled = unled or q end end end
        end
    end
    -- (0.109.1) its leader the first he killed: "no military office is free to lead a new squad", 300 ticks lost
    sq = sq or unled
    local got = {}
    if not sq then
        local r = Mi.make_squad(false, name_of, {leader = cands[1].u})
        sq = r.ok and Mi.fort_squad(r.squad_id)
        if not sq then S.draft_why = tostring(r.error):sub(1, 120) return end
        for _, c in ipairs(cands) do if c.u.military.squad_id == sq.id then table.insert(got, c.u) end end
    end
    local okc, check = pcall(Mi.weapon_check, sq.id)
    for _, c in ipairs(cands) do
        if #got >= want then break end
        if c.u.military.squad_id == -1 then
            for i, pos in ipairs(sq.positions) do
                if i > 0 and pos.occupant == -1 then
                    if dfhack.military.addToSquad(c.u.id, sq.id, i) then table.insert(got, c.u) end
                    break
                end
            end
        end
    end
    local names = {}
    for _, c in ipairs(got) do
        S.drafted[c.id] = sq.id
        table.insert(names, name_of(c))
        -- his own axe or pick is his weapon in the squad: DF had them put it down and fetch the squad's
        if together_on() then
            local ok, yes, item, from = pcall(Mi.keep_weapon, c)
            S.kept = S.kept or {}
            S.kept[c.id] = ok and yes and item and {item = item, from = from} or nil
        end
    end
    -- (0.109.1) each with his own weapon on his place: DF's look for a better one, asked for by addToSquad, not needed
    if together_on() and okc and check then
        local all = #got > 0
        for _, c in ipairs(got) do all = all and S.kept[c.id] ~= nil end
        if all then pcall(Mi.weapon_check, sq.id, check) end
    end
    if #got > 0 then drafted_keep(S) end
    S.draft_why = #got < want and 'the squad took only ' .. #got or nil
    if #got > 0 then say('drafted', table.concat(names, ' and ')) end
    return #got > 0
end

-- The soldiers with empty hands: free weapons put on their places (once in DRAFT_RETRY), and
-- each off his haul or his sleep, so that DF sends him for his own (the bench, 23 Dec: axe
-- and sword lay by the stair for 490 ticks, one soldier carried plants, the other slept).
-- Not seen in a game yet: that DF gives PickupEquipment at once.
local function arm_up(S, t)
    if S.arm_next and t < S.arm_next then return end
    S.arm_next = t + DRAFT_RETRY
    local ok, r = pcall(function() return M().assign_weapons(false, 10, true) end)
    local n = 0
    for _, v in ipairs(S.empty or {}) do
        pcall(function()
            local j = v.job.current_job
            local J = df.job_type
            if not j or j.job_type == J.PickupEquipment or j.job_type == J.Rest or j.job_type == J.Drink or j.job_type == J.DrinkItem or j.job_type == J.Eat then return end
            -- (0.109.1) ARM_TRIES times each: with no weapon for him he took the same job up again, every DRAFT_RETRY;
            -- a patient's care is never cancelled
            S.arm_tries = S.arm_tries or {}
            local k = tostring(v.id)
            if (S.arm_tries[k] or 0) >= ARM_TRIES then return end
            if U.drop_job(v, j.job_type ~= J.Sleep) then n, S.arm_tries[k] = n + 1, (S.arm_tries[k] or 0) + 1 end
        end)
    end
    local given = ok and type(r) == 'table' and r.ok and r.assigned or 0
    if given > 0 or n > 0 then say('arm', ('%d weapon(s) handed out, %d soldier(s) off their work to fetch theirs'):format(given, n)) end
end

-- (0.109.1) the axes and picks the drafted came with: put back on their places when DF took them off; what
-- became of each is said when it changes (hand, down, swapped, taken, gone)
local function hold_kept(S)
    for id, k in pairs(S.kept or {}) do
        local v = df.unit.find(id)
        if v and not dfhack.units.isDead(v) and v.military.squad_id == S.drafted[id] then
            local ok, now_, again = pcall(M().hold_weapon, v, k.item)
            now_ = ok and now_ or 'unread'
            if now_ ~= (k.now or 'hand') or again then
                local job = 'no job'
                pcall(function() job = v.job.current_job and df.job_type[v.job.current_job.job_type] or job end)
                if (k.said or 0) < 6 then
                    k.said = (k.said or 0) + 1
                    say('weapon', ('%d: his own is %s%s (%s)'):format(id, now_, again and ', put on his place again' or '', job))
                end
            end
            k.now = now_
        end
    end
end

-- a kill order naming nobody but the dead and the fort's own: its berserk is over
local function kill_over(o)
    if not df.squad_order_kill_listst:is_instance(o) then return false end
    for _, id in ipairs(o.units) do
        local v = df.unit.find(id)
        if v and not dfhack.units.isDead(v) and not berserk_own(v) and not dfhack.units.isCitizen(v, true) then return false end
    end
    return true
end

-- The squads we have gathering: S.posts [squad id] = {x, y, z}; on the save's record as well
local function posts_keep(S)
    local rows = {}
    for sid, p in pairs(S.posts) do table.insert(rows, {squad = sid, x = p.x, y = p.y, z = p.z}) end
    U.site_put(POSTS_KEY, {rows = rows})
end

local function posts_read(S)
    if S.posts then return end
    S.posts = {}
    local d = U.site_get(POSTS_KEY, {})
    for _, r in ipairs(type(d) == 'table' and type(d.rows) == 'table' and d.rows or {}) do S.posts[r.squad] = {x = r.x, y = r.y, z = r.z} end
end

-- our gathering orders off (one replaced since is somebody else's)
local function posts_off(S)
    if next(S.posts or {}) == nil then return end
    local Mi = M()
    for sid, p in pairs(S.posts) do
        pcall(function()
            local sq = Mi.fort_squad(sid)
            if not sq then return end
            Mi.drop_orders(sq, function(o)
                local st = Mi.station_of(o, sid)
                return st ~= nil and st.x == p.x and st.y == p.y and st.z == p.z
            end)
            Mi.prune_station_mark(sq, sid)
        end)
    end
    S.posts = {}
    posts_keep(S)
end

-- Out of the squad again. One whose squad has another order (the gate's guard, the shelter, the
-- player's) goes when that is over: it is not ours to take off. Asked again at each look.
local function send_home(S)
    local Mi = M()
    local left, changed = {}, false
    for id, sid in pairs(S.drafted) do
        local u = df.unit.find(id)
        -- (in another squad since: somebody else's soldier)
        if u and not dfhack.units.isDead(u) and u.military.squad_id == sid and u.military.squad_position ~= 0 then
            local sq = Mi.fort_squad(sid)
            if sq then pcall(Mi.drop_orders, sq, function(o) return Mi.ai_order(o, sid) and kill_over(o) end) end
            if sq and #sq.orders > 0 then
                left[id] = sid
            else
                -- (0.109.1) whoever longs to fight too: he was taken for this one dwarf only
                local ok, r = pcall(Mi.release, id, false, name_of, nil, nil, true)
                if not ok or type(r) == 'table' and not r.ok and not r.rejected then left[id] = sid end
            end
        end
        if left[id] == nil then
            changed = true
            -- his own axe or pick back where it came from, once he is out of that squad; one of the miners' or
            -- woodcutters' also when he stays (a new squad's leader): the fort digs with it
            local k = S.kept and S.kept[id]
            if k and (k.from == 'work' or not u or dfhack.units.isDead(u) or u.military.squad_id ~= sid) then pcall(Mi.return_weapon, sid, k.item, k.from) end
            if k then S.kept[id] = nil end
        end
    end
    S.drafted = left
    if changed then drafted_keep(S) end
end

-- for ai-mood-guard: the same soldiers, doors and draft, a day earlier
TOOLS = {fit = fit, occupant = occupant, weapon_of = weapon_of, others = others, say = say, draft = draft, arm_up = arm_up, shut_in = shut_in, shelter = shelter}

local function guard(S, idle, t)
    local ok, r = pcall(function() return reqscript('ai-mood-guard').look(S, idle, t) end)
    S.guard_error = not ok and tostring(r):sub(1, 160) or nil
    if not ok then pcall(function() reqscript('ai-mood-guard').drop(S) end) end
    return ok and r == true
end

-- --- one look -------------------------------------------------------------------------------------
local function finish(S)
    open_doors('nobody berserk any more')
    if next(S.cut) ~= nil then
        local ok, b = pcall(shelter)
        if ok and b then put_back(S, b) else S.cut = {} end
    end
    near('over', S)
    posts_off(S)
    S.bouts, S.spot, S.trace_n, S.trace_at, S.lent = nil, nil, nil, nil, nil
    if next(S.drafted) ~= nil then send_home(S) end
    S.rows, S.cut_at, S.cut_tick, S.found = {}, {}, nil, nil
    S.alarm_done, S.alarm_next, S.alarm_tries, S.draft_next, S.draft_why = nil, nil, nil, nil, nil
    S.arm_next, S.empty, S.arm_tries = nil, nil, nil
end

-- --- together (0.109.1) ---------------------------------------------------------------------------
local function apart(a, b) return far(a, b) + 3 * math.abs(a.z - b.z) end

-- The strongest of those who would meet him at one time and are enough: at the spot, or within
-- `span` tiles of each other on the way to him.
local function party(men, spot, span, ok)
    local best, bp
    local function try(set)
        local yes, p = ok(set)
        if yes and (not bp or p > bp) then best, bp = set, p end
    end
    local set = {}
    for _, m in ipairs(men) do if spot and apart(m.u.pos, spot) <= READY then table.insert(set, m) end end
    try(set)
    for _, first in ipairs(men) do
        set = {}
        for _, m in ipairs(men) do if m.d >= first.d and m.d - first.d <= span then table.insert(set, m) end end
        try(set)
    end
    return best
end

local function with_weapon(men)
    local out = {}
    for _, m in ipairs(men) do if m.w then table.insert(out, m) end end
    return out
end

-- who goes at him now; nil: nobody yet
local function goers(S, b, u, men, his, at, crowd, t)
    local his_w = weapon_of(u) ~= nil
    -- (0.109.1) one whose weapon left his hands just now fetches it first, REARM ticks at most
    if not at then
        local ready = {}
        for _, m in ipairs(men) do if not m.wait then table.insert(ready, m) end end
        men = ready
    end
    if b.go then
        local still, p, touch = {}, 0, false
        for _, m in ipairs(men) do
            if b.go[m.u.id] then
                table.insert(still, m)
                p = p + m.p
                touch = touch or apart(m.u.pos, u.pos) <= CONTACT
            end
        end
        local stay = #still > 0 and near('coming', 'hold', S, b, u, still, his, at, t, others(u)) or nil      -- (0.109.4)
        if stay == true or not stay and #still > 0 and (touch or b.late and #still + (b.waits or 0) >= LATE_N or p >= HOLD * his and (#still > 1 or p >= CLEAR * his)) then
            for _, m in ipairs(men) do if (m.w or b.held and b.held[m.u.id]) and not b.go[m.u.id] then table.insert(still, m) end end   -- armed since: after them
            local melee = {}
            for _, m in ipairs(still) do if not m.bow then table.insert(melee, m) end end
            return crowd and enough(melee, his, his_w, at) and melee or still
        end
        b.go, b.back, b.since, b.late, b.called, b.held = nil, t, stay and b.since or t, nil, nil, nil
        if stay then S.spot = nil end                         -- (a new one, near where he is now)
        say('back', (stay or ('%d left of those sent, strength %.1f against %.1f'):format(#still, p, his)) .. ': called back to go together')
    end
    if b.back and t - b.back < BACK_TICKS and not at and near('coming', 'wait', S, b, u, others(u)) ~= false then return nil end
    if not at and t - b.since < LATE then                     -- (half a day waited: as they are)
        local free = {}
        for _, m in ipairs(men) do if not m.off then table.insert(free, m) end end
        men = free
    end
    local span = at and SPAN_HELP or SPAN
    local function ok(set) return enough(set, his, his_w, at) end
    local armed = with_weapon(men)
    if crowd then
        local melee = {}
        for _, m in ipairs(men) do if not m.bow then table.insert(melee, m) end end
        if party(with_weapon(melee), S.spot, span, ok) then men, armed = melee, with_weapon(melee) end
    end
    local got = party(armed, S.spot, span, ok)
    if got and (#got > 1 or his_w) then return got end
    local now_ = near('rush', S, b, u, men, his, at, crowd, others(u))
    if now_ then return now_ end
    -- one alone, or none: his hands empty, or nobody armed: the empty-handed go along
    if not (his_w and #armed > 0) then got = party(men, S.spot, span, ok) or got end
    -- (0.109.1) bounded, shut in or not: together if they can, then from wherever they are
    if not got and t - b.since >= LATE then
        got = party(men, S.spot, span, function(set) local _, p = enough(set, his, his_w, at) return #set >= LATE_N, p end)
        if not got and t - b.since >= LATE + LATE_MORE and #men >= LATE_N then got = men end
        if got then
            if not b.late then say('late', ('half a day waited: %d go as they are'):format(#got)) end
            b.late = true
        end
    end
    return got
end

-- The floors SPOT_MIN to RING steps' walk from him (through the doors we locked), RING_TILES looked over at most
local function ring(S, u)
    local out, seen, queue, head, Basic = {}, {}, {}, 1, df.tiletype_shape_basic
    local function shape(x, y, z)
        return df.tiletype_shape.attrs[df.tiletype.attrs[dfhack.maps.getTileType(x, y, z)].shape].basic_shape
    end
    local function add(x, y, z, d)
        local k = x .. ',' .. y .. ',' .. z
        if not seen[k] then seen[k] = true; table.insert(queue, {x = x, y = y, z = z, d = d}) end
    end
    add(u.pos.x, u.pos.y, u.pos.z, 0)
    local ours = {}
    for _, p in ipairs(our_doors()) do ours[p.x .. ',' .. p.y .. ',' .. p.z] = true end
    while queue[head] and head <= RING_TILES do
        local p = queue[head]
        head = head + 1
        local kind, g, door = shape(p.x, p.y, p.z), group(p), ours[p.x .. ',' .. p.y .. ',' .. p.z]
        if p.d >= SPOT_MIN and kind == Basic.Floor then table.insert(out, p) end
        if p.d < RING then
            for dy = -1, 1 do for dx = -1, 1 do
                local q = group({x = p.x + dx, y = p.y + dy, z = p.z})
                if q == g or door and q ~= 0 or ours[(p.x + dx) .. ',' .. (p.y + dy) .. ',' .. p.z] then add(p.x + dx, p.y + dy, p.z, p.d + 1) end
            end end
            -- (DFHack's canStepBetween is not there for Lua) a stair under a stair, of one walk group
            for dz = -1, 1, 2 do
                if kind ~= Basic.Floor and kind ~= Basic.Ramp and group({x = p.x, y = p.y, z = p.z + dz}) == g
                        and shape(p.x, p.y, p.z + dz) == kind then add(p.x, p.y, p.z + dz, p.d + 1) end
            end
        end
    end
    return out
end

-- Where they gather, out of his reach: of the floors a short walk from him the nearest to them all;
-- else where one of them, or another of the fort's, stands.
local function find_spot(S, u, men, list)
    -- (where they can walk now: behind our doors with him is no place to gather)
    local groups = {}
    for _, m in ipairs(men) do groups[group(m.u.pos)] = true end
    if #men == 0 then groups = groups_of(S, u) end
    local function away(p)
        local d
        for _, x in ipairs(S.found or {u}) do local a = apart(p, x.pos); if not d or a < d then d = a end end
        return d
    end
    if S.spot and away(S.spot) >= SPOT_LEAVE and groups[group(S.spot)] then return S.spot end
    local best, bd
    local function try(p)
        if away(p) < SPOT_MIN or not groups[group(p)] or door_at(p.x, p.y, p.z) then return end
        local d = 0
        for _, m in ipairs(men) do d = math.max(d, apart(p, m.u.pos)) end
        if not bd or d < bd then best, bd = {x = p.x, y = p.y, z = p.z}, d end
    end
    -- near him rather than near them: on a long way the quick leave the slow behind
    pcall(function() for _, p in ipairs(ring(S, u)) do try(p) end end)
    if not best then for _, m in ipairs(men) do try(m.u.pos) end end
    if not best then for _, c in ipairs(list) do try(c.pos) end end
    return best
end

-- every squad with somebody to send ordered to the spot, but one at another enemy. Returns their ids
local function gather(S, u, rows, men, list)
    local was = S.spot
    S.gather_why = nil
    S.spot = find_spot(S, u, men, list)
    local p, out, Mi, new = S.spot, {}, M(), false
    if not p then S.gather_why = 'no place out of his reach' return out end
    for _, r in ipairs(rows) do
        local busy = false
        for _, id in ipairs(r.kill) do busy = busy or id ~= u.id end
        -- taken off our spot while he is shut in: an enemy the brain wants them for. He can wait
        local q0, mine = S.posts[r.id], false
        if q0 and S.shut then
            for _, o in ipairs(r.sq.orders) do
                local st = is(function() return Mi.station_of(o, r.id) ~= nil end)
                mine = mine or st or r.has
            end
            if not mine and #r.sq.orders > 0 then S.lent = S.lent or {}; S.lent[r.id], S.posts[r.id] = true, nil; posts_keep(S) end
        end
        busy = busy or S.lent and S.lent[r.id]
        if not busy then
            local ok, got = pcall(Mi.station, r.id, p.x, p.y, p.z, false, near('coming', 'on') == true)
            local there = ok and type(got) == 'table' and (got.ok or tostring(got.error):find('stands there already', 1, true))
            if there then
                table.insert(out, r.id)
                local q = S.posts[r.id]
                if not q or q.x ~= p.x or q.y ~= p.y or q.z ~= p.z then
                    S.posts[r.id], new = {x = p.x, y = p.y, z = p.z}, true
                    local all = {}
                    for _, m in ipairs(r.men) do all[m.u.id] = true end
                    pcall(function() reqscript('ai-feat-muster').free(r.id, all) end)
                    pcall(function() reqscript('ai-feat-muster').others_let_go(r.id) end)
                end
            else
                S.gather_why = tostring(ok and type(got) == 'table' and got.error or got):sub(1, 120)
            end
        end
    end
    if new then
        posts_keep(S)
        if not was or was.x ~= p.x or was.y ~= p.y or was.z ~= p.z then
            say('gather', ('%d squad(s) at x%d y%d z%d, %d tiles from %s'):format(#out, p.x, p.y, p.z, apart(p, u.pos), name_of(u)))
        end
    end
    return out
end

-- who is where, with what, under which order: the only way to tell from a run what each did
local function trace(S, u, men, b, t)
    if S.trace_at and t - S.trace_at < TRACE_EVERY and t >= S.trace_at or (S.trace_n or 0) >= TRACE_MAX then return end
    S.trace_at = t
    local out = {}
    for _, m in ipairs(men) do
        local own = is(function()
            for _, pos in ipairs(M().fort_squad(m.u.military.squad_id).positions) do
                if occupant(pos) == m.u then return #pos.orders > 0 end
            end
            return false
        end)
        table.insert(out, ('%d %s x%d y%d z%d%s%s'):format(m.u.id, m.w or 'bare', m.u.pos.x, m.u.pos.y, m.u.pos.z,
            b.go and b.go[m.u.id] and ' sent' or '', own and ' own order' or '') .. (near('doing', m.u, u) or ''))
    end
    for _, s in ipairs(near('absent', u, men) or {}) do table.insert(out, s) end
    local text = ('he x%d y%d z%d; '):format(u.pos.x, u.pos.y, u.pos.z) .. table.concat(out, '; ')
    if text ~= S.trace_was then S.trace_was, S.trace_n = text, (S.trace_n or 0) + 1; say('men', text) end
end

local function as_one(S, u, t, row, list, at)
    S.bouts = S.bouts or {}
    local b = S.bouts[u.id]
    if not b then b = {since = t}; S.bouts[u.id] = b end
    local his, rows, all, armed, men = power(u), nil, 0, 0, nil
    local function read()
        rows, all, armed = squads_for(S, u, true)
        men = {}
        if not S.shut then S.lent = nil end
        for _, r in ipairs(rows) do
            for _, m in ipairs(S.lent and S.lent[r.id] and {} or r.men) do
                m.p, m.row, m.bow = power(m.u), r, r.shooters * 2 > r.n
                table.insert(men, m)
            end
        end
        near('coming', 'mark', S, b, u, men, t)
    end
    read()
    local have = with_weapon(men)
    if b.gave then
        -- (given up: nobody is called again; the squads there are still go when they are enough)
    elseif armed == 0 or #have > 0 then
        local sure = near('coming', 'sure', have) or have
        if (armed == 0 or not enough(sure, his, weapon_of(u) ~= nil, at)) and draft(S, u, t, sure, #have > 0 and 0 or nil) then read() end
    end
    if t - b.since >= LATE and #men < LATE_N and not b.called and not b.gave then
        b.called, S.draft_next = true, nil
        if draft(S, u, t, have, LATE_N - #men) then read() end
    end
    if armed < all and not b.gave then arm_up(S, t) end
    if not b.gave then near('wake', 'look', S, u, t, men, his, at) end      -- (0.109.4) too few awake: those asleep
    hold_kept(S)
    b.had, b.lost, b.waits = b.had or {}, b.lost or {}, 0
    for _, m in ipairs(men) do
        local id = m.u.id
        if m.w then b.had[id], b.lost[id] = true, nil
        elseif b.had[id] then
            b.lost[id] = b.lost[id] or t
            if t - b.lost[id] >= REARM then b.had[id], b.lost[id] = nil, nil
            else m.wait = apart(m.u.pos, u.pos) > CONTACT; if m.wait then b.waits = b.waits + 1 end end
        end
    end
    row.soldiers, row.armed, row.his = all, armed, weapon_of(u)
    local go = goers(S, b, u, men, his, at, civilians_near(u, list, CROWD_TILES) >= CROWD, t)
    if go then
        local set, sent, bare = {}, {}, nil
        for _, m in ipairs(go) do
            set[m.u.id] = true
            bare = bare or not m.w or nil
            if not m.row.sending then
                m.row.sending, m.row.go, m.row.n, m.row.d = true, {}, 0, nil
                table.insert(sent, m.row)
            end
            m.row.go[m.u.id], m.row.n = true, m.row.n + 1
            if not m.row.d or m.d < m.row.d then m.row.d = m.d end
        end
        -- (0.109.1) one sent who has to fetch his weapon first: his squad's order anew, he staying out of it; and with him after
        b.held = b.held or {}
        for _, m in ipairs(men) do
            local id = m.u.id
            if m.wait and not set[id] and (b.go and b.go[id]) and not b.held[id] then b.held[id], m.row.anew = true, true; b.go[id] = nil
            elseif b.held[id] and set[id] then b.held[id], m.row.anew = nil, true end
        end
        -- the rest of a squad stays: at the spot, else where the first of them is
        for _, r in ipairs(sent) do
            for _, m in ipairs(r.men) do
                if not r.go[m.u.id] and not r.bare then
                    local p = (m.wait or not S.spot) and m.u.pos or S.spot
                    r.bare = {x = p.x, y = p.y, z = p.z, go = r.go, rest = true}
                end
            end
        end
        if S.shut or doors_held() then open_doors('a squad can go') end
        row.squads, row.going, row.why = send(S, u, sent)
        row.bare = bare
        if #row.squads > 0 then
            if not b.go then b.go = {} end
            for id in pairs(set) do b.go[id] = true end
            for _, r in ipairs(sent) do if S.posts[r.id] then S.posts[r.id] = nil; posts_keep(S) end end
            row.state = 'hunted'
            trace(S, u, men, b, t)
            return row
        end
    end
    local squads = b.gave and {} or gather(S, u, rows, men, list)
    local why = row.why
    if #men == 0 then why = why or S.draft_why or 'no soldier can walk to him'
    elseif armed == 0 then why = why or S.draft_why or 'no soldier holds a weapon'
    elseif #have == 0 then why = why or 'no armed soldier can walk to him'
    elseif #men == 1 then why = why or 'one soldier alone, and he is at nobody or too strong for one'
    else
        local _, p = enough(have, his, true, at)
        why = why or ('%d armed, strength %.1f against his %.1f, not together or not enough yet'):format(#have, p, his)
    end
    row.why = why
    row.gather_why = #squads == 0 and S.gather_why or nil
    local ok, no = shut_in(S, u, list)
    if not ok and b.gave then b.gave, b.since, b.called = nil, t, nil end        -- (he is out: from the start)
    if ok and not b.gave and t - b.since >= LATE + LATE_MORE and #men < LATE_N and next(S.lent or {}) == nil then
        b.gave = t
        say('gave up', ('%s stays shut in: only %d can go at him after %d ticks (%s)'):format(name_of(u), #men, t - b.since, why))
        local all = true
        for _, o in ipairs(S.found or {}) do all = all and S.bouts[o.id] ~= nil and S.bouts[o.id].gave ~= nil end
        if all then
            posts_off(S)
            S.spot, squads = nil, {}
            send_home(S)
        end
    end
    row.gave = b.gave and true or nil
    if #squads > 0 then row.squads, row.going = squads, #have end
    row.state = #squads > 0 and 'gathering' or ok and 'shut' or 'loose'
    row.shut = ok or nil
    row.no_door = no
    trace(S, u, men, b, t)
    return row
end

local function one(S, u, t)
    local seen = S.seen[u.id]
    local row = {id = u.id, name = name_of(u), first = seen.first, x = u.pos.x, y = u.pos.y, z = u.pos.z, state = 'seen'}
    if seen.n < CONFIRM then return row end
    -- a cell of the killers' he was locked in under the old rule: open
    if seen.n == CONFIRM then pcall(function() reqscript('ai-killers').let_berserk_go(u) end) end
    local list = others(u)
    local at = civilians_near(u, list, AT_TILES) > 0
    if together_on() then return as_one(S, u, t, row, list, at or near('at_ours', u, list) == true) end
    local rows, all, armed = squads_for(S, u)
    if armed == 0 and draft(S, u, t) then rows, all, armed = squads_for(S, u) end
    if armed < all then arm_up(S, t) end
    local go, n = who_goes(rows, at, civilians_near(u, list, CROWD_TILES) >= CROWD)
    row.soldiers, row.armed, row.his = all, armed, weapon_of(u)
    if n < 2 and armed < all and not (row.his and armed > 0) then
        local least = row.his and BARE_ARMED or n > 0 and 2 or BARE_LEAST
        local brows, m = squads_for(S, u, true), 0
        for _, r in ipairs(brows) do m = m + r.n end
        if m >= least then go, n, row.bare = brows, m, true end
    end
    if #go > 0 then
        if S.shut or doors_held() then open_doors('a squad can go') end
        row.squads, row.going, row.why = send(S, u, go)
        if #row.squads > 0 then row.state = 'hunted' return row end
    end
    row.why = row.why or S.draft_why or (armed == 0 and 'no soldier holds a weapon' or n == 0 and 'no armed soldier can walk to him'
        or 'one soldier alone, and he is at nobody')
    local ok, no = shut_in(S, u, list)
    row.state = ok and 'shut' or 'loose'
    row.no_door = no
    return row
end

function look(halted)
    local S = state()
    drafted_read(S)
    posts_read(S)
    local t = now()
    if halted or not on() then
        S.near = nil
        guard(S, false, t)
        if next(S.seen) ~= nil or next(S.drafted) ~= nil or next(S.posts) ~= nil or doors_held() or near('held', S) then S.seen = {}; finish(S) end
        return
    end
    local found, here = {}, {}
    S.near = nil
    for _, u in ipairs(df.global.world.units.active) do
        if berserk_own(u) then
            local r = S.seen[u.id]
            if r and t >= r.last and t - r.last <= LOOK_GAP then r.n = r.n + (t > r.last and 1 or 0)
            else r = {n = 1, first = t} end
            r.last = t
            S.seen[u.id], here[u.id] = r, true
            table.insert(found, u)
        elseif not S.near and failing(u) then
            S.near = true
        end
    end
    for id in pairs(S.seen) do
        if not here[id] then
            local u = df.unit.find(id)
            local dead = not u or dfhack.units.isDead(u)
            if S.bouts then S.bouts[id] = nil end
            say(dead and 'dead' or 'over', u and name_of(u) or 'unit ' .. id)
            S.last = {id = id, dead = dead, tick = t}
            S.seen[id] = nil
        end
    end
    if guard(S, #found == 0 and #S.rows == 0, t) then return end
    if #found == 0 then
        if #S.rows > 0 or S.shut or next(S.cut) ~= nil or next(S.drafted) ~= nil or next(S.posts) ~= nil or doors_held() or near('held', S) then finish(S) end
        return
    end
    S.found = found
    sound(S, found[1], t)
    -- each part on its own: a shelter that can't be drawn never keeps the soldiers home
    local okc, errc = pcall(clear_round, S, found, t)
    S.cut_error = not okc and tostring(errc):sub(1, 160) or nil
    near('look', S, found, t)
    local rows = {}
    for _, u in ipairs(found) do
        local ok, row = pcall(one, S, u, t)
        table.insert(rows, ok and row or {id = u.id, name = name_of(u), state = 'error', why = tostring(row):sub(1, 160)})
    end
    S.rows = rows
end

function report()
    local S = state()
    local out = {on = on(), together = together_on(), rows = S.rows, sent = S.sent, log = S.log, last = S.last, cut_error = S.cut_error, alarm_why = S.alarm_why,
                 loose = S.loose, near = near('on'), near_error = S.near_error, wake = near('wake', 'on'), wake_error = S.wake_error, coming = near('coming', 'on'), coming_error = S.coming_error}
    local ok, mine = pcall(function() return reqscript('ai-society').ai_alarm_mine() end)
    if ok and mine then out.alarm = S.alarm end
    local okg, g = pcall(function() return reqscript('ai-mood-guard').report(S) end)
    if okg then out.guard, out.guard_error = g, S.guard_error end
    return out
end

function set(v) state().off = v == false or nil end
function set_together(v) state().alone_ok = v == false or nil end

function reset() rawset(_G, KEY, fresh()) end
