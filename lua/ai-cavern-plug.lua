-- (G1, 2 Dec) The cavern way's PLUG: a constructed wall in its tunnel while
-- no drawbridge works there (lua/ai-cavern-way.lua, kept under 60 KB).
--
-- Fort A, 2 Dec 08:51: a forgotten beast (a building destroyer: it breaks
-- doors and hatches) came up the cavern way and killed ~29 in 3 minutes. The
-- way stood "door_building", guard "door only": its tunnel's drawbridge was
-- never built and linked (B too: "breach" on its door only, 21 dead on 29
-- Nov). The seal said "every door and hatch on the way down is locked
-- already". A building destroyer breaks buildings (doors, hatches, even a
-- drawbridge in some versions); it cannot break a construction or rock. So:
--   * the way opened into the cavern (its last tile dug) with no drawbridge
--     built AND linked (never placed, being built, given up): a wall is
--     built on a tunnel tile on the fort side of the door (spot(): the 2nd
--     tile on, the drawbridge's spot stays free) and the way counts closed:
--     its gate opens for no job (webs, hunts wait); the drawbridge's steps
--     go on behind the plug (the door's after: it stands beyond the plug);
--     Its builders reach it through a fort level joined to the column below
--     the hatch (B, D, E) or through the hatch, opened for them (open_for
--     'plug', never against the seal): reach(); none of these is said loudly
--     (DF builds no wall on a stair tile, so the column itself takes none);
--   * the drawbridge built and linked (and raised): the plug is taken down
--     (designateRemove) and the way works as before;
--   * ai-cavern-way's status keeps a new way's last tile undug until its
--     drawbridge is built and linked (no new way is ever on its door only);
--   * the seal (lua/ai-threats-seal.lua seal_plug) never answers "locked
--     already" for a way that would not hold: it says so and orders the plug.
--
--   spot(d)                  the plug's tile {x, y, z} or nil
--   look(d)                  {x, y, z, built, planned, removing} or nil
--   held(st)                 the way's drawbridge built and linked
--   step(d, st, dry_run, t, urgent, no_gate)  build_step's plug step, or nil (the way's own go on)
--   act(a, dry_run)          the action: cavern_way step 'plug' {urgent}
--   seal_plug(dry_run, layer) the seal's look: {held} or {unheld = words, plug = result}
--   unmark(p, dry_run)       the last tile's dig mark taken off (a breach before the bridge)
--   reach(d)                 how its builders get to it: 'joined', 'gate', or nil and why not
--   report(out, d, st, off)  the section's plug (reach, unreachable, error), breached and guard
--@ module = true

PLUG_TEXT = 'Cw'
CLOSE_TILES = 12            -- a danger this near the plug's tile: its builders aren't let down
HOLD_TILES = 30             -- (0.110 r2) one this near its tile: walled whoever is still beyond; farther off they come back first

local function CW() return reqscript('ai-cavern-way') end
local function U() return reqscript('ai-util') end
local function B() return reqscript('ai-builder') end

local function load() local d = U().site_get(CW().SITE_KEY, {}); return type(d) == 'table' and d or {} end
local function save(d) U().site_put(CW().SITE_KEY, d, true) end
local function now() local ok, t = pcall(function() return U().abs_tick() end); return ok and t or 0 end
local function read(x, y, z)
    local ok, t = pcall(function() return B().tile_info(x, y, z) end)
    return ok and t or nil
end
local function off()
    local ok, v = pcall(function() return B().elevation_offset() end)
    return ok and tonumber(v) or 0
end
local function wait(why, extra)
    local r = {ok = false, rejected = true, waiting = true, nothing_to_do = true, error = why}
    for k, v in pairs(extra or {}) do r[k] = v end
    return r
end

-- a Construction building (a planned wall) on the tile, or nil
local function planned_at(p)
    local ok, b = pcall(function() return dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z)) end)
    if not ok or not b then return nil end
    local okt, ty = pcall(function() return df.building_type[b:getType()] end)
    return (okt and ty == 'Construction') and b or nil
end

