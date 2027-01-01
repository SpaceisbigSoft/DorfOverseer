-- ai-watches (0.114): every look the game's side takes by itself, on one list, and what each costs.
--
-- Some forty timers look at the fort between the brain's calls. Only one of them (the arrivals watch) ever told its
-- cost: 1.2 to 3.0 ms a look with 90 to 105 dwarves (nights of 24 and 25 Dec), some 20 s a game year; the longest 284 ms.
-- The others' cost was not known, and most kept an error where nobody reads it.
--
--   dfhack.ai_watched(f, name)   as pcall(f), and: its time, its errors (each told once), and for the length of the look
--       one reading for all who ask the same (ai-util look_memo: the dangers in sight, the killer birds), and each script
--       looked up on the disk once (as a bridge command does it: ai-bridge-features with_kept_scripts). Looks that fall
--       on the same game tick share them.
--       A watch calls it so, and is a plain pcall where this file is not loaded:
--           local ok, more = (dfhack.ai_watched or pcall)(function() return look() end, 'its name')
--       (always a function of its own: pcall hands the name on as an argument)
--   report()   {looks, ms, days, top = {{name, n, avg, max}}, failing = {{name, n, error, at}}}
--
-- LIST: each file that starts a timer. timers = how many lines of it start one (tests/test_114_timers_list.py counts
-- them, so that a new one is written here too). every: game ticks between looks. reads: what it walks.
-- ends: what stops it, besides the map unloading (DFHack drops every 'ticks' timer then). bench: only in a test fort.
-- away: with the overseer silent. 'ends' = its orders have a term of their own, 'on' = it guards lives, and goes on.
--@module = true

local U = reqscript('ai-util')

