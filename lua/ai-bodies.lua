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
--           food (`may_crumble`); never the fort's own dead, any dwarf without a memorial standing, an artifact, an
--           owned or a held thing, a butcherable carcass, what a job or a strange mood has, nor one a hauler has in hand
--
-- The first sight of each is kept in the save (`seen`). Off (bodies_mode on = false): nothing here acts and
-- ai-syndromes marks as it did before.
--@ module = true

local U = reqscript('ai-util')

KEY = 'ai-overseer/bodies'
DAY = 1200
KEEP_PARTS = 60          -- stacks of bone (and as many of each other useful part) kept from the dump
READ_MAX = 8000          -- items looked at a call at most (the next call goes on where this one stopped)
FROM = FROM or 0
STOOD = STOOD or nil      -- {from, at}: the part of the items that waits for bodies_clear, since when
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

-- {kind = stacks free to take} of the useful parts, unmarked, unforbidden, in no job (among the first READ_MAX: a fort
-- with more has its 60 stacks many times over).
function parts_free()
    local n = {}
    for i, it in ipairs(items_of('CORPSEPIECE')) do
        if i > READ_MAX then break end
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

-- A hauler can go there now, with no danger by it.
local function safe(ctx, r) return reached(ctx.groups, r.x, r.y, r.z) and not U.near_danger(ctx.danger, r.x, r.y, r.z) end

-- {historical figure id = true}: whose memorial slab stands
local function memorials()
    local out = {}
    for _, s in ipairs(items_of('SLAB')) do
        pcall(function()
            if s.engraving_type == df.slab_engraving_type.Memorial and s.flags.in_building then out[s.topic] = true end
        end)
    end
    return out
end

-- A dwarf's body or part (or one whose race can't be read) with no memorial standing for him: hauled, never removed. The
-- fort's own are kept before this (U.fort_remains); here a visitor, a merchant, another civ's.
local function unmourned(it, kind, ctx)
    if not BODY[kind] then return false end
    local race = U.corpse_race_civ(it)
    if race ~= nil and ctx.race ~= nil and race ~= ctx.race then return false end
    local hf
    pcall(function() hf = tonumber(it.hist_figure_id) end)
    if not hf or hf < 0 then pcall(function() hf = tonumber(df.unit.find(it.unit_id).hist_figure_id) end) end
    ctx.memorials = ctx.memorials or memorials()
    return not (hf and hf >= 0 and ctx.memorials[hf])
end

-- May it be taken out of the game? true, or false and why. `job`: its own dump job, untaken (or nil). Whatever
-- can't be read is a no.
function may_crumble(it, kind, ctx, job)
    local ok, why = pcall(function()
        local f = it.flags
        if f.artifact or f.artifact_mood or f.owned or f.trader or f.in_inventory or f.container then return 'held' end
        if U.fort_remains(it, kind, ctx) then return 'own_dead' end
        if unmourned(it, kind, ctx) then return 'no_memorial' end
        if S().for_butcher(it, kind) then return 'for_butcher' end
        if f.in_job and not job then return 'in_job' end
        for _, ref in ipairs(it.specific_refs) do
            if ref.type == df.specific_ref_type.JOB and not (job and ref.data.job and ref.data.job.id == job.id) then return 'in_job' end
        end
        if not U.on_ground(it) then
            -- in a building: only what a workshop has left over, and none a strange mood works in
            local b = dfhack.items.getHolderBuilding(it)
            if not b or b:getType() ~= df.building_type.Workshop then return 'held' end
            for _, j in ipairs(b.jobs) do
                if tostring(df.job_type[j.job_type]):find('^StrangeMood') then return 'mood' end
            end
        end
        if #dfhack.items.getContainedItems(it) > 0 then return 'container' end
        return nil
    end)
    if not ok then return false, 'unread' end
    return why == nil, why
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

