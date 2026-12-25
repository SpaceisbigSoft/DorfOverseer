-- ai-watersim (0.109 u2): where water goes, before anything is dug. A small copy of the game's water,
-- one tile at a time, pure: it reads tiles through a function and changes nothing.
--
-- Why: the waterworks' dry run (ai-waterworks path_check) walks where water MAY go. It does not know how
-- deep it stands there, nor whether a drain takes as much as comes in. This does.
-- The rules (the wiki's Flow and Pressure pages; tried on three hand-built forts, tools/water_bed.py):
--   1. water falls straight down while the tile under it has room;
--   2. else it spreads over the 8 tiles round it, towards the shallower ones;
--   3. water falling onto a full tile is under pressure: it goes on through full tiles, north, south, east,
--      west, down, then up, never through a diagonal, to the nearest tile with room, never higher than the
--      first full tile. A river pushes the same way, to one level under itself (`top`); a pump to its own;
--   4. what reaches the map's edge is gone; a film of 1/7 dries up in time.
-- Not known, so not told: real speeds. A step is no game tick. What is compared is the depth at which the
-- water comes to rest, and what comes in against what goes out, both in the same steps.
--
--   new{tile = f(x, y, z) -> SOLID | FLOOR | FALL [, depth] [, sink], sources = {{x, y, z, top = z, rate = n}},
--       pumps = {{from = {x, y, z}, to = {x, y, z}}}, seed = n, dry = 1 in n}
--       (a pump: `from` a level under the tile beside its input, 2/7 at least)
--       pause(): called after every step (0.109 w2: a trial spread over several calls)
--       (rate: at most so much a step; none: as much as it can push)
--   s:run(steps, watch)   watch(s): stops when it returns true
--   s:depth(x, y, z), s:settle(steps) -> the mean depth of each wet tile over those steps
--@ module = true

SOLID, FLOOR, FALL = 0, 1, 2     -- no water; water stands on its floor; water falls through it
local K, KK = 1024, 1048576
local DX = {0, 0, 1, -1, 1, 1, -1, -1}
local DY = {-1, 1, 0, 0, -1, 1, 1, -1}
local FULL = 7

function key(x, y, z) return x + y * K + z * KK end
function at(k) return k % K, k // K % K, k // KK end

local S = {}
S.__index = S

function new(o)
    local s = setmetatable({read = o.tile, pause = o.pause, class = {}, d = {}, list = {}, listed = {}, sink = {}, src = {}, pumps = {},
                            seed = o.seed or 1, dry = o.dry or 4000, snugs = {}, steps = 0, added = 0, drained = 0, dried = 0, reach = {}}, S)
    for _, c in ipairs(o.sources or {}) do table.insert(s.src, {k = key(c.x, c.y, c.z), top = c.top or c.z - 1, rate = c.rate, owed = 0}) end
    for _, p in ipairs(o.pumps or {}) do
        table.insert(s.pumps, {from = key(p.from.x, p.from.y, p.from.z), to = key(p.to.x, p.to.y, p.to.z), top = p.to.z})
    end
    for _, c in ipairs(o.sinks or {}) do s:kind(key(c.x, c.y, c.z)); s.sink[key(c.x, c.y, c.z)] = true end
    return s
end

function S:rnd(n)
    self.seed = (self.seed * 1103515245 + 12345) % 2147483648
    return self.seed // 65536 % n
end

-- the tile's kind, read once (its water taken as it is found)
function S:kind(k)
    local c = self.class[k]
    if c then return c end
    local x, y, z = at(k)
    local v, depth, sink = self.read(x, y, z)
    c = v or SOLID
    self.class[k] = c
    self.d[k] = self.d[k] or 0
    if sink and c ~= SOLID then self.sink[k] = true end
    if depth and depth > 0 and c ~= SOLID then self:put(k, depth) end
    return c
end

function S:put(k, v)
    self.d[k] = v
    if v > 0 and not self.listed[k] then
        self.listed[k] = true
        table.insert(self.list, k)
    end
end

-- rule 3: the nearest tile with room, through full ones, no higher than level `top`
function S:push(from, top)
    local known = self.reach[top]
    if not known then known = {}; self.reach[top] = known end
    local t = known[from]
    if t and self.d[t] < FULL then return t end
    if t == false then return nil end
    local seen, q, h, found = {[from] = true}, {from}, 1, nil
    local function look(n)
        if seen[n] or self:kind(n) == SOLID then return end
        seen[n] = true
        if self.sink[n] or self.d[n] < FULL then found = n return true end
        q[#q + 1] = n
    end
    while h <= #q and not found do
        local c = q[h]
        h = h + 1
        if look(c - K) or look(c + K) or look(c + 1) or look(c - 1) then break end
        if self:kind(c) == FALL and look(c - KK) then break end
        if (c // KK) + 1 <= top and self:kind(c + KK) == FALL and look(c + KK) then break end
    end
    known[from] = found or false         -- (for this tile alone: another's nearest may be another)
    return found
end

-- a full tile among full ones (or rock) has nowhere to go: looked at again a few steps later (speed only)
function S:snug(k, v)
    if v < FULL then return false end
    local till = self.snugs[k]
    if till and till > self.steps then return true end
    for e = 1, 8 do
        local o = k + DX[e] + DY[e] * K
        if self:kind(o) ~= SOLID and (self.d[o] < FULL or self.sink[o]) then return false end
    end
    self.snugs[k] = self.steps + 5
    return true
end

local function pour(s, k, n, top)          -- n of water pushed in at a full tile; what found no room comes back
    while n > 0 do
        local t = s:push(k, top)
        if not t then return n end
        local m = s.sink[t] and n or math.min(n, FULL - s.d[t])
        if s.sink[t] then s.drained = s.drained + m else s:put(t, s.d[t] + m) end
        n = n - m
    end
    return 0
end

function S:step()
    self.steps, self.reach = self.steps + 1, {}
    local d = self.d
    for _, c in ipairs(self.src) do
        if c.rate and self:kind(c.k) ~= SOLID then
            c.owed = c.owed + c.rate
            local n = math.min(c.owed // 1 | 0, FULL)
            local m = math.min(n, FULL - d[c.k])
            if m > 0 then self:put(c.k, d[c.k] + m) end
            local left = m < n and pour(self, c.k, n - m, c.top) or 0
            c.owed, self.added = c.owed - n, self.added + n - left
        elseif self:kind(c.k) ~= SOLID then
            self.added = self.added + FULL - d[c.k]
            self:put(c.k, FULL)
            self.added = self.added + FULL - pour(self, c.k, FULL, c.top)
        end
    end
    for _, p in ipairs(self.pumps) do
        self:kind(p.from); self:kind(p.to)
        local n = d[p.from]
        if n > 1 then                       -- (0.112) the game's pumps want 2/7 at least
            local m = math.min(n, FULL - d[p.to])
            if m > 0 then self:put(p.to, d[p.to] + m) end
            local left = n - m
            if left > 0 and m == 0 then left = pour(self, p.to, left, p.top) end
            d[p.from] = left
        end
    end
    local list, n = self.list, #self.list
    local first = n > 0 and self:rnd(n) or 0
    for i = 0, n - 1 do
        local k = list[(first + i) % n + 1]
        local v = d[k]
        if v > 0 and self:kind(k) == FALL then
            local b = k - KK
            if self:kind(b) ~= SOLID then
                local m = math.min(v, FULL - d[b])
                if m > 0 then
                    self:put(b, d[b] + m)
                    v = v - m
                else v = pour(self, b, v, b // KK) end
                d[k] = v
            end
        end
        if v > 0 then
            local a = self:rnd(8) + 1
            for j = 0, self:snug(k, v) and -1 or 2 do
                local e = (a + j * 3 - 1) % 8 + 1
                local o = k + DX[e] + DY[e] * K
                if self:kind(o) ~= SOLID then
                    local w = d[o]
                    if self.sink[o] then
                        self.drained, v = self.drained + v, 0
                    elseif w < v then
                        local sum = v + w
                        local lo = sum // 2
                        if sum % 2 == 0 then w, v = lo, lo elseif self:rnd(2) == 0 then w, v = lo + 1, lo else w, v = lo, lo + 1 end
                        self:put(o, w)
                    end
                    d[k] = v
                    if v == 0 then break end
                end
            end
            -- (0.112) a film over full water does not dry up
            if v == 1 and self:rnd(self.dry) == 0 and not (self:kind(k) == FALL and d[k - KK] == FULL) then d[k] = 0; self.dried = self.dried + 1 end
        end
    end
    for k in pairs(self.sink) do
        if d[k] > 0 then self.drained = self.drained + d[k]; d[k] = 0 end
    end
    if self.steps % 16 == 0 then              -- the dry ones off the list
        local keep = {}
        for _, k in ipairs(list) do if d[k] > 0 then keep[#keep + 1] = k else self.listed[k] = nil end end
        self.list = keep
    end
end

function S:run(steps, watch)
    for _ = 1, steps do
        self:step()
        if self.pause then self.pause() end
        if watch and watch(self) then return true end
    end
    return false
end

function S:depth(x, y, z) return self.d[key(x, y, z)] or 0 end

-- the mean depth of every tile wet in these steps, the deepest seen, and in and out a step
function S:settle(steps)
    local sum, most, add, out = {}, {}, self.added, self.drained
    self:run(steps, function(s)
        for _, k in ipairs(s.list) do
            local v = s.d[k]
            if v > 0 then sum[k] = (sum[k] or 0) + v; if v > (most[k] or 0) then most[k] = v end end
        end
    end)
    for k, v in pairs(sum) do sum[k] = v / steps end
    return {mean = sum, most = most, inflow = (self.added - add) / steps, outflow = (self.drained - out) / steps}
end
