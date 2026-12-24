-- ai-shop-first (after 0.109.1): a wanted job to the front of its workshop's own list.
--
-- DF's job board works in two steps (DFHack 53.17's timestream.cpp names the ticks: building updates at 20 of every
-- 100, the job auction at 35). A shop's jobs stand in building.jobs; the bench of 24 Dec, two shops of three jobs, saw
-- 16 takers in 16 rounds go to the FIRST job of a shop, never the second or third. So a job behind others is most
-- likely not on the board at all, and "do now" (a flag on the job) has nothing to act on: that run flagged a third job.
-- Whether the flag then counts for a job that IS first, the bench's `first_place` tells.
--
--   front(jobs)              each job (the most pressing first) before the others waiting in its shop; those a dwarf
--                            is at stay where they are. How many were moved. Nothing is made, freed or suspended.
--   rivals(d, t, by, rows, on)   (orders_first_rivals_on, off until the bench says it is needed) a wanted job that
--                            stood first and flagged AFTER ticks untaken: the waiting jobs of the same labour in other
--                            shops are suspended for HOLD ticks, once in AGAIN ticks. Only jobs of the AI's own orders,
--                            never one asked for itself, food, drink or for the dead; a shop with any other waiting job
--                            is left alone. Changes the record d.rivals alone; returns the jobs to suspend and to let
--                            go, for ai-feat-donow, which saves the record first. One that somebody resumed is his.
--@module = true

AFTER, HOLD, AGAIN = 600, 600, 2400
RIVALS_MAX = 12
NEEDED = {PrepareMeal = true, ConstructCoffin = true, ConstructSlab = true, EngraveSlab = true, ConstructSplint = true,
          ConstructCrutch = true}

GAME = GAME or {}
GAME.shop = function(j)
    local b = dfhack.job.getHolder(j)
    local t = b and b:getType()
    return (t == df.building_type.Workshop or t == df.building_type.Furnace) and b or nil
end
GAME.shops = function()
    local out = {}
    for _, k in ipairs({'WORKSHOP_ANY', 'FURNACE_ANY'}) do
        for _, b in ipairs(df.global.world.buildings.other[k]) do table.insert(out, b) end
    end
    return out
end
GAME.worker = function(j) return dfhack.job.getWorker(j) end
GAME.labour = function(j) return reqscript('ai-labor').job_labor(j) end
GAME.ai_orders = function() return reqscript('ai-bridge').ai_orders().ids end
GAME.kind = function(j) return df.job_type[j.job_type] end

local function index(list, id)
    for i, j in ipairs(list) do if j.id == id then return i end end          -- (a DF vector counts from 0)
end

function front(jobs)
    local moved, next_at = 0, {}
    for _, j in ipairs(jobs) do
        pcall(function()
            if GAME.worker(j) then return end
            local b = GAME.shop(j)
            if not b or index(b.jobs, j.id) == nil then return end
            -- the first place no worked job and no job more pressing holds
            local at = next_at[b.id] or 0
            while at < #b.jobs and b.jobs[at].id ~= j.id and GAME.worker(b.jobs[at]) do at = at + 1 end
            local was = index(b.jobs, j.id)
            if was > at then
                b.jobs:insert(at, j)                  -- (first there twice, never in no list at all)
                b.jobs:erase(was + 1)                 -- (the list's pointer only: the job lives on)
                if b.jobs[at].id == j.id then moved = moved + 1 end
            end
            next_at[b.id] = at + 1
        end)
    end
    return moved
end

local function needed(j)
    local k = GAME.kind(j)
    return NEEDED[k] or k == 'CustomReaction' and tostring(j.reaction_name):find('BREW', 1, true) ~= nil
end

-- the waiting jobs of other shops that call for the same hands as j; {} when any reading fails
local function rivals_of(j, d, ids)
    local home, lab, out = GAME.shop(j), GAME.labour(j), {}
    if not home or not lab then return out end
    for _, b in ipairs(GAME.shops()) do
        local list, clean = {}, b.id ~= home.id
        for _, r in ipairs(clean and b.jobs or {}) do
            if not GAME.worker(r) and not r.flags.suspend then
                if r.flags.do_now or d.jobs[tostring(r.id)] or needed(r) or not (r.order_id and ids[tostring(r.order_id)]) then
                    clean = false break
                end
                if GAME.labour(r) == lab then table.insert(list, r) end
            end
        end
        if clean and #out + #list <= RIVALS_MAX then for _, r in ipairs(list) do table.insert(out, r) end end
    end
    return out
end

-- rows: {id, e, j} of the jobs marked now, the most pressing first
function rivals(d, t, by, rows, on)
    d.rivals = type(d.rivals) == 'table' and d.rivals or {}
    local hold, free, open = {}, {}, {}
    for _, w in ipairs(rows) do
        local ok, busy = pcall(GAME.worker, w.j)
        if on and ok and not busy then open[w.id] = w end
    end
    local held = 0
    for id, r in pairs(d.rivals) do
        local j = by[id]
        if not j or not j.flags.suspend then d.rivals[id] = nil            -- gone, or somebody resumed it
        elseif not open[r.f] or t >= r.till or t < r.till - HOLD then
            d.rivals[id] = nil
            table.insert(free, j)
        else held = held + 1 end
    end
    if held > 0 or next(open) == nil then return hold, free end
    for _, w in ipairs(rows) do
        local e = w.e
        if open[w.id] and t - (e.since or t) >= AFTER and not (e.rv and t - e.rv >= 0 and t - e.rv < AGAIN) then
            local ok, list = pcall(function() return rivals_of(w.j, d, GAME.ai_orders()) end)
            if ok and #list > 0 then
                e.rv = t
                for _, r in ipairs(list) do
                    d.rivals[tostring(r.id)] = {f = w.id, till = t + HOLD}
                    table.insert(hold, r)
                end
                break                                                       -- (one job's rivals at a time)
            end
        end
    end
    return hold, free
end
