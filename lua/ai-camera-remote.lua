-- ai-camera-remote: two-way Stream Director bridge (camera-cmd.json), cross-fort
-- choreography (hero / versus / background / grid), and O(1) single-unit hero cards.
--
-- Strictly read-only on fort simulation and save data:
--   * 1 Hz mtime-gated ingestion (~10 us stat, 0 opens when unchanged, 8192 B cap);
--   * remote overrides live strictly in RAM (CAM.remote) and auto-expire on TTL;
--   * remote shots use kind = 'remote' and never write to dfhack.persistent or CAM.history;
--   * hidden tiles (des.hidden) are never unhidden; pause/menu/selections are respected.
--
-- Loaded into ai-camera.lua's environment as a part (PARTS = {'finds', 'remote'}).

if not CAMERA_PART_LOCALS then qerror('ai-camera-remote is a part of ai-camera; run ai-camera') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-camera-remote'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local U = CAMERA_PART_LOCALS.U
local now = CAMERA_PART_LOCALS.now
local name_of = CAMERA_PART_LOCALS.name_of
local short_name = CAMERA_PART_LOCALS.short_name
local v2 = CAMERA_PART_LOCALS.v2
local taste = CAMERA_PART_LOCALS.taste
local pos_of = CAMERA_PART_LOCALS.pos_of
local elev_offset = CAMERA_PART_LOCALS.elev_offset
local centre_on = CAMERA_PART_LOCALS.centre_on
local close_shot = CAMERA_PART_LOCALS.close_shot
local view_now = CAMERA_PART_LOCALS.view_now
local dwell_of = CAMERA_PART_LOCALS.dwell_of

REMOTE_CMD_MAX_BYTES = 8192
REMOTE_POLICY_TTL_DEFAULT = 180
REMOTE_ACTION_TTL_DEFAULT = 35
REMOTE_CLOCK_SKEW_S = 60
REMOTE_STALL_THRESHOLD_S = 5
REMOTE_PROMOTE_STALE_S = 12
REMOTE_AVOID_PENALTY = 8.0

local VALID_ROLES = {hero = true, versus = true, background = true, grid = true}
local VALID_MODES = {on = true, tour = true, drama = true, off = true}
local POLICY_ONLY_CMDS = {set_role = true, set_pace = true, set_mode = true, set_overlay = true}
local PIN_BREAK_CMDS = {unlock = true, next_shot = true, lock = true, set_role = true, set_pace = true, set_mode = true, set_overlay = true}

function remote_fresh()
    return {
        mtime = nil, session = nil, last_action_seq = 0,
        ack_seq = 0, ack_status = 'idle', ack_msg = nil,
        policy_until = 0, hold_until = 0, pin_until = 0,
        role = nil, pace = nil, mode = nil,
        overlay_caption = nil, overlay_status = nil,
        cut_window_s = nil, cut_phase_offset_s = nil,
        avoid_tour_keys = nil,
        pending_action = nil,
    }
end

local function remote_state()
    if type(CAM.remote) ~= 'table' then CAM.remote = remote_fresh() end
    return CAM.remote
end

local function clamp_num(v, lo, hi, fallback)
    local n = tonumber(v)
    if not n or n ~= n then return fallback end
    return math.max(lo, math.min(hi, n))
end

local function norm_path(p)
    return tostring(p or ''):gsub('\\', '/'):gsub('/+$', ''):lower()
end

local function sanitize_label(s)
    if type(s) ~= 'string' then return nil end
    local clean = s:gsub('[%c]', ' '):gsub('^%s+', ''):gsub('%s+$', '')
    if clean == '' then return nil end
    return clean:sub(1, 60)
end

local function cmd_file_path()
    local ok, base = pcall(dfhack.getDFPath)
    if not ok or type(base) ~= 'string' or base == '' then return nil end
    return base .. '/dfhack-config/ai-overseer/camera-cmd.json'
end

local function current_run_id()
    local ok, d = pcall(U.site_get, 'ai-overseer/run', nil)
    if ok and type(d) == 'table' and type(d.run_id) == 'string' and d.run_id ~= '' then return d.run_id end
    return nil
end

local function ack_remote(R, seq, status_code, msg)
    if seq and tonumber(seq) then R.ack_seq = math.tointeger(tonumber(seq)) or tonumber(seq) end
    R.ack_status = status_code
    R.ack_msg = msg
