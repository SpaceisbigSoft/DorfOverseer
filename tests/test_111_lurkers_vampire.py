"""(0.111) Inod, tavern keeper and vampire, 25 Dec 2026: "has abandoned the settlement", and in the tavern twenty days later.

    python tests/test_111_lurkers_vampire.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
import test_110_beasts_rare as R  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402
import planner_lurkers as P  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

INOD = json.loads((ROOT / "tests" / "fixtures" / "lurkers_game2.json").read_text(encoding="utf-8"))["vampire"]
CELL = {"type": "killer_cell", "units": [1]}
OFF = {"lurkers_vampire_on": False}


def steps(row, cfg=None):
    out, notes = [], []
    P.leaving_rule({"killers": {"list": [], "cells": [], "leaving": [dict(INOD, **row)]}},
                   SimpleNamespace(cfg=dict(PLANNER_CONFIG, **(cfg or {})), memory=Memory()), out, notes)
    return [p.action for p in out], notes


@test("sent away and still here: a day later told again, then the map's edge, then taken back; each step once; the switch off: nothing")
def _():
    go = lambda **r: [a["step"] for a in steps(r)[0]]  # noqa: E731
    assert go(ticks=1100) == [] and go(ticks=1300) == ["walk"]
    assert go(ticks=1400, step="walk", step_ticks=100) == [] and go(ticks=2600, step="walk", step_ticks=1300) == ["edge"]
    assert go(ticks=4000, step="edge", step_ticks=1200) == ["take_back"] and go(ticks=9000, step="take_back", step_ticks=500) == []
    a, n = steps({"ticks": 24000})             # (20 days, as in the game: nobody said a word of him)
    assert a == [{"type": "expel_dwarf", "unit_id": 16788, "step": "take_back"}] and "still here" in n[0], (a, n)
    assert steps({"ticks": 24000}, OFF) == ([], [])


@test("one in office, a resident, one who did not go: a cell at once, no squad ever and not sent; else he is sent in his first hour")
def _():
    from planner_military_threats import _hazard_rules

    def asked(row, cfg=None):
        s = K.state([row])
        s.update(deep={"cursed": [{"id": 1, "name": "Vamp", "kind": "vampire"}]}, hazards={}, military={"squads": [R.SQUAD]}, others_on_map={"threats": []})
        out = []
        _hazard_rules(s, Memory(), dict(PLANNER_CONFIG, **(cfg or {})), out, [], {"expel_vampires": True})
        return [p.action["type"] for p in out if p.rule == "cursed"], R.ask([row], cfg=cfg)[0]
    assert asked(R.vamp(seen_ticks=0)) == (["expel_dwarf"], [])
    for more in ({"office": True}, {"kept": True}, {"citizen": None, "resident": True}):
        assert asked(R.vamp(seen_ticks=0, **more)) == ([], [CELL]), more
    old = asked(R.vamp(citizen=None, resident=True), OFF)
    assert old[1][0]["type"] == "squad_orders", "the switch off: the squad, as before"


@test("the effects count him while he is here, whatever DF calls him")
def _():
    from effects import beasts_rare_dangers as E
    assert E.vampires_loose({"killers": {"list": [], "cells": [], "leaving": [INOD]}}) == 1
    assert E.vampires_loose({"killers": {"list": [], "cells": []}}) == 0


WORLD = r"""
local src = ...
local W = {site = {}, off = {}, squad_left = 0}
local env = setmetatable({}, {__index = _G})
local function vec(l) l.n = #l
  return setmetatable({}, {__len = function() return l.n end, __index = function(_, k)
    if k == 'erase' then return function(_, i) table.remove(l, i + 1) l.n = l.n - 1 end end
    return l[k + 1] end})
