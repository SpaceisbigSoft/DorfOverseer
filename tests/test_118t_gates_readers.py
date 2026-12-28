"""(0.118, t-gates) Gates and shelter read whole by two outside readers: what held and would show in play.

    python tests/test_118t_gates_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
def head(name, *cuts):
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    ns: dict = {"__name__": "rig", "__file__": str(ROOT / "tests" / name)}
    exec(compile(src[:src.index(cuts[0])], name, "exec"), ns)
    return ns


B0 = head("test_item2_gate_near_bridge.py", "\n@test(")
W0 = head("test_118_gates_whole.py", "\n# --- gates ---")
S0, T = W0["S0"], W0["T"]


@test("a bridge let down at once goes up at once for a breaker a moment later, and is not pulled twice the same way")
def _():
    E, G = B0["bridge_rig"](True)
    tick = [1000]
    E.now_tick_abs = lambda *_a: tick[0]
    out = [1]
    E.citizens_outside = lambda *_a: out[0]
    E.smasher_at = lambda *_a: True
    e, f = E.GATES.entrances[1], G.blds[9].gate_flags
    e.outer = B0["LUA"].table_from({})
    E.GATES.closed[1] = True
    n = lambda: len(list(G.pulled.values()))        # noqa: E731
    E.set_entrance(e, False)
    assert not f.raised and n() == 1
    f.raised = True                                 # (its flag not turned yet: no second pull the same way)
    E.set_entrance(e, False)
    assert n() == 1
    f.raised = False
    tick[0] += 110
    E.set_entrance(e, True)
    assert f.raised and n() == 2, "the breaker walks in over it"
    f.raised = False
    E.set_entrance(e, True)
    assert n() == 2
    assert "shut_pulled" in list(E.RESCAN_KEEP.values())


@test("two intruders: the stair beside one is shut to the civilians though the other, two levels off, is nearer it")
def _():
    lua, env, _w = S0["fake"]()
    # z10: a hall with a stair at x5 going up; z11, z12: the shaft and a tile beside it
    g = {}
    for x in range(5, 30):
        g[env.K(x, 5, 10)] = 1
    g[env.K(5, 5, 10)] = 1 + 2
    g[env.K(5, 5, 11)] = 1 + 2 + 4
    g[env.K(5, 5, 12)] = 1 + 4
    for x in range(6, 12):
        g[env.K(x, 5, 12)] = 1
    grid = lua.table_from(g)
    far = {"key": env.K(9, 5, 12), "z": 12}
    own = {"key": env.K(18, 5, 10), "z": 10}
    stair = env.K(5, 5, 10)
    zone = lambda *ts: env.danger_zone(grid, T(lua, list(ts)))[0]       # noqa: E731
    assert not zone(far)[stair] and zone(own)[stair]
    assert zone(far, own)[stair]
    z, n = env.danger_zone(grid, T(lua, [far, own]))
    assert n == len(list(z.keys()))


@test("the levels that hold drink for all are walked too, not the farthest six alone")
def _():
    lua, env, w = S0["fake"]()
    S0["civ"](lua, w, 3, 3, 98)
    S0["titan"](lua, w, 0, 1, 100)
    env.SHELTER_PLAN_MAX_BFS = 1
    env.SHELTER_PLAN_LEVEL_MIN = 1
    lua.execute("""local env = ...
        local S = env.reqscript('ai-society')
        S.shelter_supplies = function() return {}, {['5,5,99'] = 20}, {}, {} end""", env)
    r = S0["py"](env.report())
    assert [c["z"] for c in r["candidates"]] == [98, 99], r["candidates"]
    assert all(c["z"] not in (98, 99) for c in (r.get("other_levels") or []))
    env.SHELTER_PLAN_STOCKED = 0


@test("a plan walked before the intruder got in is told as stale until the new one is walked")
def _():
    lua, env, w = S0["fake"]()
    S0["civ"](lua, w, 3, 3, 98)
    u = S0["titan"](lua, w, 0, 1, 100)
    assert not S0["py"](env.report()).get("stale")
    lua.execute("""local env = ...
        local real = env.reqscript
        env.reqscript = function(n)
            if n == 'ai-slices' then return {run = function() return nil, 'partial', 0, 1 end} end
            return real(n)
        end""", env)                                  # (the new walk takes several reports)
    u.pos = T(lua, {"x": 5, "y": 5, "z": 99})
    r = S0["py"](env.report())
    assert r["any_inside"] and r["intruders_walked"] == 0 and r.get("stale") is True


@test("a hatch the watcher shut since the brain read it open: one pull lets them in, two shut it again")
def _():
    U0 = head("test_r32_gatesplit.py", "\n@test(")
    E, G = U0["rig"](closed=True)
    E.GATES.closed[1], E.GATES.armed = True, True
    r = E.unstick_gate(7, 2, False)
    assert r.rejected and not U0["lst"](G.pulled)                   # no rescue: left to the watcher
    E.GATES.closed[1] = None
    assert E.unstick_gate(7, 2, False).rejected and not U0["lst"](G.pulled)
    E.GATES.closed[1] = True
    r = E.unstick_gate(7, 2, False, False, True)
    assert r.ok and U0["lst"](G.pulled) == [137] and G.blds[7].door_flags.closed is False, r.done


R0 = head("test_item11_gate_rescue.py", "\n@test(")


@test("a cavern's gate the split watch gave up still gets step 2 (step 3 is never done there)")
def _():
    import planner_gates_stuck as P
    import planner_threats
    import planner_unseen
    from planner import Memory, PLANNER_CONFIG, Proposal  # noqa: F401
    s = R0["fort"](reach=False, armed=False, danger_near=None, gate_danger=None)
    e = s["entrances"]["entrances"][0]
    e["kind"] = "cavern"
    e["split"][0]["cure"] = {"how": "gave_up"}
    m = Memory()
    now = R0["planner_core"].abs_tick(s)
    m.gate_unstick = {"36": {"step": 1, "top": 1, "tick": now - 5000, "ok": True, "split_after": True}}
    keep = planner_threats.cavern_great, planner_threats.deep_read, planner_unseen.unseen_great
    planner_threats.cavern_great, planner_threats.deep_read = (lambda *_a: False), (lambda *_a: True)
    planner_unseen.unseen_great = lambda *_a: False
    try:
        props: list = []
        P._gate_stuck_rule(s, m, dict(PLANNER_CONFIG), props, [], 0)
        assert [p.action["step"] for p in props] == [2], [p.action for p in props]
        e["kind"] = "surface"
        props = []
        P._gate_stuck_rule(s, m, dict(PLANNER_CONFIG), props, [], 0)
        assert [p.action["step"] for p in props] == [3]
    finally:
        planner_threats.cavern_great, planner_threats.deep_read, planner_unseen.unseen_great = keep


finish()
