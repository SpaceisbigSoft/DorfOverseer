-- ai-scenario-dry (0.119): a great beast at the SHUT gate of a fort with nothing left to eat or drink (lastout_on, the owner's rule of
-- 27 Dec: brain/planner_lastout.py). brain/scenario_dry.py judges it.
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own.
--
--   dry_gate {race, fed = ticks}
--     Every surface gate shut and everybody of ours fetched in (ai-scenario-prey alone); in that very tick one beast that walks and
--     breaks buildings, a titan of this world first, NEAR_MIN to NEAR_MAX tiles from a gate on open ground outside. For `fed` ticks
--     the stores stay as they are: nobody may go out. Then all food and drink of the fort is deleted, and what is made or brought in
--     afterwards too, until a squad is out. (Food and drink both: a fort with a well is dry by its food alone.)
--     keep = true (the scene gate_beast): the stores are never touched, phase 'kept'; the orders count from the start.
--     From there on everything is the fort's own: the alarm, the orders, the levers.
-- The record: {phase = 'kept' | 'fed' | 'emptying' | 'dry', placed_at, none_at (no food or no drink left that the AI counts), dry_at (nothing at all), removed, fed_sent, fed_out, in_at (on the fort's own floor before
--   anybody was sent), alarm, gates, sent_at, sent_alarm, opened_at, out_at, out (soldiers, the most at a time), squads (with an
--   order on it, the most at a time), ready (squads with READY fit men or more as the first was sent), stayed (their ids never sent),
--   near (tiles from a soldier outside, the least), dead_at, caged_at, gone_at (off the map)}
--@ module = true

