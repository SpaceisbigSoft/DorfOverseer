"""(fix148, builder 5) Water answers that were asked again and again.

  * W4 well_rescue (an EMERGENCY: no back-off) asked every ~24 s for "no rock
    to dig a stair": the bridge says `no_way`, the brain says it and asks again
    only when the dwarf's x, y, z or the well changes.
  * W5 facts of the map (irrigation's still water, the magma below the fort,
    the moat's river level, the cavern well's floor) flagged `permanent`: held
    a game year and real hours at the same bottom level / gates.
  * S4 the shaft watcher's own shut: a real-time minimum beside the ticks.
  * X3 the whole-map water survey: a real-time floor between whole surveys.
  * water/ice_traffic: only the bodies within the bridge's 60 tiles.
  * the irrigation plug waiting on a building that is not its own: held.

    python tests/test_fix148_wells.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish, need_lua  # noqa: E402
from planner import PLANNER_CONFIG, Memory, record  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY, TICKS_PER_YEAR  # noqa: E402
import planner_wellsafe  # noqa: E402
import planner_water_facts as wf  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:  # pragma: no cover
    LuaRuntime = None

CFG = PLANNER_CONFIG
WALL0 = 1_000_000.0


# ---- W4: the rescue with no way ------------------------------------------------------------

def ws_state(tick=1000, wall=WALL0, **row):
    w = {"project_id": 7, "phase": "built", "x": 70, "y": 58, "z": 70, "hz": 63}
    st = {"id": 31, "name": "Nomal", "x": 72, "y": 59, "z": 60, "cause": "no_path", "in_cavern": True,
          "out_ticks": 2400, "out_days": 2}
    st.update(row)
    return {"date": {"year": 250, "tick": tick, "season": "spring"}, "wall_time": wall,
            "entrances": {"stranded": [st]},
            "well_safety": {"watching": True, "wells": [w], "todo": [], "log": [], "book": {}}}


def rescue_props(s, mem):
    p, n = [], []
    planner_wellsafe._well_safety_rule(s, CFG, p, n, mem)
    return [x for x in p if x.rule == "well_rescue"], n


@test("W4: a rescue the bridge answers no_way is said, not asked again at the same spot and well; "
      "asked at once when the dwarf moves or the well changes")
def _():
    mem = Memory()
    s = ws_state()
    props, _ = rescue_props(s, mem)
    assert props, "the first case is asked at once"
    record([(props[0], {"ok": False, "rejected": True, "no_way": True,
                        "error": "no rock to dig a stair through from the well's stairs down to where they stand"})],
           s, mem)
    # the next cycles (24 s each, a day on): not asked, said
    for i in range(1, 6):
        s2 = ws_state(tick=1000 + i * 1200, wall=WALL0 + 24 * i)
        props, notes = rescue_props(s2, mem)
        assert not props, [p.action for p in props]
        assert any("no way up can be dug" in n and "no rock" in n for n in notes), notes
    # moved: a new case, asked at once
    props, _ = rescue_props(ws_state(tick=9000, wall=WALL0 + 200, x=73), mem)
    assert props and props[0].action["x"] == 73
    # the well changed (its shaft dug deeper): asked again
    s3 = ws_state(tick=9000, wall=WALL0 + 200)
    s3["well_safety"]["wells"][0]["hz"] = 61
    assert rescue_props(s3, mem)[0]


@test("W4: a refusal without no_way (a danger near, a stair being dug) does not stop the rescue; a success clears it")
def _():
    mem = Memory()
    s = ws_state()
    props, _ = rescue_props(s, mem)
    record([(props[0], {"ok": False, "rejected": True, "waiting": True, "error": "a beast is 5 tiles from them"})], s, mem)
    assert rescue_props(ws_state(tick=2200, wall=WALL0 + 24), mem)[0]
    record([(props[0], {"ok": False, "rejected": True, "no_way": True, "error": "no rock"})], s, mem)
    assert not rescue_props(ws_state(tick=2200, wall=WALL0 + 24), mem)[0]
    record([(props[0], {"ok": True, "project_id": 7})], s, mem)
    assert rescue_props(ws_state(tick=2200, wall=WALL0 + 24), mem)[0]


@test("W4 lua: the rescue's refusal for a stair that can't be dug carries no_way")
def _():
    src = ((ROOT / "lua" / "ai-well-safety.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua" / "ai-well-safety-rescue.lua").read_text(encoding="utf-8"))
    assert "if not plan then return refuse(why, {no_way = true}) end" in src


# ---- W5: facts of the map ------------------------------------------------------------------

def works_state(tick=0, wall=WALL0, year=10, refused=None, gates=((50, 50, 100),), z_low=90, **over):
    s = {"date": {"year": year, "tick": tick}, "wall_time": wall, "dwarves": {"total": 60},
         "settings": {"traits": {"fortification": 100, "engineering": 0}},
         "water": {"bodies": [{"kind": "river", "tiles": 30, "nearest": {"x": 1, "y": 1, "z": 99}}],
                   "middle": {"x": 50, "y": 40, "z_low": z_low, "z_high": 100}},
         "entrances": {"entrances": [{"kind": "surface", "id": i + 1, "x": x, "y": y, "z": z}
                                     for i, (x, y, z) in enumerate(gates)]},
         "waterworks": {"works": {}, "refused": refused or {}},
         "buildings": {"workshops": {}, "furnaces": {}, "other": {}},
         "others_on_map": {}, "stocks": {"drink": 500, "prepared_meals": 500}, "farms": {"tiles": 100},
         "projects": {"open": []}, "_errors": {}}
    s.update(over)
    return s


def run_works(s, memory):
    from planner_water import _waterworks_rule
    props, notes = [], []
    _waterworks_rule(s, memory, CFG, props, notes)
    return [p for p in props if p.rule == "waterworks_moat"], notes


MOAT_NO = "the river's water is not one level under the ground at the gate (river at elevation -5, ground 0)"


@test("W5: the moat refused as a fact of the map (permanent) is held a game year AND the real hours, "
      "at the same gates; another gate is asked at once")
def _():
    mem = Memory()
    s = works_state()
    props, _ = run_works(s, mem)
    assert props, "asked first"
    record([(props[0], {"ok": False, "rejected": True, "permanent": True, "error": MOAT_NO})], s, mem)
    # the bridge's own refusal row long past its wait (a year on): still held by the fact
    old = {"moat": {"tick": 0, "why": MOAT_NO, "times": 1, "permanent": True}}
    s2 = works_state(year=10, tick=200 * TICKS_PER_DAY, wall=WALL0 + 3600, refused=old)
    props, notes = run_works(s2, mem)
    assert not props and any("fact of the map" in n for n in notes), notes
    # a game year on, but under the real hours (a fast fort): still held
    s3 = works_state(year=11, tick=10 * TICKS_PER_DAY, wall=WALL0 + 2 * 3600, refused=old)
    assert not run_works(s3, mem)[0]
    # real hours on, but not a game year: still held
    s4 = works_state(year=10, tick=100 * TICKS_PER_DAY, wall=WALL0 + 7 * 3600, refused=old)
    assert not run_works(s4, mem)[0]
    # both: asked again
    s5 = works_state(year=11, tick=10 * TICKS_PER_DAY, wall=WALL0 + 7 * 3600, refused=old)
    assert run_works(s5, mem)[0]
    # another gate (the gates' spots change): asked at once
    s6 = works_state(year=10, tick=200 * TICKS_PER_DAY, wall=WALL0 + 3600, refused=old, gates=((60, 50, 100),))
    assert run_works(s6, mem)[0]


@test("W5: a refusal not flagged permanent (or cut short) keeps the old wait only")
def _():
    mem = Memory()
    s = works_state()
    props, _ = run_works(s, mem)
    record([(props[0], {"ok": False, "rejected": True, "error": "no diggable ground for a channel"})], s, mem)
    old = {"moat": {"tick": 0, "why": "no diggable ground", "times": 1}}
    assert run_works(works_state(tick=200 * TICKS_PER_DAY, wall=WALL0 + 3600, refused=old), mem)[0]
    record([(props[0], {"ok": False, "rejected": True, "permanent": True, "later": True, "error": "x"})], s, mem)
    assert run_works(works_state(tick=200 * TICKS_PER_DAY, wall=WALL0 + 3600, refused=old), mem)[0]


@test("W5: irrigation and magma keyed on the fort's bottom level: a deeper fort is asked again")
def _():
    mem = Memory()
    s = works_state(z_low=90)
    for kind in ("irrigation", "magma"):
        p = Proposal(f"waterworks_{kind}", {"type": "water_work", "kind": kind}, "x", 5)
        record([(p, {"ok": False, "rejected": True, "permanent": True, "error": "a fact"})], s, mem)
        assert wf.map_fact_held(works_state(tick=100, wall=WALL0 + 60, z_low=90), mem, kind, CFG)
        assert not wf.map_fact_held(works_state(tick=100, wall=WALL0 + 60, z_low=85), mem, kind, CFG)
    # a success clears it
    p = Proposal("waterworks_irrigation", {"type": "water_work", "kind": "irrigation"}, "x", 5)
    record([(p, {"ok": True, "stage": "planned"})], s, mem)
    assert not wf.map_fact_held(works_state(tick=100, wall=WALL0 + 60, z_low=90), mem, "irrigation", CFG)


@test("W5: the cavern well's 'no floor over cavern water' (permanent) outlives well_retry_days: a year and real hours")
def _():
    from planner_wells_caverns import cavern_failure_now
    mem = Memory()
    s = works_state(z_low=90)
    p = Proposal("well", {"type": "place_well", "cavern": True}, "x", 5)
    why = "no floor inside the fort over cavern water with solid rock between"
    record([(p, {"ok": False, "error": why, "permanent": True})], s, mem)
    assert mem.cavern_well_failure.startswith("no floor inside"), mem.cavern_well_failure
    later = works_state(tick=60 * TICKS_PER_DAY, wall=WALL0 + 3 * 3600, z_low=90)
    assert cavern_failure_now(later, mem, CFG) == why
    # without permanent: forgotten after well_retry_days, as before
    mem2 = Memory()
    record([(p, {"ok": False, "error": why})], s, mem2)
    assert cavern_failure_now(later, mem2, CFG) == ""
    # a year and the real hours on: forgotten
    s_year = works_state(year=11, tick=10 * TICKS_PER_DAY, wall=WALL0 + 7 * 3600, z_low=90)
    assert cavern_failure_now(s_year, mem, CFG) == ""


# ---- the waterworks' Lua side --------------------------------------------------------------

def _ww():
    from lua_modules_util import module_src
    src = module_src("ai-waterworks.lua")
    fake = re.search(r'FAKE = r"""(.*?)"""', (ROOT / "tests" / "test_waterworks.py").read_text(encoding="utf-8"),
                     re.S).group(1)
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute(fake, src)


def _moat_world(lua, env, river_z=99):
    W = env.W
    T = lambda **kw: lua.table_from(kw)  # noqa: E731
    for x in range(40, 61):
        for y in range(30, 51):
            W.set(x, y, 100, T(outside=False))
    W.entrances = lua.table_from([T(x=50, y=50, z=100, id=1)])
    W.citizens = lua.table_from([T(x=50, y=40, z=100), T(x=52, y=40, z=100)])
    for y in range(52, 58):
        W.set(40, y, river_z, T(shape="FLOOR", material="RIVER", liquid=True, depth=7, outside=True))
        W.set(40, y, river_z + 1, T(shape="EMPTY", outside=True))
    W.survey = T(bodies=lua.table_from([T(kind="river", tiles=6, nearest=T(x=40, y=54, z=river_z))]))
    return W


@test("W5 lua: the moat's 'river not one level under the gate' and irrigation's 'no still, fresh water' "
      "come back permanent; another refusal does not")
def _():
    need_lua()
    lua, env = _ww()
    T = lambda **kw: lua.table_from(kw)  # noqa: E731
    _moat_world(lua, env, river_z=95)
    r = env.step("moat", T())
    assert r.rejected and "overflow or stay dry" in r.error and r.permanent is True, dict(r)
    assert env.W.saved["ai-overseer/waterworks"].refused.moat.permanent is True
    lua, env = _ww()
    W = _moat_world(lua, env)
    W.occ = T(**{"50,54,99": "a citizen"})
    r = env.step("moat", T())
    assert r.rejected and "citizen" in r.error and r.permanent is None, dict(r)
    lua, env = _ww()
    env.W.citizens = lua.table_from([T(x=50, y=40, z=100)])
    env.W.survey = T(bodies=lua.table_from([]))
    r = env.step("irrigation", T())
    assert r.rejected and "no still, fresh water" in r.error and r.permanent is True, dict(r)


@test("W5 lua: magma 'not below the fort' comes back permanent")
def _():
    need_lua()
    lua, env = _ww()
    T = lambda **kw: lua.table_from(kw)  # noqa: E731
    W = env.W
    W.citizens = lua.table_from([T(x=60, y=60, z=90)])
    W.survey = T(bodies=lua.table_from([]), magma=T(z1=95, z2=96, tiles=9, top_nearest=T(x=60, y=60, z=95)))
    r = env.step("magma", T(shop="MagmaForge"))
    assert r.rejected and "not below the fort" in r.error and r.permanent is True, dict(r)


def _to_filling(lua, env, kind="moat"):
    W = env.W
    T = lambda **kw: lua.table_from(kw)  # noqa: E731
    assert env.step(kind, T()).stage == "planned"
    assert env.step(kind, T()).stage == "digging"
    env.step(kind, T())
    wk = W.saved["ai-overseer/waterworks"].works[kind]
    W.dig_all(wk.plan.dig)
    env.step(kind, T())
    W.dig_all(wk.plan.dig2)
    assert env.step(kind, T()).stage == "building"
    env.step(kind, T())
    W.build_all()
    assert env.step(kind, T()).stage == "linking"
    assert env.step(kind, T()).stage == "filling"
    return wk


@test("plug: the work's own floodgate (and bridge) are not 'in the way'; another building waits, then is held")
def _():
    need_lua()
    lua, env = _ww()
    T = lambda **kw: lua.table_from(kw)  # noqa: E731
    W = _moat_world(lua, env)
    wk = _to_filling(lua, env)
    g, b = wk.plan.gate, wk.plan.bridge
    W.occ = T(**{f"{g.x},{g.y},{g.z}": "a building (floodgate)", f"{b.x},{b.y},{b.z}": "a building (bridge)"})
    r = env.step("moat", T())
    assert r.plug_dug, dict(r)
    # another floodgate beside the feed's water: waits, then held after PLUG_BLOCK_DAYS
    lua, env = _ww()
    W = _moat_world(lua, env)
    wk = _to_filling(lua, env)
    w0 = [c for c in wk.plan.wet.values()][0]
    W.occ = T(**{f"{w0.x},{w0.y},{w0.z}": "a building (floodgate)"})
    r = env.step("moat", T())
    assert r.waiting and "plug waits" in r.error, dict(r)
    W.tick = W.tick + (env.PLUG_BLOCK_DAYS + 1) * 1200
    r = env.step("moat", T())
    assert r.stage == "held" and "given up" in r.error and "not the work's own" in r.error, dict(r)
    # a citizen in the way only waits, however long
    lua, env = _ww()
    W = _moat_world(lua, env)
    wk = _to_filling(lua, env)
    w0 = [c for c in wk.plan.wet.values()][0]
    W.occ = T(**{f"{w0.x},{w0.y},{w0.z}": "a citizen"})
    env.step("moat", T())
    W.tick = W.tick + 100 * 1200
    r = env.step("moat", T())
    assert r.waiting and r.stage == "filling", dict(r)


# ---- S4: the shaft watcher's real-time minimum ---------------------------------------------

WATCH_ENV = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
env.NOW, env.WALL, env.MEM = 1000, 5000, {}
env.HATCH = {built = true, id = 7, closed = false}
env.HITS = {}
env.WELLS_PART_LOCALS = {abs_now = function() return env.NOW end,
  gate_mem = function(id) env.MEM[id] = env.MEM[id] or {}; return env.MEM[id] end,
  hatch_at = function() return env.HATCH end, shaft_bottom = function() return 50 end,
  job_of = function() return nil end}
env.dfhack = {timeout = function(n, unit, f) env.CB = f; return 1 end, job = {}}
env.df = {global = {cur_year_tick = 1, cur_year = 1}, job_type = {PullLever = 1}}
assert(load(src, 'ai-builder-wells-watch', 't', env))()
env.ai_halted = function() return false end
env.anchor_of = function() return {x = 10, y = 10} end
env.DATA = {list = {{kind = 'well', id = 3, z = 60, shaft_gate = {lever_id = 9, hatch_id = 7}}}}
env.watch_projects = function() return env.DATA end
env.watch_projects_saved = function() end
env.shaft_threats = function() return env.HITS end
env.pull = function() env.HATCH.closed = not env.HATCH.closed; return true end
env.well_safety_call = function() return nil end
env.os = {time = function() return env.WALL end}
return env
"""


