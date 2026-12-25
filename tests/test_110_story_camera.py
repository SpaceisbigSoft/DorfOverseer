"""(0.110, 4.7) A camera with taste (lua/ai-camera-taste.lua), in a real Lua engine.

    python tests/test_110_story_camera.py
"""

from __future__ import annotations

import collections
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
need_lua()
import test_camera as base  # noqa: E402  (its fake game; its own tests run too)
from harness import RESULTS  # noqa: E402
RESULTS.clear()
from lua_modules_util import module_src  # noqa: E402

LOAD = r"""
local env, W, src = ...
local old = env.reqscript
env.job = {}
env.df.job_type = {[1] = 'DetailWall', [2] = 'CutGems', [3] = 'StoreItemInStockpile', [4] = 'StrangeMoodCrafter', [5] = 'FellTree',
                   [6] = 'Surgery', [7] = 'MakeWeapon', [8] = 'SmeltOre'}
env.df.announcement_type = {[1] = 'AMBUSH_THIEF', [2] = 'CANCEL_JOB'}
env.df.squad = {find = function(id) return W.squads[id] end}
W.squads = {}
W.G.world.status = {reports = W.vecof({})}
W.set_reports = function(l) W.G.world.status.reports = W.vecof(l) end
local T = setmetatable({}, {__index = env})
assert(load(src, 'ai-camera-taste', 't', T))()
env.reqscript = function(n) if n == 'ai-camera-taste' then if W.no_taste then error('gone') end return T end return old(n) end
env.dfhack.units.getProfessionName = function() return '' end
return T
"""


def fresh(taste=True, **brain):
    lua, env, W = base.fresh()
    T = lua.execute(LOAD, env, W, module_src("ai-camera-taste.lua"))
    b = {"taste": taste, "director": True, "districts": lua.table_from([]), "news": lua.table_from([])}
    b.update({k: lua.table_from(v) if isinstance(v, dict) else v for k, v in brain.items()})
    env.set_brain(lua.table_from(b))
    return lua, env, W, T