end

-- Autosave stall protection: shift active shot and remote windows by the freeze duration
-- so seasonal saves never cause false TTL expiry, premature unlocks, or post-save cut stampedes.
function remote_on_stall(stall_s, t)
    if not (stall_s and stall_s > REMOTE_STALL_THRESHOLD_S) then return end
    if CAM.since and CAM.since > 0 then CAM.since = CAM.since + stall_s end
    local R = remote_state()
    if R.policy_until and R.policy_until > 0 then R.policy_until = R.policy_until + stall_s end
    if R.hold_until and R.hold_until > 0 then R.hold_until = R.hold_until + stall_s end
    if R.pin_until and R.pin_until > 0 then R.pin_until = R.pin_until + stall_s end
    if R.pending_action and R.pending_action._expires then
        R.pending_action._expires = R.pending_action._expires + stall_s
    end
end

-- Crash-proof auto-expiry: reverts every RAM override cleanly back to stock autonomous behavior.
function remote_expire(t)
    t = t or now()
    local R = remote_state()
    if R.policy_until and R.policy_until > 0 and t > R.policy_until then
        R.role, R.pace, R.mode = nil, nil, nil
        R.overlay_caption, R.overlay_status = nil, nil
        R.cut_window_s, R.cut_phase_offset_s = nil, nil
        R.avoid_tour_keys = nil
        R.policy_until = 0
    end
    if R.pin_until and R.pin_until > 0 and t > R.pin_until then
        CAM.pinned = false
        R.pin_until = 0
        pcall(function() CAM.set = view_now() end)
    end
    if R.hold_until and R.hold_until > 0 and t > R.hold_until then
        R.hold_until = 0
    end
    if R.pending_action and R.pending_action._expires and t > R.pending_action._expires then
        ack_remote(R, R.pending_action._seq, 'expired', 'action ttl expired')
        R.pending_action = nil
    end
end

-- Trigger a fresh hero shot when promoted background -> hero/versus off a stale (>= 12 s) tour shot.
local function maybe_promote_stale(R, prev_role, new_role, t, opt_flag, seq)
    if opt_flag == false then return end
    if prev_role ~= 'background' then return end
    if new_role ~= 'hero' and new_role ~= 'versus' then return end
    local cur = CAM.cur
    if cur and cur.kind == 'tour' and (t - (CAM.since or t)) >= REMOTE_PROMOTE_STALE_S then
        R.pending_action = {cmd = 'next_shot', _seq = seq, _auto = true, _expires = t + 15, _reason = 'promote_if_stale'}
    end
end

local function verify_target(d)
    local tgt = d.target
    if type(tgt) == 'table' then
        if tgt.cam_run ~= nil and tonumber(tgt.cam_run) ~= CAM.run then
            return false, 'wrong_instance', 'cam_run mismatch'
        end
        if type(tgt.df_path) == 'string' and tgt.df_path ~= '' then
            local ok, cur_path = pcall(dfhack.getDFPath)
            if not ok or norm_path(tgt.df_path) ~= norm_path(cur_path) then
                return false, 'wrong_instance', 'df_path mismatch'
            end
        end
        if type(tgt.run_id) == 'string' and tgt.run_id ~= '' then
            local cur_run = current_run_id()
            if cur_run ~= tgt.run_id then
                return false, 'wrong_instance', 'run_id mismatch'
            end
        end
    end
    if type(d.target_fort) == 'string' and d.target_fort ~= '' then
        local ok, save_dir = pcall(function() return tostring(df.global.world.cur_savegame.save_dir) end)
        if ok and save_dir and save_dir ~= '' and save_dir ~= d.target_fort then
            local okn, site_name = pcall(function()
                local s = df.world_site.find(df.global.plotinfo.site_id)
                local T = dfhack.translation or {}
                local f = T.translateName or dfhack.TranslateName
                return s and f and dfhack.df2utf(f(s.name, true)) or nil
            end)
            if not (okn and site_name == d.target_fort) then
                return false, 'wrong_fort', 'target_fort mismatch'
            end
        end
    end
    return true, nil, nil
end