local function free_floor(t)
    return t ~= nil and t.shape == 'FLOOR' and not t.building and not t.designated and not t.liquid
end

-- The plug's tile: the one on record, else the first free tunnel tile from
-- the 2nd on (the 1st is the drawbridge's), short of the door's
function spot(d)
    local plan = type(d) == 'table' and d.plan or nil
    if type(plan) ~= 'table' or type(plan.tunnel) ~= 'table' then return nil end
    if type(d.plug) == 'table' and tonumber(d.plug.x) then return {x = d.plug.x, y = d.plug.y, z = d.plug.z} end
    local n = #plan.tunnel
    for i = (n >= 3 and 2 or 1), n - 1 do
        local p = plan.tunnel[i]
        if type(p) == 'table' and free_floor(read(p.x, p.y, p.z)) then return {x = p.x, y = p.y, z = p.z} end
    end
    return nil
end

-- (item16) A RemoveConstruction job at the tile (DF takes the designation off
-- once a job takes it: C, E marked it again every 15 s, 163 times in 3 h)
local function removal_job(p)
    local ok, yes = pcall(function()
        for _, j in require('utils').listpairs(df.global.world.jobs.list) do
            if j.job_type == df.job_type.RemoveConstruction and j.pos.x == p.x and j.pos.y == p.y
                    and j.pos.z == p.z then
                return true
            end
        end
        return false
    end)
    return ok and yes == true
end

-- (0.118) its removal called off: the mark and the jobs at it
function keep_plug(p)
    dfhack.maps.getTileFlags(p.x, p.y, p.z).dig = df.tile_dig_designation.No
    local gone = {}
    for _, j in require('utils').listpairs(df.global.world.jobs.list) do
        if j.job_type == df.job_type.RemoveConstruction and j.pos.x == p.x and j.pos.y == p.y and j.pos.z == p.z then table.insert(gone, j) end
    end
    for _, j in ipairs(gone) do dfhack.job.removeJob(j) end
    if #gone > 0 then pcall(function() B().job_tiles(true) end) end
end

-- (item16) the plug counts "being taken down" while its mark is on the tile,
-- a removal job is at it, or its marking (d.plug.removing) is under this old
REMOVING_TICKS = 2 * 1200

function look(d)
    local p = spot(d)
    if not p then return nil end
    local t = read(p.x, p.y, p.z) or {}
    p.built = t.shape == 'WALL' and t.material == 'CONSTRUCTION' or false
    p.planned = (not p.built and planned_at(p) ~= nil) or false
    local at = type(d.plug) == 'table' and tonumber(d.plug.removing) or nil
    local young = at ~= nil and now() - at >= 0 and now() - at < REMOVING_TICKS
    p.removing = (p.built and (t.designated or young or removal_job(p))) and true or false
    return p
end

function held(st)
    return type(st) == 'table' and type(st.bridge) == 'table' and st.bridge.built == true and st.bridge_linked == true
end

local function where(p) return ('x%d y%d elevation %d'):format(p.x, p.y, p.z + off()) end

local function free_stones()
    local n = 0
    pcall(function()
        for _, kind in ipairs({'BOULDER', 'BLOCKS'}) do
            for _, it in ipairs(df.global.world.items.other[kind]) do
                local okf, free = pcall(U().item_free, it)
                if okf and free then n = n + 1 end
                if n >= 5 then return end
            end
        end
    end)
    return n
end

local function opens() local ok, v = pcall(function() return reqscript('ai-cavern-open').on() end); return ok and v == true end
-- (0.110) a level the citizens can't walk to brings no builder
local function cut_off(joins)
    local ok, cut = pcall(function() local O = reqscript('ai-cavern-open'); return O.on() and O.joined(joins) == false end)
    return ok and cut == true
end

-- The gate opened for the plug's builders where no fort level reaches the
-- column (as the drawbridge's: open_for 'plug', the watcher on); nil: not needed
-- down: the plug is to be taken away: the drawbridge before it is lowered too (the wall holds the way until then)
local function open_for_plug(d, st, p, dry_run, t, down)
    local bridge = down and st.bridge_linked and st.bridge_up and st.bridge and st.bridge_lever or nil
    if not (st.hatch_closed or bridge) or not st.lever then return nil end
    local okj, joins = pcall(function() return CW().column_joins(read, d.plan) end)
    if okj and type(joins) == 'table' and #joins > 0 and not cut_off(joins) and not bridge then return nil end
    if st.gate == 'pulling' then return wait('the gate is being pulled') end
    local oks, sealed = pcall(function() return next(reqscript('ai-threats').load_state().sealed or {}) ~= nil end)
    if not oks or sealed then      -- the seal holds the gate shut: never opened against it (no flapping)
        return wait('the seal holds the way\'s gate shut: the plug waits for builders who can reach it')
    end
    local okn, near = pcall(function() return CW().dangers_near(p, CLOSE_TILES) end)
    if okn and type(near) == 'table' and #near > 0 then
        return wait(('%s is near the plug\'s tile: its builders wait'):format(tostring(near[1].name)))
    end
    if bridge then
        local okh, held_, who = pcall(function() return reqscript('ai-gates').bridge_hold(st.bridge.b, false) end)
        if not okh or held_ then return wait('the drawbridge can\'t be lowered now: ' .. tostring(okh and who or 'who is under it could not be read')) end
    end
    if dry_run then return {ok = true, dry_run = true, stage = 'open_for_plug'} end
    local okp, pulled = pcall(function()
        local G = reqscript('ai-gates')
        if bridge and not G.pull_instant(st.bridge_lever.id) then return false end
        return not st.hatch_closed or G.pull_instant(st.lever.id)
    end)
    if not (okp and pulled) then return {ok = false, error = 'the gate would not open for the plug\'s builders'} end
    d.open_for, d.opened_tick = 'plug', t
    save(d)
    pcall(function() CW().watch_start() end)
    return {ok = true, stage = 'open_for_plug'}
end

local function announce(text, color)
    pcall(function() dfhack.gui.showAnnouncement('AI Overseer: ' .. text, color or COLOR_YELLOW, true) end)
end

-- (0.110 r2) Who is beyond the plug, and must it stand all the same? n (nil: not read), first, near (the danger's
-- name). A wall let nobody back in: an urgent one was placed over a miner's head while the seal called him up.
local function left_out(d, shut, p)
    local okb, by = pcall(function() return CW().beyond(d, shut) end)
    local n = okb and type(by) == 'table' and tonumber(by.n) or nil
    if n and n > 0 and type(by.us) == 'table' then
        -- (not its own builder on the stair, or on the tunnel's tiles before it)
        local t, near_side = d.plan.top, {}
        for _, c in ipairs(d.plan.tunnel) do
            near_side[c.x .. ',' .. c.y .. ',' .. c.z] = true
            if c.x == p.x and c.y == p.y then break end
        end
        for _, u in ipairs(by.us) do
            local q = u.pos
            if near_side[q.x .. ',' .. q.y .. ',' .. q.z] or (q.x == t.x and q.y == t.y and q.z <= t.z and q.z >= d.plan.bottom_z) then n = n - 1 end
        end
    end
    local okn, near = pcall(function() return CW().dangers_near(p, HOLD_TILES) end)
    return n, n and by.first, okn and type(near) == 'table' and near[1] and tostring(near[1].name) or nil
end

-- The wall placed (buildingplan takes stone the fort has). urgent: a beast about; whoever is beyond comes
-- back first (the seal calls them up), unless it is near the way already
local function place(d, st, p, dry_run, t, urgent)
    local n, first, near = left_out(d, st.closed == true, p)
    if n ~= 0 and not (urgent and near) and (n or urgent) then
        return wait(n and ('%d citizen(s) beyond the way (%s): the plug waits for them'):format(n, tostring(first))
                    or 'who is beyond the way could not be read: the plug waits', {beyond = n})
    end
    local t0 = read(p.x, p.y, p.z)
    if not free_floor(t0) then
        return {ok = false, rejected = true, error = ('the plug\'s tile (%s) is not free floor'):format(where(p))}
    end
    local stones = free_stones()
    local res = {ok = true, stage = 'plug', x = p.x, y = p.y, z = p.z, elevation = p.z + off(), stones = stones,
                 waits_stone = stones == 0 or nil, urgent = urgent or nil}
    if dry_run then res.dry_run = true; return res end
    local okq, qs = pcall(function() return B().quickfort_apply('build', {{x = 0, y = 0, text = PLUG_TEXT}}, p.z, p.x, p.y) end)
    if not (okq and B().stat(qs, 'build_designated') >= 1) then
        return {ok = false, error = ('the game would not place the plug (a wall) at %s'):format(where(p))}
    end
    d.plug = {x = p.x, y = p.y, z = p.z, placed = t, urgent = urgent or nil}
    save(d)
    res.stage = 'plug_placed'
    local rc, rwhy = reach(d)
    res.reach, res.unreachable = rc, rwhy
    if not rc then announce('the cavern way\'s plug: ' .. rwhy, COLOR_LIGHTRED) end
    announce(('the cavern way has no working drawbridge: walled shut at %s until it does'):format(where(p)),
             urgent and COLOR_LIGHTRED or COLOR_YELLOW)
    return res
end

-- The plug taken down once the drawbridge works (raised first: the way's own step)
local function remove(d, st, p, dry_run, t)
    if p.removing then
        -- (r2: a danger shut the gate on its builder: opened again once it is safe)
        return p.built and opens() and open_for_plug(d, st, p, dry_run, t, true) or wait('the plug is being taken down')
    end
    if p.planned and not p.built then
        if dry_run then return {ok = true, dry_run = true, stage = 'plug_cancel'} end
        local b = planned_at(p)
        local ok = b and pcall(dfhack.buildings.deconstruct, b)
        d.plug = nil
        save(d)
        return {ok = ok and true or false, stage = 'plug_cancel', error = (not ok) and 'the planned plug would not come down' or nil}
    end
    if not p.built then
        if type(d.plug) == 'table' and not dry_run then d.plug = nil; save(d) end
        return nil
    end
    if opens() then
        -- (0.110 r2) nobody gets to it past the raised drawbridge or the shut hatch: opened for its builder first
        local o = open_for_plug(d, st, p, dry_run, t, true)
        if o then return o end
    elseif not st.bridge_up then return nil end      -- the way raises its drawbridge first
    if dry_run then return {ok = true, dry_run = true, stage = 'plug_removing', x = p.x, y = p.y, z = p.z} end
    local okr, done = pcall(function() return dfhack.constructions.designateRemove(xyz2pos(p.x, p.y, p.z)) end)
    if not okr then okr, done = pcall(function() return dfhack.constructions.designateRemove(p.x, p.y, p.z) end) end
    if not (okr and done) then return {ok = false, error = ('the plug at %s would not be marked for removal'):format(where(p))} end
    d.plug = d.plug or {x = p.x, y = p.y, z = p.z}
    d.plug.removing = t
    save(d)
    announce(('%s: its plug at %s taken down'):format(held(st) and 'the cavern way\'s drawbridge works'
             or 'someone is beyond the cavern way', where(p)), COLOR_GREEN)
    return {ok = true, stage = 'plug_removing', x = p.x, y = p.y, z = p.z}
end

-- build_step's plug step (before the way's own): a result, or nil
function step(d, st, dry_run, t, urgent, no_gate)
    if type(d) ~= 'table' or type(d.plan) ~= 'table' or type(st) ~= 'table' then return nil end
    local p = look(d)
    if not p then return nil end
    t = t or now()
    if held(st) then return remove(d, st, p, dry_run, t) end
    if not st.breached then return nil end
    if p.built or p.planned then
        -- (0.110 r2) never walled out for good: someone beyond it and no danger near takes it away again
        local n, first, near = left_out(d, p.built or st.closed == true, p)
        local oks, shut = pcall(function() return next(reqscript('ai-threats').load_state().sealed or {}) ~= nil end)
        if (n or 0) > 0 and not near and (p.planned or oks and not shut) then
            local r = remove(d, st, p, dry_run, t)
            if r then r.why = ('%d citizen(s) beyond it (%s)'):format(n, tostring(first)); return r end
        end
    end
    if p.built then
        if d.open_for == 'plug' and not dry_run then
            -- the plug stands: the builders' opening shut (nobody left out there)
            local okb, by = pcall(function() return CW().beyond(d, false) end)
            if not (okb and type(by) == 'table' and (tonumber(by.n) or 0) > 0) then
                local okg, r = pcall(function() return CW().set_gate(false, 'the plug stands', false) end)
                if okg and type(r) == 'table' and r.ok then return {ok = true, stage = 'plug_built_shut'} end
            end
        end
        return nil
    end
    if p.planned then
        return (not no_gate and open_for_plug(d, st, p, dry_run, t))
            or wait(('the plug (a wall at %s) waits for its builders'):format(where(p)), {plug = 'planned'})
    end
    return place(d, st, p, dry_run, t, urgent)
end

-- The action (cavern_way step 'plug'): a = {urgent}
function act(a, dry_run)
    a = a or {}
    local d = load()
    if type(d.plan) ~= 'table' then return {ok = false, rejected = true, error = 'no cavern way'} end
    local st = CW().status(d)
    if held(st) then
        return {ok = false, rejected = true, nothing_to_do = true, error = 'the way\'s drawbridge is built and linked: no plug needed'}
    end
    if not st.breached then
        return {ok = false, rejected = true, nothing_to_do = true, error = 'the way is not opened into the cavern yet: the rock holds it'}
    end
    local p = look(d)
    if not p then return {ok = false, rejected = true, error = 'no tunnel tile of the way takes the plug'} end
    if p.built then return {ok = false, rejected = true, nothing_to_do = true, error = 'the way is walled shut already (' .. where(p) .. ')'} end
    return step(d, st, dry_run, now(), a.urgent == true)
end

-- The seal's look at the way: {} (none, another layer), {held = 'bridge'|'rock'|'plug'}
-- or {unheld = words, plug = the placing's result} (placed now, urgent)
function seal_plug(dry_run, layer)
    local d = load()
    if type(d.plan) ~= 'table' then return {} end
    if layer and layer ~= 'all caverns' and d.layer and layer ~= d.layer then return {} end
    local st = CW().status(d)
    if held(st) then return {held = 'bridge'} end
    if not st.breached then return {held = 'rock'} end
    local p = look(d)
    if p and p.removing and not dry_run then
        -- (0.118) a removal ordered in quieter days (somebody beyond it) went on behind the seal, which counted on the wall: called off
        pcall(function() keep_plug(p) end)
        if type(d.plug) == 'table' then d.plug.removing = nil; save(d) end
        p = look(d)
    end
    if p and p.built and p.removing then
        return {unheld = 'NOT HELD: the plug in its tunnel at ' .. where(p) .. ' is being taken down'}
    end
    if p and p.built then return {held = 'plug', x = p.x, y = p.y, z = p.z} end
    local r = p and step(d, st, dry_run, now(), true, true) or {ok = false, error = 'no tunnel tile takes the plug'}
    local words = 'NOT HELD: no working drawbridge, its door alone does not hold a beast that breaks buildings; '
    local rc, rwhy = reach(d)
    if p and not rc then
        words = words .. 'the plug at ' .. where(p) .. ' is placed but ' .. rwhy
    elseif p and r.ok then
        words = words .. ('walled shut at %s now (the plug%s)'):format(where(p), dry_run and ', a dry run' or '')
    elseif p and p.planned then
        words = words .. ('its plug at %s waits for its builders'):format(where(p))
    else
        words = words .. 'the plug could not be placed: ' .. tostring(r.error):sub(1, 80)
    end
    return {unheld = words, plug = r}
end

-- The last tile into the cavern unmarked (its dig job taken off): no breach before the drawbridge
function unmark(p, dry_run)
    if type(p) ~= 'table' then return {ok = false, error = 'no door tile'} end
    if dry_run then return {ok = true, dry_run = true, stage = 'breach_unmark'} end
    local ok = pcall(function()
        local des = dfhack.maps.getTileFlags(p.x, p.y, p.z)
        des.dig = df.tile_dig_designation.No
        local blk = dfhack.maps.getTileBlock(p.x, p.y, p.z)
        if blk then blk.flags.designated = true end
    end)
    local function jobs()
        local l = {}
        for _, j in require('utils').listpairs(df.global.world.jobs.list) do
            if j.job_type == df.job_type.Dig and j.pos.x == p.x and j.pos.y == p.y and j.pos.z == p.z then
                table.insert(l, j)
            end
        end
        return l
    end
    -- (0.110 r2) a job left is a miner who digs on: taken off, and looked at again before it is said to be gone
    local okj, left = pcall(function()
        local gone = jobs()
        for _, j in ipairs(gone) do pcall(dfhack.job.removeJob, j) end
        if #gone > 0 then pcall(function() reqscript('ai-builder').job_tiles(true) end) end      -- (0.109) freed: not kept for this moment's readers
        return #gone > 0 and #jobs() or 0
    end)
    if not ok then return {ok = false, error = 'the last tile\'s dig mark would not come off'} end
    if not okj or left > 0 then return {ok = false, error = 'the last tile\'s dig job would not come off the list'} end
    return {ok = true, stage = 'breach_unmark',
            note = 'the last tile into the cavern waits for the drawbridge, built and linked'}
end

-- How the plug's builders get to it: 'joined' (a fort level reaches the column
-- below the hatch: no gate opened), 'gate' (through the way's hatch, opened for
-- them), or nil and why not (the seal holds the hatch shut and no level joins)
function reach(d)
    local okj, joins = pcall(function() return CW().column_joins(read, d.plan) end)
    if okj and type(joins) == 'table' and #joins > 0 then
        if not cut_off(joins) then return 'joined' end
    end
    local oks, sealed = pcall(function() return next(reqscript('ai-threats').load_state().sealed or {}) ~= nil end)
    if oks and not sealed then return 'gate' end
    return nil, 'no fort level reaches the way\'s column and the seal holds its hatch shut: the plug\'s builders '
        .. 'cannot get to it'
end

-- (0.106 caverns) Why the gate opens for no job now, or nil. sealed: a test.
-- A plug only planned (or not placed) shuts nothing: with no working drawbridge
-- the way opens only to let someone back in. No job (a hunt above all) opens a
-- way the seal shut; the lure's builders work behind its locked door.
function no_job(st, why, sealed)
    local ok, on = pcall(function() return reqscript('ai-cavern-ways').switch('sealed') end)
    if ok and on == false then return nil end
    if why ~= 'lure' and sealed() then return 'the caverns are sealed against a great beast' end
    if why ~= 'stranded' and st.breached and not held(st)
            and not (type(st.plug) == 'table' and st.plug.built) then
        return 'the way has no working drawbridge and its plug is not built: it opens for no job'
    end
    return nil
end

-- The section's plug fields (out: ai-cavern-way's report)
function report(out, d, st, o)
    if type(out) ~= 'table' or type(st) ~= 'table' then return end
    out.breached = st.breached == true
    if not out.breached then out.guard = (st.bridge_linked and 'bridge') or 'rock' end
    local need = out.breached and not held(st)
    local p = look(d)
    if not p then
        -- (G1) loud: opened into the cavern, no drawbridge, and nowhere for the plug
        if need then out.plug = {state = 'none', needed = true, error = 'no free tunnel tile on the fort side of the door takes the plug'} end
        return
    end
    out.plug = {x = p.x, y = p.y, z = p.z, elevation = p.z + (tonumber(o) or off()),
                state = (p.removing and 'removing') or (p.built and 'built') or (p.planned and 'planned') or 'none',
                needed = need or nil, urgent = type(d.plug) == 'table' and d.plug.urgent or nil}
    if need and not p.built then out.plug.reach, out.plug.unreachable = reach(d) end
    if need and p.built then out.guard = 'plug' end
end