def _watch(great=False, clock=True):
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(WATCH_ENV, (ROOT / "lua" / "ai-builder-wells-watch.lua").read_text(encoding="utf-8"))
    if not clock:
        lua.execute("local env = ...; env.os = {}", env)
    env.shaft_watch_start()
    lua.execute("local env, great = ...; env.HITS = {[1] = {u = {id = 5}, v = {great = great or nil}}}", env, great)
    env.CB()
    assert env.HATCH.closed, "shut for the danger"
    lua.execute("local env = ...; env.HITS = {}", env)
    return lua, env


@test("S4: a gate the watcher shut for a lesser danger stays shut SHAFT_MIN_SHUT_SECONDS real seconds, "
      "however many ticks pass; then it opens")
def _():
    need_lua()
    lua, env = _watch()
    sg = env.DATA.list[1].shaft_gate
    assert sg.shut_wall.t == 5000 and sg.shut_wall.tick == sg.shut_at
    env.NOW = env.NOW + 5000            # past the day's hold and the clear wait in ticks
    env.WALL = env.WALL + 30            # 30 real seconds
    assert env.shaft_hold(3, sg) > 0
    env.CB()
    assert env.HATCH.closed, "held shut by the real-time minimum"
    env.WALL = env.WALL + env.SHAFT_MIN_SHUT_SECONDS
    assert env.shaft_hold(3, sg) == 0
    env.CB()
    assert not env.HATCH.closed, "opened once the real minimum has run"


