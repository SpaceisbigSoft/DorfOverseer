-- ai-bodies-own (0.118 2.4): the fort's own dead who lie about, and the burial jobs nobody takes.
--
-- Fort B, night of 24 Dec: Sigun and Urvad died in their hospital beds (days 291 and 309 of 255) and both still lay
-- there, rotting, on 1 Granite 256, 44 and 27 days on: 114 tiles of miasma, 3 tombs free, 7 of the 10 unburied on a job.
-- ai-bodies let the own dead be ("own_dead") and counted them nowhere, `entomb_dead` takes none that is on a job, and
-- nothing ever put DF's burial job (PlaceItemInTomb, labour HAUL_BODY) before the haulers' other work. So here:
--   push      the untaken burial jobs of those indoors, the fort's dwarves before pets and strangers, then the longest dead
--             first (class bodies, with the dump jobs)
--   summary   section bodies.own: {n, indoors, indoors3, oldest_days, on_job, taken, first, tomb_no_job, list}
--             (tomb_no_job: a tomb is theirs, but no job stands; B had two outside like that for a year, why isn't known)
-- (0.118f) Who each one is: the "own dead" of 710 days in B's hospital was Kogan, a cavy sow (a pet, dead of hunger in 255), and in
-- the new forts an ewe and a nanny goat with names. DF buries a pet only in a tomb that takes pets, and the AI zones every tomb for
-- citizens alone. So n, indoors, indoors3, oldest_days, tomb_no_job are the fort's dwarves; apart from them:
--   pets        {n, indoors, indoors3, oldest_days, open (free tombs that take pets), want (tombs to open now)}
--   others      strangers' bodies DF's burial flag kept here (a dead visitor)
--   outside     ours under the sky, reachable, no danger by, seen for FETCH_DAYS at most (JOB_DAYS with a burial job standing): nobody was seen fetching one
--               while DF's order to gather refuse from outside was off (brain/planner_industry_disposal); outside_tomb: with a tomb
--   parts       (0.119) how many of n are severed parts, no whole body: the armies' winter of 258 told 13 dead unburied, 9 of them parts
--   list        (0.119) ours first, whole bodies before parts, then pets, then strangers; of each indoors first; kind, who, and for one with a tomb and no job what the coffin holds (coffin, walk), `part` (0.118y:
--               a severed part of his lies in a coffin already) and `held` (forbidden, dumped, or without DF's bury flag). Mörul of
--               the Deep mine, 475 days: beside his body lay a part of him, buried within the first season in his tomb; he lost that
--               tomb, got a second, empty one in reach, and still no job was seen in five seasons' reports
--   open_pets   the action's half: free tombs of the AI's opened to pets, KEEP_TOMBS left to the dwarves alone; (0.119) for a pet that has
--               lain PET_LONG days, while none of ours waits, KEEP_LONG (the Garden fort: 3 tombs free, one pet 469 days beside them)
-- Nobody is sent outside for one, and nothing of the own dead is ever marked, moved or taken out of the game.
--@ module = true

LIST_MAX = 6
KEEP_TOMBS = 3
PET_DAYS = 3
PET_LONG = 14
KEEP_LONG = 1
PET_MAX = 3
FETCH_DAYS = 56
JOB_DAYS = 336      -- (0.118y) the Deep mine of 27 Dec: Stakud's job came between day 139 and 224; given up at 56, the order would go off and nobody take it

-- item id -> {job, taken}: the fort's burial jobs
function burial_jobs()
    local by, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and df.job_type[j.job_type] == 'PlaceItemInTomb' then
            local okw, w = pcall(dfhack.job.getWorker, j)
            local okb, id = pcall(function() return j.items[0].item.id end)
            if okb and id then by[id] = {job = j, taken = not okw or w ~= nil} end
        end
        link = link.next
    end
    return by
end

local function flag(t, k)
    local ok, v = pcall(function() return t[k] end)
    return ok and v == true
end

local function pushed(r, j, safe)
    return r.place == 'indoors' and j ~= nil and not j.taken and not flag(j.job.flags, 'suspend') and safe(r)
end

-- 'own' (a dwarf of the fort), 'pet' or 'other'; what can't be read is taken for our own
local function who(it, kind, ctx)
    local U = reqscript('ai-util')
    local ok, side = pcall(U.corpse_side, it, kind, ctx)
    if not ok or side ~= 'other' then return 'own' end
    local okp, pet = pcall(U.corpse_was_pet, it)
    return okp and pet == true and 'pet' or 'other'
end

-- rows: {it, kind, x, y, z, place, days} (ai-bodies' pass). The jobs to go first: ours, then the longest dead.
function push(rows, safe, ctx)
    local by, l, out = burial_jobs(), {}, {}
    for _, r in ipairs(rows) do
        local j = by[r.it.id]
        if pushed(r, j, safe) then table.insert(l, {job = j.job, days = r.days or 0, own = who(r.it, r.kind, ctx) == 'own'}) end
    end
    table.sort(l, function(a, b)
        if a.own ~= b.own then return a.own end
        if a.days ~= b.days then return a.days > b.days end
        return a.job.id < b.job.id
    end)
    for _, e in ipairs(l) do table.insert(out, e.job) end
    return out
end

local function W() return reqscript('ai-welfare') end

-- the AI's free tombs: {those that take pets, those for dwarves alone}
local function free_tombs()
    local pets, alone = {}, {}
    pcall(function()
        local inside = reqscript('ai-bridge').in_ai_tombs
        for _, z in ipairs(df.global.world.buildings.other.ZONE_TOMB) do
            pcall(function()
                local c = W().tomb_free(z)
                if c and inside(c.centerx, c.centery, c.z) then
                    table.insert(z.zone_settings.tomb.flags.no_pets == false and pets or alone, z)
                end
            end)
        end
    end)
    return pets, alone
end

-- how many tombs to open to pets now: one for each that waits indoors, never the dwarves' last ones
-- (long: how many of them have lain PET_LONG days; ours: one of the fort's dwarves lies unburied without a tomb of his own)
local function pets_want(waiting, open, alone, long, ours)
    local want = math.min(waiting - open, alone - KEEP_TOMBS)
    if long > 0 and not ours then want = math.max(want, math.min(long - open, alone - KEEP_LONG)) end
    return math.max(0, math.min(PET_MAX, want))
end

local function tomb_owners()
    local ok, owners = pcall(function() return W().tomb_owners() end)
    return ok and type(owners) == 'table' and owners or {}
end

local function has_tomb(r, owners)
    local ok, yes = pcall(function() return owners[r.it.unit_id] end)
    return ok and yes ~= nil and yes ~= false
end

-- (0.119) a whole body of ours without a tomb of his own: one of the free ones is his
local function needs_tomb(r, owners)
    return r.kind == 'CORPSE' and not has_tomb(r, owners)
end

-- (one with a tomb of its own and no job: another tomb is no help)
local function pet_waits(r, j, safe, owners)
    return r.place == 'indoors' and not j and not has_tomb(r, owners) and (r.days or 0) >= PET_DAYS and safe(r)
end

-- opens them; returns how many. rows: as push
function open_pets(rows, safe, ctx, try)
    local by, owners, waiting, long, ours = burial_jobs(), tomb_owners(), 0, 0, false
    for _, r in ipairs(rows) do
        local w = who(r.it, r.kind, ctx)
        if w == 'own' and needs_tomb(r, owners) then ours = true end
        if w == 'pet' and pet_waits(r, by[r.it.id], safe, owners) then
            waiting = waiting + 1
            if r.days >= PET_LONG then long = long + 1 end
        end
    end
    if waiting == 0 then return 0 end
    local pets, alone = free_tombs()
    local n = 0
    for i = 1, pets_want(waiting, #pets, #alone, long, ours) do
        if not try then alone[i].zone_settings.tomb.flags.no_pets = false end
        n = n + 1
    end
    return n
end

-- (0.118y) {unit id = true}: whose severed parts lie in a coffin
local function parts_buried()
    local out = {}
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.CORPSEPIECE) do
            local id = it.unit_id
            if id and id >= 0 and not out[id] and flag(it.flags, 'in_building') then
                local ok, b = pcall(dfhack.items.getHolderBuilding, it)
                if ok and b and b:getType() == df.building_type.Coffin then out[id] = true end
            end
        end
    end)
    return out
end

local function held_by(it)
    local f = it.flags
    return flag(f, 'forbid') and 'forbid' or flag(f, 'dump') and 'dump' or not flag(f, 'dead_dwarf') and 'no_bury' or nil
end

-- held: {job id = true}, asked for already
function summary(rows, safe, held, ctx)
    local by, owners = burial_jobs(), tomb_owners()
    local out = {n = 0, indoors = 0, indoors3 = 0, oldest_days = 0, on_job = 0, taken = 0, first = 0, tomb_no_job = 0, others = 0, parts = 0,
                 outside = 0, outside_tomb = 0, pets = {n = 0, indoors = 0, indoors3 = 0, oldest_days = 0, open = 0, want = 0}, list = {}}
    local waiting, long, ours, parts = 0, 0, false, nil
    for _, r in ipairs(rows) do
        local j, d, w = by[r.it.id], r.days or 0, who(r.it, r.kind, ctx)
        local to = w == 'own' and out or w == 'pet' and out.pets or nil
        if to then to.n = to.n + 1 else out.others = out.others + 1 end
        if to and r.place == 'indoors' then
            to.indoors = to.indoors + 1
            to.oldest_days = math.max(to.oldest_days, d)
            if d >= 3 then to.indoors3 = to.indoors3 + 1 end
        end
        if to == out and r.kind ~= 'CORPSE' then out.parts = out.parts + 1 end
        if to == out and needs_tomb(r, owners) then ours = true end
        local tomb = has_tomb(r, owners)
        if to == out and r.place == 'outside' and d < (j and JOB_DAYS or FETCH_DAYS) and safe(r) then
            out.outside = out.outside + 1
            if tomb then out.outside_tomb = out.outside_tomb + 1 end
        end
        local row = {id = r.it.id, x = r.x, y = r.y, z = r.z, days = d, place = r.place, tomb = tomb or nil, who = w ~= 'own' and w or nil,
                     kind = r.kind ~= 'CORPSE' and r.kind or nil, job = j and (j.taken and 'taken' or 'waits') or nil}
        if j then
            if to == out then
                out.on_job = out.on_job + 1
                if j.taken then out.taken = out.taken + 1 end
            end
            if pushed(r, j, safe) and not flag(j.job.flags, 'do_now') and not held[tostring(j.job.id)] then out.first = out.first + 1 end
        elseif to == out then
            if tomb then
                out.tomb_no_job = out.tomb_no_job + 1
                pcall(function() row.coffin, row.walk = W().tomb_state_of(r.it) end)
                parts = parts or parts_buried()
                row.part, row.held = parts[r.it.unit_id], held_by(r.it)
            end
        elseif w == 'pet' and pet_waits(r, j, safe, owners) then
            waiting = waiting + 1
            if d >= PET_LONG then long = long + 1 end
        end
        table.insert(out.list, row)
    end
    if out.pets.n > 0 then
        local pets, alone = free_tombs()
        out.pets.open, out.pets.want = #pets, pets_want(waiting, #pets, #alone, long, ours)
    end
    -- (0.119) by age alone six strangers of 112 to 698 days filled the list in eight of ten reports: why ours wait never showed
    local function rank(e) return e.who == 'other' and 3 or e.who == 'pet' and 2 or e.kind and 1 or 0 end
    table.sort(out.list, function(a, b)
        if rank(a) ~= rank(b) then return rank(a) < rank(b) end
        if (a.place == 'indoors') ~= (b.place == 'indoors') then return a.place == 'indoors' end
        if a.days ~= b.days then return a.days > b.days end
        return a.id < b.id
    end)
    for i = #out.list, LIST_MAX + 1, -1 do out.list[i] = nil end
    return out
end
