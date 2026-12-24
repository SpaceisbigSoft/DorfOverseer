"""(0.107.2) Twenty goblins at a fort of fifteen, day by day (brain/planner_siege_lane.py,
planner_alarm.siege_party, lua/ai-feat-siege.lua). The fort is C's, spring 251 (night of 23 Dec):
one way in under a gatehouse, three recruits, ten traps planned and none built.

    python tests/test_1072_siege.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402
import planner_siege_lane as SL  # noqa: E402
import planner_alarm as AL  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from replay_states import later  # noqa: E402

RAW = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1072/c-y251-spring.json.gz").read_bytes()))
RAW = RAW.get("state", RAW)
CAP_OFF = dict(PLANNER_CONFIG, reach_alarm_siege_min=0)


def fort(day=0, phase="calm", n=20, trolls=0, out=0, soldiers=None, merchants=0):
    """phase: calm; edge (90 tiles off, can walk in); camp (the gates shut, 25 tiles off)."""
    s = later(copy.deepcopy(RAW), day)
    e = s["entrances"]["entrances"][0]
    shut = phase == "camp"
    if phase != "calm":
        d = 25 if shut else 90
        s["others_on_map"]["threats"] = [
            {"id": 50000 + i, "name": "Troll" if i < trolls else "Goblin Axeman", "race": "TROLL" if i < trolls else "GOBLIN",
             "can_reach_dwarves": not shut, "invader": True, "hostile": True, "destroyer": i < trolls, "flier": False,
             "size": 1000000 if i < trolls else 60000, "great_danger": False, "distance_to_nearest_dwarf": d,
             "pos": {"x": e["x"] + d + i % 5, "y": e["y"] + i // 5, "z": 171}} for i in range(n)]
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 0 if shut or phase == "calm" else n
    s["entrances"]["citizens_outside"] = out
    if shut:
        s["entrances"]["armed"] = e["closed"] = True
    if soldiers is not None:
        q = s["military"]["squads"][0]
        q["members"] = q["power"]["armed"] = soldiers
        q["power"]["power"] = q["power"]["melee_power"] = 1.2 * soldiers
    if merchants:
        s["others_on_map"]["merchants"] = s["field_watch"]["merchants"] = merchants
    return s


def walk(phases, cfg=PLANNER_CONFIG, **kw):
    """[(day, phase, alarm up, the actions let go)]"""
    m, alarm, armed, day, out = Memory(), False, False, 0, []
    for phase, days in phases:
        for _ in range(days):
            day += 1
            s = fort(day, phase, **kw)
            s["civ_alert"] = alarm
            s["wall_time"] = 1_800_000_000.0 + 400 * day
            if phase != "camp":
                s["entrances"]["armed"] = armed
            planner.note_cycle(s, m)
            props, _ = planner.plan(s, m, cfg)
            allowed, _ = planner.select(props, s, m)
            planner.record([(p, {"ok": True}) for p in allowed], s, m)
            acts = [p.action for p in allowed]
            for a in acts:
                alarm = a["on"] if a["type"] == "civ_alert" else alarm
                armed = a["type"] == "arm_gates" or (armed and a["type"] != "open_gates")
            out.append((day, phase, alarm, acts))
    return out


# --- the alarm ------------------------------------------------------------------------------------

@test("twenty goblins at the map's edge for three weeks: the alarm stays up (it came down on the fourth day)")
def _():
    old = walk([("edge", 6)], CAP_OFF)
    assert old[1][2] and not old[4][2], [r[:3] for r in old]
    for kw in ({}, {"trolls": 3}, {"soldiers": 6, "out": 2}, {"soldiers": 10, "merchants": 4}):
        days = walk([("edge", 21)], **kw)
        assert all(r[2] for r in days), (kw, [r[:3] for r in days if not r[2]])


@test("alarm, gates and squads from the edge to the going: nobody sent out, nothing opened before they are gone")
def _():
    for kw in ({}, {"trolls": 3, "soldiers": 6}):
        days = walk([("edge", 2), ("camp", 26), ("calm", 5)], **kw)
        assert days[0][2] and any(a["type"] == "arm_gates" for a in days[0][3])
        for day, phase, alarm, acts in days:
            kinds = {a["type"] for a in acts}
            if phase != "calm":
                assert alarm and "open_gates" not in kinds, (day, phase, kinds)
                assert not any(a.get("kill") for a in acts), (day, acts)
        assert not days[-1][2] and any(a["type"] == "open_gates" for r in days[28:] for a in r[3])


@test("the cap still ends the alarm for a few far enemies, for a store with no drink, and after its own days")
def _():
    s = fort(0, "edge")
    ids = [t["id"] for t in s["others_on_map"]["threats"]]
    assert AL.siege_party(s, PLANNER_CONFIG, ids) == 20
    assert AL.siege_party(s, PLANNER_CONFIG, ids[:7]) == 0
    assert AL.siege_party(s, CAP_OFF, ids) == 0
    wild = copy.deepcopy(s)
    for t in wild["others_on_map"]["threats"]:
        t["invader"] = False
    assert AL.siege_party(wild, PLANNER_CONFIG, ids) == 0
    s["civ_alert"] = True
    m = Memory()
    m.ai_alert_raised = True
    AL._gov(m)["on"] = {"tick": AL.abs_tick(s) - 10 * 1200, "cause": "reach"}
    assert AL.reach_alarm_over(s, m, PLANNER_CONFIG, ids) == ""
    dry = copy.deepcopy(s)
    dry["stocks"]["drink"] = 0
    assert AL.reach_alarm_over(dry, m, PLANNER_CONFIG, ids)
    AL._gov(m)["on"]["tick"] -= 60 * 1200
    assert AL.reach_alarm_over(s, m, PLANNER_CONFIG, ids)


# --- the lane, asked for --------------------------------------------------------------------------

LANE = {"id": 1, "x": 108, "y": 149, "z": 170, "state": "possible", "length": 6, "walls": {"planned": 12, "built": 0},
        "floor": 3, "traps": {"planned": 3, "built": 0}, "free": 0, "idle": 7}


def ask(rule=SL.lane_rule, s=None, m=None, mech=0, cages=None, cfg=PLANNER_CONFIG, **row):
    s = s or fort()
    s["entrances"]["free_mechanisms"] = mech
    s["siege_lane"] = {"scanned": True, "lanes": [dict(LANE, **row)], "cages": cages or {"traps": 0, "empty": 0, "free": 0}}
    m = m or Memory()
    if not isinstance(getattr(m, "ext", None), dict):
        m.ext = {}
    out, notes = [], []
    rule(s, SimpleNamespace(memory=m, cfg=cfg, traits={}, citizens=15, rules={}, now=0), out, notes)
    return [p.action for p in out]


@test("the lane step by step: walls, idle traps taken off, mechanisms, cage traps; nothing once every tile has one")
def _():
    assert ask() == [{"type": "siege_lane", "entrance_id": 1, "step": "walls"}]
    assert ask(state="building", floor=9, free=6) == [{"type": "siege_lane", "entrance_id": 1, "step": "free", "n": 6}]
    got = ask(state="building", floor=9, free=6, idle=0)
    assert got == [{"type": "work_order", "recipe": "mechanisms", "amount": 6}], got
    assert ask(state="standing", free=6, mech=9)[0]["step"] == "traps" and ask(state="standing", free=6, mech=9)[0]["n"] == 4
    assert ask(state="standing", free=2, mech=1)[0]["n"] == 1
    assert ask(state="standing", free=0, mech=9) == []
    assert ask(state="broken")[0]["step"] == "walls"


@test("no lane work with an enemy about, the alarm up, the gate's lever not linked, a hurried fort, or switched off")
def _():
    assert ask(s=fort(0, "edge")) == [] and ask(s=fort(0, "camp")) == []
    s = fort()
    s["civ_alert"] = True
    assert ask(s=s) == []
    s = fort()
    s["entrances"]["entrances"][0]["bridges_unworked"] = [90]
    assert ask(s=s) == []
    s = fort()
    s["others_on_map"].pop("threats")                       # unread is no "nobody about"
    assert ask(s=s) == []
    assert ask(cfg=dict(PLANNER_CONFIG, siege_lane_on=False)) == []
    m = Memory()
    m.ext = {}
    ask(m=m)
    SL.record({"type": "siege_lane", "step": "walls"}, {"ok": False, "error": "no room"}, m, SL.abs_tick(fort()))
    assert ask(m=m) == [] and ask(m=m, s=fort(15))[0]["step"] == "walls"


@test("cages: made for the cage traps that have none (a full one was the only thing that ever asked)")
def _():
    got = ask(SL.cage_rule, state="standing", traps={"planned": 6, "built": 4}, cages={"traps": 4, "empty": 4, "free": 1})
    assert got == [{"type": "work_order", "recipe": "wooden_cage", "amount": 5}], got
    assert ask(SL.cage_rule, state="standing", cages={"traps": 4, "empty": 0, "free": 3}) == []
    assert ask(SL.cage_rule, cages={"traps": 4, "empty": 4, "free": 0},
               cfg=dict(PLANNER_CONFIG, siege_cages_on=False)) == []


@test("in the whole plan: the lane goes through as defence, and no trap round the stair while it wants some")
def _():
    s = fort(1)
    s["siege_lane"] = {"scanned": True, "lanes": [LANE], "cages": {"traps": 0, "empty": 0, "free": 0}}
    s["entrances"]["free_mechanisms"] = 9
    props, _ = planner.plan(s, Memory())
    lane = [p for p in props if p.rule == "siege_lane"]
    assert lane and not any(p.action.get("type") == "place_traps" for p in props), [p.rule for p in props]
    import hold_classes
    assert hold_classes.step_class(lane[0]) == "defence"
    s["siege_lane"] = {}
    props, _ = planner.plan(s, Memory())
    assert any(p.action.get("type") == "place_traps" for p in props)


# --- the lane, in the game's side -----------------------------------------------------------------

def rig(rows=None, wide=40):
    """The real ai-gates over a flat map: the hatch at x10 y8 z2, its stair down two levels, the
    corridor east (x11-13), the bridge at x14, the lane from x15."""
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    src = (ROOT / "tests" / "test_gates.py").read_text(encoding="utf-8")
    g: dict = {"LuaRuntime": LuaRuntime, "module_src": module_src}
    exec(src[src.index("HARNESS = r"):src.index("# One level.")], g)
    lua, gates, world = g["LUA"], g["M"], g["W"]
    top = rows or (["o" * wide] * 8 + ["o" * 10 + "t" + "o" * (wide - 11)] + ["o" * wide] * 10)
    low = ["#" * wide] * 7 + ["#" * 9 + "..." + "#" * (wide - 12), "#" * 9 + ".s." + "#" * (wide - 12),
                              "#" * 9 + "..." + "#" * (wide - 12)] + ["#" * wide] * 9
    world.map = lua.table_from({z: lua.table_from(dict(enumerate(r))) for z, r in ((0, low), (1, low), (2, top))})
    lua.execute("local M, w = ...; M.map_size = function() return w, 19, 3 end", gates, wide)
    gates.lid_hatch = lua.eval("function() return {x = 10, y = 8, z = 2} end")
    gates.wing_keepouts = lua.eval("function() return {} end")
    gates.ai_planned_building = lua.eval("function(b) return b ~= nil end")
    gates.GATES = lua.table_from({"scanned": True, "entrances": lua.table_from({1: lua.table_from(
        {"id": 1, "x": 10, "y": 8, "z": 1, "gatehouse": "standing",
         "gatehouse_bridge": lua.table_from({"x": 14, "y": 8, "z": 2})})})})
    env = lua.execute(r"""
    local G, util_src, src = ...
    local store, blds = {}, {}
    local U = {site_get = function(k, d) return store[k] or d end, site_put = function(k, v) store[k] = v end,
               now_tick = function() return 5000 end, item_unfree = function() return nil end}
    local env = setmetatable({}, {__index = _G})
    env.reqscript = function(n) return n == 'ai-util' and U or G end
    env.dfhack = {buildings = {deconstruct = function(b) for k, v in pairs(blds) do if v.b == b then blds[k] = nil end end end}}
    env.df = {}
    assert(load(src, 'ai-feat-siege', 't', env))()
    env.building_on = function(x, y, z) return blds[x .. ',' .. y .. ',' .. z] end
    env.placed = {}
    env.place = function(what, x, y, z)
      table.insert(env.placed, {what, x, y, z})
      blds[x .. ',' .. y .. ',' .. z] = {kind = what == 'Cw' and 'Construction' or 'Trap', trap = 'CageTrap',
                                         built = false, begun = false, b = {id = #env.placed}}
      return true
    end
    env.blds = blds
    env.reset = function() env.LAST = nil end
    return env
    """, gates, "", (ROOT / "lua" / "ai-feat-siege.lua").read_text(encoding="utf-8"))
    return lua, gates, world, env


def row_of(env):
    env.reset()
    return env.FEATURE.sections.siege_lane().lanes[1]


@test("lua: six tiles between two walls in front of the bridge, traps from the hatch out, idle traps freed")
def _():
    need_lua()
    lua, _, world, env = rig()
    r = row_of(env)
    assert (r.state, r.length, r.walls.planned, r.floor, r.free) == ("possible", 6, 12, 3, 3), dict(r)

    def act(**a):
        return env.FEATURE.actions.siege_lane(lua.table_from(dict(a, entrance_id=1)))
    assert act(step="walls", dry_run=True).walls == 12 and len(env.placed) == 0
    assert act(step="walls").walls == 12
    walls = {tuple(p.values())[1:3] for p in env.placed.values()}
    assert walls == {(x, y) for x in range(15, 21) for y in (7, 9)}, walls
    r = row_of(env)
    assert (r.state, r.floor, r.free) == ("building", 9, 9), dict(r)
    assert act(step="traps", n=4).traps == 4
    assert [tuple(p.values()) for p in list(env.placed.values())[12:]] == [("Tc", x, 8, 2) for x in (11, 12, 13, 15)]
    assert row_of(env).free == 5
    # the traps round the stair's foot: off, but not one a mechanic has begun
    lua.execute("""local B = ...
      B['9,7,1'] = {kind = 'Trap', trap = 'WeaponTrap', built = false, begun = false, b = {}}
      B['11,9,1'] = {kind = 'Trap', trap = 'WeaponTrap', built = false, begun = true, b = {}}
      B['9,9,1'] = {kind = 'Trap', trap = 'Lever', built = false, begun = false, b = {}}""", env.blds)
    assert row_of(env).idle == 1
    assert act(step="free", n=8).freed == 1 and row_of(env).idle == 0
    assert not act(step="free").ok
    # built: the walls stand; one torn down: broken, and only it placed again
    top = list(world.map[2].values())
    for y in (7, 9):
        top[y] = top[y][:15] + "#" * 6 + top[y][21:]
    world.map[2] = lua.table_from(dict(enumerate(top)))
    lua.execute("local B = ...; for k, v in pairs(B) do if v.kind == 'Construction' then B[k] = nil end end", env.blds)
    assert row_of(env).state == "standing"
    top[7] = top[7][:17] + "o" + top[7][18:]
    world.map[2] = lua.table_from(dict(enumerate(top)))
    assert row_of(env).state == "broken" and act(step="walls").walls == 1


@test("lua: shorter where the ground ends, none where it can't be three long or would close the way off the map")
def _():
    need_lua()
    base = ["o" * 40] * 8 + ["o" * 10 + "t" + "o" * 29] + ["o" * 40] * 10
    cut = list(base)
    cut[8] = cut[8][:21] + "w" + cut[8][22:]                    # water on the line at x21
    _, _, _, env = rig(cut)
    assert (row_of(env).state, row_of(env).length) == ("possible", 4)
    cut[8] = base[8][:18] + "#" + base[8][19:]
    _, _, _, env = rig(cut)
    r = row_of(env)
    assert r.state == "none" and "x18 y8" in r.why, dict(r)
    # a yard whose one gap (x16 y6) the lane's own wall would fill
    yard = [list(r) for r in base]
    for x in range(14, 24):
        yard[6][x] = yard[10][x] = "#"
    for y in range(6, 11):
        yard[y][23] = "#"
    yard[7][14] = yard[9][14] = "#"
    yard[6][16] = "o"
    _, _, _, env = rig(["".join(r) for r in yard])
    r = row_of(env)
    assert r.state == "none" and "close the way" in r.why, dict(r)


@test("w1-clash: the lane stops short of the ground where the wagons turn into the depot's road, no farther off")
def _():
    need_lua()
    lua, gates, _, env = rig()
    gates.wing_keepouts = lua.eval("function() return {{x1 = 21, y1 = 7, x2 = 21, y2 = 7, kind = 'road'}, "
                                   "{x1 = 21, y1 = 8, x2 = 21, y2 = 8, kind = 'road'}} end")
    r = row_of(env)
    assert (r.state, r.length) == ("possible", 4), dict(r)


if __name__ == "__main__":
    finish()