@test("S4: a great danger's shut and a fake with no os.time keep the tick holds only (fail open)")
def _():
    need_lua()
    for kw in ({"great": True}, {"clock": False}):
        lua, env = _watch(**kw)
        env.NOW = env.NOW + 5000
        env.WALL = env.WALL + 30
        env.CB()
        assert not env.HATCH.closed, kw
    # a later shut by well_shaft (a new shut_at): the old real-time mark no longer applies
    lua, env = _watch()
    sg = env.DATA.list[1].shaft_gate
    env.NOW = env.NOW + 5000
    sg.shut_at = env.NOW - 3000
    env.MEM[3].shut_at = sg.shut_at
    assert env.shaft_hold(3, sg) == 0


# ---- X3: the survey's real-time floor ------------------------------------------------------

def survey_state(tick_now, survey_tick, wall, scanning=False):
    return {"date": {"year": 0, "tick": tick_now}, "wall_time": wall,
            "water": {"tick": survey_tick, "scanning": scanning, "bodies": [],
                      "middle": {"x": 50, "y": 50, "z_low": 90, "z_high": 100}}}


def survey_props(s, mem):
    from planner_wells_water import _water_rules
    p, n = [], []
    _water_rules(s, CFG, p, n, mem)
    return [x for x in p if x.rule == "water"], n


