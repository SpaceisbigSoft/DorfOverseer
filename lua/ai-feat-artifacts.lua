-- ai-feat-artifacts (0.106): the fort's artifacts really on display, and what
-- the camera showed.
--   show_artifact {item_id, building_id}   assigned to the AI's display as the
--                      game's own menu does; the game sends the hauler
--   takeout_artifact {item_id}             laid beside the bin no hauler came to
--   unshow_artifact {item_id}              an assignment that came to nothing
-- (lua/ai-artifacts.lua does the work and holds the rules on whose is whose)
--   camera_shots       what the camera director showed since the brain last
--                      read it (lua/ai-camera.lua shots()), for the journal
--@ module = true

PART_VERSION = '0.105.152'      -- bumped with BRIDGE_VERSION

local function id_of(v)
    local n = math.tointeger(tonumber(v))
    return n and n >= 0 and n or nil
end

local function act(fn, needs_building)
    return function(a)
        local item, bld = id_of(a.item_id), id_of(a.building_id)
        if not item or (needs_building and not bld) then
            return {ok = false, rejected = true,
                    error = fn .. ' needs item_id' .. (needs_building and ' and building_id' or '')}
        end
        return reqscript('ai-artifacts')[fn]({item_id = item, building_id = bld}, a.dry_run == true)
    end
end

FEATURE = {
    name = 'artifacts',
    actions = {
        show_artifact = act('show_artifact', true),
        takeout_artifact = act('takeout_artifact'),
        unshow_artifact = act('unshow_artifact'),
    },
    dry_ok = {'show_artifact', 'takeout_artifact', 'unshow_artifact'},
    sections = {camera_shots = function() return reqscript('ai-camera').shots() end},
    pulse = {'camera_shots'},
}
