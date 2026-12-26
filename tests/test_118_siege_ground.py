"""(0.118, 5.1) `ground --armies 8` traced whole: what would have cost a line or told a false one.

    python tests/test_118_siege_ground.py
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402



def borrow(name: str) -> SimpleNamespace:
    """Another test file's helpers without its tests."""
    f = ROOT / f"tests/{name}.py"
    tree = ast.parse(f.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "_")]
    space = {"__name__": name, "__file__": str(f)}
    exec(compile(tree, str(f), "exec"), space)  # noqa: S102
    return SimpleNamespace(**space)


GL, TG = borrow("test_110_gauntlet_lua"), borrow("test_112_siege_ground")
import scenario_ground as SGR  # noqa: E402

DAY = 1200
py = GL.py


def to_lua(lua, v):
    if isinstance(v, dict):
        return lua.table_from({k: to_lua(lua, x) for k, x in v.items()})
    return lua.table_from([to_lua(lua, x) for x in v]) if isinstance(v, (list, tuple)) else v


@test("Lua: one of a former army left in a cage is no attack under way: the next army is not refused")
def _():
    need_lua()
    _lua, W, stage = GL.siege()
    assert stage()["ok"]
    W.invade(True)
    u = W.unit(1, 2, 1)
    W.run(100)
    W.env.end_run()
    assert "under way" in stage()["error"], "he still walks about"
    u.flags1.caged = True
    assert stage()["ok"]


@test("Lua: after a save and a load the record of an army taken off the map refuses nobody; on a save no staging was on it does")
def _():
    need_lua()
    lua, W, stage = GL.siege()
    W.invade(True)
    assert "under way" in stage()["error"]
    W.tools.staged = lua.eval("function() return true end")
    assert stage()["ok"]


@test("Lua: what is left of a former army keeps its orders for this site: it is no army on its way, a new one is")
def _():
    need_lua()
    _lua, W, stage = GL.siege()
    W.army(80, 5000, 1430, 20)
    assert stage(civ=294)["ok"]
    W.run(200)
    assert py(W.env.facts())["state"] == "waiting"
    W.run(4 * DAY)
    assert py(W.env.facts())["state"] == "no_army"
    W.env.end_run()
    assert stage(civ=294)["ok"]
    W.army(81, 5000, 1430, 20)
    W.run(200)
    assert py(W.env.facts())["state"] == "army"


@test("Lua: from when one of them could be seen is told; hidden ones alone: not")
def _():
    need_lua()
    lua, W, stage = GL.siege()
    lua.execute("local W = ... W.env.dfhack.units.isHidden = function(u) return u.hidden == true end", W)
    assert stage()["ok"]
    W.invade(True)
    u = W.unit(1, 2, 0)
    u.hidden = True
    W.run(300)
    f = py(W.env.facts())
    assert f["arrived"] and "shown_at" not in f and f["shown_told"] is True, f
    u.hidden = False
    W.run(100)
    f = py(W.env.facts())
    assert f["shown_at"] > f["arrived"], f


def judged(change, days=12, how="fail"):
    return TG.ground(TG.Slot(change=change), armies=1, variants=("plain",))["parts"][0]


@test("no alarm: no fail for ambushers nobody could see, nor for a raid; a siege in sight without an alarm is one")
def _():
    def hidden(f, a, n):
        TG.held(f, a, n)
        f["siege"].pop("alarm_at", None)
        f["siege"]["shown_told"] = True
    assert judged(hidden)["kind"] == "held"

    def seen(f, a, n):
        hidden(f, a, n)
        f["siege"]["shown_at"] = f["siege"].get("arrived")
    assert judged(seen)["kind"] == "fail"

    def raid(f, a, n):
        seen(f, a, n)
        f["siege"].update(sieges=0, raids=1)
    s = TG.Slot(change=raid)
    kinds = {p["kind"] for p in TG.ground(s, armies=1, variants=("plain",))["parts"]}
    assert kinds == {"raid"}, kinds


@test("a threat about in the save's first minute is waited out, not the night's end")
def _():
    busy = {"ok": False, "rejected": True, "error": "there is already a threat on the map (a crundle)"}
    def breaks(op, n, slot):
        if op == "siege" and slot.abs() - slot.zero < 1.3 * DAY:
            return busy
        return None
    s = TG.Slot(breaks)
    r = TG.ground(s, armies=1)
    assert r["outcome"] == "pass", r["reasons"]


