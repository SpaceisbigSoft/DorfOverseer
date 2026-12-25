-- ai-bodies (0.110 2.4): the dead that lie about the fort and what is marked for the dump, seen to
-- the day they lie there and not when they smell.
--
-- Night of 24 Dec: `clear_miasma` answered "done" for 1,158 marks and the dump stood empty in every report of A
-- (66, 68, 78 marked, 0 dumped; 14 DumpItem jobs, none taken). Two causes read in the reports:
--   * what it marked was mostly no rot at all: of the 59 marked things near the miasma 57 were bones, skulls,
--     hooves and hair (dry: DF never rots them), lying in the butcher's and the craftsdwarf's. A bone marked
--     for the dump is no bone for a strange mood or a craft: the fort counted 2 bones beside dozens of stacks;
--   * the rest stand last in the queue of 21 haulers with 60-125 jobs waiting, and DF drops and remakes them.
--
-- So, on the action `bodies_clear` (the brain's, each cycle something is due):
--   unmark  useful dry parts (bone, shell, wool...) up to KEEP_PARTS stacks: the refuse haulers' and the moods'
--   mark    a stranger's or an animal's body, part or remains lying loose indoors, and rotten food, at once
--   first   the dump jobs of what rots indoors before other work (ai-feat-donow, class bodies)
--   rot     what is still marked and lying after `indoor_days` indoors, `days` elsewhere: crumbled away, as
--           DFHack's deteriorate does it (dfhack.items.remove), each counted. Only bodies, parts, remains and rotten
--           food; never the fort's own dead, an artifact, an owned or a held thing, nor one a hauler has in hand
--
-- The first sight of each is kept in the save (`seen`). Off (bodies_mode on = false): nothing here acts and
-- ai-syndromes marks as it did before.
--@ module = true

local U = reqscript('ai-util')

KEY = 'ai-overseer/bodies'
DAY = 1200
KEEP_PARTS = 60          -- stacks of bone (and as many of each other useful part) kept from the dump
READ_MAX = 8000          -- items looked at a call at most
SEEN_MAX = 900           -- first sights kept
LIST_MAX = 12
BODY = {CORPSE = true, CORPSEPIECE = true, REMAINS = true}
FOOD = {MEAT = true, FISH = true, FISH_RAW = true, PLANT = true, PLANT_GROWTH = true, CHEESE = true, EGG = true,
        GLOB = true, FOOD = true}
-- item_body_component corpse_flags: what a dry part counts as; the ones a mood or a craft can take first
USEFUL = {'bone', 'shell', 'horn', 'pearl', 'hair_wool', 'yarn', 'tooth'}
DRY = {'bone', 'shell', 'horn', 'pearl', 'hair_wool', 'yarn', 'tooth', 'skull'}

local function flag(t, k)
    local ok, v = pcall(function() return t[k] end)
    return ok and v == true
end

function state()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    d.seen = type(d.seen) == 'table' and d.seen or {}
    return d
end

function on() return state().off ~= true end

-- a part's flags when it is a dry one: no whole body, not rotten, and not `rottable` (DF's own word: a severed arm has
-- bone in it and rots all the same); nil else
local function dry_flags(it, kind)
    if kind ~= 'CORPSEPIECE' then return nil end
    local ok, cf = pcall(function() return it.corpse_flags end)
    if not ok or cf == nil or flag(cf, 'unbutchered') or flag(cf, 'rottable') or flag(it.flags, 'rotten') then return nil end
    return cf
end

-- The useful dry part an item is ('bone', 'shell'...), or nil.
function useful(it, kind)
    local cf = dry_flags(it, kind)
    for _, k in ipairs(cf and USEFUL or {}) do if flag(cf, k) then return k end end
    return nil
end

-- Bone, skull, hoof, hair...: DF never rots it, no miasma comes of it.
function dry(it, kind)
    local cf = dry_flags(it, kind)
    for _, k in ipairs(cf and DRY or {}) do if flag(cf, k) then return true end end
    return false
end

local function items_of(name)
    local ok, v = pcall(function() return df.global.world.items.other[name] end)
    return ok and v or {}
end

