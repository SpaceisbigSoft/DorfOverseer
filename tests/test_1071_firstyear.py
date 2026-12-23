"""(0.107 firstyear) What cost the six forts' first year most (brain/planner_firstyear.py,
known_stairs in lua/ai-builder-projects-founding.lua). The state is F's, 2 Limestone 250
(23 Dec): 12 dwarves, 2 beds, no craftsdwarf's and no butcher's shop, none coming.

    python tests/test_1071_firstyear.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
import planner_firstyear as FY  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan, record, select  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY  # noqa: E402

F250 = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1071/f-y250-autumn.json.gz").read_bytes()))
OFF = {"firstyear_on": False}
NO_STAIRS = {"ok": False, "error": "no staircase found where the dwarves live"}
FULL = {"ok": False, "rejected": True, "error": "already 6 unfinished building projects"}
FIRST = {"type": "start_project", "kind": "workshops", "urgent": True,
         "shops": ["Still", "Kitchen", "Carpenters", "Masons", "Craftsdwarfs", "Butchers"]}


def fort(day=0, fps=100, **kw):
    s = copy.deepcopy(F250)
    s["date"]["tick"] += int(day * TICKS_PER_DAY)
    s["wall_time"] = 1000.0 + day * 13
    s["perf"] = dict(s.get("perf") or {}, fps=fps)
    s.update(kw)
    return s


def new(shops=(), open_=(), beds=0):
    """F's first days: nothing built but what is given."""
    s = fort()
    s["buildings"] = dict(s["buildings"], workshops={w: 1 for w in shops}, furnaces={}, other={"Bed": beds})
    s["projects"] = dict(s["projects"], open=list(open_))
    return s


def level(kind, **kw):
    return Proposal("build", dict({"type": "start_project", "kind": kind}, **kw), "why", 3)


def filtered(s, props, cfg=PLANNER_CONFIG, m=None, notes=None):
    m = m or Memory()
    FY.note_cycle(s, m, cfg)
    ps = [copy.deepcopy(p) for p in props]
    FY.order_filter(s, m, cfg, ps, [] if notes is None else notes)
    return ps


def kinds(ps):
    return [p.action.get("kind") or p.rule for p in ps]


@test("a level refused for the moment is asked again in 2 days, however often; 3, 4 and 28 without it, 10, 20 and 300 by real minutes alone")
def _():
    def days(r, cfg):
        m, day, waits = Memory(), 0.0, []
        for _ in range(3):
            p = Proposal("build", dict(FIRST), "why", 1)
            record([(p, dict(r))], fort(day), m, cfg)
            first = day
            while True:
                day += 1
                m.last_fired.clear()
                if select([Proposal("build", dict(FIRST), "why", 1)], fort(day), m, cfg)[0]:
                    break
                assert day < 400
            waits.append(day - first)
        return waits
    for r in (NO_STAIRS, FULL):
        assert days(r, PLANNER_CONFIG) == [2, 2, 2], days(r, PLANNER_CONFIG)
        # (0.107.2) real minutes end after so many game days at the latest (real_hold)
        old = days(r, dict(PLANNER_CONFIG, firstyear_momentary=False))
        assert old == [3, 4, 28], old
        PLANNER_CONFIG["real_hold_days_on"] = False
        try:
            old = days(r, dict(PLANNER_CONFIG, firstyear_momentary=False))
        finally:
            PLANNER_CONFIG["real_hold_days_on"] = True
        assert old == [10, 20, 300], old
    lasting = {"ok": False, "error": "no safe level found near 1 staircase(s) (z38: water)"}
    assert days(lasting, PLANNER_CONFIG) == [3, 4, 28], "a real no still backs off"
    assert not FY.momentary(Proposal("x", {"type": "place_traps"}, "", 3), FULL, PLANNER_CONFIG)
    assert not FY.momentary(Proposal("x", dict(FIRST), "", 3), dict(FULL, ok=None), PLANNER_CONFIG)


@test("no still, kitchen or carpenter's: homes and halls wait for their level, 21 days at most, never a hospital")
def _():
    ask = [level("workshops", shops=FIRST["shops"], urgent=True), level("suites", suites=2), level("bedrooms", rooms=12),
           level("temple", urgent=True), level("hospital", beds=4), level("barracks", beds=4)]
    s, notes = new(), []
    assert kinds(filtered(s, ask, notes=notes)) == ["workshops", "hospital", "barracks"] and "dug first" in notes[0]
    coming = new(open_=[{"id": 1, "kind": "workshops", "phase": "dig", "summary": {"workshops": FIRST["shops"]}}])
    assert "bedrooms" in kinds(filtered(coming, ask)) and "suites" in kinds(filtered(coming, ask))
    assert kinds(filtered(s, ask, dict(PLANNER_CONFIG, **OFF))) == kinds(ask)
    m = Memory()
    filtered(s, ask, m=m)
    s["date"]["tick"] += 22 * TICKS_PER_DAY
    assert kinds(filtered(s, ask, m=m)) == kinds(ask), "a fort whose workshops never come still gets its homes"
    assert kinds(filtered(dict(new(), _errors={"buildings": "x"}), ask)) == kinds(ask), "unread: nothing held"


@test("one suite, for the manager, while the fort is small")
def _():
    ask = [level("suites", suites=4, urgent=True)]
    assert filtered(fort(), ask)[0].action["suites"] == 1
    big = fort()
    big["dwarves"] = dict(big["dwarves"], total=24)
    assert filtered(big, ask)[0].action["suites"] == 4
    assert filtered(fort(), ask, dict(PLANNER_CONFIG, firstyear_one_suite=False))[0].action["suites"] == 4