@test("Lua: how: each kill put down to the trap, the cage, the bridge, a post, the gate, inside or the field; one caught and killed after: once")
def _():
    g = GL.Game(8)
    W = g.W
    g.men[4].military.squad_id = g.men[5].military.squad_id = 1
    W.armed[5], W.armed[6] = "axe", "bow"
    W.T.gates = g.lua.eval("""function() return {key = function(x) return x end,
        GATES = {scanned = true, inside = {[9]=1,[10]=1,[11]=1,[12]=1,[13]=1,[14]=1,[15]=1,[16]=1,[40]=1}, entrances = {{id=1, kind='surface', x=20, y=5, z=10}, {id=2, kind='cavern', x=80, y=5, z=10}}}} end""")
    cause = {n: i for i, n in enumerate(GL.TYPES["death_type"]["v"])}
    rows = [("TRAP", -1, 21, "trap"), ("DRAWBRIDGE", -1, 21, "bridge"), ("SHOT", 6, 30, "post"), ("STRUCK_DOWN", 5, 22, "gate"), ("BLEED", -1, 40, "inside"),
            ("STRUCK_DOWN", 5, 80, "field")]
    want: dict = {"cage": 1}
    for i, (c, who, x, by) in enumerate(rows):
        u = W.unit(950 + i, x)
        W.incidents[i] = g.to({"death_cause": cause[c], "criminal": who})
        u.counters.death_id = i
        W.dead[950 + i] = True
        want[by] = want.get(by, 0) + 1
    W.unit(970, 80).flags1.caged = True
    W.start(g.to([*range(950, 956), 970]))
    W.run(100)
    h = g.how()
    assert h["credit"] == want and sorted(h["counted"]) == [*range(950, 956), 970], h
    W.dead[970] = True
    W.run(200)
    assert g.how()["ends"] == h["ends"] and g.how()["credit"] == want, "caught, then killed: once"


@test("Lua and the ground: those counted as ended before the save are not counted again after the load")
def _():
    need_lua()
    lua, W, stage = GL.siege()
    assert stage()["ok"]
    W.invade(True)
    for i in (1, 2, 3):
        W.unit(i, 2, 1)
    W.run(200)
    f = py(W.env.facts())
    lua2, W2, _s = GL.siege()
    W2.tick = W.tick
    W2.invade(True)
    for i in (1, 2, 3):
        W2.unit(i, 2, 1).dead = i < 3
    r = W2.env.resume(to_lua(lua2, json.loads(json.dumps(f))), W2.tools, to_lua(lua2, [1]))
    assert r.ok and sorted(py(W2.env.ids())) == [2, 3], "2 fell between the last look and the save: still to be counted"
    m = SGR.merge_how({"ends": {"trap": 1}, "credit": {"trap": 1}, "counted": [1]}, {"ends": {"soldier": 2}, "credit": {"trap": 1, "gate": 1}})
    assert m["credit"] == {"trap": 2, "gate": 1}, m
    assert SGR.credited(m["credit"]) == "trap 2, at a gate 1" and SGR.credited([]) == "-"


@test("the page of a game: an army that sat outside is a pass of the ground, and what had them is told")
def _():
    sys.path.insert(0, str(ROOT / "tools"))
    import tempfile
    import read_game as RG
    with tempfile.TemporaryDirectory() as t:
        part = {"name": "1 goblin", "outcome": "void", "kind": "held", "variant": "plain", "reasons": ["the fort HELD"], "army": 50, "killed": 44, "lost": 1,
                "deaths": [], "days": 30.0, "how": {"ends": {"trap": 4}, "credit": {"trap": 4, "gate": 9}}}
        (Path(t) / "armies.json").write_text(json.dumps({"scenario": "siege_ground", "outcome": "pass", "reasons": [], "parts": [part, dict(part, kind="no army")]}))
        missing: list = []
        rows = RG.results(Path(t), missing)["scenes"]
    assert [r["outcome"] for r in rows] == ["pass", "void"] and "held: 50 came, 44 killed, 1 of ours" in rows[0]["why"][0], rows
    assert "had by trap 4, gate 9" in rows[0]["figures"], rows[0]["figures"]


if __name__ == "__main__":
    finish()
