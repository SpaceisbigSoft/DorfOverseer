-- ai-util-helpers: (r6 c1) the helpers each module had its own copy of
-- (report_citizens, report_units, now_tick, name_of, enum_name) and their
-- variants.
--
-- (r9) A part of ai-util, not a script of its own: ai-util.lua loads it into
-- its own environment, so every name here is reqscript('ai-util').name and
-- the helpers defined there and in the parts before it are in reach.

if not PARTS then qerror('ai-util-helpers is a part of ai-util; run ai-util') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-util-helpers'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

-- ===========================================================================
-- (r6 c1, code health) The five helpers each module had its own copy of:
-- report_citizens, report_units, now_tick, name_of, enum_name. The copies had
-- drifted into variants; each variant is kept here as an option or its own
-- name, and each module calls the one it had (same results, same errors).
-- ===========================================================================

-- (0.105.40 E3) inside a report, the report's one walk of the units
-- (REPORT_CTX: the same units, same order); outside one, afresh
function report_citizens(...)
    if REPORT_CTX and citizens then return citizens(...) end
    return dfhack.units.getCitizens(...)
end
function report_units()
    if REPORT_CTX and units_active then return units_active() end
    return df.global.world.units.active
end

-- The game's moment (abs_tick), protected: `fallback` (0 or nil, as the
-- caller had it) when it can't be read. number_only: a non-number is the
-- fallback too (ai-killzone); integer: math.tointeger of it (ai-traffic).
function now_tick(fallback, number_only, integer)
    local ok, t = pcall(abs_tick)
    if number_only then return ok and type(t) == 'number' and t or fallback end
    if integer then return ok and math.tointeger(t) or fallback end
    return ok and t or fallback
end

-- A unit's readable name, protected: conv (default tostring) on the name
-- inside the pcall; on failure `fallback` - a string, a function of the unit,
-- or (nil) 'unit <id>'.
function name_of(u, conv, fallback)
    local ok, n = pcall(function() return (conv or tostring)(dfhack.units.getReadableName(u)) end)
    if ok and n then return n end
    if fallback == nil then return 'unit ' .. tostring(u.id) end
    if type(fallback) == 'function' then return fallback(u) end
    return fallback
end
-- Not protected: an error goes to the caller (ai-hauling, ai-labor).
function name_of_raw(u, conv)
    return (conv or tostring)(dfhack.units.getReadableName(u))
end
-- The name protected ('unit <id>' on failure), then conv on it, not
-- protected, the name itself when conv gives nothing (ai-hunt, ai-near-gates).
function name_of_then(u, conv)
    local ok, n = pcall(function() return dfhack.units.getReadableName(u) end)
    n = ok and n or ('unit ' .. tostring(u.id))
    return conv and conv(n) or n
end
-- The name protected, conv on it (not protected) only when read; 'unit <id>'
-- when it can't be read or conv gives nothing (ai-insane, ai-killers, ai-thirst).
function name_of_conv(u, conv)
    local ok, n = pcall(function() return dfhack.units.getReadableName(u) end)
    return ok and conv(n) or ('unit ' .. tostring(u.id))
end

-- An enum's name for v, protected: the name when it is a string, else nil
-- (nil for v nil or no enum).
function enum_name(enum, v)
    if v == nil then return nil end
    local ok, n = pcall(function() return enum[v] end)
    if ok and type(n) == 'string' then return n end
    return nil
end
-- As enum_name, but a number with no name comes back as its text (also with
-- no enum: ai-diplomacy, ai-missions).
function enum_name_num(enum, v)
    if v == nil then return nil end
    local ok, n = pcall(function() return enum[v] end)
    if ok and type(n) == 'string' then return n end
    return tonumber(v) and tostring(v) or nil
end
-- enum[v] as it is, protected (nil on error or a false value: ai-homes).
function enum_value(enum, v)
    local ok, n = pcall(function() return enum[v] end)
    return ok and n or nil
