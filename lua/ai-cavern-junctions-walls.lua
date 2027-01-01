-- ai-cavern-junctions-walls: our own cavern-side walls: held while a dwarf is beyond them, taken down for one walled out.
--
-- (0.113) A part of ai-cavern-junctions, not a script of its own: ai-cavern-junctions.lua loads it into its own environment, so
-- every name here is reqscript('ai-cavern-junctions').name and the names defined there are in reach. Split off ai-cavern-junctions.

if not JUNCTION_PART_LOCALS then qerror('ai-cavern-junctions-walls is a part of ai-cavern-junctions; run ai-cavern-junctions') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-cavern-junctions-walls'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local removed_at, removed_load, removed_save, okey = JUNCTION_PART_LOCALS.removed_at, JUNCTION_PART_LOCALS.removed_load, JUNCTION_PART_LOCALS.removed_save, JUNCTION_PART_LOCALS.okey   -- the locals of ai-cavern-junctions

-- (0.118z) The cavern way's plug alone keeps him out: the brain has it taken down for him, gate and drawbridge behind it.
-- That is waited for, PLUG_DAYS; only then is a wall of ours opened too (it stays open 28 days).
PLUG_DAYS = 3
REMOVAL_DAYS = 3        -- (0.118z) a wall marked for removal is waited for so long, not the 28 days it is not built again
function plug_first(t)
    local w = PLUG_WAIT
    if not w or t < w.last or t - w.last > 2400 then w = {since = t}; PLUG_WAIT = w end      -- (not asked for two days: another time)
    w.last = t
    return t - w.since < PLUG_DAYS * 1200
end

-- the cavern way is his way back, or will be once its plug is down
function way_back_of(g)
    local ok, yes = pcall(function()
        local W = reqscript('ai-cavern-way')
        return W.reaches_group(g) == true or W.plugged_for(g) and plug_first(df.global.cur_year * 403200 + df.global.cur_year_tick)
    end)
    return ok and yes == true
end

-- (fixway) Our cavern-side walls on through stairs (walls only since the fb
-- round: a forgotten beast breaks doors and hatches) never shut a dwarf out:
-- * a planned, unbuilt wall's construction job is suspended while a citizen
--   is on the cavern floor (the brain places none then; this holds one placed
--   before he went down) and resumed once nobody is: `held`;
-- * a level's last open wall is held back while its builder works it from
--   the cavern side (he would stand behind it), BUILDER_HOLDS_MAX times;
-- * a citizen walled out after all (his walk group cut off from the fort's,
--   one of our finished walls beside it, the cavern way no way back for
--   him, no loose great beast): that wall marked for removal and booked
--   refused a day (`walled_out`, said in the report), rebuilt once he is up.
-- env (tests): citizens() -> {{id, name, x, y, z}}, job(x, y, z) ->
-- {suspended, worker = {x, y, z} | nil, set = fn(bool)} | nil, group(x, y, z),
-- remove(x, y, z) -> bool, loose_beast() -> bool, way_back(group) -> bool.
local function default_env(read)
    local env = {}
    function env.citizens()
        local out = {}
        pcall(function()
            for _, u in ipairs(dfhack.units.getCitizens(false)) do
                local okn, name = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
                out[#out + 1] = {id = u.id, name = okn and name or ('unit ' .. tostring(u.id)),
                                 x = u.pos.x, y = u.pos.y, z = u.pos.z}
            end
        end)
        return out
    end
    function env.job(x, y, z)
        local out
        pcall(function()
            local b = dfhack.buildings.findAtTile({x = x, y = y, z = z})
            if not b or b:getType() ~= df.building_type.Construction or #b.jobs == 0 then return end
            local j = b.jobs[0]
            local w = dfhack.job.getWorker(j)
            out = {suspended = j.flags.suspend and true or false,
                   worker = w and {x = w.pos.x, y = w.pos.y, z = w.pos.z} or nil,
                   set = function(v) j.flags.suspend = v and true or false end}
        end)
        return out
    end
    function env.group(x, y, z)
        local ok, g = pcall(dfhack.maps.getWalkableGroup, {x = x, y = y, z = z})
        return ok and tonumber(g) or 0
    end
    function env.remove(x, y, z)
        local ok, done = pcall(function() return dfhack.constructions.designateRemove(x, y, z) end)
        return ok and done and true or false
    end
    function env.loose_beast()
        local ok, l = pcall(function() return reqscript('ai-lure').great_beasts() end)
        if not ok or type(l) ~= 'table' then return true end       -- unknown: as if one were about
        for _, b in ipairs(l) do if not b.caged then return true end end
        return false
    end
    function env.hostile_near(x, y, z)
        local ok, near = pcall(function()
            local U = reqscript('ai-util')
            return U.near_danger(U.danger_spots(), x, y, z, REMOVE_HOSTILE_TILES)
        end)
        return not ok or near == true       -- unknown: as if one were near
    end
    function env.acting()                   -- (fix2way) the AI not halted, the brain here
        local ok, yes = pcall(function()
            return not reqscript('ai-status').is_halted() and not reqscript('ai-gates').brain_away()
        end)
        return ok and yes == true
    end
    env.way_back = way_back_of
    function env.main()
        local ok, g = pcall(function() return reqscript('ai-cavern-way').main_group() end)
        return ok and tonumber(g) or 0
    end
    return env
