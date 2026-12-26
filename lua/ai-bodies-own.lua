-- ai-bodies-own (0.118 2.4): the fort's own dead who lie about, and the burial jobs nobody takes.
--
-- Fort B, night of 24 Dec: Sigun and Urvad died in their hospital beds (days 291 and 309 of 255) and both still lay
-- there, rotting, on 1 Granite 256, 44 and 27 days on: 114 tiles of miasma, 3 tombs free, 7 of the 10 unburied on a job.
-- ai-bodies let the own dead be ("own_dead") and counted them nowhere, `entomb_dead` takes none that is on a job, and
-- nothing ever put DF's burial job (PlaceItemInTomb, labour HAUL_BODY) before the haulers' other work. So here:
--   push      the untaken burial jobs of those indoors, the longest dead first (class bodies, with the dump jobs)
--   summary   section bodies.own: {n, indoors, indoors3, oldest_days, on_job, taken, first, tomb_no_job, list}
--             (tomb_no_job: a tomb is theirs, but no job stands; B had two outside like that for a year, why isn't known)
-- Nobody is sent outside for one, and nothing of the own dead is ever marked, moved or taken out of the game.
--@ module = true

LIST_MAX = 6

-- item id -> {job, taken}: the fort's burial jobs
function burial_jobs()
    local by, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and df.job_type[j.job_type] == 'PlaceItemInTomb' then
            local okw, w = pcall(dfhack.job.getWorker, j)
            pcall(function()
                for _, r in ipairs(j.items) do
                    if r.item then by[r.item.id] = {job = j, taken = not okw or w ~= nil} end
                end
            end)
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

-- rows: {it, kind, x, y, z, place, days} (ai-bodies' pass). The jobs to go first, the longest dead first.
function push(rows, safe)
    local by, l, out = burial_jobs(), {}, {}
    for _, r in ipairs(rows) do
        local j = by[r.it.id]
        if pushed(r, j, safe) then table.insert(l, {job = j.job, days = r.days or 0}) end
    end
    table.sort(l, function(a, b)
        if a.days ~= b.days then return a.days > b.days end
        return a.job.id < b.job.id
    end)
    for _, e in ipairs(l) do table.insert(out, e.job) end
    return out
end

-- held: {job id = true}, asked for already
function summary(rows, safe, held)
    local by = burial_jobs()
    local oko, owners = pcall(function() return reqscript('ai-welfare').tomb_owners() end)
    owners = oko and type(owners) == 'table' and owners or {}
    local out = {n = #rows, indoors = 0, indoors3 = 0, oldest_days = 0, on_job = 0, taken = 0, first = 0, tomb_no_job = 0, list = {}}
    for _, r in ipairs(rows) do
        local j, d = by[r.it.id], r.days or 0
        if r.place == 'indoors' then
            out.indoors = out.indoors + 1
            out.oldest_days = math.max(out.oldest_days, d)
            if d >= 3 then out.indoors3 = out.indoors3 + 1 end
        end
        local tomb = select(2, pcall(function() return owners[r.it.unit_id] end)) == true
        if j then
            out.on_job = out.on_job + 1
            if j.taken then out.taken = out.taken + 1 end
            if pushed(r, j, safe) and not flag(j.job.flags, 'do_now') and not held[tostring(j.job.id)] then out.first = out.first + 1 end
        elseif tomb then
            out.tomb_no_job = out.tomb_no_job + 1
        end
        table.insert(out.list, {id = r.it.id, x = r.x, y = r.y, z = r.z, days = d, place = r.place, tomb = tomb or nil,
                                job = j and (j.taken and 'taken' or 'waits') or nil})
    end
    table.sort(out.list, function(a, b)
        if a.days ~= b.days then return a.days > b.days end
        return a.id < b.id
    end)
    for i = #out.list, LIST_MAX + 1, -1 do out.list[i] = nil end
    return out
end