local function apply_policy(R, pol, issued_at, d_seq, has_action, t)
    local pttl = clamp_num(pol.policy_ttl_s or REMOTE_POLICY_TTL_DEFAULT, 15, 300, REMOTE_POLICY_TTL_DEFAULT)
    if t - issued_at > pttl then
        remote_expire(t)
        if not has_action then ack_remote(R, d_seq, 'expired', 'policy expired') end
        return
    end
    local prev_role = R.role
    if pol.role == nil then R.role = nil
    elseif VALID_ROLES[pol.role] then R.role = pol.role end
    if pol.pace == nil then R.pace = nil
    elseif PACE[pol.pace] then R.pace = PACE[pol.pace] end
    if pol.mode == nil then R.mode = nil
    elseif VALID_MODES[pol.mode] then R.mode = pol.mode end
    if type(pol.overlay_caption) == 'boolean' then R.overlay_caption = pol.overlay_caption
    elseif pol.overlay_caption == nil then R.overlay_caption = nil end
    if type(pol.overlay_status) == 'boolean' then R.overlay_status = pol.overlay_status
    elseif pol.overlay_status == nil then R.overlay_status = nil end
    if pol.cut_window_s ~= nil then
        local w = tonumber(pol.cut_window_s)
        R.cut_window_s = (w and w >= 0) and w or nil
    else
        R.cut_window_s = nil
    end
    if pol.cut_phase_offset_s ~= nil then
        local off = tonumber(pol.cut_phase_offset_s)
        R.cut_phase_offset_s = (off and off >= 0) and off or nil
    else
        R.cut_phase_offset_s = nil
    end
    if type(pol.avoid_tour_keys) == 'table' then
        local keys = {}
        for _, k in ipairs(pol.avoid_tour_keys) do
            if type(k) == 'string' and k ~= '' and #keys < 12 then table.insert(keys, k:sub(1, 40)) end
        end
        R.avoid_tour_keys = #keys > 0 and keys or nil
    else
        R.avoid_tour_keys = nil
    end
    if pol.locked == true then
        CAM.pinned = true
        R.pin_until = math.max(R.pin_until or 0, issued_at + pttl)
    elseif pol.locked == false and R.pin_until and R.pin_until > 0 then
        CAM.pinned = false
        R.pin_until = 0
        pcall(function() CAM.set = view_now() end)
    end
    R.policy_until = issued_at + pttl
    if not has_action then
        ack_remote(R, d_seq, 'ok', nil)
        maybe_promote_stale(R, prev_role, R.role, t, pol.promote_if_stale, d_seq)
    end
end

-- Phase 1 ingestion: runs on EVERY 1 Hz tick (even when eff_mode == 'off', pinned, or busy)
-- so set_mode("off") never bricks the timer and policies/expiry stay responsive.
function remote_poll_phase1(t)
    t = t or now()
    local R = remote_state()
    local path = cmd_file_path()
    if not path then remote_expire(t) return false end
    local okm, mt = pcall(function() return dfhack.filesystem and dfhack.filesystem.mtime and dfhack.filesystem.mtime(path) end)
    if not okm or mt == nil then
        remote_expire(t)
        return false
    end
    if mt == R.mtime then
        remote_expire(t)
        return false
    end
    local f = io.open(path, 'rb')
    if not f then
        -- Transient Win32 rename/lock: do NOT advance R.mtime so next 1s tick retries.
        remote_expire(t)
        return false
    end
    local raw = f:read(REMOTE_CMD_MAX_BYTES)
    f:close()
    if type(raw) ~= 'string' or raw == '' then
        remote_expire(t)
        return false
    end
    local okj, d = pcall(function() return require('json').decode(raw) end)
    if not okj or type(d) ~= 'table' then
        -- Transient partial write / invalid JSON: do NOT advance R.mtime so next 1s tick retries.
        remote_expire(t)
        return false
    end
    R.mtime = mt
    local d_seq = tonumber(d.seq)
    if d.v ~= 1 then
        ack_remote(R, d_seq, 'bad_version', 'unsupported protocol version')
        remote_expire(t)
        return false
    end
    if d.source ~= nil and d.source ~= 'stream-director' then
        ack_remote(R, d_seq, 'bad_source', 'unknown source')
        remote_expire(t)
        return false
    end
    local ok_t, err_code, err_msg = verify_target(d)
    if not ok_t then
        ack_remote(R, d_seq, err_code, err_msg)
        remote_expire(t)
        return false
    end
    local issued_at = tonumber(d.issued_at)
    if not issued_at or issued_at - t > REMOTE_CLOCK_SKEW_S then
        ack_remote(R, d_seq, 'bad_time', 'missing or future issued_at')
        remote_expire(t)
        return false
    end
    local sid = d.session_id ~= nil and tostring(d.session_id) or ''
    if sid ~= (R.session or '') then
        R.session = sid
        R.last_action_seq = 0
    end
    local has_action = type(d.action) == 'table'
    if type(d.policy) == 'table' then
        apply_policy(R, d.policy, issued_at, d_seq, has_action, t)
    end
    if has_action then
        local act = d.action
        local aseq = tonumber(act.seq) or d_seq or 0
        if aseq > (R.last_action_seq or 0) then
            R.last_action_seq = aseq
            local attl = clamp_num(d.ttl_s or act.ttl_s or REMOTE_ACTION_TTL_DEFAULT, 5, 300, REMOTE_ACTION_TTL_DEFAULT)
            if t - issued_at > attl then
                ack_remote(R, aseq, 'expired', 'action ttl expired')
            else
                local copy = {}
                for k, v in pairs(act) do copy[k] = v end
                copy._seq = aseq
                copy._expires = issued_at + attl
                R.pending_action = copy
            end
        end
    end
    remote_expire(t)
    return true
