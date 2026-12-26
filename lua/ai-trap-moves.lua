--@module = true
-- ai-trap-moves (0.114): a trap that struck in a siege some of the enemy got away from stands elsewhere before the next.
--
-- DF 53: whoever got away remembers the traps he saw spring; one taken down and built anew is new to them (the wiki's Siege
-- page). Only the AI's own traps behind its gates, as it places them from now on (KEY: {["x,y,z"] = {id, e, kind, to (where its new one stands)}}): those of a
-- kill zone, a lane or a second line have their one place, and the player's are his.
--
--   placed(id, pos, kind)     ai-gates' place_traps: one of ours, behind entrance `id`
--   note()                    from the `defence` report while invaders are about: which of ours are sprung now
--   move(n, dry)              between sieges: n of those at another free tile behind the same gate; the new one ordered first,
--                             the old one taken down at a later asking, when the new one is built and armed. One that holds somebody, or waits for a mechanic, stays for now
--   report()                  {ours, sprung, held (traps with somebody in the cage), moved}

local U = reqscript('ai-util')

KEY = 'ai-overseer/gate-traps'
MAX = 60
STEP = 3
FAR = 24                       -- candidate tiles looked at behind a gate

local KINDS = {CageTrap = 'cage', StoneFallTrap = 'stonefall', WeaponTrap = 'weapon'}
local function G() return reqscript('ai-gates') end
local function kk(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end

GAME = GAME or {}
function GAME.load()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    d.traps = type(d.traps) == 'table' and d.traps or {}
    return d
end
function GAME.save(d) U.site_put(KEY, d) end
-- the trap on this tile: {id, kind, built, out (it strikes nobody now), holds (somebody is in it)} or nil
function GAME.at(p)
    local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
    if not b or df.building_type[b:getType()] ~= 'Trap' then return nil end
    local r = {id = b.id, b = b, kind = KINDS[df.trap_type[b.trap_type]], built = b:getBuildStage() >= b:getMaxBuildStage()}
    if not r.kind then return nil end
    local cage = false
    for _, ci in ipairs(b.contained_items) do
        local ty = df.item_type[ci.item:getType()]
        if ty == 'CAGE' then
            cage = true
            if dfhack.items.getGeneralRef(ci.item, df.general_ref_type.CONTAINS_UNIT) then r.holds = true end
        elseif ty == 'CORPSE' or ty == 'CORPSEPIECE' then r.out = true end
    end
    if r.kind == 'cage' then r.out = not cage elseif b.state ~= 0 then r.out = true end
    r.busy = #b.jobs > 0
    return r
end
function GAME.take_down(r) return dfhack.buildings.deconstruct(r.b) ~= nil end
function GAME.place(kind, p)
    local ok, why = G().place_piece(G().TRAP_KEYS[kind], p)
    if ok and kind == 'weapon' then pcall(function() reqscript('ai-killzone').trap_blades_only(p) end) end
    return ok == true, why
end
-- free floor behind the gate this trap was placed for, as ai-gates chooses it; {{x, y, z}}
function GAME.free(row)
    local g, e = G(), nil
    if not g.GATES.scanned then return nil end
    for _, v in ipairs(g.GATES.entrances or {}) do
        if v.z == row.ez and math.max(math.abs(v.x - row.ex), math.abs(v.y - row.ey)) <= 3 then e = v end
    end
    if not e or #(e.equipment or {}) == 0 then return nil end
    g.cache, g.edge_cache = {}, {}
    local out = {}
    for _, k in ipairs(g.trap_tiles(e, FAR, g.fort_starts(g.citizen_starts()))) do
        local x, y, z = g.unkey(k)
        table.insert(out, {x = x, y = y, z = z})
    end
    return out
end

function placed(e, pos, kind)
    local r = GAME.at(pos)
    if not r then return end
    local d, n = GAME.load(), 0
    for k, v in pairs(d.traps) do                               -- (taken down since: forgotten)
        local x, y, z = k:match('^(%-?%d+),(%-?%d+),(%-?%d+)$')
        local now = GAME.at({x = tonumber(x), y = tonumber(y), z = tonumber(z)})
        if not now or now.id ~= v.id then d.traps[k] = nil else n = n + 1 end
    end
    if n >= MAX then return end
    d.traps[kk(pos)] = {id = r.id, kind = kind, ex = e.x, ey = e.y, ez = e.z}
    GAME.save(d)
end

local function each(d, f)
    local ks = {}
    for k in pairs(d.traps) do table.insert(ks, k) end
    table.sort(ks)
    for _, k in ipairs(ks) do
        local x, y, z = k:match('^(%-?%d+),(%-?%d+),(%-?%d+)$')
        local p = {x = tonumber(x), y = tonumber(y), z = tonumber(z)}
        local r = GAME.at(p)
        if r and r.id == d.traps[k].id then f(k, d.traps[k], p, r) end
    end
end

function note()
    local d, new = GAME.load(), false
    each(d, function(_, row, _, r)
        if r.built and (r.out or r.holds) and not row.sprung then row.sprung, new = true, true end
    end)
    if new then GAME.save(d) end
end

-- The new one stands, armed, with nothing to be done at it, and the old one holds nobody: the old one is taken down now.
-- Until then it stays (0.114 review: a new one that waits for a mechanism is no trap). Answers how many still wait
local function swap(d, dry, done)
    local wait, old = 0, {}
    each(d, function(k, row, p, r)
        if not row.to then return end
        local new, to = d.traps[row.to], nil
        if new then
            local x, y, z = row.to:match('^(%-?%d+),(%-?%d+),(%-?%d+)$')
            to = {x = tonumber(x), y = tonumber(y), z = tonumber(z)}
        end
        local now = to and GAME.at(to)
        if not now or now.id ~= new.id then               -- (the new one is gone: another place)
            if not dry then row.to, d.dirty = nil, true end
            return
        end
        if not now.built or now.out or now.busy or now.holds or r.holds or r.out or r.busy then wait = wait + 1 return end
        if not dry then
            if not GAME.take_down(r) then wait = wait + 1 return end
            d.traps[k] = nil
            old[k], d.moved, d.dirty = true, (d.moved or 0) + 1, true
        end
        table.insert(done, {from = p, to = to, kind = row.kind})
    end)
    if next(old) then d.old = old end                     -- (not back to where the last ones stood)
    return wait
end

function move(n, dry)
    local d, done, why, was = GAME.load(), {}, nil, {}
    local wait, ordered = swap(d, dry, done), 0
    for k, row in pairs(d.traps) do if row.sprung then was[k] = true end end
    for k in pairs(d.old or {}) do was[k] = true end
    local at = nil
    each(d, function(k, row, p, r)
        if not row.sprung or row.to or wait + ordered >= math.min(STEP, n or STEP) then return end
        if r.holds then why = why or 'somebody is still in it' return end
        if r.out or r.busy or not r.built then why = why or 'it waits for a mechanic' return end
        local best, bd
        for _, c in ipairs(GAME.free(row) or {}) do
            local far = math.max(math.abs(c.x - p.x), math.abs(c.y - p.y)) + 3 * math.abs(c.z - p.z)
            if not was[kk(c)] and far >= 1 and (not bd or far < bd) then best, bd = c, far end
        end
        if not best then why = why or 'no other free floor behind its gate' return end
        if not dry then
            local ok, no = GAME.place(row.kind, best)
            if not ok then why = why or tostring(no):sub(1, 80) return end
            local new = GAME.at(best)
            if not new then why = why or 'the new one was not found' return end
            d.traps[kk(best)] = {id = new.id, kind = row.kind, ex = row.ex, ey = row.ey, ez = row.ez}
            row.to, d.dirty = kk(best), true
        end
        was[k], was[kk(best)] = true, true
        ordered = ordered + 1
        at = at or {to = best, from = p}
    end)
    if d.dirty then d.dirty = nil; GAME.save(d) end
    if #done == 0 and ordered == 0 then
        return {ok = false, rejected = true, error = wait > 0 and 'the new one is not ready yet: the old one stays till then'
                or why or 'none of the traps behind the gates was sprung'}
    end
    at = at or done[1]
    return {ok = true, dry_run = dry or nil, moved = #done, ordered = ordered, at = at.to, from = at.from, why = why}
end

function report()
    local d, out = GAME.load(), {ours = 0, sprung = 0, held = 0}
    each(d, function(_, row, _, r)
        out.ours = out.ours + 1
        if row.sprung then out.sprung = out.sprung + 1 end
        if r.holds then out.held = out.held + 1 end
    end)
    out.moved = d.moved or 0
    return out
end

function forget()              -- everybody dead or caught: nobody remembers them
    local d = GAME.load()
    for _, row in pairs(d.traps) do row.sprung = nil end
    GAME.save(d)
    return {ok = true, forgotten = true}
end
