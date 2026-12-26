"""(0.111) Nothing that is ordered waits without an owner and an end (3.4): lua/ai-feat-finished.lua, features/f_finished.py.

25 Dec, fort B: a lever 1,685 days and a workshop 936 days old read "idle nobody has come, with the level's own rule"
although neither stood on a level, so no rule of any level would ever have looked at them.

    python tests/test_111_floors_pieces.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import test_110_dig_finished as D  # noqa: E402


def rows(*rs, **levels):
    s = D.state()
    s["built_watch"] = {"n": len(rs), "done": 9, "list": [dict({"reach": True, "x": 1, "y": 1, "z": 5, "e": 8}, **r) for r in rs]}
    s["finished"]["pieces"] = levels
    return s


LEVER = {"id": 517, "kind": "Trap", "trap": "Lever", "days": 1685}
ON = {"level": 99, "kind": "suites", "closed": True, "sure": True}


@test("B's lever and its workshop on no level are built first, a wall and one held up are not")
def _():
    s = rows(LEVER, {"id": 1115, "kind": "Workshop", "days": 936}, {"id": 7, "kind": "Construction", "days": 99},
             {"id": 8, "kind": "Workshop", "days": 99, "suspended": True, "why": "x"})
    acts = D.ask(s)[0]                     # (0.114: the lever guards the fort: an asking of its own, before the furniture's)
    assert acts == [{"type": "pieces_first", "ids": [517], "any": True, "guard": True},
                    {"type": "pieces_first", "ids": [1115], "any": True}], acts
    acts = D.ask(s, finished_guard_on=False)[0]
    assert acts == [{"type": "pieces_first", "ids": [517, 1115], "any": True}], acts
    assert D.ask(rows({"id": 5, "kind": "Table", "days": 20}, **{"5": ON}))[0] == [{"type": "pieces_first", "ids": [5]}]


@test("a statue whose stone never came in a year is taken off its level; a coffin, a bed, one on no level, a younger one stay")
def _():
    w = {"planned": True, "wants": ["1 Statue"]}
    s = rows({"id": 1, "kind": "Statue", "days": 340, **w}, {"id": 2, "kind": "Bed", "days": 340, **w}, {"id": 3, "kind": "Coffin", "days": 340, **w},
             {"id": 4, "kind": "Statue", "days": 340, **w}, {"id": 5, "kind": "Statue", "days": 300, **w}, **{k: ON for k in "1235"})
    acts, _n, m = D.ask(s)
    assert acts == [{"type": "pieces_drop", "ids": [1], "spent": True}], acts
    D.F.record(acts[0], {"ok": False}, m, 10 ** 8)
    assert D.ask(s, m, 10 ** 8 + D.TICKS_PER_DAY)[0] == []


lua_test = make_test(before=lambda: D.LuaRuntime is not None)


@lua_test("lua: any: a piece on no level goes first too, only while finished_on; spent: a statue in reach goes, a bed never")
def _():
    lua = D.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(D.WORLD, (ROOT / "lua" / "ai-feat-finished.lua").read_text(encoding="utf-8"))
    G = lua.globals().G
    lua.execute("G.bld(20, 'Statue', 34, 34, 5, {jobs = {{job_type = 1, flags = {suspend = true}}}}); G.near = {[20] = true, [4] = true}")
    assert lua.eval("E.pieces_first({ids = {5}, any = true})").rejected
    lua.eval("E.mode({on = true})")
    assert lua.eval("E.pieces_first({ids = {5}})").rejected
    assert list(lua.eval("E.pieces_first({ids = {5}, any = true})").ids.values()) == [5]
    assert lua.eval("E.pieces_drop({ids = {20}})").rejected and lua.eval("E.pieces_drop({ids = {4}, spent = true})").rejected
    r = lua.eval("E.pieces_drop({ids = {20, 4}, spent = true})")
    assert r.ok and list(G.dropped.values()) == [20]


if __name__ == "__main__":
    sys.exit(finish())