end
-- enum[v] as text, else v as text (ai-killers).
function enum_text(enum, v)
    local ok, n = pcall(function() return enum[v] end)
    if ok and n ~= nil then return tostring(n) end
    return tostring(v)
end

-- (0.109) A unit's job taken off it: true when it was. dfhack.job.removeWorker works for a building's own job
-- alone (Job.cpp: no BUILDING_HOLDER, false): fishing, hunting, felling, gathering, digging and hauling went on.
-- Those are cancelled whole; a dig, tree or plant order's tile is marked again (as DFHack's channel-safely does).
local REMARK = {Dig = 'Default', FellTree = 'Default', GatherPlants = 'Default', CarveUpwardStaircase = 'UpStair',
                CarveDownwardStaircase = 'DownStair', CarveUpDownStaircase = 'UpDownStair', CarveRamp = 'Ramp', DigChannel = 'Channel'}
-- other orders on a tile, which would be lost: left to him
local ORDERS = {SmoothWall = true, SmoothFloor = true, DetailWall = true, DetailFloor = true, CarveFortification = true,
                CarveTrack = true, RemoveConstruction = true, RemoveStairs = true}
-- keep: these are only let go, never cancelled whole: his own needs, a strange mood, a patient's care. DF has
-- cancel reasons of its own for one out of reach (df.job.xml: PATHFAILED, CANNOTREACH, PATIENTINACCESSIBLE)
local KEEP = {'Rest', 'Sleep', 'Eat', 'Drink', 'Water', 'Food', 'Strange', 'Wound', 'Patient', 'Surgery', 'Suture',
              'SetBone', 'ImmobilizeBreak', 'Traction', 'Crutch', 'ApplyCast'}
-- (0.119 n5) drop_job leaves these to him: whoever asks first offers no drop that is refused each time
function left_to_him(kind) return ORDERS[kind] == true end
function never_cancelled(kind)            -- (0.119 n5) ai-held-thirst asks it too
    if type(kind) ~= 'string' then return true end      -- (not known: not cancelled)
    for _, k in ipairs(KEEP) do if kind:find(k, 1, true) then return true end end
    return false
end
function drop_job(u, keep)
    local j = u.job.current_job
    if not j then return false end
    if dfhack.job.removeWorker(j, 0) ~= false then return true end
    local kind = df.job_type[j.job_type]
    if ORDERS[kind] or keep and never_cancelled(kind) then return false end
    local mark, p = REMARK[kind], nil
    if mark then p = xyz2pos(j.pos.x, j.pos.y, j.pos.z) end        -- (read first: the job is freed)
    if dfhack.job.removeJob(j) == false then return false end
    if mark then
        pcall(function()
            local des = dfhack.maps.getTileFlags(p)
            if des.dig == df.tile_dig_designation.No then des.dig = df.tile_dig_designation[mark] end
            dfhack.maps.getTileBlock(p).flags.designated = true
        end)
    end
    return true
end

-- (0.115) What a report's walks did and what they were spared (calls to DF, tiles walked): perf.spared, {name = number}, added
-- up since the scripts were loaded (perf.jsonl has it: two rows' difference is what lies between them).
SPARED = SPARED or {}
function spared(name, n)
    if type(n) == 'number' and n ~= 0 then SPARED[name] = (SPARED[name] or 0) + n end
end

-- (0.109) On his way to a piece of his gear within FETCH_NEAR tiles? Neither the order to the gate or the shelter nor
-- the call at an arrival takes that from him: with no weapon he is no soldier. One going farther for it is called
-- like the others. What can't be read is left to him, as before drop_job cancelled jobs without a building.
FETCH_NEAR = 15
function fetching_gear(u)
    local j = u.job.current_job
    if not j or df.job_type[j.job_type] ~= 'PickupEquipment' then return false end
    local ok, far = pcall(function()
        local x, y, z = dfhack.items.getPosition(j.items[0].item)
        return math.max(math.abs(x - u.pos.x), math.abs(y - u.pos.y)) + 3 * math.abs(z - u.pos.z) > FETCH_NEAR
    end)
    return not (ok and far)
end
