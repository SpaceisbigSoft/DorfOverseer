-- ai-berserk-coming (0.109.4): which of the soldiers sent at a berserk dwarf are really on their way.
--
-- Why (the bench, 24 Dec 19:52, scn-20261224195228-0009): three were sent at once from 21 tiles and more off, nobody
-- near him. One was drinking and stayed at it for some 700 ticks, one fell asleep; he wandered 50 tiles away. The
-- first got there alone and died, a later one likewise. "Strength left" had counted every soldier of the squad with
-- the order on him, wherever he was, so the call back came at tick 1416, after both deaths.
-- What DF does with the kill order (seen in that log): MakeWeapon and MakeBarrel were gone at the next line, DrinkItem
-- went on from before the order to its end. DF marks such a job `special` (not to be aborted by the player). It isn't
-- cut short here: nothing shows that to be safe with the mug in his hand. He is only not counted.
-- And for 350 ticks before that nobody had gathered: the drinker was thirsty (35104) as he was drafted, and a station
-- order is refused to a squad with one thirsty in it. The gathering now asks for it all the same (thirsty_ok).
--   mark()  `off` on each man who isn't coming: at BUSY work, or sent and not moved for STILL ticks;
--   hold()  those sent stay gone only while the ones coming are strong enough, and, once the first is within STOP
--           tiles of him, those of them close behind the first; else all back to a new spot SPOT_MIN from him
--           (ai-berserk's `gather`), to go on from there together. RECALLS times at most, whatever the reason, then by
--           the old rule: men slower than STILL to follow an order (some 170 ticks, 24 Dec 18:41) were called back each
--           time before they set out, for ever.
--   spot(), knot()  with nobody near him there is no hurry (six runs: he stood in one room): they gather close by, or at
--           the door he is shut in behind, and go in as one. LATE bounds it as before.
--   off_spot(), keep_off()  the unarmed not sent, away from him;    contact()  who was beside him at the first blow.
-- One man alone at him is not called back: an order is the squad's, so the others coming to his help would turn too, and
-- a man's own order didn't hold him in those runs (`own order`, and he carried barrels).
-- Not while he is at somebody, or a civilian or a soldier who can't defend himself is near him: then they go as before,
-- and one called back needn't wait. Nor for those sent as `late`, nor one alone. A
-- call back leaves them half of LATE to gather, no more: then they go `late`. A bowman in range stands still to shoot.
-- Off: safety_berserk_coming_on; berserk_kill{coming = false}.
--@ module = true

BUSY = {Drink = true, DrinkItem = true, Eat = true, Sleep = true, Rest = true, PickupEquipment = true}
STILL, STILL_TILES = 100, 2    -- sent, and no farther than this from where he was so long ago
BOW = 20                       -- a bowman this near him stands to shoot
LONG = 100                     -- off so long: another may be drafted in his place
STOP = 16                      -- the first this near him: are the others there?
CLOSE, CLOSE_MIN = 8, 5        -- steps from him to the spot with nobody near him; left when he is nearer than CLOSE_MIN
ROOMY = 6                      -- floor round the spot, of nine tiles
FROM = 12                      -- of so many of them the way there is reckoned
TIGHT, LOOSE_WAIT = 2, 100     -- they go in within so many tiles of each other
BESIDE = 4                     -- so near him already: not called back (he runs twice as fast as they walk)
OFF = 25                       -- the unarmed not sent, at least this far from him
SEEN = 6                       -- a soldier so near him: looked at every 3 ticks
QUICK = 200                    -- so many of those looks for one berserk: a soldier near him may be asleep, or behind a wall
DROWSY = 57600                 -- counters2.sleepiness_timer, DFHack's mark (siege-engine.cpp)
RECALLS = 3
FAR = 15                       -- the spot farther from him than this: a new one (and ai-berserk-near rush)

local function B() return reqscript('ai-berserk') end
local function apart(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) + 3 * math.abs(a.z - b.z) end

function on() return B().state().coming_off ~= true end
function set(v) B().state().coming_off = v == false or nil end

-- For the draft: free to come at once? (24 Dec 21:21, six runs: those drafted from a drink or a meal stayed at it for
-- 300 ticks and more, and the captain fell asleep on the way in four of them.) The others come last, not never.
function ready(v)
    if not on() then return true end
    local ok, kind = pcall(function() return df.job_type[v.job.current_job.job_type] end)
    local okt, t = pcall(function() return v.counters2.sleepiness_timer end)
    return not (ok and BUSY[kind] or okt and (tonumber(t) or 0) >= DROWSY)
end

-- For the draft, the highest first: a weapon before none, then who is ready. (An armed man at his meal is done within
-- some 300 ticks; two with empty hands are not enough for one with a pick at all.) Off: all alike.
function rank(v) return on() and (B().TOOLS.weapon_of(v) and 2 or 0) + (ready(v) and 1 or 0) or 0 end

-- May they go by the old rules? Not with nobody near him, while a squad of ours gathers or is about to (S.spot nil).
-- (One squad of several that can't be posted frees nobody.)
function free(S, u, list)
    if not on() or folk(S, u, list) > 0 then return true end
    local s = S.spot
    if not s then return S.gather_why ~= nil end
    for _, p in pairs(S.posts or {}) do if p.x == s.x and p.y == s.y and p.z == s.z then return false end end
    return true
end

-- While he is shut in by us: those of the list on his side of the door. The others gather within two tiles of him, and
-- "he is at somebody" opened it for the first of them.
function reach(S, u, list)
    if not on() or not S.shut or S.shut.id ~= u.id then return list end
    local out, g = {}, dfhack.maps.getWalkableGroup(xyz2pos(u.pos.x, u.pos.y, u.pos.z))
    for _, c in ipairs(list) do
        if dfhack.maps.getWalkableGroup(xyz2pos(c.pos.x, c.pos.y, c.pos.z)) == g then table.insert(out, c) end
    end
    return out
end

-- Nobody near him: where they gather. CLOSE steps' walk from him; while he is shut in, the first floor past his door. As
-- close as that so that nobody falls behind on the last steps (24 Dec, 13 runs against a pick: one alone at him, a soldier
-- died in 6 of 9; two or three, in 1 of 4). On the side of him they come from: beyond him they would pass him one by one.
-- nil: ai-berserk's own spot, farther off; so too with two berserk (one near each would be another at every look).
function spot(S, u, groups, ring, men)
    if not on() or #(S.found or {}) > 1 or folk(S, u, B().TOOLS.others(u)) > 0 then return nil end
    local how = S.shut and S.shut.id == u.id and 'door' or 'open'
    local function good(p)
        local g = dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z))
        if not groups[g] then return false end
        local d = apart(p, u.pos)
        return how == 'door' or d >= CLOSE_MIN and d <= FAR
    end
    if S.spot and S.spot_how == how and good(S.spot) then return S.spot end
    local floors, at, from = ring(S, u, how == 'door' and 2 or CLOSE), {}, {}
    for _, p in ipairs(floors) do at[p.x .. ',' .. p.y .. ',' .. p.z] = true end
    for _, armed in ipairs({true, false}) do
        for _, m in ipairs(men or {}) do
            if #from < FROM and (m.w ~= nil) == armed and (armed or #from == 0) then table.insert(from, {x = m.u.pos.x, y = m.u.pos.y, z = m.u.pos.z}) end
        end
    end
    -- the least of: their way there on the average, his steps to it, less the room round it
    local best, bs
    for _, p in ipairs(floors) do
        local n, way = 0, 0
        for dx = -1, 1 do for dy = -1, 1 do if at[(p.x + dx) .. ',' .. (p.y + dy) .. ',' .. p.z] then n = n + 1 end end end
        for _, f in ipairs(from) do way = way + apart(p, f) / #from end
        local s = way + 1.5 * p.d - math.min(n, ROOMY)
        if (not bs or s < bs) and good(p) and not dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z)) then best, bs = p, s end
    end
    if not best then return nil end
    S.spot_how = how
    return {x = best.x, y = best.y, z = best.z}
