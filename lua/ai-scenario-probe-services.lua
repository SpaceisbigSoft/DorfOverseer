--@ module = true
-- The copy-only scenario bridge calls this sampler after checking the run mark.
VERSION_MARK = '0.110.0'

local PARTS = {p1 = 'ai-scenario-pr1', p6 = 'ai-scenario-pr6'}
BEAT = 25  -- a guess for catching short jobs. The Python judge allows one beat of sample age.
local SLICE = 0.18
RUN = RUN or nil

if dfhack.onStateChange then
    dfhack.onStateChange['ai-scenario-probe-services'] = function(state)
        if RUN and (state == SC_MAP_UNLOADED or state == SC_MAP_LOADED) then
            RUN.void = 'the staged checkpoint was unloaded or reloaded'
            if RUN.stop then pcall(RUN.stop) end
        end
    end
end

function try(fn, ...)
    local ok, value = pcall(fn, ...)
    if ok then return value end
end

function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end

function pos(p)
    return p and {x = p.x, y = p.y, z = p.z} or nil
end

function building_pos(b) return {x = b.centerx, y = b.centery, z = b.z} end

function near(a, b, tiles)
    return a and b and a.z == b.z and math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) <= tiles
end

function inside(z, p)
    return z and p and z.z == p.z and p.x >= z.x1 and p.x <= z.x2 and p.y >= z.y1 and p.y <= z.y2
        and dfhack.buildings.containsTile(z, p.x, p.y)
end

function same_group(a, b, T)
    local g = T.group(a)
    return type(g) == 'number' and g > 0 and g == T.group(b)
end

function jobs(want, deadline)
    local out, link = {}, df.global.world.jobs.list.next
    while link do
        if os.clock() > deadline then return nil end
        local j = link.item
        local name = j and df.job_type[j.job_type]
        if name and want[name] then
            local worker = dfhack.job.getWorker(j)
            if worker then out[#out + 1] = {id = j.id, job = j, name = name, worker = worker} end
        end
        link = link.next
    end
    return out
end

function no(why) return {ok = false, rejected = true, never = true, error = why} end

local function identity()
    return {site = df.global.plotinfo.site_id, load = df.global.world.cur_savegame.save_dir, start = now()}
end

local function copy_state(value, deadline)
    if type(value) ~= 'table' then return value end
    local out = {}
    for key, field in pairs(value) do
        if os.clock() > deadline then error('native sample exceeded its time slice') end
        out[key] = copy_state(field, deadline)
    end
    return out
end

function stage(args, dry, T)
    local name = PARTS[args.family]
    if not name then return no('unknown probe family') end
    local case = reqscript(name).CASES[args.trial]
    if not case then return no('unknown probe trial') end
    local id = identity()
    if type(id.load) ~= 'string' or type(id.site) ~= 'number' then return no('the copied fort identity could not be read') end
    local ok, run, why = pcall(case.prepare, args, dry, T, id)
    if not ok then return no('native stage refused: ' .. tostring(run):sub(1, 180)) end
    if not run then return no(why or 'the native stage was unavailable') end
    if dry then return {ok = true, dry_run = true, what = args.trial} end
    RUN = run
    run.identity, run.trial, run.numbers, run.reads = id, args.trial, run.numbers or {}, 0
    local function sample()
        if RUN ~= run or run.void or not dfhack.isMapLoaded() then return end
        local here = identity()
        if here.site ~= id.site or here.load ~= id.load or here.start < (run.now or id.start) then
            run.void = 'the loaded checkpoint changed while the trial was watching'
            return
        end
        if here.start > (run.now or id.start) then
            local deadline = os.clock() + SLICE
            local good, draft, why, terminal = pcall(function()
                local next_state = copy_state(run, deadline)
                local complete, reason = case.read(next_state, T, here.start, deadline)
                if os.clock() > deadline then return nil, 'native sample exceeded its time slice' end
                if next_state.void then return nil, nil, next_state.void end
                if complete ~= true then
                    return nil, reason or 'native reader did not finish the sample'
                end
                return next_state
            end)
            if not good then
                run.read_error = 'native read failed: ' .. tostring(draft):sub(1, 180)
            elseif terminal then
                run.void = terminal
            elseif not draft then
                run.read_error = why
            else
                -- Event observers retain the staged table while a sample reads a copy.
                draft.reads, draft.read_error, draft.sample_at = run.reads + 1, nil, here.start
                for key in pairs(run) do if draft[key] == nil then run[key] = nil end end
                for key, value in pairs(draft) do run[key] = value end
            end
            run.now = here.start
            run.fps = try(function() return df.global.enabler.calculated_fps end)
        end
        if not run.void then dfhack.timeout(BEAT, 'ticks', sample) end
    end
    dfhack.timeout(BEAT, 'ticks', sample)
    return {ok = true, what = args.trial, units = run.units, identity = id, targets = run.numbers}
end

function facts()
    local r = RUN
    if not r then return end
    return {trial = r.trial, site = r.identity.site, load = r.identity.load, start = r.identity.start,
            now = r.now, fps = r.fps, reads = r.reads, numbers = r.numbers, ids = r.ids, void = r.void,
            sample_at = r.sample_at, read_error = r.read_error, read_note = r.read_note, unavailable = r.unavailable}
end
