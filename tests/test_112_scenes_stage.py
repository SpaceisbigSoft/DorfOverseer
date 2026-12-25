"""(0.112) The two stagings that gave no verdict in the third bench game (25 Dec 2026): `breach` (the fort beat the goblins
outside with its gates open: no hole was ever made) and `thief_night` (never a tenth of a fort asleep).

    python tests/test_112_scenes_stage.py
"""
from __future__ import annotations

import ast
import sys

from harness import ROOT, finish, test

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
import scenario_defs as SD  # noqa: E402
import scenario_scenes as SC  # noqa: E402


def borrow(name: str) -> dict:
    f = ROOT / f"tests/{name}.py"
    tree = ast.parse(f.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "_")]
    space = {"__name__": name, "__file__": str(f)}
    exec(compile(tree, str(f), "exec"), space)  # noqa: S102
    return space


B = borrow("test_111_bench_scenes")

WALL = r"""local W, X = ...
  local env = W.env
  X.wall = {[49] = true}
  env.df.tiletype_shape = {[1] = 'FLOOR', [2] = 'WALL'}
  env.df.tiletype_material = {[1] = 'STONE', [2] = 'SOIL'}
  env.df.tiletype = {attrs = {[7] = {shape = 2, material = 1}, [8] = {shape = 1, material = 1}}, StoneFloor1 = 8, SoilFloor1 = 8}
  env.dfhack.maps.getTileType = function(x) return X.wall[x] and 7 or 8 end
  env.dfhack.maps.enableBlockUpdates = function() end
  env.dfhack.maps.getTileBlock = function(x)
    local col = setmetatable({}, {__newindex = function(_, _, v) assert(v == 8) X.wall[49] = nil end})
    return {tiletype = {[x % 16] = col}, designation = {[x % 16] = {[5] = {hidden = true}}}}
  end
  for x = 47, 48 do W.gt.GATES.inside[x] = true end
  for _, e in ipairs(W.gt.GATES.entrances) do e.x = 20 end
  X.pulls = 0
  W.gt.set_entrance = function(e, close)
    assert(close == true and W.gt.GATES.pull_now == true)
    X.pulls = X.pulls + 1
    for _, r in ipairs(W.rows) do if r.id == e.id and not X.jammed then r.shut = true end end
  end
  -- the fort's own watch: the danger known to it from X.siege on
  local real = env.reqscript
  env.reqscript = function(n)
    if n == 'ai-defence-breach' then
      return {report = function() return X.breach or {} end, GAME = {load = function() return {siege = X.siege} end}}
    end
    if n == 'ai-last-seen' then return {follow = function(l) X.followed = #l end} end
    return real(n)
  end"""


def scene():
    s = B["Scene"]()
    s.g.lua.execute(WALL, s.W, s.X)
    return s


def tick(s):
    return s.W.g.cur_year * 403200 + s.W.tick


@test("breach: the fort leaves its gates open: once its watch has the goblins the scene shuts them and makes the hole; found, it lets them go")
def _():
    s = scene()
    r = s.ask("breach", count=5)
    assert r["ok"], r
    s.W.run(300)
    assert s.X.pulls == 0 and s.X.wall[49], "the fort's watch has not looked yet"
    s.X.siege = tick(s)
    s.W.run(200)
    t = s.told()["scene"]
    assert t.get("opened_at") and not s.X.wall[49] and s.X.pulls == 2 and t["x"] == 49 and not s.told().get("error"), s.told()
    for x in (1, 2):                                 # (the fort opens them for its squads: shut again until the hole is found)
        s.W.rows[x].shut = False
    s.W.run(200)
    assert s.W.rows[1].shut and s.told()["scene"]["pulls"] == 2
    s.X.breach = s.g.to({"open": {"x": 50, "y": 5, "z": 10}})
    s.W.run(50)
    for x in (1, 2):
        s.W.rows[x].shut = False
    s.W.run(600)
    assert s.told()["scene"]["found_at"] and s.W.rows[1].shut is False and s.told()["scene"]["pulls"] == 2


