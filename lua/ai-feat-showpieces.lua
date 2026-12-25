--@module = true
PART_VERSION = '0.109.5'
-- ai-feat-showpieces (0.110 9.1, brain/features/f_showpieces.py): a landmark built to its end.
--
-- The night of 24 Dec: both two-level halls (A project 84, B 87) lost their lower level after 337 days with 0 of 247
-- tiles dug (its stair had been marked as floor: mended in 0.109.2); the hall above was finished and called "built",
-- the middle never opened, and nothing ever came back to it.
--
--   action landmark_resume {landmark_id}: the cancelled levels of a landmark of which at least one level is dug: put
--       back among the levels under way and marked again, stairs first, when their rock is still whole and dry and a
--       building slot is free. A landmark whose levels have left the projects' list can't be.

RESUME_MOST = 2
RESUME_PRIORITY = 3

local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function no(why, t) t = t or {}; t.ok, t.rejected, t.error = false, true, why; return t end

-- The rock left of a level: how many tiles are still to dig, or why it can't be dug any more.
function rock_of(p)
    local b, n, tiles = B(), 0, {}
    local a = b.anchor_of(p)
    for x, col in pairs(b.layouts.tiles_from_dig(b.cells_of(p, 'dig'))) do
        for y in pairs(col) do
            local t = b.tile_info(a.x + x, a.y + y, p.z)
            if not t then return nil, 'its rock can\'t be read' end
            if t.liquid or t.aquifer or t.warm then return nil, 'water or warm rock lies in it now' end
            if t.shape == 'WALL' then
                if not b.natural_wall(t) then return nil, 'something is built there now' end
                n = n + 1
                table.insert(tiles, {x = a.x + x, y = a.y + y})
            end
        end
    end
    local why = b.dig_check_tiles(tiles, p.z, 'landmark')
    if why then return nil, tostring(why) end
    for _, q in ipairs(b.open_projects(b.load_projects())) do
        for _, box in ipairs(q.id ~= p.id and b.project_areas(q) or {}) do
            for _, own in ipairs(b.project_areas(p)) do if b.overlaps(own, box) then return nil, 'another level is being dug there' end end
        end
    end
    return n
end

function resume(a)
    local b = B()
    local id = math.tointeger(a.landmark_id)
    local d, rec = b.landmarks_data(), nil
    for _, l in ipairs(d.list) do if l.landmark_id == id then rec = l end end
    if not rec then return no('no such landmark') end
    if rec.ground == 'surface' then return no('a landmark above ground goes on by itself') end
    local tried = math.tointeger(rec.resumed) or 0
    if tried >= RESUME_MOST then return no(('taken up again %d times already'):format(tried), {gone = true}) end
    local data, by = b.load_projects(), {}
    for _, p in ipairs(data.list) do by[p.id] = p end
    local again, stands = {}, false
    for _, pid in ipairs(rec.project_ids or {}) do
        local p = by[pid]
        if p and p.phase == 'cancelled' then table.insert(again, p)
        elseif p then stands = true end                  -- (one closed long ago is no longer listed: dug)
    end
    if #again == 0 then return no('no level of it was given up, or it is too long ago', {gone = true}) end
    if not stands and #again >= #(rec.project_ids or {}) then return no('no level of it stands: nothing to finish', {gone = true}) end
    local open_ = b.open_projects(data)
    if #open_ >= b.slot_cap(open_) then return no(('already %d unfinished building projects'):format(#open_), {waiting = true}) end
    local tiles = 0
    for _, p in ipairs(again) do
        local n, why = rock_of(p)
        if not n then return no(('level %s: %s'):format(tostring(p.id), why), {gone = true}) end
        tiles = tiles + n
    end
    local out = {ok = true, landmark_id = id, levels = #again, tiles = tiles, project_ids = {}, dry_run = a.dry_run or nil}
    for _, p in ipairs(again) do table.insert(out.project_ids, p.id) end
    if a.dry_run then return out end
    local now = b.now_tick()
    for _, p in ipairs(again) do
        p.phase, p.unreached, p.cancelled_tick, p.cancelled_year, p.dig_pri = 'dig', nil, nil, nil, nil
        p.started = {year = now // 403200, tick = now % 403200}
        p.dug_seen, p.resumed = nil, true
    end
    if b.save_projects(data) == false then return {ok = false, error = 'could not save the levels: nothing changed'} end
    rec.status, rec.stage, rec.done, rec.resumed = 'building', 'levels', nil, tried + 1
    for _, e in ipairs(type(rec.open) == 'table' and rec.open or {}) do e.done, e.stalled, e.wait_on, e.wait_since = nil, nil, nil, nil end
    U.site_put(b.LANDMARKS_KEY, d)
    local marked = 0
    for _, p in ipairs(again) do
        local r = b.prioritize_project(p.id, RESUME_PRIORITY)
        marked = marked + (r and r.ok and math.tointeger(r.tiles) or 0)
        if r and not r.ok then out.warning = r.error end
    end
    out.marked = marked
    return out
end

FEATURE = {
    name = 'showpieces',
    actions = {landmark_resume = resume},
    dry_ok = {'landmark_resume'},
}