LIST = {
    -- (0.114) merged with the lanes beside this one
    {file = 'ai-store-watch', timers = 2, name = {'stores'}, every = '50, and 1 while an ordered load is in hand', reads = 'the refuge\'s and cells\' piles, ordered loads', acts = 'a free hauler to a load ordered for the refuge', away = 'on', ends = 'no pile to watch'},
    {file = 'ai-tree-stair', timers = 1, name = {'tree_stair'}, every = 100, reads = 'its own stairs', acts = 'takes its stair down', away = 'on', ends = 'no stair kept'},
    -- the gates
    {file = 'ai-gates-watch-look', timers = 5, name = {'gates', 'gates_reopen'}, every = 100, reads = 'units, citizens twice', acts = 'gates', away = 'on', ends = 'disarmed'},
    {file = 'ai-gates-links', timers = 3, name = {'gate_links'}, every = 100, reads = 'levers', acts = 'gates', away = 'on', ends = 'no link job left'},
    {file = 'ai-gates-save', timers = 3, name = {'let_in', 'trees_marked'}, every = 100, reads = 'units', acts = 'gates; a tree\'s mark', away = 'on', ends = 'nothing shut; no tree marked'},
    {file = 'ai-gates-stuck', timers = 2, every = 601, reads = 'once', acts = 'the shelter', away = 'ends', ends = 'one look'},
    {file = 'ai-feat-gates', timers = 2, name = {'gates_wait'}, every = '5 to 100', reads = 'units', acts = 'gates', away = 'on', ends = 'the wait or pulse over'},
    {file = 'ai-gate-race', timers = 5, name = {'gate_race'}, every = '10 or 50, one for each open gate', reads = 'units, citizens', acts = 'gates', away = 'on', ends = 'the gate shut'},
    {file = 'ai-apron-canopy', timers = 1, every = 20, reads = 'the owned tree, alarm and wagon clearance', acts = 'withdraws the felling mark or job', away = 'on', ends = 'no owned cut pending'},
    {file = 'ai-dry-front', timers = 1, every = 50, reads = 'the owned paving, alarm and approach', acts = 'pauses an unstarted floor or checks completion', away = 'on', ends = 'no paving job pending'},
    {file = 'ai-ready-bolts', timers = 1, every = 50, reads = 'alarm, covered stock and the loader route', acts = 'offers or withdraws a bolt haul', away = 'on', ends = 'no pile or haul to maintain'},
    {file = 'ai-lure-gate', timers = 1, name = {'lure_gate'}, every = 25, reads = 'the beast, units, the traps of one way in', acts = 'the gate it opened over the traps, shut', away = 'ends', ends = 'the gate shut again; its term'},
    {file = 'ai-span-safe', timers = 2, name = {'span_safe'}, every = 5, reads = 'its bridges, units', acts = 'a dwarf\'s pull taken off; a gate kept down for one of ours asked again', away = 'on', ends = 'the bridge has moved, no pull waiting; nobody wants it shut'},
    {file = 'ai-stair-wall', timers = 1, name = {'stair_wall'}, every = 50, reads = 'the old stair, its plan, enemies', acts = 'a plan put down or taken off; its hatch shut', away = 'on', ends = 'the stair closed or given up, and its hatch as it should be'},
    {file = 'ai-threats-seal', timers = 2, name = {'cavern_seal'}, every = 50, reads = 'the caverns\' great beasts', acts = 'cavern doors', away = 'on', ends = 'the plan stale or gone'},
    {file = 'ai-cavern-way', timers = 2, name = {'cavern_way'}, every = 100, reads = 'units', acts = 'its hatch and bridge', away = 'on', ends = 'the way shut'},
    {file = 'ai-choke', timers = 2, name = {'cavern_gallery'}, every = 100, reads = 'units near the way', acts = 'its hatch', away = 'on', ends = 'its hatch shut'},
    {file = 'ai-defence-works', timers = 1, name = {'refuge_bridges'}, every = '25, 200 when calm', reads = 'units', acts = 'the refuge\'s and the line\'s bridge', away = 'on', ends = 'no such work'},
    {file = 'ai-inner-watch', timers = 1, name = {'inner_bridges'}, every = '25, 50 when calm', reads = 'the dangers in sight; units and a walk map while one is about', acts = 'the bridges inside the fort', away = 'on', ends = 'no such bridge stands'},
    {file = 'ai-defence-breach', timers = 2, name = {'breach'}, every = '100, 600 when calm', reads = 'units', acts = 'a map of the ways in; one wall', away = 'on', ends = 'never'},
    {file = 'ai-bolt-store', timers = 1, name = {'bolt_store'}, every = '100, its stacks every 1200 (100 in a siege)', reads = 'the dangers in sight; free ammo, squads', acts = 'which stacks no squad may claim', away = 'on', ends = 'no store wanted'},
    {file = 'ai-thrower-fire', timers = 1, name = {'thrower_fire'}, every = 50, reads = 'surface gates, units, engine jobs and the shelter', acts = 'engine actions and temporary shelter tiles', away = 'on', ends = 'no seen invader or switched off'},
    {file = 'ai-feat-depot', timers = 1, name = {'depot_passage'}, every = 100, reads = 'its own pieces', acts = 'its door and bridge', away = 'on', ends = 'no passage'},
    -- people and soldiers
    {file = 'ai-feat-safety', timers = 1, name = {'insane_orders', 'mad', 'berserk'}, every = '25, 3 while one is judged', reads = 'units; squads', acts = 'kill orders; the squads sent at a berserk dwarf', away = 'on', ends = 'never'},
    {file = 'ai-fights', timers = 2, name = {'brawls'}, every = 10, reads = 'units, activities', acts = 'brawls taken apart', away = 'on', ends = 'switched off'},
    {file = 'ai-feat-arrivals', timers = 3, name = {'arrivals'}, every = 50, reads = 'units when the list changed, else every 1000; citizens', acts = 'the alarm, gates, jobs outside', away = 'ends', ends = 'switched off'},
    {file = 'ai-feat-muster', timers = 2, name = {'muster_stay'}, every = 100, reads = 'the soldiers told to stay', acts = 'their own stay orders', away = 'ends', ends = 'no stay left; 7 days'},
    {file = 'ai-muster-call', timers = 1, name = {'muster_call'}, every = 50, reads = 'units; soldiers', acts = 'its own orders to those outside', away = 'ends', ends = 'no danger; 3 days'},
    {file = 'ai-muster-march', timers = 1, name = {'muster_march'}, every = 25, reads = 'its soldiers and their enemies', acts = 'its own orders', away = 'ends', ends = 'no party; 3 days; an error'},
    {file = 'ai-gate-soldier', timers = 1, name = {'gate_soldier'}, every = 50, reads = 'the soldiers called to a gate; units', acts = 'its own orders to them', away = 'ends', ends = 'nobody called'},
    {file = 'ai-past-beast', timers = 1, name = {'past_beast'}, every = 100, reads = 'the squads called in; units', acts = 'its own orders to the unarmed', away = 'on', ends = 'no squad called in'},
    {file = 'ai-gear-far', timers = 1, name = {'gear_far', 'rescue_out'}, every = 200, reads = 'units twice; the gear of the soldiers', acts = 'gear forbidden and let go; the wounded outside', away = 'on', ends = 'calm for a day'},
    {file = 'ai-feat-lone_builder', timers = 1, name = {'lone_builder'}, every = 50, reads = 'units', acts = 'one dwarf\'s burrow', away = 'ends', ends = 'built; a danger; 2 days'},
    {file = 'ai-lurkers', timers = 1, name = {'sent_away'}, every = 10, reads = 'those sent away, by id', acts = 'them', away = 'ends', ends = 'gone; 1 to 3 days'},
    {file = 'ai-feat-weres', timers = 2, name = {'moon_cells'}, every = 100, reads = 'citizens; units near the full moon', acts = 'the cursed and their cells', away = 'on', ends = 'never'},
    {file = 'ai-feat-farms', timers = 1, name = {'full_hands', 'full_hands_told', 'brews', 'magma_orders'}, every = 50, reads = 'citizens; workshops, piles while a brew waits', acts = 'a job that cannot end', away = 'on', ends = 'never'},
    {file = 'ai-last-seen', timers = 1, name = {'last_seen'}, every = 10, reads = 'those followed, by id', acts = 'nothing', away = 'on', ends = 'each dead or gone'},
    -- water
    {file = 'ai-well-safety', timers = 3, name = {'well_digs'}, every = 50, reads = 'citizens', acts = 'digs under somebody\'s feet', away = 'on', ends = 'no cavern well'},
    {file = 'ai-far-rescue', timers = 2, name = {'far_rescue'}, every = '10 or 50', reads = 'the rescue\'s stair and doors, dangers', acts = 'digs, locks, walls the way to somebody lost in a cavern', away = 'on', ends = 'no such rescue'},
    {file = 'ai-builder-wells-watch', timers = 3, name = {'well_hatches'}, every = 100, reads = 'units', acts = 'the shafts\' hatches', away = 'on', ends = 'no well'},
    {file = 'ai-shaft-reach', timers = 3, name = {'well_hatches_close'}, every = '10; a spell also every 10 frames', reads = 'the great beasts, by id', acts = 'the shafts\' hatches, shut only', away = 'on', ends = 'no hatch open'},
    {file = 'ai-cistern-swim', timers = 2, name = {'cistern_swim'}, every = 100, reads = 'units; water while a swimmer is near', acts = 'an ordinary cistern\'s floodgate', away = 'on', ends = 'its gate shut, not by this look'},
    {file = 'ai-lake-cistern', timers = 2, name = {'lake_gate'}, every = 100, reads = 'units near the lake', acts = 'its floodgate', away = 'on', ends = 'its gate shut'},
    {file = 'ai-waterworks-brook', timers = 2, name = {'waterworks'}, every = '10, 50 or 100', reads = 'its own tiles; citizens', acts = 'its floodgate, pumps', away = 'on', ends = 'nothing left to watch'},
    {file = 'ai-waterworks-mist-work', timers = 2, name = {'mist'}, every = 25, reads = 'its own tiles; citizens', acts = 'its floodgates', away = 'on', ends = 'shut or retired'},
    {file = 'ai-drop', timers = 2, name = {'drop'}, every = '5 with a beast near, else 50', reads = 'units', acts = 'its pit, hatch and door', away = 'on', ends = 'disarmed'},
    {file = 'ai-ambush', timers = 2, name = {'ambush'}, every = '5 with a beast near, else 100', reads = 'units', acts = 'its lever', away = 'ends', ends = 'disarmed'},
    -- the machine itself
    {file = 'ai-status', timers = 4, name = {'overseer_away', 'deadman'}, every = 100, reads = 'nothing', acts = 'the alarm, burrows, the pause', away = 'on', ends = 'never'},
    {file = 'ai-feat-stairs', timers = 2, name = {'stairs'}, every = 100, reads = 'citizens', acts = 'nothing', away = 'on', ends = 'never'},
    {file = 'ai-feat-fps', timers = 2, name = {'speed_cap'}, every = 100, reads = 'units', acts = 'the frame cap', away = 'ends', ends = 'the cap low again'},
    {file = 'ai-camera', timers = 2, every = 'frames; one look a second', reads = 'units, reports', acts = 'the view', away = 'on', ends = 'switched off'},
    {file = 'ai-bridge', timers = 1, every = 'once', reads = 'nothing', acts = 'the pause', away = 'ends', ends = 'one look'},
    {file = 'ai-bridge-features', timers = 2, name = {'ensure'}, every = '300 frames', reads = 'see ENSURE', acts = 'see ENSURE', away = 'on', ends = 'never'},
    {file = 'ai-slices', timers = 2, every = '1 frame', reads = 'a search under way', acts = 'nothing', away = 'ends', ends = 'the search over'},
    -- once, or some frames after an action
    {file = 'ai-builder-stairsite', timers = 2, every = '1 frame', reads = 'a site', acts = 'nothing', away = 'ends', ends = 'the site read'},
    {file = 'ai-mission-send-steps', timers = 1, every = 'once', reads = 'nothing', acts = 'the World screen', away = 'ends', ends = 'one look'},
    {file = 'ai-mission-send-run', timers = 1, every = 'frames', reads = 'nothing', acts = 'the World screen', away = 'ends', ends = 'the steps done'},
    {file = 'ai-trade-choose', timers = 1, every = 'once', reads = 'nothing', acts = 'nothing', away = 'ends', ends = 'one look'},
    {file = 'ai-trade-screen', timers = 3, every = 'once', reads = 'nothing', acts = 'the trade screen', away = 'ends', ends = 'one look'},
    {file = 'ai-title', timers = 3, every = 'frames', reads = 'nothing', acts = 'the title screen', away = 'ends', ends = 'the fort loaded'},
    {file = 'ai-meeting-open', timers = 1, every = 'once', reads = 'nothing', acts = 'nothing', away = 'ends', ends = 'one look'},
    -- a test fort's
    {file = 'ai-bait', timers = 1, every = 1, bench = true}, {file = 'ai-beast-stay', timers = 1, every = 10, bench = true},
    {file = 'ai-feat-scenario', timers = 2, every = 20, bench = true}, {file = 'ai-scenario-dangers', timers = 2, every = 50, bench = true},
    {file = 'ai-scenario-how', timers = 2, every = 10, bench = true}, {file = 'ai-scenario-works', timers = 2, every = 50, bench = true},
    {file = 'ai-scenario-siege', timers = 2, every = 100, bench = true}, {file = 'ai-scenario-orders', timers = 2, every = 50, bench = true},
    {file = 'ai-scenario-people', timers = 3, every = 10, bench = true}, {file = 'ai-scenario-scenes', timers = 3, every = 25, bench = true},
    {file = 'ai-scenario-prey', timers = 2, every = 5, bench = true},
    {file = 'ai-scenario-pr5', timers = 2, every = 25, bench = true},
    {file = 'ai-scenario-probe-services', timers = 2, every = 25, bench = true},
}

