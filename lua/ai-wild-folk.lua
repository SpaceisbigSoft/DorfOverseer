-- ai-wild-folk (0.118): wild beast-folk (coyote men, wolverine women...) at the fort's own.
--
-- DFHack's isAnimal is false for whatever can learn or speak, isDanger for wildlife that is not agitated. A wild animal
-- person is both: no threats row, no `wild` row, no gate, no alarm, no squad, and a kill order refused. The seventh game:
-- seven coyote folk fought hand to hand for two days with a new fort of seven at the foot of its staircase, the report of
-- that hour said "threats 0", the civilians went on planting and cooking (each job "Interrupted by a coyote woman"); two
-- took 48,000 and 43,000 stress, and lived with it for the year. No new fort without beast-folk had one unhappy dwarf.
--
-- Most of them harm nobody, so they count only by what they do: one is in a fight (a Conflict activity, brawl or worse)
--   * with a civilian not out hunting it, NEAR tiles off at most, or
--   * with one of the fort's animals (a gate dog), when BAND or more of its kind are about,
-- and then all of its kind on the surface and in the fort are dangerous wildlife for HOLD ticks after the last such look:
--   field(out, ...)   rows of the field watch's `wild` (the brain's wild_pack: the alarm, the gates, the odds, the hunt)
--   add(ids)          the gate watcher's and the shelter plan's dangers (ai-gates-watch wild_pack_ids)
--   hostile(u)        a kill order may name it (ai-military-duty)
--   look(S, now, c)   between two looks of the brain the alarm at once (ai-feat-arrivals, every 100 ticks), once a day
-- Off: arrivals_folk_on (sent as `folk` with arrivals_set).
--@module = true

NEAR, BAND, HOLD, ROWS = 10, 3, 1200, 20
BOOK = BOOK or {}            -- race -> the tick one of it was last seen at grips
READ = READ or nil           -- {tick, hit = {id, name, with, d}}

local U = reqscript('ai-util')

-- another fort or save: races and ticks are its own
if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-wild-folk'] = function(sc) if sc == SC_MAP_UNLOADED then BOOK, READ = {}, nil end end
end

local function is(name, u)
    local ok, v = pcall(function() return dfhack.units[name](u) end)
    return ok and v == true
end

local function far(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) + 3 * math.abs(a.z - b.z) end

function on()
    local ok, d = pcall(U.site_get, 'ai-overseer/arrivals', {})
    return not (ok and type(d) == 'table' and d.folk == false)
end

-- Wild, seen, alive and loose, a person of a beast's kind; not in a cavern (its folk live there).
function folk(u)
    if not is('isWildlife', u) or is('isAnimal', u) or not is('isActive', u) or is('isDead', u) or is('isHidden', u) or is('isTame', u)
            or is('isFortControlled', u) or is('isVisitor', u) or is('isInvader', u) then return false end
    local ok, yes = pcall(function()
        if u.flags1.caged or u.flags1.chained then return false end
        local des = dfhack.maps.getTileFlags(xyz2pos(u.pos.x, u.pos.y, u.pos.z))
        return des ~= nil and not des.hidden and not des.feature_local and not des.feature_global
    end)
    return ok and yes == true
end

local function civilian(u)
    if not is('isCitizen', u) or is('isDead', u) then return false end
    local ok, yes = pcall(function()
        local j = u.job.current_job
        return u.military.squad_id < 0 and not (j and j.job_type == df.job_type.Hunt)
    end)
    return ok and yes == true
end

local function band(race)
    local n = 0
    for _, u in ipairs(df.global.world.units.active) do if u.race == race and folk(u) then n = n + 1 end end
    return n
end

