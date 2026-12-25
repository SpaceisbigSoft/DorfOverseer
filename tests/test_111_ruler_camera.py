"""(0.111, 4.7) Whole stories, and the ruler's works on camera (lua/ai-camera-taste.lua, brain/ruler_honest.camera).

    python tests/test_111_ruler_camera.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import RESULTS, finish, need_lua, test  # noqa: E402
need_lua()
import test_110_story_camera as story  # noqa: E402
base = story.base
RESULTS.clear()


def ev(lua, env, **kw):
    env.add_event(lua.table_from({"x": 5, "y": 5, "z": 5, "kind": "event", **kw}))


def go(env, W, secs):
    W.T += secs
    r = env.step()
    assert not env.CAM.error
    return r, env.status().showing


def shots(env):
    return [(h.what, h.secs, h.ended) for h in env.CAM.log.values()]


def goblin(lua, env, W, near):
    W.units[900] = W.unit(900, 12 if near else 200, 10, 5, lua.table_from({"danger": True, "name": "Goblin"}))
    W.set_units()


@test("the first game of 0.110: the invaders stay on screen 12 seconds before the fight takes over (5 before), at once when blood flows")
def _():
    for taste, blood, want in ((True, False, 12), (True, True, 5), (False, False, 5)):
        lua, env, W, T = story.fresh(taste)
        story.people(lua, W, 3)
        env.ensure()
        ev(lua, env, prio=90, key="invaders", unit=900, label="Invaders arrive")
        goblin(lua, env, W, False)
        assert go(env, W, 1)[1] == "Invaders arrive"
        goblin(lua, env, W, True)
        n = 0
        while env.status().showing == "Invaders arrive" and n < 40:
            n += 1
            W.T += 1
            if blood:
                env.CAM.blood_at = W.T
            env.step()
        assert n == want, (taste, blood, n)


@test("invaders fought already are not announced after the fight; its end is not told as a cut")
def _():
    for taste in (True, False):
        lua, env, W, T = story.fresh(taste)
        story.people(lua, W, 3)
        env.ensure()
        goblin(lua, env, W, True)
        ev(lua, env, prio=90, key="invaders", unit=900, label="Invaders arrive")
        assert go(env, W, 1)[0] == "fight"
        goblin(lua, env, W, False)
        seen = {go(env, W, 5)[1] for _ in range(12)}
        assert ("Invaders arrive" in seen) is not taste, seen
    lua, env, W, T = story.fresh()
    story.people(lua, W, 3)
    env.ensure()
    goblin(lua, env, W, True)
    go(env, W, 1)
    goblin(lua, env, W, False)
    ev(lua, env, prio=75, key="art1", cat="artifact", label="An artifact is made")
    for _ in range(6):
        go(env, W, 5)
    assert shots(env)[0][2] == "the fight was over", shots(env)


@test("a mood is not announced after its work was shown, or after its end; a goblin's death is no news three minutes on, a titan's is")
def _():
    lua, env, W, T = story.fresh()
    story.people(lua, W, 3)
    env.ensure()
    ev(lua, env, prio=65, key="mood101", cat="mood", unit=101, label="Urist1 is in a strange mood")      # (his mood is over)
    ev(lua, env, prio=70, key="death1", cat="slain", label="Slain: Goblin")
    ev(lua, env, prio=70, key="death2", cat="slain", great=True, label="Slain: a titan")
    W.T += 100
    seen = {go(env, W, 5)[1] for _ in range(30)}
    assert "Slain: a titan" in seen and not seen & {"Slain: Goblin", "Urist1 is in a strange mood"}, seen
    lua, env, W, T = story.fresh()
    story.people(lua, W, 3)
    W.units[101].mood = 1
    env.ensure()
    T.shown(env.CAM, lua.table_from({"kind": "event", "cat": "mood_work", "unit": 101, "label": "begins"}))
    ev(lua, env, prio=65, key="mood101", cat="mood", unit=101, label="in a strange mood")
    env.CAM.seen_mood[101] = True
    assert "in a strange mood" not in {go(env, W, 5)[1] for _ in range(10)}


@test("news cut in its first seconds, by a fight or the AI's own menu, is shown once more, and not a third time")
def _():
    for how in ("fight", "menu"):
        lua, env, W, T = story.fresh()
        story.people(lua, W, 3)
        env.ensure()
        ev(lua, env, prio=75, key="art1", cat="artifact", label="An artifact is made: Realmslance")

        def stop(on):
            if how == "fight":
                goblin(lua, env, W, on)
            else:
                W.focus_default = not on
        times = 0
        for _ in range(3):
            for _ in range(60):
                go(env, W, 5)
                if "Realmslance" in str(env.CAM.shot and env.CAM.shot.what):
                    times += 1
                    break
            stop(True)
            go(env, W, 6)
            stop(False)
        assert times == 2, (how, times, shots(env))


@test("the ruler's work: begun by its name though the name came late, dug out, and its end as the brain tells it, once")
def _():
    lua, env, W, T = story.fresh()
    story.people(lua, W, 1)
    env.ensure()
    env.step()
    area = lua.table_from({"x1": 1, "x2": 9, "y1": 1, "y2": 9, "z": 4})
    p = lua.table_from({"id": 12, "kind": "library", "phase": "dig", "area": area})
    W.projects = lua.table_from([p])
    env.CAM.pinned = True
    env.find_levels()
    env.CAM.pinned = False

    def brain(**kw):
        env.set_brain(lua.table_from({"taste": True, "director": True, "his": lua.table_from({"12": "House of Ink"}),
                                      **{k: lua.table_from([lua.table_from(x) for x in v]) for k, v in kw.items()}}))
    brain()
    assert base.run_until(env, W, lambda: env.status().showing == "The work on House of Ink begins"), env.status().showing
    p.phase = "furnish"
    assert base.run_until(env, W, lambda: env.status().showing == "House of Ink is dug out")
    p.phase = "done"
    tale = {"key": "3", "x": 4, "y": 4, "z": 4, "label": "House of Ink stands, 11 of 13 pieces in place", "sub": "the ruler's work: a library hall"}
    seen = []
    for _ in range(60):
        brain(tales=[tale])
        seen.append(go(env, W, 10)[1])
    assert tale["label"] in seen and "House of Ink is finished" not in seen, set(seen)
    assert sum("House of Ink" in h[0] and "stands" in h[0] for h in shots(env)) <= 1


@test("a squad the game gave no name goes by its captain's")
def _():
    lua, env, W, T = story.fresh()
    story.people(lua, W, 2)
    W.figs[0] = lua.table_from({"unit_id": 100, "died_year": -1})
    W.squads[9] = lua.table_from({"assigned_army_controller_id": -1, "positions": W.vecof(lua.table_from([lua.table_from({"occupant": 0})])),
                                  "alias": "", "name": lua.table_from({"text": ""})})
    W.entity = lua.table_from({"squads": W.vecof(lua.table_from([9]))})
    H = lua.table_from({"add_event": env.add_event, "pos_of": lua.eval("function(u) return u.pos end"), "short_name": lua.eval("function(u) return u.name end")})
    env.ensure()
    T.stories(env.CAM, H)
    W.squads[9].assigned_army_controller_id = 4
    W.T += 61
    T.stories(env.CAM, H)
    assert [e.label for e in env.CAM.queue.values()] == ["Urist0 Ab's squad marches out"], [e.label for e in env.CAM.queue.values()]


@test("the brain: his open works by level, what the ended ones came to, nothing with the ruler or the switch off")
def _():
    import planner  # noqa: F401
    import planner_core
    from unittest.mock import patch
    from features import f_saga
    from ruler_honest import camera
    now = 257 * 403200
    told = [{"id": 1, "name": "House of Ink", "kind": "library", "stage": "finished", "at": now - 1200, "project": 40, "x": 5, "y": 6, "z": 7,
             "result": "part", "done": 11, "want": 13},
            {"id": 2, "name": "Bent Tankard", "kind": "tavern", "stage": "named", "at": now, "project": 41, "x": 5, "y": 6, "z": 8, "result": "met",
             "done": 9, "want": 9, "title": "A new tavern"},
            {"id": 3, "name": "Given Up", "stage": "begun", "at": now, "project": 42, "z": 8},
            {"id": 0, "name": "Old", "stage": "finished", "at": now - 90 * 1200, "project": 30, "x": 1, "y": 1, "z": 1, "result": "met"}]
    mem = SimpleNamespace(ext={"ruler": {"_tick": now, "leases": [{"id": 4, "name": "Cold Door"}, {"id": 5, "name": "The Drawn Hall"}]},
                               "ruler_slot": {"told": told, "starts": {"4": {"project": 43}}, "works": {"landmark": {"id": 5, "project": 44}}}})
    got = camera(mem, {"ruler_mode": "scripted"}, now)
    assert got["his"] == {"40": "House of Ink", "41": "Bent Tankard", "43": "Cold Door", "44": "The Drawn Hall", "30": "Old"}, got
    assert [t["label"] for t in got["tales"]] == ["House of Ink stands, 11 of 13 pieces in place", "Bent Tankard is finished"], got
    assert got["tales"][1]["sub"] == "the ruler's work: a new tavern"
    assert camera(mem, {"ruler_mode": "off"}, now) == {} == camera(mem, {"ruler_mode": "live", "ruler_camera_on": False}, now)
    with patch.dict(planner_core.PLANNER_CONFIG, {"ruler_mode": "scripted"}):
        assert f_saga.camera_extra(mem)["his"]["43"] == "Cold Door"
    assert "his" not in f_saga.camera_extra(mem)


if __name__ == "__main__":
    finish()
