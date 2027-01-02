-- ai-camera-cinema: visual-activity scoring, zoom-free smart framing, the
-- Foreshadowing Lens, the Monumental Tripod, and bounded 6-hour table pruning.
--
-- (v4) A part of ai-camera, loaded into ai-camera's environment via PARTS.
-- Strictly read-only on fort simulation; all DF/DFHack queries are pcall-guarded.

if not CAMERA_PART_LOCALS then qerror('ai-camera-cinema is a part of ai-camera; run ai-camera') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-camera-cinema'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local U = CAMERA_PART_LOCALS.U
local now = CAMERA_PART_LOCALS.now
local name_of = CAMERA_PART_LOCALS.name_of
local short_name = CAMERA_PART_LOCALS.short_name
local v2 = CAMERA_PART_LOCALS.v2
local taste = CAMERA_PART_LOCALS.taste
local HELP = CAMERA_PART_LOCALS.HELP
local pos_of = CAMERA_PART_LOCALS.pos_of
local elev_offset = CAMERA_PART_LOCALS.elev_offset
local put_kept = CAMERA_PART_LOCALS.put_kept

-- Visual-Activity Scoring -------------------------------------------------------

VIEW_RX, VIEW_RY = 14, 9
FORESHADOW_POLL_S = 3
FORESHADOW_CD_S = 45
FORESHADOW_MAX = 16
PRUNE_POLL_S = 600
PRUNE_AGE_S = 7200

DEAD_JOBS = {
    Sleep = true, Rest = true, Eat = true, Drink = true, CleanSelf = true,
    ManageWorkOrders = true, UpdateStockpileRecords = true,
}

VIVID_JOBS = {
    Dig = 5, DigChannel = 6, FellTree = 4, ConstructBuilding = 5,
    MakeWeapon = 5, MakeArmor = 5, SmeltOre = 5, ConstructStatue = 5,
    DetailWall = 4, DetailFloor = 4, EngraveSlab = 5,
    Surgery = 6, RecoverWounded = 6, PlaceItemInTomb = 5,
    PullLever = 4, PutItemOnDisplay = 5, TrainAnimal = 4,
}

local OPEN_SHAPES = {
    FLOOR = true, RAMP = true, RAMP_TOP = true, STAIR_UP = true,
    STAIR_DOWN = true, STAIR_UPDOWN = true, BROOK_TOP = true,
    SHRUB = true, SAPLING = true, PEBBLES = true, BOULDER = true, EMPTY = true,
}

-- Verify whether a DF job is actively being worked (handles real DF jobs + test stubs).
local function job_is_working(j)
    local ok, w = pcall(function()
        if type(j) == 'table' or type(j) == 'userdata' then
            if j.flags ~= nil then return j.flags.working == true end
        end
        return true   -- legacy bare stub (e.g. jobs = vec({1}))
    end)
    return ok and w == true
end

