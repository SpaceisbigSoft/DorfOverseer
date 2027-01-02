"""Wave B1 tests: Fort Camera Man Cinematography, Foreshadowing Lens, Monumental Tripod,
Visual-Activity Scoring, Smart Framing, Story Arcs & Clean Broadcast Overlay.

    python tests/test_camera_v4_cinema.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import RESULTS, finish, need_lua, test  # noqa: E402
need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

import test_camera as base  # noqa: E402
RESULTS.clear()


EXTEND = r"""
local env, W, taste_src = ...
local old_req = env.reqscript
W.taste_loads = 0
W.settings = {camera = 'on', camera_pace = 'normal', overlay_mode = 'full', camera_caption_in_game = true}
W.grand = nil
W.waterworks = nil
W.turned = {}
W.tiles = {}          -- "x,y,z" -> {hidden, flow_size, liquid_type, feature_global, shape}
W.default_tile = {hidden = false, flow_size = 0, liquid_type = false, feature_global = false, shape = 1}
W.map_size = {120, 120, 40}
W.view_dims = nil     -- {map_x1, map_x2, map_y1, map_y2}
W.gps = nil           -- {dimx, dimy}
W.squads = {}
W.item_map = {}
W.at_tile = {}
W.overlay_hidden = nil

env.df.tiletype_shape = {[1] = 'FLOOR', [2] = 'WALL', [3] = 'STAIR_UPDOWN'}
env.df.tiletype = {attrs = {[1] = {shape = 1}, [2] = {shape = 2}, [3] = {shape = 3}}}
env.df.job_type = {
    [1] = 'Dig', [2] = 'DigChannel', [3] = 'Sleep', [4] = 'Rest', [5] = 'Eat', [6] = 'Drink',
    [7] = 'MakeWeapon', [8] = 'StoreItemInStockpile', [9] = 'PullLever', [10] = 'RecoverWounded',
    [11] = 'StrangeMoodCrafter', [12] = 'SmeltOre',
}
env.df.unit_path_goal = {[1] = 'None', [2] = 'SeekKidnapVictim', [3] = 'ThiefTarget'}
env.df.building_type = {[1] = 'Civzone', [2] = 'Workshop', [3] = 'FarmPlot', [4] = 'Bridge',
                        [5] = 'Floodgate', [6] = 'Hatch', [7] = 'Trap', [8] = 'DisplayFurniture', [9] = 'Furnace'}
env.df.civzone_type = {[5] = 'MeetingHall', [6] = 'Bedroom', [7] = 'DiningHall'}
env.df.workshop_type = {[0] = 'Masons', [1] = 'Craftsdwarfs', [2] = 'MetalsmithsForge'}
env.df.furnace_type = {[0] = 'MagmaForge'}
env.df.announcement_type = {[1] = 'AMBUSH_THIEF'}
env.df.squad = {find = function(id) return W.squads[id] end}
env.df.item = {find = function(id) return W.item_map[id] end}
env.df.artifact_record = {find = function() return nil end}

W.G.world.status = {reports = W.vecof({})}
W.G.plotinfo.alerts = {civ_alert_idx = 0}

local function tile_at(x, y, z)
    return W.tiles[x .. ',' .. y .. ',' .. z] or W.default_tile
end

env.dfhack.maps = {
    getTileSize = function() return W.map_size[1], W.map_size[2], W.map_size[3] end,
    getTileFlags = function(x, y, z) return tile_at(x, y, z) end,
    getTileType = function(x, y, z) return tile_at(x, y, z).shape or 1 end,
}
env.dfhack.buildings = {
    findAtTile = function(p) return W.at_tile[p.x .. ',' .. p.y .. ',' .. p.z] end,
}
env.dfhack.job = {
    getHolder = function(j) return j and j.holder or nil end,
}
env.dfhack.items.getHolderBuilding = function(it) return it and it.holder_bldg or nil end
env.dfhack.items.getHolderUnit = function(it) return it and it.holder_unit or nil end
env.dfhack.gui.getDwarfmodeViewDims = function()
    if W.view_dims then return W.view_dims end
    error('no dims')
end
env.dfhack.units.getProfessionName = function() return '' end

local T = setmetatable({}, {__index = env})
assert(load(taste_src, 'ai-camera-taste', 't', T))()

env.reqscript = function(n)
    if n == 'ai-camera-taste' then W.taste_loads = W.taste_loads + 1; return T end
    if n == 'ai-overseer-settings' then return {load_settings = function() return W.settings end} end
    if n == 'ai-builder' then
        return {
            load_projects = function() return {list = W.projects} end,
            grand_report = function() return W.grand end,
            elevation_offset = function() return 0 end,
        }
    end
    if n == 'ai-waterworks' then return {report = function() return W.waterworks end} end
    if n == 'ai-threats' then return {is_turned = function(u) return W.turned[u.id] == true end} end
    if n == 'ai-overlay' then
        return {effective_overlay_hidden = function() return W.overlay_hidden end}
    end
    return old_req(n)
