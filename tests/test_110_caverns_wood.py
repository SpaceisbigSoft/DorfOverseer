"""(0.110 5.8) Cavern wood fetched while the way stands open for silk (brain/planner_cavern_wood.py, lua/ai-forestry.lua near).

    python tests/test_110_caverns_wood.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
import planner_cavern_wood as W  # noqa: E402
from planner_core import abs_tick  # noqa: E402

DAY = 1200
DOOR = {"x": 40, "y": 20, "z": 100}


def fort(way=None, forestry=None, **kw) -> dict:
    s = {"date": {"year": 260, "tick": 50_000}, "dwarves": {"total": 40}, "settings": {}, "civ_alert": False, "stocks": {"wood": 30},
         "buildings": {"workshops": {"Loom": 1}, "other": {"Bed": 40}}, "others_on_map": {}, "deep": {}, "lures": {}, "supplies": {},
         "threats": {"openings": {"list": [{"building": "Door", "built": True}]}}, "forestry":
         {"surface": {"trees": 300}, "cavern": {"trees": 50, "reachable": 30}, "ai_marked": 0, **(forestry or {})}, **kw}
    s["cavern_way"] = {"state": "ready", "gate": "open", "open_for": "silk", "breached": True, "door": DOOR, "dangers": [], "beyond": 1,
                       "opened_tick": abs_tick(s) - 600, **(way or {})}
    return s


def ask(s, memory=None, before=(), **cfg):
    out = list(before)
    W.fetch(s, SimpleNamespace(cfg=dict(PLANNER_CONFIG, wood_on=False, **cfg), memory=memory or Memory(), now=abs_tick(s), citizens=40), out, [])
    return [p.action for p in out[len(before):]]


@test("open for silk, all quiet, not twice the wood wanted: a few trees near the door, though the surface has trees; the switch off: none")
def _():
    s = fort()
    got = ask(s)
    assert got == [{"type": "cavern_logging", "limit": 6, "near": DOOR}], got
    assert ask(s, caverns_wood_on=False) == [] and ask(s, caverns_on=False) == []
    assert ask(fort(forestry={"cavern": {"trees": 9, "reachable": 2}}))[0]["limit"] == 2


@test("not: shut, open for another job, late in the opening, marks standing, a danger near, a beast below seen or not, an alarm or none "
      "read, wood enough, the elves' quota used, logging off on the Rules tab, an opening without a door")
def _():
    beast = {"name": "Fire Eye", "kind": "forgotten beast", "layer": "Cavern2"}
    for s in (fort({"gate": "closed"}), fort({"open_for": "hunt"}), fort({"opened_tick": abs_tick(fort()) - 2 * DAY}),
              fort(forestry={"ai_marked": 3}), fort({"dangers": [{"id": 1, "d": 18, "name": "a troll"}]}), fort(deep={"dangers": [beast]}),
              fort(deep={"unseen": [beast]}), fort(civ_alert=True), fort(civ_alert=None), fort(stocks={"wood": 5000}),
              fort(diplomacy={"elves": True, "trees_removed": 100, "tree_cap": 1}), fort(settings={"cavern_logging": False}),
              fort(threats={"openings": {"list": [{"building": None}]}}), fort({"state": "bridge_building"}),
              fort(threats={"sealed": {"all caverns": {"doors": 1}}, "openings": {"list": [{"building": "Door", "built": True}]}})):
        assert ask(s) == [], s


@test("the gate shut with its marks left: lifted, with the switch off too; marks of the forestry rule's own are left alone")
def _():
    m = Memory()
    assert ask(fort(), m)
    left = fort({"gate": "closed"}, {"ai_marked": 4, "cavern": {"trees": 50, "reachable": 0}})
    assert ask(left, m, caverns_wood_on=False) == [{"type": "cavern_logging", "stop": True}]
    assert ask(fort({"gate": "closed"}, {"ai_marked": 0, "cavern": {"trees": 50, "reachable": 0}}), m) == []
    assert ask(left, m) == [] and ask(left) == []


@test("lua: near a tile: the cavern's trees within 40 tiles of it, the nearest first, none inside the fort; a bad tile refused")
def _():
    need_lua()
    spec = importlib.util.spec_from_file_location("test_item10", ROOT / "tests" / "test_item10.py")
    T, real = importlib.util.module_from_spec(spec), harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(T)
    finally:
        harness.test = real
    lua, env, w = T.world("ai-forestry.lua")
    w.citizen(1, T._tbl(lua, {}), T._tbl(lua, []))
    w.walk_z[10], w.walk_z[5] = True, True
    for x, o in ((70, {"cave": True}), (30, {"cave": True}), (35, {"cave": True}), (4, {"cave": True}), (33, {})):
        w.tree(x, 10, 5, T._tbl(lua, o))
    near = T._tbl(lua, {"x": 36, "y": 10, "z": 5})
    r = T.py(env.cavern_logging(2, False, False, False, False, near))
    assert r["ok"] and r["marked"] == 2 and r["candidates"] == 4, r
    assert sorted(T.py(w.site["ai-overseer/forestry"])["marked"]) == ["30,10,5", "35,10,5"], T.py(w.site["ai-overseer/forestry"])
    assert T.py(env.cavern_logging(2, True, False, False, False, T._tbl(lua, {"x": 36})))["rejected"]


@test("effects: a tree down after the marks near the door, the marks lifted, none beyond a shut gate; nothing read, nothing said")
def _():
    import effects.caverns_wood as E
    f = lambda n, m=0, gate="open", reach=5: {"diplomacy": {"trees_removed": n}, "cavern_way": {"gate": gate},      # noqa: E731
                                              "forestry": {"ai_marked": m, "cavern": {"reachable": reach}}}
    near, stop = {"type": "cavern_logging", "near": DOOR}, {"type": "cavern_logging", "stop": True}
    assert E.near_door(f(3), f(4), near, {}) is True and E.near_door(f(3), f(3), near, {}) is False and E.near_door({}, f(3), near, {}) is None
    assert E.lifted(f(3), f(3), stop, {}) is True and E.lifted(f(3), f(3, 2), stop, {}) is False and E.lifted({}, {}, stop, {}) is None
    assert [e["when"](near, {}) for e in E.EFFECTS] == [True, False] and [e["when"](stop, {}) for e in E.EFFECTS] == [False, True]
    assert E.stranded_marks(f(1, 4, "closed", 0)) == 4 and E.stranded_marks(f(1, 4)) == 0 and E.stranded_marks({}) is None


if __name__ == "__main__":
    finish()
