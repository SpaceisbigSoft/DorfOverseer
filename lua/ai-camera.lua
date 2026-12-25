-- (0.104.88, Phase 13d; 0.104.90 the second round) The camera director: the
-- game's view moves from place to place when something worth seeing happens,
-- so a player watching an unattended fort sees it without hunting for it.
--
-- What it shows, most important first: a fight (a danger near citizens), a
-- forgotten beast or invaders, a death, arrivals (a caravan, migrants, a
-- birth), a strange mood and the artifact it makes, a tantrum, a wedding, a
-- new noble, a legendary dwarf, the AI's new and finished levels, small
-- scenes (a performance, worship, a lesson, children at play, sparring);
-- with nothing new, a tour that favours the busy places: the AI's open digs,
-- the halls and pens, the busiest workshop of each kind, the farms, the gate.
-- (0.104.90) It follows a unit it shows (the mood dwarf, the caravan, the
-- migrants, the beast), puts a caption on screen, keeps a list of what it
-- showed (the Camera tab), spaces out repeats of a kind, and takes two keys:
-- Ctrl-Shift-N the next thing, Ctrl-Shift-L stay here (again to let go).
-- The keeper adds what only it knows: the plan's district names and the
-- reasons for its newest work.
--
-- It never moves while the player uses the game: the game paused, a menu
-- open, a unit or building selected, or the view moved by hand since the
-- camera last set it (then it waits a minute). It runs on its own timer
-- while an unattended keeper has checked in during the last five minutes
-- (ai-status), as the Camera rule says (on / tour only / off), at the pace
-- the Camera pace rule says (slow / normal / fast).
--
-- (0.106) The director's second version (off: the brain's switch
-- artifacts_camera_on, sent as `director`):
--   * danger and drama cut a tour or a small scene short; no shot is shorter
--     than MIN_SHOT_S, one fight is kept until it ends or another is much
--     bigger, and dangers nobody dies of give way to a look elsewhere after FIGHT_LONG_S;
--   * the line under a caption says who the dwarf is and what is at stake
--     (matters);
--   * a legendary dwarf is shown only as the fort's first in that skill, one in
--     LEGEND_GAP_S at most (a fort had 69-72 of them);
--   * the list of what it showed, the beasts slain and the artifacts' makers
--     are kept with the save.
-- Every shot is logged, whichever version runs: shots() hands them to the brain
-- (the journal's kind "camera"): when, what, why it was chosen, how long, and
-- what ended it.
--@ module = true

local U = reqscript('ai-util')      -- (13c) helpers shared by the modules

local eventful = require('plugins.eventful')

CHECK_FRAMES = 60              -- the timer: about every second or two
HOLD_S = 60                    -- the player used the game: hands off this long
KEEPER_STALE_S = 300           -- no unattended keeper this long: the camera stops
DWELL = {fight = 45, event = 25, scene = 20, tour = 20, over = 0}
DWELL_CAT = {mood = 40, caravan = 40, beast = 40, migrants = 30, tantrum = 30, artifact = 25}
PACE = {slow = 1.6, normal = 1.0, fast = 0.6}
FIGHT_RANGE = 15               -- a danger this near a citizen (and 2 levels) is a fight
FOLLOW_STEP = 8                -- a followed unit this far from the centre: the view moves
TOUR_REBUILD_S = 120
QUEUE_MAX = 20
EVENT_TTL_S = 180
CAT_GAP_S = 120                -- (0.104.90) the same kind again this soon waits (prio < 90)
SCENE_GAP_S = 300              -- a scene of the same kind at most every 5 minutes
CAPTION_S = 8                  -- the caption on screen this long after a move
HISTORY_MAX = 20
SCENE_POLL_S = 10
SLOW_POLL_S = 60               -- legendary skills and nobles
MERGE = {death = 'deaths', migrants = 'migrants', birth = 'births'}
KEYS = {skip = 'Ctrl-Shift-N', stay = 'Ctrl-Shift-L'}
KEY = 'ai-camera'
-- (0.106) the director
MIN_SHOT_S = 5                 -- no shot shorter (a live fight may cut into the tour at once)
DRAMA_PRIO, DRAMA_CUT_S = 60, 8     -- news this big ends a tour stop or a scene after this long
URGENT_PRIO = 85               -- a beast, a berserk dwarf, invaders: ends anything less
FIGHT_HOLD_S = 15              -- a fight kept this long before a much bigger one takes the view
FIGHT_LONG_S, FIGHT_REST_S = 120, 60    -- dangers shown this long and nobody dead: a look elsewhere this long
FOLLOW_GAP_S = 2               -- the view re-centred on a walker at most this often
LEGEND_GAP_S = 1800            -- a legendary dwarf at most every half an hour
LOG_MAX = 80                   -- shots kept for the brain
KEPT_MAX = 30                  -- slayers and makers kept with the save
KEEP_KEY = 'ai-overseer/camera'
STAKES = {mood = 'without what they ask for they go mad', tantrum = 'a tantrum can spread',
          berserk = 'they attack anyone near', beast = 'it comes for the fort'}

local MOODS = {Fey = true, Secretive = true, Possessed = true, Macabre = true, Fell = true}
local BAD_MOODS = {Melancholy = 'has fallen into melancholy', Raving = 'has gone stark raving mad',
                   Traumatized = 'is traumatized'}
local TOUR_ZONES = {MeetingHall = 'a meeting hall', DiningHall = 'the dining hall', Hospital = 'the hospital',
                    Pen = 'a pasture', Barracks = 'the barracks', ArcheryRange = 'the archery range',
                    Dungeon = 'the jail', Temple = 'a temple', Tavern = 'the tavern', Library = 'the library'}
-- (0.104.90) activity events worth a look, by df.activity_event_type
SCENES = {Performance = 'A performance', Worship = 'Dwarves at worship', Sparring = 'Sparring',
          SkillDemonstration = 'A demonstration of skill', TeachTopic = 'A lesson',
          DiscussTopic = 'Scholars in discussion', Play = 'Children at play', MakeBelieve = 'Children at play',
          PlayWithToy = 'A child with a toy', Reunion = 'A reunion'}
local MONTHS = {'Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena', 'Limestone', 'Sandstone',
                'Timber', 'Moonstone', 'Opal', 'Obsidian'}

local function fresh()
    return {mode = 'off', pace = 1.0, timer = nil, queue = {}, cur = nil, since = 0, set = nil, hold_until = 0,
            tour = {}, tour_built = 0, recent = {}, seen_mood = {}, shown = 0, hooked = false,
            history = {}, last_cat = {}, last_seen = {}, caption = nil, pinned = false, skip = false,
            scene_at = 0, slow_at = 0, art_n = nil, proj = nil, spouse = nil, legend = nil, nobles = nil,
            bad = {}, seen_act = {}, brain = {districts = {}, news = {}},
            run = os.time(), seq = 0, log = {}, moved_at = 0, fight_from = 0, rest_at = 0, blood_at = 0,
            taste = {}, known = nil, legend_at = -math.huge, legends_more = 0, slew = {}, made = {}, restored = false}
end
CAM = CAM or fresh()
-- (0.104.90) a reload keeps the running camera's state: add what's new to it
for k, v in pairs(fresh()) do if CAM[k] == nil then CAM[k] = v end end

dfhack.onStateChange[KEY] = function(sc)
    if sc == SC_MAP_UNLOADED then
        if CAM.timer then pcall(dfhack.timeout_active, CAM.timer, nil) end
        local brain = CAM.brain
        CAM = fresh()
        CAM.brain = brain
        pcall(function()                                     -- (0.106) hooked again by ensure()
            eventful.onUnitDeath[KEY], eventful.onUnitNewActive[KEY] = nil, nil
        end)
    end
end

local function now() return os.time() end

local function utf_of(s) return dfhack.df2utf(s) end
local function name_of(u) return U.name_of(u, utf_of, 'a dwarf') end   -- (r6) ai-util's

-- (0.104.91) the name alone: the readable name ends ", <profession>", which
-- doubled up in "X, militia captain is the new militia captain"
local function short_name(u)
    local full = name_of(u)
    local okP, prof = pcall(function() return dfhack.df2utf(dfhack.units.getProfessionName(u)) end)
    if okP and prof and prof ~= '' then
        local tail = ', ' .. prof
        if full:sub(-#tail):lower() == tail:lower() then return full:sub(1, #full - #tail) end
    end
    return (full:gsub(', [^,"]+$', ''))
end

-- (0.106) the director's second version runs, unless the brain says no
local function v2() return CAM.brain.director ~= false end

-- (0.110, 4.7) the taste (ai-camera-taste: stories to their end, people before places), when the brain says so
local function taste()
    if not v2() or CAM.brain.taste ~= true then return nil end
    local ok, t = pcall(reqscript, 'ai-camera-taste')
    return ok and t or nil
end

local HELP = {}                 -- for ai-camera-taste: filled below
local function pos_of(u)
    local x, y, z = dfhack.units.getPosition(u)
    if x then return {x = x, y = y, z = z} end
end

function game_date()
    local ok, s = pcall(function()
        local d = df.global.cur_year_tick // 1200
        return ('%d %s y%d'):format(d % 28 + 1, MONTHS[d // 28 % 12 + 1], df.global.cur_year)
    end)
    return ok and s or ''
end

-- The Camera rule (on / tour / off), and whether an unattended keeper is about.
function wanted_mode()
    local okS, S = pcall(reqscript, 'ai-overseer-settings')
    local mode, pace = 'on', 'normal'
    if okS and S and S.load_settings then
        local ok, s = pcall(S.load_settings)
        if ok and s and s.camera then mode = s.camera end
        if ok and s and PACE[s.camera_pace] then pace = s.camera_pace end
    end
    CAM.pace = PACE[pace] or 1.0
    local okT, st = pcall(reqscript, 'ai-status')
    local keeper = okT and st and st.LAST_SEEN and os.time() - st.LAST_SEEN < KEEPER_STALE_S
        and st.STATUS and st.STATUS.unattended == true
    if not keeper then return 'off', 'no unattended keeper' end
    local okH, halted = pcall(function() return st.is_halted() end)
    if okH and halted then return 'off', 'the AI is halted' end
    return mode, nil
end

-- The player is using the game: hands off for a while.
function player_busy()
    if df.global.pause_state then return 'paused' end
    local okf, default = pcall(dfhack.gui.matchFocusString, 'dwarfmode/Default', dfhack.gui.getDFViewscreen(true))
    if okf and default == false then return 'a menu is open' end
    local okU, u = pcall(dfhack.gui.getSelectedUnit, true)
    if okU and u then return 'a unit is selected' end
    local okB, b = pcall(dfhack.gui.getSelectedBuilding, true)
    if okB and b then return 'a building is selected' end
    -- (r9, audit A8 #18) only while the camera is running: CAM.set is cleared
    -- by the running camera alone, so with it off, halted or pinned since it
    -- last moved the view, any scroll of the player's read "moved by hand"
    -- for ever and the World-screen sender (start) refused every mission
    local s = (CAM.mode ~= nil and CAM.mode ~= 'off' and not CAM.pinned) and CAM.set or nil
    if s and (df.global.window_x ~= s.x or df.global.window_y ~= s.y or df.global.window_z ~= s.z) then
        return 'the view was moved by hand'
    end
    return nil
end

-- The keeper's places ------------------------------------------------------------

-- (0.104.90) From the keeper's report: the plan's districts (names and
-- elevations) and the reasons for its newest work.
function set_brain(t)
    if type(t) ~= 'table' then return end
    local d, n = {}, {}
    for _, x in ipairs(type(t.districts) == 'table' and t.districts or {}) do
        local lo, hi = tonumber(x.lo), tonumber(x.hi)
        if type(x.name) == 'string' and lo and hi then
            table.insert(d, {name = x.name:sub(1, 40), lo = lo, hi = hi})
        end
        if #d >= 12 then break end
    end
    for _, s in ipairs(type(t.news) == 'table' and t.news or {}) do
        if type(s) == 'string' then table.insert(n, s:sub(1, 100)) end
        if #n >= 6 then break end
    end
    local had = CAM.brain.taste == true
    CAM.brain = {districts = d, news = n, at = now()}
    -- (0.106) the switch, the cast (what the saga says of a dwarf) and the last shot the brain has
    if type(t.director) == 'boolean' then CAM.brain.director = t.director end
    if type(t.taste) == 'boolean' then CAM.brain.taste = t.taste end
    if had and CAM.brain.taste ~= true then pcall(function() reqscript('ai-camera-taste').leave(CAM) end) end
    CAM.brain.works = {}
    if taste() then taste().told(CAM, t, HELP) end           -- (0.111) the ruler's works: which are his, what they came to
    for id, name in pairs(type(t.works) == 'table' and t.works or {}) do
        if type(name) == 'string' then CAM.brain.works[tostring(id)] = name:sub(1, 60) end
    end
    local cast, nc = {}, 0
    for id, line in pairs(type(t.cast) == 'table' and t.cast or {}) do
        if tonumber(id) and type(line) == 'string' and line ~= '' and nc < 20 then
            cast[math.tointeger(tonumber(id))], nc = line:sub(1, 80), nc + 1
        end
    end
    CAM.brain.cast = cast
    if tonumber(t.log_run) == CAM.run and tonumber(t.log_seq) then
        while CAM.log[1] and CAM.log[1].seq <= tonumber(t.log_seq) do table.remove(CAM.log, 1) end
    end
end

-- (0.106) Why this dwarf matters: the saga's line, the office, what they slew,
-- what they made, how many they killed; two at most, nil for nobody special.
function matters(u, skip)
    if not u then return nil end
    local okc, cit = pcall(dfhack.units.isCitizen, u, true)
    if not (okc and cit) then return nil end
    local out = {}
    local function add(s) if s and s ~= '' and #out < 2 then table.insert(out, s) end end
    add((CAM.brain.cast or {})[u.id])
    if skip ~= 'noble' then
        pcall(function()
            local names = {}
            for _, p in ipairs(dfhack.units.getNoblePositions(u) or {}) do
                local n = dfhack.df2utf(p.position.name[0])
                if n ~= '' and #names < 2 then table.insert(names, n) end
            end
            if #names > 0 then add('the ' .. table.concat(names, ' and ')) end
        end)
    end
    local slew, made = CAM.slew[tostring(u.id)], CAM.made[tostring(u.id)]
    add(slew and 'slew ' .. slew)
    add(made and 'made ' .. made)
    if not slew then
        local ok, n = pcall(dfhack.units.getKillCount, u)
        if ok and type(n) == 'number' and n >= 3 then add(('%d kills'):format(n)) end
    end
    return #out > 0 and table.concat(out, ', ') or nil
end

-- (0.106) kept with the save: what it showed, the slayers, the makers
local function put_kept()
    U.site_put(KEEP_KEY, {history = CAM.history, slew = CAM.slew, made = CAM.made})
end

local function restore()
    if CAM.restored then return end
    CAM.restored = true
    local d = U.site_get(KEEP_KEY, {})
    if #CAM.history == 0 and type(d.history) == 'table' then
        for _, h in ipairs(d.history) do
            if type(h) == 'table' and h.label and h.x and h.y and h.z and #CAM.history < HISTORY_MAX then
                table.insert(CAM.history, h)
            end
        end
    end
    for _, k in ipairs({'slew', 'made'}) do
        for id, what in pairs(type(d[k]) == 'table' and d[k] or {}) do CAM[k][tostring(id)] = CAM[k][tostring(id)] or what end
    end
end

local function remember(book, id, what)
    local n = 0
    for _ in pairs(CAM[book]) do n = n + 1 end
    if n >= KEPT_MAX and not CAM[book][tostring(id)] then      -- the oldest unit goes
        local low
        for k in pairs(CAM[book]) do if not low or (tonumber(k) or 0) < tonumber(low) then low = k end end
        CAM[book][low] = nil
    end
    CAM[book][tostring(id)] = tostring(what):sub(1, 60)
    put_kept()
end

local function elev_offset()
    local ok, v = pcall(function() return reqscript('ai-builder').elevation_offset() end)
    return ok and tonumber(v) or 0
end

function district_of(z)
    local e = z + elev_offset()
    for _, d in ipairs(CAM.brain.districts or {}) do
        if e >= d.lo and e <= d.hi then return d.name end
    end
end

local function news_for(word)
    word = tostring(word or ''):lower()
    if word == '' then return nil end
    for _, s in ipairs(CAM.brain.news or {}) do
        if s:lower():find(word, 1, true) then return s end
    end
end

-- Events ------------------------------------------------------------------------

function add_event(ev)
    if not (ev and ev.x and ev.y and ev.z) then return end
    ev.at = now()
    ev.expires = ev.at + (ev.ttl or EVENT_TTL_S)
    ev.cat = ev.cat or ev.key
    for i, e in ipairs(CAM.queue) do
        -- (0.104.90) several of a kind at once become one stop
        if MERGE[ev.cat] and e.cat == ev.cat then
            e.count = (e.count or 1) + 1
            e.first_label = e.first_label or e.label
            e.label = ev.cat == 'migrants' and ('Migrants arrive: %d of them'):format(e.count)
                or ('%s and %d more %s'):format(e.first_label, e.count - 1, MERGE[ev.cat])
            e.expires = ev.expires
            return
        end
        if e.key and e.key == ev.key then CAM.queue[i] = ev; return end
    end
    table.insert(CAM.queue, ev)
    table.sort(CAM.queue, function(a, b) return a.prio > b.prio end)
    while #CAM.queue > QUEUE_MAX do table.remove(CAM.queue) end
end

HELP.pos_of, HELP.short_name, HELP.add_event, HELP.district_of = pos_of, short_name, add_event, district_of

local function is_beast(u)
    local ok, r = pcall(function()
        local f = df.global.world.raws.creatures.all[u.race].flags
        if f.CASTE_FEATURE_BEAST then return 'A forgotten beast' end
        if f.CASTE_TITAN then return 'A titan' end
        if f.CASTE_MEGABEAST then return 'A megabeast' end
    end)
    if ok and r then return r end
    local okm, m = pcall(dfhack.units.isMegabeast, u)
    return okm and m and 'A great beast' or nil
end

local function hook_events()
    if CAM.hooked then return end
    pcall(function()
        eventful.enableEvent(eventful.eventType.UNIT_DEATH, 10)
        eventful.enableEvent(eventful.eventType.UNIT_NEW_ACTIVE, 50)
    end)
    -- (0.106) nothing is noted while the camera is off (the AI halted, no keeper)
    eventful.onUnitDeath[KEY] = function(id)
        if CAM.mode == 'off' or not dfhack.isMapLoaded() then return end
        local u = df.unit.find(id)
        if not u or not dfhack.units.isCitizen(u, true) and not dfhack.units.isDanger(u) then return end
        local p = pos_of(u)
        if p then
            local who = name_of(u)
            local cit = dfhack.units.isCitizen(u, true)
            -- (0.104.100) how they died, under the caption (DF's incident)
            local okc, cause = pcall(function()
                local inc = df.incident.find(u.counters.death_id)
                return inc and df.death_type[inc.death_cause]
            end)
            local sub = okc and type(cause) == 'string' and cause:lower():gsub('_', ' ') or nil
            CAM.blood_at = now()                              -- (0.106)
            if not cit then
                pcall(function()                              -- the citizen who slew a great beast
                    if not is_beast(u) then return end
                    local k = df.unit.find(df.incident.find(u.counters.death_id).criminal)
                    if k and dfhack.units.isCitizen(k, true) then remember('slew', k.id, short_name(u)) end
                end)
            end
            add_event({x = p.x, y = p.y, z = p.z, prio = 70, kind = 'event', key = 'death' .. id, about = id,
                       cat = cit and 'death' or 'slain', great = not cit and is_beast(u) ~= nil, label = cit and ('A death: ' .. who) or ('Slain: ' .. who),
                       sub = sub})
        end
    end
    eventful.onUnitNewActive[KEY] = function(id)
        if CAM.mode == 'off' or not dfhack.isMapLoaded() then return end
        local u = df.unit.find(id)
        if not u then return end
        local p = pos_of(u)
        if not p then return end
        local U = dfhack.units
        local function is(f) local ok, v = pcall(f, u); return ok and v end
        -- (0.108.1) nobody of the fort's has seen it (an ambush, a beast in an unopened cavern):
        -- the view went to a black screen, and its caption gave the secret away
        if is(U.isHidden) then return end
        local beast = not U.isCitizen(u, true) and is_beast(u)
        if beast then
            add_event({x = p.x, y = p.y, z = p.z, prio = 85, kind = 'event', key = 'beast' .. id, cat = 'beast',
                       unit = id, label = beast .. ': ' .. name_of(u)})
        elseif is(U.isInvader) then
            add_event({x = p.x, y = p.y, z = p.z, prio = 90, kind = 'event', key = 'invaders', unit = id,
                       label = 'Invaders arrive'})
        elseif is(U.isMerchant) then
            add_event({x = p.x, y = p.y, z = p.z, prio = 60, kind = 'event', key = 'caravan', unit = id,
                       label = 'A caravan arrives', sub = 'following it to the depot'})
        elseif is(U.isDiplomat) then
            add_event({x = p.x, y = p.y, z = p.z, prio = 55, kind = 'event', key = 'diplomat', unit = id,
                       label = 'A diplomat arrives'})
        elseif U.isCitizen(u, true) and is(U.isBaby) then
            add_event({x = p.x, y = p.y, z = p.z, prio = 50, kind = 'event', key = 'birth' .. id, cat = 'birth',
                       label = 'A birth'})
        elseif U.isCitizen(u, true) then
            add_event({x = p.x, y = p.y, z = p.z, prio = 55, kind = 'event', key = 'migrants', cat = 'migrants',
                       unit = id, label = 'Migrants arrive'})
        end
    end
    CAM.hooked = true
end

-- Dangers near citizens: the fight with the most citizens about it.
function find_fight()
    local new, cur = v2(), CAM.cur
    -- (0.106) dangers shown for long with nobody dead: a look elsewhere, ended by the first death
    if new and now() - CAM.rest_at < FIGHT_REST_S and CAM.blood_at < CAM.rest_at then return nil end
    cur = new and cur and cur.kind == 'fight' and cur or nil
    local cits, kept = {}, nil
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local p = pos_of(u)
        if p then p.id = u.id; table.insert(cits, p) end
    end
    local best, bn
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not dfhack.units.isHidden(u)
                and not (u.flags1.caged or u.flags1.chained) and dfhack.units.isDanger(u)
                and not dfhack.units.isCitizen(u, true) then
            local p = pos_of(u)
            if p then
                local n = 0
                for _, c in ipairs(cits) do
                    if math.abs(c.z - p.z) <= 2 and math.max(math.abs(c.x - p.x), math.abs(c.y - p.y)) <= FIGHT_RANGE then
                        n = n + 1
                    end
                end
                if n > 0 and (not bn or n > bn) then best, bn = {u = u, p = p}, n end
                if n > 0 and cur and cur.unit == u.id then kept = {u = u, p = p, n = n} end
            end
        end
    end
    if not best then return nil end
    if kept then
        if now() - CAM.fight_from >= FIGHT_LONG_S and now() - CAM.blood_at > 60 then
            CAM.rest_at = now()
            return nil
        end
        -- the fight it shows, until it ends or another is much bigger
        if now() - CAM.since < FIGHT_HOLD_S or bn < 2 * kept.n then best, bn = kept, kept.n end
    end
    local who
    if new and best ~= kept then                  -- who stands in it: the first near dwarf of note
        for _, c in ipairs(cits) do
            if math.abs(c.z - best.p.z) <= 2 and math.max(math.abs(c.x - best.p.x), math.abs(c.y - best.p.y)) <= FIGHT_RANGE then
                local u = df.unit.find(c.id)
                local m = matters(u)
                if m then who = short_name(u) .. ' is there: ' .. m; break end
            end
        end
    end
    return {sub = who, x = best.p.x, y = best.p.y, z = best.p.z, prio = 100, kind = 'fight', key = 'fight', cat = 'fight',
            unit = best.u.id, ttl = 15, label = ('A fight: %s near %d %s'):format(name_of(best.u), bn, bn == 1 and 'dwarf' or 'dwarves')}
end

-- Strange moods (once each), tantrums and bad moods (once an episode).
function find_moods()
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local ok, m = pcall(function() return df.mood_type[u.mood] end)
        m = ok and m or nil
        if MOODS[m] and not CAM.seen_mood[u.id] then
            CAM.seen_mood[u.id] = true
            local p = pos_of(u)
            if p then
                add_event({x = p.x, y = p.y, z = p.z, prio = 65, kind = 'event', key = 'mood' .. u.id, cat = 'mood',
                           unit = u.id, label = name_of(u) .. ' is in a strange mood',
                           sub = 'following them to the workshop'})
            end
        end
        local okt, sm = pcall(function() return df.soldier_mood_type[u.counters.soldier_mood] end)
        local bad = BAD_MOODS[m] or ((okt and (sm == 'Tantrum' or sm == 'Enraged')) and 'is throwing a tantrum') or nil
        if bad and not CAM.bad[u.id] then
            CAM.bad[u.id] = true
            local p = pos_of(u)
            if p then
                add_event({x = p.x, y = p.y, z = p.z, prio = 60, kind = 'event', key = 'bad' .. u.id, cat = 'tantrum',
                           unit = u.id, label = name_of(u) .. ' ' .. bad})
            end
        elseif not bad then
            CAM.bad[u.id] = nil
        end
    end
end

-- (0.104.92) A dwarf gone insane is no longer a citizen to DFHack (isCitizen wants
-- a sane dwarf), so the loop above never saw "stark raving mad" or berserk
-- (23:18 and 00:07 on 25 Oct). Look at the fort's own active units for them.
local INSANE = {Raving = {'has gone stark raving mad', 60}, Berserk = {'has gone berserk', 88}}
function find_insane()
    local okc, civ = pcall(function() return df.global.plotinfo.civ_id end)
    local oka, all = pcall(function() return df.global.world.units.active end)
    if not oka or not all then return end
    for _, u in ipairs(all) do
        local ok, m = pcall(function() return df.mood_type[u.mood] end)
        local what = ok and INSANE[m] or nil
        if what and not CAM.bad[u.id] then
            local okd, dead = pcall(dfhack.units.isDead, u)
            local own = (okc and u.civ_id == civ)
            if not own then
                local oko, r = pcall(dfhack.units.isOwnCiv, u)
                own = oko and r
            end
            local p = own and not (okd and dead) and pos_of(u)
            if p then
                CAM.bad[u.id] = true
                add_event({x = p.x, y = p.y, z = p.z, prio = what[2], kind = 'event',
                           key = 'insane' .. u.id, cat = m == 'Berserk' and 'berserk' or 'tantrum', unit = u.id,
                           ttl = m == 'Berserk' and 60 or nil, label = short_name(u) .. ' ' .. what[1]})
            end
        end
    end
end

-- (0.104.90) What a mood made: a new artifact on the map.
function find_artifacts()
    local okn, n = pcall(function() return #df.global.world.artifacts.all end)
    if not okn then return end
    if not CAM.art_n then CAM.art_n = n return end
    for i = CAM.art_n, n - 1 do
        pcall(function()
            local a = df.global.world.artifacts.all[i]
            local item = a.item
            local x, y, z = dfhack.items.getPosition(item)
            if not x or x < 0 then return end
            local maker                                       -- (0.106)
            pcall(function()
                for _, u in ipairs(dfhack.units.getCitizens(true)) do
                    if item.maker >= 0 and u.hist_figure_id == item.maker then maker = u; break end
                end
            end)
            local okN, nm = pcall(function()
                local T = dfhack.translation or {}
                local f = T.translateName or dfhack.TranslateName
                return dfhack.df2utf(f(a.name, true))
            end)
            local okD, desc = pcall(function()
                return dfhack.df2utf(dfhack.items.getReadableDescription and dfhack.items.getReadableDescription(item)
                    or dfhack.items.getDescription(item, 0, true))
            end)
            if maker then remember('made', maker.id, (okN and nm and nm ~= '') and nm or 'an artifact') end
            local by = maker and v2() and ('by ' .. short_name(maker)) or nil
            add_event({x = x, y = y, z = z, prio = 75, kind = 'event', key = 'art' .. tostring(a.id), cat = 'artifact',
                       label = 'An artifact is made: ' .. ((okN and nm and nm ~= '') and nm or 'a masterwork'),
                       sub = okD and desc and (desc .. (by and ', ' .. by or '')) or by})
        end)
    end
    CAM.art_n = n
end

-- (0.104.90) The AI's levels: one started, one finished.
function find_levels()
    local ok, list = pcall(function() return reqscript('ai-builder').load_projects().list or {} end)
    if not ok then return end
    local first = CAM.proj == nil
    CAM.proj = CAM.proj or {}
    local phase = {}
    for _, p in ipairs(list) do phase[tostring(p.id)] = p.phase end
    local function open(id) return phase[id] ~= nil and phase[id] ~= 'done' and phase[id] ~= 'failed' and phase[id] ~= 'cancelled' end
    for _, p in ipairs(list) do
        local id, a = tostring(p.id), p.area
        local was = CAM.proj[id]
        if not first and a and a.x1 then
            local c = {x = (a.x1 + a.x2) // 2, y = (a.y1 + a.y2) // 2, z = a.z}
            local kind = tostring(p.kind or 'new')
            local work = taste() and taste().work_name(CAM, p.id)          -- (0.110) a named work, by its name
            if was == nil and (p.phase == 'dig' or p.phase == 'furnish') then
                add_event({x = c.x, y = c.y, z = c.z, prio = 45, kind = 'event', key = 'start' .. (work or id), cat = 'level',
                           label = work and ('The work on ' .. work .. ' begins') or ('The AI starts a %s level'):format(kind), sub = news_for(kind), level = id})
            elseif work and was == 'dig' and p.phase == 'furnish' then      -- (0.111) the middle of the story
                taste().dug(CAM, id, work, c, HELP)
            elseif was and was ~= 'done' and p.phase == 'done' and not (work and taste().his(CAM, id)) then
                local whole = work and taste().done_label(CAM, p.id, work, open)
                if work and not whole then goto next end
                add_event({x = c.x, y = c.y, z = c.z, prio = work and 63 or 48, kind = 'event', key = 'done' .. id, cat = 'level',
                           label = whole or ('The new %s level is finished'):format(kind), sub = news_for(kind)})
            end
        end
        ::next::
        CAM.proj[id] = p.phase
    end
end

local function first_unit(ev)
    for _, f in ipairs({function() return ev.participants.units[0] end,
                        function() return ev.participants.free_units[0] end,
                        function() return ev.unit_id end, function() return ev.unit end,
                        function() return ev.groups[0].units[0] end}) do
        local ok, v = pcall(f)
        if ok and tonumber(v) and v >= 0 then return v end
    end
end

-- (0.104.90) Small scenes: performances, worship, lessons, play, sparring.
function find_scenes()
    local ok = pcall(function()
        for _, act in ipairs(df.global.world.activities.all) do
            if not CAM.seen_act[act.id] then
                for _, ev in ipairs(act.events) do
                    local okT, t = pcall(function() return df.activity_event_type[ev:getType()] end)
                    local word = okT and SCENES[t]
                    if word then
                        local uid = first_unit(ev)
                        local u = uid and df.unit.find(uid)
                        local p = u and pos_of(u)
                        if p then
                            CAM.seen_act[act.id] = true
                            add_event({x = p.x, y = p.y, z = p.z, prio = 30, kind = 'scene', key = 'act' .. act.id,
                                       cat = 'scene_' .. t, unit = uid, ttl = 150,
                                       label = taste() and taste().scene_title(HELP, t, u, word) or word})
                            break
                        end
                    end
                end
            end
        end
    end)
    -- weddings: a citizen's spouse set where there was none
    pcall(function()
        local first = CAM.spouse == nil
        CAM.spouse = CAM.spouse or {}
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local okS, sp = pcall(function() return u.relationship_ids.Spouse end)
            sp = okS and tonumber(sp) or -1
            local was = CAM.spouse[u.id]
            if not first and sp >= 0 and (was == nil or was < 0) then
                local other = df.unit.find(sp)
                local p = pos_of(u)
                if p and other then
                    local a, b = math.min(u.id, sp), math.max(u.id, sp)
                    add_event({x = p.x, y = p.y, z = p.z, prio = 45, kind = 'event', key = ('wed%d_%d'):format(a, b),
                               cat = 'wedding', unit = u.id, label = name_of(u) .. ' and ' .. name_of(other) .. ' are married'})
                end
            end
            CAM.spouse[u.id] = sp
        end
    end)
    return ok
end

-- (0.106) A legendary dwarf worth a look: one the camera knew before (a migrant
-- comes with the skill), the fort's only one in that skill, one in LEGEND_GAP_S;
-- the others are counted and named in the next one's line.
local function find_legends()
    local first, had = CAM.known == nil, CAM.known or {}
    CAM.known, CAM.legend = {}, CAM.legend or {}
    local holders, fresh_ones = {}, {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        CAM.known[u.id] = true
        local okS, skills = pcall(function() return u.status.current_soul.skills end)
        for _, s in ipairs(okS and skills or {}) do
            if s.rating >= 15 then
                holders[s.id] = (holders[s.id] or 0) + 1
                local k = u.id .. ':' .. s.id
                if not CAM.legend[k] and not first and had[u.id] then table.insert(fresh_ones, {u = u, id = s.id}) end
                CAM.legend[k] = true
            end
        end
    end
    for _, l in ipairs(fresh_ones) do
        local p = pos_of(l.u)
        if p and holders[l.id] == 1 and now() - CAM.legend_at >= LEGEND_GAP_S then
            local okC, cap = pcall(function() return df.job_skill.attrs[l.id].caption_noun end)
            local more = CAM.legends_more
            CAM.legend_at, CAM.legends_more = now(), 0
            add_event({x = p.x, y = p.y, z = p.z, prio = 40, kind = 'event', key = 'leg' .. l.u.id .. ':' .. l.id,
                       cat = 'legend', unit = l.u.id,
                       label = ('%s is now a legendary %s'):format(short_name(l.u),
                           (okC and cap or tostring(df.job_skill[l.id])):lower()),
                       sub = 'the fort\'s first' .. (more > 0 and (' (%d other legends since the last shown)'):format(more) or '')})
        else
            CAM.legends_more = CAM.legends_more + 1
        end
    end
end

-- (0.104.90) A dwarf reaching legendary skill; a new noble in office.
function find_slow()
    if v2() then pcall(find_legends) else
    pcall(function()
        local first = CAM.legend == nil
        CAM.legend = CAM.legend or {}
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local okS, skills = pcall(function() return u.status.current_soul.skills end)
            if okS and skills then
                for _, s in ipairs(skills) do
                    if s.rating >= 15 then
                        local k = u.id .. ':' .. s.id
                        if not CAM.legend[k] then
                            CAM.legend[k] = true
                            local p = pos_of(u)
                            if not first and p then
                                local okC, cap = pcall(function() return df.job_skill.attrs[s.id].caption_noun end)
                                add_event({x = p.x, y = p.y, z = p.z, prio = 40, kind = 'event', key = 'leg' .. k,
                                           cat = 'legend', unit = u.id,
                                           label = ('%s is now a legendary %s'):format(short_name(u),
                                               (okC and cap or tostring(df.job_skill[s.id])):lower())})
                            end
                        end
                    end
                end
            end
        end
    end)
    end
    pcall(function()
        local first = CAM.nobles == nil
        CAM.nobles = CAM.nobles or {}
        local ent = U.fort_entity()
        if not ent then return end
        local names = {}
        for _, pos in ipairs(ent.positions.own) do
            local okN, n = pcall(function() return pos.name[0] end)
            names[pos.id] = okN and n ~= '' and n or nil
        end
        for _, asg in ipairs(ent.positions.assignments) do
            local okH, hf = pcall(function() return asg.histfig2 end)
            if not okH or hf == nil then okH, hf = pcall(function() return asg.histfig end) end
            hf = okH and tonumber(hf) or -1
            local was = CAM.nobles[asg.id]
            if not first and hf >= 0 and hf ~= was and names[asg.position_id] then
                local fig = df.historical_figure.find(hf)
                local u = fig and df.unit.find(fig.unit_id)
                local p = u and pos_of(u)
                if p then
                    add_event({x = p.x, y = p.y, z = p.z, prio = 45, kind = 'event', key = 'noble' .. asg.id .. '_' .. hf,
                               cat = 'noble', unit = u.id,
                               label = ('%s is the new %s'):format(short_name(u), dfhack.df2utf(names[asg.position_id]))})
                end
            end
            CAM.nobles[asg.id] = hf
        end
    end)
end

-- The tour ------------------------------------------------------------------------

local function bounds(b) return {x1 = b.x1, x2 = b.x2, y1 = b.y1, y2 = b.y2, z = b.z} end

function build_tour()
    local stops = {}
    local function add(s)
        s.x, s.y = (s.x1 + s.x2) // 2, (s.y1 + s.y2) // 2
        table.insert(stops, s)
    end
    -- the AI's open digs and new levels
    pcall(function()
        local B = reqscript('ai-builder')
        for _, p in ipairs(B.load_projects().list or {}) do
            local a = p.area
            if (p.phase == 'dig' or p.phase == 'furnish') and a and a.x1 then
                add({x1 = a.x1, x2 = a.x2, y1 = a.y1, y2 = a.y2, z = a.z, key = 'project' .. tostring(p.id),
                     label = (taste() and taste().work_name(CAM, p.id) or ('A new %s level'):format(tostring(p.kind)))
                         .. ', ' .. tostring(p.phase or 'under way')})
            end
        end
    end)
    local shops, zones_seen, farm_z = {}, {}, {}
    for _, b in ipairs(df.global.world.buildings.all) do
        local t = df.building_type[b:getType()]
        if t == 'Civzone' then
            local zt = df.civzone_type[b.type]
            local word = TOUR_ZONES[zt]
            if word and not zones_seen[zt .. b.z] then
                zones_seen[zt .. b.z] = true
                local s = bounds(b)
                local nm = tostring(b.name or '')
                s.key, s.label = 'zone' .. b.id, nm ~= '' and nm or (word:sub(1, 1):upper() .. word:sub(2))
                add(s)
            end
        elseif t == 'Workshop' or t == 'Furnace' then
            local ok, sub = pcall(function()
                return t == 'Workshop' and df.workshop_type[b:getSubtype()] or df.furnace_type[b:getSubtype()]
            end)
            sub = ok and sub or t
            -- (0.104.90) one stop for each kind; the busiest of them is shown
            local s = shops[sub]
            if not s then
                s = bounds(b)
                s.key = 'shop' .. sub
                s.label = ('The %s'):format(tostring(sub):gsub('(%l)(%u)', '%1 %2'):lower())
                s.bids = {}
                shops[sub] = s
                add(s)
            end
            if #s.bids < 12 then table.insert(s.bids, b.id) end
        elseif t == 'FarmPlot' and not farm_z[b.z] then
            farm_z[b.z] = true
            local s = bounds(b)
            s.key, s.label = 'farm' .. b.z, 'The farms'
            add(s)
        end
    end
    pcall(function()
        local G = reqscript('ai-gates').GATES
        local e = G and G.entrances and G.entrances[1]
        if e and e.x then
            add({x1 = e.x, x2 = e.x, y1 = e.y, y2 = e.y, z = e.z, key = 'gate', label = 'The main gate', always = true})
        end
    end)
    -- (0.104.93) halls of one kind on several levels all read "A meeting hall" (15 of
    -- 96 tour stops on 26 Oct looked like one hall shown over and over): name the place
    local count = {}
    for _, s in ipairs(stops) do count[s.label] = (count[s.label] or 0) + 1 end
    for _, s in ipairs(stops) do
        if count[s.label] > 1 and tostring(s.key):sub(1, 4) == 'zone' then
            local d = district_of(s.z)
            s.label = s.label .. (d and (' in ' .. d) or (', level ' .. (s.z + elev_offset())))
        end
    end
    CAM.tour, CAM.tour_built = stops, now()
    return #stops
end

-- (0.104.90) How busy a stop is now: dwarves in it, a workshop at work.
local function busy_of(s, cits)
    local n, at = 0, nil
    for _, c in ipairs(cits) do
        if c.z == s.z and c.x >= s.x1 - 3 and c.x <= s.x2 + 3 and c.y >= s.y1 - 3 and c.y <= s.y2 + 3 then n = n + 1 end
    end
    local working = false
    for _, id in ipairs(s.bids or {}) do
        local ok, b = pcall(function() return df.building.find(id) end)
        if ok and b then
            local okj, nj = pcall(function() return #b.jobs end)
            if okj and nj > 0 then
                working, at = true, {x = (b.x1 + b.x2) // 2, y = (b.y1 + b.y2) // 2, z = b.z}
                break
            end
        end
    end
    return n, working, at
end

local function next_tour_stop()
    if now() - CAM.tour_built > TOUR_REBUILD_S or #CAM.tour == 0 then build_tour() end
    if #CAM.tour == 0 then return nil end
    local cits = {}
    pcall(function()
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local p = pos_of(u)
            if p then table.insert(cits, p) end
        end
    end)
    local best, bs
    for i, s in ipairs(CAM.tour) do
        if not CAM.recent[s.key] and not (taste() and taste().too_often(CAM, {label = s.label, kind = 'tour'})) then
            local n, working, at = busy_of(s, cits)
            local seen = CAM.last_seen[s.key]
            -- (0.104.92) a crowd counts up to 4, a stop unseen up to 10 (1 a minute): the
            -- barracks, always full, had come round every few stops (24 of 95 in an hour)
            local novelty = seen and math.min(10, (now() - seen) / 60) or 10
            local score = math.min(n, 4) + (working and 3 or 0) + novelty - i * 0.001
            if n == 0 and not working and not s.always then score = score - 4 end
            if not bs or score > bs then
                bs = score
                best = {x = at and at.x or s.x, y = at and at.y or s.y, z = at and at.z or s.z, prio = 10, kind = 'tour',
                        key = s.key, cat = 'tour', label = s.label,
                        sub = (n > 0 and ('%d %s here'):format(n, n == 1 and 'dwarf' or 'dwarves')) or (working and 'at work') or nil}
            end
        end
    end
    if not best and taste() then
        local who = CAM.mode == 'on' and (taste().life(CAM, HELP) or taste().anyone(CAM, HELP))
        if who then return who end
    end
    if not best and taste() then                             -- (0.110) every stop shown often enough lately: the longest unseen
        for _, s in ipairs(CAM.tour) do
            if not best or (CAM.last_seen[s.key] or 0) < (CAM.last_seen[best.key] or 0) then
                best = {x = s.x, y = s.y, z = s.z, prio = 10, kind = 'tour', key = s.key, cat = 'tour', label = s.label}
            end
        end
        return best
    end
    if not best then
        CAM.recent = {}
        return next_tour_stop()
    end
    return best
end

-- Moving the view ----------------------------------------------------------------

local function centre_on(x, y, z)
    local ok = pcall(dfhack.gui.revealInDwarfmodeMap, xyz2pos(x, y, z), true)
    if ok then CAM.moved_at = now() end                      -- (0.106)
    if ok then CAM.set = {x = df.global.window_x, y = df.global.window_y, z = df.global.window_z} end
    return ok
end

-- (0.106) The log of shots: one opened by show(), closed by the next one (or
-- the player's hands, or the camera going off) with its length and what ended it.
local function close_shot(ended)
    local h = CAM.shot
    CAM.shot = nil
    if taste() then taste().stopped(CAM) end
    if not h then return end
    h.secs, h.ended = now() - h.t, ended
    table.insert(CAM.log, h)
    while #CAM.log > LOG_MAX do table.remove(CAM.log, 1) end
end

local function open_shot(spot, sub, why)
    close_shot(CAM.cut or ('next: ' .. tostring(spot.cat or spot.kind)))
    CAM.cut = nil
    CAM.seq = CAM.seq + 1
    CAM.shot = {seq = CAM.seq, t = now(), when = game_date(), what = spot.label, sub = sub, kind = spot.kind,
                cat = spot.cat, prio = spot.prio, why = why, unit = spot.unit or spot.about,
                x = spot.x, y = spot.y, z = spot.z}
end

-- For the brain: the shots since the last one it said it has, and the one on screen.
function shots()
    local h = CAM.shot
    return {run = CAM.run, seq = CAM.seq, director = v2(), mode = CAM.mode, queued = #CAM.queue, shots = CAM.log,
            now = h and {what = h.what, kind = h.kind, why = h.why, secs = now() - h.t} or nil}
end

function show(spot, why)
    if not centre_on(spot.x, spot.y, spot.z) then return false end
    CAM.cur, CAM.since, CAM.shown = spot, now(), CAM.shown + 1
    spot.fx, spot.fy, spot.fz = spot.x, spot.y, spot.z
    CAM.recent[spot.key or ''] = true
    CAM.last_seen[spot.key or ''] = now()
    CAM.last_cat[spot.cat or spot.key or ''] = now()
    local T = taste()
    local n = 0
    for _ in pairs(CAM.recent) do n = n + 1 end
    -- (0.104.92) a stop comes back only after half the tour has been shown (it was 4 stops)
    if n > math.max(3, math.ceil(#CAM.tour / 2)) then CAM.recent = {[spot.key or ''] = true} end
    -- the caption: the label, and what's known about it (the district, the AI's reason)
    local where = district_of(spot.z)
    local sub = spot.sub
    if where and spot.kind == 'tour' then sub = sub and (sub .. ', in ' .. where) or ('in ' .. where) end
    if v2() and spot.kind ~= 'fight' then
        -- (0.106) who they are, then what is known, then what hangs on it
        local bits = {}
        local id = spot.about or spot.unit
        local u = id and df.unit.find(id)
        for _, w in ipairs({(u and matters(u, spot.cat)) or false, sub or false, STAKES[spot.cat or ''] or false}) do
            if w then table.insert(bits, w) end
        end
        sub = #bits > 0 and table.concat(bits, '; ') or nil
    end
    open_shot(spot, sub, why or 'asked for')
    if T then T.shown(CAM, spot) end
    CAM.caption = {text = spot.label, sub = sub, at = now()}
    if spot.kind ~= 'tour' and spot.kind ~= 'life' then
        table.insert(CAM.history, 1, {date = game_date(), label = spot.label, sub = sub, kind = spot.kind,
                                      x = spot.x, y = spot.y, z = spot.z})
        while #CAM.history > HISTORY_MAX do table.remove(CAM.history) end
        put_kept()                                           -- (0.106)
    end
    return true
end

-- (0.104.90) Keep a followed unit in view: the view moves when it walks off.
local function follow()
    local cur = CAM.cur
    if not (cur and cur.unit) then return false end
    local u = df.unit.find(cur.unit)
    if not u then return false end
    local okD, dead = pcall(dfhack.units.isDead, u)
    if okD and dead then return false end
    local p = pos_of(u)
    if not p then return false end
    if v2() and now() - CAM.moved_at < FOLLOW_GAP_S then return false end
    if p.z ~= cur.fz or math.max(math.abs(p.x - cur.fx), math.abs(p.y - cur.fy)) > FOLLOW_STEP then
        if centre_on(p.x, p.y, p.z) then
            cur.fx, cur.fy, cur.fz = p.x, p.y, p.z
            return true
        end
    end
    return false
end

local function pop_event(peek)
    local t = now()
    if taste() then taste().prune(CAM) end                   -- (0.111) what is over by now is no news
    for i = #CAM.queue, 1, -1 do
        if CAM.queue[i].expires < t or CAM.queue[i].kind == 'scene' and taste() and taste().too_often(CAM, CAM.queue[i]) then
            table.remove(CAM.queue, i)
        end
    end
    -- (0.104.90) the same kind again too soon waits its turn (urgent ones never)
    for i, e in ipairs(CAM.queue) do
        local last = CAM.last_cat[e.cat or e.key or '']
        local gap = (e.kind == 'scene') and SCENE_GAP_S or CAT_GAP_S
        if e.prio >= 90 or not last or t - last >= gap then
            if peek then return e end
            return table.remove(CAM.queue, i)
        end
    end
    return nil
end

local function dwell_of(spot)
    local base = taste() and taste().dwell(CAM, spot) or DWELL_CAT[spot.cat or ''] or DWELL[spot.kind] or DWELL.tour
    return base * (spot.kind == 'fight' and 1 or CAM.pace)
end

-- (0.106) A fight on the map: into view at once from the tour, never within
-- MIN_SHOT_S of other news; the same fight is followed, not shown anew.
function fight_step(f, cur)
    local same = cur and cur.kind == 'fight' and cur.unit == f.unit
    if same then
        cur.label = f.label
        if CAM.shot then CAM.shot.what = f.label end
        if (cur.fz ~= f.z or math.max(math.abs(cur.fx - f.x), math.abs(cur.fy - f.y)) > FOLLOW_STEP)
                and now() - CAM.moved_at >= FOLLOW_GAP_S and centre_on(f.x, f.y, f.z) then
            cur.fx, cur.fy, cur.fz = f.x, f.y, f.z
        end
        return 'fight'
    end
    if cur and cur.kind ~= 'tour' and cur.kind ~= 'life' and now() - CAM.since < (taste() and taste().least(CAM, cur) or MIN_SHOT_S) then
        return 'dwell'
    end
    if taste() then taste().cut(CAM, cur, HELP) end
    if not (cur and cur.kind == 'fight') then CAM.fight_from = now() end
    CAM.cut = CAM.cut or (cur and cur.kind == 'fight' and 'the fight moved on' or 'cut short by: fight')
    show(f, 'a danger near citizens comes first')
    return 'fight'
end

-- One step: what to show now, if anything.
function step()
    local mode, why = wanted_mode()
    CAM.mode, CAM.why = mode, why
    if mode == 'off' then                                    -- (r9) the view is the player's again
        close_shot('off: ' .. tostring(why or 'the Camera rule'))
        CAM.set = nil
        return 'off'
    end
    if not dfhack.isMapLoaded() then return 'no map' end
    if CAM.pinned then CAM.why = 'staying here (' .. KEYS.stay .. ' to let go)' return 'pinned' end
    local busy = player_busy()
    if busy then
        if taste() and CAM.shot then taste().cut(CAM, CAM.cur, HELP) end      -- (0.111) (the AI's own World screen is a menu too)
        close_shot('the player: ' .. busy)
        CAM.hold_until, CAM.set, CAM.why = now() + HOLD_S, nil, busy
        return 'held'
    end
    if CAM.skip then
        CAM.skip, CAM.hold_until = false, 0
        if CAM.cur then CAM.since = -math.huge end
    end
    if now() < CAM.hold_until then return 'held' end
    CAM.why = nil
    if mode == 'on' then
        local f = find_fight()
        if f then
            CAM.fight_seen = now()
            local cur = CAM.cur
            if v2() then return fight_step(f, cur) end
            -- a fight interrupts anything else; the camera follows it as it moves
            if not cur or cur.kind ~= 'fight' or math.max(math.abs(cur.x - f.x), math.abs(cur.y - f.y)) > FOLLOW_STEP
                    or cur.z ~= f.z then
                show(f, 'a fight')
            else
                cur.label = f.label
            end
            return 'fight'
        end
        -- the fight over: a few seconds on the spot, then on
        if CAM.cur and CAM.cur.kind == 'fight' then
            if now() - (CAM.fight_seen or 0) < 10 then return 'fight' end
            CAM.cur.kind = 'over'
        end
        if now() - (CAM.mood_at or 0) >= 5 then
            CAM.mood_at = now()
            find_moods()
            pcall(find_insane)
            find_artifacts()
        end
        if now() - CAM.scene_at >= SCENE_POLL_S then
            CAM.scene_at = now()
            find_scenes()
            find_levels()
            if taste() then taste().stories(CAM, HELP) end
        end
        if now() - CAM.slow_at >= SLOW_POLL_S then
            CAM.slow_at = now()
            find_slow()
        end
    end
    local cur = CAM.cur
    local top = mode == 'on' and CAM.queue[1] or nil
    local due = not cur or now() - CAM.since >= dwell_of(cur)
    if v2() then                                             -- (0.106) danger and drama first
        top = mode == 'on' and pop_event(true) or nil
        local on = cur and now() - CAM.since or math.huge
        if top and on < math.huge and on >= MIN_SHOT_S and (top.prio >= URGENT_PRIO and (cur.prio or 0) < URGENT_PRIO
                or top.prio >= DRAMA_PRIO and on >= DRAMA_CUT_S
                    and (cur.kind == 'tour' or cur.kind == 'life' or cur.kind == 'scene' or cur.kind == 'over')) then
            due = true
            local over = taste() and cur.kind == 'over'      -- (0.111) a fight that ended was not cut short
            if taste() and not over then taste().cut(CAM, cur, HELP) end
            CAM.cut = CAM.cut or (over and 'the fight was over' or 'cut short by: ' .. tostring(top.cat))
        end
    elseif top and top.prio >= 90 and (not cur or (cur.prio or 0) < 90) then due = true end
    if not due then
        if follow() then return 'follow' end
        return 'dwell'
    end
    local waiting = #CAM.queue
    local ev = mode == 'on' and pop_event() or nil
    local spot = ev or mode == 'on' and taste() and taste().between(CAM, HELP) or next_tour_stop()
    if spot then
        show(spot, ev and ('the biggest news waiting (%d of %d, %d s old)'):format(ev.prio or 0, waiting,
                math.max(0, now() - (ev.at or now()))) or spot.kind == 'life' and 'nothing new: a life in the fort' or 'nothing new: the tour')
        return 'moved'
    end
    return 'nothing to show'
end

local function tick()
    CAM.timer = nil
    -- (0.108.1) at most one look a second: frames pass three times as fast at a cap of 300
    -- (ai-feat-fps), and each look goes over the settings, the dwarves and the units
    if now() ~= CAM.looked_at then
        CAM.looked_at = now()
        local ok, r = pcall(step)
        CAM.error = (not ok) and tostring(r):sub(1, 160) or nil   -- (0.104.90) cleared once a step works
    end
    if CAM.mode ~= 'off' then
        CAM.tick_ref = tick
        CAM.timer = dfhack.timeout(CHECK_FRAMES, 'frames', tick)
    end
end

-- (0.104.90) The two keys, bound once a game session.
KEYS_BOUND = KEYS_BOUND or false
local function bind_keys()
    if KEYS_BOUND then return end
    local ok = pcall(function()
        dfhack.run_command_silent('keybinding', 'set', KEYS.skip .. '@dwarfmode/Default', 'ai-camera skip')
        dfhack.run_command_silent('keybinding', 'set', KEYS.stay .. '@dwarfmode/Default', 'ai-camera stay')
    end)
    KEYS_BOUND = ok
end

-- Started (if it isn't running) each time the keeper reports to the panel.
function ensure()
    local mode = wanted_mode()
    CAM.mode = mode
    if mode == 'off' then return false end
    restore()                                                -- (0.106)
    hook_events()
    bind_keys()
    -- (0.104.90) a reloaded module: stop the old file's timer loop, start this one's
    if CAM.timer and CAM.tick_ref ~= tick then
        pcall(dfhack.timeout_active, CAM.timer, nil)
        CAM.timer, CAM.error = nil, nil
    end
    if not CAM.timer or not dfhack.timeout_active(CAM.timer) then
        CAM.tick_ref = tick
        CAM.timer = dfhack.timeout(CHECK_FRAMES, 'frames', tick)
    end
    return true
end

-- The player's controls (the keys, the panel's buttons, the Camera tab).
function skip()
    CAM.pinned, CAM.skip, CAM.hold_until, CAM.set = false, true, 0, nil
    CAM.cut = 'the player: next'                             -- (0.106) said in the log: what was skipped...
    return 'next'
end

function stay(on)
    if on == nil then on = not CAM.pinned end
    CAM.pinned = on and true or false
    if CAM.pinned and CAM.shot then CAM.shot.stayed = true end   -- ...and what was stayed on
    if not CAM.pinned then CAM.since = now(); CAM.set = nil; CAM.hold_until = 0 end
    return CAM.pinned and 'staying' or 'moving on'
end

-- Back to something it showed (the Camera tab): there, and it stays.
function go(i)
    local h = CAM.history[tonumber(i) or 0]
    if not h then return false end
    if centre_on(h.x, h.y, h.z) then
        CAM.pinned = true
        CAM.caption = {text = h.label, sub = 'from ' .. h.date, at = now()}
        return true
    end
    return false
end

function status()
    local c = CAM.cur
    local cap = CAM.caption
    if cap and now() - cap.at > CAPTION_S then cap = nil end
    return {mode = CAM.mode, showing = c and c.label or nil, kind = c and c.kind or nil,
            since = c and (now() - CAM.since) or nil, held = CAM.why, queued = #CAM.queue,
            tour_stops = #CAM.tour, shown = CAM.shown, error = CAM.error, pinned = CAM.pinned,
            caption = cap, history = CAM.history, keys = KEYS}
end

-- ai-camera skip | stay | status | history | go <n>
if dfhack_flags and not dfhack_flags.module then
    local args = {...}
    local cmd = args[1] or 'status'
    if cmd == 'skip' then skip() print('Camera: on to the next thing')
    elseif cmd == 'stay' then print('Camera: ' .. stay())
    elseif cmd == 'go' then print(go(args[2]) and 'Camera: back there' or 'Camera: no such entry')
    elseif cmd == 'history' then
        for i, h in ipairs(CAM.history) do print(('%2d. %s  %s'):format(i, h.date, h.label)) end
    else
        local s = status()
        print(('Camera: %s; showing %s%s'):format(s.mode, tostring(s.showing), s.held and (' (' .. s.held .. ')') or ''))
    end
end