def people(lua, W, n):
    base.citizens(lua, W, [(10 + i % 60, 10 + i // 60 * 5, 5) for i in range(n)])
    for i in range(n):
        W.units[100 + i].name = f"Urist{i} Ab"


def job(lua, W, uid, kind, working=True):
    W.units[uid].job = lua.table_from({"current_job": lua.table_from({
        "job_type": kind, "flags": lua.table_from({"working": working})}) if kind else None})


def night(taste, hours=6):
    """A night's pace: 100 dwarves, 25 places, scenes always at hand, news every ten minutes."""
    rnd = random.Random(7)
    lua, env, W, T = fresh(taste)
    people(lua, W, 100)

    def b(i, bt, x, y, z, **kw):
        return lua.table_from({"id": i, "bt": bt, "x1": x, "x2": x + 4, "y1": y, "y2": y + 4, "z": z, **kw})
    W.set_buildings(lua.table_from([b(i, 1, 5 + i * 3, 10, i, type=5, name=f"Hall {i}") for i in range(1, 25)]))
    env.ensure()
    kinds = {1: "Performance", 2: "Worship"}
    env.df.activity_event_type[2] = "Worship"
    aid, spent, titles, last = 0, collections.Counter(), collections.Counter(), None
    for step in range(hours * 3600 // 5):
        W.T += 5
        if step % 12 == 0:
            for i in range(100):
                job(lua, W, 100 + i, rnd.choice([None, 3, 3, 1, 2, 5, 6, 7, 8]))
            aid += 1
            t = rnd.choice(list(kinds))
            W.set_activities(lua.table_from([lua.table_from({"id": aid, "evlist": lua.table_from([
                lua.table_from({"t": t, "unit_id": 100 + rnd.randrange(100)})])})]))
        if step % 120 == 0:
            env.add_event(lua.table_from({"x": 1, "y": 1, "z": 1, "prio": 55, "kind": "event", "key": f"n{step}", "cat": f"c{step % 5}",
                                          "label": f"news {step}"}))
        env.step()
        assert not env.CAM.error, env.CAM.error
        c = env.CAM.cur
        if c:
            spent[c.kind] += 5
            if env.CAM.seq != last:
                last = env.CAM.seq
                titles[c.label] += 1
    return spent, titles


@test("six hours at a night's pace: the tour under 30% of the time, no title over 3% of the shots (before: neither)")
def _():
    spent, titles = night(True)
    n, total = sum(titles.values()), sum(spent.values())
    assert spent["tour"] / total < 0.30, spent
    assert max(titles.values()) / n <= 0.03, (titles.most_common(3), n)
    assert spent["life"] > 0 and spent["scene"] > 0 and spent["event"] > 0, spent
    old, was = night(False)
    assert old["tour"] / sum(old.values()) > 0.45 and max(was.values()) / sum(was.values()) > 0.05, (old, was.most_common(2))


@test("a mood is followed to its end: the work begun, stayed with while it lasts, then the thing made")
def _():
    lua, env, W, T = fresh()
    people(lua, W, 3)
    W.units[101].mood = 1
    env.ensure()
    assert env.step() == "moved" and "strange mood" in env.status().showing
    job(lua, W, 101, 4, working=False)
    for _ in range(20):
        W.T += 5
        env.step()
    assert "begins the work" not in str(env.status().showing)
    job(lua, W, 101, 4)
    assert base.run_until(env, W, lambda: "begins the work" in str(env.status().showing))
    for _ in range(12):
        W.T += 5
        env.step()
        assert "begins the work" in env.status().showing                    # a minute on, still with him
    it = lua.table_from({"x": 7, "y": 7, "z": 5, "desc": "a mug", "maker": -1})
    env.CAM.art_n = 0
    W.set_artifacts(lua.table_from([lua.table_from({"id": 1, "item": it, "name": lua.table_from({"text": "The Mug of Mugs"})})]))
    W.units[101].mood = -1
    job(lua, W, 101, None)
    assert base.run_until(env, W, lambda: "The Mug of Mugs" in str(env.status().showing), steps=4)


@test("a squad marching out and coming home are news; one already out when the camera starts is not")
def _():
    lua, env, W, T = fresh()
    people(lua, W, 4)
    for i in range(4):
        W.figs[i] = lua.table_from({"unit_id": 100 + i, "died_year": -1})
    pos = W.vecof(lua.table_from([lua.table_from({"occupant": i}) for i in range(4)]))
    W.squads[9] = lua.table_from({"assigned_army_controller_id": -1, "positions": pos, "alias": "The Axes of Dawn"})
    W.entity = lua.table_from({"squads": W.vecof(lua.table_from([9]))})
    env.ensure()
    env.step()

    def look():
        W.T += 61
        T.stories(env.CAM, lua.table_from({"add_event": env.add_event, "pos_of": lua.eval(
            "function(u) return u.pos end"), "short_name": lua.eval("function(u) return u.name end")}))
        assert not list(dict(env.CAM.taste.errors).items()), dict(env.CAM.taste.errors)
        return [e.label for e in env.CAM.queue.values() if e.cat == "squad"]
    look()
    assert not look()
    W.squads[9].assigned_army_controller_id = 4
    assert look() == ["The Axes of Dawn marches out"]
    lua.execute("local W, env = ...; env.CAM.queue = {}; env.dfhack.units.isActive = function(u) return not u.gone end", W, env)
    for i in range(4):
        W.units[100 + i].gone = True
    assert not look()
    for i in range(4):
        W.units[100 + i].gone = False
    assert look() == ["The Axes of Dawn comes home"]
    W.squads[9].assigned_army_controller_id = -1
    lua.execute("local env = ...; env.CAM.queue = {}", env)
    assert not look()


@test("a thief the fort has seen is shown where he was seen; a cancelled job is not; old reports are not")
def _():
    lua, env, W, T = fresh()
    people(lua, W, 2)

    def rep(i, typ, text, x):
        return lua.table_from({"id": i, "type": typ, "text": text, "flags": lua.table_from({"continuation": False}),
                               "pos": lua.table_from({"x": x, "y": 3, "z": 5})})
    old = rep(1, 1, "A kobold thief was spotted sneaking around!", 4)
    W.set_reports(lua.table_from([old]))
    env.ensure()
    env.step()
    assert "kobold" not in str(env.status().showing)
    W.set_reports(lua.table_from([old, rep(2, 2, "Urist cancels Dig", 5), rep(3, 1, "a goblin snatcher was spotted sneaking around!", 6)]))
    assert base.run_until(env, W, lambda: "A goblin snatcher" in str(env.status().showing)), env.status().showing
    assert env.CAM.cur.x == 6


@test("the fort's works by name: the work begins, is finished; a scene is named for its dwarf")
def _():
    lua, env, W, T = fresh(works={"12": "The Shield Hall"})
    people(lua, W, 1)
    env.ensure()
    env.step()
    area = lua.table_from({"x1": 1, "x2": 9, "y1": 1, "y2": 9, "z": 4})
    p = lua.table_from({"id": 12, "kind": "tavern", "phase": "dig", "area": area})
    W.projects = lua.table_from([p])
    assert base.run_until(env, W, lambda: env.status().showing == "The work on The Shield Hall begins")
    p.phase = "done"
    assert base.run_until(env, W, lambda: env.status().showing == "The Shield Hall is finished")
    H = lua.table_from({"short_name": lua.eval("function(u) return u.name end")})
    assert T.scene_title(H, "Worship", W.units[100], "Dwarves at worship") == "Urist0 Ab at worship"
    assert T.scene_title(H, "Unheard", W.units[100], "word") == "word"


@test("switched off, or the helper gone: the director as before")
def _():
    for off in (True, False):
        lua, env, W, T = fresh(taste=not off)
        W.no_taste = not off
        people(lua, W, 3)
        job(lua, W, 100, 1)
        base.buildings(lua, W)
        kinds = set()
        for _ in range(30):
            W.T += 21
            env.step()
            kinds.add(env.status().kind)
        assert kinds == {"tour"} and not env.CAM.error, (off, kinds, env.CAM.error)


@test("the brain sends the switch, the living cast and the works' names; off, only the switch")
def _():
    from types import SimpleNamespace
    from features import f_saga
    import planner_core
    import planner  # noqa: F401
    mem = SimpleNamespace(ext={})
    rows = [{"id": "slaying:1", "t": 10, "y": 1, "season": "spring", "kind": "slaying", "score": 78, "thread": "beast:1", "what": "x",
             "people": [{"part": "killer", "unit": 5, "call": "Inod", "name": "Inod", "side": "ours", "role": "captain"},
                        {"part": "dead", "unit": 6, "call": "the titan", "name": "T", "side": "enemy", "role": "titan"}], "came": []}]
    f_saga.for_camera(mem, {"landmarks": {"list": [{"name": "The Shield Hall", "project_ids": [30]}]}}, rows)
    assert mem.ext["saga"]["cast"]["5"].startswith("killed the titan"), mem.ext
    assert f_saga.camera_extra(mem) == {"taste": True, "works": {"30": "The Shield Hall"}}
    from unittest.mock import patch
    with patch.dict(planner_core.PLANNER_CONFIG, {"saga_camera_taste_on": False}):
        assert f_saga.camera_extra(mem) == {"taste": False}


if __name__ == "__main__":
    finish()