-- The features looked after every 300 frames (ai-bridge-features features_dog_beat), with nobody at the wheel too:
-- what ends what they hold.
ENSURE = {
    decor = 'a pending shop of the working halls: held a day at most, an alarm aside',
    bench_crew = 'halted, or the overseer away: all back', dig_crew = 'halted, or the overseer away: all back',
    built = 'reads what is owed', defence = 'starts refuge_bridges, breach, thrower_fire and bolt_store', depot = 'starts depot_passage',
    donow = 'each mark has a term', finished = 'its marks have a term (ai-build-hours)', freetime = 'halted, or not asked for 7 days', gear = 'starts gear_far',
    health = 'a mood\'s workshop', inner_bridge = 'starts inner_bridges', lone_builder = 'starts lone_builder', marks = 'once a day',
    reuse = 'a few rooms at a time', ['ruler-stance'] = 'its orders have a term', showhalls = 'its own list', showpieces = 'its own list',
    ore_monument = 'reconciles its saved vein against live tiles', stages = 'one pass a load over the records and the marks',
    stairs = 'starts its look at the stairs',
    stores = 'old bin piles\' links off, once a fort', water = 'starts its watches', weres = 'starts moon_cells',
    water_safe = 'checks one standing water work at a time and shuts it if unsafe',
}

