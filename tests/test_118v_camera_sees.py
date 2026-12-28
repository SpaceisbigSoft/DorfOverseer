"""(0.118) What the camera missed in the games of 27 December: the fort's own dead (49 died, none shown), the beasts by
their name, the first 90 seconds of a siege (DF's own pause), the minute after each mission's World screen; and the
questions, reasons and notes the panel gave to the wrong thing.

    python tests/test_118v_camera_sees.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
need_lua()
import test_118v_camera_panel as P  # noqa: E402  (its panel)
import test_camera as C  # noqa: E402  (its fake game)
from harness import RESULTS  # noqa: E402
RESULTS.clear()


def game(n=1):
    lua, env, W = C.fresh()
    C.citizens(lua, W, [(5 + i, 5, 5) for i in range(n)])
    C.buildings(lua, W)
    return lua, env, W


def labels(env):
    return [env.CAM.queue[i].label for i in range(1, len(env.CAM.queue) + 1)]


@test("a citizen's death is news though DF has ended the membership by then; a guest's is not")
def _():
    lua, env, W = game()
    env.ensure()
    lua.execute("""local env, W = ...
        env.df.histfig_entity_link_type = {[0] = 'MEMBER', [1] = 'FORMER_MEMBER'}
        local function link(t) return {entity_id = 7, getType = function() return t end} end
        W.figs[70] = {entity_links = W.vecof({link(1)})}
        W.figs[71] = {entity_links = W.vecof({})}
        for id, hf in pairs({[70] = 70, [71] = 71}) do
            W.units[id] = W.unit(id, 9, 9, 5, {name = 'Dead' .. id})
            W.units[id].hist_figure_id, W.units[id].civ_id, W.units[id].flags2 = hf, 3, {visitor = id == 71}
        end
        W.G.plotinfo.civ_id, W.G.plotinfo.race_id = 3, 1""", env, W)
    for uid in (70, 71):
        W.handlers.death["ai-camera"](uid)
    assert labels(env) == ["A death: Dead70"], labels(env)
    assert env.CAM.blood_at == W.T                                    # and the rest from a long fight ends
    assert env.CAM.queue[1].expires - W.T >= 600


@test("a beast has its name; DFHack's tests, all three known to this DF")
def _():
    names = json.loads((ROOT / "tests/fixtures/df-names.json").read_text(encoding="utf-8"))
    for fn, word in (("isForgottenBeast", "A forgotten beast"), ("isTitan", "A titan"), ("isMegabeast", "A megabeast")):
        assert fn in json.dumps(names["dfhack"]), fn
        lua, env, W = game()
        env.ensure()
        env.dfhack.units[fn] = lua.eval("function(u) return u.id == 66 end")
        W.units[66] = W.unit(66, 80, 80, 1)
        W.units[66].invader = True
        W.handlers.active["ai-camera"](66)
        assert labels(env) == [f"{word}: unit 66"], labels(env)


@test("DF's own pause at a siege: the camera goes on as soon as the keeper lifts it; not when the view was moved")
def _():
    for moved in (False, True):
        lua, env, W = game()
        assert env.step() == "moved"
        W.G.pause_state = True
        W.G.window_x = 99                                             # DF went to the siege
        for _i in range(3):
            W.T += 10
            assert env.step() == "held"
        if moved:
            W.G.window_x = 120
        W.G.pause_state = False
        env.ai_unpaused()
        W.T += 1
        assert env.step() == ("held" if moved else "moved")
    src = (ROOT / "lua/ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    body = src[src.index("function act_unpause"):src.index("function act_unpause") + 1400]
    assert "ai_unpaused()" in body


@test("the World screen the AI opened costs no minute; a menu of the player's does")
def _():
    for mine in (True, False):
        lua, env, W = game()
        W.sending = mine
        lua.execute("""local env, W = ...
            local old = env.reqscript
            env.reqscript = function(n) if n == 'ai-mission-send' then return {RUN = W.sending and {} or nil} end return old(n) end""", env, W)
        assert env.step() == "moved"
        W.focus_default = False
        W.T += 6
        assert env.step() == "held"
        ended = env.CAM.log[len(env.CAM.log)].ended
        assert ended == ("the AI sends a mission" if mine else "the player: a menu is open"), ended
        W.sending = False
        W.T += 2
        assert env.step() == "held"                                   # still closing
        W.focus_default = True
        W.T += 1
        assert env.step() == ("moved" if mine else "held")


@test("two proposals about two dwarves or two gates are two questions")
def _():
    import overseer_words as O
    pid = lambda **a: O.proposal_id(SimpleNamespace(rule="r", action=a))  # noqa: E731
    assert pid(type="expel_dwarf", unit_id=1) != pid(type="expel_dwarf", unit_id=2)
    assert pid(type="fortify_entrance", entrance_id=1) != pid(type="fortify_entrance", entrance_id=2)
    assert pid(type="build_gate_doors", x=1, y=2, z=3) != pid(type="build_gate_doors", x=9, y=2, z=3)
    assert pid(type="place_traps", entrance_id=1, count=3) == pid(type="place_traps", entrance_id=1, count=5)


@test("a level's reason: the keeper's own word for it, though it comes late, and never the last fort's")
def _():
    lua, env, W = game()
    env.ensure()

    def level(i, kind, phase="dig"):
        W.projects = lua.table_from([lua.table_from({"id": i, "kind": kind, "phase": phase,
                                                     "area": lua.table_from({"x1": 4, "x2": 8, "y1": 4, "y2": 8, "z": 3})})])
        env.find_levels()
    W.projects = lua.table_from([])
    env.find_levels()
    level(1, "were_cells")                                            # seen before the report comes
    env.CAM.brain.news = lua.table_from(["dig a new werebeast cell level: two are bitten"])
    level(1, "were_cells")
    level(1, "were_cells", "done")
    assert env.CAM.queue[1].sub == "two are bitten"
    import overseer_words as O
    old, O.masterplan.camera_districts = O.masterplan.camera_districts, lambda memory: []
    O._CAMERA_LEVELS.clear()
    try:
        def feed(run, *kinds):
            return O.camera_feed(SimpleNamespace(ext={}, culture={}, masterplan={}, fort_run=run, recent_actions=[
                {"action": {"type": "start_project", "kind": k}, "reason": "why " + k} for k in kinds]))["news"]
        assert [x.split()[3] for x in feed("a", "farms", "tombs")] == ["tombs", "farms"], "the newest first"
        assert [x.split()[3] for x in feed("b", "bedrooms")] == ["bedrooms"]
    finally:
        O.masterplan.camera_districts = old
        O._CAMERA_LEVELS.clear()


def answered(choice):
    """The window's list prompt, answered at once with what `choice` picks."""
    import gui_behaviour as GB
    env, L = GB._S["env"], GB._S["LUA"]
    L.execute("local d, pick = ...; d.showListPrompt = function(_, _, _, list, fn) fn(1, pick(list)) end",
              env.require("gui.dialogs"), L.eval(choice))
    return GB, env


