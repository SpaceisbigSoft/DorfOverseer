-- ai-camera-taste (0.110, 4.7): what ai-camera shows when it has a choice.
--
-- Why: of 5,422 shots in the night of 24 December 48-63% were the tour (44-59% of the
-- time), and one title ("Dwarves at worship") 7% of a fort's shots. With the brain's
-- switch saga_camera_taste_on (sent as `taste`):
--   * a story is followed to its end: a strange mood comes back when the dwarf begins the
--     work and is stayed with until the thing is made; squads are shown setting out and
--     coming home; a thief is shown where he was seen;
--   * between the news people come before places: somebody of note, or a dwarf at a job
--     worth a look, followed for a while. The tour gets under TOUR_SHARE of the time;
--   * no title comes back more than SAME_MAX times in the last LAST_SHOTS shots, a kind of
--     small scene no more than SCENE_MAX, and a scene is named for the dwarf in it;
--   * the fort's named works carry their names.
-- Pure choice: it moves nothing itself (ai-camera does), acts on nothing in the game, and
-- each look that fails is left out.
--@ module = true

TOUR_SHARE = 0.25              -- of the last SHARE_S seconds shown
SHARE_S = 2400
LAST_SHOTS, SAME_MAX, SCENE_MAX = 100, 2, 6
LIFE_S, WORK_S = 30, 90        -- a life in the fort; a mood's work, while it lasts
STORY_POLL_S = 10
SQUAD_GAP_S = 60
PERSON_GAP_S = 900             -- one dwarf again at the soonest

local MOODS = {Fey = true, Secretive = true, Possessed = true, Macabre = true, Fell = true}
-- jobs worth a look, by df.job_type's name: what the caption says, and how much worth
JOBS = {
    DetailWall = {'engraves a wall', 5}, DetailFloor = {'engraves the floor', 4}, EngraveSlab = {'carves a memorial slab', 6},
    MakeWeapon = {'forges a weapon', 5}, MakeArmor = {'forges armour', 5}, MakeHelm = {'forges a helm', 4},
    MakeShield = {'makes a shield', 4}, MakeGloves = {'makes gauntlets', 3}, MakeShoes = {'makes footwear', 3},
    MakePants = {'makes leg armour', 3}, ConstructStatue = {'carves a statue', 5}, CutGems = {'cuts gems', 4},
    CutGlass = {'cuts glass', 4}, EncrustWithGems = {'sets gems', 5}, EncrustWithGlass = {'sets glass', 4},
    MakeCrafts = {'makes crafts', 3}, ConstructCoffin = {'makes a coffin', 5}, PrepareMeal = {'cooks a meal', 3},
    SmeltOre = {'smelts ore', 3}, WeaveCloth = {'weaves cloth', 2}, MeltMetalObject = {'melts metal down', 2},
    FellTree = {'fells a tree', 3}, Dig = {'digs', 2}, DigChannel = {'digs a channel', 3},
    ConstructBuilding = {'builds', 3}, ButcherAnimal = {'butchers a beast', 2}, Fish = {'fishes', 2}, CatchLiveFish = {'fishes', 2},
    Hunt = {'hunts', 4}, TrainAnimal = {'trains an animal', 5}, TameAnimal = {'tames an animal', 6},
    MilkCreature = {'milks an animal', 2}, ShearCreature = {'shears an animal', 2},
    Surgery = {'operates', 7}, Suture = {'stitches a wound', 6}, SetBone = {'sets a bone', 6}, DressWound = {'dresses a wound', 5},
    DiagnosePatient = {'examines a patient', 5}, GiveWater = {'brings water to the sick', 4}, GiveFood = {'feeds the sick', 4},
    RecoverWounded = {'carries the wounded', 8}, PlaceItemInTomb = {'lays the dead to rest', 7},
    PutItemOnDisplay = {'puts a treasure on display', 6}, PullLever = {'pulls a lever', 3},
}