end

-- Who goes in: enough of those at the spot within TIGHT tiles of each other, in one look; when enough have stood there for
-- LOOSE_WAIT and never so close, within twice that; all of them as they stand once he comes at them (they were
-- told off to another spot, their backs to him). nil: nobody yet.
function knot(S, b, u, men, his_w, ok, t)
    if not S.spot then return nil end
    local there, armed = {}, {}
    for _, m in ipairs(men) do
        if m.u.pos.z == S.spot.z and apart(m.u.pos, S.spot) <= B().READY then
            table.insert(there, m)
            if m.w then table.insert(armed, m) end
        end
    end
    local list = his_w and #armed > 0 and armed or there
    if not ok(list) then b.there = nil return nil end
    b.there = b.there or t
    local comes = not S.shut and apart(S.spot, u.pos) < CLOSE_MIN
    for _, m in ipairs(list) do comes = comes or not S.shut and apart(m.u.pos, u.pos) <= BESIDE end
    for _, wide in ipairs({TIGHT, comes and 2 * B().READY or t - b.there >= LOOSE_WAIT and 2 * TIGHT or nil}) do
        local best, bp
        for _, a in ipairs(list) do for _, c in ipairs(list) do
            local set = {}
            for _, m in ipairs(list) do
                local x, y = m.u.pos.x - a.u.pos.x, m.u.pos.y - c.u.pos.y
                if x >= 0 and x <= wide and y >= 0 and y <= wide then table.insert(set, m) end
            end
            local yes, p = ok(set)
            if yes and (not bp or p > bp) then best, bp = set, p end
        end end
        if best then
            b.wide, b.there = wide, nil
            B().TOOLS.say('go in', ('%d together, strength %.1f, within %d tiles of each other'):format(#best, bp, wide))
            return best
        end
    end
end

-- Where the unarmed not sent stay: OFF tiles from him at least, the nearest such place to them where somebody of ours
-- stands; else the farthest. (24 Dec 21:29: the commander, bare-handed and told to stay where he stood, was struck first.)
-- nil: nobody unarmed among these men, or he is bare-handed himself.
function off_spot(S, u, men, list)
    if not on() or not B().TOOLS.weapon_of(u) then return nil end
    local v
    for _, m in ipairs(men) do if not m.w then v = v or m.u end end
    if not v then return nil end
    if S.off_at and apart(S.off_at, u.pos) >= OFF - 5 then return S.off_at end
    local g, best, bd, far, fd = dfhack.maps.getWalkableGroup(v.pos), nil, nil, nil, nil
    for _, c in ipairs(list) do
        local f = dfhack.maps.getTileFlags(c.pos.x, c.pos.y, c.pos.z)
        if f and not f.outside and dfhack.maps.getWalkableGroup(c.pos) == g then
            local d, e = apart(c.pos, u.pos), apart(c.pos, v.pos)
            if d >= OFF and (not bd or e < bd) then best, bd = c.pos, e end
            if not fd or d > fd then far, fd = c.pos, d end
        end
    end
    local p = best or far
    S.off_at = p and {x = p.x, y = p.y, z = p.z} or nil
    return S.off_at
end

-- A squad at the spot: its unarmed kept off, each by an order of his own. anew: the squad's order is new
function keep_off(S, u, r, list, anew)
    local p, ids, go = off_spot(S, u, r.men, list), {}, {}
    for _, m in ipairs(r.men) do if m.w then go[m.u.id] = true else table.insert(ids, m.u.id) end end
    table.sort(ids)
    local sig = p and #ids < #r.men and ('%d,%d,%d:%s'):format(p.x, p.y, p.z, table.concat(ids, ',')) or ''
    S.kept_off = S.kept_off or {}
    if S.kept_off[r.id] == sig and not anew then return end
    local had = (S.kept_off[r.id] or '') ~= ''
    S.kept_off[r.id] = sig
    local Mu = reqscript('ai-feat-muster')
    if had then
        local all = {}
        for _, m in ipairs(r.men) do all[m.u.id] = true end
        Mu.free(r.id, all)
    end
    if sig == '' then return end
    local got = Mu.stays_for(r.sq, r.id, {x = p.x, y = p.y, z = p.z, go = go, gather = true})
    if got then got.put() end
end

-- How many soldiers are beside him when the first blow falls: the number by which two ways of going at him can be told
-- apart in few runs. He or a soldier beside him has a wound more than at the look before (looks every 3 ticks while a
-- soldier is within SEEN tiles: S.close). In S.loose: met, met_armed, met_at (the first beside him), blow, blow_armed, blow_at.
function contact(S, u, list, t)
    S.close = nil
    local L = S.loose
    if not L or L.id ~= u.id then return end
    if S.shut then S.wounds = nil return end                  -- (they stand at his door)
    local n, armed, now_ = 0, 0, {}
    local function wounds(v)
        local ok, k = pcall(function() return #v.body.wounds end)
        return ok and k or 0
    end
    now_[u.id] = wounds(u)
    for _, c in ipairs(list) do
        if c.military.squad_id ~= -1 then
            local d = apart(c.pos, u.pos)
            if d <= SEEN and not L.blow and on() then S.close = true end
            if d <= 1 then
                n, armed = n + 1, armed + (B().TOOLS.weapon_of(c) and 1 or 0)
                now_[c.id] = wounds(c)
            elseif d <= SEEN then now_[c.id] = wounds(c) end
        end
    end
    if S.close then
        L.quick = (L.quick or 0) + 1
        if L.quick > QUICK then S.close = nil end
    end
    local hit = false
    for id, k in pairs(now_) do hit = hit or S.wounds and S.wounds[id] and k > S.wounds[id] end
    S.wounds = now_
    if n > 0 and not L.met then L.met, L.met_armed, L.met_at = n, armed, t - L.first end
    if hit and n > 0 and not L.blow then
        L.blow, L.blow_armed, L.blow_at = n, armed, t - L.first
        B().TOOLS.say('first blow', ('%d soldier(s) beside him, %d with a weapon'):format(n, armed))
    end
end

-- The berserk is over, or halted: nothing of it for the next one
function over(S)
    S.wounds, S.off_at, S.kept_off, S.spot_how, S.gather_why, S.idle = nil, nil, nil, nil, nil, nil
end

function mark(S, b, u, men, t)
    S.idle = {}
    if not on() then return end
    b.pace, b.off = b.pace or {}, b.off or {}
    for _, m in ipairs(men) do
        local id, p = m.u.id, m.u.pos
        local ok, kind = pcall(function() return df.job_type[m.u.job.current_job.job_type] end)
        local r = b.pace[id]
        if not r or not (b.go and b.go[id]) or t < r.t or apart(p, r) > STILL_TILES then
            r = {x = p.x, y = p.y, z = p.z, t = t}
            b.pace[id] = r
        end
        m.off = ok and BUSY[kind] and kind or t - r.t >= STILL and apart(p, u.pos) > (m.bow and BOW or B().CONTACT) and 'stands still' or nil
        b.off[id] = m.off and (b.off[id] or t) or nil
        m.long = m.off and t - b.off[id] >= LONG
        S.idle[id] = m.off
    end
end

-- for the draft: these without those off for long
function sure(men)
    local out = {}
    for _, m in ipairs(men) do if not m.long then table.insert(out, m) end end
    return out
end

-- how many people in danger are near him: civilians, and soldiers asleep, unfit or at BUSY work (not those after him,
-- nor one who drinks at our own spot, which is this near him by design, or sleeps there while a comrade is up beside him)
function folk(S, u, list)
    local weak = {}
    for _, v in ipairs(S.asleep or {}) do weak[v.id] = true end
    for id, why in pairs(S.idle or {}) do weak[id] = why ~= 'stands still' or nil end
    if S.spot then
        local function there(v) return apart(v.pos, S.spot) <= B().READY end
        local up = false
        for _, v in ipairs(list) do up = up or v.military.squad_id ~= -1 and not weak[v.id] and there(v) end
        for _, v in ipairs(list) do if weak[v.id] and (up or (S.idle or {})[v.id]) and there(v) then weak[v.id] = nil end end
    end
    return reqscript('ai-berserk-near').folk_near(u, list, weak)
end

-- called back only to go together: need they wait still? Not with somebody near him
function wait(S, b, u, list) return not (b.regroup and folk(S, u, list) > 0) end

-- May those sent (men: the ones of them living and awake) stay gone? true; nil: by the old rule; else why not
function hold(S, b, u, men, his, at, t, list)
    b.regroup = nil
    if not on() or at or b.late or #men < 2 or (b.recalls or 0) >= RECALLS then return nil end
    local coming, first, p = {}, nil, 0
    local calm = folk(S, u, list) == 0
    local function back(why)
        b.recalls, b.regroup = (b.recalls or 0) + 1, true
        return why
    end
    for _, m in ipairs(men) do
        if apart(m.u.pos, u.pos) <= (calm and BESIDE or B().CONTACT) then return true end
        if not m.off then
            table.insert(coming, m)
            if not first or m.d < first.d then first = m end
        end
    end
    if #coming == 0 then return back(('none of the %d sent is on his way'):format(#men)) end
    local strung = calm and first.d <= STOP
    local n = 0
    for _, m in ipairs(coming) do
        if not strung or m.d - first.d <= (b.wide or TIGHT) + 1 or m.bow and m.d <= BOW then n, p = n + 1, p + m.p end
    end
    -- nobody near him: two need more than three do, as when they were sent (24 Dec 21:26: sent as three with 8.0 against 4.0,
    -- one fell asleep, the two left went on with 4.3 and both died)
    local least = B().HOLD * his * (calm and n == 2 and B().CLEAR or 1)
    if p >= least and (n > 1 or p >= B().CLEAR * his) then return true end
    return back(('%d of %d sent are near enough together and on their way, strength %.1f against %.1f'):format(n, #men, p, his))
end
