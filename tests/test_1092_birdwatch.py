"""(0.109.2 birds) The game's own answer to a killer bird between two looks of the brain
(lua/ai-birds-watch.lua, asked by ai-feat-arrivals), and the brain taking it over.

    python3 tests/test_1092_birdwatch.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, skip, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

import planner_fliers as F  # noqa: E402
from features import f_arrivals as FA  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

CFG = dict(PLANNER_CONFIG)
FAKE = next(ast.literal_eval(n.value) for n in ast.parse((ROOT / "tests/test_106_arrivals.py").read_text(encoding="utf-8")).body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "FAKE")
MORE = """
env.df.job_type.Hunt = 77
D.isAgitated = function(u) return u.agitated == true end
D.isAlive = function(u) return u.isDead ~= true end
local flags = env.dfhack.maps.getTileFlags
env.dfhack.maps.getTileFlags = function(x, y, z) return flags(type(x) == 'table' and x or {x = x, y = y, z = z}) end
local b1, b2 = select(5, ...)
mods['ai-killer-birds'] = load_mod(b1, 'ai-killer-birds')
local real = mods['ai-killer-birds'].birds
mods['ai-killer-birds'].birds = function() W.reads = (W.reads or 0) + 1; return real() end
mods['ai-birds-watch'] = load_mod(b2, 'ai-birds-watch')
function W.bird(t)
  W.unit(t)
  t.agitated, t.enemy.caste_flags, t.body = true, {FLIER = true}, {size_info = {size_cur = t.size or 20000}}
  t.opponent = {unit_id = t.at or -1}
  return t
