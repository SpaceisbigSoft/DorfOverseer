-- ai-scenario-stair (0.119): breakers of buildings before the old stair the AI has closed for good (lua/ai-stair-wall.lua, stair_wall_on).
-- brain/scenario_stair.py judges it. Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own.
--
--   bench()      {state = 'ready' (closed, its floor stands) | 'building' | 'waiting', why, x, y, z, at, bare}: the bench waits for "ready"
--   stair_trolls {count, race}   every surface gate shut and everybody of ours fetched in (ai-scenario-prey alone), and in that tick trolls
--                15 to 25 tiles from the stair on open ground
-- The record: {x, y, z, foes (alive now), near (tiles from the stair, the least), by (ticks one was within CLOSE), stands, broken_at, in_at}
--@ module = true

BEAT, CLOSE = 25, 5

local function reject(why) return {ok = false, rejected = true, error = why} end

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.report() return reqscript('ai-stair-wall').report() end
function GAME.tile(p) return reqscript('ai-builder').tile_info(p.x, p.y, p.z) end
function GAME.spot(T, p) return reqscript('ai-scenario-dry').spot(T, {{x = p.x, y = p.y, z = p.z, kind = 'surface'}}) end
function GAME.alone(T, place) return reqscript('ai-scenario-prey').alone(T, place) end
function GAME.foe(id)
    local u = df.unit.find(id)
    if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not u.flags1.caged then return {x = u.pos.x, y = u.pos.y, z = u.pos.z} end
end
function GAME.begin(scene, fn, T) return reqscript('ai-scenario-scenes').begin_scene('stair_trolls', scene, BEAT, fn, T) end

local function stands(p)
    local t = GAME.tile(p)
    if not t then return nil end
    return t.material == 'CONSTRUCTION' and (t.shape == 'FLOOR' or t.shape == 'WALL')
end

function bench()
    local r = GAME.report()
    if r.op then return {state = 'building', stage = r.op.stage, why = 'at ' .. tostring(r.op.stage) .. (r.op.why and ': ' .. r.op.why or '')} end
    for _, w in ipairs(r.walled) do
        if not w.opened and stands(w) then return {state = 'ready', x = w.x, y = w.y, z = w.z, at = w.at, bare = w.bare} end
    end
    return {state = 'waiting', why = 'the old stair is not closed yet'}
end

function look(run, s)
    local t, T, ig = GAME.now(), run.T, run.T.interior_group()
    local up, by = stands(s), false
    if up == false and not s.broken_at then s.broken_at = t end
    if up ~= nil then s.stands = up end
    s.foes = 0
    for _, id in ipairs(run.ids) do
        local p = GAME.foe(id)
        if p then
            s.foes = s.foes + 1
            local d = math.max(math.abs(p.x - s.x), math.abs(p.y - s.y), math.abs(p.z - s.z))
            s.near = math.min(s.near or 999, d)
            by = by or d <= CLOSE
            if not s.in_at and ig and ig > 0 and T.outside(p) == false and T.group(p) == ig then s.in_at = t end
        end
    end
    if by then s.by = s.by + (t - (run.looked or run.start)) end
end

function stage(a, dry, T)
    local was = not dry and T.hold_result('stair_trolls')
    if was then return was end
    local g = T.danger_about(false)
    if g then return reject('there is already a threat on the map (' .. T.plain_name(g) .. ')') end
    local w = bench()
    if w.state ~= 'ready' then return reject(w.why) end
    local p, why = GAME.spot(T, w)
    if not p then return reject(why) end
    if dry then return {ok = true, dry_run = true, spot = p} end
    return GAME.alone(T, function()
        local at, no = GAME.spot(T, w)
        if not at then return reject(no) end
        local r = T.goblins({count = a.count or 8, race = a.race or 'TROLL', equip = false, spot = at}, false)
        if not r.ok then return r end
        r.what, r.name = 'stair_trolls', ('%d trolls by the old stair'):format(#r.units)
        local run = GAME.begin({x = w.x, y = w.y, z = w.z, bare = w.bare, by = 0, stands = true}, look, T)
        run.ids = r.units
        return r
    end)
end
