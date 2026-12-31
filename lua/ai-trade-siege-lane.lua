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

local function targets(refs, lever_id, pending)
    local out = {}
    local kinds = df.general_ref_type
    for _, ref in ipairs(refs) do
        local kind = ref:getType()
        if kind == kinds.BUILDING_TRIGGERTARGET or not pending and kind == kinds.BUILDING_HOLDER then
            local id = ref.building_id
            if id ~= lever_id then
                assert(type(id) == 'number' and df.building.find(id), 'a link target is gone')
                out[id] = true
            end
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

function travel_target(b, e)
    if not b then return false end
    e = e or reqscript('ai-gates').entrance_of_piece(b.id)
    if e and e.deep_road == true then return true end
    local claimed = wagon_claim()
    for x = b.x1, b.x2 do
        for y = b.y1, b.y2 do if claimed(x, y, b.z) then return true end end
    end
    return false
end

function check(lever_id, target_id, mode, e, force)
    if not on() then return true end
    local ok, allowed = pcall(function()
        local target = df.building.find(target_id)
        if not target then return false end
        if not force and not travel_target(target, e) then return true end
        if target:getBuildStage() < target:getMaxBuildStage() then return false end
        local lever = df.building.find(lever_id)
        if not lever or lever:getType() ~= df.building_type.Trap or lever.trap_type ~= df.trap_type.Lever then return false end
        local live = live_targets(lever)
        local pending = 0
        for _, job in ipairs(lever.jobs) do
            if job.job_type == df.job_type.LinkBuildingToTrigger then
                pending = pending + 1
                local got = targets(job.general_refs, lever_id, true)
                if not got[target_id] then return false end
                for id in pairs(got) do if id ~= target_id then return false end end
            end
        end
        if mode == 'pull' then return pending == 0 and next(live) == target_id and next(live, target_id) == nil end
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
    for id in pairs(live_targets(lever)) do
        local b = df.building.find(id)
        if not known[id] and b:getType() == df.building_type.Bridge and travel_target(b) then
            list[#list + 1] = b
        end
    end
end
