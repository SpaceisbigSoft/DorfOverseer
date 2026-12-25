"""(0.111) The snatcher of 25 Dec 2026: who goes at him, for how long, and what the alarm does meanwhile.

    python tests/test_111_lurkers_thief.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
import test_k48_thieves_crowd as F  # noqa: E402
import test_fix148_switches as A  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan, note_cycle, abs_tick  # noqa: E402
import planner_lurkers as P  # noqa: E402

G2 = json.loads((ROOT / "tests" / "fixtures" / "lurkers_game2.json").read_text(encoding="utf-8"))
HIM = G2["arrival"]["id"]
OFF = dict(PLANNER_CONFIG, lurkers_on=False)


def fort(hidden=False, inside=False, civ=150, tiles=(), on=(), days=0.0, near=150):
    """The fort of that game, him in it. on: the squads whose kill order names him."""
    s = F.fort([{"id": HIM, "name": "Goblin Snatcher", "thief": "snatcher", "invader": True, "can_reach_dwarves": True, "crowd": 0,
                 "size": 15000, "layer": "upper_levels", "pos": dict(G2["arrival"]["pos"]), "distance_to_nearest_dwarf": near,
                 **({"hidden": True, "ambush": True} if hidden else {})}],
               squads=[dict(copy.deepcopy(q), **({"ai_orders": 1, "orders": 1, "kill_ids": [HIM]} if q["id"] in on else {})) for q in G2["squads"]])
    s["entrances"] = {"scanned": True, "entrances": copy.deepcopy(G2["entrances"]), "intruders_inside": [HIM] if inside else []}
    if not hidden:                              # (the threats section leaves out whom DF hides)
        s["threats"]["thieves"] = {"now": 1, "list": [{
            "id": HIM, "name": "Goblin Snatcher", "kind": "snatcher", "inside": inside, "can_reach_dwarves": True, "distance": near,
            "civ_near": civ, "squads": [{"id": i, "tiles": n} for i, n in tiles], "kill_ok": True, "pos": dict(G2["arrival"]["pos"])}]}
    s["date"]["tick"] += int(days * 1200)
    return s


def sent(s, m=None, cfg=PLANNER_CONFIG):
    return sorted(p.action["squad_id"] for p in plan(s, m or Memory(), cfg)[0]
                  if p.action.get("type") == "squad_orders" and HIM in (p.action.get("kill") or []))


@test("nobody has seen him yet, at the map's edge: no squad is told of him (0.110: 192 went in the same cycle); within the walls: yes")
def _():
    assert sent(fort(hidden=True)) == [] and sent(fort(hidden=True), cfg=OFF) == [192]
    assert sent(fort(hidden=True, inside=True)), "the stalkers' rule: an ambusher among the dwarves"


@test("seen: the crossbows and a squad that is a match for him, together; never the three recruits, first in the list")
def _():
    assert sent(fort()) == [200, 206] and sent(fort(), cfg=OFF) == [192]
    near = [(192, 4), (214, 20), (206, 90), (200, 95)]
    assert sent(fort(tiles=near)) == [200, 214], "of those that are a match, the nearest"


@test("one fit squad stays home; one alone at him gets another after half a day, or once he is near")
def _():
    s = fort()
    s["military"]["squads"] = [q for q in s["military"]["squads"] if q["id"] in (206, 214)]
    assert sent(s) == [206]
    m = Memory()
    s = fort(on=(192,))
    note_cycle(s, m)
    assert sent(s, m) == []
    s = fort(on=(192,), days=0.6)
    note_cycle(s, m)
    assert sent(s, m) in ([206], [200]), sent(s, m)
    assert sent(fort(on=(192,), civ=10)) != []


@test("three days after him outside: home, the pack with them; no new order while he keeps away; near again: out again")
def _():
    m, back = Memory(), lambda ps: sorted(p.action["squad_id"] for p in ps if p.action.get("clear"))
    for d in (0, 1, 2):
        s = fort(on=(200, 206), days=d)
        note_cycle(s, m)
        assert back(plan(s, m)[0]) == [], d
    s = fort(on=(200, 206), days=3.1)
    note_cycle(s, m)
    props, notes = plan(s, m)
    assert back(props) == [200, 206] and any("no more chase" in n for n in notes), (back(props), notes[:9])
    s = fort(days=4)
    note_cycle(s, m)
    assert sent(s, m) == []
    pulse = fort(days=4.1)
    pulse["threats"] = {}                      # (no distances in a pulse: nothing is known to have changed)
    note_cycle(pulse, m)
    assert P.given_up(m, HIM)
    s = fort(days=5, civ=12)
    note_cycle(s, m)
    assert sent(s, m) == [200, 206]
    m2 = Memory()
    for d in (0, 1, 2, 3, 4):                  # near a civilian all the while: no time runs out
        s = fort(on=(200, 206), days=d, civ=8)
        note_cycle(s, m2)
    assert back(plan(s, m2)[0]) == []


@test("within the walls: a third squad at the nearest way out; it is kept there, and is not one of those sent at him")
def _():
    s = fort(inside=True, civ=12)
    s["threats"]["thieves"]["list"][0]["pos"] = s["others_on_map"]["threats"][0]["pos"] = {"x": 110, "y": 145, "z": 166}
    ps = plan(s, Memory())[0]
    st = [p.action for p in ps if p.rule == "thief_watch"]
    assert len(st) == 1 and (st[0]["x"], st[0]["y"]) == (108, 149) and st[0]["squad_id"] not in sent(s), st
    s = fort(inside=True, civ=12, on=(200, 206))
    q = next(q for q in s["military"]["squads"] if q["id"] == 214)
    q.update(ai_orders=1, orders=1, stationed={"x": 108, "y": 149, "z": 165})
    ps = plan(s, Memory())[0]
    assert not [p for p in ps if p.rule == "thief_watch"] and not [p for p in ps if p.action.get("squad_id") == 214], [p.action for p in ps]


@test("the alarm: not for one 150 tiles from every civilian; for one near, inside, or whose distance was not read")
def _():
    def up(s, cfg=PLANNER_CONFIG):
        m = Memory()
        note_cycle(s, m)
        return any(p.action == {"type": "civ_alert", "on": True} for p in plan(s, m, cfg)[0])
    assert not up(fort()) and up(fort(), OFF)
    assert up(fort(civ=40)) and up(fort(inside=True)) and up(fort(civ=None))


@test("the alarm's half a day for a snatcher ends it: 'held 118 s more' kept it up 9.2 game days")
def _():
    from planner_alarm import SNATCH_CAP_WHY
    why = SNATCH_CAP_WHY + " 25 game hour(s) (1 snatcher(s) still about, a squad on them)"
    raised = "1 snatcher(s) among the dwarves (a snatcher takes children)"

    def down_at(cfg):
        keep, m = A.CFG, Memory()
        A.CFG = cfg
        try:
            A.alarm(m, 0, False, A.ON, raised)
            for w in range(15, 900, 15):
                if A.alarm(m, w, True, A.OFF, why)[0]:
                    return w
        finally:
            A.CFG = keep
    on, off = down_at(dict(PLANNER_CONFIG)), down_at(OFF)
    assert on is not None and on <= 45 and (off is None or off > 100), (on, off)


@test("lua: how near he is to a civilian and to each squad's nearest soldier")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    out = lua.execute("""
      local function u(x, z, sq) return {pos = {x = x, y = 0, z = z}, military = {squad_id = sq}} end
      local env = setmetatable({}, {__index = _G})
      env.df, env.dfhack = {global = {}}, {units = {getCitizens = function() return {u(50, 10, -1), u(30, 12, -1), u(20, 10, 7), u(5, 10, 7), u(9, 10, 3)} end}}
      assert(load((...), 'l', 't', env))()
      local row = {}
      env.thief_facts(row, {pos = {x = 0, y = 0, z = 10}})
      return row""", module_src("ai-lurkers.lua"))
    assert out.civ_near == 36 and [(r.id, r.tiles) for r in out.squads.values()] == [(7, 5), (3, 9)], dict(out)


if __name__ == "__main__":
    finish()
