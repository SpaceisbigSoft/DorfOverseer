"""(0.119 n5 alarm) Shut in, life goes on: old fort A, 18 Galena 258 to 260 (/tmp/ev5/longA, 29 Dec).

A hill titan that hurls fire stood outside for two and a half years, able to walk to nobody in any report, and the alarm stood 396, 231 and
72 days on end: `walled_ids` left out whoever breathes fire and any fort with a way in held by a hatch alone, and the fort's own
archers at their post counted as citizens outside.

    python tests/test_119_n5_alarm.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import alarm_year as Y  # noqa: E402  (puts brain/ on the path)
from harness import finish, skip, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
import planner_alarm as A  # noqa: E402
import planner_alarm_held as H  # noqa: E402
import planner_alarm_walled as W  # noqa: E402
import planner_army as AR  # noqa: E402
from features import f_alarm as F  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

CFG = {**PLANNER_CONFIG, **F.CONFIG}
OFF = dict(CFG, alarm_shutin_on=False)
DAY = 1200
T = 16485
# the two ways in and the titan's own row, as the reports of 258 to 260 have them
WAYS = [{"id": 1, "kind": "surface", "closed": True, "equipment": [{"id": 490, "kind": "hatch"}], "outer": [], "bridges_unworked": [],
         "x": 133, "y": 127, "z": 165},
        {"id": 2, "kind": "surface", "closed": True, "equipment": [{"id": 82, "kind": "hatch"}], "outer": [{"id": 92, "kind": "bridge"}],
         "bridges_unworked": [], "x": 108, "y": 149, "z": 170}]
TITAN = {"id": T, "name": 'Smangba "Scalyvalley the Whisker of Ferns", Hill Titan', "great_danger": True, "destroyer": True, "breath": ["fire", "web"],
         "fire_breather": True, "fire_how": "fireball", "kinds": ["Titan"], "layer": "upper_levels", "can_reach_dwarves": False, "size": 1000000,
         "hostile": True, "facts": True, "trap_avoid": True, "distance_to_nearest_dwarf": 97, "pos": {"x": 7, "y": 237, "z": 177}}


def state(day=0.0, gap=None, up=True, out=0, stranded=0, **titan):
    s = Y.base(90)
    tick = 200 * DAY + int(day * DAY)
    s["date"].update(year=259, tick=tick)
    s["wall_time"] = 1e6 + day * 25
    s["entrances"].update(entrances=copy.deepcopy(WAYS), armed=True, citizens_outside=out, stranded=[], stranded_total=stranded,
                          interior={"group": 1, "x": 133, "y": 127, "z": 160})
    t = dict(TITAN, **titan)
    if gap is not None:
        t["pos"] = {"x": 133 + gap, "y": 127, "z": 165}
    s["others_on_map"].update(threats=[t], threats_that_can_reach_dwarves=0)
    s["civ_alert"], s["civ_alert_ready"] = up, True
    s["beast_held"] = [T]
    s["alarm_foes"] = {"n": 1, "watch": {str(T): "here"}, "lurk": 0}
    return s


def raised(at=0.0):
    m = Memory()
    m.ai_alert_raised = True
    A.note_alarm_change(m, abs_tick(state(at)), True, "1 threat(s) can reach the dwarves")
    return m


def down_on(m, cfg, days=30, step=0.25, **kw):
    for i in range(int(days / step)):
        d = i * step
        s = state(d, **{k: v(d) if callable(v) else v for k, v in kw.items()})
        H.note(s, m, cfg)
        if H.held_over(s, m, cfg):
            return d
    return None


def _down(s):
    m = Memory()
    now = abs_tick(s)
    m.alarm_gov = {"reach_capped": now - 2 * DAY, "held_down": now - 2 * DAY, "last_off": {"tick": now - 100, "wall": s["wall_time"] - 5, "back": 0}}
    return m


@test("the titan of fort A, 45 tiles or more from both ways in: the alarm down after two days; switched off (and before): never")
def _():
    assert down_on(raised(), CFG) == 2, "two days with everybody in"
    assert down_on(raised(), OFF) is None


@test("one to three archers at their post off the map of the inside (nobody shut out) don't keep it up; one shut out does for seven days; more of them begin it anew")
def _():
    assert down_on(raised(), CFG, out=lambda d: 1 + int(d) % 3) == 2
    assert down_on(raised(), CFG, out=1, stranded=1) == 9
    assert down_on(raised(), CFG, out=5, stranded=lambda d: 1 if d < 5 else 2) == 14
    assert down_on(raised(), CFG, out=1, stranded=None) == 9, "an older bridge without the count: whoever is outside"


@test("nearer than 45 tiles to a way it can harm it stays up; the mark while it is down is 30, so it doesn't turn in between")
def _():
    assert down_on(raised(), CFG, gap=40) is None
    assert W.walled_ids(state(gap=40, up=False), CFG) == {T} and W.walled_ids(state(gap=30, up=False), CFG) == set()
    assert W.walled_ids(state(gap=46), CFG) == {T} and W.walled_ids(state(gap=45), CFG) == set()


@test("never with it able to walk in, a way open or without gear, a flier, one hidden, inside, its place unread, or squads to go out at it")
def _():
    for kw in ({"can_reach_dwarves": True}, {"can_reach_dwarves": None}, {"flier": True}, {"hidden": True}, {"inside": True}, {"pos": None}):
        assert W.walled_ids(state(**kw), CFG) == set(), kw
    for change in ({"closed": False}, {"equipment": []}, {"bridges_unworked": [1]}):
        s = state()
        s["entrances"]["entrances"][0].update(change)
        assert W.walled_ids(s, CFG) == set(), change
    s = state()
    s["beast_held"] = []
    assert W.walled_ids(s, CFG) == set()


@test("a troll at a raised bridge harms nothing; at the hatch it does; one that burns, at either")
def _():
    s = state(up=False, great_danger=False, breath=None, fire_breather=False, name="Troll")
    t = s["others_on_map"]["threats"][0]
    t["pos"] = {"x": 108, "y": 152, "z": 170}
    s["entrances"]["entrances"][0].update(x=300)
    assert W.walled_ids(s, CFG) == {T} and W.watch_for(s, _down(s), CFG)["held"]["ways"] == [[300, 127, 165, T]]
    t.update(fire_breather=True)
    assert W.walled_ids(s, CFG) == set()


@test("up again at once, minutes after it came down and past every hold: within 30 tiles of the hatch, though near no dwarf")
def _():
    for gap, up in ((31, False), (30, True), (5, True)):
        s = state(gap=gap, up=False)
        props, notes = [], []
        A.govern_alarm(s, _down(s), CFG, props, notes)
        assert [p.action for p in props if p.rule == "threat_alert"] == ([A.ON] if up else []), (gap, props, notes)
    assert A.alarm_cause(props[0].reason)[0] == "reach", "each time it comes back the next hold is twice as long"
    s = state(gap=5, up=False)
    assert not W.raise_for_way(s, _down(s), OFF) and not W.raise_for_way(s, Memory(), CFG)


@test("overhead, near the dwarves and far from the ways: the alarm stays down and the squads don't hide")
def _():
    s = state(up=False, distance_to_nearest_dwarf=12)
    from planner_core import reachable_threats
    ids = reachable_threats(s, {}, CFG)
    import planner_gates as G
    real, G._lockdown = G._lockdown, lambda _m: {"new": abs_tick(s) - 30 * DAY}
    try:
        assert ids == [T] and A.reach_raise_held(s, _down(s), CFG, ids) and not A.reach_raise_held(s, _down(s), OFF, ids)
    finally:
        G._lockdown = real
    assert AR.hiding(s, _down(s), CFG) == (False, []) and AR.hiding(s, _down(s), OFF)[0] is True
    assert AR.hiding(state(gap=20, up=False, distance_to_nearest_dwarf=12), _down(s), CFG)[0] is True


@test("squads home from a raid to shut gates: the alarm goes up to call them, once in fourteen days, and not for those known")
def _():
    s = state(up=False, out=4, stranded=4)
    m = _down(s)
    assert H.OUT_WHY in H.out_raise(s, m, CFG)
    m.alarm_gov["out_raise"] = abs_tick(s) - DAY
    assert not H.out_raise(s, m, CFG)
    m.alarm_gov.update(out_raise=None, out={"n": 4, "since": abs_tick(s) - 8 * DAY})
    assert not H.out_raise(s, m, CFG)
    s = state(up=False, out=3, stranded=0)
    assert not H.out_raise(s, _down(s), CFG), "archers at their post"


class Ctx:
    def __init__(self, m, cfg):
        self.memory, self.cfg = m, cfg


@test("the game's own watch is told the ways and the marks while the alarm is down, once, again after a reload, and ended after")
def _():
    s = state(up=False)
    s["alarm_foes"] = {"n": 0, "watch": {}, "lurk": 0}
    m = _down(s)

    def ask(mem=m, cfg=CFG):
        props = []
        F.watch_rule(s, Ctx(mem, cfg), props, [])
        return [p.action for p in props]
    want = {"type": "alarm_watch", "ids": [T], "held": {"ways": [[133, 127, 165, T], [108, 149, 170, T]], "near": 30, "home": [133, 127, 160]}}
    assert ask() == [want], ask()
    s["alarm_foes"] = {"n": 1, "watch": {str(T): "here"}, "lurk": 0, "held": f"30;133,127,160;133,127,165,{T};108,149,170,{T}"}
    assert ask() == []
    s["alarm_foes"].pop("held")
    assert ask() == [want]
    s["others_on_map"]["threats"] = []
    assert ask() == [{"type": "alarm_watch", "ids": []}]


@test("the alarm down with it outside: no mission opens a gate and no tree is marked; with it gone both go")
def _():
    from planner_missions_way import gate_danger
    from features import f_wood as FW
    from types import SimpleNamespace
    need, FW.wood_need = FW.wood_need, lambda *_a: (0, 100)
    real, FW.section = FW.section, lambda s: {"open": 0, "near_open": 0, "near_trees": 5, "near_all": 0}
    try:
        def marks(s, cfg):
            props = []
            FW._wood_rule(s, SimpleNamespace(memory=_down(s), cfg={**FW.CONFIG, **cfg}), props, [])
            return any(p.rule == "fell_near" for p in props)
        for s, there in ((state(up=False), True), (state(up=False), False)):
            s.setdefault("diplomacy", {})["tree_cap"] = 0
            if not there:
                s["others_on_map"]["threats"] = []
            assert bool(gate_danger(s, CFG, _down(s))) is there and marks(s, CFG) is not there, there
    finally:
        FW.section, FW.wood_need = real, need


LUA = """
local src = ...
walk, unit, up, sounds, dead = {}, {id = 16485, pos = {x = 200, y = 127, z = 165}, flags1 = {}}, 0, 0, false
df = {global = {plotinfo = {alerts = {civ_alert_idx = 0}}}, unit = {find = function(id) return id == unit.id and unit or nil end}}
dfhack = {units = {isDead = function() return dead end}, maps = {getWalkableGroup = function(p) return p == unit.pos and (walk.u or 0) or 1 end}}
xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
reqscript = function(n) return {name_of = function() return 'Scalyvalley' end} end
E = setmetatable({}, {__index = _G})
assert(load(src, 'held', 't', E))()
answer = true
function beat(now)
    E.look(now, function(ep) sounds = sounds + 1; last = ep; if answer then ep.alarm_tick = now end end)
    return sounds