end
W.post = {id = 4, histfig_id = 70, unit_id = 9}
W.u = {id = 9, citizen = true, vamp = true, pos = {x = 50, y = 50, z = 10}, flags1 = {}, flags2 = {}, animal = {leave_countdown = 0},
       occupations = vec{W.post}, military = {squad_id = 3}}
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {global = {world = {map = {x_count = 100, y_count = 100, z_count = 20}}}, unit = {find = function(id) return id == 9 and not W.gone and W.u or nil end}}
env.dfhack = {
  units = {isCitizen = function(u) return u.citizen end, isBloodsucker = function(u) return u.vamp end, isDead = function(u) return u.dead == true end,
    isActive = function(u) return not u.left end, getNoblePositions = function(u) return u.noble and {{}} or nil end,
    teleport = function(u, p) if W.stuck then return false end u.pos = p return true end},
  military = {removeFromSquad = function() W.u.military.squad_id = -1 W.squad_left = W.squad_left + 1 return true end}}
local mods = {
  ['ai-util'] = {now_tick = function() return W.tick end, site_get = function(k, d) return W.site[k] or d end, site_put = function(k, v) W.site[k] = v end,
                 drop_job = function() W.dropped = true end},
  ['ai-recovery'] = {edge_group_at = function() return 1 end, edge_tile_near = function(w, h, lo, hi, at, p, g) return not W.no_edge and {x = 0, y = p.y, z = p.z} or nil end},
  makeown = {make_own = function(u) u.citizen, u.flags1.forest, u.flags2.visitor = true, false, false end}}
env.reqscript = function(n) return mods[n] end
W.tick = 1000
assert(load(src, 'ai-lurkers', 't', env))()
W.L = env
return W
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    W = lua.execute(WORLD, (ROOT / "lua" / "ai-lurkers.lua").read_text(encoding="utf-8"))
    return lua, W, lambda **a: dict(W.L.step(lua.table_from(dict(a, unit_id=9)), False).items())


@test("lua: before he goes he leaves the tavern's post and his squad; an office holder is refused; then he is followed until gone")
def _():
    lua, W, step = world()
    W.u.noble = True
    assert "office" in W.L.ready(W.u) and W.post.unit_id == 9
    W.u.noble = False
    assert W.L.ready(W.u) is None and W.post.unit_id == -1 and W.post.histfig_id == -1 and W.squad_left == 1
    assert len(W.L.leaving(lambda u: "Inod")) == 0
    assert "nobody" in step(step="walk")["error"], "only one this file sent"
    W.L.sent(W.u)
    W.u.citizen = False
    W.tick = 3400
    row = dict(W.L.leaving(lambda u: "Inod")[1].items())
    assert row["id"] == 9 and row["ticks"] == 2400 and "step" not in row, row
    W.u.left = True
    assert len(W.L.leaving(lambda u: "Inod")) == 0 and step(step="walk")["gone"] is True


@test("lua: walk, edge, take_back: each read back; a citizen or no vampire is never touched; taken back he is for a cell, not sent again")
def _():
    lua, W, step = world()
    W.L.sent(W.u)
    assert step(step="walk")["rejected"] is True, "a citizen still"
    W.u.citizen = False
    assert step(step="kill")["rejected"] is True and dict(W.L.step(lua.table_from({"unit_id": 9, "step": "edge"}), True).items())["dry_run"] is True
    assert W.u.pos.x == 50
    r = step(step="walk")
    assert r["ok"] and r["posts"] == 1 and W.u.flags1.forest is True and W.u.animal.leave_countdown == 2, r
    W.stuck = True
    assert step(step="edge")["ok"] is False and W.L.leaving(lambda u: "x")[1].step == "edge", "(0.113) tried"
    W.stuck = False
    r = step(step="edge")
    assert r["ok"] and W.u.pos.x == 0 and r["spot"].x == 0
    assert W.L.kept(9) is False
    r = step(step="take_back")
    assert r["ok"] and W.u.citizen is True and W.L.kept(9) is True and len(W.L.leaving(lambda u: "x")) == 0
    assert "did not go" in W.L.ready(W.u)
    W.u.citizen, W.u.vamp = False, False
    assert step(step="walk")["rejected"] is True