-- == One look ==

STATS = STATS or {}                 -- name -> {n, ms, max, fails, row = fails without a success between, error, at}
SINCE = SINCE                       -- the tick of the first look counted
TOLD = TOLD or {}                   -- 'name: error' -> true
TOP, TOLD_MAX = 6, 60
local DEPTH, LAST = 0, nil

local function tick()
    local ok, t = pcall(U.abs_tick)
    return ok and type(t) == 'number' and t or nil
end

-- the look-ups of scripts kept for one look; what puts the real one back, or nil
-- (0.118 speed) and for KEEP_S real seconds: some 250 looks a game day each asked the disk anew for every script they use
-- (findScript and two file dates each). All are let go together, so a new version is taken up as a whole; a script loaded
-- anew keeps its table (dfhack.lua run_script_with_env), so what is kept here is never an old one's.
KEEP_S = 2
local KEPT = {by = {}}
local function keep_scripts(c)
    local G = dfhack.BASE_G or _G
    local real, old = rawget(G, 'reqscript'), dfhack.reqscript
    if U.SPEED_ON ~= true or type(real) ~= 'function' then return nil end
    local s = os.clock()
    if KEPT.real ~= real or s < KEPT.at or s - KEPT.at >= KEEP_S then KEPT = {real = real, at = s, by = {}} end
    local kept = KEPT.by
    local function quick(name)
        if U.LOOKING ~= c then return real(name) end          -- (kept past the look by somebody: the real one)
        local e = kept[name]
        if not e then e = real(name); kept[name] = e end
        return e
    end
    G.reqscript, dfhack.reqscript = quick, quick
    return function() G.reqscript, dfhack.reqscript = real, old end
