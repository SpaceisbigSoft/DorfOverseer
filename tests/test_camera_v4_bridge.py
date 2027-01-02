"""Tests for Wave B2: camera-cmd.json bridge, cross-fort choreography, hero cards,
rich camera_shots.now telemetry, and grand_report() units_box/heart_box exports.

    python tests/test_camera_v4_bridge.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))

from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402


HARNESS = r"""
local src, taste_src, py_decode = ...
local function vec(list)
    local t = {}
    for i, v in ipairs(list or {}) do t[i - 1] = v end
    return setmetatable(t, {__len = function(self) local n = 0; while rawget(self, n) ~= nil do n = n + 1 end; return n end})
end
local W = {
    T = 10000, mode = 'on', pace = 'normal', unattended = true, halted = false,
    focus_default = true, sel_unit = nil, sel_bldg = nil,
    df_path = 'D:/DF-Bench4', elev_offset = -129,
    moves = {}, cmds = {}, units = {}, cits = {}, buildings = {}, projects = {},
    bfind = {}, squads = {}, gate = {x = 50, y = 50, z = 10},
    mtimes = {}, open_calls = 0, persist = {}, persist_writes = 0,
    hidden_tiles = {}, timers = {},
}
local G = {
    window_x = 0, window_y = 0, window_z = 0, pause_state = false,
    cur_year = 252, cur_year_tick = 1200 * 30,
    plotinfo = {group_id = 7, site_id = 1, follow_unit = -1, follow_item = -1},
    world = {
        map = {x_count = 144, y_count = 144, z_count = 200},
        cur_savegame = {save_dir = 'region1'},
        units = {active = vec({})},
        buildings = {all = vec({})},
        artifacts = {all = vec({})},
        activities = {all = vec({})},
        raws = {creatures = {all = setmetatable({}, {__index = function() return {flags = {}} end})}},
    },
}
local env = setmetatable({}, {__index = _G})
env.ipairs = function(t)
    if type(t) == 'table' and rawget(t, 0) ~= nil then
        local i = -1
        return function() i = i + 1; if t[i] ~= nil then return i, t[i] end end
    end
    return ipairs(t)
end
env.os = {time = function() return W.T end, clock = os.clock}
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local real_open = io.open
env.io = setmetatable({
    open = function(p, m)
        if tostring(p):find('camera-cmd.json', 1, true) then
            W.open_calls = W.open_calls + 1
            if W.fail_open then return nil, 'sharing violation' end
        end
        return real_open(p, m)
    end,
}, {__index = io})
local handlers = {death = {}, active = {}}
env.require = function(name)
    if name == 'plugins.eventful' then
        return {enableEvent = function() end, eventType = {UNIT_DEATH = 1, UNIT_NEW_ACTIVE = 2},
                onUnitDeath = handlers.death, onUnitNewActive = handlers.active}
    end
    if name == 'json' then
        return {decode = function(raw)
            local ok, res = pcall(py_decode, raw)
            if not ok then error(res) end
            return res
        end}
    end
    return require(name)
end
local T_MOD = nil
env.reqscript = function(name)
    if name == 'ai-overseer-settings' then
        return {load_settings = function() return {camera = W.mode, camera_pace = W.pace} end}
    end
    if name == 'ai-status' then
        return {LAST_SEEN = W.T - 10, STATUS = {unattended = W.unattended}, is_halted = function() return W.halted end}
    end
    if name == 'ai-builder' then
        return {load_projects = function() return {list = W.projects} end,
                elevation_offset = function() return W.elev_offset end}
    end
    if name == 'ai-gates' then return {GATES = {entrances = {W.gate}}} end
    if name == 'ai-camera-taste' then
        if not T_MOD then
            T_MOD = setmetatable({}, {__index = env})
            assert(load(taste_src, 'ai-camera-taste', 't', T_MOD))()
        end
        return T_MOD
    end
    error('reqscript ' .. name)
end
local function unit(id, x, y, z, o)
    o = o or {}
    return {
        id = id, pos = {x = x, y = y, z = z}, citizen = o.citizen, danger = o.danger,
        dead = o.dead == true, active = o.active ~= false,
        mood = o.mood or -1, birth_year = o.birth_year or 191,
        prof = o.prof or 'Miner', kills = o.kills or 0,
        nobles = o.nobles,
        military = {squad_id = o.squad_id or -1},
        flags1 = {caged = false, chained = false}, name = o.name or ('unit ' .. id), race = 1,
        counters = {soldier_mood = -1}, relationship_ids = {Spouse = -1},
        status = {current_soul = {
            skills = vec(o.skills or {}),
            personality = {stress = o.stress, dreams = vec(o.dreams or {})},
        }},
    }