end

-- (0.118w) The walls of ours that stand, kept beside the search: a new pass no longer lists a stair walled all round
-- (nothing walks from it into the cavern), and whoever was walled out then was never looked for again.
-- (0.118y) Kept in the save too: after a reload no search finds such a stair again. {layer = {{x, y, z, the stair's x, y, z}}}
WALLS_KEY = 'ai-overseer/junction-walls-kept'
local function kept(x, y, z, jx, jy, jz)
    return {through = true, x = jx, y = jy, z = jz, gates = {{x = x, y = y, z = z, build = 'wall', done = true}}}
end

function walls_load(st, name)
    st.walls = st.walls or {}
    pcall(function()
        for _, w in ipairs(dfhack.persistent.getSiteData(WALLS_KEY, {})[name] or {}) do
            st.walls[okey(w[1], w[2], w[3])] = kept(w[1], w[2], w[3], w[4], w[5], w[6])
        end
    end)
end

local function walls_save(st, name)
    pcall(function()
        local all, list = dfhack.persistent.getSiteData(WALLS_KEY, {}), {}
        for _, j in pairs(st.walls) do
            local g = j.gates[1]
            list[#list + 1] = {g.x, g.y, g.z, j.x, j.y, j.z}
        end
        all[name] = list
        dfhack.persistent.saveSiteData(WALLS_KEY, all)
    end)
end

-- the tile itself is asked: the last wall of a level was built since the last look (g.done), its builder behind it
function keep_walls(st, read, name)
    st.walls = st.walls or {}
    local new = false
    for k, j in pairs(st.walls) do             -- (one taken down since: forgotten)
        local g = j.gates[1]
        local t = read(g.x, g.y, g.z)
        if t and shape_of(t.tt) ~= 'WALL' then st.walls[k], new = nil, true end
    end
    for _, j in ipairs(st.found or {}) do
        for _, g in ipairs(j.through and j.gates or {}) do
            local k = okey(g.x, g.y, g.z)
            local t = g.build == 'wall' and not st.walls[k] and read(g.x, g.y, g.z)
            if t and shape_of(t.tt) == 'WALL' then st.walls[k], new = kept(g.x, g.y, g.z, j.x, j.y, j.z), true end
        end
    end
    if new then walls_save(st, name) end
end

-- the junctions of now, then the walls kept from before that still stand
local function walled(st, read)
    local out = {}
    for _, j in ipairs(st.found or {}) do out[#out + 1] = j end
    for k, j in pairs(st.walls or {}) do
        local g = j.gates[1]
        local t = read(g.x, g.y, g.z)
        if t and shape_of(t.tt) == 'WALL' then out[#out + 1] = j elseif t then st.walls[k] = nil end
    end
    return out
end

function hold_walls(st, now, read, env)
    env = env or default_env(read)
    removed_load()
    -- (fix2way, re-verify #4) jobs held or let go and walls removed only for the
    -- brain's cycle with the AI not halted: other reports only say what is held
    local act = not env.acting or env.acting()
    st.held = st.held or {}
    st.builder_holds = st.builder_holds or {}
    local below = {}
    for _, c in ipairs(env.citizens() or {}) do
        local t = read(c.x, c.y, c.z)
        if t and t.cave then below[#below + 1] = c end
    end
    local out = {held = 0, resumed = 0, walled_out = nil}
    for _, j in ipairs(st.found or {}) do
        if j.through and j.gates then
            local undone = {}
            for _, g in ipairs(j.gates) do
                if g.build == 'wall' and not g.done then
                    undone[g.z] = (undone[g.z] or 0) + 1
                end
            end
            for _, g in ipairs(j.gates) do
                local k = okey(g.x, g.y, g.z)
                if g.build == 'wall' and g.planned and not g.done then
                    local jb = env.job(g.x, g.y, g.z)
                    if jb then
                        local why
                        -- someone below who is not this wall's own builder
                        for _, c in ipairs(below) do
                            local w = jb.worker
                            if not (w and w.x == c.x and w.y == c.y and w.z == c.z) then
                                why = (c.name or 'a citizen') .. ' is on the cavern floor'
                                break
                            end
                        end
                        if not why and jb.worker and undone[g.z] == 1 then
                            local wt = read(jb.worker.x, jb.worker.y, jb.worker.z)
                            if wt and wt.cave and (st.builder_holds[k] or 0) < BUILDER_HOLDS_MAX then
                                why = 'its builder works it from the cavern side (the last open tile of its level)'
                                if not jb.suspended then st.builder_holds[k] = (st.builder_holds[k] or 0) + 1 end
                            end
                        end
                        if why then
                            if not jb.suspended and act then jb.set(true); out.held = out.held + 1 end
                            st.held[k] = why
                        elseif (st.held[k] or jb.suspended) and act then
                            -- (verifier 141, third pass) also a job of ours left suspended by a
                            -- hold from before a reload (st.held is in memory only): nothing holds it now
                            if jb.suspended then jb.set(false); out.resumed = out.resumed + 1 end
                            st.held[k] = nil
                        end
                    else
                        st.held[k] = nil
                    end
                elseif st.held[k] and g.done then
                    st.held[k] = nil
                end
            end
        end
    end
    -- walled out after all
    if act and #below > 0 and now - (tonumber(st.removed_tick) or -1e9) >= REMOVE_WAIT_TICKS then
        local js = walled(st, read)
        local great                    -- (asked once, and only for somebody walled out)
        -- (0.118z) the fort's own walk, somebody in it off the cavern's floor: whoever stands in it is walled out by nothing
        -- (most of a small fort walled out below is no such thing)
        local home, main = 0, env.main and env.main() or 0
        for _, c in ipairs(main ~= 0 and env.citizens() or {}) do
            local t = home == 0 and env.group(c.x, c.y, c.z) == main and read(c.x, c.y, c.z)
            if t and not t.cave then home = main end
        end
        for _, c in ipairs(below) do
            local cg = env.group(c.x, c.y, c.z)
            local hits, seen = {}, {}
            for _, j in ipairs(js) do
                if j.through and j.gates and cg ~= 0 and cg ~= home then
                    local fg = env.group(j.x, j.y, j.z)
                    if fg ~= 0 and fg ~= cg then
                        for _, g in ipairs(j.gates) do
                            if g.build == 'wall' and g.done and not seen[okey(g.x, g.y, g.z)] then
                                for dy = -1, 1 do
                                    for dx = -1, 1 do
                                        local nx, ny = g.x + dx, g.y + dy
                                        if not seen[okey(g.x, g.y, g.z)] and (dx ~= 0 or dy ~= 0)
                                                and not (nx == j.x and ny == j.y) and env.group(nx, ny, g.z) == cg then
                                            seen[okey(g.x, g.y, g.z)] = true
                                            hits[#hits + 1] = g
                                        end
                                    end
                                end
                            end
                        end
                    end
                end
            end
            if #hits > 0 and not env.way_back(cg) then      -- (else the cavern way is his way back: the seal's shut_out lets him in)
                local why, done
                if great == nil then great = env.loose_beast() and true or false end
                if great then why, done = 'a great beast is about: the wall stays', true end
                for _, g in ipairs(hits) do                 -- (one of them marked already: he waits for that one)
                    local at = tonumber(REMOVED[okey(g.x, g.y, g.z)])
                    if not why and at and now - at < REMOVAL_DAYS * 1200 then
                        why = 'its wall was removed lately and is not built again yet'   -- (fix2way, #5)
                    end
                end
                -- (0.118z) marked days ago and it stands: the mark was lost, or nobody gets to it. Another wall first, then it once more
                table.sort(hits, function(a, b)
                    local ka, kb = okey(a.x, a.y, a.z), okey(b.x, b.y, b.z)
                    local ra, rb = tonumber(REMOVED[ka]) or -1, tonumber(REMOVED[kb]) or -1
                    return ra < rb or ra == rb and ka < kb
                end)
                -- (0.118y) a wall that can't come down now hides neither his other walls nor the next dwarf's
                for _, g in ipairs(why and {} or hits) do
                    if env.hostile_near and env.hostile_near(g.x, g.y, g.z) then
                        why = why or 'a hostile is near the wall: it stays for now'        -- (fix2way, #5)
                    elseif env.remove(g.x, g.y, g.z) then
                        st.refused = st.refused or {}
                        st.refused[okey(g.x, g.y, g.z)] = now
                        REMOVED[okey(g.x, g.y, g.z)] = now           -- (fix2way, #5) for good
                        removed_save()
                        st.removed_tick = now
                        why, done = 'its wall at x' .. g.x .. ' y' .. g.y .. ' z' .. g.z
                            .. ' marked for removal (not built again for 28 days)', true
                        break
                    else
                        why = why or 'the game would not remove its wall'
                    end
                end
                if done or not out.walled_out then
                    out.walled_out = {name = c.name, id = c.id, x = c.x, y = c.y, z = c.z, why = why}
                end
                if done then break end
            end
        end
    end
    st.walled_out = out.walled_out
    return out
end
