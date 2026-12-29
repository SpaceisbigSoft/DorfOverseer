"""(0.110 2.1) A cavern well's hatch by reach: lua/ai-shaft-reach.lua, the watcher in ai-builder-wells-watch.lua and
planner_shaft_reach.py. Every speed against the watcher's real beat.  python tests/test_110_water_reach.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

GAME = r"""
local watch_src, reach_src = ...
local env = setmetatable({}, {__index = _G})
env.NOW, env.HATCH, env.PULLS, env.UNITS, env.FEAT, env.HALTED, env.MEM, env.SAVED = 0, {id = 7, built = true, closed = false}, 0, {}, {}, false, {}, {}
env.WELLS_PART_LOCALS = {STAIR_DOWN_SHAPE = {}, shaft_bottom = function() return 40 end, hatch_at = function() return env.HATCH end,
  job_of = function() return nil end, free_mechanism_count = function() return 0 end, shaft_kept = function() return true end,
  abs_now = function() return env.NOW end, gate_mem = function(id) env.MEM[id] = env.MEM[id] or {}; env.SHAFT_WATCH.gates = env.MEM; return env.MEM[id] end}
env.ez = function(z) return z end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {job_type = {PullLever = 1}, creature_raw = {find = function(r) return r end},
  global = {cur_year = 1, cur_year_tick = 0, world = {units = {active = env.UNITS}}}}
env.dfhack = {onStateChange = {}, persistent = {getSiteData = function(k, d) return env.SAVED[k] or d end, saveSiteData = function(k, v) env.SAVED[k] = v end},
  timeout = function(n, _, f) env.CB = f; return 1 end, timeout_active = function() return env.CB ~= nil end,
  units = {isActive = function() return true end, isDead = function(u) return u.dead == true end, isCitizen = function() return false end,
    isDanger = function() return true end, isGreatDanger = function(u) if u.broken then error('unread') end return u.great end,
    isAnimal = function() return false end, isFortControlled = function() return false end, isTame = function() return false end,
    isHidden = function(u) return u.hid == true end, getReadableName = function(u) return u.name or 'a beast' end},
  maps = {getTileBlock = function(x, y, z) local f = env.FEAT[z]; return {global_feature = f or 7} end}}
env.SC_MAP_UNLOADED = 1
env.PART = {}
env.reqscript = function(n)
  if n == 'ai-shaft-reach' then return env.R end
  if n == 'ai-status' then return {is_halted = function() return env.HALTED end} end
  error('no ' .. n)
end
env.R = setmetatable({}, {__index = env})
env.R.BUILDER = env
assert(load(reach_src, 'ai-shaft-reach', 't', env.R))()
assert(load(watch_src, 'ai-builder-wells-watch', 't', env))()
env.anchor_of = function() return {x = 100, y = 100} end
env.DATA = {list = {{kind = 'well', id = 3, z = 60, shaft_gate = {lever_id = 9, hatch_id = 7}}}}
env.watch_projects = function() return env.DATA end
env.watch_projects_saved = function() end
env.pull = function() env.HATCH.closed = not env.HATCH.closed; env.PULLS = env.PULLS + 1; return true end
env.well_safety_call = function() return nil end
function env.unit(x, y, z, speed, flier, hid, grasp)
  local part = {[0] = {}, [1] = {}, [2] = {}, [3] = {}, [4] = {}}
  local g = {{full_speed = speed}, {full_speed = speed * 3}}
  part[0] = {{full_speed = 2900}}
  part[1] = g
  return {id = 5, great = true, hid = hid, flags1 = {}, pos = {x = x, y = y, z = z}, enemy = {caste_flags = {FLIER = flier}},
    race = {caste = {[0] = {flags = {}, body_info = {gait_info = part, body_parts = {{flags = {GRASP = grasp}}}}}}}, caste = 0}
