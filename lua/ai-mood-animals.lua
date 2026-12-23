-- (0.105.152 moods) Which animal goes to the butcher for a strange mood that
-- waits on bone or leather.
--
-- 5 Dec 2026, six forts: young geese (4), young guineafowl (2) and a cavy went
-- first and no bone or hide came of any; B's Zutthan (leather: two young
-- guineafowl, then a kid goat on day 38) and Udil (bone: two young geese, then
-- "no animal to spare" five times) went mad. A dog, a goat, a cat and an
-- alpaca gave what was asked within days.
--
-- So: by what the body gives (its size now, a bird last), an AI-kept breeder
-- or one of a last pair only when nothing else useful stands, but then at
-- once: a life outweighs a breeding line. Pets, war and hunting animals, named
-- and caged ones never reach this list (act_slaughter_one).
--@ module = true

BIG = 20000           -- a dog (30000), goat, sheep, yak: hide and bones for certain
SMALL = 4000          -- a grown cat (5000): gave both on 5 Dec
BIRD = 1500           -- a grown guineafowl or turkey

-- 3 a big beast, 2 a small one, 1 a grown bird, 0 a chick or a tiny animal
-- (no bone or hide ever seen of one)
function tier(a)
    local bird = tostring(a.race or ''):find('^BIRD_') ~= nil
    local size = tonumber(a.size)
    if bird then return a.adult and (size == nil or size >= BIRD) and 1 or 0 end
    if size == nil then return a.adult and 2 or 0 end        -- the size unread: a grown one only
    return size >= BIG and 3 or size >= SMALL and 2 or 0
end

local function sex_of(a)
    if a.male then return 'm' end
    if a.female == false then return nil end
    return 'f'
end

-- animals: act_slaughter_one's rows {id, race, male, female, born, adult, kept,
-- size}; mates: the kinds' other breeding animals, never taken. Returns the
-- pick, its race, the kind's size, its tier and whether it was one of a last pair.
function pick(animals, mates)
    local by = {}
    local function count(a, own)
        local r = by[a.race]
        if not r then
            if not own then return end
            r = {n = 0, m = 0, f = 0}
            by[a.race] = r
        end
        if own then r.n = r.n + 1 end
        local s = sex_of(a)
        if s then r[s] = r[s] + 1 end
    end
    for _, a in ipairs(animals) do count(a, true) end
    for _, a in ipairs(mates or {}) do if a.race ~= nil then count(a, false) end end
    local rows = {}
    for _, a in ipairs(animals) do
        local r, s, t = by[a.race], sex_of(a), tier(a)
        local last = (s == 'm' and r.m == 1 and r.f >= 1) or (s == 'f' and r.f == 1 and r.m >= 1)
        table.insert(rows, {a = a, n = r.n, t = t, last = last and true or false,
                            key = {t >= 2 and 1 or 0, t >= 1 and 1 or 0, last and 0 or 1, a.kept and 0 or 1,
                                   t, a.adult and 1 or 0, r.n, -(tonumber(a.born) or 0), -(tonumber(a.id) or 0)}})
    end
    table.sort(rows, function(x, y)
        for i = 1, #x.key do
            if x.key[i] ~= y.key[i] then return x.key[i] > y.key[i] end
        end
        return false
    end)
    local b = rows[1]
    if not b then return nil end
    return b.a, b.a.race, b.n, b.t, b.last
end

-- the animal's size now (DF's own units), nil when it can't be read
function size_of(u)
    local ok, v = pcall(function() return u.body.size_info.size_cur end)
    return ok and type(v) == 'number' and v > 0 and v or nil
end

-- an animal marked for the butcher already that will give nothing (a chick)
-- holds no other back
function worth_waiting(u)
    local race, adult = '', false
    pcall(function() race = df.creature_raw.find(u.race).creature_id end)
    pcall(function() adult = dfhack.units.isAdult(u) == true end)
    return tier({race = race, adult = adult, size = size_of(u)}) >= 1
end
