--@ module = true
PART_VERSIONS = {['ai-trade-siege-lane'] = '0.110.0'}

local KEY = 'ai-overseer/trade-siege-lane'
local function U() return reqscript('ai-util') end

function on() return U().site_get(KEY, {}).on ~= false end
function switch(want) return U().site_put(KEY, {on = want}) end

function wagon_claim()
    local way = reqscript('ai-wagon-way')
    way.forget()
    return way.claimed
end

function trap_claim()
    if on() then return wagon_claim() end
end

local function target_ref_id(ref, lever_id, pending)
    local kinds = df.general_ref_type
    local kind = ref:getType()
    if kind == kinds.BUILDING_TRIGGERTARGET or not pending and kind == kinds.BUILDING_HOLDER then
        if ref.building_id ~= lever_id then return ref.building_id, true end
    end
end

local function targets(refs, lever_id, pending)
    local out = {}
    for _, ref in ipairs(refs) do
        local id, linked = target_ref_id(ref, lever_id, pending)
        if linked then
            assert(type(id) == 'number' and df.building.find(id), 'a link target is gone')
            out[id] = true
        end
    end
    assert(next(out), 'a link has no readable target')
    return out
end

local function live_targets(lever)
    local out = {}
    for _, mech in ipairs(lever.linked_mechanisms) do
        for id in pairs(targets(mech.general_refs, lever.id)) do out[id] = true end
    end
    return out
end

local function at_depot_gate(b)
    if b:getType() ~= df.building_type.Bridge then return false end
    local ok, d = pcall(function() return reqscript('ai-builder').deep_depot_data() end)
    local g = ok and d and d.gate
    return type(g) == 'table' and type(g.w) == 'number' and type(g.h) == 'number'
        and b.x1 == g.x and b.y1 == g.y and b.z == g.z and b.x2 - b.x1 + 1 == g.w and b.y2 - b.y1 + 1 == g.h
end

function travel_target(b, e)
    if not b then return false end
    e = e or reqscript('ai-gates').entrance_of_piece(b.id)
    if e and e.deep_road == true then return true end
    if at_depot_gate(b) then return true end
    local claimed = wagon_claim()
    for x = b.x1, b.x2 do
        for y = b.y1, b.y2 do if claimed(x, y, b.z) then return true end end
    end
    return false
end

local function has_travel(ids)
    for id in pairs(ids) do
        local b = assert(df.building.find(id), 'a link target is gone')
        if travel_target(b) then return true end
    end
    return false
end

function check(lever_id, target_id, mode, e, force)
    if not on() then return true end
    local ok, allowed = pcall(function()
        local target = df.building.find(target_id)
        if not target then return false end
        local travel = force or travel_target(target, e)
        if not travel and mode == 'pull' then return true end
        if travel and target:getBuildStage() < target:getMaxBuildStage() then return false end
        local lever = df.building.find(lever_id)
        if not lever or lever:getType() ~= df.building_type.Trap or lever.trap_type ~= df.trap_type.Lever then return false end
        local live = live_targets(lever)
        if not travel and has_travel(live) then return false end
        local pending = 0
        for _, job in ipairs(lever.jobs) do
            if job.job_type == df.job_type.LinkBuildingToTrigger then
                pending = pending + 1
                local got = targets(job.general_refs, lever_id, true)
                if travel then
                    if not got[target_id] then return false end
                    for id in pairs(got) do if id ~= target_id then return false end end
                elseif has_travel(got) then return false end
            end
        end
        if not travel then return true end
        if mode == 'pull' then
            if pending ~= 0 or not live[target_id] then return false end
            if next(live, next(live)) == nil then return true end
            -- One lever that raised several bridges of one entrance lets them all down again.
            local gates = reqscript('ai-gates')
            local owner = e or gates.entrance_of_piece(target_id)
            if not owner then return false end
            for id in pairs(live) do
                local b, other = df.building.find(id), gates.entrance_of_piece(id)
                if not other or other.id ~= owner.id or not b or b:getType() ~= df.building_type.Bridge
                    or b:getBuildStage() < b:getMaxBuildStage() or #b.jobs ~= 0 then return false end
                local f = b.gate_flags
                if not f.raised or f.raising or f.lowering or f.collapsing
                    or gates.bridge_occupied(b) or gates.bridge_hold(b, false) then return false end
            end
            return true
        end
        return next(live) == nil and (mode == 'resume' and pending == 1 or mode == 'link' and pending == 0)
    end)
    return ok and allowed == true
end

-- Include travel bridges whose mechanism points to them through TRIGGERTARGET.
-- The ordinary span guard then treats them the same as HOLDER-linked bridges.
function add_span_targets(lever_id, list)
    if not on() then return end
    local lever = df.building.find(lever_id)
    if not lever then return end
    local known = {}
    for _, b in ipairs(list) do known[b.id] = true end
    -- A bad ref must not hide another bridge from the span guard.
    for _, mech in ipairs(lever.linked_mechanisms) do
        pcall(function()
            for _, ref in ipairs(mech.general_refs) do
                pcall(function()
                    local id = target_ref_id(ref, lever_id)
                    local b = id and not known[id] and df.building.find(id)
                    if b and b:getType() == df.building_type.Bridge and travel_target(b) then
                        known[id], list[#list + 1] = true, b
                    end
                end)
            end
        end)
    end
end