end

W.set_tile = function(x, y, z, t) W.tiles[x .. ',' .. y .. ',' .. z] = t end
W.set_gps = function(gx, gy) W.G.gps = gx and {dimx = gx, dimy = gy} or nil end
return T
"""


def fresh_v4(taste=True):
    lua, env, W = base.fresh()
    T = lua.execute(EXTEND, env, W, module_src("ai-camera-taste.lua"))
    env.set_brain(lua.table_from({
        "taste": taste, "director": True,
        "districts": lua.table_from([]), "news": lua.table_from([]),
    }))
    return lua, env, W, T


def add_cit(lua, W, uid, x, y, z, job_id=None, working=True, job_pos=None, social=False, name=None, holder=None):
    j = None
    if job_id is not None:
        j = lua.table_from({
            "job_type": job_id,
            "flags": lua.table_from({"working": working}),
            "pos": lua.table_from({"x": job_pos[0], "y": job_pos[1], "z": job_pos[2]}) if job_pos else lua.table_from({"x": x, "y": y, "z": z}),
            "holder": holder,
        })
    u = W.unit(uid, x, y, z, lua.table_from({"citizen": True, "name": name or f"Urist{uid}"}))
    u.job = lua.table_from({"current_job": j})
    u.social_activities = W.vecof(lua.table_from([1]) if social else lua.table_from([]))
    W.units[uid] = u
    cits = [v for v in W.units.values() if v and v.citizen]
    W.cits = lua.table_from(cits)
    W.set_units()
    return u


def bldg(lua, bid, bt, x1, y1, z, x2=None, y2=None, **kw):
    return lua.table_from({
        "id": bid, "bt": bt, "x1": x1, "x2": x2 if x2 is not None else x1 + 4,
        "y1": y1, "y2": y2 if y2 is not None else y1 + 4, "z": z, **kw,
    })


# 1. Performance bug fixes --------------------------------------------------------

@test("perf bug #1: reqscript('ai-camera-taste') is cached for 10s across repeated tour picks")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    add_cit(lua, W, 100, 12, 12, 5, job_id=7)
    W.set_buildings(lua.table_from([bldg(lua, i, 1, 10 + i * 10, 10, 5, type=5, name=f"Hall {i}") for i in range(1, 15)]))
    env.build_tour()
    before = W.taste_loads
    for _ in range(10):
        env.cinema_tour_stop()
    assert W.taste_loads - before <= 1, (before, W.taste_loads)
    W.T += 11
    env.cinema_tour_stop()
    assert W.taste_loads - before >= 1, (before, W.taste_loads)


@test("perf bug #2 + clean broadcast overlay: 0.5s caption poll, cached module, hidden mode keeps away_watch_start")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    code = r"""
    local src = ...
    local away_calls, cam_reqs, painted = 0, 0, 0
    local settings = {overlay_mode = 'full', camera_caption_in_game = true}
    local cam_state = {mode = 'on', showing = 'Hall', caption = {text = 'Hello', sub = 'sub'}, keys = {skip = 'N', stay = 'L'}}
    local cam_mod = {CAM = {remote = {}, broadcast_clean = nil}, status = function() return cam_state end}

    local function class(parent)
        local c = {}; c.__index = c; c.super = parent
        return setmetatable(c, {__index = parent, __call = function(k, a)
            local o = setmetatable({subviews = {}, frame = {w = 58, h = 17}}, k)
            for n, v in pairs(a or {}) do o[n] = v end
            if k.init then o:init() end
            return o
        end})
    end
    local View = class(nil)
    function View:addviews(l)
        for _, v in ipairs(l) do
            table.insert(self.subviews, v)
            if v.view_id then self.subviews[v.view_id] = v end
            for k, s in pairs(v.subviews or {}) do if type(k) == 'string' then self.subviews[k] = s end end
        end
    end
    function View:setText(t) self.text = t end
    function View:setLabel(t) self.label = t end
    function View:render() painted = painted + 1 end
    function View:onInput() return false end
    function View:getMousePos() return 1, 1 end

    local attrs = {}
    local env = setmetatable({}, {__index = _G})
    env.defclass = function(name, p)
        local c = class(p)
        c.ATTRS = function(t) attrs[c] = t end
        return c
    end
    env.NEWLINE = '\n'
    env.dfhack = {
        utf2df = function(s) return s end,
        pen = {parse = function(t) return t end},
        screen = {getWindowSize = function() return 120, 40 end, paintString = function() painted = painted + 1 end},
    }
    env.require = function(n)
        if n == 'gui' then return {} end
        if n == 'gui.widgets' then return {Panel = class(View), Label = class(View), HotkeyLabel = class(View)} end
        return {OverlayWidget = View}
    end
    env.reqscript = function(n)
        if n == 'ai-status' then
            return {STATUS = {mode = 'Autopilot', acting = 'acting', last = {}, notes = {}, todo = {}, building = {}, pending = {}},
                    DECISIONS = {}, LAST_SEEN = os.time(), is_halted = function() return false end,
                    away_watch_start = function() away_calls = away_calls + 1 end}
        elseif n == 'ai-camera' then
            cam_reqs = cam_reqs + 1
            return cam_mod
        elseif n == 'ai-overseer-settings' then
            return {load_settings = function() return settings end}
        end
    end
    assert(load(src, 'ai-overlay', 't', env))()

    local cap_freq = attrs[env.AICameraCaption].overlay_onupdate_max_freq_seconds
    local stw = env.AIStatusOverlay{}
    local capw = env.AICameraCaption{}
    for _ = 1, 5 do capw:overlay_onupdate() end
    local reqs_after = cam_reqs

    -- Full mode renders caption & status
    painted = 0
    capw:render()
    local full_cap_paints = painted

    -- Hidden via settings: suppresses rendering & mouse capture, keeps away_watch_start!
    settings.overlay_mode = 'hidden'
    local hidden_flag = env.effective_overlay_hidden()
    away_calls, painted = 0, 0
    stw:overlay_onupdate()
    stw:render()
    local hidden_mouse = stw:onInput({_MOUSE_L = true})
    capw:overlay_onupdate()
    capw:render()
    local hidden_paints, hidden_away = painted, away_calls

    -- Compact mode: 26x3 corner pill, caption suppressed
    settings.overlay_mode = 'compact'
    stw:overlay_onupdate()
    local compact_w, compact_h, compact_cap = stw.frame.w, stw.frame.h, env.caption_enabled()

    -- Ephemeral CAM.remote overrides settings
    settings.overlay_mode = 'full'
    cam_mod.CAM.remote.overlay_status = 'hidden'
    cam_mod.CAM.remote.overlay_caption = false
    local rem_hidden, rem_cap = env.effective_overlay_hidden(), env.caption_enabled()

    return cap_freq, reqs_after, full_cap_paints, hidden_flag, hidden_paints, hidden_away, hidden_mouse, compact_w, compact_h, compact_cap, rem_hidden, rem_cap
    """
    r = lua.execute(code, (ROOT / "lua/ai-overlay.lua").read_text(encoding="utf-8"))
    cap_freq, reqs_after, full_cap_paints, hidden_flag, hidden_paints, hidden_away, hidden_mouse, compact_w, compact_h, compact_cap, rem_hidden, rem_cap = r
    assert cap_freq == 0.5, cap_freq
    assert reqs_after == 1, reqs_after
    assert full_cap_paints == 2, full_cap_paints
    assert hidden_flag is True
    assert hidden_paints == 0, hidden_paints
    assert hidden_away == 1, hidden_away
    assert hidden_mouse is False, hidden_mouse
    assert (compact_w, compact_h, compact_cap) == (26, 3, False), (compact_w, compact_h, compact_cap)
    assert rem_hidden is True and rem_cap is False, (rem_hidden, rem_cap)


@test("settings: camera_caption_in_game and overlay_mode defaults and sanitize")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = module_src("ai-overseer-settings.lua")
    code = r"""
    local src = ...
    local env = setmetatable({
        dfhack_flags = {module = true},
        require = function() return {decode = function() return {} end, encode = function() return '{}' end} end,
        dfhack = {getDFPath = function() return '.' end, isMapLoaded = function() return false end,
                  persistent = {getSiteData = function(_, d) return d end, saveSiteData = function() end}},
    }, {__index = _G})
    assert(load(src, 'ai-overseer-settings', 't', env))()
    local d = env.defaults()
    local s1 = env.sanitize({camera_caption_in_game = false, overlay_mode = 'hidden'})
    local s2 = env.sanitize({overlay_mode = 'bogus'})
    return d.camera_caption_in_game, d.overlay_mode, s1.camera_caption_in_game, s1.overlay_mode, s2.overlay_mode
    """
    assert lua.execute(code, src) == (True, "full", False, "hidden", "full")


# 2. Visual-Activity Scoring ------------------------------------------------------

@test("visual scoring: rejects solid rock, empty rooms, DEAD_JOBS; rewards working shop, fluids, active digger snap; caps novelty at +5")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    # Solid rock area at (90, 90, 5)
    for dx in (-6, 0, 6):
        for dy in (-4, 0, 4):
            W.set_tile(90 + dx, 90 + dy, 5, lua.table_from({"hidden": True, "shape": 2}))
    # Magma + water area at (40, 40, 5)
    W.set_tile(40, 40, 5, lua.table_from({"hidden": False, "shape": 1, "flow_size": 5, "liquid_type": True}))
    W.set_tile(46, 40, 5, lua.table_from({"hidden": False, "shape": 1, "flow_size": 4, "liquid_type": False}))

    # Sleeping dwarf at (20, 20, 5) vs active smith at (60, 60, 5) vs active miners at (82, 82, 5)
    add_cit(lua, W, 100, 20, 20, 5, job_id=3)   # Sleep (DEAD_JOBS)
    add_cit(lua, W, 101, 60, 60, 5, job_id=7, working=True)  # MakeWeapon
    add_cit(lua, W, 102, 82, 82, 5, job_id=1, working=True)  # Dig
    add_cit(lua, W, 103, 84, 82, 5, job_id=2, working=True)  # DigChannel

    # Workshop 1: queued job NOT working (working=false); Workshop 2: actively working (working=true)
    w_idle = bldg(lua, 1, 2, 10, 10, 5, st=0, jobs=W.vecof(lua.table_from([lua.table_from({"flags": lua.table_from({"working": False})})])))
    w_busy = bldg(lua, 2, 2, 60, 60, 5, st=1, jobs=W.vecof(lua.table_from([lua.table_from({"flags": lua.table_from({"working": True})})])))
    W.set_buildings(lua.table_from([w_idle, w_busy]))

    snap = env.build_activity_snap()
    sc_rock, _, _, _, _ = env.visual_score(lua.table_from({"x": 90, "y": 90, "z": 5, "key": "rock"}), snap, "hero")
    assert sc_rock == -999, sc_rock

    sc_sleep, an_sleep, _, _, _ = env.visual_score(lua.table_from({"x": 20, "y": 20, "z": 5, "key": "sleep"}), snap, "hero")
    assert sc_sleep == -500 and an_sleep == 0, (sc_sleep, an_sleep)

    sc_idle_w, _, _, tw_idle, _ = env.visual_score(lua.table_from({"x": 12, "y": 12, "z": 5, "key": "widle", "bids": lua.table_from([1])}), snap, "hero")
    assert sc_idle_w == -500 and tw_idle is False, (sc_idle_w, tw_idle)

    sc_busy_w, an_busy, _, tw_busy, _ = env.visual_score(lua.table_from({"x": 62, "y": 62, "z": 5, "key": "wbusy", "bids": lua.table_from([2])}), snap, "hero")
    assert sc_busy_w > 10 and an_busy == 1 and tw_busy is True, (sc_busy_w, an_busy, tw_busy)

    sc_magma, _, _, _, _ = env.visual_score(lua.table_from({"x": 40, "y": 40, "z": 5, "key": "mag"}), snap, "hero")
    assert sc_magma > 5, sc_magma

    # "being dug" project centered in solid rock at (90, 90) snaps to active miners at (83, 82)
    sc_dig, an_dig, cent, _, _ = env.visual_score(
        lua.table_from({"x": 90, "y": 90, "z": 5, "x1": 78, "x2": 95, "y1": 78, "y2": 95, "key": "dig1", "project_dig": True}),
        snap, "hero",
    )
    assert sc_dig > 0 and an_dig == 2 and cent.x == 83 and cent.y == 82, (sc_dig, an_dig, cent)

    # Novelty cap: seen 10 hours ago still caps novelty at +5
    env.CAM.last_seen["wbusy"] = W.T - 36000
    sc_old, _, _, _, _ = env.visual_score(lua.table_from({"x": 62, "y": 62, "z": 5, "key": "wbusy", "bids": lua.table_from([2])}), snap, "hero")
    assert abs(sc_old - sc_busy_w) < 0.01, (sc_old, sc_busy_w)


@test("CAM.recent pollution fix: non-tour shots do not enter or flush tour cooldowns")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    W.set_buildings(lua.table_from([bldg(lua, i, 1, 10 + i * 10, 10, 5, type=5, name=f"Hall {i}") for i in range(1, 7)]))
    env.build_tour()
    env.show(lua.table_from({"x": 20, "y": 10, "z": 5, "kind": "tour", "key": "zone1", "cat": "tour", "label": "Hall 1"}))
    assert env.CAM.recent["zone1"] is True
    for i in range(10):
        env.show(lua.table_from({"x": 20, "y": 10, "z": 5, "kind": "life", "key": f"life{i}", "cat": "life", "label": f"L{i}"}))
        env.show(lua.table_from({"x": 20, "y": 10, "z": 5, "kind": "event", "key": f"ev{i}", "cat": "ev", "label": f"E{i}"}))
    assert env.CAM.recent["zone1"] is True and env.CAM.recent["life0"] is None and env.CAM.recent["ev0"] is None


# 3. Zoom-Free Smart Framing ------------------------------------------------------

@test("zoom-free smart framing: HUD-chrome offset respects overlay_hidden, gps fallback, edge clamp, exact_frame & CAM.set sync")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    # getDwarfmodeViewDims path: 48x30 viewport on 120x120 map
    W.view_dims = lua.table_from({"map_x1": 1, "map_x2": 48, "map_y1": 1, "map_y2": 30})
    W.overlay_hidden = False
    fx, fy, fz = env.smart_centre_offset(60, 60, 5, None)
    assert (fx, fy, fz) == (54, 63, 5), (fx, fy, fz)   # (-6, +3) when overlay visible

    W.overlay_hidden = True
    fx2, fy2, fz2 = env.smart_centre_offset(60, 60, 5, None)
    assert (fx2, fy2, fz2) == (58, 61, 5), (fx2, fy2, fz2)   # (-2, +1) when overlay hidden

    # Exact frame (Monumental Tripod) bypasses offset
    ex, ey, ez = env.smart_centre_offset(60, 60, 5, lua.table_from({"exact_frame": True}))
    assert (ex, ey, ez) == (60, 60, 5), (ex, ey, ez)

    # Anti-black-margin clamping near (2, 2) and (118, 118)
    cx1, cy1, _ = env.smart_centre_offset(2, 2, 5, None)
    cx2, cy2, _ = env.smart_centre_offset(118, 118, 5, None)
    assert cx1 == 25 and cy1 == 16, (cx1, cy1)
    assert cx2 == 94 and cy2 == 103, (cx2, cy2)

    # gps fallback when getDwarfmodeViewDims fails
    W.view_dims = None
    W.set_gps(60, 40)
    w, h, has_vp = env.viewport_tiles()
    assert has_vp is True and w == 54 and h == 32, (w, h, has_vp)

    # CAM.set sync: show() with smart offset must not trigger player_busy()
    env.CAM.mode = "on"
    env.show(lua.table_from({"x": 60, "y": 60, "z": 5, "kind": "event", "key": "k", "cat": "k", "label": "Test"}))
    assert env.player_busy() is None, env.player_busy()

    # Fight cluster centroid framing
    cits = lua.table_from([lua.table_from({"x": 50, "y": 60, "z": 5}), lua.table_from({"x": 52, "y": 60, "z": 5})])
    mx, my = env.fight_cluster_frame(lua.table_from({"x": 60, "y": 60, "z": 5}), cits)
    assert 54 <= mx <= 57 and my == 60, (mx, my)


# 4. The Foreshadowing Lens -------------------------------------------------------

@test("foreshadowing A: killzone interception requires closing + escalates cooldown 45->120->300s")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    W.gate = lua.table_from({"x": 50, "y": 50, "z": 10})
    gob = W.unit(900, 75, 50, 10, lua.table_from({"danger": True, "name": "goblin"}))
    gob.path = lua.table_from({"dest": lua.table_from({"x": 80, "y": 50, "z": 10}), "goal": 1})
    W.units[900] = gob
    W.set_units()

    # First poll: not closing yet (dest away, no prev_d)
    env.find_foreshadow()
    assert len(env.CAM.queue) == 0

    # Moves 3 tiles closer (75 -> 72): triggers Detector A at gate (50, 50, 10) with prio 88!
    gob.pos.x = 72
    W.T += 3
    env.find_foreshadow()
    assert len(env.CAM.queue) == 1 and env.CAM.queue[1].prio == 88 and env.CAM.queue[1].x == 50, env.CAM.queue[1]
    assert env.CAM.foreshadow.cd["fs_gate_1"] == W.T + 45

    # 46s later with NO fight: escalates to 120s cooldown
    env.CAM.queue = lua.table_from([])
    W.T += 46
    gob.pos.x = 69
    env.find_foreshadow()
    assert len(env.CAM.queue) == 1 and env.CAM.foreshadow.cd["fs_gate_1"] == W.T + 120

    # 121s later with NO fight: escalates to 300s cooldown
    env.CAM.queue = lua.table_from([])
    W.T += 121
    gob.pos.x = 66
    env.find_foreshadow()
    assert len(env.CAM.queue) == 1 and env.CAM.foreshadow.cd["fs_gate_1"] == W.T + 300


@test("foreshadowing B/C/D: breach shot (fog-of-war gated), whitelisted lever target snap, collision convergence")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    # Detector B: hidden cavern neighbor MUST NOT trigger (anti-spoiler)
    add_cit(lua, W, 100, 30, 30, 5, job_id=1, working=True, job_pos=(30, 30, 5))
    W.set_tile(31, 30, 5, lua.table_from({"hidden": True, "feature_global": True, "flow_size": 0}))
    env.find_foreshadow()
    assert len(env.CAM.queue) == 0

    # Revealed magma neighbor triggers Breach Shot (prio 74)
    W.set_tile(31, 30, 5, lua.table_from({"hidden": False, "flow_size": 5, "liquid_type": True}))
    env.find_foreshadow()
    assert len(env.CAM.queue) == 1 and env.CAM.queue[1].prio == 74 and "magma" in env.CAM.queue[1].label, env.CAM.queue[1].label

    # Detector C: decorative repeater lever ignored; gate Bridge lever snaps to bridge center (prio 72)
    env.CAM.queue = lua.table_from([])
    W.units = lua.table_from({})
    deco_target = bldg(lua, 50, 7, 10, 10, 5, name="repeater")
    gate_bridge = bldg(lua, 51, 4, 48, 48, 10, x2=52, y2=52, name="Main Gate Drawbridge")
    W.set_buildings(lua.table_from([deco_target, gate_bridge]))
    lever_deco = lua.table_from({"id": 60, "target_buildings": lua.table_from([50])})
    lever_gate = lua.table_from({"id": 61, "target_buildings": lua.table_from([51])})
    W.at_tile["20,20,5"] = lever_deco
    W.at_tile["22,22,5"] = lever_gate
    add_cit(lua, W, 101, 20, 20, 5, job_id=9, working=True, job_pos=(20, 20, 5))
    env.find_foreshadow()
    assert len(env.CAM.queue) == 0   # repeater lever rejected!
    add_cit(lua, W, 102, 22, 22, 5, job_id=9, working=True, job_pos=(22, 22, 5))
    env.find_foreshadow()
    assert len(env.CAM.queue) == 1 and env.CAM.queue[1].prio == 72 and env.CAM.queue[1].x == 50 and env.CAM.queue[1].z == 10

    # Detector D: trajectory collision convergence 20 tiles out -> midpoint (prio 82)
    env.CAM.queue = lua.table_from([])
    W.units = lua.table_from({})
    add_cit(lua, W, 105, 40, 40, 5)
    thief = W.unit(901, 60, 40, 5, lua.table_from({"danger": False, "name": "kobold"}))
    thief.path = lua.table_from({"dest": lua.table_from({"x": 42, "y": 40, "z": 5}), "goal": 3})  # ThiefTarget
    W.units[901] = thief
    W.set_units()
    env.find_foreshadow()
    assert len(env.CAM.queue) == 1 and env.CAM.queue[1].prio == 82 and env.CAM.queue[1].x == 50 and env.CAM.queue[1].y == 40

    # FORESHADOW_MAX = 16 cap enforced
    for i in range(25):
        env.can_foreshadow(f"k{i}", 10, 10, 5, 45)
    assert len(dict(env.CAM.foreshadow.cd)) <= 16


# 5. The Monumental Tripod --------------------------------------------------------

@test("monumental tripod: locks immutable gate & deferred heart; fires seasonal exact_frame beats with metadata")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    W.G.cur_year, W.G.cur_year_tick = 250, 10 * 1200   # Spring Day 10
    W.gate = lua.table_from({"x": 50, "y": 50, "z": 10})
    W.grand = lua.table_from({"step": "compose"})
    env.find_tripod_beats()
    # Gate locked, heart deferred (grandplan not composed yet), initial load tick fires no beat
    assert env.CAM.tripods.anchors.gate.x == 50 and env.CAM.tripods.anchors.heart is None
    assert len(env.CAM.queue) == 0

    # Grandplan composed -> heart locks permanently
    W.grand = lua.table_from({
        "step": "build", "elevation_top": 8, "stair": lua.table_from({"x": 60, "y": 60}),
        "genes": lua.table_from({"heart_shape": "octagon", "heart": "cloister", "ways": "cross"}),
        "levels": lua.table_from([lua.table_from({"family": "commons", "elevation": 6, "used": 1, "free": 2})]),
    })
    env.find_tripod_beats()
    assert env.CAM.tripods.anchors.heart.x == 60 and env.CAM.tripods.anchors.heart.z == 6

    # Immutability: changing gate/grandplan afterwards NEVER moves locked anchors
    W.gate = lua.table_from({"x": 99, "y": 99, "z": 15})
    W.grand.stair.x = 12
    # Season flips to Summer 250 -> fires 2 tripod beats with exact_frame=true!
    W.G.cur_year_tick = 100800 + 500
    env.find_tripod_beats()
    assert env.CAM.tripods.anchors.gate.x == 50 and env.CAM.tripods.anchors.heart.x == 60
    beats = {e.tripod: e for e in env.CAM.queue.values() if e.cat == "tripod"}
    assert set(beats.keys()) == {"gate", "heart"}
    assert beats["heart"].exact_frame is True and beats["heart"].tripod_stamp == "250:2"

    # Metadata propagates to shots().now
    env.show(beats["heart"], "seasonal")
    now_shot = env.shots().now
    assert now_shot.tripod == "heart" and now_shot.tripod_stamp == "250:2", now_shot


@test("monumental tripod: Day 45 fallback locks heart when grandplan step == 'none'")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    W.set_buildings(lua.table_from([bldg(lua, 1, 1, 30, 30, 4, type=7, name="Great Dining Hall")]))
    W.grand = lua.table_from({"step": "none", "why": "no 3 levels of sound rock"})
    W.G.cur_year, W.G.cur_year_tick = 250, 20 * 1200   # Day 20: too early
    env.find_tripod_beats()
    assert env.CAM.tripods.anchors.heart is None
    W.G.cur_year_tick = 50 * 1200                      # Day 50 >= 45: fallback locks
    env.find_tripod_beats()
    assert env.CAM.tripods.anchors.heart is not None and env.CAM.tripods.anchors.heart.x == 32


# 6. Grandplan Milestones, Story Arcs, Waterworks & Prune -------------------------

@test("grandplan milestones, 4-beat mood->artifact->display, 3-beat siege muster->aftermath, waterworks & no sleeper filler")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    # Grandplan milestones: composed -> void cutting -> level complete
    W.grand = lua.table_from({
        "step": "build", "elevation_top": 8, "for_dwarves": 100, "void": "wait",
        "stair": lua.table_from({"x": 55, "y": 55}),
        "genes": lua.table_from({"heart_shape": "octagon", "heart": "cloister", "ways": "cross", "hall_shape": "oct", "symmetry": "4-fold"}),
        "levels": lua.table_from([lua.table_from({"family": "commons", "elevation": 6, "used": 2, "free": 1})]),
    })
    env.find_grandplan()   # baseline
    W.grand.void = "cutting"
    W.grand.levels[1].free = 0
    env.find_grandplan()
    cats = [e.label for e in env.CAM.queue.values()]
    assert any("central void" in s for s in cats) and any("commons level 1 is complete" in s for s in cats), cats

    # Waterworks activation beat
    W.waterworks = lua.table_from({"works": lua.table_from({"w1": lua.table_from({"kind": "magma_workshops", "stage": "digging", "gate_at": lua.table_from({"x": 20, "y": 20, "e": 3})})})})
    W.T += 35
    env.find_waterworks()  # baseline
    W.waterworks.works.w1.stage = "filling"
    W.T += 35
    env.find_waterworks()
    assert any(e.cat == "waterworks" and "magma" in e.label for e in env.CAM.queue.values())

    # 4-beat Mood -> Workshop -> Artifact -> Display
    env.CAM.queue = lua.table_from([])
    forge = bldg(lua, 77, 2, 40, 40, 5, st=2)
    ped = bldg(lua, 88, 8, 45, 45, 5)
    W.set_buildings(lua.table_from([forge, ped]))
    add_cit(lua, W, 100, 40, 40, 5, job_id=11, working=True, holder=forge, name="Urist")
    W.units[100].mood = 1
    W.T += 15
    T.stories(env.CAM, lua.table_from({"add_event": env.add_event, "pos_of": lua.eval("function(u) return u.pos end"),
                                       "short_name": lua.eval("function(u) return u.name end")}))
    mw = [e for e in env.CAM.queue.values() if e.cat == "mood_work"]
    assert mw and "metalsmiths forge" in (mw[0].sub or ""), mw[0].sub

    # Beat 3 & 4: artifact made -> watched -> placed on DisplayFurniture pedestal
    art_item = lua.table_from({"id": 500, "x": 40, "y": 40, "z": 5, "desc": "a gold ring", "maker": 77, "holder_bldg": ped})
    W.item_map[500] = art_item
    T.watch_artifact(env.CAM, 9, 500, "The Sun Ring", 100)
    W.T += 15
    T.stories(env.CAM, lua.table_from({"add_event": env.add_event, "pos_of": lua.eval("function(u) return u.pos end"),
                                       "short_name": lua.eval("function(u) return u.name end")}))
    assert any(e.cat == "artifact_display" and "The Sun Ring goes on display" in e.label for e in env.CAM.queue.values())

    # Beat 4b: artifact carried by a soldier
    soldier = add_cit(lua, W, 109, 44, 44, 5, name="Axedwarf")
    art_item2 = lua.table_from({"id": 501, "x": 44, "y": 44, "z": 5, "desc": "a steel axe", "maker": 77, "holder_unit": soldier})
    W.item_map[501] = art_item2
    T.watch_artifact(env.CAM, 10, 501, "Dawnbreaker", 100)
    W.T += 15
    T.stories(env.CAM, lua.table_from({"add_event": env.add_event, "pos_of": lua.eval("function(u) return u.pos end"),
                                       "short_name": lua.eval("function(u) return u.name end")}))
    assert any(e.cat == "artifact_display" and "Axedwarf bears Dawnbreaker" in e.label for e in env.CAM.queue.values())

    # Grandplan heart unveiling via find_levels()
    W.projects = lua.table_from([lua.table_from({"id": 42, "kind": "dining", "phase": "dig", "grand": True, "heart": True,
                                                 "area": lua.table_from({"x1": 50, "x2": 60, "y1": 50, "y2": 60, "z": 6})})])
    env.find_levels()
    W.projects[1].phase = "done"
    env.find_levels()
    assert any(e.cat == "gp_heart" and "The octagon cloister stands finished" in e.label for e in env.CAM.queue.values())

    # 3-beat Siege Muster -> Aftermath
    env.CAM.queue = lua.table_from([])
    W.figs[1] = lua.table_from({"unit_id": 100, "died_year": -1})
    W.squads[5] = lua.table_from({"assigned_army_controller_id": -1, "alias": "Iron Guard",
                                  "positions": W.vecof(lua.table_from([lua.table_from({"occupant": 1})]))})
    W.entity = lua.table_from({"squads": W.vecof(lua.table_from([5]))})
    W.G.plotinfo.alerts.civ_alert_idx = 0
    W.T += 15
    T.stories(env.CAM, lua.table_from({"add_event": env.add_event, "pos_of": lua.eval("function(u) return u.pos end"),
                                       "short_name": lua.eval("function(u) return u.name end")}))
    W.G.plotinfo.alerts.civ_alert_idx = 2
    W.T += 15
    T.stories(env.CAM, lua.table_from({"add_event": env.add_event, "pos_of": lua.eval("function(u) return u.pos end"),
                                       "short_name": lua.eval("function(u) return u.name end")}))
    assert any(e.cat == "muster" and "Iron Guard" in e.label for e in env.CAM.queue.values())

    add_cit(lua, W, 101, 41, 41, 5, job_id=10, working=True, name="Medic")  # RecoverWounded
    env.CAM.fight_from, env.CAM.blood_at = W.T - 20, W.T - 5
    env.cinema_fight_aftermath()
    assert any(e.cat == "fight_aftermath" and "hauling the wounded" in e.label for e in env.CAM.queue.values())

    # No sleeper/idle filler in life() / anyone()
    W.units = lua.table_from({})
    add_cit(lua, W, 200, 10, 10, 5, job_id=3, name="Sleepy")   # Sleep
    add_cit(lua, W, 201, 12, 12, 5, job_id=None, name="Idler") # Idle
    env.CAM.brain.cast = lua.table_from({201: "hero of nothing"})
    H = lua.table_from({"pos_of": lua.eval("function(u) return u.pos end"),
                        "short_name": lua.eval("function(u) return u.name end"),
                        "district_of": lua.eval("function() return nil end")})
    assert T.life(env.CAM, H) is None and T.anyone(env.CAM, H) is None


@test("prune_tables bounds session tables over a 6-hour run")
def _():
    lua, env, W, T = fresh_v4(taste=True)
    env.CAM.legend = lua.table_from({})
    env.CAM.taste.person = lua.table_from({})
    env.CAM.taste.tales = lua.table_from({})
    for i in range(350):
        env.CAM.seen_act[i] = True
        env.CAM.legend[f"u:{i}"] = True
        env.CAM.folk[i] = True
        env.CAM.last_seen[f"k{i}"] = W.T - 9000
        env.CAM.taste.person[i] = W.T - 9000
        env.CAM.taste.tales[f"t{i}"] = True
    env.CAM.level_why, env.CAM.why_said = lua.table_from({}), lua.table_from({})
    for i in range(80):
        env.CAM.level_why[i] = "why"
        env.CAM.why_said[f"s{i}"] = True
    env.prune_tables()
    assert len(dict(env.CAM.seen_act)) == 0
    assert len(dict(env.CAM.legend)) <= 200
    assert len(dict(env.CAM.folk)) <= 300
    assert len(dict(env.CAM.last_seen)) == 0
    assert len(dict(env.CAM.taste.person)) == 0
    assert len(dict(env.CAM.taste.tales)) <= 100
    assert len(dict(env.CAM.level_why)) <= 40
    assert len(dict(env.CAM.why_said)) <= 40


@test("file sizes and PART_VERSIONS invariants hold")
def _():
    lua_dir = ROOT / "lua"
    def lf_size(name: str) -> int:
        return len((lua_dir / name).read_bytes().replace(b"\r\n", b"\n"))
    assert lf_size("ai-camera.lua") < 54_000, lf_size("ai-camera.lua")
    assert lf_size("ai-camera-cinema.lua") < 50_000, lf_size("ai-camera-cinema.lua")
    assert lf_size("ai-camera-finds.lua") < 54_000, lf_size("ai-camera-finds.lua")
    assert lf_size("ai-overseer-settings.lua") < 54_000, lf_size("ai-overseer-settings.lua")
    lua, env, W, T = fresh_v4(taste=True)
    assert env.PART_VERSIONS["ai-camera"] == "0.110.0"
    assert env.PART_VERSIONS["ai-camera-finds"] == "0.110.0"
    assert env.PART_VERSIONS["ai-camera-cinema"] == "0.110.0"


if __name__ == "__main__":
    finish()
