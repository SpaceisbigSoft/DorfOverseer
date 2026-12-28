-- ai-full-hands (0.118, 3.6): the end of the "Store item in bin: Drop-off inaccessible" storms, told by DF's own reports.
--
-- No bin is at fault. A dwarf carrying goods is put in a burrow (the recreation burrow, the weather's shelter); the pile lies
-- outside it, and DF makes and calls off his store job once a tick. Fort B, game 8: Mafol Nishfikod, in the recreation burrow since
-- 26 Galena, 2,516 cancels in the 2,515 ticks up to the snapshot; Eral Limulethad 113 in 113; the night of 24 Dec, Mafol Umamiteb
-- 3,579 in 3,588. ai-feat-farms look_hands (0.106) was to end them and freed nobody in any saved state of games 7, 8 and that night: it asks for a NEW store job in his
-- hand at each look, on the same tile, and (inferred) between two ticks he has none.
-- So here his job is not asked for: a dwarf kept to a burrow who carries something for hauling, has no job or a store job, and by
-- whose name DF's drop-off cancels grew by GREW or more since the last look, LOOKS looks running: it is laid at his feet.
--
--   look(dry)    one look (ai-feat-farms' watch, each 50 ticks); {stuck, freed = {rows}}
--   report()     farms_watch.full_hands: {freed, refused, last = {rows}, now = {{id, item, kind, job (none: no job between two ticks), same (as at
--                the look before: his tile), cancels, n}}}: `now` tells what the old look missed
--@ module = true

LOOKS, GREW = 3, 10
WINDOW = 28 * 1200           -- a storm's rows run together under the time of the first
STALE = 200                  -- a look older than this no longer counts
ROWS = 4

S = S or {hits = {}, freed = 0, refused = 0, last = {}}

local U = reqscript('ai-util')

local function store_job(j)
    local name = df.job_type[j.job_type]
    return type(name) == 'string' and name:find('^Store') ~= nil and name or nil
end

local function kept(u)
    local ok, yes = pcall(function() return #u.burrows > 0 or df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    return ok and yes == true
end

-- what he carries to bring somewhere (not worn, held as a weapon or strapped on)
local function hauled(u)
    local out = {}
    pcall(function()
        for _, inv in ipairs(u.inventory) do
            if inv.mode == df.inv_item_role_type.Hauled and inv.item then table.insert(out, inv.item) end
        end
    end)
    return out
end

local function drop_off(text)
    return text:find('cancels Store item', 1, true) ~= nil and text:find('Drop-off inaccessible', 1, true) ~= nil
end

-- DF's drop-off cancels of store jobs by the name before the comma or the nickname (a function: the reports are read once a look, if at all)
local function storm_reader()
    local rows
    return function(u)
        local ok, n = pcall(function()
            if not rows then
                local T = reqscript('ai-threats')
                rows = T.kept_cancels and T.kept_cancels('drop_off', WINDOW, drop_off) or T.cancel_rows(WINDOW)
            end
            local full = dfhack.units.getReadableName(u)
            local name = full:match('^(.-) "') or full:match('^(.-),') or full
            local sum = 0
            for _, r in ipairs(rows) do
                if r.text:sub(1, #name) == name and r.text:find('^[ ,]', #name + 1) and drop_off(r.text) then
                    sum = sum + (r.n or 1)
                end
            end
            return sum
        end)
        return ok and n or 0
    end
end

function look(dry)
    local now, out, seen = U.now_tick(0), {ok = true, dry_run = dry or nil, stuck = 0, freed = {}}, {}
    local storm = storm_reader()
    for _, u in ipairs(U.citizens(false, true)) do
        local j = u.job.current_job
        local name = j and store_job(j)
        local things = (not j or name) and kept(u) and hauled(u) or {}
        if #things > 0 then
            local it, n = things[1], storm(u)
            local h = S.hits[u.id]
            local fits = h and h.item == it.id and now > h.at and now - h.at <= STALE
            local grew = fits and n - h.cancels >= GREW
            local row = {item = it.id, at = now, cancels = n, n = grew and h.n + 1 or 0, job = name or 'none', kind = df.item_type[it:getType()],
                         x = u.pos.x, y = u.pos.y, z = u.pos.z}
            if fits then row.same = h.x == row.x and h.y == row.y and h.z == row.z end
            seen[u.id] = row
            if row.n >= LOOKS then
                out.stuck = out.stuck + 1
                local rec = {id = u.id, item = it.id, kind = row.kind, job = row.job, cancels = n, tick = now, x = row.x, y = row.y, z = row.z, things = 0}
                if not dry then
                    if j then dfhack.job.removeJob(j) end
                    for _, x in ipairs(things) do
                        if dfhack.items.moveToGround(x, xyz2pos(row.x, row.y, row.z)) then rec.things = rec.things + 1 end
                    end
                    row.n = 0
                    if rec.things > 0 then
                        S.freed = S.freed + 1
                        table.insert(S.last, 1, rec)
                        S.last[ROWS + 1] = nil
                    else S.refused = S.refused + 1 end
                end
                table.insert(out.freed, rec)
            end
        end
    end
    if not dry then S.hits = seen end
    return out
end

function report()
    local now = {}
    for id, h in pairs(S.hits) do
        if h.cancels > 0 then
            table.insert(now, {id = id, item = h.item, kind = h.kind, job = h.job, same = h.same, cancels = h.cancels, n = h.n})
        end
    end
    table.sort(now, function(a, b) return a.id < b.id end)
    for i = #now, ROWS + 1, -1 do now[i] = nil end
    return {freed = S.freed, refused = S.refused, last = S.last, now = now}
end

function unload()
    S = {hits = {}, freed = 0, refused = 0, last = {}}
    pcall(function() reqscript('ai-threats').CANCELS_KEPT = {} end)      -- (another save's reports)
end