end
return W
"""


class Game:
    def __init__(self, mode="on", tick=1000):
        if LuaRuntime is None:
            skip("needs the lupa package (pip install lupa)")
        self.L = LuaRuntime(unpack_returned_tuples=True)
        src = FAKE[:FAKE.rindex("return W")] + MORE
        self.W = self.L.execute(src, *(module_src(f"ai-{n}.lua") for n in (
            "feat-arrivals", "gates", "near-gates", "gate-call", "killer-birds", "birds-watch")))
        self.W.env.df["global"].cur_year_tick = tick
        self.set(mode)

    def set(self, mode, watch=True):
        r = self.W.F.FEATURE.actions.arrivals_set(self.L.table_from({
            "watch": watch, "curfew": False, "gates": True, "curfew_min": 1, "curfew_radius": 25, **({"birds": mode} if mode else {})}))
        assert r.ok, r.error

    def man(self, i, x=100, **kw):
        return self.W.unit(self.L.table_from({"id": i, "citizen": True, "busy": True, "x": x, "y": 100, "z": 170, **kw}))

    def bird(self, i, x, **kw):
        return self.W.bird(self.L.table_from({"id": i, "name": "Agitated Giant Cardinal", "isDanger": True, "x": x, "y": 100, "z": 170, **kw}))

    def lower(self):
        self.W.env.df["global"].plotinfo.alerts.civ_alert_idx = 0

    def rep(self):
        return self.W.F.FEATURE.sections.arrivals(None)

    def gates_as_they_were(self):
        return not self.W.G.GATES.armed and not self.W.b[7].door_flags.forbidden


@test("a bird 15 tiles from a woodcutter: the alarm within 100 ticks, his job dropped, it is the AI's; no gate armed or shut")
def _():
    g = Game()
    g.man(1)
    g.W.run(1200)
    g.bird(9, 115)
    g.W.run(1300)
    a = g.rep().alarm
    assert g.W.alarms == 1 and g.W.dropped == 1 and a.id == 9 and a.kind == "agitated bird" and a.attack is False
    g.W.run(4000)
    assert g.gates_as_they_were() and len(list(g.rep().seen)) == 0 and g.rep().errors == 0, g.rep().error


@test("80 tiles off, a raven's size, over a soldier alone, over a dwarf inside: nothing; five levels up counts fifteen tiles")
def _():
    g = Game()
    g.man(1)
    g.man(2, x=300, squad=5)
    g.W.home(g.man(3, x=500))
    g.bird(9, 180)
    g.bird(8, 101, size=127)
    g.bird(7, 301)
    b = g.bird(6, 110, z=175)
    g.W.run(4000)
    assert g.W.alarms == 0 and g.rep().birds_watch.n == 3 and g.rep().errors == 0, g.rep().error
    b.pos.z = 172
    g.W.run(4100)
    assert g.W.alarms == 1


@test("at a civilian, inside too: at once; its last target far from it now, or out hunting it, is no attack")
def _():
    for kw, at, want in ((dict(), 102, 1), (dict(), 130, 0)):
        g = Game("attack")
        g.W.home(g.man(3))
        m = g.man(1, x=100)
        g.W.G.GATES.inside[(170 * 4096 + 100) * 4096 + 100] = True
        g.bird(9, at, at=1, **kw)
        g.W.run(1100)
        assert g.W.alarms == want, at
        if want:
            assert g.rep().alarm.attack is True and g.gates_as_they_were()
    g = Game()
    m = g.man(1)
    m.job.current_job.job_type = 77
    g.W.G.GATES.inside[(170 * 4096 + 100) * 4096 + 100] = True
    g.bird(9, 102, at=1)
    g.W.run(1300)
    assert g.W.alarms == 0


@test("off, never told, the watch off, the AI halted: no alarm; told what it doesn't know: refused")
def _():
    for mode in ("off", None):
        g = Game(mode)
        g.man(1)
        g.bird(9, 101, at=1)
        g.W.run(3000)
        assert g.W.alarms == 0 and not g.W.reads
    g = Game()
    g.man(1)
    g.bird(9, 101, at=1)
    g.W.halted = True
    g.W.run(3000)
    assert g.W.alarms == 0
    g.W.halted = False
    g.W.run(3100)
    assert g.W.alarms == 1
    r = g.W.F.FEATURE.actions.arrivals_set(g.L.table_from({"watch": True, "curfew": False, "gates": True, "curfew_min": 1,
                                                           "curfew_radius": 25, "birds": "yes"}))
    assert not r.ok


@test("the brain's rest: circling near it sounds nothing, at a civilian it does, once; lowered, not again while it stays at him")
def _():
    g = Game("attack")
    g.man(1)
    b = g.bird(9, 112)
    g.W.run(4000)
    assert g.W.alarms == 0
    b.opponent.unit_id, b.pos.x = 1, 102
    g.W.run(4100)
    assert g.W.alarms == 1
    g.lower()
    g.W.run(5200)
    assert g.W.alarms == 1
    b.pos.x = 170
    g.W.run(8000)
    b.pos.x = 102
    g.W.run(8100)
    assert g.W.alarms == 2


@test("circling at 18-25 tiles for ten days: one alarm, though someone lowers it every day; again only once it has been a day away")
def _():
    g = Game()
    g.man(1)
    b = g.bird(9, 118)
    for k in range(120):
        b.pos.x = 118 + (k * 3) % 8
        g.W.run(1100 + k * 100)
        if k % 12 == 11:
            g.lower()
    assert g.W.alarms == 1, g.W.alarms
    b.pos.x = 170
    g.W.run(15000)
    b.pos.x = 118
    g.W.run(15100)
    assert g.W.alarms == 2


@test("six birds that take turns, each lowered at once: never two alarms within a day")
def _():
    g = Game()
    g.man(1)
    bs = [g.bird(10 + i, 200) for i in range(6)]
    at = []
    for k in range(120):
        for i, b in enumerate(bs):
            b.pos.x = 115 if i == k % 6 else 200
        n = g.W.alarms
        g.W.run(1100 + k * 100)
        if g.W.alarms > n:
            at.append(1100 + k * 100)
            g.lower()
    assert len(at) >= 2 and all(y - x >= 1200 for x, y in zip(at, at[1:])), at


@test("what it costs: with no bird the unit list is read every 300 ticks, or when it changed, nothing else")
def _():
    g = Game()
    g.man(1)
    g.W.run(13000)
    assert g.W.reads <= 41, g.W.reads


# --- the brain ----------------------------------------------------------------------------

def state(tick, d=15, reach=None, up=True, alarm=None, birds="on"):
    return {"_errors": {}, "date": {"year": 252, "tick": tick}, "wall_time": 1e6 + tick / 100, "civ_alert": up, "settings": {"traits": {}},
            "near_gates": {"on": False}, "entrances": {}, "hunt": {}, "field_watch": {},
            "arrivals": {"on": True, "watch": True, "invaders": True, "curfew": True, "gates": True, "curfew_min": 30, "curfew_radius": 25,
                         "birds": birds, "seen": [], **({"alarm": alarm} if alarm else {})},
            "others_on_map": {"threats": [{"id": 9, "name": "Agitated Giant Cardinal", "animal": True, "agitated": True, "flier": True,
                                           "layer": "upper_levels", "size": 20000, "can_reach_dwarves": reach,
                                           "distance_to_nearest_dwarf": d}]}}


Y = 252 * 403200


def alarm(tick, attack=False):
    return {"id": 9, "name": "Agitated Giant Cardinal", "kind": "agitated bird", "tick": Y + tick, "attack": attack}


@test("the alarm the game sounded is the AI's, and the brain counts that bird, walled apart as it may read")
def _():
    m = Memory()
    s = state(5000, reach=False, alarm=alarm(4900))
    assert FA.adopt_alarm(s, m) and m.ai_alert_raised
    F.note(s, m, CFG)
    assert s["others_on_map"]["threats"][0]["flier_near"] is True
    s = state(5000, reach=False)
    F.note(s, Memory(), CFG)
    assert s["others_on_map"]["threats"][0]["flier_near"] is False


@test("the mode told to the game: on, in the rest attack, off with the switch; nothing told to a game without it")
def _():
    def told(s, m, cfg=CFG):
        props = []
        FA.settings_step(s, cfg, props, m)
        return [p.action.get("birds") for p in props]
    m = Memory()
    assert told(state(1), m) == [] and told(state(1, birds="off"), m) == ["on"]
    m.alarm_gov = {"fliers": {"rest": {"since": Y, "till": Y + 12000}}}
    assert told(state(1), m) == ["attack"] and told(state(1), m, dict(CFG, wild_fliers_on=False)) == ["off"]
    assert told(state(1), m, dict(CFG, arrivals_watch_on=False)) == ["off"]
    s = state(1)
    del s["arrivals"]["birds"]
    assert told(s, m) == []


@test("one at a civilian in the rest: the alarm stands a day more, then the rest goes on; one only near ends no rest")
def _():
    def play(attack):
        m = Memory()
        m.ai_alert_raised = True
        m.alarm_gov = {"fliers": {"rest": {"since": Y + 1000, "till": Y + 60000}, "rests": [Y + 1000], "at": Y + 1000}}
        out = []
        for t in range(2000, 7000, 600):
            s = state(t, alarm=alarm(1900, attack))
            F.note(s, m, CFG)
            out.append(s["others_on_map"]["threats"][0]["flier_near"])
        return out
    got = play(True)
    assert got[:2] == [True, True] and got[3:] == [False] * len(got[3:]), got
    assert not any(play(False))


finish()
