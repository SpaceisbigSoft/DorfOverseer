"""(0.118) Wild beast-folk at grips with the fort's own (lua/ai-wild-folk.lua). The seventh game: eight coyote folk fought a
new fort of seven for two days with "threats 0" in the report of that hour; neither isAnimal nor isDanger is true of them.

    python3 tests/test_118_care_folk.py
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

from features import f_arrivals as FA  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_core import reachable_threats, wild_pack  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

FAKE = next(ast.literal_eval(n.value) for n in ast.parse((ROOT / "tests/test_106_arrivals.py").read_text(encoding="utf-8")).body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "FAKE")
MORE = """
env.df.job_type.Hunt = 77
env.df.conflict_level = {None = -1, Encounter = 0, Horseplay = 1, Training = 2, Brawl = 3, Nonlethal = 4, Lethal = 5, NoQuarter = 6}
D.isActive = function(u) return u.gone ~= true end
D.isWildlife = function(u) return u.wild == true end
D.isVisitor = function(u) return u.guest == true end
D.isInvader = function(u) return false end
D.isAlive = function(u) return u.isDead ~= true end
local flags = env.dfhack.maps.getTileFlags
env.dfhack.maps.getTileFlags = function(x, y, z) return flags(type(x) == 'table' and x or {x = x, y = y, z = z}) end
env.dfhack.maps.getWalkableGroup = function() return 5 end
W.fights = {}
mods['ai-fights'] = {conflicts = function() return W.fights end}
mods['ai-wild-folk'] = load_mod(select(5, ...), 'ai-wild-folk')
W.K = mods['ai-wild-folk']
function W.folk(t)
  t.wild = true
  W.unit(t)
  t.race = t.kind or 9
  t.enemy.caste_flags, t.body = {}, {size_info = {size_cur = 4250}}
  return t
end
function W.fight(a, b, level)
  W.fights[#W.fights + 1] = {act = #W.fights + 1, ev = {sides = {{id = 0, unit_ids = {a.id}, enemies = {{id = 1, conflict_level = level or 5}}},
                                                                 {id = 1, unit_ids = {b.id}, enemies = {}}}}}