end

-- Defensive coordinate validation, elevation conversion, and fog-of-war check.
local function clamp_xyz(x, y, z, z_space)
    x, y, z = math.tointeger(tonumber(x)), math.tointeger(tonumber(y)), math.tointeger(tonumber(z))
    if not (x and y and z) then return nil, 'bad_coords' end
    if z_space == 'elevation' then z = z - elev_offset() end
    local okm, mx, my, mz = pcall(function()
        return df.global.world.map.x_count, df.global.world.map.y_count, df.global.world.map.z_count
    end)
    if not (okm and mx and my and mz and mx > 0 and my > 0 and mz > 0) then
        return nil, 'no_map_bounds'
    end
    local cx = math.max(0, math.min(mx - 1, x))
    local cy = math.max(0, math.min(my - 1, y))
    local cz = math.max(0, math.min(mz - 1, z))
    return {x = cx, y = cy, z = cz, clamped = (cx ~= x or cy ~= y or cz ~= z)}, nil
end

local function is_tile_hidden(x, y, z)
    local ok, des = pcall(function()
        return dfhack.maps and dfhack.maps.getTileFlags and dfhack.maps.getTileFlags(x, y, z)
    end)
    return ok and des ~= nil and des.hidden == true
end

local function exec_action(R, act, t)
    local cmd = act.cmd
    local seq = act._seq
    local function set_ack(code, msg)
        if not act._auto then ack_remote(R, seq, code, msg) end
    end
    if cmd == 'next_shot' then
        CAM.pinned = false
        R.pin_until, R.hold_until = 0, 0
        CAM.hold_until, CAM.hands_until = 0, 0
        CAM.skip = false
        if CAM.cur then CAM.since = -math.huge end
        CAM.cut = act._reason and ('stream-director: ' .. act._reason) or 'stream-director: next'
        set_ack('ok', nil)
        return nil
    elseif cmd == 'lock' then
        local hs = clamp_num(act.hold_s or 180, 5, 300, 180)
        CAM.pinned = true
        R.pin_until = t + hs
        if CAM.shot then CAM.shot.stayed = true end
        set_ack('ok', nil)
        return 'applied'
    elseif cmd == 'unlock' then
        CAM.pinned = false
        R.pin_until, R.hold_until = 0, 0
        CAM.hold_until, CAM.hands_until = 0, 0
        CAM.since = t
        pcall(function() CAM.set = view_now() end)
        set_ack('ok', nil)
        return 'applied'
    elseif cmd == 'set_role' then
        if VALID_ROLES[act.role] then
            local prev = R.role
            R.role = act.role
            R.policy_until = math.max(R.policy_until or 0, t + clamp_num(act.ttl_s or REMOTE_POLICY_TTL_DEFAULT, 15, 300, REMOTE_POLICY_TTL_DEFAULT))
            set_ack('ok', nil)
            maybe_promote_stale(R, prev, R.role, t, act.promote_if_stale, seq)
            if R.pending_action and R.pending_action._auto then
                local auto = R.pending_action
                R.pending_action = nil
                return exec_action(R, auto, t)
            end
        else
            set_ack('bad_arg', 'unknown role')
        end
        return 'applied'
    elseif cmd == 'set_pace' then
        if PACE[act.pace] then
            R.pace = PACE[act.pace]
            CAM.pace = R.pace
            R.policy_until = math.max(R.policy_until or 0, t + clamp_num(act.ttl_s or REMOTE_POLICY_TTL_DEFAULT, 15, 300, REMOTE_POLICY_TTL_DEFAULT))
            set_ack('ok', nil)
        else
            set_ack('bad_arg', 'unknown pace')
        end
        return 'applied'
    elseif cmd == 'set_mode' then
        if VALID_MODES[act.mode] then
            R.mode = act.mode
            CAM.mode = act.mode
            R.policy_until = math.max(R.policy_until or 0, t + clamp_num(act.ttl_s or REMOTE_POLICY_TTL_DEFAULT, 15, 300, REMOTE_POLICY_TTL_DEFAULT))
            set_ack('ok', nil)
            if act.mode == 'off' then
                close_shot('remote: off')
                CAM.set = nil
                CAM.why = 'remote: off'
                return 'remote_off'
            end
        else
            set_ack('bad_arg', 'unknown mode')
        end
        return 'applied'
    elseif cmd == 'set_overlay' then
        if type(act.caption) == 'boolean' then R.overlay_caption = act.caption end
        if type(act.status) == 'boolean' then R.overlay_status = act.status end
        R.policy_until = math.max(R.policy_until or 0, t + clamp_num(act.ttl_s or REMOTE_POLICY_TTL_DEFAULT, 15, 300, REMOTE_POLICY_TTL_DEFAULT))
        set_ack('ok', nil)
        return 'applied'
    elseif cmd == 'goto_xyz' then
        local pos, err = clamp_xyz(act.x, act.y, act.z, act.z_space)
        if not pos then set_ack(err, 'invalid coordinates') return 'applied' end
        local hidden = is_tile_hidden(pos.x, pos.y, pos.z)
        if hidden and act.allow_hidden ~= true then
            set_ack('tile_hidden', 'tile is hidden (fog of war)')
            return 'applied'
        end
        local lbl = sanitize_label(act.label) or ('Map (%d,%d,z%d)'):format(pos.x, pos.y, pos.z)
        local hs = clamp_num(act.hold_s or 35, 5, 180, 35)
        CAM.pinned = false
        R.pin_until = 0
        CAM.hold_until, CAM.hands_until = 0, 0
        local spot = {x = pos.x, y = pos.y, z = pos.z, prio = 50, kind = 'remote', key = 'remote', cat = 'remote', label = lbl}
        if show(spot, 'stream-director: goto_xyz') then
            R.hold_until = t + hs
            set_ack(pos.clamped and 'clamped' or 'ok', hidden and 'tile is hidden (fog of war)' or nil)
            return 'remote'
        end
        set_ack('move_failed', 'centre_on failed')
        return 'applied'
    elseif cmd == 'follow_unit' then
        local uid = math.tointeger(tonumber(act.unit_id))
        local u = uid and df.unit.find(uid) or nil
        if not u then set_ack('unit_not_found', 'unit not found') return 'applied' end
        local okd, dead = pcall(dfhack.units.isDead, u)
        local p = pos_of(u)
        local hs = clamp_num(act.hold_s or 45, 5, 180, 45)
        if okd and dead then
            if not p or p.x < 0 or p.y < 0 or p.z < 0 then
                set_ack('unit_off_map', 'deceased unit has no map position')
                return 'applied'
            end
            local pos, err = clamp_xyz(p.x, p.y, p.z, 'map')
            if not pos then set_ack(err, 'invalid corpse coordinates') return 'applied' end
            local hidden = is_tile_hidden(pos.x, pos.y, pos.z)
            if hidden and act.allow_hidden ~= true then
                set_ack('tile_hidden', 'corpse tile is hidden (fog of war)')
                return 'applied'
            end
            local lbl = sanitize_label(act.label) or ('[Deceased] ' .. short_name(u))
            CAM.pinned = false
            R.pin_until = 0
            CAM.hold_until, CAM.hands_until = 0, 0
            local spot = {x = pos.x, y = pos.y, z = pos.z, prio = 50, kind = 'remote', key = 'remote', cat = 'remote', label = lbl}
            if show(spot, 'stream-director: follow_unit (deceased)') then
                R.hold_until = t + hs
                set_ack('ok_deceased', hidden and 'tile is hidden (fog of war)' or nil)
                return 'remote'
            end
            set_ack('move_failed', 'centre_on failed')
            return 'applied'
        end
        local oka, active = pcall(dfhack.units.isActive, u)
        if (oka and active == false) or not p or p.x < 0 or p.y < 0 or p.z < 0 then
            set_ack('unit_off_map', 'unit is off-map')
            return 'applied'
        end
        local pos, err = clamp_xyz(p.x, p.y, p.z, 'map')
        if not pos then set_ack(err, 'invalid unit coordinates') return 'applied' end
        local hidden = is_tile_hidden(pos.x, pos.y, pos.z)
        if hidden and act.allow_hidden ~= true then
            set_ack('tile_hidden', 'unit tile is hidden (fog of war)')
            return 'applied'
        end
        local lbl = sanitize_label(act.label) or short_name(u)
        CAM.pinned = false
        R.pin_until = 0
        CAM.hold_until, CAM.hands_until = 0, 0
        local spot = {x = pos.x, y = pos.y, z = pos.z, prio = 50, kind = 'remote', key = 'remote', cat = 'remote',
                      unit = uid, label = lbl}
        if show(spot, 'stream-director: follow_unit') then
            R.hold_until = t + hs
            set_ack('ok', hidden and 'tile is hidden (fog of war)' or nil)
            return 'remote'
        end
        set_ack('move_failed', 'centre_on failed')
        return 'applied'
    end
    set_ack('unknown_cmd', tostring(cmd))
    return 'applied'
