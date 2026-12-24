"""(0.109.1) A beast shut in the caverns is no danger to the surface's gates and
trees; a fruit picker on a stepladder is not cut off.

F, 24 Dec: "Muckfishes", a forgotten beast in cavern 1 (z140, walk group 1833,
no way to the dwarves), barred each felling ("an enemy is 114 tiles from the
tree") and each gate. A, B, C and F: over 100 stairs refused ("nobody can stand
at x80 y166 z41") for dwarves with the job GatherPlants on EMPTY AIR, z170.

    python tests/test_1091_sealed.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

_ns: dict = {"__file__": str(ROOT / "tests" / "test_106_gates.py"), "__name__": "rig106"}
_src = (ROOT / "tests" / "test_106_gates.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index("# --- 1. the danger's distance")], "rig106", "exec"), _ns)
LUA, t, rig, beast = _ns["LUA"], _ns["t"], _ns["rig"], _ns["beast"]
CAVE, DAY = 7, 1200


def world(**kw):
    """The rig with a cavern (global feature 7) up to z150 and a beast in it, 30 levels down."""
    E, G, F = rig()
    old = E.reqscript
    T = LUA.execute("""local E, old = ...
    local survey = {cavern_gids = function() return {[7] = true} end,
        on_cavern_tile = function(x, y, z, gids) return z <= 150 and gids[7] == true end}
    E.reqscript = function(n) if n == 'ai-threats' then return survey end return old(n) end
    E.dfhack.maps.getTileFlags = function(x, y, z)
        return {feature_global = z <= 150, feature_local = false, hidden = false, outside = z > 150} end
    E.df.job_type.GatherPlants = 'GatherPlants'
    return survey""", E, old)
    beast(G, 112, z=140, group=1833, **kw)
    return E, G, F, T


def row(E):
    vis, unread = E.visible_dangers()
    assert len(list(vis.values())) == 1 and unread == 0
    return vis[1]


@test("lua: F's beast in cavern 1 with no way up is sealed: no great danger at the surface")
def _():
    E, G, F, T = world()
    r = row(E)
    assert r.sealed and r.great_below and not r.great and not r.smash
    E.df.creature_raw = LUA.eval("{find = function() return {caste = {[0] = {misc = {buildingdestroyer = 2}}}} end}")
    G.units[1].race, G.units[1].caste = 1, 0
    r = row(E)
    assert r.smash_below and not r.smash
    F.SWITCH.sealed = False
    r = row(E)
    assert r.great and not r.sealed and not r.great_below


@test("lua: still a great danger: a flier, a way to them, a titan above, the walk group, the raws or the layers unread, an invader")
def _():
    def still(change, **kw):
        E, G, F, T = world(**kw)
        change(E, G, T)
        r = row(E)
        return bool(r.great) and not r.sealed
    none = lambda E, G, T: None  # noqa: E731
    out_group = lambda G: [k for k in G.groups if G.groups[k] == 5151][0]  # noqa: E731
    assert still(none, flier=True)
    assert still(lambda E, G, T: G.groups.__setitem__("112,149,140", G.groups[out_group(G)]))    # the surface's own group
    assert still(lambda E, G, T: G.units[1].pos.__setitem__("z", 171))
    assert still(lambda E, G, T: G.groups.__setitem__("112,149,140", 0))
    assert still(lambda E, G, T: G.units[1].__setitem__("enemy", None))
    assert still(lambda E, G, T: T.__setitem__("cavern_gids", lambda *a: None))
    assert still(none, invader=True)


@test("lua: the gate for the shut out opens for good with it below, at no brief opening; at a cavern's own gate it counts")
def _():
    E, G, F, T = world()
    e = E.GATES.entrances[1]
    j = F.judge(e)
    assert j.ok and not j.pulse, dict(j)
    e.kind = "cavern"
    assert not F.judge(e).ok or F.judge(e).pulse
    e.kind = "surface"
    F.SWITCH.sealed = False
    j = F.judge(e)
    assert not j.ok or j.pulse


@test("lua: the watcher opens again what it shut with only a sealed beast about; a cavern's gate stays shut")
def _():
    for kind, lifted in (("surface", 1), ("cavern", 0)):
        E, G, F, T = world()
        E.GATES.entrances[1].kind = kind
        assert E.lift_restored() == lifted, kind


@test("lua: a door-breaker below counts as one at a cavern's gate, shut at once there; not at the surface's")
def _():
    E, G, F, T = world()
    E.df.creature_raw = LUA.eval("{find = function() return {caste = {[0] = {misc = {buildingdestroyer = 2}}}} end}")
    G.units[1].race, G.units[1].caste = 1, 0
    E.GATES.armed = True
    E.check()
    assert not E.GATES.smasher and E.GATES.smasher_below
    assert E.smasher_at(t({"kind": "cavern"})) and not E.smasher_at(t({"kind": "surface"}))
    F.SWITCH.sealed = False
    E.check()
    assert E.smasher_at(t({"kind": "surface"}))


def in_tree(E, G, shape="BRANCH", material="TREE"):
    E.GATES.closed[1] = None
    G.blds[7].door_flags.closed = False
    G.citizens[1].pos = t({"x": 60, "y": 60, "z": 172})
    G.groups["60,60,172"] = 0
    G.shapes["60,60,172"], G.shapes["60,60,171"], G.shapes["60,60,170"] = shape, "EMPTY", "FLOOR"
    E.dfhack.units.isCitizen = lambda u, *a: u is not None and u.id < 10
    E.dfhack.maps.getPlantAtTile = lambda x, y, z: t({"pos": t({"x": x, "y": y, "z": 170})})
    E.dfhack.designations = t({"markPlant": lambda p: True, "isPlantMarked": lambda p: False,
                               "canMarkPlant": lambda p: True})
    E.stranded_citizens()


@test("lua: the tree is felled with the beast below; a titan 60 tiles off holds it for a day, one 20 off always")
def _():
    E, G, F, T = world()
    in_tree(E, G)
    G.advance(250)
    assert F.fell_tree(t({"unit_id": 1})).ok
    F.SWITCH.sealed = False
    assert F.fell_tree(t({"unit_id": 1})).waiting
    G.units[1].pos = t({"x": 120, "y": 60, "z": 171})
    F.SWITCH.sealed = True
    assert F.fell_tree(t({"unit_id": 1})).waiting
    G.advance(DAY)
    assert F.fell_tree(t({"unit_id": 1})).ok
    G.units[1].pos = t({"x": 80, "y": 60, "z": 171})
    assert F.fell_tree(t({"unit_id": 1})).waiting


@test("lua: a flier stops the felling at twice the distance, a great flier or one unread always")
def _():
    E, G, F, T = world()
    in_tree(E, G)
    G.advance(2 * DAY)

    def fells(x, flier, great):
        beast(G, x, y=60, z=171, flier=flier, great=great)
        return bool(F.fell_tree(t({"unit_id": 1, "dry_run": True})).ok)
    assert fells(95, False, False) and not fells(95, True, False) and fells(125, True, False)
    assert fells(200, False, True) and not fells(200, True, True) and not fells(200, None, True)


@test("lua: the mark is taken back when a danger comes, also after a load; the forestry's own mark is not")
def _():
    for loaded in (False, True):
        E, G, F, T = world()
        in_tree(E, G)
        marked: list = []
        E.dfhack.designations = t({"markPlant": lambda p: marked.append(p.pos.x) or True,
                                   "unmarkPlant": lambda p: marked.remove(p.pos.x) or True,
                                   "isPlantMarked": lambda p: p.pos.x in marked, "canMarkPlant": lambda p: True})
        G.advance(2 * DAY)
        assert F.fell_tree(t({"unit_id": 1})).ok and marked == [60]
        G.advance(300)
        assert marked == [60]
        if loaded:
            for k in list(G.q):
                G.q[k] = None
            F.note_report(E)
        beast(G, 80, y=60, z=171, great=False)
        G.advance(300)
        assert not marked and "tree_back" in [r.kind for r in F.section().log.values()], loaded
        assert F.fell_tree(t({"unit_id": 1})).waiting and not marked
        marked.append(60)
        G.advance(500)
        assert marked == [60]


@test("lua: a fruit picker on a stepladder is not cut off, however long outdoors; three days on one tile, or with no such job, is")
def _():
    E, G, F, T = world()
    in_tree(E, G, shape="EMPTY")
    u = G.citizens[1]
    u.job = t({"current_job": t({"job_type": "GatherPlants"})})
    for i in range(6):                      # another tree each day
        u.pos.x = 60 + i % 2
        G.groups[f"{u.pos.x},60,172"] = 0
        G.advance(DAY)
        assert E.stranded_citizens().total == 0, i
    G.advance(3 * DAY + 10)
    assert E.stranded_citizens().total == 1
    E, G, F, T = world()
    in_tree(E, G, shape="EMPTY")
    G.advance(2 * DAY)
    r = E.stranded_citizens()
    assert r.total == 1 and r.list[1].out_ticks == 2 * DAY


@test("lua: the days cut off are counted from the ground left, not from the door")
def _():
    E, G, F, T = world()
    in_tree(E, G)
    G.groups["60,60,172"] = 1702            # on the ground, at work outside
    G.advance(3 * DAY)
    E.stranded_citizens()
    G.groups["60,60,172"] = 0
    E.stranded_citizens()
    G.advance(250)
    assert E.stranded_citizens().list[1].out_ticks == 250


@test("lua: in the air beside a crown is up a tree, and that tree is felled; with none beside it is not")
def _():
    E, G, F, T = world()
    tiles = {(60, 60, 172): ("EMPTY", "AIR"), (61, 60, 172): ("TWIG", "TREE"), (60, 60, 171): ("FLOOR", "SOIL")}
    game = t({"tile": lambda x, y, z: t(dict(zip(("shape", "material"), tiles[(x, y, z)]))) if (x, y, z) in tiles else None})
    pos = t({"x": 60, "y": 60, "z": 172})
    p = F.perch(game, pos, 0)
    assert p.kind == "tree" and p.beside.x == 61 and p.up == 1, dict(p)
    del tiles[(61, 60, 172)]
    assert F.perch(game, pos, 0).kind == "air"


@test("brain: no stair is asked for one on no walkable ground; one on the ground beside him gets it")
def _():
    import planner_gates
    from planner import Memory, PLANNER_CONFIG

    def r(i, **k):
        return dict({"id": i, "name": f"n{i}", "cause": "no_path", "out_ticks": 5000, "out_days": 4,
                     "x": 80, "y": 166, "z": 170, "group": 0, "perch": {"kind": "air"}}, **k)

    def asked(rows, cfg=PLANNER_CONFIG):
        s = {"date": {"year": 254, "tick": 100000}, "map": {"elevation_offset": -129},
             "others_on_map": {"threats_that_can_reach_dwarves": 0, "threats": []},
             "entrances": {"scanned": True, "scanned_tick": 1, "entrances": [], "stranded": rows}}
        props, notes = [], []
        planner_gates._stranded_rule(s, cfg, props, notes, Memory(), False)
        return [(p.action["type"], p.action["x"]) for p in props], notes
    got, notes = asked([r(1)])
    assert not got and any("no stair can start there" in n for n in notes), (got, notes)
    assert asked([r(1)], dict(PLANNER_CONFIG, gates_on=False))[0] == [("dig_way_in", 80)]
    assert asked([r(1), r(2, group=2203, x=99, perch=None)])[0] == [("dig_way_in", 99)]


@test("brain: the watcher armed and the only beast sealed: the tree is felled; a mark taken back is no try, asked again after half a day")
def _():
    from features import f_gates
    from planner import Memory

    def asked(now=100000, memory=None, log=(), **k):
        r = dict({"id": 1, "name": "n", "cause": "no_path", "out_ticks": 5000, "out_days": 4, "x": 1, "y": 1, "z": 170,
                  "perch": {"kind": "tree", "up": 1}}, **k)
        s = {"others_on_map": {"threats_that_can_reach_dwarves": k.pop("reach", 0)},
             "entrances": {"armed": True, "stranded": [r], "gates_watch": {"log": list(log)}}}
        ctx = SimpleNamespace(memory=memory or Memory(), cfg=f_gates.CONFIG, now=now)
        props: list = []
        f_gates.tree_rule(s, ctx, props, [])
        return bool(props)
    assert asked(danger_sealed=True) and not asked() and not asked(danger_sealed=True, reach=1)
    m = Memory()
    f_gates.record({"type": "gates_fell_tree", "unit_id": 1}, {"ok": True}, m, 100000)
    log = [{"seq": 1, "kind": "tree_back", "tick": 100300, "unit_id": 1}]
    assert not asked(100400, m, log, danger_sealed=True)
    assert asked(100950, m, log, danger_sealed=True) and m.ext["gates"]["trees"]["1"]["n"] == 0


@test("brain: the switch goes to the game")
def _():
    from features import f_gates
    s = {"entrances": {"gates_watch": {"on": True, "pulse_on": True, "split_on": True, "sealed_on": True}}}
    props: list = []
    f_gates.switch_rule(s, SimpleNamespace(cfg=dict(f_gates.CONFIG, gates_sealed_on=False)), props, [])
    assert [p.action for p in props] == [{"type": "gates_switch", "on": True, "pulse": True, "split": True, "sealed": False}]


if __name__ == "__main__":
    finish()
