--@module = true
PART_VERSION = '0.110.0'
-- ai-dig-stale (0.114, brain/dig_stale.py; asked through ai-feat-works_finish): marked digging that nobody touches.
--
-- The fourth game (25 Dec 2026, fort B): the refuge's 147 tiles, one tile wide where they begin, were marked on
-- 24 Malachite at the game's own level 4, as were two quarries (82 tiles) and a storage level (96) nearer the miners.
-- Those were dug first; the first tile of the refuge fell 26 to 30 days later. Levels and water works have a watch of
-- their own (brain/dig_owner.py, f_works_finish); all other digging had none.
--
-- Once a game day every tile marked or with a dig job is put together with its neighbours to one patch. A patch's
-- clock begins anew when one of its tiles is dug; a mark taken off, or put on beside it, changes nothing.
--   rows()    patches nobody touched for ROW_DAYS: {at, x, y, z, tiles, days, pri, of, near, jobs, held, cause}
--             of: defence:<id>, project:<id>, work:<id>, or nil; cause: marker | unreached | burrow | stone | taken |
--             no_job | waits (nil: could not be read)
--   act(a)    dig_stale {at, pri = 1-7}: the patch's level raised, the jobs nobody holds made anew at it;
--             {at, first = true}: the jobs in reach "do now" (ai-feat-donow, class digs); turn = true (0.116): one of them,
--             with a place before the orders' (class digturn), for a patch that found none free
--   move(id)  a defence work given another place
--   low(tiles)   make-work digging marked at LOW, after all that is wanted
-- A channel, and a patch by water or warm stone, is only told: they have rules of their own. Before anything is changed
-- every tile of the patch is looked at, not only the NEAR_MAX of the report, and whose each one is. A defence work's
-- digging beside a project's or a water work's is a patch of its own; any other tile that touches theirs counts as theirs.

KEY = 'ai-overseer/dig-stale'
DAY = 1200
ROW_DAYS, ROWS_MAX = 3, 12
LOOK_OURS, LOOK_OTHERS = 60, 6 -- patches looked at for the rows: those something could be done about (till there are enough), and the others
KEEP_OTHERS = 4                -- rows kept for what is only told
SAVED_MAX = 40
TILES_MAX = 5000
NEAR_MAX = 60                  -- tiles in reach looked at for warm or damp stone
FIRST_MAX = 2
SHUN_MAX = 12
WANTED, LOW = 3, 6             -- the defence's own digging; exploratory tunnels and veins for idle miners (DF's own level is 4)
KEYS = {Default = 'd', UpDownStair = 'i', DownStair = 'j', UpStair = 'u', Ramp = 'r', Channel = 'h'}
KINDS = {Dig = 'Default', DigChannel = 'Channel', CarveUpwardStaircase = 'UpStair', CarveDownwardStaircase = 'DownStair',
         CarveUpDownStaircase = 'UpDownStair', CarveRamp = 'Ramp'}

local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
local function reject(why) return {ok = false, rejected = true, error = why} end

S = S or {}                    -- tick, tile = {key -> patch id}, since = {patch id -> tick}, patches = {...}, holds = {key -> {id, tick}}

-- == the game (tests replace these) ==

GAME = GAME or {}
function GAME.tick() return U.abs_tick() end
function GAME.load() local r = U.site_get(KEY, {}) return type(r) == 'table' and r or {} end
function GAME.save(r) return U.site_put(KEY, r) end