end

-- Execute pure-RAM policy actions even when eff_mode == 'off', pinned, or busy.
function remote_run_policy_action(t)
    local R = remote_state()
    local a = R.pending_action
    if not a or not POLICY_ONLY_CMDS[a.cmd] then return nil end
    R.pending_action = nil
    return exec_action(R, a, t or now())
end

-- Allow unlock / next_shot / lock to operate while CAM.pinned is true.
function remote_handle_pinned(t)
    local R = remote_state()
    local a = R.pending_action
    if not a or not PIN_BREAK_CMDS[a.cmd] then return nil end
    R.pending_action = nil
    return exec_action(R, a, t or now())
end

-- Handle a pending action when player_busy() triggers. Returns true ONLY when an explicit
-- force=true overrides 'the view was moved by hand'; never fights pause/menu/selections.
function remote_on_busy(busy, t)
    local R = remote_state()
    local a = R.pending_action
    if not a then return false end
    if a.force == true and busy == 'the view was moved by hand' then return true end
    if not a._auto then ack_remote(R, a._seq, 'deferred_busy', busy) end
    R.pending_action = nil
    return false
end

-- Phase 1 entry from step(): runs on EVERY 1 Hz tick so set_mode("off") never bricks the timer.
function remote_step_begin(base_mode)
    local t = now()
    remote_poll_phase1(t)
    remote_run_policy_action(t)
    local R = remote_state()
    if R.pace then CAM.pace = R.pace end
    local mode = R.mode or base_mode
    CAM.mode = mode
    if mode == 'off' then
        close_shot('remote: off')
        CAM.set, CAM.why = nil, 'remote: off'
        return mode, 'remote_off'
    end
    if CAM.pinned then
        local r_pin = remote_handle_pinned(t)
        if r_pin == 'remote_off' then return 'off', 'remote_off' end
        if CAM.pinned then
            CAM.why = 'staying here (' .. KEYS.stay .. ' to let go)'
            return mode, 'pinned'
        end
    end
    return mode, nil