-- Every body, part, remains and rotten food in play: fn(it, kind). Past READ_MAX items a call looks at so many, from FROM
-- on. Returns where the next ones begin (nil: all were seen); the caller moves FROM there once these are dealt with.
local function walk(fn)
    local lists, total = {}, 0
    for _, set in ipairs({BODY, FOOD}) do
        local kinds = {}
        for kind in pairs(set) do table.insert(kinds, kind) end
        table.sort(kinds)
        for _, kind in ipairs(kinds) do
            local v = items_of(kind)
            table.insert(lists, {kind = kind, v = v, n = #v, body = set == BODY, at = total})
            total = total + #v
        end
    end
    local from = total > READ_MAX and FROM % total or 0
    local function part(lo, hi)                       -- the items lo..hi-1 of all the lists end to end
        for _, l in ipairs(lists) do
            local a, z = math.max(lo, l.at) - l.at, math.min(hi, l.at + l.n) - l.at - 1
            local base = type(l.v) == 'table' and 1 or 0       -- (DF's vectors begin at 0)
            for i = a, z do
                local it = l.v[i + base]
                local f = it and it.flags
                if f and not (f.removed or f.garbage_collect) and (l.body or f.rotten) then fn(it, l.kind) end
            end
        end
    end
    local to = from + math.min(total, READ_MAX)
    part(from, math.min(to, total))
    if to > total then part(0, to - total) end
    if total <= READ_MAX then FROM = 0 return nil end
    return to % total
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
        if S().for_butcher(it, kind) then return nil, 'for_butcher' end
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
    -- (fresh meat waits for a butcher's shop still to be built too: once rotten it is a body like any other)
    if S().for_butcher(it, kind) then return nil, 'for_butcher' end
    if f.forbid and U.forbidden_reason(it, ctx, kind, x, y, z) ~= 'other_dead' then return nil, 'forbidden' end
    return 'mark', nil, x, y, z
end

-- (0.118) what else lies there and may smell, though it isn't ours to haul: the fort's own dead (not in a coffin, not dry),
-- and by reason the bodies indoors nobody marked (in a pile, out of reach, kept for the butcher...)
local LEFT3 = {in_pile = true, unreachable = true, danger = true, for_butcher = true, forbidden = true, in_job = true}
local function lying(it, kind, why)
    if not BODY[kind] or not (why == 'own_dead' or LEFT3[why]) or flag(it.flags, 'in_building') or dry(it, kind) then return nil end
    local x, y, z = U.item_pos(it)
    local place = x and tile(x, y, z)
    if not place or why ~= 'own_dead' and place ~= 'indoors' then return nil end
    return {it = it, kind = kind, x = x, y = y, z = z, place = place, why = why}
end

local function own_part(fn) local ok, v = pcall(function() return fn(reqscript('ai-bodies-own')) end) return ok and v or nil end

-- One pass: rows to unmark, to mark and waiting (with their age in days), and the first sights renewed.
local function pass(ctx, st, now)
    local out = {unmark = {}, mark = {}, wait = {}, left = {}, own = {}, left3 = {}}
    local seen, n, looked = {}, 0, {}
    for _ in pairs(st.seen) do n = n + 1 end
    out.parts = parts_free()
    ctx.parts = {}
    for k, v in pairs(out.parts) do ctx.parts[k] = v end
    out.next = walk(function(it, kind)
        local key = tostring(it.id)
        looked[key] = true
        local ok, what, why, x, y, z = pcall(judge, it, kind, ctx)
        if not ok then what, why = nil, 'unread' end
        local row
        if what then
            row = {it = it, kind = kind, x = x, y = y, z = z, place = tile(x, y, z) or '?'}
        else
            out.left[why] = (out.left[why] or 0) + 1
            local okl, l = pcall(lying, it, kind, why)
            row = okl and l or nil
            if not row then return end
        end
        row.dry_shop = what == 'wait' and dry(it, kind) and not useful(it, kind) and not U.on_ground(it)
        local at = tonumber(st.seen[key])
        if what ~= 'unmark' and (at or n < SEEN_MAX) then
            if not at then n = n + 1 end
            if not at or at > now then at = now end
            seen[key] = at
            row.days = (now - at) // DAY
        end
        if what then table.insert(out[what], row)
        elseif why == 'own_dead' then table.insert(out.own, row)
        elseif (row.days or 0) >= 3 then out.left3[why] = (out.left3[why] or 0) + 1 end
    end)
    out.capped = out.next and true or nil
    -- those this call had no room to look at keep their first sight while they are there
    for key, at in pairs(out.capped and st.seen or {}) do
        if not looked[key] and df.item.find(tonumber(key)) then seen[key] = at end
    end
    out.seen = seen
    return out
end

local function changed(a, b)
    for k, v in pairs(a) do if tonumber(b[k]) ~= v then return true end end
    for k in pairs(b) do if a[k] == nil then return true end end
    return false
end

-- (0.111) Skulls, hooves and other dry waste of no use in a workshop: it harms nobody but clutters the bench, and its dump
-- jobs stood before the haulers for a fortnight and none was taken (A and B, 25 Dec: 63 and 62 of 66 marks, all in one
-- shop; in the first game of 0.110 all 49 crumbled after 14 days, none hauled). It goes after DRY_DAYS.
local function shop_waste(row)
    return DRY_DAYS and row.dry_shop == true
end

-- (0.115) Rotten food indoors, no use to anybody, goes after FOOD_DAYS. Fort B, 25 Dec (0.114): it stood marked and smelling 4 and 7
-- days each time (a cheese, a fish, four meals), and miasma was felt by 16 of the dwarves who rose that autumn, a child among them.
local function due(row, days, indoor_days)
    if row.days == nil then return false end
    if FOOD_DAYS and FOOD[row.kind] and row.place == 'indoors' and row.days >= FOOD_DAYS and flag(row.it.flags, 'rotten') then return true end
    if shop_waste(row) and row.days >= DRY_DAYS then return true end
    return row.days >= (row.place == 'indoors' and not dry(row.it, row.kind) and indoor_days or days)
end

DRY_DAYS = nil                  -- set by limits() from the config's (health_bodies_dry_days); nil: as the rest
FOOD_DAYS = nil                 -- the same (health_bodies_food_days)
DAYS, INDOOR_DAYS = 14, 3        -- until bodies_mode brings the config's (kept in the save)

local function limits(st, a)
    local dry_days = math.tointeger(tonumber(a and a.dry_days) or tonumber(st.dry_days))
    DRY_DAYS = dry_days and dry_days > 0 and dry_days or nil
    local food_days = math.tointeger(tonumber(a and a.food_days) or tonumber(st.food_days))
    FOOD_DAYS = food_days and food_days > 0 and food_days or nil
    return math.max(3, math.tointeger(tonumber(a and a.days) or tonumber(st.days)) or DAYS),
           math.max(1, math.tointeger(tonumber(a and a.indoor_days) or tonumber(st.indoor_days)) or INDOOR_DAYS)
end

-- the ids the ledger has already: asked for, marked or waiting their turn
local function asked()
    local ok, h = pcall(function() return reqscript('ai-feat-donow').held() end)
    return ok and type(h) == 'table' and h or {}
end

local function to_push(r, j, ctx)
    return j and not j.taken and not flag(j.job.flags, 'suspend') and r.place == 'indoors' and not dry(r.it, r.kind) and safe(ctx, r)
end

-- (0.118e) Cooked meals about to rot, or rotten, in a workshop indoors with no job on them. The new Deep mine of 27 Dec lost 13
-- stacks and more in its kitchen (56 of 108 pile tiles free at the end) with no haul job for most; each smelled for days (a shop's rot is marked only
-- once it smells, and goes a day after). DF's counter stood at 162 to 199 at the look before, looks 1 to 3 days apart, 12 a
-- day; so from SPOIL_AT on they go. Not while the other meals are fewer than one a head: they are eaten first.
-- (0.119) A sound one is set in a food pile with a free tile (ai-meal-stacks set_down), in a hungry fort too; only what finds none goes.
local function set_down(it, taken, dry)
    local ok, done = pcall(function() return reqscript('ai-meal-stacks').set_down(it, taken, dry) end)
    return ok and done == true
end
local function booked()
    local ok, t = pcall(function() return reqscript('ai-meal-stacks').booked() end)
    return ok and t or {}
end
-- (0.119 f) Taken out of the depot after a caravan (ai-trade-unload), a stack lies on the depot's floor with no haul job either: old fort A
-- lost 9 there in half a year (rot 161 to 192, 27 to 115 days on it, the fort's own). Set in a pile, never taken away.
local function in_depot(x, y, z)
    local ok, b = pcall(function()
        local d = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        return d ~= nil and d:getType() == df.building_type.TradeDepot
    end)
    return ok and b == true
end
SPOIL_AT = 160
function spoiling(ctx)
    local rows, sound, depot = {}, 0, {}
    for i, it in ipairs(items_of('FOOD')) do
        if i > READ_MAX then break end
        pcall(function()
            local f = it.flags
            if f.removed or f.garbage_collect then return end
            local rot = f.rotten and SPOIL_AT or tonumber(it.rot_timer) or 0
            if rot >= SPOIL_AT and not U.on_ground(it) and not f.in_job then
                local x, y, z = U.item_pos(it)
                if x and tile(x, y, z) == 'indoors' and may_crumble(it, 'FOOD', ctx) then
                    table.insert(rows, {it = it, kind = 'FOOD', rotten = f.rotten == true})
                    return
                end
            elseif rot >= SPOIL_AT and not (f.rotten or f.in_job or f.trader) and U.on_ground(it) then
                local x, y, z = U.item_pos(it)
                if x and in_depot(x, y, z) and may_crumble(it, 'FOOD', ctx) then table.insert(depot, {it = it, kind = 'FOOD', keep = true}) end
            end
            if not (f.rotten or f.forbid or f.dump or f.trader) then sound = sound + it:getStackSize() end
        end)
    end
    local free = #depot > 0 and booked()
    for _, r in ipairs(depot) do if set_down(r.it, free, true) then table.insert(rows, r) end end
    if sound >= #U.citizens(false, true) then return rows end
    local out, taken = {}, #rows > 0 and booked()
    for _, r in ipairs(rows) do
        r.keep = not r.rotten                                    -- (never taken away here)
        if r.rotten or set_down(r.it, taken, true) then table.insert(out, r) end
    end
    return out
end

-- section `bodies`: {on, marked, taken, jobs, oldest_days, over = {days3, days14}, unmark, mark, first, rot, parts,
--   dumps = [{id, outside, reach}], reach, left, list, own (ai-bodies-own), left3 = {why = bodies indoors 3 days and more, unmarked},
--   spoil = stacks of meals in the workshops about to smell (spoiling)}
function report()
    local st, now = state(), U.now_tick(0)
    if st.off then return {on = false} end
    local ctx, held = context(), asked()
    local days, indoor = limits(st)
    local p = pass(ctx, st, now)
    local out = {on = true, days = days, indoor_days = indoor, dry_days = DRY_DAYS or 0, food_days = FOOD_DAYS or 0, marked = #p.wait, unmark = #p.unmark, mark = #p.mark, left = p.left, places = {},
                 parts = p.parts, jobs = 0, taken = 0, first = 0, rot = 0, oldest_days = 0, indoors3 = 0, over14 = 0,
                 dumps = {}, reach = 0, list = {}, capped = p.capped, rotted = tonumber(st.rotted) or 0}
    out.left3 = next(p.left3) and p.left3 or nil
    local oks, spoil = pcall(spoiling, ctx)
    out.spoil = oks and #spoil or 0
    out.own = own_part(function(O) return O.summary(p.own, function(r) return safe(ctx, r) end, held, ctx) end)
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
            if to_push(r, j, ctx) and not flag(j.job.flags, 'do_now') and not held[tostring(j.job.id)] then out.first = out.first + 1 end
        end
        local j = jobs[r.it.id]
        if due(r, days, indoor) and not (j and j.taken) then
            local may, why = may_crumble(r.it, r.kind, ctx, j and j.job)
            if may then out.rot = out.rot + 1 else out.kept = out.kept or {}; out.kept[why] = (out.kept[why] or 0) + 1 end
        end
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
    -- (nothing to do among these: the next look is at the ones after; else bodies_clear finds the same ones)
    -- (r3) nor longer than a day: in an alert nobody is sent for a body, and what was overdue in the later parts lay on
    if p.next then
        if not STOOD or STOOD.from ~= FROM or now < STOOD.at then STOOD = {from = FROM, at = now} end
        local own = out.own and out.own.first + out.own.pets.want or 0
        if out.unmark + out.mark + out.first + out.rot + own == 0 or now - STOOD.at >= DAY then FROM, STOOD = p.next, nil end
    end
    if now > 0 and changed(p.seen, st.seen) then
        st.seen = p.seen
        U.site_put(KEY, st)
    end
    return out
end

-- bodies_clear{max, days, indoor_days, haul, own, dry_run}: see the head. own (0.118): the burials of our own dead indoors first. haul = false: nobody is sent for one now (an alert).
-- pets (0.118f): free tombs opened to the fort's dead pets that lie indoors, counted in res.pet_tombs.
-- spoil (0.118e): the meals of `spoiling` go too, counted in res.set_down (0.119: into a pile) and res.spoiled (away).
function clear(a)
    local st, now = state(), U.now_tick(0)
    if st.off then return {ok = false, rejected = true, error = 'the bodies rule is switched off (bodies_mode)'} end
    if now <= 0 then return {ok = false, rejected = true, error = 'the date could not be read'} end
    local try = a.dry_run == true
    local max = math.max(1, math.min(300, math.tointeger(tonumber(a.max)) or 100))
    local days, indoor = limits(st, a)
    local ctx = context()
    local p = pass(ctx, st, now)
    local res = {ok = true, unmarked = 0, marked = 0, first = 0, rotted = 0, kinds = {}, left = p.left, dry_run = try or nil}
    for _, r in ipairs(p.unmark) do
        if not try then r.it.flags.dump = false end
        res.unmarked = res.unmarked + 1
    end
    for _, r in ipairs(p.mark) do
        if res.marked >= max or a.haul == false then break end
        if not try then
            r.it.flags.forbid = false
            r.it.flags.dump = true
        end
        res.marked = res.marked + 1
    end
    local jobs, push = dump_jobs(), {}
    if a.own == true and a.haul ~= false then
        push = own_part(function(O) return O.push(p.own, function(r) return safe(ctx, r) end, ctx) end) or {}
        res.own = #push
    end
    if a.pets == true and a.haul ~= false then
        res.pet_tombs = own_part(function(O) return O.open_pets(p.own, function(r) return safe(ctx, r) end, ctx, try) end) or 0
    end
    for _, r in ipairs(p.wait) do
        local j = jobs[r.it.id]
        local may, why = false, nil
        if due(r, days, indoor) and not (j and j.taken) then
            may, why = may_crumble(r.it, r.kind, ctx, j and j.job)
            if why then res.left[why] = (res.left[why] or 0) + 1 end
        end
        if j and j.taken then
            -- a hauler has it
        elseif may and res.rotted < max then
            if try then
                res.rotted = res.rotted + 1
            else
                local id, okr, gone = r.it.id, true, true
                if j then okr, gone = pcall(dfhack.job.removeJob, j.job) end      -- (its job stands on: it stays)
                if okr and gone ~= false then okr, gone = pcall(dfhack.items.remove, r.it) end
                if okr and gone ~= false then
                    res.rotted = res.rotted + 1
                    res.kinds[r.kind] = (res.kinds[r.kind] or 0) + 1
                    p.seen[tostring(id)] = nil
                else                     -- (not every shop lets go of what lies in it: tried again after as long)
                    res.failed = (res.failed or 0) + 1
                    p.seen[tostring(id)] = now
                end
            end
        elseif a.haul ~= false and to_push(r, j, ctx) then
            table.insert(push, j.job)
        end
    end
    if a.spoil == true then
        local oks, spoil = pcall(spoiling, ctx)
        res.spoiled, res.set_down = 0, 0
        local taken = oks and #spoil > 0 and booked()
        for _, r in ipairs(oks and spoil or {}) do
            if not r.rotten and set_down(r.it, taken, try) then res.set_down = res.set_down + 1
            elseif not r.keep then
                local okr, gone = true, true
                if not try then okr, gone = pcall(dfhack.items.remove, r.it) end
                if okr and gone ~= false then res.spoiled = res.spoiled + 1 else res.failed = (res.failed or 0) + 1 end
            end
        end
    end
    local okw, w = pcall(function() return reqscript('ai-feat-donow').want('bodies', push, {whole = true, dry = try or nil}) end)
    if okw and type(w) == 'table' then res.first, res.waiting = w.first or 0, w.waiting end
    if not next(res.kinds) then res.kinds = nil end
    if not try then
        st.seen, st.rotted = p.seen, (tonumber(st.rotted) or 0) + res.rotted
        U.site_put(KEY, st)
        FROM = p.next or 0
    end
    if res.unmarked + res.marked + res.first + (res.waiting or 0) + res.rotted + (res.spoiled or 0) + (res.set_down or 0) + (res.pet_tombs or 0) == 0 and not try then
        res.ok, res.rejected, res.error = false, true, 'nothing marked, unmarked, pushed or crumbled now'
    end
    return res
end

-- bodies_mode{on, days, indoor_days, dry_days, food_days}
function mode(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'bodies_mode: on is true or false'} end
    local st = state()
    st.days, st.indoor_days = limits(st, a)
    st.dry_days = a.dry_days ~= nil and math.max(0, math.tointeger(tonumber(a.dry_days)) or 0) or st.dry_days
    st.food_days = a.food_days ~= nil and math.max(0, math.tointeger(tonumber(a.food_days)) or 0) or st.food_days
    st.off = not a.on and true or nil
    U.site_put(KEY, st)
    if not a.on then pcall(function() reqscript('ai-feat-donow').want('bodies', {}, {whole = true}) end) end
    return {ok = true, on = a.on}
end