@test("breach: the first goblins dead before the hole: another band, then the hole; three bands gone: over, and the rule says so")
def _():
    s = scene()
    first = s.ask("breach", count=5)["units"]
    s.W.run(100)
    for i in first:
        s.W.dead[i] = True
    s.W.run(50)
    t = s.told()["scene"]
    assert t["bands"] == 2 and t["foes"] in (0, 5) and "over_at" not in t and s.X.followed == 5, t
    s.X.siege = tick(s)
    s.W.run(200)
    assert s.told()["scene"].get("opened_at"), s.told()
    s = scene()
    s.ask("breach", count=5)
    for _ in range(12):
        for i in range(900, 960):
            s.W.dead[i] = True
        s.W.run(200)
    t = s.told()["scene"]
    assert t["bands"] == 3 and t["over_at"] and "opened_at" not in t, t
    tr = type("T", (), {"now": t["over_at"], "day": lambda self, v=None: 1.0})()
    assert SC._hole(tr, SC.SCENARIOS["breach"]["rule"], False, t)[0] == "void"


@test("breach: gates that will not shut, and a way in without one: no hole, and the reason is told")
def _():
    s = scene()
    s.X.jammed = True
    s.ask("breach", count=5)
    s.X.siege = tick(s)
    s.W.run(6 * SD.DAY)
    t = s.told()["scene"]
    assert "opened_at" not in t and t["pulls"] == 20 and s.X.wall[49], t
    s = scene()
    s.W.rows[2] = None
    assert "can not be shut" in s.ask("breach", count=5)["error"]


@test("breach: the hole has to lead to the goblins' own ground")
def _():
    s = scene()
    s.g.lua.execute("local W = ... W.T.group = function(p) return p.x >= 70 and 3 or p.x >= 50 and 2 or 1 end", s.W)
    s.ask("breach", count=5)
    s.X.siege = tick(s)
    s.W.run(600)
    t = s.told()["scene"]
    assert "opened_at" not in t and "nowhere" in t["why"], t


def fort(n=21):
    g = borrow("test_110_gauntlet_lua")["Game"](folk=n)
    for u in g.men:
        u.counters2.sleepiness_timer = 100
    g.lua.execute("""local W = ... W.env.df.job_type = {[1] = 'Sleep'}
      W.sleep = function(u) u.job = {current_job = {job_type = 1}} end
      W.T.near_spot = W.T.edge_place""", g.W)
    for u in g.men:
        u.job = g.lua.eval("{}")
    return g


@test("thief_night: more than half made drowsy once, the thief comes when DF has put enough of them to bed")
def _():
    g = fort()
    args = SC.SCENARIOS["thief_night"]["stage"][1]
    assert g.ask("thief", dry=True, **args)["ok"] and all(u.counters2.sleepiness_timer == 100 for u in g.men)
    r = g.ask("thief", **args)
    drowsy = [u for u in g.men if u.counters2.sleepiness_timer == 60000]
    assert r["rejected"] and "made drowsy" in r["error"] and 11 <= len(drowsy) <= 13, (r, len(drowsy))
    drowsy[0].counters2.sleepiness_timer = 7                     # (slept: not made drowsy again)
    g.W.run(600)
    assert g.ask("thief", **args)["rejected"] and drowsy[0].counters2.sleepiness_timer == 7
    for u in drowsy[:4]:
        g.W.sleep(u)
    r = g.ask("thief", **args)
    assert r["ok"] and round(r["asleep"], 2) == 0.19 and r["night"] == len(drowsy), r


@test("thief_night: a thin night (a tenth of them) is taken when it is two days old, less than that never; `asleep` alone is as it was")
def _():
    g = fort()
    args = SC.SCENARIOS["thief_night"]["stage"][1]
    g.ask("thief", **args)
    g.W.sleep(g.men[3])
    g.W.run(2500)
    assert g.ask("thief", **args)["rejected"]
    for i in (4, 5):
        g.W.sleep(g.men[i])
    assert g.ask("thief", **args)["ok"]
    g = fort()
    r = g.ask("thief", kind="snatcher", near="gate", asleep=0.1)
    assert "too few asleep" in r["error"] and all(u.counters2.sleepiness_timer == 100 for u in g.men)
    assert "part of the fort" in g.ask("thief", night=3)["error"]
    assert SC.SCENARIOS["thief_night"]["tries_days"] >= 4


if __name__ == "__main__":
    finish()
