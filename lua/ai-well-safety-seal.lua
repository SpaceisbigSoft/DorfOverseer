-- ai-well-safety-seal: what the cavern seal may lock of a well: its door or hatch at the fort's end, or not, and why.
--
-- (0.119) A part of ai-well-safety, not a script of its own: ai-well-safety.lua loads it into its own environment, so
-- every name here is reqscript('ai-well-safety').name and the names defined there are in reach.

if not WELL_SAFETY_LOCALS then qerror('ai-well-safety-seal is a part of ai-well-safety; run ai-well-safety') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-well-safety-seal'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local log, rescue_top = WELL_SAFETY_LOCALS.log, WELL_SAFETY_LOCALS.rescue_top   -- the hub's locals

-- (0.119) A well still being dug whose last level, and the stair step beside it, are held undug and stand as rock: no
-- way into the cavern leads through its stairs yet. A tile that can't be read: not said.
local function shaft_closed(p)
    if p.phase ~= 'dig' or type(p.held) ~= 'table' then return false end
    local g = geom(p)
    local function rock(x, y, z)
        local t = builder().tile_info(x, y, z)
        return t ~= nil and t.shape == 'WALL'
    end
    if not rock(g.x, g.y, g.hz) then return false end
    for _, s in ipairs(g.stairs) do if s.z <= g.hz and not rock(s.x, s.y, s.z) then return false end end
    return true
end

local function well_of_door(o, data)
    for _, p in ipairs((data or builder().load_projects()).list or {}) do
        local d = is_cavern_well(p) and type(p.fort_door) == 'table' and p.fort_door or nil
        if d and d.x == o.x and d.y == o.y and d.z == o.z then return p end
    end
end

-- (0.119) Is a danger near this well's shaft, by the shaft watch's own ranges (as for a shut gate)? Unread: yes.
-- shut false: the ranges of an open gate, nearer by its margin (a door that stands open is not shut and opened in turns)
function door_danger(o, data, shut)
    local p = well_of_door(o, data)
    if not p then return true end
    local g = geom(p)
    local ok, t = pcall(function() return builder().shaft_threats({{x = g.x, y = g.y, z = g.top, hz = g.hz, id = p.id, shut = shut ~= false}}) end)
    return not ok or type(t) ~= 'table' or next(t) ~= nil
end

-- (0.119 wellstall, B's save, 28 Dec) Dwarves still have to go down this well's stair: its last level was let go to dig
-- (`released`) and it is not dug yet, or the hatch at its bottom not linked. The seal locked the way down 26 to 80 seconds
-- before or after that word: no miner took the job on the stair for 28 days and more in four games (8 of 17 tiles, 3 of 17).
local GATE_WORK = {no_hatch = true, building = true, unlinked = true, linking = true, no_lever = true}
local function work_below(p)
    if p.released ~= true or type(p.held) == 'table' then return false end
    if p.phase == 'dig' then return true end
    if p.phase ~= 'furnish' then return false end
    local ok, g = pcall(builder().shaft_gate_state, p)
    return ok and type(g) == 'table' and GATE_WORK[g.state] == true
end

-- (0.119) A danger has come near a well whose door stands open for the work below it: the seal looks at once (ai-feat-seal beat)
function work_in_danger(data)
    for _, p in ipairs(data.list or {}) do
        local d = is_cavern_well(p) and type(p.fort_door) == 'table' and p.fort_door or nil
        if d and work_below(p) then
            local b = building_on(d.x, d.y, d.z)
            if b and b.built and not b.locked and door_danger(d, data, false) then return p.id end
        end
    end
end

-- (0.119, the Garden fort 28 Dec) Why the seal lets go of a well's door it holds locked, or nil. who: one of ours in the
-- ground beyond it. 28 Slate 253 the hatch over a new well's stair was locked with Logem under it: 48 days, thirst 66,546,
-- and the shaft's bottom was rock all the while
function door_let_go(o, who, data)
    local p = well_of_door(o, data)
    if not p then return nil end
    local why
    local skip = door_seal_skip(o, data)
    if skip and shaft_closed(p) then why = 'its shaft is not open to the cavern yet'
    elseif skip and work_below(p) then why = 'its miners and mechanics go down by it, and no danger is near its shaft'
    elseif who and not door_danger(o, data) then why = tostring(who) .. ' is shut in beyond it and no danger is near its shaft' end
    if why then
        log('let_out', ('cavern well %d: the seal lets go of its %s (x%d y%d z%d): %s'):format(p.id, tostring(p.fort_door.kind), o.x, o.y, o.z, why),
            {project_id = p.id})
    end
    return why
end

-- (K48-K4) A cavern well's gallery door the seal leaves open: the well stands
-- beyond it, so a locked door cuts the fort off from its water, while the
-- well's own shaft gate (linked, watched every 100 ticks) already keeps the
-- cavern out. The reason (a string) or nil (the seal locks it as before: a
-- hall's stair hatch, a given-up well, a gate not linked yet).
function door_seal_skip(o, data)
    data = data or builder().load_projects()     -- (0.105.98) the caller's, if read
    for _, p in ipairs(data.list or {}) do
        local d = is_cavern_well(p) and type(p.fort_door) == 'table' and p.fort_door or nil
        if d and d.x == o.x and d.y == o.y and d.z == o.z then
            if p.phase == 'cancelled' then return nil end
            -- (0.118) a rescue stair with no locked hatch (or one that can't be read) is a way round the shaft's gate: the door is shut
            local top = rescue_top(p)
            local lid = top and building_on(top.x, top.y, top.z)
            local tt = top and builder().tile_info(top.x, top.y, top.z)
            if top and (not tt or tt.shape == 'STAIR_DOWN' or tt.shape == 'STAIR_UPDOWN')
                and not (lid and lid.type == 'Hatch' and lid.built and lid.locked) then return nil end
            if shaft_closed(p) then return ('cavern well %d: its shaft is not open to the cavern yet, nothing to shut out'):format(p.id) end      -- (0.119)
            if work_below(p) then                                        -- (0.119) locked only while a danger is near its shaft
                local b = building_on(d.x, d.y, d.z)
                if not door_danger(o, data, b ~= nil and b.locked == true) then
                    return ('cavern well %d: still dug from its stair, no danger near its shaft'):format(p.id)
                end
            end
            if d.kind ~= 'door' then return nil end
            local okg, g = pcall(builder().shaft_gate_state, p)
            local st = okg and type(g) == 'table' and g.state or nil
            if st == 'open' or st == 'closed' or st == 'pulling' then
                return ('cavern well %d: its shaft gate keeps the cavern out (%s); the door would cut the well off')
                    :format(p.id, st)
            end
            return nil
        end
    end
    return nil
end