-- Single-pass O(C) citizen snapshot, indexed by z-level.
function build_activity_snap()
    local by_z, miners_by_z = {}, {}
    local prev = type(CAM.prev_pos) == 'table' and CAM.prev_pos or {}
    local next_pos = {}
    pcall(function()
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local p = pos_of(u)
            if p then
                local jname, working, has_job_field = nil, false, false
                pcall(function()
                    has_job_field = (u.job ~= nil)
                    local j = u.job and u.job.current_job
                    if j then
                        jname = df.job_type and df.job_type[j.job_type] or nil
                        working = job_is_working(j)
                    end
                end)
                local social = false
                pcall(function() social = u.social_activities ~= nil and #u.social_activities > 0 end)
                local lp = prev[u.id]
                local moving = lp ~= nil and (lp.x ~= p.x or lp.y ~= p.y or lp.z ~= p.z)
                next_pos[u.id] = p
                local dead = DEAD_JOBS[jname or ''] == true
                    or (has_job_field and jname == nil and not social and not moving)
                local row = {
                    x = p.x, y = p.y, z = p.z, id = u.id,
                    job = jname, working = working,
                    vivid = VIVID_JOBS[jname or ''] or 0,
                    dead = dead, moving = moving, social = social,
                }
                by_z[p.z] = by_z[p.z] or {}
                table.insert(by_z[p.z], row)
                if jname == 'Dig' or jname == 'DigChannel' then
                    miners_by_z[p.z] = miners_by_z[p.z] or {}
                    table.insert(miners_by_z[p.z], row)
                end
            end
        end
    end)
    CAM.prev_pos = next_pos
    return {by_z = by_z, miners_by_z = miners_by_z}
end

-- Fixed 9-point tile stencil: rejects unrevealed/solid rock, rewards visible water/magma.
function stencil_probe(cx, cy, z)
    if not (dfhack.maps and dfhack.maps.getTileSize and dfhack.maps.getTileFlags) then
        return 1.0, 0, 0   -- headless stub without map API: pass-through
    end
    local oks, sx, sy, sz = pcall(dfhack.maps.getTileSize)
    if not (oks and sx and sy and sz) then return 1.0, 0, 0 end
    if z < 0 or z >= sz then return 0, 0, 0 end
    local open, fluid, magma = 0, 0, 0
    for dx = -6, 6, 6 do
        for dy = -4, 4, 4 do
            local x, y = cx + dx, cy + dy
            if x >= 1 and x < sx - 1 and y >= 1 and y < sy - 1 then
                local okf, fl = pcall(dfhack.maps.getTileFlags, x, y, z)
                if okf and fl and not fl.hidden then
                    local okt, tt = pcall(dfhack.maps.getTileType, x, y, z)
                    local sh = nil
                    if okt and tt and df.tiletype and df.tiletype.attrs and df.tiletype.attrs[tt] then
                        sh = df.tiletype_shape and df.tiletype_shape[df.tiletype.attrs[tt].shape]
                    end
                    if sh == nil or OPEN_SHAPES[sh] then open = open + 1 end
                    if (fl.flow_size or 0) > 0 then
                        if fl.liquid_type then magma = magma + 1 else fluid = fluid + 1 end
                    end
                end
            end
        end
    end
    return open / 9.0, fluid, magma
end

-- Verify workshop has an actively worked job (not just queued/waiting jobs).
function cinema_busy_of(s, cits)
    local n, at = 0, nil
    for _, c in ipairs(cits or {}) do
        if c.z == s.z and c.x >= s.x1 - 3 and c.x <= s.x2 + 3 and c.y >= s.y1 - 3 and c.y <= s.y2 + 3 then
            n = n + 1
        end
    end
    local working = false
    for _, id in ipairs(s.bids or {}) do
        local ok, b = pcall(function() return df.building.find(id) end)
        if ok and b then
            local okj, nj = pcall(function() return #b.jobs end)
            if okj and nj > 0 then
                for _, j in ipairs(b.jobs) do
                    if job_is_working(j) then
                        working = true
                        at = {x = (b.x1 + b.x2) // 2, y = (b.y1 + b.y2) // 2, z = b.z}
                        break
                    end
                end
                if working then break end
            end
        end
    end
    return n, working, at
end

-- Unified visual-activity score for a candidate stop (transition-only).
function visual_score(spot, snap, role)
    local cx, cy, z = spot.x, spot.y, spot.z
    local reaim = nil
    -- 1. Snap active "being dug" project stops from solid rock center to active miner cluster.
    if spot.project_dig and snap and snap.miners_by_z and snap.miners_by_z[z] then
        local mx, my, mn = 0, 0, 0
        for _, m in ipairs(snap.miners_by_z[z]) do
            if m.x >= (spot.x1 or cx) - 4 and m.x <= (spot.x2 or cx) + 4
                    and m.y >= (spot.y1 or cy) - 4 and m.y <= (spot.y2 or cy) + 4 then
                mx, my, mn = mx + m.x, my + m.y, mn + 1
            end
        end
        if mn > 0 then
            cx, cy = mx // mn, my // mn
            reaim = {x = cx, y = cy, z = z}
        end
    end
    -- 2. 9-point stencil probe: hard reject mostly unrevealed/solid rock.
    local open_ratio, fluid, magma = stencil_probe(cx, cy, z)
    if open_ratio < 0.20 and not spot.allow_rock then
        return -999, 0, nil, false, nil
    end
    -- 3. Citizens actually visible in frame on this z-level.
    local list = snap and snap.by_z and snap.by_z[z] or {}
    local active_n, vivid_sum, social_n, sleeping_n = 0, 0, 0, 0
    local wx, wy, wsum = 0, 0, 0
    for _, c in ipairs(list) do
        if math.abs(c.x - cx) <= VIEW_RX and math.abs(c.y - cy) <= VIEW_RY then
            if c.dead then
                sleeping_n = sleeping_n + 1
            else
                active_n = active_n + 1
                local w = 1 + (c.vivid > 0 and 2 or 0) + (c.working and 2 or 0)
                    + (c.social and 1.5 or 0) + (c.moving and 1 or 0)
                wx, wy, wsum = wx + c.x * w, wy + c.y * w, wsum + w
                vivid_sum = vivid_sum + c.vivid
                if c.social then social_n = social_n + 1 end
            end
        end
    end
    -- 4. Verify workshop truly at work (j.flags.working).
    local _, true_working, work_at = cinema_busy_of(spot, nil)
    -- 5. Hard reject empty static rooms (unless fluids/magma/unveil).
    if active_n == 0 and not true_working and fluid == 0 and magma == 0 and not spot.unveil then
        return -500, 0, reaim, false, nil
    end
    -- 6. Weighted visual score (novelty capped at +5.0 so empty/stale rooms never beat crowds).
    local crowd_pts = math.min(active_n, 10) * (role == 'background' and 2.2 or 1.6)
    local vivid_pts = math.min(vivid_sum, 18) * 0.5
    local social_pts = math.min(social_n, 6) * 1.2
    local work_pts = true_working and 5.0 or 0
    local fluid_pts = math.min(fluid, 4) * 1.0 + math.min(magma, 4) * 2.5
    local open_pts = open_ratio * 3.0
    local unveil_pts = spot.unveil and 12.0 or 0
    local sleep_pen = (active_n == 0 and sleeping_n > 0) and -8.0 or 0
    local seen = CAM.last_seen[spot.key or '']
    local novelty_pts = seen and math.min(5.0, (now() - seen) / 120.0) or 5.0
    local avoid_pen = 0
    if type(remote_tour_penalty) == 'function' then
        avoid_pen = remote_tour_penalty(spot) or 0
    elseif type(CAM.remote) == 'table' and type(CAM.remote.avoid_tour_keys) == 'table'
            and CAM.remote.avoid_tour_keys[spot.key or ''] then
        avoid_pen = -8.0
    end
    local score = crowd_pts + vivid_pts + social_pts + work_pts + fluid_pts
        + open_pts + unveil_pts + novelty_pts + sleep_pen + avoid_pen
    local centroid = wsum > 0 and {x = math.floor(wx / wsum + 0.5), y = math.floor(wy / wsum + 0.5), z = z} or reaim
    return score, active_n, centroid, true_working, work_at
end

-- Tour stop picker driven by visual_score (replaces old empty-friendly scoring).
function cinema_tour_stop()
    if now() - CAM.tour_built > TOUR_REBUILD_S or #CAM.tour == 0 then build_tour() end
    if #CAM.tour == 0 then return nil end
    local snap = build_activity_snap()
    local role = (type(CAM.remote) == 'table' and CAM.remote.role) or CAM.role or 'hero'
    local T = taste()
    local best, bs
    local fallback, fs
    for i, s in ipairs(CAM.tour) do
        if not CAM.recent[s.key] and not (T and T.too_often(CAM, {label = s.label, kind = 'tour'})) then
            local sc, active_n, centroid, true_working, work_at = visual_score(s, snap, role)
            if sc > -400 then
                local tx = (work_at and work_at.x) or (centroid and centroid.x) or s.x
                local ty = (work_at and work_at.y) or (centroid and centroid.y) or s.y
                local tz = (work_at and work_at.z) or s.z
                local adj = sc - i * 0.001
                if not bs or adj > bs then
                    bs = adj
                    best = {
                        x = tx, y = ty, z = tz, prio = 10, kind = 'tour',
                        key = s.key, cat = 'tour', label = s.label,
                        sub = (active_n > 0 and ('%d %s here'):format(active_n, active_n == 1 and 'dwarf' or 'dwarves'))
                            or (true_working and 'at work') or nil,
                    }
                end
            elseif sc > -900 then
                -- Empty but open (non-rock) stop kept only as fallback when NO active stop is available.
                local seen = CAM.last_seen[s.key]
                local fscore = (seen and math.min(5.0, (now() - seen) / 120.0) or 5.0)
                    + (s.always and 1.0 or 0) - i * 0.001
                if not fs or fscore > fs then
                    fs = fscore
                    fallback = {x = s.x, y = s.y, z = s.z, prio = 10, kind = 'tour',
                                key = s.key, cat = 'tour', label = s.label}
                end
            end
        end
    end
    if best then return best end
    if T then
        local who = CAM.mode == 'on' and (T.life(CAM, HELP) or T.anyone(CAM, HELP))
        if who then return who end
    end
    if fallback then return fallback end
    if T then
        local longest
        for _, s in ipairs(CAM.tour) do
            if not longest or (CAM.last_seen[s.key] or 0) < (CAM.last_seen[longest.key] or 0) then
                longest = {x = s.x, y = s.y, z = s.z, prio = 10, kind = 'tour', key = s.key, cat = 'tour', label = s.label}
            end
        end
        return longest
    end
    if next(CAM.recent) ~= nil then
        CAM.recent = {}
        return cinema_tour_stop()
    end
    return nil
end

-- Zoom-Free Smart Framing -------------------------------------------------------

local OVERLAY_MOD, OVERLAY_AT = nil, 0
local function overlay_is_hidden()
    if type(CAM.remote) == 'table' and CAM.remote.overlay_status ~= nil then
        return CAM.remote.overlay_status == false or CAM.remote.overlay_status == 'hidden'
    end
    if CAM.broadcast_clean == true then return true end
    if not OVERLAY_MOD or now() - OVERLAY_AT >= 10 then
        OVERLAY_AT = now()
        local ok, m = pcall(reqscript, 'ai-overlay')
        OVERLAY_MOD = ok and type(m) == 'table' and m or nil
    end
    if OVERLAY_MOD and type(OVERLAY_MOD.effective_overlay_hidden) == 'function' then
        local ok, h = pcall(OVERLAY_MOD.effective_overlay_hidden)
        if ok and type(h) == 'boolean' then return h end
    end
    local okS, S = pcall(reqscript, 'ai-overseer-settings')
    if okS and S and type(S.load_settings) == 'function' then
        local ok, s = pcall(S.load_settings)
        if ok and type(s) == 'table' then return s.overlay_mode == 'hidden' end
    end
    return false
end

function viewport_tiles()
    local ok, dims = pcall(function() return dfhack.gui.getDwarfmodeViewDims() end)
    if ok and dims and dims.map_x2 and dims.map_x1 and dims.map_y2 and dims.map_y1 then
        local dw = dims.map_x2 - dims.map_x1 + 1
        local dh = dims.map_y2 - dims.map_y1 + 1
        if dw >= 12 and dw <= 300 and dh >= 10 and dh <= 200 then return dw, dh, true end
    end
    local ok2, gw, gh = pcall(function() return df.global.gps.dimx, df.global.gps.dimy end)
    if ok2 and type(gw) == 'number' and type(gh) == 'number' and gw >= 20 and gh >= 15 then
        return math.max(16, gw - 6), math.max(12, gh - 8), true
    end
    return 48, 30, false
end

-- HUD-chrome safe-zone offset + anti-black-margin clamping (never touches zoom).
function smart_centre_offset(x, y, z, opts)
    if opts and opts.exact_frame then return x, y, z end
    local w, h, has_vp = viewport_tiles()
    if not has_vp then return x, y, z end
    local hidden = overlay_is_hidden()
    local off_x = hidden and -2 or -6
    local off_y = hidden and 1 or 3
    local fx, fy = x + off_x, y + off_y
    if dfhack.maps and dfhack.maps.getTileSize then
        local ok, sx, sy = pcall(dfhack.maps.getTileSize)
        if ok and type(sx) == 'number' and type(sy) == 'number' and sx > 0 and sy > 0 then
            if sx > w + 2 then
                local lo, hi = w // 2 + 1, sx - w // 2 - 2
                if lo <= hi then fx = math.max(lo, math.min(hi, fx)) end
            else
                fx = math.max(0, math.min(sx - 1, fx))
            end
            if sy > h + 2 then
                local lo, hi = h // 2 + 1, sy - h // 2 - 2
                if lo <= hi then fy = math.max(lo, math.min(hi, fy)) end
            else
                fy = math.max(0, math.min(sy - 1, fy))
            end
        end
    end
    return fx, fy, z
end

-- Midpoint between threat and nearest fighting citizens (clamped to keep both in frame).
function fight_cluster_frame(best_p, cits)
    local w, _, has_vp = viewport_tiles()
    if not has_vp or not best_p or not cits then return best_p.x, best_p.y end
    local near = {}
    for _, c in ipairs(cits) do
        if math.abs(c.z - best_p.z) <= 2 then
            local d = math.max(math.abs(c.x - best_p.x), math.abs(c.y - best_p.y))
            if d <= FIGHT_RANGE then table.insert(near, {x = c.x, y = c.y, d = d}) end
        end
    end
    if #near == 0 then return best_p.x, best_p.y end
    table.sort(near, function(a, b) return a.d < b.d end)
    local sx, sy, n = 0, 0, math.min(#near, 6)
    for i = 1, n do sx, sy = sx + near[i].x, sy + near[i].y end
    local cx, cy = sx / n, sy / n
    local mx = math.floor((best_p.x + cx) / 2 + 0.5)
    local my = math.floor((best_p.y + cy) / 2 + 0.5)
    local lim = math.min(w // 3, 12)
    mx = math.max(best_p.x - lim, math.min(best_p.x + lim, mx))
    my = math.max(best_p.y - lim, math.min(best_p.y + lim, my))
    return mx, my
end

-- The Foreshadowing Lens (4 anticipatory detectors, <0.12 ms every 3s) ----------

local ESC_CDS = {45, 120, 300}

local function fs_state()
    if type(CAM.foreshadow) ~= 'table' then
        CAM.foreshadow = {cd = {}, prev_d = {}, gate_esc = {}, gate_last = {}}
    end
    local f = CAM.foreshadow
    f.cd = f.cd or {}
    f.prev_d = f.prev_d or {}
    f.gate_esc = f.gate_esc or {}
    f.gate_last = f.gate_last or {}
    return f
end

-- Strictly fog-of-war gated & bounded to FORESHADOW_MAX entries.
function can_foreshadow(key, x, y, z, cd_s)
    local t, f = now(), fs_state()
    if (f.cd[key] or 0) > t then return false end
    local ok, fl = pcall(dfhack.maps.getTileFlags, x, y, z)
    if not (ok and fl and not fl.hidden) then return false end
    f.cd[key] = t + (cd_s or FORESHADOW_CD_S)
    local n, oldest_k, oldest_t = 0, nil, math.huge
    for k, exp in pairs(f.cd) do
        n = n + 1
        if exp < oldest_t then oldest_k, oldest_t = k, exp end
    end
    if n > FORESHADOW_MAX and oldest_k then f.cd[oldest_k] = nil end
    return true
end

local function path_dest(u)
    local ok, x, y, z = pcall(function()
        local d = u.path and u.path.dest
        if d and d.x and d.x >= 0 and d.y >= 0 then return d.x, d.y, d.z end
    end)
    if ok and x then return {x = x, y = y, z = z} end
    return nil
end

local function unit_race_word(u)
    local ok, s = pcall(function()
        local cr = df.global.world.raws.creatures.all[u.race]
        local nm = cr and (cr.name[1] or cr.name[0])
        return nm and nm ~= '' and dfhack.df2utf(nm) or nil
    end)
    return ok and s or 'invaders'
end

local GATE_WHITELIST_TYPES = {Bridge = true, Floodgate = true, Hatch = true}
local GATE_NAME_WORDS = {'gate', 'bridge', 'drawbridge', 'cistern', 'moat', 'magma', 'flood', 'water', 'reservoir', 'hatch', 'ai '}

local function is_whitelisted_mech_target(b, entrances)
    local okT, bt = pcall(function() return df.building_type[b:getType()] end)
    if not (okT and GATE_WHITELIST_TYPES[bt]) then return false, nil end
    -- 1. Check ai-gates entrances proximity or recorded bridge/door IDs.
    for _, e in ipairs(entrances or {}) do
        if e.bridge_id == b.id or e.gate_id == b.id then return true, bt end
        if e.x and e.z == b.z and math.max(math.abs(e.x - b.x1), math.abs(e.y - b.y1)) <= 8 then
            return true, bt
        end
    end
    -- 2. Check ai-waterworks report gates if present.
    local okW, ww = pcall(function() return reqscript('ai-waterworks').report() end)
    if okW and type(ww) == 'table' and type(ww.works) == 'table' then
        local zoff = elev_offset()
        for _, wk in pairs(ww.works) do
            local g = wk.gate_at
            local gz = g and (g.z or (g.e and g.e - zoff))
            if g and gz == b.z and math.abs((g.x or -999) - b.x1) <= 3 and math.abs((g.y or -999) - b.y1) <= 3 then
                return true, bt
            end
        end
    end
    -- 3. Whitelisted name keywords (gate/cistern/waterwork).
    local okN, nm = pcall(function() return tostring(b.name or ''):lower() end)
    if okN and nm ~= '' then
        for _, w in ipairs(GATE_NAME_WORDS) do
            if nm:find(w, 1, true) then return true, bt end
        end
    end
    return false, nil
end

local function linked_targets_of_lever(lever)
    local out = {}
    local seen = {}
    local function add_bldg(bid)
        if type(bid) == 'number' and bid >= 0 and bid ~= lever.id and not seen[bid] then
            seen[bid] = true
            local ok, tb = pcall(df.building.find, bid)
            if ok and tb then table.insert(out, tb) end
        end
    end
    pcall(function()
        if lever.target_buildings then
            for _, tb in ipairs(lever.target_buildings) do
                if type(tb) == 'number' then add_bldg(tb) elseif type(tb) == 'table' and tb.id then add_bldg(tb.id) end
            end
        end
        if lever.linked_mechanisms then
            for _, mech in ipairs(lever.linked_mechanisms) do
                if mech and mech.general_refs then
                    for _, ref in ipairs(mech.general_refs) do
                        if ref and ref.building_id then add_bldg(ref.building_id) end
                    end
                end
            end
        end
        if lever.general_refs then
            for _, ref in ipairs(lever.general_refs) do
                if ref and ref.building_id then add_bldg(ref.building_id) end
            end
        end
    end)
    return out
end

local function in_grandplan_void(x, y, z)
    if not (CAM.gp and (CAM.gp.void_step == 'cutting' or CAM.gp.void_step == 'void' or CAM.gp.void_step == 'cut')) then
        return false
    end
    local st = CAM.gp.stair
    return st ~= nil and math.max(math.abs(x - st.x), math.abs(y - st.y)) <= 12
end

function find_foreshadow()
    if not (dfhack.maps and dfhack.maps.getTileFlags) then return end
    local t, f = now(), fs_state()
    local entrances = {}
    pcall(function()
        local G = reqscript('ai-gates').GATES
        if G and G.entrances then entrances = G.entrances end
    end)

    -- Collect citizens (with jobs) once for Detectors B, C, D.
    local cits, miners, pullers = {}, {}, {}
    pcall(function()
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local p = pos_of(u)
            if p then
                table.insert(cits, {u = u, p = p})
                pcall(function()
                    local j = u.job and u.job.current_job
                    if j and j.pos then
                        local jname = df.job_type and df.job_type[j.job_type]
                        if (jname == 'Dig' or jname == 'DigChannel') and job_is_working(j) and #miners < 12 then
                            table.insert(miners, {u = u, jname = jname, jp = j.pos})
                        elseif jname == 'PullLever' then
                            local near = math.max(math.abs(p.x - j.pos.x), math.abs(p.y - j.pos.y)) <= 4 and p.z == j.pos.z
                            if job_is_working(j) or near then
                                table.insert(pullers, {u = u, jp = j.pos})
                            end
                        end
                    end
                end)
            end
        end
    end)

    -- Collect visible dangers / thieves / turned visitors for Detectors A & D.
    local dangers = {}
    local th_mod = nil
    pcall(function() th_mod = reqscript('ai-threats') end)
    pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not dfhack.units.isHidden(u)
                    and not (u.flags1 and (u.flags1.caged or u.flags1.chained))
                    and not dfhack.units.isCitizen(u, true) then
                local is_d = dfhack.units.isDanger(u)
                local is_t = false
                if not is_d and th_mod and th_mod.is_turned then
                    local ok, r = pcall(th_mod.is_turned, u)
                    is_t = ok and r == true
                end
                local goal = nil
                pcall(function() goal = u.path and df.unit_path_goal and df.unit_path_goal[u.path.goal] end)
                local thief = goal == 'SeekKidnapVictim' or goal == 'ThiefTarget'
                if is_d or is_t or thief then
                    local p = pos_of(u)
                    if p then table.insert(dangers, {u = u, p = p, dest = path_dest(u), thief = thief}) end
                end
            end
        end
    end)

    -- Detector A: Killzone / Gatehouse Interception (prio 88, escalating cooldown 45->120->300s).
    local next_d = {}
    for ei, e in ipairs(entrances) do
        if e and e.x and e.y and e.z then
            local closing, sample_u = 0, nil
            for _, d in ipairs(dangers) do
                if math.abs(d.p.z - e.z) <= 2 then
                    local dist = math.max(math.abs(d.p.x - e.x), math.abs(d.p.y - e.y))
                    local dk = tostring(d.u.id) .. ':' .. tostring(ei)
                    next_d[dk] = dist
                    if dist >= 10 and dist <= 35 then
                        local prev = f.prev_d[dk]
                        local moved_in = prev ~= nil and dist <= prev - 2
                        local dest_in = d.dest ~= nil and math.abs((d.dest.z or e.z) - e.z) <= 2
                            and math.max(math.abs(d.dest.x - e.x), math.abs(d.dest.y - e.y)) <= 12
                        if moved_in or dest_in then
                            closing = closing + 1
                            sample_u = sample_u or d.u
                        end
                    end
                end
            end
            if closing > 0 then
                local last_t = f.gate_last[ei]
                local lvl = f.gate_esc[ei] or 1
                local fought = (CAM.fight_seen or 0) >= (last_t or 1e18) and (CAM.fight_seen or 0) <= (last_t or 0) + 25
                if last_t and fought then
                    lvl = 1
                elseif last_t and t - last_t >= 25 then
                    lvl = math.min(#ESC_CDS, lvl + 1)
                end
                local cd_s = ESC_CDS[lvl]
                if can_foreshadow('fs_gate_' .. ei, e.x, e.y, e.z, cd_s) then
                    f.gate_esc[ei] = lvl
                    f.gate_last[ei] = t
                    add_event({
                        x = e.x, y = e.y, z = e.z, prio = 88, kind = 'event',
                        key = 'fs_gate_' .. ei, cat = 'foreshadow', ttl = 45,
                        label = ('Approaching the killzone: %d %s closing on the main gate'):format(closing, unit_race_word(sample_u)),
                        sub = 'traps and defenders wait ahead',
                    })
                end
            end
        end
    end
    f.prev_d = next_d

    -- Detector B: The Breach Shot (prio 74, <= 60 getTileFlags reads, fog-of-war gated).
    local DIRS = {{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, -1}}
    for _, m in ipairs(miners) do
        local jp = m.jp
        local kind = nil
        if m.jname == 'DigChannel' and in_grandplan_void(jp.x, jp.y, jp.z) then
            kind = 'the central void'
        else
            for _, d in ipairs(DIRS) do
                local okf, fl = pcall(dfhack.maps.getTileFlags, jp.x + d[1], jp.y + d[2], jp.z + d[3])
                if okf and fl and not fl.hidden then
                    if (fl.flow_size or 0) > 0 then
                        kind = fl.liquid_type and 'magma' or 'water'
                        break
                    elseif fl.feature_global == true then
                        kind = 'the cavern'
                        break
                    end
                end
            end
        end
        if kind and can_foreshadow('fs_breach_' .. m.u.id, jp.x, jp.y, jp.z, FORESHADOW_CD_S) then
            add_event({
                x = jp.x, y = jp.y, z = jp.z, prio = 74, kind = 'event',
                key = 'fs_breach_' .. m.u.id, cat = 'foreshadow', ttl = 40,
                label = ('Breach imminent: %s cuts into %s'):format(short_name(m.u), kind),
                sub = 'watching the final pickaxe strike',
            })
            break
        end
    end

    -- Detector C: Lever-Pull Target Snap (prio 72, strictly whitelisted to gate/cistern/waterwork targets).
    if dfhack.buildings and dfhack.buildings.findAtTile then
        for _, pl in ipairs(pullers) do
            local okl, lever = pcall(dfhack.buildings.findAtTile, pl.jp)
            if okl and lever then
                for _, tb in ipairs(linked_targets_of_lever(lever)) do
                    local allowed, bt = is_whitelisted_mech_target(tb, entrances)
                    if allowed and tb.x1 and tb.y1 and tb.z then
                        local tx, ty = (tb.x1 + (tb.x2 or tb.x1)) // 2, (tb.y1 + (tb.y2 or tb.y1)) // 2
                        if can_foreshadow('fs_lever_' .. tostring(tb.id), tx, ty, tb.z, FORESHADOW_CD_S) then
                            local nm = (tb.name and tb.name ~= '') and tostring(tb.name) or bt:lower()
                            local act = bt == 'Floodgate' and 'open or shut' or 'raise or lower'
                            add_event({
                                x = tx, y = ty, z = tb.z, prio = 72, kind = 'event',
                                key = 'fs_lever_' .. tostring(tb.id), cat = 'foreshadow', ttl = 30,
                                label = ('Lever pulled: %s about to %s'):format(nm, act),
                                sub = short_name(pl.u) .. ' pulls the lever',
                            })
                            break
                        end
                    end
                end
            end
        end
    end

    -- Detector D: Trajectory Collision Convergence (prio 82, 16..32 tiles outside FIGHT_RANGE).
    for _, d in ipairs(dangers) do
        if d.dest then
            for _, c in ipairs(cits) do
                if math.abs(c.p.z - d.p.z) <= 1 then
                    local dist = math.max(math.abs(c.p.x - d.p.x), math.abs(c.p.y - d.p.y))
                    if dist >= 16 and dist <= 32 then
                        local dd = math.max(math.abs(d.dest.x - c.p.x), math.abs(d.dest.y - c.p.y))
                        if dd <= 10 and math.abs((d.dest.z or c.p.z) - c.p.z) <= 1 then
                            local mx = (d.p.x + c.p.x) // 2
                            local my = (d.p.y + c.p.y) // 2
                            local mz = c.p.z
                            if can_foreshadow('fs_col_' .. d.u.id, mx, my, mz, FORESHADOW_CD_S) then
                                add_event({
                                    x = mx, y = my, z = mz, prio = 82, kind = 'event',
                                    key = 'fs_col_' .. d.u.id, cat = 'foreshadow', ttl = 35,
                                    label = ('Collision course: %s closing on %s'):format(short_name(d.u), short_name(c.u)),
                                    sub = d.thief and 'an intruder stalks the corridors' or 'paths about to cross',
                                })
                                return
                            end
                        end
                    end
                end
            end
        end
    end
end

-- The Monumental Tripod (2 immutable anchors, seasonal O(1) establishing beats) -

local SEASONS = {'Spring', 'Summer', 'Autumn', 'Winter'}

local function game_day()
    local ok, tk = pcall(function() return df.global.cur_year_tick end)
    return ok and tonumber(tk) and (tk // 1200) or 0
end

function find_tripod_beats()
    local ok, yr, tk = pcall(function() return df.global.cur_year, df.global.cur_year_tick end)
    if not (ok and yr and tk) then return end
    local s_idx = (tk // 100800) % 4 + 1
    local stamp = tostring(yr) .. ':' .. tostring(s_idx)
    CAM.tripods = type(CAM.tripods) == 'table' and CAM.tripods or {anchors = {}, last_stamp = nil}
    CAM.tripods.anchors = CAM.tripods.anchors or {}
    local locked_new = false

    -- Anchor 1: Primary Gatehouse (immutable once locked).
    if not CAM.tripods.anchors.gate then
        pcall(function()
            local e = reqscript('ai-gates').GATES.entrances[1]
            if e and e.x and e.y and e.z then
                CAM.tripods.anchors.gate = {x = e.x, y = e.y, z = e.z, label = 'The Gatehouse'}
                locked_new = true
            end
        end)
    end

    -- Anchor 2: Grandplan Heart (deferred until gp.genes ~= nil OR day >= 45 with step == 'none').
    if not CAM.tripods.anchors.heart then
        pcall(function()
            local B = reqscript('ai-builder')
            local gp = B and B.grand_report and B.grand_report() or nil
            if type(gp) == 'table' and gp.genes and gp.stair and gp.elevation_top then
                local cz = gp.elevation_top - elev_offset()
                for _, lv in ipairs(gp.levels or {}) do
                    if lv.family == 'commons' and lv.elevation then
                        cz = lv.elevation - elev_offset()
                        break
                    end
                end
                local shape = gp.genes.heart_shape and (gp.genes.heart_shape .. ' ') or ''
                local nm = ('The %s%s'):format(shape, gp.genes.heart or 'Heart')
                local hx = gp.stair.x + (gp.heart_dx or 0)
                local hy = gp.stair.y + (gp.heart_dy or 0)
                CAM.tripods.anchors.heart = {x = hx, y = hy, z = cz, label = nm}
                locked_new = true
            elseif type(gp) == 'table' and gp.step == 'none' and game_day() >= 45 then
                -- Fallback after Day 45 when grandplan declined (e.g. War-hold rock fallback).
                if #(CAM.tour or {}) == 0 then pcall(build_tour) end
                for _, s in ipairs(CAM.tour or {}) do
                    if tostring(s.key):sub(1, 4) == 'zone' and (s.label:lower():find('dining', 1, true) or s.label:lower():find('meeting', 1, true)) then
                        CAM.tripods.anchors.heart = {x = s.x, y = s.y, z = s.z, label = 'The Great Hall'}
                        locked_new = true
                        break
                    end
                end
            end
        end)
    end

    if locked_new and put_kept then pcall(put_kept) end

    -- Skip initial load tick; fire once per season turn.
    if CAM.tripods.last_stamp == nil then
        CAM.tripods.last_stamp = stamp
        return
    end
    if CAM.tripods.last_stamp == stamp then return end
    CAM.tripods.last_stamp = stamp

    local season_lbl = (SEASONS[s_idx] or 'Season') .. ' ' .. tostring(yr)
    for id, a in pairs(CAM.tripods.anchors) do
        add_event({
            x = a.x, y = a.y, z = a.z, prio = 54, kind = 'event',
            key = 'tripod_' .. id .. '_' .. stamp, cat = 'tripod',
            tripod = id, tripod_stamp = stamp, exact_frame = true, allow_rock = true,
            label = ('%s — %s'):format(a.label, season_lbl),
            sub = 'seasonal architectural check-in',
            ttl = 240,
        })
    end
end

-- Fight Aftermath hook (3-beat Siege arc Beat 3) --------------------------------

function cinema_fight_aftermath()
    local T = taste()
    if T and type(T.aftermath) == 'function' then
        pcall(T.aftermath, CAM, HELP)
    end
end

-- Bounded 6-Hour Session Table Pruning (every 10 minutes) -----------------------

local function cap_table(tbl, limit)
    if type(tbl) ~= 'table' then return end
    local n = 0
    for _ in pairs(tbl) do n = n + 1 end
    if n <= limit then return end
    local drop = n - limit
    for k in pairs(tbl) do
        tbl[k] = nil
        drop = drop - 1
        if drop <= 0 then break end
    end
end

function prune_tables()
    local t = now()
    -- 1. CAM.seen_act: retain only currently active DF activities.
    if type(CAM.seen_act) == 'table' then
        local live = {}
        local ok = pcall(function()
            for _, act in ipairs(df.global.world.activities.all) do live[act.id] = true end
        end)
        if ok then
            for id in pairs(CAM.seen_act) do if not live[id] then CAM.seen_act[id] = nil end end
        else
            cap_table(CAM.seen_act, 100)
        end
    end
    -- 2. CAM.last_seen: evict entries older than 2 hours.
    if type(CAM.last_seen) == 'table' then
        for k, ts in pairs(CAM.last_seen) do
            if type(ts) == 'number' and t - ts > PRUNE_AGE_S then CAM.last_seen[k] = nil end
        end
    end
    -- 3. CAM.legend, CAM.folk, CAM.level_why, CAM.why_said.
    cap_table(CAM.legend, 200)
    cap_table(CAM.folk, 300)
    cap_table(CAM.level_why, 40)
    cap_table(CAM.why_said, 40)
    -- 4. CAM.taste subtables.
    if type(CAM.taste) == 'table' then
        if type(CAM.taste.person) == 'table' then
            for k, ts in pairs(CAM.taste.person) do
                if type(ts) == 'number' and t - ts > PRUNE_AGE_S then CAM.taste.person[k] = nil end
            end
        end
        cap_table(CAM.taste.tales, 100)
        if type(CAM.taste.watch_art) == 'table' then
            for k, w in pairs(CAM.taste.watch_art) do
                if type(w) ~= 'table' or t - (w.at or 0) > 900 then CAM.taste.watch_art[k] = nil end
            end
            cap_table(CAM.taste.watch_art, 8)
        end
    end
    -- 5. CAM.foreshadow.cd bounded to FORESHADOW_MAX.
    if type(CAM.foreshadow) == 'table' and type(CAM.foreshadow.cd) == 'table' then
        for k, exp in pairs(CAM.foreshadow.cd) do
            if type(exp) == 'number' and exp <= t then CAM.foreshadow.cd[k] = nil end
        end
        cap_table(CAM.foreshadow.cd, FORESHADOW_MAX)
    end
end
