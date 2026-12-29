"""(0.119) A killer with a cell who is not in it (old fort A, 28 Dec 2026: Shorast, unit 17795). For most of two years his cell read "not
locked yet"; he had its burrow alone, with nothing in it, and drank only once past 50000, seven times over. The let-outs and the last
resort looked at locked cells alone; no hauler was ever given a load for a cell's pile (128 of each kind lost, none ever on DF's job
board); killer_cell was asked 156 times. Now he is out of the burrow at the levels of one locked in, set back at the last, set down in his
cell once the haulers had their day, and asked for less and less.

    python tests/test_119_n4_cell.py
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, make_test, need_lua  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402
import test_114_refstore_watch as R  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

test = make_test()
DAY = 1200


def loose(door=True):
    """Given a cell, its pile made and empty; he walks the fort."""
    need_lua()
    lua, env, w = K.world()
    u = w.unit(K.T(lua, {"id": 3, "name": "Dent", "citizen": True, "pos": {"x": 10, "y": 10, "z": 100}, "flags1": {}}))
    w.bedrooms[1] = K.T(lua, {"id": 500, "x1": 20, "y1": 20, "x2": 22, "y2": 22, "z": 100, "assigned_unit_id": -1})
    d = w.door(K.T(lua, {"id": 600, "x": 23, "y": 21, "z": 100})) if door else None
    w.bed(20, 20, 100)
    env.reqscript = lua.eval("""function(env, w) local old = env.reqscript
        env.dfhack.units.teleport = function(u, p) if w.stuck then return false end u.pos = p; w.moves = (w.moves or 0) + 1 return true end
        env.df.job_type = {[9] = 'Rest'}
        return function(n)
          if n == 'ai-threats' then return {load_state = function() return {cells = {}} end, drop_path = function() end,
              cell_spot = function(z) return {x = z.x1 + 1, y = z.y1 + 1, z = z.z} end} end
          return old(n) end end""")(env, w)
    K.cell(lua, env, [3])                             # placed
    K.cell(lua, env, [3])                             # its pile made
    return lua, env, w, u, d


def row(env):
    return K.py(env.report())["cells"][0]


def in_burrow(w):
    return any(b.units[3] for b in w.burrows.values() if str(b.name).startswith("AI killer cell"))


@test("lua: a cell given and he not in it: thirsty, he is let out of its burrow, with no brain asking, and taken back once he drank")
def _():
    lua, env, w, u, _d = loose()
    assert in_burrow(w) and env.fed_held() == 0
    u.counters2.thirst_timer = 21000
    assert env.fed_held() == 1 and not in_burrow(w), "he may drink anywhere"
    r = row(env)
    assert r["out"] is True and r["let_outs"] == 1 and r["idle"] is True, r
    u.counters2.thirst_timer = 100
    assert not row(env).get("idle")
    K.cell(lua, env, [3])
    assert in_burrow(w) and not row(env).get("out")


@test("lua: he drinks nowhere all the same, in a tantrum or in chains: set back before 50000, on record; the report does it too")
def _():
    lua, env, w, u, _d = loose()
    u.counters2.thirst_timer, u.counters2.hunger_timer = 47600, 60000
    lua.execute("local env, u = ...; env.df.soldier_mood_type = {[2] = 'Tantrum'}; u.counters = {soldier_mood = 2}", env, u)
    assert env.fed_held() == 1 and u.counters2.thirst_timer == 0 and u.counters2.hunger_timer == 60000
    r = row(env)
    assert r["fed"] == 1 and r["fed_last"]["thirst"] == 47600 and r["fed_last"]["locked"] is False, r
    u.counters2.hunger_timer = 72600
    row(env)
    assert u.counters2.hunger_timer == 0


@test("lua: he does not come: a day for the haulers, then he is set down in it and locked in at once; an empty pile makes it two")
def _():
    for drink in (True, False):
        lua, env, w, u, d = loose()
        if drink:
            w.contents[701] = lua.table_from([w.item(1, 20)])
        K.advance(env, 600)
        assert K.cell(lua, env, [3])["waiting"] == ["Dent"] and not w.moves
        K.advance(env, 700)
        r = K.cell(lua, env, [3])
        assert bool(r["locked"]) == drink, (drink, r)
        K.advance(env, 1200)
        if not drink:
            r = K.cell(lua, env, [3])
        assert r["locked"] == ["Dent"] and (u.pos.x, u.pos.y) == (21, 21) and d.door_flags.forbidden is True, r


@test("lua: no door, abed, or the move refused: he stays where he is, the asks come further and further apart")
def _():
    lua, env, w, u, _d = loose(door=False)
    K.advance(env, 5 * DAY)
    K.cell(lua, env, [3])
    assert not w.moves
    lua, env, w, u, _d = loose()
    u.job = K.T(lua, {"current_job": {"job_type": 9}})
    K.advance(env, 3 * DAY)
    assert K.cell(lua, env, [3])["move_error"] == "he lies in a bed" and not w.moves
    lua, env, w, u, d = loose()
    w.stuck = True
    asked = 0
    for _i in range(200):                             # a hundred days, a look each half day
        if not row(env).get("idle"):
            K.cell(lua, env, [3])
            asked += 1
        K.advance(env, DAY // 2)
    assert 10 <= asked <= 22, asked
    w.stuck = None
    u.pos = K.T(lua, {"x": 21, "y": 21, "z": 100})    # he comes by himself: at once
    assert not row(env).get("idle") and K.cell(lua, env, [3])["locked"] == ["Dent"] and d.door_flags.forbidden is True


@test("lua: his pile is open to the haulers while the cell is unlocked, not once it is locked nor with one raging in it; switched off: as before")
def _():
    lua, env, w, u, _d = loose()
    assert list(K.py(env.open_piles())) == [701]
    u.pos = K.T(lua, {"x": 21, "y": 21, "z": 100})
    u.race, u.enemy.normal_race = 1301, 1
    assert not K.py(env.open_piles())
    u.race, u.enemy.normal_race = 1, -1
    K.cell(lua, env, [3])
    assert not K.py(env.open_piles()) and row(env)["locked"] is True
    lua, env, w, u, _d = loose()
    env.cell(K.T(lua, {"units": [3], "sure": False}), False)
    u.counters2.thirst_timer = 48000
    assert env.fed_held() == 0 and not K.py(env.open_piles()) and u.counters2.thirst_timer == 48000 and not row(env).get("idle")


@test("lua: the watch gives a cell's load to a hauler while the cell is open; a locked one's to nobody")
def _():
    from lupa.lua53 import LuaRuntime
    for is_open in (True, False):
        need_lua()
        W = LuaRuntime(unpack_returned_tuples=True).execute("""local src, open = ...
            local W = (function(...) """ + R.SIM + """ end)(src)
            W.got = 0
            W.M.GAME.open_cells = function() return open and {[1805] = true} or {} end
            W.M.GAME.hands = function(rows) W.got = W.got + #rows return {} end
            return W""", (ROOT / "lua/ai-store-watch.lua").read_text(encoding="utf-8"), is_open)
        W.pile(1, "", 1, 30, 100)
        pile = W.pile(1805, "AI cell larder 17795", 20, 21, 80)
        b = W.item("BARREL", 1, 4, 100)
        W.item("DRINK", 25, 0, 0, b)
        W.M.ordered(pile, b, W.job(b, "StoreItemInStockpile", None, 20, 80), "DRINK", 25)
        W.run(100)
        assert (W.got > 0) == is_open, (is_open, W.got)


def state(**cell):
    return K.state([K.krow(5, "Dent", ago=5 * DAY)], cells=[K.empty_cell(5, locked=False, **cell)])


@test("brain: one the cell action can do nothing for now is not asked about; the switch goes along")
def _():
    assert K.run(state(), Memory())[0]
    assert not K.run(state(idle=True), Memory())[0]
    assert not K.run(state(idle=True, out=True), Memory())[0]
    assert K.run(state(idle=True, door_free=True), Memory())[0], "a room with a door is free: he is moved"
    import planner_killers as PK
    props: list = []
    PK._killer_rule(state(), dict(PLANNER_CONFIG, cell_sure_on=False), props, [], Memory())
    assert props[0].action["sure"] is False


@test("brain: thirst set back by hand is said, each time once")
def _():
    m, fed = Memory(), {"tick": 77, "thirst": 47600, "hunger": 9, "locked": False}
    said = [n for _i in range(2) for n in K.run(state(fed=1, fed_last=fed), m)[1] if "set back to 0 directly" in n]
    assert len(said) == 1 and "thirst 47600" in said[0], said
    said = [n for n in K.run(state(fed=2, fed_last=dict(fed, tick=90)), m)[1] if "set back to 0 directly" in n]
    assert len(said) == 1


@test("brain: a prisoner with a cell of the AI's is not proposed for release (refused every cycle); the others are")
def _():
    from planner_society import _prisoner_water_rule
    s = {"justice": {"prisoners": [{"id": 5, "name": "Dent", "days": 30, "thirst": 26000}]}, "killers": {"list": [], "cells": [{"unit_id": 5}]}}
    props: list = []
    _prisoner_water_rule(s, dict(PLANNER_CONFIG), props, [])
    assert not props, props
    s["justice"]["prisoners"].append({"id": 6, "name": "Urist", "days": 30, "thirst": 26000})
    _prisoner_water_rule(s, dict(PLANNER_CONFIG), props, [])
    assert len(props) == 1 and "Urist" in props[0].reason and "Dent" not in props[0].reason, props


@test("brain: a cell's pile to which nothing comes is said once in 28 days, with the count; a day on which something came at once")
def _():
    import planner_store_watch as SW
    ctx, notes = types.SimpleNamespace(memory=types.SimpleNamespace(ext={}), cfg={}), []
    def day(n, **last):
        r = {"pile": "AI cell larder 17795", "id": 1805, "today": {"day": n + 1, "start": 0},
             "last": {"day": n, "start": 0, "asked": 1, "lost": {"nobody took it": 1}, **last}}
        SW.stores_rule({"defence": {"stores": {"rows": [r]}}}, ctx, [], notes)
    for n in range(100, 129):
        day(n)
    assert len(notes) == 2 and "the same on 28 days" in notes[1], notes
    day(129, arrived=1, came={"ordered": 25}, lost={})
    assert len(notes) == 3


if __name__ == "__main__":
    finish()
