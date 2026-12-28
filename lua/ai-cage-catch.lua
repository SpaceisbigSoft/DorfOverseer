-- ai-cage-catch (0.119): what a sprung cage trap holds, read by where the full cage lies.
--
-- The night of 28 Dec: 81 season states told 0 full cage traps and 0 prisoners in traps, though goblins and Cyclopes were
-- caught. The tick a Cyclops was caged the bait room's three traps had two cages among their own items and none with a
-- creature; after two goblins two traps of the way in "had no cage in them", after each Cyclops of the Monastery one. So the
-- cage with the catch is no item of the trap any more: DF has let go of it, and the trap may be loaded again beside it.
-- That it lies on the trap's own tile until it is carried off is what is looked for here (never read in a game yet).
--@module = true

local function creature(it)
    local ref = it:getType() == df.item_type.CAGE and dfhack.items.getGeneralRef(it, df.general_ref_type.CONTAINS_UNIT)
    return ref and ref.unit_id or nil
end

-- the creature in a cage that lies on this tile (nobody carries it, no building holds it): its id, or nil
function lying(x, y, z)
    for _, it in ipairs(df.global.world.items.other.CAGE) do
        if it.pos.x == x and it.pos.y == y and it.pos.z == z and not it.flags.in_building and not it.flags.in_inventory then
            local id = creature(it)
            if id then return id end
        end
    end
    return nil
end

-- A cage trap (its building): {loaded (an empty cage waits in it), caught (the unit id of a catch still at it)}.
-- One loaded again is ready: a full cage left lying beside is no catch of it any more.
function look(b)
    local out = {loaded = false}
    for _, ci in ipairs(b.contained_items) do
        if ci.item:getType() == df.item_type.CAGE then
            local id = creature(ci.item)
            if id then out.caught = id else out.loaded = true end
        end
    end
    if not out.loaded and not out.caught then out.caught = lying(b.centerx, b.centery, b.z) end
    return out
end

-- does a cage trap stand on this tile?
function trap_at(x, y, z)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    return b ~= nil and b:getType() == df.building_type.Trap and b.trap_type == df.trap_type.CageTrap
end
