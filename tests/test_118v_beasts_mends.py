"""(0.118v beasts) the fifth reading's faults: a gate just opened stood open before a flier or a breaker one tile off; a lure half shut
was booked shut, its beast "held"; a cage pocket opened on empty traps, and one with a loose beast in it blocked every other lure;
crossbows sent for a dead beast; a recall that was refused forgotten; one squad sent at two beasts in one cycle.

    python tests/test_118v_beasts_mends.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()


def load(path):
    """Another test file's rig, its tests not run."""
    import harness
    g = {"__file__": str(ROOT / "tests" / path), "__name__": "rig"}
    real, harness.test = harness.test, lambda name, *_a, **_k: lambda fn: fn
    fin, harness.finish = harness.finish, lambda *_a, **_k: None
    try:
        exec(compile((ROOT / "tests" / path).read_text(encoding="utf-8"), path, "exec"), g)
    finally:
        harness.test, harness.finish = real, fin
    return g


GR, LU, BW = load("test_111_gatekeep_race.py"), load("test_lure.py"), load("test_1094_breachwatch.py")
py = LU["py"]
KEY = "10,5,0"


@test("gate: just opened, nobody ahead, a flier at a run: shut before it is there, not at the watcher's look 100 ticks on")
def _():
    E, G, F, R = GR["rig"](own=60, foe=40, foe_pace=2, comes=False, flier=True)
    assert E.open_entrance(1).ok
    i, _in, d = GR["play"](E, G)
    assert GR["shut"](G) and d >= 5, (i, d)


@test("gate: the same flier standing 40 tiles off: the gate stays open till the watcher's own look")
def _():
    E, G, F, R = GR["rig"](own=60, foe=40, foe_pace=9999, comes=False, flier=True)
    assert E.open_entrance(1).ok
    G.advance(80)
    assert not GR["shut"](G)


def bridge_lure():
    lua, env, w = LU["world"]()
    LU["built_pocket"](lua, env, w, immune=True)
    env.lure_shut(KEY, False)
    assert py(env.lure_open(KEY, False))["ok"]
    w.units[50].pos.x = 6
    return lua, env, w


@test("lure: the inner gate down and its lever refused: not held, not done, asked again, then held")
def _():
    lua, env, w = bridge_lure()
    w.blds["3,5,0"].gate_flags.raised = False
    G = env.reqscript("ai-gates")
    real = G.pull_instant
    inner = py(env.load_state())["lures"][KEY]["levers"]["inner"]
    G.pull_instant = lua.eval("function(real, id) return function(l) if l == id then return false end return real(l) end end")(real, inner)
    r = py(env.lure_shut(KEY, False))
    assert "shut_in" not in r and r["failed"] == ["inner"], r
    rep = py(env.report())
    assert not rep["held_beasts"] and rep["lures"][0]["phase"] == "shut_in", rep["lures"]
    G.pull_instant = real
    assert py(env.lure_shut(KEY, False))["shut_in"] == 50
    assert py(env.report())["held_beasts"] == [50]


@test("lure: the cavern door would not lock: the lure is still open in the books")
def _():
    lua, env, w = bridge_lure()
    U = env.reqscript("ai-util")
    real = U.lock_door
    U.lock_door = lua.eval("function() return false, false end")
    env.lure_shut(KEY, False)
    row = py(env.report())["lures"][0]
    assert row["open"] is True and row["phase"] == "open", row
    U.lock_door = real
    assert py(env.lure_shut(KEY, False))["shut_in"] == 50


@test("lure: a cage pocket opens on no empty traps, in the game and in the brain")
def _():
    lua, env, w = LU["world"]()
    LU["built_pocket"](lua, env, w)
    env.lure_shut(KEY, False)
    for b in list(w.blds.values()):
        if b.contained_items is not None:
            b.contained_items = lua.table_from([])
    r = py(env.lure_open(KEY, False))
    assert r.get("rejected") and r.get("waiting") and "empty cage" in r["error"], r
    row = LU["row"]
    props, notes = LU["run"](LU["lstate"]([row("ready", traps=6, traps_loaded=0)]))
    assert not props and any("empty cage" in n for n in notes), (props, notes)
    props, _n = LU["run"](LU["lstate"]([row("ready", traps=6, traps_loaded=2)]))
    assert LU["types"](props) == [("lure_open", "lure_open")]


@test("lure: a loose beast in a shut cage pocket is not `shut_in`, which nothing could end")
def _():
    lua, env, w = LU["world"]()
    LU["built_pocket"](lua, env, w)
    env.lure_shut(KEY, False)
    w.units[50].pos.x = 6
    row = py(env.report())["lures"][0]
    assert row["beast_in_pocket"] and row["phase"] == "ready", row


@test("lure: no crossbows for a beast dead in the pocket; a pocket with a live one is passed over for the next door")
def _():
    row, seen = LU["row"], []
    PL = LU["PL"]
    real, PL._archer_post = PL._archer_post, lambda s, r, *a: seen.append(r["beast_id"])
    try:
        LU["run"](LU["lstate"]([row("done", immune=True, done={"how": "shut_in", "beast": 50}, held_beast=50, beast_gone=True)], beasts=[]))
        assert seen == []
        LU["run"](LU["lstate"]([row("done", immune=True, done={"how": "shut_in", "beast": 50}, held_beast=50)], beasts=[]))
        assert seen == [50]
        cands = [{"key": k, "x": 10, "y": 5, "z": 0, "fits": True, "length": 6} for k in (KEY, "90,5,0")]
        s = LU["lstate"]([row("done", immune=True, done={"how": "shut_in", "beast": 50}, held_beast=50)], cands=cands,
                         beasts=[{"id": 51, "name": "Two", "kind": "forgotten beast", "cavern": True, "immune": True}])
        s["lures"]["held_beasts"] = [50]
        props, notes = LU["run"](s)
        assert [p.action["opening"] for p in props if p.rule == "lure_build"] == ["90,5,0"], (props, notes)
    finally:
        PL._archer_post = real


@test("breach: a recall that is refused is asked again until it is taken")
def _():
    g = BW["Game"]()
    foe = g.foe(1, 30)
    g.W.run(1300)
    assert (5, [1]) in g.orders()
    foe.pos.x = 300
    g.W.refuse = "busy"
    g.W.run(1700)
    n = g.orders().count((5, "clear"))
    assert n >= 2, g.orders()
    g.W.refuse = None
    g.W.run(2100)
    m = g.orders().count((5, "clear"))
    g.W.run(4000)
    assert g.orders().count((5, "clear")) == m == n + 1, g.orders()


@test("two beasts inside: a squad gets one order in a cycle, not one for each")
def _():
    import planner_beast_posture as PBP
    from planner import Memory, PLANNER_CONFIG
    FM = load("test_fb_fixmelee.py")
    s = FM["fort"](FM["FB"], 3)
    two = dict(FM["FB"], id=901, name="Second")
    squads = s["military"]["squads"]
    props, ordered = [], set()
    real, PBP.no_answer_stage = PBP.no_answer_stage, lambda *a, **k: ("all_out", "test")
    try:
        PBP.no_answer(s, Memory(), dict(PLANNER_CONFIG), {900: FM["FB"], 901: two}, [900, 901], squads, ordered, props, [])
    finally:
        PBP.no_answer_stage = real
    ids = [p.action["squad_id"] for p in props]
    assert ids and len(ids) == len(set(ids)), [p.action for p in props]


finish()
