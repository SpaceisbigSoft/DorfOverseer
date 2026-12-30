--@ module = true
-- Judge air breaches and access changes for one cut.

local up = {STAIR_UP = true, STAIR_UPDOWN = true}
local down = {STAIR_DOWN = true, STAIR_UPDOWN = true}
local shape = {
    dig = 'FLOOR', channel = 'EMPTY', ramp = 'RAMP', up = 'STAIR_UP',
    down = 'STAIR_DOWN', updown = 'STAIR_UPDOWN', wall = 'WALL', floor = 'FLOOR',
}

local function after(C, x, y, z, only)
    local t = C.after(x, y, z, only)
    if t then return t end
    local c = C.cell[C.key(x, y, z)]
    if c and (not only or only(c)) then
        return {shape = shape[c.op], material = '', depth = 0, changed = true}
    end
end

local function beside(x, y, visit)
    for dx = -1, 1 do
        for dy = -1, 1 do
            if dx ~= 0 or dy ~= 0 then visit(x + dx, y + dy) end
        end
    end
end

local function stair(C, t, direction)
    return C.walkable(t) and direction[t.shape]
end

local function steps(C, read, p, visit)
    local x, y, z = p.x, p.y, p.z
    local t = read(x, y, z)
    if not C.walkable(t) then return end
    if up[t.shape] and stair(C, read(x, y, z + 1), down) then visit(x, y, z + 1) end
    if down[t.shape] and stair(C, read(x, y, z - 1), up) then visit(x, y, z - 1) end
    local rise = t.shape == 'RAMP' and C.open_air(read(x, y, z + 1))
    beside(x, y, function(nx, ny)
        local level = read(nx, ny, z)
        if C.walkable(level) then visit(nx, ny, z) end
        if rise and C.walkable(read(nx, ny, z + 1)) then visit(nx, ny, z + 1) end
        if C.open_air(level) then
            local lower = read(nx, ny, z - 1)
            if C.walkable(lower) and lower.shape == 'RAMP' then visit(nx, ny, z - 1) end
        end
    end)
end

