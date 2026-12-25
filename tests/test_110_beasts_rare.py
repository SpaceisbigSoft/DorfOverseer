"""(0.110) 2.5, the fort's side: a citizen vampire celled for good, cells looked after, far undead, burning grass.

    python tests/test_110_beasts_rare.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402
import planner_killers as PK  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

OFF = {"rare_dangers_on": False}
SQUAD = {"id": 40, "name": "The Axes", "members": 5, "power": {"armed": 5}}


def vamp(**kw):
    return K.krow(1, "Vamp", kind="vampire", conf="certain", people=0, **dict({"seen_ticks": 9000}, **kw))


def ask(rows, cells=(), rooms=5, cfg=None, squads=(SQUAD,)):
    s = K.state(rows, cells=list(cells))
    s["killers"]["rooms"] = rooms
    s["military"] = {"squads": list(squads)}
    out, notes = [], []
    PK._killer_rule(s, dict(PLANNER_CONFIG, **(cfg or {})), out, notes, Memory())
    return [p.action for p in out], notes


@test("a citizen vampire: a week to be sent away, then a cell, never a kill order the bridge refuses; one celled stays, whatever the clock says")
def _():
    assert ask([vamp(seen_ticks=2000)])[0] == []
    assert ask([vamp()])[0] == [{"type": "killer_cell", "units": [1]}]
    assert ask([vamp()], cfg=dict(OFF, lurkers_vampire_on=False))[0][0]["type"] == "squad_orders"
    cell = {"unit_id": 1, "locked": True, "foodless": True, "let_outs": 0}
    for seen in (700, 9000):                          # (the first sighting lost with the record: not let out again)
        got, _n = ask([vamp(seen_ticks=seen, cell={"locked": True})], [cell])
        assert got == [], (seen, got)
    got, _n = ask([vamp(seen_ticks=700, cell={"locked": True})], [cell], cfg=dict(OFF, lurkers_vampire_on=False))
    assert got == [{"type": "killer_cell", "units": [], "rare": False, "lurkers": False}], got


@test("the vampire in a cell is not sent off the map out of it")
def _():
    from planner_military_threats import _hazard_rules
    s = K.state([vamp()], cells=[{"unit_id": 1, "locked": True}])
    s.update(deep={"cursed": [{"id": 1, "name": "Vamp", "kind": "vampire"}]}, hazards={}, military={"squads": []}, others_on_map={"threats": []})

    def go(cfg):
        out = []
        _hazard_rules(s, Memory(), dict(PLANNER_CONFIG, **cfg), out, [], {"expel_vampires": True})
        return [p.action["type"] for p in out if p.rule == "cursed"]
    assert go({}) == [] and go(OFF) == ["expel_dwarf"]


@test("no room for a new prisoner: the ones in a cell get their drink all the same; a vampire is asked for too (0.112: behind rock, no room needed)")
def _():
    old = K.krow(43, "Calm", people=2, conf="strong", ago=5 * K.DAY)
    new = K.krow(44, "New", people=2, conf="strong", ago=5 * K.DAY)
    got, notes = ask([old, new], [K.empty_cell(43)], rooms=0)
    assert got == [{"type": "killer_cell", "units": [43]}] and any("no jail zone" in n for n in notes), got
    assert ask([old, new], [K.empty_cell(43)], rooms=0, cfg=OFF, squads=())[0] == []
    assert ask([new], rooms=0)[0] == [] and ask([vamp()], rooms=0, cfg={"lurkers_vampire_on": False})[0] == []
    assert ask([vamp()], rooms=0)[0] == [{"type": "killer_cell", "units": [1]}]


@test("lua: a vampire's cell has no pile and opens for no haulers; the switch off: as before")
def _():
    need_lua()

    def go(rare):
        lua, env, w = K.world()
        u, d = K.locked_in(lua, env, w)
        env.curse_kind = lua.eval("function(u) return 'vampire' end")
        o = {"units": [3], "rare": rare}
        for _i in range(3):
            env.cell(K.T(lua, o), False)
            K.advance(env, 3 * K.DAY)
        locked = d.door_flags.forbidden
        K.py(env.cell(K.T(lua, o), False))
        return (locked or d.door_flags.forbidden), K.py(env.report())["cells"][0]
    shut, row = go(True)
    assert shut is True and row.get("foodless") is True and not row.get("stocking") and not PK._pile_waits(row), row
    _shut, row = go(False)
    assert not row.get("foodless")


@test("lua: a were in dwarf form is an emergency about the full moon only; the moon unread: always")
def _():
    need_lua()
    lua, env, w = K.world()
    env.reqscript = lua.eval("""function(env) local old, W = env.reqscript, {OUT_FROM = 2, IN_FROM = 26, p = 10}
        W.phase_now = function() return W.p end; env.W = W
        return function(n) if n == 'ai-feat-weres' then return W end return old(n) end end""")(env)
    for p, far in ((10, True), (23, True), (24, False), (26, False), (0, False), (1, False), (2, True), (None, False)):
        env.W.p = p
        assert env.moon_far() is far, p


@test("far undead do not hold up the rotting of the bodies, those near or unread do")
def _():
    from planner_threats import _undead

    def go(rows, cfg=None, n=None):
        s = K.state([])
        s.update(others_on_map={"threats": []}, settings={})
        out = []
        t = {"undead": {"undead": len(rows) if n is None else n, "reanimating": True, "surface_corpses": 50, "list": rows}}
        s["threats"] = t
        _undead(s, dict(PLANNER_CONFIG, **(cfg or {})), t, out, [])
        return [p.action["type"] for p in out]
    far = {"id": 1, "distance": 90, "can_reach_dwarves": True}
    assert go([far]) == ["prune_remains"] and go([far], OFF) == []
    assert go([dict(far, distance=20)]) == [] and go([dict(far, distance=None)]) == []
    assert go([far], n=3) == []                       # two of them not listed: unread
    assert go([dict(far, distance=20, can_reach_dwarves=False)]) == ["prune_remains"]


@test("lua: burning grass (event.fires, no flow) is seen, 300 tiles of it at most")
def _():
    need_lua()
    import re
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-threats.lua").read_text(encoding="utf-8")
    fn = re.search(r"\nFIRES_READ = .*?\nlocal function fire_points\(\).*?\nend\n", src, re.S).group(0)
    lua = LuaRuntime()
    go = lua.execute("""local src = ...
        return function(n)
            local fires = {}
            for i = 1, n do fires[i] = {pos = {x = i, y = 2, z = 3}} end
            local e = {pcall = pcall, table = table, FIRE_FLOWS = {}, flows_typed = function() return {} end,
                       ipairs = function(t) return function(_, i) i = i + 1; if t[i + 1] then return i, t[i + 1] end end, t, -1 end,
                       df = {global = {world = {event = {fires = fires}}}}}
            return #assert(load(src .. ' return fire_points()', 'f', 't', e))()
        end""", fn)
    assert (go(0), go(6), go(900)) == (0, 6, 300)


@test("the effects read these reports")
def _():
    from effects import beasts_rare_dangers as E
    r = {"killers": {"list": [{"id": 1, "kind": "vampire"}, {"id": 2, "kind": "killer"}],
                     "cells": [{"unit_id": 2, "locked": True, "drink": 0}]},
         "threats": {"undead": {"reanimating": True, "surface_corpses": 7}, "fire": {"fires": 3, "guarded_tiles": 9}}}
    assert E.vampires_loose(r) == 1 and E.cells_dry(r) == 1 and E.bodies_in_evil_land(r) == 7
    cell, rot, fire = (e["check"] for e in E.EFFECTS)
    assert cell({}, r, {"units": [2]}, {}) is True and cell({}, r, {"units": [1, 2]}, {}) is False
    assert rot(r, r, {}, {}) is False and fire(r, r, {}, {}) is True and fire(r, r, {"lift": True}, {}) is False
    for m in E.MEASURES:
        assert m["read"]({}) is None
    for e in E.EFFECTS:
        assert e["check"]({}, {}, {}, {}) is None


if __name__ == "__main__":
    finish()