end
function env.put(u) for i = #env.UNITS, 1, -1 do env.UNITS[i] = nil end; if u then env.UNITS[1] = u end end
return env
"""


def game(on=True):
    need_lua()
    lua = LuaRuntime(unpack_returned_tuples=True)
    r = lambda n: (ROOT / "lua" / n).read_text(encoding="utf-8")  # noqa: E731
    e = lua.execute(GAME, r("ai-builder-wells-watch.lua"), r("ai-shaft-reach.lua"))
    e.R.set(on)
    e.shaft_watch_start()
    return e


def fly(e, way, speed, phase, start=170, actual=1.0, flier=True, hid=False):
    """A beast comes straight at the hatch (x100 y100 z40) at `speed` ticks per 100 tiles, the watcher's beat beginning
    at `phase`: (the tick the hatch shut, the tick the beast is at it)."""
    dx, dy, dz = way
    e.HATCH.closed, e.NOW = False, 0
    e.MEM[3] = None                                        # (another day: nothing pulled a moment ago)
    e.shaft_watch_start()
    n = start if not dz else 39                            # (a lower cavern floor is 39 levels down at most here)
    per = speed / 100 / actual
    u = e.unit(100 + dx * n, 100 + dy * n, 40 - (dz * n if dz else 1), speed, flier, hid, True)
    e.put(u)
    arrive = n * per
    shut, t = None, phase
    while t <= arrive + 100:
        left = max(0, n - int(t / per))
        u.pos.x, u.pos.y, u.pos.z = 100 + dx * left, 100 + dy * left, 40 - (dz * left if dz else (1 if left else 0))
        e.NOW = int(t)
        e.CB()
        if e.HATCH.closed:
            shut = t
            break
        t += 100
    e.put(None)
    return shut, arrive


SPEEDS = (100, 120, 150, 200, 293, 400, 521, 711, 900, 1900)


@test("every speed, every beat, along the lake: the hatch is shut before the beast is at it, never later than the old ranges")
def _():
    new, old = game(True), game(False)
    late_old = 0
    for speed in SPEEDS:
        for way in ((1, 0, 0), (-1, 1, 0), (0, -1, 0)):
            for phase in (1, 25, 50, 75, 100):
                shut, there = fly(new, way, speed, phase)
                was, _t = fly(old, way, speed, phase)
                assert shut is not None and shut < there, (speed, way, phase, shut, there)
                assert was is None or shut <= was, (speed, way, phase, shut, was)
                late_old += was is None or was >= there
                for hid in (False, True):               # a climber, in sight or not (merged review 3)
                    shut, there = fly(new, way, speed, phase, flier=False, hid=hid)
                    was, _t = fly(old, way, speed, phase, flier=False, hid=hid)
                    assert shut is not None and shut < there and (was is None or shut <= was), (speed, way, phase, hid)
    assert late_old, "the old ranges alone are too short for the fastest: what the reach is for"


@test("half as fast again as its raws say, or one look missed: still shut in time")
def _():
    e = game(True)
    for speed in (200, 293, 400, 900):
        for phase in (1, 50, 100):
            shut, there = fly(e, (1, 0, 0), speed, phase, actual=1.5)
            assert shut < there, (speed, phase)
            shut, there = fly(e, (1, 0, 0), speed, phase)
            assert shut + 100 < there, (speed, phase, "a missed look")


@test("from right below, through blocks of no known cavern (review 3): 16 levels under the hatch it is seen; a verdict "
      "that is clear and the watcher that shuts can't both be right about one place")
def _():
    e = game(True)
    for z in range(1, 39):
        e.FEAT[z] = -1
    e.HATCH.closed = False
    e.put(e.unit(100, 100, 24, 400, True, False, True))
    e.CB()
    assert e.HATCH.closed
    lua_w = lambda: e.unit(0, 0, 0, 1, False, False, False).pos  # noqa: E731  (a fresh table)
    for x in range(100, 260, 7):
        for z in (39, 24, 5):
            u = e.unit(x, 100, z, 400, True, False, True)
            e.put(u)
            at = lua_w()
            at.x, at.y, at.z, at.hz = 100, 100, 60, 40
            clear = e.R.verdict(at, False).clear
            e.HATCH.closed = False
            e.CB()
            assert clear == (not e.HATCH.closed), (x, z, clear)


@test("which beasts count: a flier; a hidden climber; one in sight at one look only; not one that only walks, nor one "
      "of another cavern, caged, or above the well; one unread: no verdict")
def _():
    e = game(True)

    def verdict(u):
        e.put(u)
        at = e.unit(0, 0, 0, 1, False, False, False).pos
        at.x, at.y, at.z, at.hz = 100, 100, 60, 40
        return e.R.verdict(at, False)
    assert not verdict(e.unit(150, 100, 35, 293, True, False, False)).clear
    assert not verdict(e.unit(150, 100, 35, 293, False, True, True)).clear
    assert verdict(e.unit(150, 100, 35, 293, False, True, False)).clear, "it can't climb"
    assert not verdict(e.unit(150, 100, 35, 293, False, False, True)).clear
    assert verdict(e.unit(160, 100, 35, 293, False, False, True)).clear and not verdict(e.unit(160, 100, 35, 293, False, True, True)).clear
    assert verdict(e.unit(150, 100, 70, 293, True, False, True)).clear
    e.FEAT[35] = 9
    assert verdict(e.unit(150, 100, 35, 293, True, False, True)).clear
    e.FEAT[35] = 7
    u = e.unit(150, 100, 35, 293, True, False, True)
    u.broken = True
    v = verdict(u)
    assert not v.read and not v.clear
    e.R.set(False)
    v = verdict(e.unit(180, 100, 35, 293, True, False, True))
    assert v.on is False and not v.clear and not v.read


@test("switched off: the watcher as before, a flier 60 tiles off shuts nothing and a halted AI none; on: a halted AI's open "
      "hatch is still shut before a great beast, and never opened; (0.119 n4) short of water no less")
def _():
    for on in (False, True):
        e = game(on)
        far = e.unit(160, 100, 35, 293, True, False, True)
        e.put(far)
        e.CB()
        assert e.HATCH.closed is on
        e.HATCH.closed = False
        e.HALTED = True
        e.CB()
        assert e.HATCH.closed is on
        if on:
            e.put(None)
            for i in range(1, 9):
                e.NOW = i * 5000
                e.CB()
            assert e.HATCH.closed, "a halted AI opens nothing"
            e.HALTED = False
            e.CB()
            assert not e.HATCH.closed
            e.SHAFT_WATCH.dry = True
            e.put(far)
            e.CB()
            assert e.HATCH.closed, "60 tiles are two looks: `dry` waited for 40 (0.119 n4: one shaft by a spell instead)"


# --- the brain ------------------------------------------------------------------------------------------

import test_g2_well_shaft as G  # noqa: E402
from planner_shaft_reach import reach_release  # noqa: E402

CLEAR = {"on": True, "read": True, "clear": True, "great": [{"id": 1, "name": "Paddlecrevice", "d": 150, "need": 89}]}
COMING = {"on": True, "read": True, "clear": False, "great": [{"id": 1, "name": "Paddlecrevice", "d": 80, "need": 114}]}


def switched(on):
    class S:
        def __enter__(self):
            self.was = PLANNER_CONFIG["water_shaft_reach_on"]
            PLANNER_CONFIG["water_shaft_reach_on"] = on

        def __exit__(self, *a):
            PLANNER_CONFIG["water_shaft_reach_on"] = self.was
    return S()


@test("the brain: a shaft no beast can reach in time is let go though the beast lives in its layer; the others kept; off: all kept")
def _():
    s = G.bstate(G.bgate(1, 100, reach=dict(COMING)), G.bgate(2, 160, reach=dict(CLEAR)), threats=[G.paddle(80)], wells=2)
    with switched(True):
        p, _n = G.run(s)
        assert len(p) == 1 and p[0].action["keep_shut"] == [1] and p[0].action["close"] is False
        assert "150 tiles off" in p[0].reason, p[0].reason
        for bad in ({"read": False}, {"on": False}, {"clear": False}):
            assert not reach_release([G.bgate(2, 160, reach={**CLEAR, **bad})], {2: {}})
        for bad in ({"watching": False}, {"watch_error": "x"}, {"cancelled": True}):
            assert not reach_release([G.bgate(2, 160, reach=dict(CLEAR), **bad)], {2: {}})
        assert not reach_release([G.bgate(2, 160)], {2: {}}), "an older bridge"
    with switched(False):
        p, _n = G.run(s)
        assert p[0].action["keep_shut"] == [1, 2] and p[0].action["reach"] is False


@test("the brain: (0.119 n4) thirst opens nothing over a great beast unless water_shaft_spell_on is set (it opened the farthest shaft to 40 "
      "tiles by looks 100 ticks apart); set: one spell for the farthest; none with a beast within 65")
def _():
    def row(pid, x, d):
        near = {"id": 1, "name": "Paddlecrevice", "d": d, "reach": 114, "great": True, "flier": True, "mobile": True, "by_reach": True}
        reach = {**COMING, "great": [{"id": 1, "name": "Paddlecrevice", "d": d, "need": 114}], "close": {"close": False}}
        return G.bgate(pid, x, reach=reach, watch_near=near)
    s = G.bstate(row(1, 100, 60), row(2, 160, 90), threats=[G.paddle(60)], wells=2, patients=1)
    s["thirst"] = {"list": [dict(G.THIRSTY, timer=36000, level="thirsty")]}
    with switched(True):
        p, _n = G.run(s)
        assert [x.action["keep_shut"] for x in p] == [[1, 2]] and "spell" not in p[0].action and "dry" not in p[0].action, [x.action for x in p]
    PLANNER_CONFIG["water_shaft_spell_on"] = True
    try:
        p, _n = G.run(s)
        assert len(p) == 1 and p[0].action["keep_shut"] == [1] and p[0].action["spell"] == 2 and "dry" not in p[0].action, [x.action for x in p]
        s["projects"]["well_lids"][1] = row(2, 160, 64)
        p, _n = G.run(s)
        assert all(x.action["keep_shut"] == [1, 2] and "spell" not in x.action for x in p), [x.action for x in p]
    finally:
        PLANNER_CONFIG["water_shaft_spell_on"] = False
    with switched(False):
        for g in s["projects"]["well_lids"]:
            g["watch_near"] = None
        p, _n = G.run(s)
        assert p[0].action["keep_shut"] == [1, 2], "as before: only the dehydrated"


if __name__ == "__main__":
    finish()
