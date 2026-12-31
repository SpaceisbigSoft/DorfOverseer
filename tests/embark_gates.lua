-- Mechanisms and instant bridge pulls in the Embark fixture.
local W, own, false_all = ...
local G = {}
local parts

function G.install_inventory()
    local items = df.global.world.items
    parts = items.other.TRAPPARTS
    items.other[df.items_other_id.TRAPPARTS] = parts
end

function W.add_mechanisms(n)
    local p = W.units[1].pos
    for _ = 1, n do
        W.ids = W.ids + 1
        local item = {id = W.ids, pos = {x = p.x, y = p.y, z = p.z}, flags = false_all{on_ground = true},
                      general_refs = W.vec{}, getType = function() return df.item_type.TRAPPARTS end,
                      getStackSize = function() return 1 end}
        W.items[#W.items + 1] = item
        df.global.world.items.all:insert('#', item)
        parts:insert('#', item)
    end
end

function W.spend_mechanisms(n)
    if n <= 0 then return end
    for _, item in ipairs(reqscript('ai-gates').free_mechanisms(n)) do
        item.flags.removed, item.flags.on_ground = true, false
    end
end

local function building_ref(kind, id)
    return {building_id = id, getType = function() return kind end, getBuilding = function() return df.building.find(id) end}
end

function G.get_general_ref(item, kind)
    for _, ref in ipairs(item.general_refs or {}) do
        if ref:getType() == kind then return ref end
    end
end

function G.link_holder(j)
    return j.link_holder_ and df.building.find(j.link_holder_)
end

function G.remove_job(j)
    if j.job_type == df.job_type.LinkBuildingToTrigger then
        for _, ref in ipairs(j.items or {}) do ref.item.flags.in_job = false end
        local lever = G.link_holder(j)
        if lever then
            for i, job in ipairs(lever.jobs) do
                if j == job then
                    lever.jobs:erase(i)
                    break
                end
            end
        end
    end
    return true
end

function G.attach_link_part(j, item, role)
    if j.job_type ~= df.job_type.LinkBuildingToTrigger then return end
    if item.flags.in_job or item.flags.in_building or item.flags.removed then return false end
    j.items = j.items or W.vec{}
    j.items:insert('#', {item = item, role = role})
    item.flags.in_job = true
    return true
end

function G.add_link_ref(j, kind, id)
    if j.job_type ~= df.job_type.LinkBuildingToTrigger then return end
    j.general_refs = j.general_refs or W.vec{}
    j.general_refs:insert('#', building_ref(kind, id))
    if kind == df.general_ref_type.BUILDING_HOLDER then j.link_holder_ = id end
    if kind == df.general_ref_type.BUILDING_TRIGGERTARGET then j.link_target_ = id end
end

function G.start_link_job(j)
    if j.job_type ~= df.job_type.LinkBuildingToTrigger then return end
    j.flags, j.id = {suspend = false}, df.global.job_next_id
    df.global.job_next_id = j.id + 1
end

local function install_part(item, b)
    item.flags.in_building, item.flags.on_ground = true, false
    item.building_ = b
    item.pos = {x = b.centerx, y = b.centery, z = b.z}
    item.general_refs:insert('#', building_ref(df.general_ref_type.BUILDING_HOLDER, b.id))
    b.contained_items:insert('#', {item = item})
end

function G.finish_links(lever)
    for i = #lever.jobs - 1, 0, -1 do
        local j = lever.jobs[i]
        if j.job_type == df.job_type.LinkBuildingToTrigger and not j.flags.suspend then
            local target = df.building.find(j.link_target_)
            local roles = reqscript('ai-gates').link_roles()
            local items = {}
            for _, ref in ipairs(j.items) do items[ref.role] = ref.item end
            local at_target, at_lever = items[roles.LinkToTarget], items[roles.LinkToTrigger]
            if target and at_target and at_lever then
                install_part(at_target, target)
                install_part(at_lever, lever)
                at_target.general_refs:insert('#', building_ref(df.general_ref_type.BUILDING_TRIGGER, lever.id))
                lever.linked_mechanisms:insert('#', at_target)
            end
            G.remove_job(j)
        end
    end
end

local function is_hinge(side, b, x, y)
    if side == 'a' then return x == b.x1 end
    if side == 'd' then return x == b.x2 end
    if side == 'w' then return y == b.y1 end
    if side == 'x' then return y == b.y2 end
    return false
end

local function toggle_bridge(b)
    local flags = b.gate_flags
    if flags.raising or flags.lowering then return end
    flags.raised = not flags.raised
    local side = (b.text_ or ''):match('^g([adwx])')
    local occ = df.tile_building_occ
    for x = b.x1, b.x2 do
        for y = b.y1, b.y2 do
            local blocked = flags.raised and is_hinge(side, b, x, y)
            own(x, y, b.z).bocc = blocked and occ.Impassable or occ.Passable
        end
    end
end

function G.pull_instant(id)
    local lever = df.building.find(tonumber(id))
    if not lever or not lever.built_ or lever.kind_ ~= 'Trap' or lever.trap_type ~= df.trap_type.Lever then
        return 'no built lever', 1
    end
    for _, item in ipairs(lever.linked_mechanisms) do
        local target = item.building_ and df.building.find(item.building_.id)
        if target and target.built_ and target.kind_ == 'Bridge' then toggle_bridge(target) end
    end
    return '', CR_OK
end

return G