@test("fewer beds than dwarves, the bedrooms under way: shrine and finer rooms wait; not in an unhappy or a bigger fort")
def _():
    shine = Proposal("noble_value", {"type": "polish_room", "zone_id": 7}, "why", 5)
    ask = [level("temple", size="shrine", urgent=True), shine, level("dining", tables=4), level("barracks", beds=4)]
    s = fort()                                         # F, 2 Limestone: 12 dwarves, its bedrooms being furnished
    assert (s["buildings"]["other"].get("Bed") or 0) < 12
    assert kinds(filtered(s, ask)) == ["dining", "barracks"], "the soldiers' hall is never held"
    beds = copy.deepcopy(s)
    beds["buildings"]["other"]["Bed"] = 12
    sad = copy.deepcopy(s)
    sad["dwarves"]["stress"] = dict(sad["dwarves"]["stress"], unhappy=2)
    unread = copy.deepcopy(s)
    unread["dwarves"].pop("stress")
    none = copy.deepcopy(s)
    none["projects"]["open"] = [p for p in none["projects"]["open"] if p.get("kind") != "bedrooms"]
    for x in (beds, sad, unread, none):
        assert kinds(filtered(x, ask)) == kinds(ask)
    m = Memory()
    filtered(s, ask, m=m)
    s["date"]["tick"] += 85 * TICKS_PER_DAY
    assert kinds(filtered(s, ask, m=m)) == kinds(ask)


@test("F in its first autumn: the workshops level it asks for brings the craftsdwarf's and the butcher's it never had")
def _():
    def shops(cfg):
        s, m = fort(), Memory()
        note_cycle(s, m)
        old = {k: PLANNER_CONFIG[k] for k in cfg}
        PLANNER_CONFIG.update(cfg)
        try:
            ps = plan(s, m)[0]
        finally:
            PLANNER_CONFIG.update(old)
        return {w for p in ps if p.action.get("type") == "start_project" for w in p.action.get("shops") or []}
    assert {"Craftsdwarfs", "Butchers"} <= shops({})
    assert not {"Craftsdwarfs", "Butchers"} & shops(OFF), "the old plan never asked"


@test("nobody asks for a level: the basic shops ask for themselves; none twice, none while one is dug, never six and more")
def _():
    m, ps = Memory(), []
    s = new(["Still", "Kitchen", "Carpenters", "Masons"])
    s["planned"] = {"list": [{"items": [{"want": "1 Mechanism"}]}]}
    FY.basics_rule(s, m, PLANNER_CONFIG, ps)
    assert [p.action["shops"] for p in ps] == [["Craftsdwarfs", "Butchers", "Mechanics"]]
    FY.basics_rule(s, m, PLANNER_CONFIG, ps)
    assert len(ps) == 1
    s["projects"]["open"] = [{"id": 3, "kind": "workshops", "phase": "dig", "summary": {"workshops": ["Fishery"]}}]
    ps = []
    FY.basics_rule(s, m, PLANNER_CONFIG, ps)
    assert not ps
    s["projects"]["open"] = []
    five = ["Loom", "Clothiers", "Tanners", "Leatherworks", "Farmers"]
    assert filtered(s, [level("workshops", shops=five)])[0].action["shops"] == five + ["Craftsdwarfs"]
    bow = level("workshops", shops=["Bowyers"], crossbows=True)
    assert filtered(s, [bow])[0].action["shops"] == ["Bowyers"], "the lone bowyer's stays alone (no slot taken)"
    done = new(["Still", "Kitchen", "Carpenters", "Masons", "Craftsdwarfs", "Butchers"])
    done["planned"] = {"list": []}
    ps = []
    FY.basics_rule(done, m, PLANNER_CONFIG, ps)
    assert not ps and filtered(done, [level("workshops", shops=["Loom"])])[0].action["shops"] == ["Loom"]


# --- the bridge: the fort's own stairs, wherever the dwarves stand ------------------------

def _world():
    need_lua()
    import test_builder as TB
    TB.W.reset()
    return TB


def _citizens(TB, x, y, z):
    TB.LUA.execute("""local W, x, y, z = ...
      W.citizens = {}
      for i = 0, 6 do W.citizens[i + 1] = {x = x + i, y = y, z = z} end""", TB.W, x, y, z)


@test("dwarves over 10 tiles from the stairs, on foot from them: a level still finds the stairs")
def _():
    TB = _world()
    st = TB.B.find_stairs(1)[1]
    z = 70
    for x in range(st.x, st.x + 31):                                     # a gallery east of the stairs
        if not TB.B.stair_shape(x, st.y, z):
            TB.W.set(x, st.y, z, TB.LUA.table_from({"shape": "FLOOR"}))
    _citizens(TB, st.x + 22, st.y, z)
    assert TB.B.find_stairs(5)[0] is None, "F's 41 days: not in the box round the dwarves"
    lst = TB.LUA.eval("function(x, y, z) return {{id = 1, phase = 'furnish', stair = {x = x, y = y}, z = z}} end")
    got = TB.B.known_stairs(lst(st.x, st.y, z))
    assert got is not None and (got[1].x, got[1].y, got[1].z_top, got[1].z_bottom) == (st.x, st.y, st.z_top, st.z_bottom)
    assert TB.B.known_stairs(TB.LUA.table()) is None or got[1].x == st.x
    TB.LUA.execute("local W = ...  W.citizens = {}", TB.W)
    assert TB.B.known_stairs(lst(st.x, st.y, z)) is None, "no dwarf can walk there: no stairs, as before"


if __name__ == "__main__":
    finish()