function air(C)
    local opened, seen = {}, {}
    local function read(x, y, z)
        local c = C.cell[C.key(x, y, z)]
        if not (c and c.gate) then return after(C, x, y, z) end
    end
    -- A stair cut through a standing floor opens what lies under it; one that was a stair already opens nothing new
    -- unless it now meets open space there.
    local function cuts_down(c, b)
        if c.op ~= 'down' and c.op ~= 'updown' then return false end
        if not (up[b.shape] or down[b.shape]) then return true end
        local under = C.before(c.x, c.y, c.z - 1)
        return under ~= nil and not C.solid(under) and not (up[under.shape] or down[under.shape])
    end
    for _, c in ipairs(C.cells) do
        if not c.gate then
            local b = C.before(c.x, c.y, c.z)
            if c.op == 'channel' or (b and (b.shape == 'WALL' or cuts_down(c, b)) and not C.solid(read(c.x, c.y, c.z))) then
                opened[C.key(c.x, c.y, c.z)] = c
                if c.op == 'channel' then
                    local bk = C.key(c.x, c.y, c.z - 1)
                    local bc, bb = C.cell[bk], C.before(c.x, c.y, c.z - 1)
                    if not (bc and bc.gate) and bb and bb.shape == 'WALL' and not C.solid(read(c.x, c.y, c.z - 1)) then
                        opened[bk] = opened[bk] or {x = c.x, y = c.y, z = c.z - 1, op = 'ramp'}
                    end
                end
            elseif not b and not C.solid(read(c.x, c.y, c.z)) then
                C.unknown('AIR', c.x, c.y, c.z, 'the original tile is unknown')
            end
        end
    end
    for _, first in ipairs(C.cells) do
        local k = C.key(first.x, first.y, first.z)
        if opened[k] and not seen[k] then
            local queue, head, missing, outer, inner = {first}, 1, {}
            seen[k] = true
            local function join(x, y, z)
                local key = C.key(x, y, z)
                if opened[key] and not seen[key] then
                    seen[key], queue[#queue + 1] = true, opened[key]
                end
            end
            local function contact(x, y, z, own, above)
                local key = C.key(x, y, z)
                local c = C.cell[key]
                if not own and (opened[key] or (c and c.gate)) then return end
                local b = C.before(x, y, z)
                if not own and C.solid(read(x, y, z)) then return end
                if not b then
                    if not missing[key] then
                        missing[key] = true
                        C.unknown('AIR', x, y, z, 'the air contact is unknown')
                    end
                elseif not C.solid(b) and
                    (above == nil or C.open_air(b) or (above and (up[b.shape] or down[b.shape]))) then
                    if b.outside or b.feature then
                        outer = outer or {x, y, z}
                    elseif C.walkable(b) then
                        inner = true
                    end
                end
            end
            while head <= #queue do
                local p = queue[head]
                head = head + 1
                local x, y, z = p.x, p.y, p.z
                local t = read(x, y, z)
                beside(x, y, function(nx, ny)
                    join(nx, ny, z)
                    contact(nx, ny, z)
                end)
                steps(C, read, p, function(nx, ny, nz)
                    if nz ~= z then join(nx, ny, nz) end
                end)
                local higher = opened[C.key(x, y, z + 1)]
                if higher and higher.op == 'channel' and C.open_air(read(x, y, z + 1)) then join(x, y, z + 1) end
                if p.op == 'channel' then
                    if C.open_air(t) then join(x, y, z - 1) end
                    contact(x, y, z, true)
                elseif down[t.shape] then
                    contact(x, y, z, true)
                end
                contact(x, y, z + 1, false, up[t.shape] == true)
                if p.op == 'channel' or down[t.shape] then contact(x, y, z - 1) end
            end
            if outer and inner then
                C.fault('AIR', outer[1], outer[2], outer[3], 'open air reaches the fort without a gate')
            end
        end
    end
end

function way(C)
    local before, shafts = C.before, C.opts.stairs or {}
    local function full(x, y, z) return after(C, x, y, z) end
    local function shaft(p, read, skip)
        for _, s in ipairs(shafts) do
            if p.z >= s.z_bottom and p.z <= s.z_top then
                for _, step in ipairs(s.steps or {{0, 0}}) do
                    if p.x == s.x + step[1] and p.y == s.y + step[2] then
                        if not read then return true end
                        -- a shaft this cut closes a piece of leads out by its top only: its foot is no way any more
                        if skip and skip[s] then return p.z == s.z_top end
                        local t = read(p.x, p.y, p.z)
                        if (p.z < s.z_top and up[t.shape] and stair(C, read(p.x, p.y, p.z + 1), down))
                            or (p.z > s.z_bottom and down[t.shape] and stair(C, read(p.x, p.y, p.z - 1), up)) then
                            return true
                        end
                    end
                end
            end
        end
        return false
    end

    local work, tiles, seen = {}, {}, {}
    local function add(x, y, z, c)
        local k = C.key(x, y, z)
        if not tiles[k] then
            tiles[k] = {x = x, y = y, z = z, k = k, owners = {}}
            work[#work + 1] = tiles[k]
        end
        local owners = tiles[k].owners
        owners[#owners + 1] = c
    end
    for _, c in ipairs(C.cells) do
        add(c.x, c.y, c.z, c)
        if c.op == 'ramp' then add(c.x, c.y, c.z + 1, c) end
        if c.op == 'channel' then
            local b = before(c.x, c.y, c.z - 1)
            if b and b.shape == 'WALL' then add(c.x, c.y, c.z - 1, c) end
        end
    end
    for _, p in ipairs(work) do
        if not seen[p.k] and C.walkable(full(p.x, p.y, p.z)) then
            local queue, head, reached = {p}, 1, false
            seen[p.k] = true
            while head <= #queue do
                local q = queue[head]
                head = head + 1
                reached = reached or shaft(q) or full(q.x, q.y, q.z) == before(q.x, q.y, q.z)
                steps(C, full, q, function(x, y, z)
                    local k = C.key(x, y, z)
                    if tiles[k] then
                        if not seen[k] then seen[k], queue[#queue + 1] = true, tiles[k] end
                    elseif full(x, y, z) == before(x, y, z) then
                        reached = true
                    end
                end)
            end
            if not reached then
                for _, q in ipairs(queue) do
                    if not C.walkable(before(q.x, q.y, q.z)) then
                        C.fault('WAY', q.x, q.y, q.z, 'cut off from the stairs')
                    end
                end
            end
        end
    end

    local closing, closed, marked, single = {}, {}, {}, {}
    local function mark(c, p)
        closing[c] = true
        local k = C.key(p.x, p.y, p.z)
        if not marked[k] then marked[k], closed[#closed + 1] = p, p end
    end
    local function ramp_exit(p)
        local b, exit = before(p.x, p.y, p.z), false
        if b and b.shape == 'RAMP' then
            steps(C, before, p, function(_, _, z) if z > p.z then exit = true end end)
        end
        return exit
    end
    for _, p in ipairs(work) do
        local x, y, z = p.x, p.y, p.z
        local b, a = before(x, y, z), full(x, y, z)
        local function loses(t)
            return C.walkable(b) and (not C.walkable(t)
                or (up[b.shape] and not up[t.shape] and stair(C, before(x, y, z + 1), down))
                or (down[b.shape] and not down[t.shape] and stair(C, before(x, y, z - 1), up))
                or (b.shape == 'RAMP' and t.shape ~= 'RAMP' and ramp_exit(p)))
        end
        local ramp = {x = x, y = y, z = z - 1}
        local lost = loses(a)
        local blocked = C.open_air(b) and not C.open_air(a) and ramp_exit(ramp)
        if lost or blocked then
            for _, c in ipairs(p.owners) do
                local t = a
                if #p.owners > 1 then
                    single[c] = single[c] or function(cell) return cell == c end
                    t = after(C, x, y, z, single[c])
                end
                if lost and loses(t) then mark(c, p) end
                if blocked and not C.open_air(t) then mark(c, ramp) end
            end
        end
    end
    if #closed == 0 then return end
    local function only(c) return closing[c] == true end
    local function half(x, y, z) return after(C, x, y, z, only) end

    local starts, done_closed = nil, {}
    for _, p in ipairs(closed) do
        local pk = C.key(p.x, p.y, p.z)
        if not done_closed[pk] then
            local left, comp, chead, skip = 6000, {p}, 1, {}
            done_closed[pk] = true
            local targets, wanted, parts, half_seen, full_seen = {}, {}, {}, {}, {}
            while chead <= #comp do
                local cp = comp[chead]
                chead = chead + 1
                for _, s in ipairs(shafts) do
                    if cp.z >= s.z_bottom and cp.z <= s.z_top then
                        for _, st in ipairs(s.steps or {{0, 0}}) do
                            if cp.x == s.x + st[1] and cp.y == s.y + st[2] then skip[s] = true end
                        end
                    end
                end
                steps(C, before, cp, function(x, y, z)
                    local k = C.key(x, y, z)
                    if marked[k] and not done_closed[k] then
                        done_closed[k], comp[#comp + 1] = true, marked[k]
                    elseif C.walkable(half(x, y, z)) and not wanted[k] then
                        wanted[k], targets[#targets + 1] = true, {x = x, y = y, z = z, k = k}
                    end
                end)
            end
            -- Keep the first flood's frontier when the local search runs out.
            local function flood(read, reached, seed, probe)
                local part, queue, head, met, anchored = {}, {}, 1, 0, false
                local function visit(x, y, z)
                    local k = C.key(x, y, z)
                    if reached[k] then
                        anchored = anchored or reached[k].safe
                    else
                        reached[k], queue[#queue + 1] = part, {x = x, y = y, z = z}
                        if wanted[k] then met = met + 1 end
                    end
                end
                visit(seed.x, seed.y, seed.z)
                while head <= #queue and met < #targets and (not anchored or head <= probe) and left > 0 do
                    local q = queue[head]
                    head, left = head + 1, left - 1
                    anchored = anchored or shaft(q, read, skip)
                    if not anchored or head <= probe then steps(C, read, q, visit) end
                end
                part.safe = anchored or met == #targets
                part.capped = not part.safe and head <= #queue
                return part
            end
            if #targets > 1 then
                local need_starts = false
                for _, q in ipairs(targets) do
                    if not half_seen[q.k] then
                        local part = flood(half, half_seen, q, #parts == 0 and 600 or 0)
                        parts[#parts + 1] = part
                        if part.capped then
                            C.unknown('WAY', p.x, p.y, p.z, 'the way search reached its limit')
                        elseif not part.safe then
                            need_starts = true
                        end
                    end
                end
                if need_starts then
                    starts = starts or C.starts()
                    for _, s in ipairs(starts) do
                        local k = C.key(s.x, s.y, s.z)
                        local part = half_seen[k]
                        if part and not part.safe and not part.capped and part.fixed ~= false then
                            local restored = full_seen[k]
                            if not restored and C.walkable(full(s.x, s.y, s.z)) then
                                restored = flood(full, full_seen, s, 0)
                            end
                            if restored and restored.capped then
                                if not restored.reported then
                                    restored.reported = true
                                    C.unknown('WAY', p.x, p.y, p.z, 'the completed way search reached its limit')
                                end
                            else
                                part.fixed = restored ~= nil and restored.safe
                            end
                        end
                    end
                    for _, part in ipairs(parts) do
                        if part.fixed ~= nil then
                            local words = part.fixed and 'the new way must stand before the old one is closed' or 'the way to the stairs is cut'
                            C.fault('WAY', p.x, p.y, p.z, words, part.fixed or nil)
                        end
                    end
                end
            end
        end
    end
end