end
"""


@test("lua ai-held-watch: quiet at 31 tiles, the alarm at 30; asked again till it went; on the fort's ground however far; quiet when dead, up, or ended")
def _():
    if LuaRuntime is None:
        skip("lupa isn't installed")
    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute(LUA, module_src("ai-held-watch.lua"))
    G, E = L.globals(), L.globals().E
    h = L.eval("{ways = {{133, 127, 165}, {108, 149, 170}}, near = 30, home = {133, 127, 160}}")

    def tell():
        E.set(L.table_from([T]), E.read(h))
    tell()
    assert E.sig() == "30;133,127,160;133,127,165;108,149,170"
    G.unit.pos.x = 164
    assert G.beat(50) == 0
    G.unit.pos.x, G.answer = 163, False
    assert G.beat(100) == 1 and G.beat(150) == 2 and all(G.beat(200 + i) for i in range(1, 30)) and G.beat(260) and G.last.id == T
    G.answer = True
    n = G.sounds
    assert n > 20 and G.beat(300) == n + 1 and E.sig() is None and G.beat(350) == n + 1
    G.sounds = 3
    tell()
    G.unit.pos.x = 290
    assert G.beat(300) == 3
    G.walk.u = 1
    assert G.beat(350) == 4
    tell()
    G.dead = True
    assert G.beat(400) == 4
    G.dead = False
    G.df["global"].plotinfo.alerts.civ_alert_idx = 1
    assert G.beat(450) == 4
    E.set()
    assert E.sig() is None
    for bad in ("{near = 30}", "{ways = {}, near = 30}", "{ways = {{1, 2}}, near = 30}", "{ways = {{1, 2, 3}}}"):
        assert E.read(L.eval(bad))[0] is None, bad


@test("lua ai-held-watch: each way fears its own beast only")
def _():
    if LuaRuntime is None:
        skip("lupa isn't installed")
    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute(LUA, module_src("ai-held-watch.lua"))
    G, E = L.globals(), L.globals().E
    E.set(L.table_from([T]), E.read(L.eval("{ways = {{133, 127, 165, 7}, {300, 127, 165, 16485}}, near = 30, home = {133, 127, 160}}")))
    G.unit.pos.x = 133
    assert G.beat(50) == 0
    G.unit.pos.x = 280
    assert G.beat(100) == 1


@test("the alarm waits for the game's own watch: asked for first, down once it says it stands; never where no watch runs")
def _():
    from planner_alarm_walled import arm_first
    from planner_core import Proposal
    s, m = state(gap=60), Memory()
    ok, w = arm_first(s, m, CFG, [77])
    assert (ok, w) == (False, {}), "no watch runs"
    s["arrivals"] = {"on": True, "watch": True}
    ok, w = arm_first(s, m, CFG, [77])
    assert not ok and w["ids"] == [77, T], w
    s["alarm_foes"] = {"n": 2, "watch": {str(T): "here", "77": "here"}, "held": W.watch_sig(w)}
    assert arm_first(s, m, CFG, [77]) == (True, {})
    m.ext = {"alarm": {"up": {"foes": {"77": {}, str(T): {}}}}}
    assert A._foe_ids(m) == [77, T]
    ok, w = arm_first(s, m, CFG, range(100, 145))
    assert not ok and len(w["ids"]) == 40 and T in w["ids"], "the beast before the alarm's other foes"
    s["civ_alert"], mem = True, _down(s)
    mem.alarm_gov = {}
    s["alarm_foes"] = {"n": 0, "watch": {}}
    props = [Proposal("x", dict(A.OFF), "quiet", 0)]
    A._watch_first(s, mem, CFG, props)
    assert [p.action["type"] for p in props] == ["alarm_watch"], props
    s["alarm_foes"] = {"n": 1, "watch": {str(T): "here"}, "held": W.watch_sig(props[0].action)}
    F.watch_rule(s, Ctx(mem, CFG), props, [])
    assert len(props) == 1, "the watch asked for is not taken away while the alarm is still up"
    props = [Proposal("x", dict(A.OFF), "quiet", 0)]
    A._watch_first(s, mem, CFG, props)
    assert [p.action for p in props] == [A.OFF] and mem.alarm_gov["watched"] is True
    s["civ_alert"] = False
    assert W.watch_for(s, mem, CFG)["ids"] == [T]
    s["others_on_map"]["threats"] = []
    s["alarm_foes"] = {}
    assert arm_first(s, m, CFG) == (True, {}), "none out there: no watch needed"


@test("on the fort's own ground, far from every way in: up again; and before any other word on the alarm")
def _():
    s = state(up=False, gap=90)
    assert W.raise_for_way(s, _down(s), CFG) == ""
    s["others_on_map"]["threats"][0]["walk_group"] = 1
    assert "own ground" in W.raise_for_way(s, _down(s), CFG)
    from planner_core import Proposal
    props = [Proposal("x", dict(A.OFF), "quiet", 0)]
    A._held_rules(s, _down(s), CFG, props)
    assert [p.action for p in props] == [A.ON], props


if __name__ == "__main__":
    finish()