-- The fights now, once a tick: whose kind is at grips with the fort's own.
function read()
    local now = U.now_tick(nil)
    if not now then return nil end
    if READ and READ.tick == now then return READ.hit end
    for race, t in pairs(BOOK) do if now < t then BOOK[race] = nil end end         -- (an older save)
    local hit
    local brawl = df.conflict_level.Brawl
    for _, c in ipairs(reqscript('ai-fights').conflicts()) do
        pcall(function()
            local units, hot = {}, {}
            for _, s in ipairs(c.ev.sides) do
                units[s.id] = {}
                for _, id in ipairs(s.unit_ids) do
                    local u = df.unit.find(id)
                    if u then table.insert(units[s.id], u) end
                end
                for _, e in ipairs(s.enemies) do
                    if e.conflict_level >= brawl then table.insert(hot, {s.id, e.id}); table.insert(hot, {e.id, s.id}) end
                end
            end
            for _, p in ipairs(hot) do
                for _, a in ipairs(units[p[1]] or {}) do
                    if folk(a) then
                        for _, b in ipairs(units[p[2]] or {}) do
                            local d = far(a.pos, b.pos)
                            local dog = d <= NEAR and not is('isDead', b) and is('isTame', b) and is('isFortControlled', b) and not is('isCitizen', b)
                            if d <= NEAR and (civilian(b) or dog and band(a.race) >= BAND) then
                                BOOK[a.race] = now
                                hit = hit or {id = a.id, name = U.name_of(a), with = b.id, animal = dog or nil, d = d}
                            end
                        end
                    end
                end
            end
        end)
    end
    READ = {tick = now, hit = hit}
    return hit
end

function hostile(u)
    if not folk(u) or not on() then return false end
    local ok = pcall(read)
    local now, t = U.now_tick(nil), BOOK[u.race]
    return ok and now ~= nil and t ~= nil and now - t < HOLD
end

-- All of those kinds about, while the hold runs.
function about()
    local out = {}
    if not on() or not pcall(read) or next(BOOK) == nil then return out end
    local now = U.now_tick(nil)
    for _, u in ipairs(df.global.world.units.active) do
        local t = BOOK[u.race]
        if t and now - t < HOLD and folk(u) then table.insert(out, u) end
    end
    return out
end

function add(ids)
    for _, u in ipairs(about()) do ids[u.id] = true end
end

-- cits, outs: the citizens' places, all and those under the sky; groups: their walk groups; nearest, name: ai-siege's
function field(out, cits, outs, groups, nearest, name)
    for _, u in ipairs(about()) do
        out.wild_total = out.wild_total + 1
        local at = #out.wild + 1
        if at > ROWS then                  -- full: before one that harms nobody; else the one at grips takes the last place
            at = READ and READ.hit and READ.hit.id == u.id and ROWS or nil
            for i = ROWS, 1, -1 do if not out.wild[i].attacking then at = i break end end
        end
        if at then
            local p = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
            local g = dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z))
            local des = dfhack.maps.getTileFlags(xyz2pos(p.x, p.y, p.z))
            out.wild[at] = {id = u.id, name = name(u), wild = true, folk = true, attacking = true, outside = des ~= nil and des.outside == true,
                                    size = u.body.size_info.size_cur, flier = u.enemy.caste_flags.FLIER == true or nil,
                                    reach = g ~= 0 and groups[g] == true or nil,
                                    distance_outside = nearest(p, outs), distance = nearest(p, cits)}
        end
    end
end

-- S: the arrivals watch's state; c: {on, sound(ep, now), call_in()}
function look(S, now, c)
    local F = S.folk
    if type(F) ~= 'table' or F.last and now < F.last then F = {}; S.folk = F end
    F.last = now
    if not c.on then F.now = nil; return end
    F.now = read()
    if F.ep and now - (F.ep.alarm_next or now) >= HOLD then F.ep = nil end         -- (its tries begin anew another day)
    if not F.now or F.told and now - F.told < HOLD or df.global.plotinfo.alerts.civ_alert_idx ~= 0 then return end
    local ep = F.ep or {id = F.now.id, name = tostring(F.now.name):sub(1, 60), kind = 'beast-folk', alarm_tries = 0}
    F.ep = ep
    c.sound(ep, now)
    F.why = ep.alarm_why
    if ep.alarm_tick then
        F.ep, F.told = nil, now
        F.alarm = {id = ep.id, name = ep.name, tick = now, with = F.now.with, animal = F.now.animal, called_in = c.call_in()}
    end
end

function report(S)
    local F, n = type(S.folk) == 'table' and S.folk or {}, 0
    for _ in pairs(BOOK) do n = n + 1 end
    return {now = F.now, alarm = F.alarm, why = F.why, kinds = n}
end
