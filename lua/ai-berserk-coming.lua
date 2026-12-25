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
--           tiles of him, those of them within reach of the first; else all back to a new spot SPOT_MIN from him
--           (ai-berserk's `gather`), to go on from there together. RECALLS times at most, whatever the reason, then by
--           the old rule: men slower than STILL to follow an order (some 170 ticks, 24 Dec 18:41) were called back each
--           time before they set out, for ever.
-- Not while he is at somebody, or a civilian or a soldier who can't defend himself is near him: then they go as before,
-- and one called back needn't wait. Nor for those sent as `late`, nor half a day (LATE)
-- after the waiting began (a call back here doesn't start it anew), nor one alone. A bowman in range stands still to shoot.
-- Off: safety_berserk_coming_on; berserk_kill{coming = false}.
--@ module = true

BUSY = {Drink = true, DrinkItem = true, Eat = true, Sleep = true, Rest = true, PickupEquipment = true}
STILL, STILL_TILES = 100, 2    -- sent, and no farther than this from where he was so long ago
BOW = 20                       -- a bowman this near him stands to shoot
LONG = 100                     -- off so long: another may be drafted in his place
STOP = 16                      -- the first this near him: are the others there?
RECALLS = 3
FAR = 15                       -- nobody near him: from farther off than this they gather first (ai-berserk-near rush)

local function B() return reqscript('ai-berserk') end
local function apart(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) + 3 * math.abs(a.z - b.z) end

function on() return B().state().coming_off ~= true end
function set(v) B().state().coming_off = v == false or nil end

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

-- how many people in danger are near him: civilians, and soldiers asleep, unfit or at BUSY work (not those after him)
function folk(S, u, list)
    local weak = {}
    for _, v in ipairs(S.asleep or {}) do weak[v.id] = true end
    for id, why in pairs(S.idle or {}) do weak[id] = why ~= 'stands still' or nil end
    return reqscript('ai-berserk-near').folk_near(u, list, weak)
end

-- called back only to go together: need they wait still? Not with somebody near him
function wait(S, b, u, list) return not (b.regroup and folk(S, u, list) > 0) end

-- May those sent (men: the ones of them living and awake) stay gone? true; nil: by the old rule; else why not
function hold(S, b, u, men, his, at, t, list)
    b.regroup = nil
    if not on() or at or b.late or t - b.since >= B().LATE or #men < 2 or (b.recalls or 0) >= RECALLS then return nil end
    local coming, first, p = {}, nil, 0
    local function back(why)
        b.recalls, b.regroup = (b.recalls or 0) + 1, true
        return why
    end
    for _, m in ipairs(men) do
        if apart(m.u.pos, u.pos) <= B().CONTACT then return true end
        if not m.off then
            table.insert(coming, m)
            if not first or m.d < first.d then first = m end
        end
    end
    if #coming == 0 then return back(('none of the %d sent is on his way'):format(#men)) end
    local strung = first.d <= STOP and folk(S, u, list) == 0
    local n = 0
    for _, m in ipairs(coming) do
        if not strung or m.d - first.d <= B().SPAN_HELP then n, p = n + 1, p + m.p end
    end
    if p >= B().HOLD * his and (n > 1 or p >= B().CLEAR * his) then return true end
    return back(('%d of %d sent are near enough together and on their way, strength %.1f against %.1f'):format(n, #men, p, his))
end