end

-- The looks of one tick come one after the other with the game standing still, and share what they read. A command of
-- the bridge that starts a look comes at any time and may have changed the fort itself: more than 20 ms later, or with
-- the game paused, all is read anew.
local function reading(now)
    local c = LAST
    local okp, paused = pcall(function() return df.global.pause_state end)
    if c and now and c.tick == now and okp and paused == false and os.clock() - c.clock < 0.02 then return c end
    return {tick = now, memo = {}}
end

local function tell(name, r, err)
    r.fails, r.row, r.error, r.at = r.fails + 1, r.row + 1, tostring(err):sub(1, 200), tick()
    local key = name .. ': ' .. r.error:gsub('%d+', '#')
    if TOLD[key] then return end
    local n = 0
    for _ in pairs(TOLD) do n = n + 1 end
    if n >= TOLD_MAX then TOLD = {} end
    TOLD[key] = true
    pcall(function() dfhack.printerr(('AI Overseer: the watch "%s" failed: %s (told once)'):format(name, r.error)) end)
end

function run(f, name)
    local r = STATS[name]
    if not r then r = {n = 0, ms = 0, max = 0, fails = 0, row = 0}; STATS[name] = r end
    local c, back
    if DEPTH == 0 and U.LOOKING == nil then
        local now = tick()
        SINCE = SINCE or now
        c = reading(now)
        U.LOOKING = c
        local okk, b = pcall(keep_scripts, c)
        back = okk and b or nil
    end
    DEPTH = DEPTH + 1
    local t0 = os.clock()
    local res = table.pack(pcall(f))
    local ms = (os.clock() - t0) * 1000
    DEPTH = DEPTH - 1
    if back then back() end
    if c then
        U.LOOKING, LAST = nil, c
        c.clock = os.clock()
    end
    r.n, r.ms, r.max = r.n + 1, r.ms + ms, math.max(r.max, ms)
    if res[1] then r.row = 0 else tell(name, r, res[2]) end
    return table.unpack(res, 1, res.n)
end

function clear()
    STATS, TOLD, SINCE, LAST, DEPTH, U.LOOKING, KEPT = {}, {}, nil, nil, 0, nil, {by = {}}
end

local function round(v) return math.floor(v * 100 + 0.5) / 100 end

-- failing: those whose last look failed, or that failed within the last day
function report()
    local now, rows, looks, ms, failing = tick(), {}, 0, 0, {}
    for name, r in pairs(STATS) do
        looks, ms = looks + r.n, ms + r.ms
        table.insert(rows, {name = name, n = r.n, ms = round(r.ms), avg = round(r.ms / r.n), max = round(r.max)})
        if r.row > 0 or r.at and now and now >= r.at and now - r.at < 1200 then
            table.insert(failing, {name = name, n = r.fails, row = r.row, error = r.error, at = r.at})
        end
    end
    table.sort(rows, function(a, b) if a.ms ~= b.ms then return a.ms > b.ms end return a.name < b.name end)
    while #rows > TOP do table.remove(rows) end
    table.sort(failing, function(a, b) return a.name < b.name end)
    return {looks = looks, ms = round(ms), days = now and SINCE and now >= SINCE and round((now - SINCE) / 1200) or nil,
            top = rows, failing = failing}
end

dfhack.ai_watched = run

if dfhack.onStateChange then
    dfhack.onStateChange['ai-watches'] = function(sc)
        if sc == SC_MAP_UNLOADED then clear() end
    end
end
