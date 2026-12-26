"""(0.118) Cage traps that stand and hold no cage (first years of 26 Dec: up to 114 days), and what an empty bolt thrower tells.

    python tests/test_118_siege_traps.py
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, need_lua, test  # noqa: E402


def borrow(name: str) -> NS:
    """Another test file's helpers without its tests."""
    f = ROOT / f"tests/{name}.py"
    tree = ast.parse(f.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "_")]
    space = {"__name__": name, "__file__": str(f)}
    exec(compile(tree, str(f), "exec"), space)  # noqa: S102
    return NS(**space)


T, SG = borrow("test_114_thrower_guard"), borrow("test_1072_siege")
CAGE = {"days": 2, "id": 20, "kind": "Trap", "own": True, "reach": True, "trap": "CageTrap", "x": 54, "y": 206, "z": 171}


def first(days, cages, **cfg):
    from planner_core import abs_tick
    s = T.fort([], settings={"traits": {}}, others_on_map={}, civ_alert=False, dead={}, siege_lane={"scanned": True, "lanes": [], "cages": cages},
               orders=[{"id": 20, "recipe": "wooden_cage", "amount_left": 1, "by_ai": True,
                        "jobs": {"n": 1, "at": "Workshop:Carpenters", "at_id": 77, "holders": 6, "working": 0, "suspended": 0}}])
    m, ps = T.Memory(), []
    m.order_watch = {"20": {"left": 1, "since": abs_tick(s) - days * T.TICKS_PER_DAY, "by_ai": True, "seen": abs_tick(s)}}
    T.FO.first_rule(s, NS(cfg=dict(T.CFG, **cfg), memory=m, traits={}), ps, [])
    return [p.action["orders"] for p in ps]


@test("the cage's job goes first after a day while a trap stands without one; with a cage free for each, or unread, as before")
def _():
    assert first(1, {"traps": 3, "empty": 2, "free": 0}) == [[20]]
    assert first(1, {"traps": 3, "empty": 2, "free": 2}) == [] and first(1, {}) == []
    assert first(1, {"traps": 3, "empty": 2, "free": 0}, finished_guard_on=False) == []
    assert first(5, {"traps": 3, "empty": 0, "free": 0}) == [[20]]


@test("three cage traps ordered behind a gate without a lane: three cages the first day, not one at a time; a lane's own not counted twice")
def _():
    s = SG.fort()
    s["built_watch"] = {"n": 2, "list": [CAGE, dict(CAGE, id=21)], "done": 1}
    got = SG.ask(SG.SL.cage_rule, s=s, state="none", cages={"traps": 1, "empty": 1, "free": 0})
    assert got == [{"type": "work_order", "recipe": "wooden_cage", "amount": 3}], got
    s = SG.fort()
    s["built_watch"] = {"n": 2, "list": [CAGE, dict(CAGE, id=21)], "done": 1}
    got = SG.ask(SG.SL.cage_rule, s=s, state="standing", traps={"planned": 6, "built": 4}, cages={"traps": 4, "empty": 4, "free": 1})
    assert got[0]["amount"] == 5, got


@make_test(before=need_lua)("lua: an engine's load job says whether it has somebody and a bolt, or is held up")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    env, W = L.execute(T.ENGINES, (ROOT / "lua" / "ai-siege.lua").read_text(encoding="utf-8"))
    L.execute("""local env, W = ...
      env.dfhack.job = {getWorker = function(j) return j.who end}
      W.B[5].jobs = {{job_type = 9, items = {}, flags = {suspend = false}, who = {}}}""", env, W)
    r = env.engines()[1]
    assert r.loading is True and r.load.worker is True and r.load["items"] == 0 and r.load.held is None


@test("the measure: the bolts nobody claims, told only while a thrower of ours is empty")
def _():
    read = {x["name"]: x["read"] for x in T.EF.MEASURES}["bolts no squad has claimed, a thrower empty"]
    s = T.fort([], siege={"engines": [{"ai": True, "built": True, "kind": "boltthrower", "loaded": 0}]}, military={"gear": {"bolts": 264, "bolts_free": 0}})
    assert read(s) == 0
    s["siege"]["engines"][0]["loaded"] = 25
    assert read(s) is None and read({}) is None


if __name__ == "__main__":
    finish()
