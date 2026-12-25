"""(0.111 mend, people) What an outside reader found in the merged people's features, each checked against the code.

    python tests/test_111_mend_people.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_agreements as A  # noqa: E402
import planner_infection as PI  # noqa: E402
import planner_missions_party as MP  # noqa: E402
import planner_mood_kit as MK  # noqa: E402
import planner_world as PW  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

features.load()
CFG = dict(PLANNER_CONFIG)
DAY = 1200


def lua_file(name, setup):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute("local env = setmetatable({}, {__index = _G})\n" + setup + "\nreturn env")
    lua.execute("local env, src, name = ... ; assert(load(src, name, 't', env))()", env, (ROOT / "lua" / name).read_text(encoding="utf-8"), name)
    return lua, env


@test("the raws' reaction for wax crafts is found by DF's CRAFTS flag (no item type has that name), and a wax thing that makes no crafts isn't")
def _():
    _lua, env = lua_file("ai-feat-crafts.lua", """
        local function re(code, class, flags) return {code = code, reagents = {{reaction_class = class}}, products = {{item_type = -1, flags = flags}}} end
        env.reqscript = function() return {} end
        env.df = {item_type = {[-1] = 'NONE'}, global = {world = {raws = {reactions = {reactions = {
            re('PRESS_WAX', 'WAX', {CRAFTS = false}), re('BONE_CRAFTS', '', {CRAFTS = true}), re('MAKE_WAX_CRAFTS', 'WAX', {CRAFTS = true})}}}}}}""")
    assert env.kiln_reaction("wax") == "MAKE_WAX_CRAFTS"


@test("a dog of the gate pen the game no longer holds is not counted as posted")
def _():
    _lua, env = lua_file("ai-society-animals.lua", """
        env.SOCIETY_PART_LOCALS = {report_citizens = function() return {} end, report_units = function() return {} end, utils = {}}
        env.reqscript = function() return {} end
        env.visiting_animal = function() return false end
        local pen = {name = 'x', type = 'Pen', assigned_units = {1, 2, 3}, getType = function() return 'Civzone' end}
        env.PEN = pen
        env.df = {unit = {find = function(id) if id < 3 then return {id = id, dead = id == 2} end end}, building_type = {Civzone = 'Civzone'},
            civzone_type = {Pen = 'Pen'}, global = {world = {buildings = {all = {pen}}}}}
        env.dfhack = {units = {isAlive = function(u) return not u.dead end}}""")
    env.PEN.name = env.GATE_DOGS_NAME
    assert env.gate_dogs_report().posted == 1


def load(i, day):
    return {"date": {"year": 257 + day // 336, "tick": day % 336 * DAY}, "infection": {"infected": 1, "worst": [{"id": 5, "name": "Rith", "load": i}]}}


@test("an infection that climbs 12 a season is said to grow; one that then stands still for a season isn't any more")
def _():
    m = Memory()
    m.ext = {"health": {}}
    said = {}

    def go(day, v):
        s = load(v, day)
        PI.note(s, m, CFG, PI._now(s))
        said[day] = PI.growing(s, m, CFG)
    for day in range(1, 337, 7):
        go(day, 75 + day // 7)
    assert "grows again (76" in said[330] or "grows again (75" in said[330], said
    assert all(said[d] for d in said if d > 120), "never silent while it climbs"
    top = 75 + 330 // 7
    for day in range(337, 337 + 100, 7):
        go(day, top)
    assert not said[max(said)] and PI.split(load(top, max(said)), m, CFG)[0] == {5}, said


@test("nothing left for the wishes list: none are asked, in the rule and in the main loop, not the old ten")
def _():
    old, A.asks = A.asks, lambda *a, **k: {"first": ["Drinks"], "wishes": [], "metals": [], "stones": []}
    try:
        s = {"unattended": True, "world": {"meeting": {"open": True, "requests": True, "topic": "Requests", "buttons": ["Done"]}}, "stocks": {"wood": 0}, "dwarves": {"total": 50}}
        assert PW.meeting_wishes(s, CFG), "the old list has something to leak"
        p: list = []
        PW._meeting_answer_rule(s, CFG, p, [], Memory())
        a = p[0].action
        assert a["wishes"] == [] and a["first"] == ["Drinks"] and "metals" not in a, a
        A.note_cycle(s, Memory(), CFG)
        assert MK.liaison_action()["wishes"] == []
    finally:
        A.asks = old
        A._ASK["fields"] = None


@test("an errand's squad is counted by who is there: one with two of its three gone from the map leaves the errand to the next")
def _():
    q = lambda i, n, p: {"id": i, "members": n, "power": {"power": p, "skill": 8}}  # noqa: E731
    squads = [q(1, 8, 90), q(2, 4, 40), q(3, 3, 20)]
    s = {"missions": {"squads": [{"id": 3, "gone": 2}, {"id": 1}, {"id": 2}]}}
    ids = lambda s, cfg=CFG: [x["id"] for x in MP.party(s, cfg, {"goal": "explore"}, squads)]  # noqa: E731
    assert ids(s) == [2] and ids({}) == [3]
    assert ids({}, dict(CFG, mission_min_soldiers=6)) == [1]


@test("potash switched off with a field asked for: its flag comes off; none asked for: nothing")
def _():
    def ask(w):
        p: list = []
        features.FEATURES["potash"]["off"]({"potash_watch": w}, NS(memory=Memory(), cfg=dict(CFG, potash_on=False)), p, [])
        return [x.action for x in p]
    assert ask({"plot": 4, "potash": 0}) == [{"type": "potash_done"}]
    assert ask({"potash": 3}) == [] and ask({}) == []


if __name__ == "__main__":
    finish()