end

function remote_pre_hold()
    local a = (CAM.remote or {}).pending_action
    if a and (a.force == true or a.cmd == 'next_shot' or a.cmd == 'unlock') then
        CAM.hold_until, CAM.hands_until = 0, 0
    end
end

-- Phase 2 execution: runs when DF is unpaused, default screen, no selection, and not held.
function remote_execute_phase2(t)
    local R = remote_state()
    local a = R.pending_action
    if not a then return nil end
    R.pending_action = nil
    local r = exec_action(R, a, t or now())
    if r == 'remote' or r == 'remote_off' then return r end
    return nil
end

-- Cross-fort choreography helpers ----------------------------------------------

function remote_dwell_mult(spot)
    if spot and spot.kind == 'fight' then return 1.0 end
    local role = (CAM.remote or {}).role
    if role == 'background' then return 1.8 end
    if role == 'grid' then return 1.25 end
    return 1.0
end

function remote_allow_follow(cur)
    if not cur then return false end
    local role = (CAM.remote or {}).role
    if role == 'background' and cur.kind == 'life' then return false end
    return true
end

function remote_prefer_tour()
    local role = (CAM.remote or {}).role
    if role ~= 'background' then return false end
    local T = taste()
    if not (T and T.tour_share) then return false end
    local ok, share = pcall(T.tour_share, CAM)
    return ok and type(share) == 'number' and share < 0.60