-- (0.118) and the rest, for one shown because nobody is at work worth a look: 28 of 59 lives of the War-hold's first year
-- "goes about the day"
local PLAIN = {StoreItemInStockpile = 'carries goods to the stores', StoreItemInBarrel = 'fills a barrel', StoreItemInBin = 'fills a bin',
               StoreOwnedItem = 'puts a thing of their own away', StoreItemInLocation = 'stocks a hall', BringItemToDepot = 'carries goods to the depot',
               TradeAtDepot = 'trades at the depot', Eat = 'eats', Drink = 'has a drink', Sleep = 'sleeps', Rest = 'rests in bed', Clean = 'cleans up',
               GatherPlants = 'gathers plants', PlantSeeds = 'sows a field', HarvestPlants = 'brings in the harvest', DumpItem = 'clears rubbish away',
               PickupEquipment = 'fetches arms', SmoothWall = 'smooths a wall', SmoothFloor = 'smooths a floor', ConstructBlocks = 'cuts blocks',
               ConstructBed = 'makes a bed', ConstructDoor = 'makes a door', ConstructTable = 'makes a table', ConstructThrone = 'makes a chair',
               ConstructMechanisms = 'makes mechanisms', MakeBarrel = 'makes a barrel', MakeCharcoal = 'burns charcoal', SpinThread = 'spins thread',
               ProcessPlants = 'works plants for thread', MakeCheese = 'makes cheese', PrepareRawFish = 'cleans fish', ManageWorkOrders = 'goes over the orders',
               UpdateStockpileRecords = 'brings the books up to date', LinkBuildingToTrigger = 'links a lever', FillPond = 'fills a cistern',
               CustomReaction = 'is at a workbench', CleanSelf = 'washes', CollectSand = 'gathers sand', DestroyBuilding = 'takes a building down'}

local function now() return os.time() end
local function cap(s) return (tostring(s):gsub('^%l', string.upper)) end

-- its own part of the camera's state
local function mine(C)
    if type(C.taste) ~= 'table' then C.taste = {} end
    local T = C.taste
    for _, k in ipairs({'titles', 'spans', 'moods', 'person', 'work', 'squads', 'off', 'reports', 'works_done', 'his', 'tales'}) do
        if type(T[k]) ~= 'table' then T[k] = {} end
    end
    return T
end

-- What was shown -------------------------------------------------------------------