local function event(block, make)
    local E = df.block_square_event_designation_priorityst
    for _, ev in ipairs(block.block_events) do if E:is_instance(ev) then return ev end end
    if not make then return nil end
    block.block_events:insert('#', {new = E})
    return block.block_events[#block.block_events - 1]
end

-- fn(x, y, z, kind, marker, level) for every tile marked for digging (a shrub's mark is a gatherer's, a tree's a woodcutter's:
-- DF keeps both in the same field), until it answers true
function GAME.marks(fn)
    local NO, SHRUB, TREE = df.tile_dig_designation.No, df.tiletype_shape.SHRUB, df.tiletype_material.TREE
    reqscript('ai-labor').each_designated(function(block)
        local des, ev, p = block.designation, false, block.map_pos
        for x = 0, 15 do
            local col = des[x]
            for y = 0, 15 do
                local dig = col[y].dig
                local a = dig ~= NO and df.tiletype.attrs[block.tiletype[x][y]]
                if a and a.shape ~= SHRUB and a.material ~= TREE then
                    if ev == false then ev = event(block) end
                    local n = ev and ev.priority[x][y] or 0
                    if fn(p.x + x, p.y + y, p.z, df.tile_dig_designation[dig], block.occupancy[x][y].dig_marked == true, n > 0 and n // 1000 or 4) then return true end
                end
            end
        end
    end)
end
-- {key = {job, kind, held}} of every dig job
function GAME.jobs()
    local out = {}
    for k, j in pairs(B().job_tiles(true)) do          -- (afresh: one taken off the list at this same tick is freed)
        local kind = KINDS[df.job_type[j.job_type]]
        if kind then out[k] = {job = j, kind = kind, held = not B().job_unheld(j)} end
    end
    return out
end
function GAME.level(x, y, z) return reqscript('ai-feat-dig_crew').GAME.priority(x, y, z) end
function GAME.set_level(x, y, z, n)
    local block = dfhack.maps.getTileBlock(x, y, z)
    event(block, true).priority[x % 16][y % 16] = n * 1000
    block.flags.designated = true                    -- (DF looks the block over again and makes the jobs it lacks)
end
function GAME.wall(x, y, z) local t = B().tile_info(x, y, z) return t == nil or t.shape == 'WALL' end
function GAME.home() return reqscript('ai-defence-audit').home_group() end
function GAME.reach(t, home) return reqscript('ai-feat-dig_crew').in_reach({x = t.x, y = t.y, z = t.z, kind = t.kind}, home) end
-- does DF call digging off here: warm, or water or an aquifer beside it?
-- (one that can't be read: yes). seen: what was read already, for many tiles in one go
function GAME.bad_rock(x, y, z, seen)
    seen = seen or {}
    local function info(a, b, c)
        local k = key(a, b, c)
        if seen[k] == nil then seen[k] = B().tile_info(a, b, c) or false end
        return seen[k]
    end
    local t = info(x, y, z)
    if not t or t.warm or t.aquifer then return true end
    for dz = -1, 1 do for dy = -1, 1 do for dx = -1, 1 do
        local n = info(x + dx, y + dy, z + dz)
        if n and (n.liquid or n.aquifer) then return true end
    end end end
    return false
end
-- is every miner kept to a burrow, and this tile in none of theirs?
function GAME.fenced(x, y, z)
    local n = 0
    for _, u in ipairs(U.citizens(true)) do
        if u.status.labors[df.unit_labor.MINE] and u.military.squad_id == -1 then
            if #u.burrows == 0 then return false end
            for _, id in ipairs(u.burrows) do
                local b = df.burrow.find(id)
                if b and dfhack.burrows.isAssignedTile(b, xyz2pos(x, y, z)) then return false end
            end
            n = n + 1
        end
    end
    return n > 0
end
-- whose tile: {key = id}, and true when a project's could not be read
function GAME.owners()
    local out = {}
    pcall(function() for _, c in ipairs(defence_cells()) do out[key(c.x, c.y, c.z)] = 'defence:' .. c.id end end)
    local ok = pcall(function()
        local b = B()
        for _, p in ipairs(b.load_projects().list) do      -- (0.118t: it read `projects`, which is no field: no level's tile was known for one)
            if p.phase == 'dig' then
                local a = b.anchor_of(p)
                for x, col in pairs(b.layouts.tiles_from_dig(b.cells_of(p, 'dig'))) do
                    for y in pairs(col) do out[key(a.x + x, a.y + y, p.z)] = 'project:' .. p.id end
                end
                for _, c in ipairs(b.way_tiles(p)) do out[key(c.x, c.y, c.z)] = 'project:' .. p.id end
            end
        end
    end)
    return out, not ok
end
function GAME.work_at(x, y, z) return reqscript('ai-feat-works_finish').at(x, y, z) end
-- the water works' ground read afresh: false when a part of it could not be
function GAME.works_known()
    local W = reqscript('ai-feat-works_finish')
    W.forget()
    return W.known()
end
function GAME.renew(at, n) return B().renew_dig_at(at, n) end
function GAME.let_go(job) local w = dfhack.job.getWorker(job) return w and U.drop_job(w) end
function GAME.first(jobs, turn) return reqscript('ai-feat-donow').want(turn and 'digturn' or 'digs', jobs, {whole = true}) end

-- == the defence's works (ai-defence-works) ==

local function WK() return reqscript('ai-defence-works') end
local function layout_of(w) return reqscript('ai-defence-plans').LAYOUTS[w.kind](w.site) end
function GAME.unmark(cells) local W = reqscript('ai-waterworks'); W.undesignate(cells); W.cancel_dig_jobs(cells) end

-- the tiles of every work still to be dug: {x, y, z, id}
function defence_cells()
    local out = {}
    for id, w in pairs(WK().GAME.load().works or {}) do
        pcall(function()
            for _, c in ipairs(w.site and not w.done and layout_of(w).digs or {}) do
                if c.k == 'd' then table.insert(out, {x = c.x, y = c.y, z = c.z, id = id}) end
            end
        end)
    end
    return out
end

-- Marked for weeks and no miner can get to it, or DF calls it off: its marks taken off and another place looked for
-- (its ground is shunned: ai-defence-works find). Only while nothing of it is dug
function move(id, dry)
    local d = WK().GAME.load()
    local w = (d.works or {})[id]
    if not w or not w.site or w.given_up then return reject('no place was chosen for it') end
    local L = layout_of(w)
    for _, c in ipairs(L.digs) do
        local t = WK().GAME.read(c.x, c.y, c.z)
        if not t or c.k == 'd' and t.shape ~= 'WALL' then return reject('a part of it is dug: it stays where it is') end
    end
    if dry then return {ok = true, dry_run = true, moved = true} end
    GAME.unmark(L.digs)
    d.shun = d.shun or {}
    for _, b in ipairs(L.boxes or {}) do table.insert(d.shun, b) end
    while #d.shun > SHUN_MAX do table.remove(d.shun, 1) end
    d.works[id] = nil
    WK().GAME.save(d)
    WK().HAD = d
    return {ok = true, moved = true, stage = 'search'}
end

-- == the patches ==

local NEXT = {{0, 0, 1}, {0, 0, -1}}
for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then table.insert(NEXT, {dx, dy, 0}) end end end

local function defence(of) return of ~= nil and of:find('^defence:') ~= nil end
-- another's: a project's or a water work's, which have a watch of their own
local function theirs(of) return of ~= nil and not defence(of) end
local function apart(a, b) return defence(a.of) and theirs(b.of) or defence(b.of) and theirs(a.of) end

local function read()
    local all, order = {}, {}
    local function put(x, y, z, kind, marker, n)
        local k = key(x, y, z)
        if not all[k] then
            all[k] = {x = x, y = y, z = z, k = k, kind = kind, marker = marker, pri = n}
            table.insert(order, k)
        end
        return all[k]
    end
    local jobs, full = GAME.jobs(), false
    GAME.marks(function(...)
        put(...)
        full = #order >= TILES_MAX
        return full
    end)
    for k, j in pairs(jobs) do
        local t = all[k]
        if not t and #order < TILES_MAX then
            local p = j.job.pos
            t = put(p.x, p.y, p.z, j.kind, false, GAME.level(p.x, p.y, p.z))
        end
        if t then t.job, t.held, t.marker = j.job, j.held, false end
    end
    table.sort(order, function(a, b)
        a, b = all[a], all[b]
        if a.z ~= b.z then return a.z < b.z end
        if a.y ~= b.y then return a.y < b.y end
        return a.x < b.x
    end)
    local owners, unread = {}, false
    if #order > 0 then owners, unread = GAME.owners() end
    for _, k in ipairs(order) do
        local t = all[k]
        local w = GAME.work_at(t.x, t.y, t.z)
        t.of = w and 'work:' .. w or owners[k]
    end
    S.unread = unread or nil
    return all, order, full
end

function scan()
    local now = GAME.tick()
    local all, order, full = read()
    local was, since, dug = S.tile or {}, S.since or {}, {}
    if S.tick and now < S.tick then was, since, S.tile, S.holds = {}, {}, nil, nil end          -- (an older save)
    local holds = {}                                 -- since when the same job has been in somebody's hands
    for _, k in ipairs(order) do
        local t, h = all[k], (S.holds or {})[k]
        if t.held then
            holds[k] = h and h.id == t.job.id and h or {id = t.job.id, tick = now}
            t.long = now - holds[k].tick >= DAY
        end
    end
    S.holds = holds
    if not S.tile then
        since, was = {}, {}
        for i, r in ipairs(GAME.load().patches or {}) do
            if tonumber(r.since) and r.since <= now then was[r.at], since[i] = i, r.since end
        end
    elseif not full then
        for k, id in pairs(was) do
            if not all[k] then
                local x, y, z = k:match('^(%-?%d+),(%-?%d+),(%-?%d+)$')
                if not GAME.wall(tonumber(x), tonumber(y), tonumber(z)) then dug[id], S.dug = true, (S.dug or 0) + 1 end
            end
        end
    end
    local patches, tile, clocks = {}, {}, {}
    for _, k0 in ipairs(order) do
        if not tile[k0] then
            local id = #patches + 1
            local p = {id = id, tiles = {}, since = now, at = k0}
            local q, head, moved = {all[k0]}, 1, false
            tile[k0] = id
            while head <= #q do
                local t = q[head]
                head = head + 1
                table.insert(p.tiles, t)
                local o = was[t.k]
                if o then
                    if dug[o] then moved = true elseif since[o] then p.since = math.min(p.since, since[o]) end
                end
                for _, d in ipairs(NEXT) do
                    local k = key(t.x + d[1], t.y + d[2], t.z + d[3])
                    if all[k] and not tile[k] and not apart(t, all[k]) then tile[k] = id; table.insert(q, all[k]) end
                end
            end
            if moved then p.since = now end
            patches[id], clocks[id] = p, p.since
        end
    end
    S.tick, S.tile, S.since, S.patches, S.marks = now, tile, clocks, patches, #order
    -- kept over a load: the patches that stand already
    local keep, sig = {}, {}
    for _, p in ipairs(patches) do if now - p.since >= DAY then table.insert(keep, {at = p.at, since = p.since}) end end
    table.sort(keep, function(a, b) if a.since ~= b.since then return a.since < b.since end return a.at < b.at end)
    while #keep > SAVED_MAX do table.remove(keep) end
    for _, r in ipairs(keep) do table.insert(sig, r.at .. '/' .. r.since) end
    sig = table.concat(sig, ' ')
    if sig ~= S.sig and (sig ~= '' or S.sig ~= nil) and GAME.save({patches = keep}) ~= false then S.sig = sig end
end

local function row(p, home, seen)
    local r = {at = p.at, tiles = #p.tiles, days = (S.tick - p.since) // DAY, near = 0, jobs = 0, held = 0}
    local marker, looked, sound, channel, long = 0, 0, 0, 0, false
    r.x, r.y, r.z = p.tiles[1].x, p.tiles[1].y, p.tiles[1].z
    for _, t in ipairs(p.tiles) do
        if t.marker then marker = marker + 1 end
        if t.job then r.jobs = r.jobs + 1 end
        if t.held then r.held, long = r.held + 1, long or t.long end
        if t.kind == 'Channel' then channel = channel + 1 end
        r.pri = math.min(r.pri or 9, t.pri)
        if not r.of or theirs(t.of) and not theirs(r.of) then r.of = t.of end
        if looked < NEAR_MAX and home and home ~= 0 and GAME.reach(t, home) then
            looked = looked + 1
            if looked == 1 then r.x, r.y, r.z = t.x, t.y, t.z end          -- (where its digging would begin)
            if not GAME.bad_rock(t.x, t.y, t.z, seen) then sound = sound + 1 end
        end
    end
    r.near, r.channel = looked, channel > 0 or nil
    r.wet = looked > sound or nil
    r.fresh = r.held > 0 and not long or nil         -- (0.116c: `act` says no while a miner has only just taken it)
    if marker == #p.tiles then r.cause = 'marker'
    elseif home and home ~= 0 then
        r.cause = looked == 0 and 'unreached' or GAME.fenced(r.x, r.y, r.z) and 'burrow' or sound == 0 and 'stone'
            or r.held > 0 and 'taken' or r.jobs == 0 and 'no_job' or 'waits'
    end
    return r
end

-- could anything be done about it: a defence work's, nobody's, or only told (another's, marks alone, a channel)
local function class(p)
    local def, marker = false, true
    for _, t in ipairs(p.tiles) do
        if theirs(t.of) or t.kind == 'Channel' then return 'told' end
        def, marker = def or defence(t.of), marker and t.marker
    end
    return marker and 'told' or def and 'defence' or 'nobody'
end
-- does brain/dig_stale.py _ask do something about such a row?
local function helped(r)
    if theirs(r.of) or r.channel then return false end         -- (only told: `act` refuses them)
    if r.cause == 'unreached' or r.cause == 'stone' then return defence(r.of) end
    return (r.cause == 'waits' or r.cause == 'no_job' or r.cause == 'taken') and r.pri < LOW - 1 and not r.wet
end

function rows()
    local now = GAME.tick()
    if not S.tick or now < S.tick or now - S.tick >= DAY then scan(); S.rows = nil end
    if S.rows then return S.rows end
    local old, out = {}, {}
    for _, p in ipairs(S.patches) do if S.tick - p.since >= ROW_DAYS * DAY then table.insert(old, p) end end
    table.sort(old, function(a, b) if a.since ~= b.since then return a.since < b.since end return #a.tiles > #b.tiles end)
    if #old > 0 then
        -- the refuge's first, then what is nobody's; what is only told gets the places it is kept and those left over
        local home, seen, ours, others, first, rest = GAME.home(), {}, {}, {}, {}, {}
        for _, own in ipairs({true, false}) do
            for _, p in ipairs(old) do
                local c = class(p)
                if c == (own and 'defence' or 'nobody') then table.insert(ours, p) elseif own and c == 'told' then table.insert(others, p) end
            end
        end
        local function look(l, most)
            for i = 1, math.min(#l, most) do
                if #first >= ROWS_MAX then return end
                local r = row(l[i], home, seen)
                table.insert(helped(r) and first or rest, {r = r, since = l[i].since, n = #first + #rest})
            end
        end
        look(others, LOOK_OTHERS)
        look(ours, LOOK_OURS)
        local function by_age(a, b) if a.since ~= b.since then return a.since < b.since end return a.n < b.n end
        table.sort(rest, by_age)
        local pick, kept = {}, math.max(ROWS_MAX - #first, math.min(#rest, KEEP_OTHERS))
        for i = 1, math.min(#first, ROWS_MAX - math.min(#rest, KEEP_OTHERS)) do table.insert(pick, first[i]) end
        for i = 1, math.min(#rest, kept) do table.insert(pick, rest[i]) end
        table.sort(pick, by_age)
        for _, v in ipairs(pick) do table.insert(out, v.r) end
    end
    S.rows = out
    return out
end

-- == the mend ==

function act(a)
    local n = a.pri ~= nil and math.tointeger(tonumber(a.pri)) or nil
    if type(a.at) ~= 'string' or not (a.first == true or n and n >= 1 and n <= 7) then return reject('dig_stale needs at, and pri 1-7 or first') end
    local known = select(2, pcall(GAME.works_known)) == true
    scan()
    S.rows = nil
    local p = S.patches[S.tile[a.at] or 0]
    if not p then return reject('nothing is marked for digging there any more') end
    if not known or S.unread then return reject('whose digging it is could not be read: left alone') end
    if S.tick - p.since < ROW_DAYS * DAY then return reject('it is being dug again') end
    local seen = {}
    local r = row(p, GAME.home(), seen)
    if theirs(r.of) then return reject('that digging has a watch of its own (' .. r.of .. ')') end
    if r.channel or r.wet then return reject('a channel, or stone by water or magma: left to its own rules') end
    if r.cause ~= 'waits' and r.cause ~= 'no_job' and r.cause ~= 'taken' then return reject('no level helps it: ' .. tostring(r.cause or 'the way there could not be read')) end
    if n and r.pri < n then return reject('it goes sooner already (level ' .. r.pri .. ')') end
    local long = false
    for _, t in ipairs(p.tiles) do
        long = long or t.long
        local okb, bad = pcall(GAME.bad_rock, t.x, t.y, t.z, seen)
        if not okb or bad ~= false then return reject('a tile of it lies by water or magma, or could not be read: left to its own rules') end
    end
    if r.held > 0 and not long then return reject('a miner has just taken it') end
    local out = {ok = true, dry_run = a.dry_run == true or nil, tiles = r.tiles, cause = r.cause, pri = n}
    if a.first == true then
        local jobs, home, most = {}, GAME.home(), a.turn == true and 1 or FIRST_MAX
        for _, t in ipairs(p.tiles) do
            if #jobs < most and t.job and not t.held and GAME.reach(t, home) then table.insert(jobs, t.job) end
        end
        if #jobs == 0 then return reject('the game has made no job of it that waits for a miner') end
        if a.dry_run then out.first = #jobs return out end
        local w = GAME.first(jobs, a.turn == true)
        -- (0.116) 171 of 288 such steps in the five forts of 26 Dec marked nothing new: marked before, or no turn yet?
        out.first, out.already, out.waiting = w.first, w.already, w.waiting
        out.on = 0                                    -- (how many have their place now, whoever marked them)
        for _, j in ipairs(jobs) do if j.flags and j.flags.do_now then out.on = out.on + 1 end end
        return out
    end
    if a.dry_run then return out end
    local at = {}
    for _, t in ipairs(p.tiles) do
        if not t.marker then                      -- (a marker is somebody's plan: not ours to set going)
            GAME.set_level(t.x, t.y, t.z, n)
            if KEYS[t.kind] then at[t.k] = KEYS[t.kind] end
        end
    end
    if r.cause == 'taken' then
        out.freed = 0
        for _, t in ipairs(p.tiles) do
            if t.long and select(2, pcall(GAME.let_go, t.job)) == true then out.freed = out.freed + 1 end
        end
    end
    out.renewed = GAME.renew(at, n)
    S.tick = GAME.tick()
    return out
end

-- (works_finish_stale_on, told by works_mode)
function is_on()
    local ok, on = pcall(function() return reqscript('ai-feat-works_finish').record().wanted == true end)
    return ok and on
end

-- make-work: these tiles, marked a moment ago, after all other digging
function low(tiles)
    if not is_on() then return end
    for _, t in ipairs(tiles) do pcall(GAME.set_level, t.x, t.y, t.z, LOW) end
end

-- (0.117) {tiles dug since the scripts were loaded, tiles marked now}: whatever was marked at one day's look and open at the next
function count() return S.dug or 0, S.marks or 0 end

function forget() S = {} end
