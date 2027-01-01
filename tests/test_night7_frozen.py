"""(1 Jan 2027) Night 7: four forts left the liaison's Requests screen and never moved again.

    python tests/test_night7_frozen.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua, test  # noqa: E402

import overseer  # noqa: E402
import overseer_loop  # noqa: E402
import overseer_stuck  # noqa: E402
from planner_config import PLANNER_CONFIG  # noqa: E402

lua_test = make_test(before=need_lua)


class Stop(Exception):
    pass


def frozen_run(seconds, frees_at=None, waiting=1, answers=True, **cfg):
    """A fort whose date stands still and whose pause comes back at every look, as on 31 December.
    `frees_at`: the step that sets the date going. Returns (acts, journal lines, the last date seen)."""
    clock, acts, lines = {"t": 1000.0}, [], []
    game = {"tick": 252000, "free": False, "meeting": False, "waiting": waiting}

    class Game:
        def __init__(self, *a, **k):
            pass

        def status(self, *a, **k):
            if game["free"]:
                game["tick"] += 50
            return {"in_fort": True, "paused": not game["free"], "date": {"year": 251, "tick": game["tick"]}, "fps": 50,
                    "meeting": game["meeting"] or None, "meeting_waiting": game["waiting"] or None, "halted": False}

        def __getattr__(self, name):
            return lambda *a, **k: {}

        def act(self, a):
            acts.append((clock["t"] - 1000, a["type"], a.get("stuck_step")))
            if a.get("stuck_step") == frees_at and frees_at:
                game["free"], game["waiting"] = True, 0
            if a["type"] == "open_meeting":
                game["meeting"] = answers
                return {"ok": True, "clicking": True}
            if a["type"] == "answer_meeting" and answers:
                game.update(meeting=False, waiting=0, free=True)
                return {"ok": True, "pressed": "Done"}
            return {"ok": True, "was_paused": True, "popups_cleared": 0, "seen": {"tick": game["tick"]}}

    def sleep(s):
        clock["t"] += s
        if clock["t"] > 1000 + seconds:
            raise Stop()

    names = ("Bridge", "say", "one_cycle", "heartbeat", "journal", "write_soak")
    old, real, conf = {k: getattr(overseer, k) for k in names}, overseer_loop.time, dict(PLANNER_CONFIG)
    PLANNER_CONFIG.update(cfg)
    for k in names[1:]:
        setattr(overseer, k, lambda *a, **k: None)
    overseer.Bridge, overseer.journal = Game, lines.append
    overseer_loop.time = SimpleNamespace(monotonic=lambda: clock["t"], time=lambda: clock["t"], sleep=sleep)
    opened = overseer_loop.meeting_open_due
    overseer_loop.meeting_open_due = lambda *a, **k: False       # backed off after the leave, as it was
    try:
        overseer_loop._run(SimpleNamespace(autopilot=True, ai=False, once=False, unattended=True, save_seasons=False))
    except Stop:
        pass
    finally:
        overseer_loop.time, overseer_loop.meeting_open_due = real, opened
        PLANNER_CONFIG.clear()
        PLANNER_CONFIG.update(conf)
        for k, v in old.items():
            setattr(overseer, k, v)
    return acts, [x for x in lines if x.get("kind") == "stuck"], game["tick"]


@test("the date stands still though unpaused: four steps, one each half minute, all before the judge's 900 s, each in the journal")
def _():
    acts, lines, _ = frozen_run(400, answers=False)
    steps = [(t, n) for t, _k, n in acts if n]
    assert [n for _t, n in steps] == [1, 2, 3, 4], steps
    assert 90 <= steps[0][0] <= 105 and steps[-1][0] <= 200, steps
    assert [x["step"] for x in lines] == [1, 2, 3, 4] and all(x["seen"]["tick"] == 252000 for x in lines), lines


@test("a step that frees it ends the steps; the last one frees the fort when nothing else did")
def _():
    for step in (1, 2, 4):
        acts, _l, tick = frozen_run(600, frees_at=step, answers=False)
        assert [n for _t, _k, n in acts if n][-1] == step and tick > 252000, (step, acts, tick)


@test("the meeting that still waits is opened again and answered, though its first answers were dead")
def _():
    acts, _l, tick = frozen_run(600)
    kinds = [k for _t, k, _n in acts]
    assert "open_meeting" in kinds and "answer_meeting" in kinds and tick > 252000, acts
    assert 4 not in [n for _t, _k, n in acts], acts


@test("the switch off: no step; a meeting, trade, world screen, a save, or a halted or held fort: none either")
def _():
    acts, lines, _ = frozen_run(600, stuck_steps_on=False)
    assert not [n for _t, _k, n in acts if n] and not lines
    ok = overseer_stuck.stuck_allowed
    assert ok({"in_fort": True, "paused": True}, True) and not ok({"in_fort": True, "paused": True}, False)
    assert not ok({"in_fort": True}, True), "running: the popup rule's"
    assert True and not ok({}, True)
    assert not any(ok({"in_fort": True, "paused": True, k: True}, True) for k in ("meeting", "trade_open", "world_open", "saving"))


@lua_test("Done: a readable word before the kept place; dead on the same date, the other ways follow, never the same place twice")
def _():
    import test_world as TW
    env, G = TW.world(TW.MEETING + "\nG.focus = 'dwarfmode/Diplomacy/Requests'\n")
    env.LOG = TW.LUA.table()
    TW.LUA.execute("""local env = ...
        local real = env.reqscript
        env.WORDS = true
        env.reqscript = function(n)
            if n == 'ai-meeting-open' then return {find_word = function(w) return env.WORDS and w == 'Done' and {{40, 30}} or {} end} end
            return real(n)
        end
        local rr = env.require
        env.require = function(n)
            if n == 'gui' then return {simulateInput = function(_, k) table.insert(env.LOG, k .. '@' .. env.df.global.gps.mouse_x) end} end
            return rr(n)
        end""", env)
    gps = getattr(env.df, "global").gps
    btn = TW.LUA.eval("{Done = {dx = 5, dy = 5, x = 5, y = 5}}")
    still, log = (lambda: False), (lambda: [str(x) for x in env.LOG.values()])
    assert env.press_done(btn, still)[0] == "word"
    first = log()
    assert len(first) == 1 and first[0].startswith("_MOUSE_L@"), first
    env.press_done(btn, still)
    rest = log()[1:]
    assert len(rest) == 2 and rest[0].startswith("_MOUSE_L@") and rest[0] != first[0] and rest[1].startswith("SELECT"), (first, rest)
    gps  # noqa: B018 - the same screen stood all along
    getattr(env.df, "global").cur_year_tick = 7
    env.WORDS = False
    assert env.press_done(btn, still)[0] == "button"


@lua_test("Okay, night 8: the word on the screen before the place kept last year; the same again for each text of one date; kept only when unreadable")
def _():
    import test_world as TW
    env, G = TW.world(TW.MEETING + "\nG.focus = 'dwarfmode/Diplomacy/Default'\n")
    TW.LUA.execute("""local env = ...
        local real = env.reqscript
        env.WORDS = true
        env.reqscript = function(n)
            if n == 'ai-meeting-open' then return {find_word = function(w) return env.WORDS and w == 'Okay' and {{9, 12}} or {} end} end
            return real(n)
        end""", env)
    kept = TW.LUA.eval("{Okay = {dx = 5, dy = 5, x = 5, y = 5}, Yes = {dx = 5, dy = 5, x = 5, y = 5}}")
    yes, no = (lambda: True), (lambda: False)
    assert [env.press_named("Okay", kept, yes)[0] for _ in range(3)] == ["word"] * 3      # three texts, one after another
    assert env.press_named("Yes", kept, yes)[0] == "okay"                                 # WorldStatus: its Okay is the yes
    assert env.press_named("Okay", kept, no)[0] == "word" and env.press_named("Okay", kept, no)[0] == "key"     # the rest tried in one go
    env.WORDS = False
    assert env.press_named("Okay", kept, yes)[0] == "button"


@lua_test("a meeting open behind another name is still a meeting; the bridge's look and its steps")
def _():
    import test_bridge_memory as BM
    H, t = BM.H, BM.t
    BM.LUA.execute(r"""local H = ...
      H.focus = 'dwarfmode/Default'
      H.dfhack.gui = {getCurFocus = function() return {H.focus} end, getDFViewscreen = function() return {} end}
      H.modules = {gui = {simulateInput = function(_, key) H.key = key end}}
      H.df.global.game = H.df.global.game or {}
      H.df.global.game.main_interface = H.df.global.game.main_interface or {}
      H.df.global.game.main_interface.diplomacy = {open = true, taking_requests = true}
    """, H)
    H.action = t({"type": "close_meeting"})
    r = H.run("act", "{}")
    assert not r.ok and "still open" in r.error and H.key == "LEAVESCREEN", dict(r)      # not "left" by its name alone
    H.action = t({"type": "unpause", "stuck_step": 4})
    r = H.run("act", "{}")
    assert r.ok and r.seen.diplomacy is True and "no meeting given up" in r.did, dict(r)        # shown now: never touched
    assert getattr(H.df, "global").game.main_interface.diplomacy.open is True
    for focus, left in (("dwarfmode/Squads", False), ("dwarfmode/Trade/Default", False), ("dwarfmode/Help", True)):
        H.focus, H.key = focus, None
        H.action = t({"type": "unpause", "stuck_step": 2})
        assert (H.run("act", "{}").ok and H.key == "LEAVESCREEN") == left, focus
    H.action = t({"type": "unpause"})
    r = H.run("act", "{}")
    assert r.ok and r.seen is None and r.did is None, dict(r)


@lua_test("a lever's link nobody takes: taken back after two weeks and asked anew, given up after the third; one taken is left alone")
def _():
    import test_110_water_reserve as WR
    for taken in (False, True):
        R, G, bed, _u, p = WR.rig()
        bed.lua.execute("""local R, G, taken = ...
          G.asked, G.back = 0, 0
          R.df = R.df or {}; R.df.job_type = R.df.job_type or {}
          R.df.job_type.LinkBuildingToTrigger = 'link'
          R.dfhack.job = {getWorker = function() return taken and {} or nil end,
                          removeJob = function(j) j.lever.jobs = {}; G.back = G.back + 1; return true end}
          local real = R.reqscript
          R.reqscript = function(n)
            local m = real(n)
            if n == 'ai-gates' then m.link_lever = function(l, g)
              for _, b in pairs(G.blds) do if b.id == l then G.asked = G.asked + 1; b.jobs = {{id = 900 + G.asked, job_type = 'link', lever = b}} end end
              return {ok = true} end end
            return m
          end""", R, G, taken)
        last, none = None, None
        for _i in range(140):
            last = WR.step(R, bed)
            G.work()
            G.now += 700
            none = WR.stat(R).none
            if none:
                break
        if taken:
            assert G.asked == 1 and G.back == 0 and none is None, (G.asked, G.back, none)
        else:
            assert G.asked == 3 and G.back == 3 and "nobody linked" in str(none), (G.asked, G.back, none, dict(last))


if __name__ == "__main__":
    finish()