end
env.df = {
    global = G,
    mood_type = {[-1] = 'None', [1] = 'Fey'},
    building_type = {[1] = 'Civzone', [2] = 'Workshop', [3] = 'FarmPlot'},
    civzone_type = {[5] = 'MeetingHall', [6] = 'Bedroom', [7] = 'DiningHall'},
    workshop_type = {[0] = 'Masons', [1] = 'Craftsdwarfs', [2] = 'Kitchen'},
    furnace_type = {},
    unit = {find = function(id) return W.units[id] end},
    building = {find = function(id) return W.bfind[id] end},
    squad = {find = function(id) return W.squads[id] end},
    soldier_mood_type = {[-1] = 'None', [3] = 'Tantrum'},
    activity_event_type = {[1] = 'Performance'},
    job_skill = {[5] = 'MINING', [12] = 'AXE', attrs = {[5] = {caption_noun = 'Miner'}, [12] = {caption_noun = 'Axe Lord'}}},
    goal_type = {[1] = 'MASTER_A_SKILL', [2] = 'CREATE_A_GREAT_WORK_OF_ART'},
    job_type = {[1] = 'DetailWall', [2] = 'StoreItemInStockpile'},
    historical_entity = {find = function() return nil end},
    historical_figure = {find = function() return nil end},
}
env.dfhack = {
    isMapLoaded = function() return true end,
    getDFPath = function() return W.df_path end,
    df2utf = function(s) return s end,
    onStateChange = {},
    filesystem = {
        mtime = function(p) return W.mtimes[p] end,
    },
    persistent = {
        getSiteData = function(k, def) return W.persist[k] ~= nil and W.persist[k] or def end,
        saveSiteData = function(k, v) W.persist_writes = W.persist_writes + 1; W.persist[k] = v end,
    },
    maps = {
        getTileFlags = function(x, y, z)
            local k = x .. ',' .. y .. ',' .. z
            return W.hidden_tiles[k]
        end,
    },
    timeout = function(n, unit_s, fn)
        local id = #W.timers + 1
        W.timers[id] = {active = true, fn = fn}
        return id
    end,
    timeout_active = function(id, val)
        if not W.timers[id] then return false end
        if val == nil and id then return W.timers[id].active end
        return W.timers[id].active
    end,
    items = {getPosition = function(it) return it.x, it.y, it.z end},
    translation = {translateName = function(n) return n.text end},
    run_command_silent = function(...) table.insert(W.cmds, table.concat({...}, ' ')) end,
    gui = {
        matchFocusString = function() return W.focus_default end,
        getDFViewscreen = function() return {} end,
        getSelectedUnit = function() return W.sel_unit end,
        getSelectedBuilding = function() return W.sel_bldg end,
        revealInDwarfmodeMap = function(p, c)
            G.window_x, G.window_y, G.window_z = p.x - 40, p.y - 20, p.z
            table.insert(W.moves, {x = p.x, y = p.y, z = p.z})
        end,
    },
    units = {
        getCitizens = function() return vec(W.cits) end,
        getPosition = function(u)
            if not u.pos then return nil end
            return u.pos.x, u.pos.y, u.pos.z
        end,
        getReadableName = function(u) return u.name end,
        getProfessionName = function(u) return u.prof or '' end,
        getNoblePositions = function(u) return u.nobles or {} end,
        getKillCount = function(u) return u.kills or 0 end,
        isActive = function(u) return u.active ~= false end,
        isDead = function(u) return u.dead == true end,
        isHidden = function() return false end,
        isDanger = function(u) return u.danger == true end,
        isCitizen = function(u) return u.citizen == true end,
        isInvader = function() return false end,
        isMerchant = function() return false end,
        isDiplomat = function() return false end,
        isBaby = function() return false end,
    },
}
assert(load(src, 'ai-camera', 't', env))()
W.unit, W.vec, W.G = unit, vec, G
W.set_units = function()
    local all = {}
    for _, u in pairs(W.units) do table.insert(all, u) end
    G.world.units.active = vec(all)