@test("X3: a whole survey just finished is not begun again for the real hours, though a season of ticks passed; "
      "a running survey's slices go on; none yet: at once")
def _():
    mem = Memory()
    season = CFG["water_survey_ticks"]
    # finished at tick 1000 (seen now), a season of ticks later only 40 real minutes on
    assert not survey_props(survey_state(1000, 1000, WALL0), mem)[0]
    props, notes = survey_props(survey_state(1000 + season + 10, 1000, WALL0 + 2400), mem)
    assert not props and any("real hours" in n for n in notes), notes
    # the real hours on: begun
    assert survey_props(survey_state(1000 + season + 10, 1000, WALL0 + 6 * 3600 + 1), mem)[0]
    # a running survey: its slice every cycle
    props, _ = survey_props(survey_state(1000 + season + 20, 1000, WALL0 + 2400, scanning=True), Memory())
    assert props and "goes on" in props[0].reason
    # never surveyed: at once
    s = survey_state(5, None, WALL0)
    s["water"] = {"none": True}
    assert survey_props(s, Memory())[0]
    # a new survey's tick: the real hours from it
    assert not survey_props(survey_state(10 ** 6 + season + 10, 10 ** 6, WALL0 + 7 * 3600), mem)[0]
    # without memory: game ticks only, as before
    assert survey_props(survey_state(1000 + season + 10, 1000, WALL0 + 60), None)[0]


