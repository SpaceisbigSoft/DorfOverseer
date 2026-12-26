"""(0.112) The vampire's cell of 25 Dec 2026: jail zone 90,162-92,164 of level 164, its door at 89,163 locked once by the AI,
"locked: true" for twelve days, he at 91,163 in it to the end, and DF's walk map joining him to the fort all the while.

    python tests/test_112_cell_shut.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402
import test_110_beasts_rare as R  # noqa: E402

DAY = 1200


def jail(rooms=1, wall=None):
    """The jail level as dug (ai-layouts, orient 3): his cell, its door; further rooms the same, 20 tiles apart."""
    need_lua()
    lua, env, w = K.world()
    u = w.unit(K.T(lua, {"id": 3, "name": "Inod", "citizen": True, "vamp": True, "pos": {"x": 119, "y": 164, "z": 169}, "flags1": {}}))
    doors = []
    for i in range(rooms):
        x = 90 - 20 * i
        w.dungeons[i + 1] = K.T(lua, {"id": 1054 + i, "x1": x, "y1": 162, "x2": x + 2, "y2": 164, "z": 164, "assigned_unit_id": -1})
        doors.append(w.door(K.T(lua, {"id": 900 + i, "x": x - 1, "y": 163, "z": 164})))
    env.reqscript = lua.eval("""function(env, w) local old = env.reqscript
        w.apart, w.key, w.in_wall = false, nil, true
        env.dfhack.units.teleport = function(u, p) u.pos = p return true end
        local L = {office = function() return false end, kept = function() return true end, leaving = function() return {} end,
                   apart = function() return w.apart end, in_wall = function() return w.in_wall end,
                   wall_in = function() if w.key then return w.key end return nil, 'no walled cell to spare' end,
                   wall_out = function() w.out = true return true end}
        return function(n)
          if n == 'ai-threats' then return {load_state = function() return {cells = {}} end, drop_path = function() end,
              cell_spot = function(z) return {x = z.x1 + 1, y = z.y1 + 1, z = z.z} end} end
          if n == 'ai-lurkers' then return L end
          return old(n) end end""")(env, w)
    if wall:
        w.key = wall

    def ask(ticks=1300):
        r = K.py(env.cell(K.T(lua, {"units": [3]}), False))
        K.advance(env, ticks)
        return r
    return lua, env, w, u, doors, ask, lambda: K.py(env.report())["cells"][0]


@test("lua: the evidence: locked, he in it, DF walks out of it: the report says not shut and why; one the walk map parts is shut; unread: neither")
def _():
    _l, env, w, u, doors, ask, cell = jail()
    ask(), ask()
    assert (u.pos.x, u.pos.y, u.pos.z) == (91, 163, 164)
    assert ask(0)["locked"] == ["Inod"] and doors[0].door_flags.forbidden is True
    c = cell()
    assert c["locked"] is True and c["shut"] is False and "DF walks out" in c["why"], c
    w.apart = True
    assert cell()["shut"] is True and "why" not in cell()
    w.apart = None
    assert "shut" not in cell()
    w.apart, u.pos.x = True, 119
    assert cell()["shut"] is False and "not in it" in cell()["why"]


@test("lua: a room that does not shut is given up for the next one, its door unlocked; all tried: from the first again, never 'done'")
def _():
    _l, env, w, u, doors, ask, cell = jail(rooms=2)
    for _i in range(3):
        ask()
    r = ask()
    assert "DF walks out" in r["not_shut"] and r["placed"] == ["Inod"] and doors[0].door_flags.forbidden is False, r
    ask(), ask()
    assert u.pos.x == 71 and doors[1].door_flags.forbidden is True and cell()["shut"] is False
    r = ask()
    assert "no jail zone" in r["error"], r
    assert ask()["placed"] == ["Inod"]
    w.apart = True
    ask(), ask()
    assert cell()["shut"] is True
    assert ask().get("nothing_to_do") is True


@test("lua: he is out of it, or its door was unlocked by somebody: the same room again; the door by the game's own look at once")
def _():
    _l, env, w, u, doors, ask, cell = jail()
    w.apart = True
    ask(), ask(), ask()
    doors[0].door_flags.forbidden = False
    assert "unlocked" in cell()["why"]
    env.doors_look(5)
    assert doors[0].door_flags.forbidden is True and cell()["relocked"] == 1 and cell()["shut"] is True
    env.doors_look(6)
    assert cell()["relocked"] == 1
    u.pos.x = 119
    ask()
    assert u.pos.x == 91
    ask()
    assert cell()["shut"] is True


@test("lua: a walled cell to spare: straight behind it, the room given back; no longer kept: let out; found outside it: in again")
def _():
    _l, env, w, u, doors, ask, cell = jail()
    ask(), ask(), ask()
    w.key = "vault:128,158,169"
    r = ask()
    c = cell()
    assert r["locked"] == ["Inod"] and c["kind"] == "vault" and c["shut"] is True and doors[0].door_flags.forbidden is False, (r, c)
    assert ask().get("nothing_to_do") is True
    w.in_wall = False
    assert cell()["shut"] is False
    assert ask()["locked"] == ["Inod"]
    env.cell(K.T(_l, {"units": []}), False)
    assert w.out is True


@test("lua, the werebeasts' own watcher: he goes into a spare vault, stays past six days and the moon and a lost record, and is out once no vampire; none is taken the cursed may need")
def _():
    need_lua()
    import test_106_weres as W
    g = W.World()
    kept = g.lua.execute("""local e, src = ...
        local old, K = e.reqscript, {cells = {}}
        e.dfhack.units.isBloodsucker = function(u) return u.vamp == true end
        e.dfhack.units.getCitizens = function() local o = {} for _, u in pairs(e.G.cit) do table.insert(o, u) end return o end
        e.dfhack.maps.getWalkableGroup = function(p) return e.W.walk_group(p.x, p.y, p.z) or 0 end
        e.df.mood_type = {Berserk = 7}
        local L
        e.reqscript = function(n)
            if n == 'ai-killers' then return {state = function() return K end, doors_look = function() end} end
            if n == 'ai-lurkers' then return L end
            return old(n) end
        L = setmetatable({}, {__index = e})
        assert(load(src, 'ai-lurkers', 't', L))()
        e.L = L
        return K""", g.E, (ROOT / "lua" / "ai-lurkers.lua").read_text(encoding="utf-8"))
    g.x("G.unit(9, 'Inod', 30, {vamp = true, mood = -1})")
    g.start(want=2, t=60000)
    g.run(90000)
    assert g.ready() >= 2, g.ready()
    him = g.G.cit[9]
    g.x("G.cit[1].cursed = true")
    n = g.ready()
    got = g.E.L.wall_in(him)
    if n <= 2:
        assert isinstance(got, tuple) and "to spare" in got[1], got
    g.x("G.cit[1].cursed = false")
    assert g.E.L.apart(him) is False
    key = g.E.L.wall_in(him)
    assert isinstance(key, str) and key.startswith("vault:") and g.held(9) and g.E.L.in_wall(him) is True, key
    kept.cells["9"] = g.lua.table_from({"kind": "vault"})
    assert g.E.L.walled(him) is True and g.E.L.apart(him) is True
    assert g.E.L.wall_in(him) == key, "in it already"
    g.run(130000)
    assert g.held(9) and not g.log("out"), g.log()
    kept.cells["9"] = None                         # (0.115, the owner: for good; a record lost lets nobody out)
    g.run(131000)
    assert g.held(9), g.log()
    g.x("G.cit[9].vamp = false")
    g.run(131200)
    assert not g.held(9) and g.log("out"), g.log()


@test("brain: a vampire's cell that reads locked and is not shut is asked for again, and said; walled in: no more; with no room at all: asked too")
def _():
    row = dict(R.vamp(), kept=True)
    cell = {"unit_id": 1, "locked": True, "foodless": True, "let_outs": 0, "kind": "jail"}
    got, notes = R.ask([dict(row, cell={"locked": True})], [dict(cell, shut=False, why="its doors are locked, yet DF walks out of it")])
    assert got == [{"type": "killer_cell", "units": [1]}] and any("DF walks out" in n for n in notes), (got, notes)
    assert R.ask([dict(row, cell={"locked": True})], [dict(cell, shut=True, kind="vault")])[0] == []
    assert R.ask([dict(row, cell={"locked": True})], [cell])[0] == [], "the walk map unread: as before"
    assert R.ask([row], rooms=0)[0] == [{"type": "killer_cell", "units": [1]}]
    from effects import beasts_rare_dangers as E
    r = {"killers": {"list": [{"id": 1, "kind": "vampire"}], "cells": [dict(cell, shut=False)]}}
    check = E.EFFECTS[0]["check"]
    assert E.vampires_loose(r) == 1 and check({}, r, {"units": [1]}, {}) is False
    r["killers"]["cells"][0]["shut"] = True
    assert E.vampires_loose(r) == 0 and check({}, r, {"units": [1]}, {}) is True


@test("lua: homes: one in a cell, or a vampire on his way to one, wants no bedroom; a cursed dwarf in his own form does")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-homes.lua").read_text(encoding="utf-8")
    fn = re.search(r"\nfunction held_people\(\).*?\nend\n", src, re.S).group(0)
    out = LuaRuntime().execute("""local e = setmetatable({
        reqscript = function() return {state = function() return {cells = {['4'] = {}}, seen = {['5'] = {}, ['6'] = {}}} end} end,
        df = {unit = {find = function(id) return {id = id} end}}, dfhack = {units = {isBloodsucker = function(u) return u.id == 5 end}}}, {__index = _G})
        return assert(load((...) .. ' return held_people()', 'h', 't', e))()""", fn)
    assert dict(out) == {4: True, 5: True}
    assert "if not held[p.id] and not housed(by, p)" in src and "housed(by, p) or held[p.id]" in src


if __name__ == "__main__":
    finish()