@test("lua: a vampire's cell has a door; a day after he was given it he is set down in it, then locked in; the switch off: he is waited for")
def _():
    need_lua()

    def go(on, doorless=False):
        lua, env, w = K.world()
        u = w.unit(K.T(lua, {"id": 3, "name": "Vamp", "citizen": True, "vamp": True, "pos": {"x": 10, "y": 10, "z": 100}, "flags1": {}}))
        w.bedrooms[1] = K.T(lua, {"id": 500, "x1": 20, "y1": 20, "x2": 22, "y2": 22, "z": 100, "assigned_unit_id": -1})
        d = w.door(K.T(lua, {"id": 600, "x": 90 if doorless else 23, "y": 21, "z": 100}))
        env.reqscript = lua.eval("""function(env) local old = env.reqscript
            env.dfhack.units.teleport = function(u, p) u.pos = p return true end
            return function(n)
              if n == 'ai-threats' then return {load_state = function() return {cells = {}} end, cell_spot = function() return {x = 21, y = 21, z = 100} end, drop_path = function() end} end
              if n == 'ai-lurkers' then return {office = function() return false end, kept = function() return true end, leaving = function() return {{id = 9}} end} end
              return old(n) end end""")(env)
        o = {"units": [3], "lurkers": on}
        first = K.py(env.cell(K.T(lua, o), False))
        K.advance(env, K.DAY + 10)
        env.cell(K.T(lua, o), False)
        env.cell(K.T(lua, o), False)
        return first, u.pos.x, d.door_flags.forbidden, K.py(env.report())
    _f, x, locked, rep = go(True)
    assert (x, locked) == (21, True) and rep["leaving"] == [{"id": 9}] and rep["list"][0]["kept"] is True, (x, locked, rep)
    assert go(False)[1:3] == (10, False)
    assert "with a door" in go(True, doorless=True)[0]["error"]


@test("a vampire raises no alarm as one of the walking dead (seven days of it, twice) and is not told as one; a corpse that walks does")
def _():
    from planner_threats import threat_alert, _undead
    him = {"id": 16788, "name": INOD["name"], "distance": 1, "can_reach_dwarves": True, "vampire": True}
    corpse = {"id": 2, "name": "a corpse", "distance": 1, "can_reach_dwarves": True}

    def go(rows, cfg=None):
        t, notes = {"undead": {"undead": len(rows), "list": rows}}, []
        c = dict(PLANNER_CONFIG, **(cfg or {}))
        _undead({"threats": t}, c, t, [], notes)
        return threat_alert({"threats": t}, c), notes
    assert go([him]) == ("", [])
    why, notes = go([him, corpse])
    assert "a corpse" in why and notes == ["1 of the walking dead on the map"]
    assert "Inod" in go([him], OFF)[0] and "walking dead" in go([dict(him, invader=True)])[0]
    w = (ROOT / "lua" / "ai-threats.lua").read_text(encoding="utf-8")
    assert "vampire = is(dfhack.units.isBloodsucker, u) or nil" in w[w.index("local function undead_report("):]


@test("the hooks: expel_dwarf asks this file first and tells it after; a step goes to it past the week's gap")
def _():
    n = (ROOT / "lua" / "ai-society-needs.lua").read_text(encoding="utf-8")
    fn = n[n.index("function expel_one("):n.index("IC_KEY =")]
    assert 0 < fn.index("ai-lurkers').ready(best)") < fn.index("pcall(em.desert") < fn.index("ai-lurkers').sent(best")
    a = (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    fn = a[a.index("function act_expel_dwarf("):]
    assert fn.index("if a.step ~= nil") < fn.index("EXPEL_GAP_TICKS")


if __name__ == "__main__":
    finish()
