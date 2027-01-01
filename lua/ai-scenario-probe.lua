--@module = true
PART_VERSION = '0.110.0'
-- The scenario owner checks the copy mark before asking us to stage.

local BEAT = 25  -- a guess for sampling short native jobs
local READERS = {haunted_jobs = 'ai-scenario-pr2', plant_supply = 'ai-scenario-pr2', moon_recall = 'ai-scenario-pr2'}
for _, name in ipairs({'finish_noise', 'meals', 'dance', 'guild', 'rooms', 'cells'}) do READERS[name] = 'ai-scenario-pr7' end
for _, name in ipairs({'deliveries', 'grove', 'pasture', 'roof_crops'}) do READERS[name] = 'ai-scenario-pr7-ground' end
for _, name in ipairs({'palette', 'map_markers'}) do READERS[name] = 'ai-scenario-pr7-views' end

local function refuse(reason, may_change)
    return {ok = false, rejected = true, never = not may_change, error = reason}
end

function stage(a, dry, T)
    local script = READERS[a.trial]
    if not script then return refuse('unknown numbered probe trial') end
    local trial = reqscript(script)[a.trial]
    local ok, anchor, why = pcall(trial.anchor, T)
    if not ok then return refuse('native staging could not be read: ' .. tostring(anchor):sub(1, 180)) end
    if not anchor then return refuse(why or 'no native witness for this trial', dry and trial.try_later) end
    if dry then return {ok = true, dry_run = true, what = a.trial} end
    if trial.start then
        local started, result, fault = pcall(trial.start, anchor)
        if not started then return refuse('native staging was refused: ' .. tostring(result):sub(1, 180)) end
        if not result then return refuse(fault or 'native stage did not take') end
    end
    local state = {trial = a.trial, values = {samples = 0}}
    local scenes = reqscript('ai-scenario-scenes')
    local run = scenes.begin_scene(a.trial, state, trial.beat or BEAT, function(watch, scene)
        local read, values, fault, done = pcall(trial.read, anchor, scene.values, T)
        if not read or not values then
            scene.unread = tostring(read and fault or values or 'native observations could not be read'):sub(1, 200)
            if trial.stop then
                pcall(trial.stop, anchor)
                watch.done = true
            end
            return
        end
        values.samples = scene.values.samples + 1
        scene.values, scene.unread = values, nil
        if done then
            if trial.stop then pcall(trial.stop, anchor) end
            watch.done = true
        end
    end, T)
    if trial.stop then run.unmake = function() trial.stop(anchor) end end
    if a.trial == 'map_markers' and dfhack.onStateChange then
        local key = 'ai-scenario-probe'
        dfhack.onStateChange[key] = function(sc)
            if sc ~= SC_MAP_UNLOADED then return end
            dfhack.onStateChange[key] = nil
            if scenes.S == run then scenes.end_run() else pcall(run.unmake) end
        end
    end
    return {ok = true, what = a.trial, witness = anchor.witness}
end

function watch_details(r, q, try)
    if q.probe_ground then r.probe_ground = try(function() return reqscript('ai-scenario-pr5').facts(q.run) end) end
    if q.probe_services then r.probe_services = try(function() return reqscript('ai-scenario-probe-services').facts() end) end
    if q.p3 then r.probe = try(function() return reqscript('ai-scenario-p3').facts(q.p3, q.run) end) end
    if q.p4 then r.probe = try(function() return reqscript('ai-scenario-p4').facts(q.p4, q.run) end) end
end