function shown(C, spot)
    local T, t = mine(C), now()
    local last = T.spans[#T.spans]
    if last and not last.to then last.to = t end
    table.insert(T.spans, {kind = spot.kind, from = t})
    while T.spans[1] and (T.spans[1].to or t) < t - SHARE_S do table.remove(T.spans, 1) end
    table.insert(T.titles, {label = tostring(spot.label), cat = spot.cat})
    while #T.titles > LAST_SHOTS do table.remove(T.titles, 1) end
    if spot.kind == 'life' and spot.unit then T.person[spot.unit] = t end
    if spot.topic then T.work[spot.topic] = t end
    if spot.cat == 'mood_work' and spot.unit then T.moods[spot.unit] = 'shown' end
    T.last = spot.kind
end

local OWN = {mood_work = true, squad = true, thief = true}
local function drop(C, fn)
    for i = #C.queue, 1, -1 do if fn(C.queue[i]) then table.remove(C.queue, i) end end
end

-- the brain's switch went off: nothing of this file's stays in the queue or in its counts
function leave(C)
    drop(C, function(e) return OWN[e.cat] end)
    C.taste = {}
end

-- the view was the player's, or the camera off: that time counts for nobody
function stopped(C)
    local T = mine(C)
    local last = T.spans[#T.spans]
    if last and not last.to then last.to = now() end
end

function tour_share(C)
    local tour, all, t = 0, 0, now()
    for _, s in ipairs(mine(C).spans) do
        local secs = math.max(0, (s.to or t) - math.max(s.from, t - SHARE_S))
        all = all + secs
        if s.kind == 'tour' then tour = tour + secs end
    end
    return all > 0 and tour / all or 0
end

function too_often(C, spot)
    local same, scenes = 0, 0
    for _, s in ipairs(mine(C).titles) do
        if s.label == tostring(spot.label) then same = same + 1 end
        if spot.kind == 'scene' and s.cat == spot.cat then scenes = scenes + 1 end
    end
    return same >= SAME_MAX or (spot.kind == 'scene' and scenes >= SCENE_MAX)
end

-- The next shot with no news waiting: a life, or nil for the tour. H: ai-camera's helpers.
function between(C, H)
    local T = mine(C)
    if T.last ~= 'tour' and T.last ~= nil and tour_share(C) < TOUR_SHARE * 0.8 then return nil end
    return life(C, H) or tour_share(C) >= TOUR_SHARE and anyone(C, H) or nil
end

-- Whole stories (0.111) ----------------------------------------------------------------
-- The first game of 0.110, 32 days: "Invaders arrive" was up 5 seconds, and in the next run shown after they were
-- all dead; a mood was announced after the thing was made; a goblin's death was news 168 seconds later. In four
-- forts over six years 25 pieces of news (an artifact, a mood, migrants) were cut within 7 seconds, never shown again.

ARRIVE_S = 12                  -- the invaders themselves, before the first fight takes the view (blood: at once)
WHOLE_S = 12                   -- news cut before it was up this long comes once more
AGAIN_TTL_S = 300
SLAIN_S = 60                   -- a common enemy's death is news this long (a great beast's: as any)
local NOT_AGAIN = {invaders = true, slain = true, squad = true, thief = true}

function least(C, cur)
    return cur.cat == 'invaders' and (C.blood_at or 0) < C.since and ARRIVE_S or nil
end

-- the shot on screen is being cut: news not yet seen properly waits for its second turn
function cut(C, cur, H)
    if not cur or cur.kind ~= 'event' or cur.again or cur.pinned or NOT_AGAIN[cur.cat or ''] or now() - C.since >= WHOLE_S then return end
    local e = {}
    for k, v in pairs(cur) do e[k] = v end
    e.again, e.ttl, e.fx, e.fy, e.fz = true, AGAIN_TTL_S, nil, nil, nil
    if e.cat then C.last_cat[e.cat] = nil end
    H.add_event(e)
end

-- news that is over by now: invaders already fought or dead, a mood whose work or end was shown, a goblin long dead
function prune(C)
    local T, t = mine(C), now()
    drop(C, function(e)
        if e.cat == 'invaders' or e.key == 'invaders' then
            if (C.last_cat.fight or -1) >= (e.at or 0) then return true end
            local u = e.unit and df.unit.find(e.unit)
            return u ~= nil and dfhack.units.isDead(u) == true
        elseif e.cat == 'mood' and e.unit then
            local ok, m = pcall(function() return df.mood_type[df.unit.find(e.unit).mood] end)
            return T.moods[e.unit] == 'shown' or ok and not MOODS[m]
        end
        return e.cat == 'slain' and not e.great and t - (e.at or t) > SLAIN_S
    end)
end

-- The ruler's works, as the brain tells them: `his` = {level id: name}, `tales` = {{key, x, y, z, label, sub}}, each
-- told once. A level's name may come a moment after the camera saw the level: the news that waits takes it on.
function told(C, t, H)
    local T = mine(C)
    T.his, T.tales = {}, type(T.tales) == 'table' and T.tales or {}
    if C.brain.taste ~= true then return end
    for id, name in pairs(type(t.his) == 'table' and t.his or {}) do
        if type(name) == 'string' then T.his[tostring(id)] = name:sub(1, 60) end
    end
    for _, e in ipairs(C.queue) do
        local name = e.level and T.his[e.level]
        if name then e.label, e.level = 'The work on ' .. name .. ' begins', nil end
    end
    for _, s in ipairs(type(t.tales) == 'table' and t.tales or {}) do
        local x, y, z = tonumber(s.x), tonumber(s.y), tonumber(s.z)
        if type(s.key) == 'string' and type(s.label) == 'string' and x and y and z and not T.tales[s.key] then
            T.tales[s.key] = true
            H.add_event({x = x, y = y, z = z, prio = 63, kind = 'event', key = 'tale' .. s.key, cat = 'work', ttl = 600,
                         label = s.label:sub(1, 90), sub = type(s.sub) == 'string' and s.sub:sub(1, 90) or nil})
        end
    end
end

-- his level's end is told by the brain, which knows whether it stands whole
function his(C, id) return (mine(C).his or {})[tostring(id)] ~= nil end

function dug(C, id, name, c, H)
    H.add_event({x = c.x, y = c.y, z = c.z, prio = 46, kind = 'event', key = 'dug' .. id, cat = 'level',
                 label = name .. ' is dug out', sub = 'now its doors, tables and beds'})
end

-- Lives ------------------------------------------------------------------------------

local function job_of(u)
    local ok, name = pcall(function() local j = u.job.current_job; return j and df.job_type[j.job_type] end)
    return ok and name or nil
end

function life(C, H)
    local T, t = mine(C), now()
    local best, top
    for i, u in ipairs(dfhack.units.getCitizens(true)) do
        local seen = T.person[u.id]
        local job = JOBS[job_of(u) or '']
        local line = (C.brain.cast or {})[u.id]
        if (job or line) and (not seen or t - seen >= PERSON_GAP_S) then
            local topic = job and job[1] or 'of note'
            local last = T.work[topic]
            local score = (job and job[2] or 0) + (line and 4 or 0) + (seen and 0 or 2)
                + (last and math.min(6, (t - last) / 300) or 6) - i * 0.0001
            if not top or score > top then
                local p = H.pos_of(u)
                local who = H.short_name(u)
                local spot = p and {x = p.x, y = p.y, z = p.z, prio = 12, kind = 'life', cat = 'life', key = 'life' .. u.id,
                                    unit = u.id, topic = topic, label = who .. ' ' .. (job and job[1] or 'goes about the day')}
                if spot and not too_often(C, spot) then best, top = spot, score end
            end
        end
    end
    if best then
        local d = H.district_of(best.z)
        best.sub = d and ('in ' .. d) or nil
    end
    return best
end

-- Nobody at work worth a look and the tour shown often enough: whoever was seen longest ago.
function anyone(C, H)
    local T, best, at = mine(C), nil, nil
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local does = (JOBS[job_of(u) or ''] or {})[1] or PLAIN[job_of(u) or '']
        local seen = T.person[u.id] or 0
        if does and now() - seen >= PERSON_GAP_S then seen = seen - 1e12 end      -- (0.118) one doing something first
        if not best or seen < at then
            local p = H.pos_of(u)
            if p then
                best, at = {x = p.x, y = p.y, z = p.z, prio = 11, kind = 'life', cat = 'life', key = 'life' .. u.id, unit = u.id,
                            label = H.short_name(u) .. ' ' .. (does or 'goes about the day')}, seen
            end
        end
    end
    local d = best and H.district_of(best.z)
    if best then best.sub = d and ('in ' .. d) or nil end
    return best
end

-- Stories ------------------------------------------------------------------------------

local function mood_of(u)
    local ok, m = pcall(function() return df.mood_type[u.mood] end)
    return ok and MOODS[m] and m or nil
end

local function at_work(u)
    local ok, v = pcall(function()
        local j = u.job.current_job
        return j ~= nil and tostring(df.job_type[j.job_type]):find('StrangeMood', 1, true) == 1 and j.flags.working == true
    end)
    return ok and v == true
end

local function moods(C, H)
    local T, now_in = mine(C), {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if mood_of(u) then
            now_in[u.id] = true
            -- asked again until it was on screen: he may be out of sight now, the event pushed out of the queue
            if at_work(u) and T.moods[u.id] ~= 'shown' then
                local p = H.pos_of(u)
                if p then
                    H.add_event({x = p.x, y = p.y, z = p.z, prio = 68, kind = 'event', key = 'moodwork' .. u.id, cat = 'mood_work',
                                 unit = u.id, ttl = 600, label = H.short_name(u) .. ' has everything and begins the work',
                                 sub = 'nobody knows yet what it will be'})
                end
            end
        end
    end
    for id in pairs(T.moods) do if not now_in[id] then T.moods[id] = nil end end
    drop(C, function(e) return e.cat == 'mood_work' and not now_in[e.unit] end)      -- it is made: no 'begins the work' now
end

-- a mood's work on screen is stayed with until it is done (WORK_S at the most)
function dwell(C, spot)
    if spot.kind == 'life' then return LIFE_S end
    if spot.cat ~= 'mood_work' then return nil end
    local u = spot.unit and df.unit.find(spot.unit)
    return u and mood_of(u) and WORK_S or 5
end

-- the fort's squads: marching out (a mission given, still on the map), and home again
local function squads(C, H)
    local T, t = mine(C), now()
    if t - (T.squads_at or 0) < SQUAD_GAP_S then return end
    T.squads_at = t
    local first = T.squads_known ~= true
    T.squads_known = true
    local ent = df.historical_entity.find(df.global.plotinfo.group_id)
    if not ent then return end
    for _, sid in ipairs(ent.squads) do
        local sq = df.squad.find(sid)
        if sq then
            local out = (sq.assigned_army_controller_id or -1) >= 0
            local lead, on, off = nil, 0, 0
            local gone, home = {}, false                      -- who is off the map, and whether one of them came back
            local before = T.off[sid] or {}
            for _, p in ipairs(sq.positions) do
                if p.occupant >= 0 then
                    local hf = df.historical_figure.find(p.occupant)
                    local u = hf and hf.unit_id >= 0 and df.unit.find(hf.unit_id) or nil
                    if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) then
                        on = on + 1
                        lead = lead or u
                        if before[p.occupant] then home, lead = true, u end
                    elseif hf and hf.died_year == -1 then off, gone[p.occupant] = off + 1, true end
                end
            end
            local was = T.squads[sid]
            local st = not out and 'home' or off > on and 'away' or 'marching'
            T.off[sid] = gone
            if was == 'away' and out then st = home and 'back' or 'away' end      -- the first of them at the map's edge
            if was == 'back' and out then st = off > 0 and 'back' or 'marching' end
            T.squads[sid] = st
            local p = lead and H.pos_of(lead)
            local ok, name = pcall(function()
                local a = dfhack.df2utf(sq.alias)
                return a ~= '' and a or dfhack.df2utf(dfhack.translation.translateName(sq.name, true))
            end)
            name = ok and name ~= '' and name or lead and H.short_name(lead) .. "'s squad" or 'A squad'      -- (0.111) the AI's have no name
            local label = st == 'marching' and (was == 'home' or was == nil) and (name .. ' marches out')
                or (st == 'back' or st == 'home') and was == 'away' and (name .. ' comes home') or nil
            if label and p and not first then
                H.add_event({x = p.x, y = p.y, z = p.z, prio = 62, kind = 'event', key = 'squad' .. sid, cat = 'squad', unit = lead.id,
                             ttl = 120, label = label, sub = ('%d soldiers'):format(on)})
            end
        end
    end
end

-- a thief or a snatcher the fort has seen: DF's own report says where
local function thieves(C, H)
    local T = mine(C)
    local rs = df.global.world.status.reports
    local n = #rs
    local newest = n > 0 and rs[n - 1].id or -1
    if not T.report_id then T.report_id = newest return end
    for i = n - 1, math.max(0, n - 60), -1 do
        local r = rs[i]
        if r.id <= T.report_id then break end
        local kind = tostring(df.announcement_type[r.type])
        local text = dfhack.df2utf(r.text)
        local low = text:lower()
        if not r.flags.continuation and (kind:find('THIEF', 1, true) or kind:find('SNATCHER', 1, true) or kind == 'AMBUSH_HERO'
                or low:find('sneaking around', 1, true) or low:find('protect the hoard', 1, true)) and r.pos.x >= 0 then
            local near, best
            for _, u in ipairs(df.global.world.units.active) do
                local p = not dfhack.units.isHidden(u) and not dfhack.units.isCitizen(u, true) and dfhack.units.isDanger(u) and H.pos_of(u)
                if p and p.z == r.pos.z then
                    local d = math.max(math.abs(p.x - r.pos.x), math.abs(p.y - r.pos.y))
                    if d <= 10 and (not best or d < best) then near, best = u, d end
                end
            end
            H.add_event({x = r.pos.x, y = r.pos.y, z = r.pos.z, prio = 72, kind = 'event', key = 'thief', cat = 'thief', ttl = 60,
                         unit = near and near.id or nil, label = cap(text):sub(1, 90), sub = 'after the fort\'s children or its treasures'})
        end
    end
    T.report_id = newest
end

function stories(C, H)
    local T = mine(C)
    if now() - (T.polled or 0) < STORY_POLL_S then return end
    T.polled = now()
    T.errors = {}
    for name, fn in pairs({moods = moods, squads = squads, thieves = thieves}) do
        local ok, e = pcall(fn, C, H)
        if not ok then T.errors[name] = tostring(e):sub(1, 100) end
    end
end

-- Names ----------------------------------------------------------------------------------

local ACT = {Performance = '%s performs', Worship = '%s at worship', Sparring = '%s spars', SkillDemonstration = '%s shows how it is done',
             TeachTopic = '%s gives a lesson', DiscussTopic = '%s in discussion', Play = '%s plays', MakeBelieve = '%s plays make-believe',
             PlayWithToy = '%s and a toy', Reunion = '%s meets an old friend'}
function scene_title(H, kind, u, word)
    return ACT[kind] and u and ACT[kind]:format(H.short_name(u)) or word
end

-- What one finished level of a named work is called: the whole only when no other of it is open.
function done_label(C, id, name, open)
    local T = mine(C)
    for other, w in pairs(C.brain.works or {}) do
        if w == name and other ~= tostring(id) and open(other) then return 'A level of ' .. name .. ' is finished' end
    end
    if T.works_done[name] then return nil end
    T.works_done[name] = true
    return name .. ' is finished'
end

-- one of the fort's named works, by its project's id (the brain sends them)
function work_name(C, id)
    local w = C.brain.works
    return (mine(C).his or {})[tostring(id)] or type(w) == 'table' and w[tostring(id)] or nil
end
