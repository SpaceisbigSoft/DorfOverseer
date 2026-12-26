"""(0.114 review) A switch on trial does nothing while off and lets go when switched off again; an old fort short of drink
is not kept waiting for its fields.

    python tests/test_114_mend_rev_switches.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import features  # noqa: E402
features.load()
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

DAY = 1200


def ctx(**kw):
    return SimpleNamespace(memory=Memory(), cfg={**PLANNER_CONFIG, **kw}, now=100000, citizens=80, traits={})


@test("caverns: every switch the brain sends is in the bridge's report: as shipped nothing is sent twice; `lost` can be switched on")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from planner_cavern_ways import LUA_SWITCHES, switches_rule
    lua = LuaRuntime(unpack_returned_tuples=True)
    mk = lua.execute("""local site, M = {}, {}
        return function(name, src)
            local e = setmetatable({}, {__index = _G})
            e.dfhack = {onStateChange = {}}
            e.reqscript = function(n)
                if n == 'ai-util' then return {site_get = function(k, d) return site[k] or d end, site_put = function(k, v) site[k] = v return true end} end
                return M[n] or error('no ' .. n)
            end
            assert(load(src, name, 't', e))()
            M[name] = e
            return e
        end""")
    ways = mk("ai-cavern-ways", (ROOT / "lua" / "ai-cavern-ways.lua").read_text(encoding="utf-8"))
    f = mk("ai-feat-caverns", (ROOT / "lua" / "ai-feat-caverns.lua").read_text(encoding="utf-8")).FEATURE
    for on, sent in ((False, 0), (True, 1), (False, 1)):
        cfg, asked = {**PLANNER_CONFIG, "caverns_lost_on": on}, []
        for _i in range(3):
            have = dict(f.sections.caverns().switches.items())
            assert set(have) == set(LUA_SWITCHES), set(LUA_SWITCHES) ^ set(have)
            got: list = []
            switches_rule({"caverns": {"switches": have}}, cfg, got)
            asked.append(len(got))
            for p in got:
                f.actions.caverns_switches(lua.table_from(p.action))
        assert asked == [sent, 0, 0] and ways.switch("lost") is on, (on, asked)


@test("tree stair switched off: the unbuilt step taken back, no more laid, the standing one stays")
def _():
    need_lua()
    ns: dict = {"__file__": str(ROOT / "tests" / "test_114_treefall_stair.py"), "__name__": "rig"}
    src = (ROOT / "tests" / "test_114_treefall_stair.py").read_text(encoding="utf-8")
    exec(compile(src[:src.index('@test("lua: step by step')], "rig", "exec"), ns)
    t = ns["t"]
    _E, G, F, S, _u, laid, here, _home = ns["rig"]()
    assert S.build(t({"stop": True})).nothing_to_do
    assert S.build(t({"unit_id": 1})).ok
    ns["stands"](G, here, (61, 60, 170), "STAIR_UP")
    G.advance(200)
    assert here and len(laid) == 2 and F.section().tree_stair.n == 1
    assert S.build(t({"stop": True, "dry_run": True})).stopped == 1 and here
    assert S.build(t({"stop": True})).ok and not here
    G.advance(3 * DAY)
    assert len(laid) == 2 and S.report().n == 0


@test("tree stair, brain: stopped once while one is under way and the switch (or gates_on) is off; not while on; no try booked")
def _():
    from features import f_gates
    s = {"entrances": {"gates_watch": {"tree_stair": {"n": 1}}}}

    def asked(s_, **kw):
        got: list = []
        f_gates.switch_rule(s_, ctx(**kw), got, [])
        return [p.action for p in got]
    stop = [{"type": "gates_tree_stair", "stop": True}]
    assert asked(s) == stop and asked(s, gates_tree_stair_on=True, gates_on=False) == stop
    assert asked(s, gates_tree_stair_on=True) == [] and asked({"entrances": {"gates_watch": {"tree_stair": {"n": 0}}}}) == []
    m = Memory()
    f_gates.record(stop[0], {"ok": True}, m, 1)
    assert not m.ext.get("gates", {}).get("trees")


@test("the Drop switched off: disarmed at once, who is shut in let out, its squad off the post; nothing for one never built")
def _():
    import planner_drop as D
    assert features.FEATURES["drop"].get("off") is D.off
    post = {"x": 5, "y": 6, "z": 7}
    s = {"drop": {"state": "armed", "post": post, "trapped": True, "watch": {"near": 3}},
         "military": {"squads": [{"id": 1, "name": "a", "stationed": post, "ai_orders": 1, "orders": 1, "members": 8},
                                 {"id": 2, "name": "b", "ai_orders": 0, "orders": 0, "members": 8}]}}
    got: list = []
    D.off(s, ctx(), got, [])
    assert [(p.rule, p.action.get("squad_id"), p.action["type"]) for p in got] == [
        ("drop_build", None, "drop"), ("drop_arm", None, "drop_disarm"), ("drop_ambush", 1, "squad_orders")], got
    for state in ("none", "refused", "ready"):
        got = []
        D.off({"drop": {"state": state}, "military": {"squads": []}}, ctx(), got, [])
        assert not got, state


@test("water_brook_on off again: the next survey or cistern step looks at no brook; a shore well's call changes nothing")
def _():
    need_lua()
    import re
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-bridge-actions-trade.lua").read_text(encoding="utf-8")
    fn = re.search(r"^function far_reach_of\(.*?^end", src, re.S | re.M).group(0)
    assert src.count("far_reach_of(a, true)") == 2
    lua = LuaRuntime()
    B, far = lua.execute("""B = {}; whole_number = function(v) return math.tointeger(v) end
        reqscript = function() return B end """ + fn + " return {B, far_reach_of}").values()
    far(lua.table(brook=True), True)
    assert B.CISTERN_RIVER_GOAL is True
    far(lua.table())
    assert B.CISTERN_RIVER_GOAL is True
    far(lua.table(), True)
    assert B.CISTERN_RIVER_GOAL is False


@test("an old fort short of drink has its fields planned from the first day, alarm or not; the other steps wait as before")
def _():
    import planner_ease as E

    def st(day, drink, alarm=False):
        t = 257 * 403200 + day * DAY
        return {"date": {"year": 257, "tick": t % 403200}, "civ_alert": alarm, "dwarves": {"total": 99}, "fort": {},
                "stocks": {"drink": drink}, "supplies": {"brewable_plants": 0, "brewable_growths": 0}}
    n = len(E.STEPS)
    for drink, at_once in ((20, True), (3000, False)):
        m = Memory()
        m.timeline = {"years": [{"year": 250}]}
        cfg, _s = E.ease(st(0, drink, True), m, PLANNER_CONFIG)
        assert (cfg["stores_fields_on"] is True) is at_once and cfg["dig_crew_on"] is False, drink
        assert E.ease(st(0, drink, True), m, PLANNER_CONFIG)[1] == [], "said once"
        for day in range(1, 60):
            cfg, _s = E.ease(st(day, drink), m, PLANNER_CONFIG)
        assert len(m.upgrade_ease["began"]) == n and cfg is PLANNER_CONFIG


@test("beast_waves_on off: the last wave's book keeps no squad from its post")
def _():
    from planner_beast_strike import striking
    m = Memory()
    m.beast_strike = {"wave": {"9": {"beast": 9, "squads": [1], "fresh": True}}}
    assert striking({"id": 1}, m, {"beast_waves_on": True}) and not striking({"id": 1}, m, {"beast_waves_on": False})


if __name__ == "__main__":
    finish()