NEAR_MIN, NEAR_MAX, BESIDE = 15, 25, 8
EDGE = 15                       -- tiles from the map's edge
BEAT, FED = 25, 1200
CHUNK = 300                     -- items deleted a look: a grown fort has thousands
READY = 3                       -- min_squad_to_fight
-- the lists the report counts as food and drink (ai-bridge-report STOCK_CATEGORIES; planner_core_fort ALL_FOOD)
LISTS = {'DRINK', 'FOOD', 'MEAT', 'FISH', 'PLANT', 'PLANT_GROWTH', 'CHEESE', 'EGG', 'FISH_RAW'}

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function flat(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
-- everything of ours on these lists, the forbidden too (the AI lets forbidden stores go); no trader's goods. `drink`: is it one?
-- `lost`: there, but not in the report's count (ai-bridge-report flags_usable), so nothing to the AI
function GAME.stores()
    local out = {}
    for _, name in ipairs(LISTS) do
        for _, it in ipairs(df.global.world.items.other[name]) do
            local f = it.flags
            if not (f.trader or f.removed or f.garbage_collect or f.in_building or f.artifact) then
                out[#out + 1] = {it = it, drink = name == 'DRINK',
                                 lost = f.forbid or f.rotten or f.dump or f.hostile or f.on_fire or f.encased or f.spider_web or f.owned or f.construction or nil}
            end
        end
    end
    return out
end
function GAME.remove(it) return try(dfhack.items.remove, it) ~= false end
function GAME.races(T) return T.untrappable() end
function GAME.quiet(id)
    for i, c in ipairs(df.global.world.raws.creatures.all) do
        if c.creature_id == id then return reqscript('ai-scenario-hurry').quiet({index = i}) end
    end
    return false
end
function GAME.standable(p) return reqscript('ai-spawn').standable(p.x, p.y, p.z, true) end
function GAME.edge(p) return reqscript('ai-last-seen').edge_distance(p.x, p.y) or 0 end
function GAME.alone(T, place) return reqscript('ai-scenario-prey').alone(T, place) end
-- the beast's tile while it is alive and loose; else nil and 'dead', 'caged' or 'gone'
function GAME.beast(id)
    local u = df.unit.find(id)
    if u and dfhack.units.isDead(u) then return nil, 'dead' end
    if u and dfhack.units.isActive(u) and (u.flags1.caged or u.flags1.chained) then return nil, 'caged' end
    if not u or not dfhack.units.isActive(u) then return nil, 'gone' end
    return {x = u.pos.x, y = u.pos.y, z = u.pos.z}
end
-- our soldiers: {squad, x, y, z, fit}
function GAME.soldiers()
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if u.military.squad_id ~= -1 then
            local hurt = u.counters.unconscious > 0 or u.health and u.health.flags.needs_healthcare
            out[#out + 1] = {squad = u.military.squad_id, x = u.pos.x, y = u.pos.y, z = u.pos.z, fit = not hurt}
        end
    end
    return out
end
-- {[squad id] = true} with a kill order on it
function GAME.ordered(id)
    local out = {}
    for _, sid in ipairs(reqscript('ai-util').fort_entity().squads) do
        for _, o in ipairs(df.squad.find(sid).orders) do
            if df.squad_order_kill_listst:is_instance(o) then
                for _, x in ipairs(o.units) do if x == id then out[sid] = true end end
            end
        end
    end
    return out
end
function GAME.begin(scene, fn, T) return reqscript('ai-scenario-scenes').begin_scene('dry_gate', scene, BEAT, fn, T) end

-- == Where, and which ==

-- the first tile r1 to r2 tiles from `e` (r2 < r1: the far end first) that fits
local function ring(e, r1, r2, fits)
    for r = r1, r2, r1 <= r2 and 1 or -1 do
        for dx = -r, r do
            for dy = -r, r, math.abs(dx) == r and 1 or 2 * r do
                for _, dz in ipairs({0, 1, -1, 2, -2}) do
                    local p = {x = e.x + dx, y = e.y + dy, z = e.z + dz}
                    if fits(p) then return p end
                end
            end
        end
    end
end

-- on the walk area of the ground under the sky right beside a gate: once it opens, the two can meet. (Not told by "another area
-- than the fort's": in the tick a bridge is up DF may not have parted the two yet)
function spot(T, list)         -- list: other places than the gates (ai-scenario-stair)
    local G, no = T.gates(), 'no way in from the surface'
    for _, e in ipairs(list or G and G.GATES and G.GATES.entrances or {}) do
        if e.kind ~= 'cavern' and e.x then
            local function sky(p) return GAME.standable(p) and T.outside(p) == true and (T.group(p) or 0) > 0 end
            local by = ring(e, 1, BESIDE, sky)
            local g = by and T.group(by)
            no = by and ('no open ground %d-%d tiles from a gate'):format(NEAR_MIN, NEAR_MAX) or 'no ground under the sky beside a gate'
            local p = by and ring(e, NEAR_MAX, NEAR_MIN, function(q) return GAME.edge(q) >= EDGE and sky(q) and T.group(q) == g end)
            if p then return p end
        end
    end
    return nil, no
end

-- one with no breath, web or fire if there is one: what is asked is whether they go, not what kills them
function race(T, want)
    if want then return want end
    local first
    for _, id in ipairs(GAME.races(T)) do
        first = first or id
        if GAME.quiet(id) then return id end
    end
    return first
end

-- == What is seen ==

-- 'shut' (every surface gate), 'open' (one at least), nil: not read
local function surface(T)
    local n, open = 0, false
    for _, r in ipairs(T.entrances() or {}) do
        if r.kind ~= 'cavern' then
            if r.shut == nil then return nil end
            n, open = n + 1, open or r.shut == false
        end
    end
    if n > 0 then return open and 'open' or 'shut' end
end

-- the fort's food and drink as the report counts them
local function counted(all)
    local food, drink = 0, 0
    for _, r in ipairs(all) do
        if not r.lost then if r.drink then drink = drink + 1 else food = food + 1 end end
    end
    return food, drink
end

local function empty(s, t)
    local all = GAME.stores()
    local food, drink = counted(all)
    if food == 0 or drink == 0 then s.none_at = s.none_at or t end      -- (the AI's own clock may run from here, thousands of items before the last)
    for i = 1, math.min(#all, CHUNK) do if GAME.remove(all[i].it) then s.removed = s.removed + 1 end end
    if #all <= CHUNK and #GAME.stores() == 0 then
        s.phase = 'dry'
        s.dry_at = s.dry_at or t
    end
end

function look(run, s)
    local t, T = GAME.now(), run.T
    s.alarm, s.gates = T.alarm_on(), surface(T)
    local at, gone = GAME.beast(run.id)
    if gone then s[gone .. '_at'] = s[gone .. '_at'] or t end
    local sq, men, n, out, by = GAME.ordered(run.id), GAME.soldiers(), 0, 0, {}
    for id in pairs(sq) do n, run.sent[id] = n + 1, true end
    for _, m in ipairs(men) do
        if m.fit then by[m.squad] = (by[m.squad] or 0) + 1 end
        if run.sent[m.squad] and T.outside(m) == true then
            out = out + 1
            if at then s.near = math.min(s.near or 999, math.max(flat(m, at), math.abs(m.z - at.z))) end
        end
    end
    if s.phase == 'fed' then
        if n > 0 and not s.fed_sent then s.fed_sent = t end
        if out > 0 and not s.fed_out then s.fed_out = t end
        if t - s.placed_at >= run.fed and not s.fed_sent then s.phase = 'emptying' end
    end
    if s.phase ~= 'fed' and s.phase ~= 'kept' and not s.out_at then empty(s, t) end      -- (one crop brought in before they are out would call them back)
    if at and not s.sent_at and not s.in_at and T.outside(at) == false then
        local ig = T.interior_group()
        if ig and ig > 0 and T.group(at) == ig then s.in_at = t end
    end
    if n > 0 and s.phase ~= 'fed' and not s.sent_at then
        s.sent_at, s.sent_alarm, run.ready = t, s.alarm, {}
        for id, k in pairs(by) do if k >= READY then run.ready[id] = true end end
    end
    if not s.sent_at then return end
    if s.gates == 'open' then s.opened_at = s.opened_at or t end
    if out > 0 then s.out_at = s.out_at or t end
    s.out, s.squads = math.max(s.out or 0, out), 0
    for _ in pairs(run.sent) do s.squads = s.squads + 1 end
    s.ready, s.stayed = 0, {}
    for id in pairs(run.ready) do
        s.ready = s.ready + 1
        if not run.sent[id] then table.insert(s.stayed, id) end
    end
    table.sort(s.stayed)
end

-- == The op ==

function stage(a, dry, T)
    local was = not dry and T.hold_result('dry_gate')           -- (set down in the tick the gates all stood shut, told now)
    if was then return was end
    local g = T.danger_about(false)
    if g then return reject('there is already a threat on the map (' .. T.plain_name(g) .. ')') end
    local G = T.gates()
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    local fed = math.tointeger(tonumber(a.fed or FED))
    if not fed or fed < 0 or fed > 12000 then return reject('dry_gate: fed is 0 to 12000 ticks') end
    local kind = race(T, a.race)
    if not kind then return reject('no creature that walks and breaks buildings in this world\'s raws') end
    local food, drink = counted(GAME.stores())
    if food == 0 or drink == 0 then return reject('the fort has no food or no drink already: that nobody goes while there is some could not be seen') end
    local any = false
    for _, m in ipairs(GAME.soldiers()) do any = any or m.fit end
    if not any then return reject('this fort has no soldier fit to fight') end
    if dry then
        local p, why = spot(T)
        return p and {ok = true, dry_run = true, race = kind, spot = p} or reject(why)
    end
    return GAME.alone(T, function()
        local p, why = spot(T)
        if not p then return reject(why) end
        local r = T.put_beast(kind, p, {near = 'gate'})
        if not r.ok then return r end
        r.what = 'dry_gate'
        local run = GAME.begin({phase = a.keep == true and 'kept' or 'fed', placed_at = GAME.now(), removed = 0, food = food, drink = drink}, look, T)
        run.id, run.fed, run.sent, run.ready = r.units[1], fed, {}, {}
        return r
    end)
end