@test("X3 lua: within one survey `left` never grows (phases near -> up -> down -> join)")
def _():
    src = (ROOT / "lua" / "ai-water.lua").read_text(encoding="utf-8")
    body = src[src.index("local function left_of(job)"):src.index("-- (0.105.38 review) the near box's result into")]
    assert "job.phase == 'near'" in body and "job.phase == 'up'" in body and "job.phase == 'down'" in body


# ---- water/ice_traffic: within the bridge's radius -----------------------------------------

@test("water_traffic: a body whose nearest tile is past 60 tiles adds no level (the bridge looks 60 tiles round)")
def _():
    from planner_wells_water import _water_traffic_rule
    mid = {"x": 100, "y": 100, "z_low": 90, "z_high": 150}
    near = {"kind": "surface", "z1": 148, "z2": 150, "nearest": {"x": 130, "y": 100, "z": 150}}
    far = {"kind": "river", "z1": 140, "z2": 146, "nearest": {"x": 100, "y": 170, "z": 146}}
    s = {"water": {"middle": mid, "bodies": [near, far]}}
    p = []
    _water_traffic_rule(s, p)
    assert p and p[0].action["levels"] == [150, 149, 148] and p[0].action["radius"] == 60, p[0].action
    s["water"]["bodies"] = [far]
    p = []
    _water_traffic_rule(s, p)
    assert not p
    # a body with no nearest tile read: kept, as before
    s["water"]["bodies"] = [{"kind": "surface", "z1": 150, "z2": 150}]
    p = []
    _water_traffic_rule(s, p)
    assert p and p[0].action["levels"] == [150]


if __name__ == "__main__":
    finish()
