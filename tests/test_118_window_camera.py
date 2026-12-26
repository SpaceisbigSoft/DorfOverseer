"""(0.118, 4.7, 7.5) What the captions say, read off the seventh game's shots (War-hold, 0.115), and the Culture tab's words.

    python tests/test_118_window_camera.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
need_lua()
import test_110_story_camera as S  # noqa: E402  (its fake game; its own tests run too)
from harness import RESULTS  # noqa: E402
RESULTS.clear()


@test("the messenger home again is no migrant; a newcomer is; a squad's homecoming is its own story")
def _():
    lua, env, W, T = S.fresh()
    S.people(lua, W, 3)
    env.ensure()
    env.CAM.mode = "on"
    env.CAM.folk = lua.table_from({100: True, 102: True})
    W.units[102].military = lua.table_from({"squad_id": 4})
    W.units[103] = W.unit(103, 9, 9, 5)
    W.units[103].citizen = True
    env.dfhack.units.isBaby = lua.eval("function() return false end")
    for uid in (100, 102, 103):
        env.require("plugins.eventful").onUnitNewActive[env.KEY](uid)
    got = [env.CAM.queue[i].label for i in range(1, len(env.CAM.queue) + 1)]
    assert sorted(got) == ["Migrants arrive", "Urist0 Ab comes home"], got
    env.CAM.queue = lua.table_from([])
    env.CAM.folk = lua.table_from([])                     # loaded while he was away: his office tells
    env.dfhack.units.getNoblePositions = lua.eval("function(u) return u.id == 100 and {{}} or nil end")
    env.require("plugins.eventful").onUnitNewActive[env.KEY](100)
    assert env.CAM.queue[1].label == "Urist0 Ab comes home"


@test("each level ends with its own reason, in plain words, and a place is named once")
def _():
    lua, env, W, T = S.fresh()
    S.people(lua, W, 1)

    def levels(*rows):
        W.projects = lua.table_from([lua.table_from({"id": i, "kind": k, "phase": p, "area": lua.table_from({"x1": 40, "x2": 50, "y1": 40, "y2": 50, "z": 3})})
                                     for i, k, p in rows])

    def queue():
        q = {env.CAM.queue[i].label: env.CAM.queue[i].sub for i in range(1, len(env.CAM.queue) + 1)}
        env.CAM.queue = lua.table_from([])
        return q
    levels()
    env.find_levels()
    env.CAM.brain.news = lua.table_from(["dig a new workshops level: no Still"])
    levels((1, "workshops", "dig"))
    env.find_levels()
    assert queue() == {"The AI starts a level of workshops": "no Still"}
    env.CAM.brain.news = lua.table_from(["dig a new workshops level: no Mechanics", "dig a new workshops level: no Still"])
    levels((1, "workshops", "furnish"), (2, "workshops", "dig"))
    env.find_levels()
    queue()
    levels((1, "workshops", "done"), (2, "workshops", "dig"))
    env.find_levels()
    assert queue() == {"The new level of workshops is finished": "no Still"}
    env.CAM.brain.districts = lua.table_from([lua.table_from({"name": "the Watch Great Halls", "lo": -99, "hi": 99})])
    env.show(lua.table_from({"x": 1, "y": 1, "z": 1, "kind": "tour", "key": "a", "cat": "tour", "label": "A meeting hall in the Watch Great Halls",
                             "sub": "8 dwarves here"}))
    assert env.CAM.caption.sub == "8 dwarves here", env.CAM.caption.sub


@test("with nobody at work worth a look, one who does something comes before one who only 'goes about the day'")
def _():
    lua, env, W, T = S.fresh()
    S.people(lua, W, 3)
    S.job(lua, W, 102, 3)
    a = T.anyone(env.CAM, lua.table_from({"pos_of": lua.eval("function(u) return u.pos end"), "short_name": lua.eval("function(u) return u.name end"),
                                          "district_of": lua.eval("function() return nil end")}))
    assert a.label == "Urist2 Ab carries goods to the stores", a.label


@test("the reasons under the captions: whole words, none of the AI's own numbers, no 'fully built' under 'is finished'")
def _():
    import overseer_words as O
    why = "Engineering +60: keep 2 mechanisms spare for levers and traps: a mechanic needs them at once"[:80]
    m = SimpleNamespace(ext={}, culture={}, masterplan={}, recent_actions=[
        {"action": {"type": "finish_project", "project_id": 2}, "reason": "farms level #2 is fully built"},
        {"action": {"type": "build_blueprint"}, "reason": "design: start the landmark The Broken Shield Hall (library, site S1)"},
        {"action": {"type": "work_order", "recipe": "mechanisms", "amount": 1}, "reason": why}])
    old, O.masterplan.camera_districts = O.masterplan.camera_districts, lambda memory: []
    O._CAMERA_LEVELS.clear()
    try:
        news = O.camera_feed(m)["news"]
    finally:
        O.masterplan.camera_districts = old
    assert len(news) == 1 and news[0].endswith("levers and traps"), news


@test("an office isn't told as the dwarf's deed: the camera says who holds it from the game")
def _():
    from features import f_saga
    p = {"part": "dwarf", "name": "Udil Kobelcog", "call": "Udil", "role": "chief medical dwarf", "side": "ours", "unit": 1, "known": []}
    a = {"id": "office:1", "kind": "office", "t": 250 * 403200, "y": 250, "score": 10, "people": [p], "what": "x", "office": "chief medical dwarf"}
    b = dict(a, id="legend:1", kind="legend", score=12, skill="miner", people=[dict(p, unit=2, name="Olin Umst", call="Olin")])
    m = SimpleNamespace(ext={})
    f_saga.for_camera(m, {}, [a, b])
    assert m.ext["saga"]["cast"] == {"2": "became a legendary miner (250)"}, m.ext


@test("the Culture tab: a stone by its name, a beast's name with all its letters, a standing in words, a quirk's reason once")
def _():
    import culture
    import design
    lines = design.lines({"design": {"language": {"name": "The Shield", "materials": {"palette": "dark", "signature": "INORGANIC:SILTSTONE"}}}})
    assert not lines or "INORGANIC" not in " ".join(lines), lines
    assert culture.beast_name('Liyìÿi Ayilorofa "Chantbeaches", Mountain Titan') == "Liyiyi the Chantbeaches"
    from planner_mission_outcomes import STAND
    assert STAND["NoContact"] == "no contact" and STAND["TotalWar"] == "at war with us"


@test("read whole (review): berserk after a tantrum is news, a second one at once; a view that won't move keeps the news; no fort's words in the next")
def _():
    lua, env, W, T = S.fresh()
    S.people(lua, W, 1)
    env.df.mood_type[8] = "Berserk"
    env.df["global"].plotinfo.civ_id = 3
    env.CAM.bad = lua.table_from({200: True})             # his tantrum was shown
    for uid in (200, 201):
        W.units[uid] = W.unit(uid, 9, 9, 5)
        W.units[uid].mood, W.units[uid].civ_id = 8, 3
    W.set_units()
    env.find_insane()
    env.find_insane()
    got = [env.CAM.queue[i].cat for i in range(1, len(env.CAM.queue) + 1)]
    assert got == ["berserk", "berserk"], got
    env.CAM.queue = lua.table_from([])
    W.units[200], W.units[201] = None, None
    W.set_units()
    env.CAM.mode = "on"
    good = env.dfhack.gui.revealInDwarfmodeMap
    env.dfhack.gui.revealInDwarfmodeMap = lua.eval("function() error('no view') end")
    env.add_event(lua.table_from({"x": 1, "y": 1, "z": 1, "prio": 75, "kind": "event", "key": "art1", "cat": "artifact", "label": "An artifact"}))
    env.step()
    env.dfhack.gui.revealInDwarfmodeMap = good
    env.step()
    assert env.status().showing == "An artifact", env.status().showing
    env.CAM.brain.works = lua.table_from({"1": "The Old Hall"})
    env.SC_MAP_UNLOADED = 7
    env.dfhack.onStateChange[env.KEY](7)
    assert env.CAM.brain.works is None and len(env.CAM.brain.districts) == 0 and env.CAM.brain.taste is True


@test("read whole (review): Reset all resets what the keeper set meanwhile; a slider moved is one choice with its Extreme, and the page shows it")
def _():
    import gui_behaviour as GB

    def keeper(value, extreme):
        st = GB.settings_module()
        s = st.load_settings()
        s.traits.growth.value, s.traits.growth.extreme = value, extreme
        st.save_settings(s)
        return st
    win = GB.window({"camera": "off"}, saving=True)
    st = keeper(50, True)
    win.set_value(win, "growth", -80)
    t = st.load_settings().traits.growth
    assert t.value == -80 and t.extreme is False, (t.value, t.extreme)
    st = keeper(50, True)
    done = []
    GB._S["env"].OVERSEER_PART_LOCALS.dialogs.showYesNoPrompt = lambda *a: done.append(a[-1])
    win.confirm_reset_all(win)
    done[0]()
    t = st.load_settings().traits.growth
    assert t.value == 0 and t.extreme is False, (t.value, t.extreme)


if __name__ == "__main__":
    sys.exit(finish())
