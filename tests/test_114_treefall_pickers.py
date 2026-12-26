"""(0.114 treefall) Who is up a tree and not stuck: a fruit picker on a branch with a walk group of its own (B,
game 3: Inod at x76 y159 z170, group 4462, BRANCH TREE, job Gather plants, reported cut off), a messenger
climbing to the map's edge (game 4: Kel Lunoslan, off the map two days after a tree was marked for him), and
the mark lifted once nobody is up there.

    python tests/test_114_treefall_pickers.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

_ns: dict = {"__file__": str(ROOT / "tests" / "test_1091_sealed.py"), "__name__": "rig1091"}
_src = (ROOT / "tests" / "test_1091_sealed.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index('@test("lua: F\'s beast')] + _src[_src.index("def in_tree"):_src.index('@test("lua: the tree is felled with')],
             "rig1091", "exec"), _ns)
LUA, t, world, in_tree, DAY = _ns["LUA"], _ns["t"], _ns["world"], _ns["in_tree"], _ns["DAY"]


def up(group=4462):
    E, G, F, T = world()
    in_tree(E, G)
    G.groups["60,60,172"] = group
    return E, G, F, G.citizens[1]


def move(G, u, x, group=4462, shape="BRANCH", material="TREE"):
    u.pos.x = x
    G.groups[f"{x},60,172"] = group
    G.shapes[f"{x},60,172"] = shape


def errand(E, ids):
    E._T = t({i: True for i in ids})
    LUA.execute("""local E = ... local old = E.reqscript
    E.reqscript = function(n) if n == 'ai-missions' then return {travellers = function() return E._T end} end return old(n) end""", E)


@test("lua: a picker on a branch of its own walk group is not cut off; off: as before; no such job: cut off, counted from the climb")
def _():
    for on in (True, False):
        E, G, F, u = up()
        F.SWITCH.perch = on
        u.job = t({"current_job": t({"job_type": "GatherPlants"})})
        for i in range(5):
            move(G, u, 60 + i % 2)
            G.advance(DAY)
            assert E.stranded_citizens().total == (0 if on else 1), (on, i)
    E, G, F, u = up()
    G.groups["60,60,172"] = 1702
    G.shapes["60,60,172"] = "FLOOR"
    G.advance(4 * DAY)                      # at work outside
    E.stranded_citizens()
    G.groups["60,60,172"], G.shapes["60,60,172"] = 4462, "BRANCH"
    E.stranded_citizens()
    G.advance(2 * DAY)
    r = E.stranded_citizens()
    assert r.total == 1 and r.list[1].out_ticks == 2 * DAY and r.list[1].perch.kind == "tree", dict(r.list[1])


@test("lua: a picker three days on one branch is stuck after all")
def _():
    E, G, F, u = up()
    u.job = t({"current_job": t({"job_type": "GatherPlants"})})
    E.stranded_citizens()
    G.advance(3 * DAY + 10)
    assert E.stranded_citizens().total == 1


@test("lua: a messenger getting on is not cut off; a day on one spot, or ten days out, he is")
def _():
    E, G, F, u = up()
    errand(E, [1])
    for i in range(9):
        move(G, u, 60 + 5 * i)
        assert E.stranded_citizens().total == 0, i
        G.advance(DAY)
    move(G, u, 160)
    G.advance(2 * DAY)
    assert E.stranded_citizens().total == 1
    E, G, F, u = up()
    errand(E, [1])
    E.stranded_citizens()
    G.advance(DAY)
    assert E.stranded_citizens().total == 1
    E, G, F, u = up()
    errand(E, [77])                         # not he
    E.stranded_citizens()
    G.advance(300)
    assert E.stranded_citizens().total == 1


@test("lua: the mark is lifted once he is down or off the map; while he is up it stays")
def _():
    for how in ("up", "down", "gone"):
        E, G, F, u = up(0)
        marked: list = []
        E.dfhack.units.isDead = lambda u: False
        E.dfhack.designations = t({"markPlant": lambda p: marked.append(p.pos.x) or True,
                                   "unmarkPlant": lambda p: marked.remove(p.pos.x) or True,
                                   "isPlantMarked": lambda p: p.pos.x in marked, "canMarkPlant": lambda p: True})
        G.units[1] = None
        u.flags1 = t({"inactive": False})
        G.advance(2 * DAY)
        r = F.fell_tree(t({"unit_id": 1}))
        assert r.ok and marked == [60], dict(r)
        if how == "down":
            u.pos.z = 170
        elif how == "gone":
            u.flags1.inactive = True
        G.advance(300)
        assert marked == ([60] if how == "up" else []), how


@test("lua: who still has a mission to go on: the messenger and every man of a squad; set out, or off the map: nobody")
def _():
    ns: dict = {"__file__": str(ROOT / "tests" / "test_missions.py"), "__name__": "missions"}
    src = (ROOT / "tests" / "test_missions.py").read_text(encoding="utf-8")
    exec(compile(src[:src.index("@test(")], "missions", "exec"), ns)

    def who(setup):
        env = ns["LuaRuntime"](unpack_returned_tuples=True).execute(ns["FAKE"], ns["SRC"], """
            for i = 1, 5 do B.dwarf(i, 10 + i, {inactive = i == 5}) end
            B.dwarf(9, 19)
            B.squad(1, 'Pale Shieldbearers', {1, 2, 3, 4, 5}, 7)
            B.ENTS[200].positions = B.S{assignments = {B.S{id = 77, histfig = 9}}}
            local function c(id, goal, epp) B.controller{id = id, entity_id = 200, goal = B.G[goal], site_id = 10, assigned_squads = {},
                assigned_epp_epp_id = epp} end
            c(7, 'MOVE_TO_SITE', {}) c(8, 'DIPLOMACY', {77})""" + setup)
        got = sorted(env.travellers().keys())
        assert env.WAIT_PEOPLE == 3
        return got
    assert who("") == [11, 12, 13, 14, 19]
    assert who(" B.army(7, {{id = 1, unit = 11}})") == [19]


if __name__ == "__main__":
    finish()