@test("a preset goes onto what is saved now: a switch the keeper turned off with the window open stays off")
def _():
    import gui_behaviour as GB
    saved = GB.settings_module().load_settings()
    saved.send_missions = True
    win = GB.window(saving=True)
    S = GB._S["S"]
    win.settings.send_missions = True
    win.persist(win)
    s = S.load_settings()
    s.send_missions = False                                           # the keeper, the window still open
    S.save_settings(s)
    name = [n for n in S.list_presets().values() if S.load_preset(n, S.load_settings()).send_missions is False]
    assert name, "a preset that leaves the switch alone"
    answered(f"function() return '{name[0]}' end")
    win.load_preset(win)
    assert S.load_settings().send_missions is False


@test("'Wipe asked for' goes when the wipe is done")
def _():
    import gui_behaviour as GB
    win = GB.window()
    persist = GB._S["TP"].H.persist
    t = GB._S["TP"].t
    persist["ai-overseer/learned"] = t({"log": ["1 Granite: something"]})
    answered("function(list) return list[1] end")
    pg = GB.page(win, "CulturePage")
    asked = lambda: any(str(x).startswith("Wipe asked for") for x in pg.learned_lines(pg).values())  # noqa: E731
    pg.confirm_wipe(pg)
    assert asked()
    persist["ai-overseer/learned"] = t({"log": ["2 Granite: you wiped what the AI had learned in this fort"]})
    assert not asked()


@test("the panel: a Yes goes to the question that was drawn, and an old report says of when it is")
def _():
    lua = P.LuaRuntime(unpack_returned_tuples=True)
    run = P.PANEL.replace("local out, body = {}", "do return w end local out, body = {}")
    run = run.replace("LAST_SEEN = os.time(),", "LAST_SEEN = os.time() - 500, decide = function(id) table.insert(status.got, id) end,")
    for later, want in ((False, ["a"]), (True, [])):
        st = lua.execute("return {mode = 'Co-pilot', date = '3 Slate', notes = {'n'}, last = {}, got = {}, pending = {{id = 'a', text = 'A?'}}}")
        w = lua.execute(run, (ROOT / "lua/ai-overlay.lua").read_text(encoding="utf-8"), st, None)
        w.refresh(w)
        body = [x.text for x in w.subviews.body.text.values() if not isinstance(x, str)]
        assert body[0] == "As it was on 3 Slate:", body
        if later:
            st.pending[1] = lua.table_from({"id": "b", "text": "B?"})
        w.decide(w, 1, True)
        assert list(st.got.values()) == want, list(st.got.values())


if __name__ == "__main__":
    finish()