end
return W
"""


class Game:
    def __init__(self, **kw):
        if LuaRuntime is None:
            skip("needs the lupa package (pip install lupa)")
        self.L = LuaRuntime(unpack_returned_tuples=True)
        self.W = self.L.execute(FAKE[:FAKE.rindex("return W")] + MORE, *(module_src(f"ai-{n}.lua") for n in (
            "feat-arrivals", "gates", "near-gates", "gate-call", "wild-folk")))
        self.W.env.df["global"].cur_year_tick = 1000
        r = self.W.F.FEATURE.actions.arrivals_set(self.L.table_from({
            "watch": True, "curfew": False, "gates": True, "curfew_min": 1, "curfew_radius": 25, **kw}))
        assert r.ok, r.error

    def man(self, i, x=100, **kw):
        return self.W.unit(self.L.table_from({"id": i, "citizen": True, "busy": True, "x": x, "y": 100, "z": 170, **kw}))

    def coyote(self, i, x=101, **kw):
        return self.W.folk(self.L.table_from({"id": i, "name": "coyote woman", "x": x, "y": 100, "z": 170, **kw}))

    def rows(self):
        out = self.L.eval("{wild = {}, wild_total = 0}")
        near = self.L.eval("function(p, l) local b; for _, q in ipairs(l) do local d = math.abs(p.x - q.x); if not b or d < b then b = d end end return b end")
        cit = self.L.eval("{{x = 100, y = 100, z = 170}}")
        self.W.K.field(out, cit, self.L.eval("{}"), self.L.eval("{[5] = true}"), near, self.L.eval("function(u) return u.name end"))
        return [dict(r) for r in out.wild.values()]


@test("one bites a civilian on the stairs: the alarm within 100 ticks, one; its whole band is a danger to the gates, the hunt and the field watch")
def _():
    g = Game()
    m = g.man(1)
    pack = [g.coyote(10 + i, 101 + 5 * i) for i in range(4)]
    other = g.coyote(30, 104, kind=4)
    g.W.run(1300)
    assert g.W.alarms == 0 and not g.rows() and not g.W.K.hostile(pack[0])
    g.W.fight(pack[0], m)
    g.W.run(1400)
    a = g.W.F.FEATURE.sections.arrivals(None)
    assert g.W.alarms == 1 and a.folk is True and a.folk_watch.alarm.id == 10 and a.alarm.kind == "beast-folk" and a.errors == 0, a.error
    ids = g.L.eval("{}")
    g.W.K.add(ids)
    assert sorted(ids.keys()) == [10, 11, 12, 13] and g.W.K.hostile(pack[3]) and not g.W.K.hostile(other)
    assert sorted(ids_of := [i for i in g.W.G.wild_pack_ids().keys()]) == [10, 11, 12, 13], ids_of
    r = g.rows()
    assert len(r) == 4 and all(x["attacking"] and x["reach"] and x["size"] == 4250 for x in r), r


@test("the brain on those rows: with no squad the alarm and the gates have a reason; before, none")
def _():
    g = Game()
    m = g.man(1)
    c = [g.coyote(10 + i) for i in range(2)]
    g.W.fight(c[1], m)
    s = {"others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0}, "field_watch": {"wild": g.rows()}, "military": {"squads": []}}
    cfg = dict(PLANNER_CONFIG)
    assert "coyote woman" in wild_pack(s, cfg)["danger"] and sorted(reachable_threats(s, {}, cfg)) == [10, 11]
    s["field_watch"]["wild"] = []
    assert not reachable_threats(s, {}, cfg)


@test("no fight of theirs: an encounter, a hunter, a soldier, one far off, a gate dog and a single one; in a cavern; switched off")
def _():
    for case in ("encounter", "hunter", "soldier", "far", "dog", "cavern", "guest", "off"):
        g = Game(**({"folk": False} if case == "off" else {}))
        m = g.man(1, **({"squad": 4} if case == "soldier" else {}))
        if case == "hunter":
            m.job.current_job.job_type = 77
        c = g.coyote(10, 140 if case == "far" else 101, **({"guest": True} if case == "guest" else {}))
        if case == "cavern":
            m.pos.z = c.pos.z = 130
        if case == "dog":
            m = g.W.unit(g.L.table_from({"id": 5, "x": 100, "y": 100, "z": 170, "isTame": True, "isFortControlled": True}))
        g.W.fight(c, m, 0 if case == "encounter" else 5)
        g.W.run(2000)
        assert g.W.alarms == 0 and not g.rows() and not g.W.K.hostile(c), case


@test("a band of three at the gate dog counts; the hold ends a day after the last blow, and a new one sounds it again, once a day")
def _():
    g = Game()
    g.man(1)
    dog = g.W.unit(g.L.table_from({"id": 5, "x": 100, "y": 100, "z": 170, "isTame": True, "isFortControlled": True}))
    c = [g.coyote(10 + i) for i in range(3)]
    g.W.fight(c[0], dog)
    g.W.run(1200)
    assert g.W.alarms == 1 and g.W.K.hostile(c[2])
    g.W.env.df["global"].plotinfo.alerts.civ_alert_idx = 0
    g.W.run(2000)
    assert g.W.alarms == 1                     # (someone lowered it: no argument within the day)
    g.W.fights = g.L.eval("{}")
    g.W.run(3400)
    assert not g.W.K.hostile(c[2]) and not g.rows()
    g.W.fight(c[0], dog)
    g.W.run(3600)
    assert g.W.alarms == 2


@test("the switch goes to a game side that knows it, and to no older one")
def _():
    base = {"watch": True, "curfew": True, "gates": True, "curfew_min": 30, "curfew_radius": 25, "on": True}
    for a, cfg, want in (({**base, "folk": True}, {"arrivals_folk_on": False}, False), (base, {}, None)):
        out = []
        FA.settings_step({"arrivals": a, "settings": {}}, {**PLANNER_CONFIG, **cfg}, out)
        got = [p.action.get("folk") for p in out if p.action["type"] == "arrivals_set"]
        assert got == ([want] if want is not None else got) and (want is not None or got in ([], [None])), got


@test("wired: the field watch, the gates and the kill order ask it")
def _():
    for f in ("ai-siege.lua", "ai-gates-watch.lua", "ai-military-duty.lua", "ai-feat-arrivals.lua", "ai-bridge.lua"):
        assert "ai-wild-folk" in (ROOT / "lua" / f).read_text(encoding="utf-8"), f


if __name__ == "__main__":
    finish()