end
W.set_buildings = function(list)
    for _, b in ipairs(list) do
        b.getType = function(self) return self.bt end
        b.getSubtype = function(self) return self.st end
        b.jobs = b.jobs or vec({})
        W.bfind[b.id] = b
    end
    G.world.buildings.all = vec(list)
end
return env, W
"""


def _to_lua(lua, v):
    if isinstance(v, dict):
        return lua.table_from({k: _to_lua(lua, val) for k, val in v.items()})
    if isinstance(v, list):
        return lua.table_from([_to_lua(lua, val) for val in v])
    return v


def _py(v):
    if hasattr(v, "keys"):
        ks = list(v.keys())
        if ks and all(isinstance(k, int) for k in ks) and sorted(ks) == list(range(1, len(ks) + 1)):
            return [_py(v[k]) for k in range(1, len(ks) + 1)]
        return {k: _py(x) for k, x in v.items()}
    return v


def make_env(tmp_dir: Path):
    lua = LuaRuntime(unpack_returned_tuples=True)
    py_decode = lambda raw: _to_lua(lua, json.loads(raw))  # noqa: E731
    env, W = lua.execute(HARNESS, module_src("ai-camera.lua"), module_src("ai-camera-taste.lua"), py_decode)
    W.df_path = tmp_dir.as_posix()
    (tmp_dir / "dfhack-config" / "ai-overseer").mkdir(parents=True, exist_ok=True)
    return lua, env, W


def add_buildings(lua, W):
    def b(i, bt, x, y, z, **kw):
        return lua.table_from({"id": i, "bt": bt, "x1": x, "x2": x + 4, "y1": y, "y2": y + 4, "z": z, **kw})
    W.set_buildings(lua.table_from([
        b(1, 1, 10, 10, 5, type=5, name=""),
        b(2, 1, 30, 10, 5, type=7, name=""),
        b(3, 2, 60, 60, 6, st=0),
        b(4, 2, 70, 60, 6, st=2),
        b(5, 3, 20, 80, 4),
    ]))


def write_cmd(tmp_dir: Path, W, payload: dict | str, mtime: int):
    p = tmp_dir / "dfhack-config" / "ai-overseer" / "camera-cmd.json"
    text = payload if isinstance(payload, str) else json.dumps(payload)
    p.write_text(text, encoding="utf-8")
    W.mtimes[W.df_path + "/dfhack-config/ai-overseer/camera-cmd.json"] = mtime
    return p


@test("mtime-gated ingestion: 0 opens when absent or unchanged; retries on transient open/JSON error; target verification & session dedup")
def _():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        lua, env, W = make_env(tmp)
        add_buildings(lua, W)
        env.ensure()
        # Absent file -> 0 opens
        env.step()
        assert W.open_calls == 0, W.open_calls
        # Transient io.open failure -> does NOT advance mtime, retries next tick
        base_cmd = {
            "v": 1, "source": "stream-director", "session_id": "sessA", "seq": 1,
            "issued_at": int(W.T), "ttl_s": 35,
            "target": {"df_path": tmp.as_posix(), "cam_run": int(env.CAM.run)},
            "action": {"seq": 1, "cmd": "goto_xyz", "x": 40, "y": 42, "z": 12, "label": "Hospital"},
        }
        write_cmd(tmp, W, base_cmd, mtime=100)
        W.fail_open = True
        env.step()
        assert W.open_calls == 1 and env.shots().cmd_ack_status == "idle"
        W.fail_open = False
        # Corrupt JSON -> does NOT advance mtime
        write_cmd(tmp, W, "{bad json", mtime=100)
        env.step()
        assert W.open_calls == 2 and env.shots().cmd_ack_status == "idle"
        # Valid JSON at same mtime=100 -> now succeeds!
        write_cmd(tmp, W, base_cmd, mtime=100)
        assert env.step() == "remote"
        assert W.open_calls == 3
        sh = env.shots()
        assert sh.cmd_ack_seq == 1 and sh.cmd_ack_status == "ok", _py(sh)
        # Unchanged mtime -> 0 additional opens
        W.T += 1
        env.step()
        assert W.open_calls == 3
        # Wrong cam_run (stale make-game clone) -> rejected as wrong_instance
        bad_run = dict(base_cmd, seq=2, target={"df_path": tmp.as_posix(), "cam_run": int(env.CAM.run) + 999})
        write_cmd(tmp, W, bad_run, mtime=102)
        env.step()
        assert env.shots().cmd_ack_status == "wrong_instance"
        # Wrong run_id -> rejected as wrong_instance
        W.persist["ai-overseer/run"] = lua.table_from({"run_id": "run-real"})
        bad_rid = dict(base_cmd, seq=3, target={"df_path": tmp.as_posix(), "cam_run": int(env.CAM.run), "run_id": "run-other"})
        write_cmd(tmp, W, bad_rid, mtime=104)
        env.step()
        assert env.shots().cmd_ack_status == "wrong_instance"
        # Matching run_id + duplicate seq=1 in same session -> ignored
        dup = dict(base_cmd, seq=4, target={"df_path": tmp.as_posix(), "cam_run": int(env.CAM.run), "run_id": "run-real"},
                   action={"seq": 1, "cmd": "goto_xyz", "x": 10, "y": 10, "z": 5, "label": "Dup"})
        write_cmd(tmp, W, dup, mtime=106)
        env.step()
        assert env.status().showing == "Hospital"
        # New session_id resets last_action_seq so seq=1 executes cleanly!
        new_sess = dict(dup, session_id="sessB", issued_at=int(W.T))
        write_cmd(tmp, W, new_sess, mtime=108)
        assert env.step() == "remote"
        assert env.status().showing == "Dup"


@test("FATAL FIX: set_mode('off') never bricks CAM.timer; set_mode('on') and TTL expiry restore autonomous control")
def _():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        lua, env, W = make_env(tmp)
        add_buildings(lua, W)
        assert env.ensure() is True
        tick_fn = env.CAM.tick_ref
        # Send policy mode = 'off' with 180s TTL
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "s1", "seq": 1,
            "issued_at": int(W.T),
            "target": {"cam_run": int(env.CAM.run)},
            "policy": {"mode": "off", "policy_ttl_s": 180},
        }, mtime=200)
        W.T += 1
        tick_fn()
        assert env.CAM.mode == "off" and env.CAM.base_mode == "on"
        assert env.CAM.timer is not None, "CAM.timer must remain armed during remote_off!"
        # Wake back up via set_mode('on')
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "s1", "seq": 2,
            "issued_at": int(W.T),
            "target": {"cam_run": int(env.CAM.run)},
            "policy": {"mode": "on", "policy_ttl_s": 180},
        }, mtime=202)
        W.T += 1
        tick_fn()
        assert env.CAM.mode == "on" and env.CAM.cur is not None
        # Also verify TTL auto-expiry wakes up from remote_off even if GUI crashes!
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "s1", "seq": 3,
            "issued_at": int(W.T),
            "target": {"cam_run": int(env.CAM.run)},
            "policy": {"mode": "off", "policy_ttl_s": 20},
        }, mtime=204)
        W.T += 1
        tick_fn()
        assert env.CAM.mode == "off" and env.CAM.timer is not None
        # Advance 1s at a time past 20s TTL (so it is NOT treated as an autosave stall)
        for _ in range(22):
            W.T += 1
            tick_fn()
        assert env.CAM.mode == "on", f"Expected auto-revert to 'on' after TTL, got {env.CAM.mode}"


@test("zero persistent save mutation: kind='remote' skips put_kept() & CAM.history; player_busy never misfires, real pause defers")
def _():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        lua, env, W = make_env(tmp)
        add_buildings(lua, W)
        env.ensure()
        W.persist_writes = 0
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "s1", "seq": 1,
            "issued_at": int(W.T),
            "policy": {"overlay_caption": False, "overlay_status": False, "policy_ttl_s": 30},
            "action": {"seq": 1, "cmd": "goto_xyz", "x": 65, "y": 91, "z": 33, "z_space": "elevation",
                       "label": "Hospital", "hold_s": 40},
        }, mtime=300)
        assert env.step() == "remote"
        assert W.persist_writes == 0, "Remote shots must NEVER write to dfhack.persistent!"
        assert len(env.CAM.history) == 0, "Remote shots must NEVER pollute CAM.history!"
        # Elevation conversion: 33 - (-129) = 162
        assert env.CAM.cur.z == 162 and env.CAM.cur.x == 65 and env.CAM.cur.y == 91
        # Overlay caption suppressed in RAM only
        st = env.status()
        assert st.caption is None and st.overlay_status is False
        # player_busy() must NOT fire after centre_on()
        assert env.player_busy() is None, env.player_busy()
        # Real human pause defers Phase-2 viewport command with deferred_busy while Phase-1 policy still runs
        W.G.pause_state = True
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "s1", "seq": 2,
            "issued_at": int(W.T),
            "policy": {"overlay_caption": True, "policy_ttl_s": 30},
            "action": {"seq": 2, "cmd": "goto_xyz", "x": 20, "y": 20, "z": 10},
        }, mtime=302)
        assert env.step() == "held"
        sh = env.shots()
        assert sh.cmd_ack_seq == 2 and sh.cmd_ack_status == "deferred_busy"
        assert sh.overlay_caption is True


@test("defensive guards: map bounds clamp, des.hidden fog-of-war refusal (never unhidden), dead-unit corpse fallback & off-map")
def _():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        lua, env, W = make_env(tmp)
        add_buildings(lua, W)
        env.ensure()
        # 1. Out-of-bounds clamp
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "g1", "seq": 1, "issued_at": int(W.T),
            "action": {"seq": 1, "cmd": "goto_xyz", "x": 999, "y": -5, "z": 500},
        }, mtime=400)
        assert env.step() == "remote"
        assert (env.CAM.cur.x, env.CAM.cur.y, env.CAM.cur.z) == (143, 0, 199)
        assert env.shots().cmd_ack_status == "clamped"
        # 2. Hidden tile refusal (NEVER mutates des.hidden)
        tile_flag = lua.table_from({"hidden": True})
        W.hidden_tiles["50,50,15"] = tile_flag
        moves_before = len(W.moves)
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "g1", "seq": 2, "issued_at": int(W.T),
            "action": {"seq": 2, "cmd": "goto_xyz", "x": 50, "y": 50, "z": 15},
        }, mtime=402)
        env.step()
        assert env.shots().cmd_ack_status == "tile_hidden"
        assert len(W.moves) == moves_before and tile_flag.hidden is True
        # With allow_hidden=true -> jumps, STILL never unhides des.hidden
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "g1", "seq": 3, "issued_at": int(W.T),
            "action": {"seq": 3, "cmd": "goto_xyz", "x": 50, "y": 50, "z": 15, "allow_hidden": True},
        }, mtime=404)
        assert env.step() == "remote"
        assert tile_flag.hidden is True and env.CAM.cur.z == 15
        # 3. Dead unit corpse fallback -> stationary goto_xyz with "[Deceased] <name>"
        W.units[77] = W.unit(77, 30, 40, 12, lua.table_from({"name": "Urist McBrave, Miner", "prof": "Miner", "dead": True}))
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "g1", "seq": 4, "issued_at": int(W.T),
            "action": {"seq": 4, "cmd": "follow_unit", "unit_id": 77},
        }, mtime=406)
        assert env.step() == "remote"
        assert env.shots().cmd_ack_status == "ok_deceased"
        assert env.CAM.cur.unit is None and env.status().showing == "[Deceased] Urist McBrave"
        # 4. Missing & off-map unit
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "g1", "seq": 5, "issued_at": int(W.T),
            "action": {"seq": 5, "cmd": "follow_unit", "unit_id": 9999},
        }, mtime=408)
        env.step()
        assert env.shots().cmd_ack_status == "unit_not_found"
        W.units[88] = W.unit(88, 10, 10, 5, lua.table_from({"active": False}))
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "g1", "seq": 6, "issued_at": int(W.T),
            "action": {"seq": 6, "cmd": "follow_unit", "unit_id": 88},
        }, mtime=410)
        env.step()
        assert env.shots().cmd_ack_status == "unit_off_map"


@test("autosave stall protection: >5s wall-clock freeze shifts CAM.since and remote TTL windows cleanly")
def _():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        lua, env, W = make_env(tmp)
        add_buildings(lua, W)
        env.ensure()
        tick_fn = env.CAM.tick_ref
        W.T = 10000
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "st1", "seq": 1, "issued_at": int(W.T),
            "policy": {"role": "background", "overlay_caption": False, "cut_window_s": 45, "cut_phase_offset_s": 20,
                       "policy_ttl_s": 60},
        }, mtime=500)
        tick_fn()
        since0 = int(env.CAM.since)
        pol0 = int(env.CAM.remote.policy_until)
        # Simulate a 90-second DF seasonal autosave freeze!
        W.T += 90
        tick_fn()
        assert env.CAM.remote.role == "background", "Policy must NOT falsely expire during a 90s autosave freeze!"
        assert env.CAM.remote.overlay_caption is False
        assert int(env.CAM.remote.policy_until) == pol0 + 90
        assert int(env.CAM.since) >= since0 + 90


@test("choreography: background 1.8x dwell, walk-pan suppression, staggered cut windows + urgent bypass, versus, promote_if_stale, avoid_tour_keys")
def _():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        lua, env, W = make_env(tmp)
        add_buildings(lua, W)
        W.units[100] = W.unit(100, 10, 10, 5, lua.table_from({"citizen": True, "name": "Walky"}))
        W.cits = lua.table_from([W.units[100]])
        W.set_units()
        env.ensure()
        # 1. Background role: 1.8x dwell, suppress life follow() pan, stagger gate
        W.T = 10010  # 10010 % 45 == 20 (outside [0, 5))
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "ch1", "seq": 1, "issued_at": int(W.T),
            "policy": {"role": "background", "cut_window_s": 45, "cut_phase_offset_s": 0, "policy_ttl_s": 180},
        }, mtime=600)
        env.step()
        # Dwell is 20 * 1.8 = 36s for tour
        assert abs(env.remote_dwell_mult(lua.table_from({"kind": "tour"})) - 1.8) < 1e-6
        # Life shot follow suppressed in background
        env.CAM.cur = lua.table_from({"kind": "life", "unit": 100, "x": 10, "y": 10, "z": 5, "fx": 10, "fy": 10, "fz": 5, "prio": 10, "label": "Walky"})
        env.CAM.since = W.T
        W.units[100].pos = lua.table_from({"x": 40, "y": 40, "z": 5})
        moves_before = len(W.moves)
        W.T += 5
        assert env.step() == "dwell" and len(W.moves) == moves_before, "Background must suppress life follow() pan!"
        # Stagger blocks non-urgent cut outside [0, 5), urgent prio>=85 bypasses!
        W.T = 45 * 223 + 20       # 10055: inside 180s TTL; phase = 20, offset = 0 -> blocked
        env.CAM.cur = lua.table_from({"kind": "tour", "key": "k1", "x": 10, "y": 10, "z": 5, "prio": 10, "label": "Tour1"})
        env.CAM.since = W.T - 40  # past 36s dwell, within 36+45=81s cap
        assert env.remote_stagger_blocks(env.CAM.cur, None) is True
        assert env.remote_stagger_blocks(env.CAM.cur, lua.table_from({"prio": 85})) is False
        W.T = 45 * 224 + 2        # 10082: inside 180s TTL; phase = 2, inside [0, 5) -> open!
        env.CAM.since = W.T - 40
        assert env.remote_stagger_blocks(env.CAM.cur, None) is False
        # 2. promote_if_stale: background -> hero off >=12s tour shot immediately cuts!
        env.CAM.cur = lua.table_from({"kind": "tour", "key": "gate", "x": 50, "y": 50, "z": 10, "prio": 10, "label": "The main gate"})
        env.CAM.recent["gate"] = True
        env.CAM.since = W.T - 15
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "ch1", "seq": 2, "issued_at": int(W.T),
            "policy": {"role": "hero", "policy_ttl_s": 180},
        }, mtime=602)
        assert env.step() == "moved" and env.CAM.cur.label != "The main gate"
        # 3. versus dual-hero anti-phase stagger (cut_window_s=16)
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "ch1", "seq": 3, "issued_at": int(W.T),
            "policy": {"role": "versus", "cut_window_s": 16, "cut_phase_offset_s": 8, "policy_ttl_s": 180},
        }, mtime=604)
        env.step()
        assert env.remote_dwell_mult(lua.table_from({"kind": "tour"})) == 1.0
        W.T = 16 * 631 + 2        # 10098: inside 180s TTL; phase = 2 vs offset 8 -> blocked
        env.CAM.since = W.T - 22
        assert env.remote_stagger_blocks(env.CAM.cur, None) is True
        W.T = 16 * 631 + 10       # 10106: phase = 10 in [8, 13) -> open
        env.CAM.since = W.T - 22
        assert env.remote_stagger_blocks(env.CAM.cur, None) is False
        # 4. avoid_tour_keys soft -8.0 penalty
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "ch1", "seq": 4, "issued_at": int(W.T),
            "policy": {"role": "grid", "avoid_tour_keys": ["farm", "shopKitchen"], "policy_ttl_s": 180},
        }, mtime=606)
        env.step()
        assert env.remote_tour_penalty(lua.table_from({"key": "farm4"})) == -8.0
        assert env.remote_tour_penalty(lua.table_from({"key": "shopKitchen"})) == -8.0
        assert env.remote_tour_penalty(lua.table_from({"key": "gate"})) == 0


@test("O(1) hero_card_of() & rich camera_shots.now telemetry (cmd_proto==1, unit/sub/cat/x/y/z, hero_card, tripod passthrough)")
def _():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        lua, env, W = make_env(tmp)
        add_buildings(lua, W)
        W.squads[3] = lua.table_from({"alias": "The Unbent Ironhands"})
        W.units[16784] = W.unit(16784, 65, 91, 162, lua.table_from({
            "citizen": True, "name": "Bembul Dorencerol, Militia Commander", "prof": "Militia Commander",
            "birth_year": 191, "stress": 5000, "kills": 4, "squad_id": 3,
            "nobles": lua.table_from([lua.table_from({"position": lua.table_from({"name": lua.table_from({0: "Militia Commander"})})})]),
            "skills": lua.table_from([lua.table_from({"id": 5, "rating": 9}), lua.table_from({"id": 12, "rating": 16})]),
            "dreams": lua.table_from([lua.table_from({"type": 1})]),
        }))
        env.CAM.made["16784"] = "Roofcry"
        env.CAM.slew["16784"] = "Femeli the Cyclops"
        env.CAM.brain.districts = lua.table_from([lua.table_from({"name": "Bulwark's Family Halls", "lo": 30, "hi": 40})])
        env.CAM.tripod = "steady"
        env.CAM.tripod_stamp = 12345
        env.ensure()
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "hc1", "seq": 7, "issued_at": int(W.T),
            "action": {"seq": 7, "cmd": "follow_unit", "unit_id": 16784, "hold_s": 45},
        }, mtime=700)
        assert env.step() == "remote"
        sh = _py(env.shots())
        assert sh["cmd_proto"] == 1
        assert sh["cmd_ack_seq"] == 7 and sh["cmd_ack_status"] == "ok"
        assert sh["tripod"] == "steady" and sh["tripod_stamp"] == 12345
        assert sh["remote_hold_left"] == 45
        now_s = sh["now"]
        assert now_s["unit"] == 16784 and now_s["cat"] == "remote"
        assert (now_s["x"], now_s["y"], now_s["z"]) == (65, 91, 162)
        hc = now_s["hero_card"]
        assert hc["id"] == 16784 and hc["name"] == "Bembul Dorencerol"
        assert hc["prof"] == "Militia Commander" and hc["age"] == 61 and hc["stress"] == "content"
        assert hc["noble"] == ["Militia Commander"] and hc["squad"] == "The Unbent Ironhands"
        assert hc["kills"] == 4 and hc["top_skill"] == "Axe Lord (16)" and hc["dream"] == "Master A Skill"
        assert hc["district"] == "Bulwark's Family Halls"
        assert hc["made"] == "Roofcry" and hc["slew"] == "Femeli the Cyclops"


@test("grand_report() exports compact cached world-coord units_box & heart_box per level")
def _():
    import test_109_grandplan as GP
    g = GP.boot()
    d = GP.composed(g, "open", 101)
    r1 = GP.py(g.B.grand_report())
    assert r1["step"] in ("build", "void")
    st = r1["stair"]
    assert len(r1["levels"]) == len(d["plan"]["levels"])
    total_units = 0
    for k, lv_rep in enumerate(r1["levels"]):
        lv_raw = d["plan"]["levels"][k]
        ub = lv_rep.get("units_box")
        assert isinstance(ub, list) and len(ub) == sum(1 for u in lv_raw["units"] if not u.get("lost"))
        for box in ub:
            assert set(box.keys()) == {"x1", "y1", "x2", "y2", "kind"}
            assert box["x2"] >= box["x1"] and box["y2"] >= box["y1"]
            total_units += 1
        # Verify exact 1-to-1 coordinate alignment with first non-lost unit
        first_raw = next(u for u in lv_raw["units"] if not u.get("lost"))
        assert ub[0] == {
            "x1": st["x"] + first_raw["x"],
            "y1": st["y"] + first_raw["y"],
            "x2": st["x"] + first_raw["x"] + first_raw["w"] - 1,
            "y2": st["y"] + first_raw["y"] + first_raw["h"] - 1,
            "kind": first_raw["kind"],
        }
        hb = lv_rep.get("heart_box")
        has_heart = any(s.get("heart") or s.get("core") for s in lv_raw["segs"])
        if has_heart:
            assert isinstance(hb, dict) and set(hb.keys()) == {"x1", "y1", "x2", "y2"}
            assert hb["x2"] >= hb["x1"] and hb["y2"] >= hb["y1"]
    assert total_units > 0
    # Verify caching returns identical Lua table reference on repeat call
    same_ref = g.lua.eval("function(B) return B.grand_report().levels[1].units_box == B.grand_report().levels[1].units_box end")(g.B)
    assert same_ref is True, "grand_report() should cache units_box across repeat calls!"


@test("all remaining remote commands: lock/unlock/next_shot, set_pace, set_mode('drama'), set_overlay, set_role & background tour boost")
def _():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        lua, env, W = make_env(tmp)
        add_buildings(lua, W)
        W.units[100] = W.unit(100, 10, 10, 5, lua.table_from({"citizen": True, "name": "Dwarf1"}))
        W.cits = lua.table_from([W.units[100]])
        W.set_units()
        env.set_brain(lua.table_from({"director": True, "taste": True}))
        env.ensure()
        assert env.step() == "moved"
        # lock -> pinned; unlock -> unpinned & CAM.set synced (no false player_busy)
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "cmd1", "seq": 1, "issued_at": int(W.T),
            "action": {"seq": 1, "cmd": "lock", "hold_s": 90},
        }, mtime=800)
        env.step()
        assert env.CAM.pinned is True and env.shots().locked is True
        W.T += 1
        assert env.step() == "pinned"
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "cmd1", "seq": 2, "issued_at": int(W.T),
            "action": {"seq": 2, "cmd": "unlock"},
        }, mtime=802)
        env.step()
        assert env.CAM.pinned is False and env.player_busy() is None
        # set_pace('slow') + set_overlay(caption=False, status=False) + set_role('background')
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "cmd1", "seq": 3, "issued_at": int(W.T),
            "action": {"seq": 3, "cmd": "set_pace", "pace": "slow"},
        }, mtime=804)
        env.step()
        assert abs(env.shots().pace_eff - 1.6) < 1e-6
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "cmd1", "seq": 4, "issued_at": int(W.T),
            "action": {"seq": 4, "cmd": "set_overlay", "caption": False, "status": False},
        }, mtime=806)
        env.step()
        assert env.shots().overlay_caption is False and env.status().overlay_status is False
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "cmd1", "seq": 5, "issued_at": int(W.T),
            "action": {"seq": 5, "cmd": "set_role", "role": "background"},
        }, mtime=808)
        env.step()
        assert env.shots().role == "background"
        # With taste active and tour_share < 0.60, background boosts tour preference
        env.CAM.taste.spans = lua.table_from([lua.table_from({"kind": "life", "from": W.T - 100, "to": W.T})])
        assert env.remote_prefer_tour() is True
        # next_shot cuts immediately even while locked!
        env.CAM.pinned = True
        prev_label = env.CAM.cur.label
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "cmd1", "seq": 6, "issued_at": int(W.T),
            "action": {"seq": 6, "cmd": "next_shot"},
        }, mtime=810)
        assert env.step() == "moved" and env.CAM.pinned is False and env.CAM.cur.label != prev_label
        # set_mode('drama') holds last frame when no events, shows events when queued
        W.T += 1
        write_cmd(tmp, W, {
            "v": 1, "source": "stream-director", "session_id": "cmd1", "seq": 7, "issued_at": int(W.T),
            "action": {"seq": 7, "cmd": "set_mode", "mode": "drama"},
        }, mtime=812)
        env.step()
        W.T += 60
        assert env.step() == "nothing to show"
        env.add_event(lua.table_from({"x": 15, "y": 15, "z": 5, "prio": 75, "kind": "event", "key": "art9", "cat": "artifact", "label": "Artifact Forged"}))
        W.T += 1
        assert env.step() == "moved" and env.status().showing == "Artifact Forged"


if __name__ == "__main__":
    finish()