end

function remote_stagger_blocks(cur, top)
    local R = CAM.remote
    if not (R and cur) then return false end
    if CAM.skip or (CAM.since and CAM.since < 0) or (top and (top.prio or 0) >= URGENT_PRIO) then return false end
    local win = tonumber(R.cut_window_s)
    local off = tonumber(R.cut_phase_offset_s)
    if not win and R.role == 'versus' and off then win = 16 end
    if not (win and win >= 10 and off) then return false end
    local t = now()
    local age = t - (CAM.since or t)
    if age >= dwell_of(cur) + win then return false end
    local delta = ((t % win) - off) % win
    return delta >= 5
end

function remote_tour_penalty(stop)
    local keys = (CAM.remote or {}).avoid_tour_keys
    if not (keys and stop and stop.key) then return 0 end
    local k = tostring(stop.key)
    local kl = k:lower()
    for _, pat in ipairs(keys) do
        local p = tostring(pat)
        if k:sub(1, #p) == p or kl:sub(1, #p) == p:lower() then return -REMOTE_AVOID_PENALTY end
    end
    return 0
end

function remote_hold_blocks(cur, top)
    local R = CAM.remote
    if not (R and cur and cur.kind == 'remote') then return false end
    if CAM.skip or (CAM.since and CAM.since < 0) then return false end
    if not (R.hold_until and now() < R.hold_until) then return false end
    if top and (top.prio or 0) >= URGENT_PRIO and not CAM.pinned then return false end
    return true
end

-- O(1) single-unit hero card (~220 bytes, <0.15 ms) ----------------------------

local function stress_label(v)
    if type(v) == 'string' then return v end
    if type(v) ~= 'number' then return nil end
    if v <= -50000 then return 'ecstatic'
    elseif v < 0 then return 'happy'
    elseif v < 25000 then return 'content'
    elseif v < 100000 then return 'stressed'
    elseif v < 250000 then return 'unhappy'
    else return 'miserable' end
end

local function title_words(s)
    return (tostring(s):lower():gsub('_', ' '):gsub('(%a)([%w\']*)', function(a, b) return a:upper() .. b end))
end

function hero_card_of(unit_id)
    local uid = math.tointeger(tonumber(unit_id))
    if not uid then return nil end
    local ok, card = pcall(function()
        local u = df.unit.find(uid)
        if not u then return nil end
        local prof
        pcall(function()
            local s = dfhack.units.getProfessionName and dfhack.units.getProfessionName(u)
            if type(s) == 'string' and s ~= '' then prof = dfhack.df2utf(s) end
        end)
        local age
        pcall(function()
            local cy, by = df.global.cur_year, u.birth_year
            if type(cy) == 'number' and type(by) == 'number' and by >= 0 and cy >= by then age = cy - by end
        end)
        local stress
        pcall(function()
            local soul = u.status and u.status.current_soul
            local pers = soul and soul.personality
            if pers and pers.stress ~= nil then stress = stress_label(pers.stress) end
        end)
        local noble
        pcall(function()
            local list = {}
            for _, p in ipairs(dfhack.units.getNoblePositions and dfhack.units.getNoblePositions(u) or {}) do
                local n = p.position and p.position.name and dfhack.df2utf(p.position.name[0])
                if n and n ~= '' and #list < 2 then table.insert(list, n) end
            end
            if #list > 0 then noble = list end
        end)
        local squad
        pcall(function()
            local sid = u.military and u.military.squad_id
            if type(sid) == 'number' and sid >= 0 and df.squad and df.squad.find then
                local sq = df.squad.find(sid)
                if sq then
                    if type(sq.alias) == 'string' and sq.alias ~= '' then
                        squad = dfhack.df2utf(sq.alias)
                    elseif sq.name then
                        local T = dfhack.translation or {}
                        local f = T.translateName or dfhack.TranslateName
                        if f then squad = dfhack.df2utf(f(sq.name, true)) end
                    end
                end
            end
        end)
        local kills
        pcall(function()
            local n = dfhack.units.getKillCount and dfhack.units.getKillCount(u)
            if type(n) == 'number' then kills = n end
        end)
        local top_skill
        pcall(function()
            local soul = u.status and u.status.current_soul
            local skills = soul and soul.skills
            local best_id, best_r
            if skills then
                for _, sk in ipairs(skills) do
                    local r = tonumber(sk.rating) or 0
                    if not best_r or r > best_r then best_id, best_r = sk.id, r end
                end
            end
            if best_id ~= nil and best_r and best_r > 0 then
                local attrs = df.job_skill and df.job_skill.attrs and df.job_skill.attrs[best_id]
                local sn = (attrs and attrs.caption_noun and attrs.caption_noun ~= '' and attrs.caption_noun)
                    or (df.job_skill and df.job_skill[best_id] and title_words(df.job_skill[best_id]))
                if sn then top_skill = ('%s (%d)'):format(sn, best_r) end
            end
        end)
        local dream
        pcall(function()
            local soul = u.status and u.status.current_soul
            local dreams = soul and soul.personality and soul.personality.dreams
            if dreams then
                for _, dr in ipairs(dreams) do
                    local gt = df.goal_type and df.goal_type[dr.type]
                    if type(gt) == 'string' and gt ~= '' then dream = title_words(gt) break end
                end
            end
        end)
        local district
        pcall(function()
            local p = pos_of(u)
            if p and p.z then district = district_of(p.z) end
        end)
        return {
            id = uid,
            name = short_name(u),
            prof = prof,
            age = age,
            stress = stress,
            noble = noble,
            squad = squad,
            kills = kills,
            top_skill = top_skill,
            dream = dream,
            district = district,
            made = (CAM.made or {})[tostring(uid)],
            slew = (CAM.slew or {})[tostring(uid)],
        }
    end)
    return ok and card or nil
end

-- Rich camera_shots telemetry --------------------------------------------------

function remote_shots()
    local h = CAM.shot
    local R = remote_state()
    local t = now()
    local hold_left = (R.hold_until and R.hold_until > t) and (R.hold_until - t) or 0
    local out = {
        run = CAM.run, seq = CAM.seq, director = v2(), mode = CAM.mode,
        queued = #CAM.queue, shots = CAM.log,
        cmd_proto = 1,
        cmd_session = R.session,
        cmd_ack_seq = R.ack_seq or 0,
        cmd_ack_status = R.ack_status or 'idle',
        cmd_ack_msg = R.ack_msg,
        role = R.role or 'auto',
        locked = CAM.pinned == true,
        pace_eff = CAM.pace,
        overlay_caption = R.overlay_caption ~= false,
        overlay_status = R.overlay_status ~= false,
        remote_hold_left = hold_left,
        tripod = (h and h.tripod) or CAM.tripod,
        tripod_stamp = (h and h.tripod_stamp) or CAM.tripod_stamp,
        now = h and {
            what = h.what, sub = h.sub, kind = h.kind, cat = h.cat, prio = h.prio,
            why = h.why, secs = t - h.t, unit = h.unit, x = h.x, y = h.y, z = h.z,
            tripod = h.tripod, tripod_stamp = h.tripod_stamp,
            hero_card = h.unit and hero_card_of(h.unit) or nil,
        } or nil,
    }
    return out
end
