-- ai-feat-missions (0.106): what the missions feature (brain/features/f_missions.py)
-- adds to the bridge: the sender's two switches from the brain's config, and
-- the messenger's errands besides Make contact (off by default).
-- The sender itself: lua/ai-mission-send.lua and its parts.
--@ module = true
PART_VERSION = '0.110.0'

local function sender() return reqscript('ai-mission-send') end

FEATURE = {
    name = 'missions',
    actions = {
        -- {row_ticks = bool, other_goals = bool, data_tick = bool, errands = bool}: the module's switches, set (a dry run says what they are)
        mission_opts = function(a)
            local S = sender()
            if not a.dry_run then
                if type(a.row_ticks) == 'boolean' then S.ROW_TICKS = a.row_ticks end
                if type(a.other_goals) == 'boolean' then S.ENVOY_GOALS = a.other_goals end
                if type(a.data_tick) == 'boolean' then S.DATA_TICK = a.data_tick end      -- (0.107)
                if type(a.errands) == 'boolean' then S.errands_set(a.errands) end           -- (0.110)
            end
            return {ok = true, dry_run = a.dry_run and true or nil, row_ticks = S.ROW_TICKS == true,
                    other_goals = S.ENVOY_GOALS == true, data_tick = S.DATA_TICK == true,
                    errands = S.ERRANDS == true,
                    -- (0.110) the missions section shows them and is cached up to 3 days: with the old copy the brain set them each cycle
                    stale = not a.dry_run and {'missions'} or nil, invalidates = not a.dry_run and {'missions'} or nil}
        end,
        -- {goal = open_trade | improve_trade | request_peace, site_id}: the messenger sent by the World screen
        send_envoy = function(a)
            local S = sender()
            local G = type(a.goal) == 'string' and S.GOALS[a.goal] or nil
            if not G or not G.envoy or a.goal == 'make_contact' then
                return {ok = false, rejected = true, error = 'send_envoy: goal is open_trade, improve_trade or request_peace'}
            end
            local r = S.start({goal = a.goal, site_id = a.site_id, dry_run = a.dry_run == true})
            -- (0.118w) as send_mission: with the old copy the brain saw nobody out and sent him again 25-38 s later
            if type(r) == 'table' and r.ok and a.dry_run ~= true then r.stale, r.invalidates = {'missions'}, {'missions'} end
            return r
        end,
    },
    dry_ok = {'mission_opts', 'send_envoy'},
}