-- {kind = stacks free to take} of the useful parts, unmarked, unforbidden, in no job.
function parts_free()
    local n = {}
    for _, it in ipairs(items_of('CORPSEPIECE')) do
        local k = useful(it, 'CORPSEPIECE')
        local f = it.flags
        if k and not (f.dump or f.forbid or f.in_job or f.removed or f.garbage_collect or f.in_inventory) then
            n[k] = (n[k] or 0) + 1
        end
    end
    return n
end

-- For ai-syndromes' clear_miasma: is this part kept from the dump? ctx: its own, the count kept in it.
function keep_part(it, kind, ctx)
    local k = useful(it, kind)
    if not k then return false end
    if ctx.parts_on == nil then ctx.parts_on = on() end
    if not ctx.parts_on then return false end
    ctx.parts = ctx.parts or parts_free()
    -- (the item itself is among the free ones: the first KEEP_PARTS of a kind stay)
    return (ctx.parts[k] or 0) <= KEEP_PARTS
end

-- --- where they lie ------------------------------------------------------------------

local function S() return reqscript('ai-syndromes') end

local function tile(x, y, z)
    local ok, f = pcall(dfhack.maps.getTileFlags, x, y, z)
    f = ok and f or nil
    if not f then return nil end
    if f.feature_global or f.feature_local then return 'cavern' end
    return f.outside and 'outside' or 'indoors'
end

-- the walk groups the citizens stand in, nil when the game can't say
local function groups()
    local set, any = {}, false
    for _, u in ipairs(U.citizens(false, true)) do
        local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(u.pos) end)
        if ok and type(g) == 'number' and g > 0 then any, set[g] = true, true end
    end
    return any and set or nil
end

local function reached(gs, x, y, z)
    if not gs then return true end
    local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end)
    return not ok or type(g) ~= 'number' or gs[g] == true
end

-- item id -> {job, taken}: the fort's dump jobs
local function dump_jobs()
    local by, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and df.job_type[j.job_type] == 'DumpItem' then
            local ok, id = pcall(function() return j.items[0].item.id end)
            if ok and id then
                local okw, w = pcall(dfhack.job.getWorker, j)
                by[id] = {job = j, taken = not okw or w ~= nil}
            end
        end
        link = link.next
    end
    return by
end

local function context()
    local dumps = {}
    local okd, l = pcall(function() return S().dump_zones() end)
    dumps = okd and l or {}
    local function in_dump(x, y, z)
        for _, d in ipairs(dumps) do
            if d.z == z and x >= d.x1 and x <= d.x2 and y >= d.y1 and y <= d.y2 then return true end
        end
        return false
    end
    local function in_pile(x, y, z)
        local ok, b = pcall(dfhack.buildings.findAtTile, xyz2pos(x, y, z))
        local okt, sp = pcall(function() return b:getType() == df.building_type.Stockpile end)
        return ok and b ~= nil and okt and sp or false
    end
    local ctx = U.forbid_context({in_dump = in_dump, in_stockpile = in_pile})
    ctx.dumps, ctx.at_dump, ctx.at_pile = dumps, in_dump, in_pile
    local okg, g = pcall(groups)
    ctx.groups = okg and g or nil
    local oks, spots = pcall(U.danger_spots)
    ctx.danger = oks and spots or {}
    return ctx
end

-- Every body, part, remains and rotten or marked food in play: fn(it, kind).
local function walk(fn)
    local n = 0
    for _, list in ipairs({BODY, FOOD}) do
        for kind in pairs(list) do
            for _, it in ipairs(items_of(kind)) do
                n = n + 1
                if n > READ_MAX then return true end
                local f = it.flags
                if not (f.removed or f.garbage_collect) and (list == BODY or f.rotten) then fn(it, kind) end
            end
        end
    end
    return false
end

-- What to do with one: 'unmark', 'mark', 'wait', or nil and why it is left alone.
local function judge(it, kind, ctx)
    local f = it.flags
    if f.artifact or f.owned or f.trader or f.hostile or f.construction or f.in_inventory or f.murder or f.encased then return nil, 'held' end
    if U.fort_remains(it, kind, ctx) then return nil, 'own_dead' end
    local x, y, z = U.item_pos(it)
    if not x then return nil, 'off_map' end
    local use = useful(it, kind)
    if f.dump then
        if use and (ctx.parts[use] or 0) < KEEP_PARTS then
            ctx.parts[use] = (ctx.parts[use] or 0) + 1
            return 'unmark', nil, x, y, z
        end
        if ctx.at_dump(x, y, z) then return nil, 'dumped' end
        return 'wait', nil, x, y, z
    end
    if dry(it, kind) then return nil, 'dry' end
    if f.in_job then return nil, 'in_job' end
    if not U.on_ground(it) then return nil, 'held' end        -- (a shop's leftovers: ai-syndromes, once they smell)
    if tile(x, y, z) ~= 'indoors' then return nil, 'outside' end
    if ctx.at_dump(x, y, z) then return nil, 'dumped' end
    if ctx.at_pile(x, y, z) then return nil, 'in_pile' end
    if not reached(ctx.groups, x, y, z) then return nil, 'unreachable' end
    if U.near_danger(ctx.danger, x, y, z) then return nil, 'danger' end
    if ctx.butcher == nil then
        local okb, w = pcall(function()
            for _, b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
                if df.workshop_type[b.type] == 'Butchers' then return true end
            end
            return false
        end)
        ctx.butcher = okb and w
    end
    if ctx.butcher and S().for_butcher(it, kind) then return nil, 'for_butcher' end
    if f.forbid and U.forbidden_reason(it, ctx, kind, x, y, z) ~= 'other_dead' then return nil, 'forbidden' end
    return 'mark', nil, x, y, z
end

-- One pass: rows to unmark, to mark and waiting (with their age in days), and the first sights renewed.
local function pass(ctx, st, now)
    local out = {unmark = {}, mark = {}, wait = {}, left = {}}
    local seen, n = {}, 0
    out.parts = parts_free()
    ctx.parts = {}
    for k, v in pairs(out.parts) do ctx.parts[k] = v end
    out.capped = walk(function(it, kind)
        local ok, what, why, x, y, z = pcall(judge, it, kind, ctx)
        if not ok then what, why = nil, 'unread' end
        if not what then out.left[why] = (out.left[why] or 0) + 1 return end
        local row = {it = it, kind = kind, x = x, y = y, z = z, place = tile(x, y, z) or '?'}
        if what ~= 'unmark' and n < SEEN_MAX then
            local key = tostring(it.id)
            local at = tonumber(st.seen[key])
            if not at or at > now then at = now end
            seen[key], n = at, n + 1
            row.days = (now - at) // DAY
        end
        table.insert(out[what], row)
    end) or nil
    out.seen = seen
    return out
end

local function changed(a, b)
    for k, v in pairs(a) do if tonumber(b[k]) ~= v then return true end end
    for k in pairs(b) do if a[k] == nil then return true end end
    return false
end

local function due(row, days, indoor_days)
    if row.days == nil then return false end
    return row.days >= (row.place == 'indoors' and not dry(row.it, row.kind) and indoor_days or days)
end

DAYS, INDOOR_DAYS = 14, 3

-- section `bodies`: {on, marked, taken, jobs, oldest_days, over = {days3, days14}, unmark, mark, first, rot, parts,
--   dumps = [{id, outside, reach}], reach, left, list}
function report()
    local st, now = state(), U.now_tick(0)
    local ctx = context()
    local p = pass(ctx, st, now)
    local out = {on = st.off ~= true, marked = #p.wait, unmark = #p.unmark, mark = #p.mark, left = p.left, places = {},
                 parts = p.parts, jobs = 0, taken = 0, first = 0, rot = 0, oldest_days = 0, indoors3 = 0, over14 = 0,
                 dumps = {}, reach = 0, list = {}, capped = p.capped, rotted = tonumber(st.rotted) or 0}
    local okj, jobs = pcall(dump_jobs)
    jobs = okj and jobs or {}
    for _, j in pairs(jobs) do
        out.jobs = out.jobs + 1
        if j.taken then out.taken = out.taken + 1 end
    end
    for _, r in ipairs(p.wait) do
        out.places[r.place] = (out.places[r.place] or 0) + 1
        local wet, d = not dry(r.it, r.kind), r.days or 0
        out.oldest_days = math.max(out.oldest_days, d)
        if d >= 14 then out.over14 = out.over14 + 1 end
        if wet and r.place == 'indoors' then
            if BODY[r.kind] and d >= 3 then out.indoors3 = out.indoors3 + 1 end
            local j = jobs[r.it.id]
            if j and not j.taken and not flag(j.job.flags, 'do_now') then out.first = out.first + 1 end
        end
        if due(r, DAYS, INDOOR_DAYS) and not (jobs[r.it.id] and jobs[r.it.id].taken) then out.rot = out.rot + 1 end
        if #out.list < LIST_MAX then
            table.insert(out.list, {id = r.it.id, kind = r.kind, x = r.x, y = r.y, z = r.z, days = r.days, place = r.place})
        end
    end
    for _, d in ipairs(ctx.dumps) do
        local ok = false
        for x = d.x1, d.x2 do for y = d.y1, d.y2 do ok = ok or reached(ctx.groups, x, y, d.z) end end
        table.insert(out.dumps, {id = d.id, outside = d.outside, reach = ok})
        if ok and d.outside then out.reach = out.reach + 1 end
    end
    if out.on and now > 0 and changed(p.seen, st.seen) then
        st.seen = p.seen
        U.site_put(KEY, st)
    end
    return out
end

-- bodies_clear{max, days, indoor_days, dry_run}: see the head.
function clear(a)
    local st, now = state(), U.now_tick(0)
    if st.off then return {ok = false, rejected = true, error = 'the bodies rule is switched off (bodies_mode)'} end
    if now <= 0 then return {ok = false, rejected = true, error = 'the date could not be read'} end
    local try = a.dry_run == true
    local max = math.max(1, math.min(300, math.tointeger(tonumber(a.max)) or 100))
    local days = math.max(3, math.tointeger(tonumber(a.days)) or DAYS)
    local indoor = math.max(1, math.tointeger(tonumber(a.indoor_days)) or INDOOR_DAYS)
    local ctx = context()
    local p = pass(ctx, st, now)
    local res = {ok = true, unmarked = 0, marked = 0, first = 0, rotted = 0, kinds = {}, left = p.left, dry_run = try or nil}
    for _, r in ipairs(p.unmark) do
        if not try then r.it.flags.dump = false end
        res.unmarked = res.unmarked + 1
    end
    for _, r in ipairs(p.mark) do
        if res.marked >= max then break end
        if not try then
            r.it.flags.forbid = false
            r.it.flags.dump = true
        end
        res.marked = res.marked + 1
    end
    local jobs, push = dump_jobs(), {}
    for _, r in ipairs(p.wait) do
        local j = jobs[r.it.id]
        if j and j.taken then
            -- a hauler has it
        elseif due(r, days, indoor) and res.rotted < max then
            local ok, inside = pcall(dfhack.items.getContainedItems, r.it)
            if ok and type(inside) == 'table' and #inside > 0 then
                res.left.container = (res.left.container or 0) + 1
            elseif try then
                res.rotted = res.rotted + 1
            else
                if j then pcall(dfhack.job.removeJob, j.job) end
                local id = r.it.id
                local okr, gone = pcall(dfhack.items.remove, r.it)
                if okr and gone ~= false then
                    res.rotted = res.rotted + 1
                    res.kinds[r.kind] = (res.kinds[r.kind] or 0) + 1
                    p.seen[tostring(id)] = nil
                else                     -- (not every shop lets go of what lies in it: tried again after as long)
                    res.failed = (res.failed or 0) + 1
                    p.seen[tostring(id)] = now
                end
            end
        elseif j and r.place == 'indoors' and not dry(r.it, r.kind) then
            table.insert(push, j.job)
        end
    end
    local okw, w = pcall(function() return reqscript('ai-feat-donow').want('bodies', push, {whole = true, dry = try or nil}) end)
    if okw and type(w) == 'table' then res.first = w.first or 0 end
    if not next(res.kinds) then res.kinds = nil end
    if not try then
        st.seen, st.rotted = p.seen, (tonumber(st.rotted) or 0) + res.rotted
        U.site_put(KEY, st)
    end
    if res.unmarked + res.marked + res.first + res.rotted == 0 and not try then
        res.ok, res.rejected, res.error = false, true, 'nothing marked, unmarked, pushed or crumbled now'
    end
    return res
end

function mode(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'bodies_mode: on is true or false'} end
    local st = state()
    st.off = not a.on and true or nil
    U.site_put(KEY, st)
    if not a.on then pcall(function() reqscript('ai-feat-donow').want('bodies', {}, {whole = true}) end) end
    return {ok = true, on = a.on}
end
