"""(0.118, whole-gates) Gates, lockdown and shelter read whole by Codex and Gemini: what held.

    python tests/test_118_gates_whole.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

need_lua()


def head(name, *cuts):
    """The rig of another test file: its text up to the first of `cuts`, run."""
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    ns: dict = {"__name__": "rig", "__file__": str(ROOT / "tests" / name)}
    exec(compile(src[:src.index(cuts[0])], name, "exec"), ns)
    return ns


G0 = head("test_gates.py", '\n@test("finds every opening')
B0 = head("test_item2_gate_near_bridge.py", "\n@test(")
S0 = head("test_h5_shelter_plan.py", '\n@test("pure: keys round-trip')
S1 = (ROOT / "tests" / "test_h5_shelter_plan.py").read_text(encoding="utf-8")
exec(compile(S1[S1.index('FAKE = r"""'):S1.index('\n@test("report: nothing dangerous')], "fake", "exec"), S0)
exec(compile(S1[S1.index("def cand("):S1.index('\n@test("choose: the level the threat')], "cand", "exec"), S0)
LUA, M, W = G0["LUA"], G0["M"], G0["W"]
KEY = LUA.eval("function(x, y, z) return (z * 4096 + y) * 4096 + x end")
T, PS, cand, splan, state, run = (S0[k] for k in ("T", "PS", "cand", "splan", "state", "run"))


# --- gates ----------------------------------------------------------------------------------

@test("a door moved in behind its opening: whoever stands in the tunnel before it is outside")
def _():
    door = {"id": 1, "kind": "door", "x1": 8, "y1": 2, "x2": 8, "y2": 2, "z": 0}
    G0["setup"](buildings=[door])
    starts = LUA.table_from({1: LUA.table_from({"x": 20, "y": 8, "z": 0})})
    es, inside, _n = M.find_entrances(starts, W.buildings)
    a = next(e for e in es.values() if e.y == 2 and e.kind == "surface")
    assert a.sealed and inside[KEY(6, 2, 0)]
    assert a.porch is not None and a.porch[KEY(6, 2, 0)] and not a.porch[KEY(9, 2, 0)] and not a.porch[KEY(8, 2, 0)]
    # the door in the opening itself: nothing before it
    G0["setup"](buildings=[dict(door, x1=4, x2=4)])
    es, _i, _n = M.find_entrances(starts, W.buildings)
    a = next(e for e in es.values() if e.y == 2 and e.kind == "surface")
    assert a.sealed and a.porch is None


@test("the 12 tiles count from a gatehouse's outer bridge too")
def _():
    e = LUA.table_from({"outs": LUA.table_from({KEY(20, 5, 1): True}),
                        "outer": LUA.table_from({1: LUA.table_from({"id": 9, "x1": 14, "x2": 15, "y1": 4, "y2": 6, "z": 1})})})
    assert M.distance_to(e, LUA.table_from({"x": 4, "y": 5, "z": 1})) == 10
    assert M.distance_to(e, LUA.table_from({"x": 30, "y": 5, "z": 1})) == 10


@test("two entrances by one outer bridge: a scan leaves each its own lockdown")
def _():
    def ent(i, hatch):
        return LUA.table_from({"id": i, "x": i, "y": 0, "z": 0, "equipment": LUA.table_from({1: LUA.table_from({"id": hatch})}),
                               "outer": LUA.table_from({1: LUA.table_from({"id": 50})})})
    old = LUA.table_from({1: ent(1, 11), 2: ent(2, 12)})
    out = M.carry_ids(old, LUA.table_from({1: ent(1, 11), 2: ent(2, 12)}))
    assert (out[1], out[2]) == (1, 2), dict(out)
    out = M.carry_ids(old, LUA.table_from({1: ent(1, 12), 2: ent(2, 11)}))      # numbered anew
    assert (out[1], out[2]) == (2, 1), dict(out)


@test("two halves of the fort that meet only on the tile to be walled: refused")
def _():
    rows = ["oooooooooooooooooooo", "..........#.........", "..........#.........", "####################"]
    rows[1] = "...................."
    lvl = LUA.table()
    for y, r in enumerate(rows):
        lvl[y] = r
    W.map = LUA.table()
    W.map[0] = lvl
    M.cache, M.edge_cache = LUA.table(), LUA.table()
    seeds = LUA.table_from({1: LUA.table_from({1: LUA.table_from({"x": 9, "y": 1, "z": 0}),
                                              2: LUA.table_from({"x": 11, "y": 1, "z": 0})})})
    shut = LUA.table_from({**{KEY(x, 0, 0): True for x in range(20)}, KEY(10, 1, 0): True})
    M.gate_far_things = LUA.eval("function() return {citizens = {{x = 15, y = 2, z = 0}}, boxes = {}} end")
    why = M.fort_side_check(seeds, shut, LUA.table(), None, None)
    assert why and "cut off" in why, why


@test("the watcher fails: a bridge held by one of ours on it is asked again, and said as waiting")
def _():
    E, G = B0["bridge_rig"]()
    t = B0["LUA"].table_from
    G.units[1] = B0["unit"](G, 100, 149, 171, own=False, danger=True) or G.units[1]
    E.GATES.entrances[1].outer = t({})
    E.bridge_hold = B0["LUA"].eval("function() return true, 'own on it' end")
    r = E.close_threatened_gates(False)
    assert not r.ok and r.waiting and not G.blds[9].gate_flags.raised, dict(r)
    E.bridge_hold = B0["LUA"].eval("function() return false end")
    r = E.close_threatened_gates(False)
    assert r.ok and r.closed == 1 and G.blds[9].gate_flags.raised, dict(r)
    # a pull that went off is not sent again at once (a second one would undo it)
    G.blds[9].gate_flags.raised = False
    n = len(list(G.pulled.values()))
    r = E.close_threatened_gates(False)
    assert not r.ok and len(list(G.pulled.values())) == n, dict(r)


@test("a second gate opened: those called to the first stay called; a scan keeps them")
def _():
    E, G = B0["bridge_rig"]()
    E.df["global"].plotinfo.alerts = B0["LUA"].table_from({"civ_alert_idx": 1})
    E.reqscript = B0["LUA"].eval("function() return {refresh_shelter = function() return {refreshed = true} end} end")
    E.call_in(B0["LUA"].table_from([1]))
    E.call_in(B0["LUA"].table_from([2]))
    assert E.GATES.let_in[1] and E.GATES.let_in[2]
    E.GATES.let_in[1] = 5                                   # long over
    E.call_in(B0["LUA"].table_from([3]))
    assert not E.GATES.let_in[1] and E.GATES.let_in[2]
    assert "let_in" in list(E.RESCAN_KEEP.values())


@test("a lockdown of the save and no scan that comes through: opened once all is clear")
def _():
    import planner_gates as PG
    from planner import Memory, PLANNER_CONFIG
    real, clear = PG.all_clear, [True]
    PG.all_clear = lambda *_a: (clear[0], "")
    try:
        def ask(reach=False, **ent):
            props: list = []
            PG._gate_rules({"date": {"year": 250, "tick": 10}, "entrances": {"scanned": False, "armed": True, "saved_closed": 1, **ent}},
                           Memory(), dict(PLANNER_CONFIG), {"gate_lever": True}, reach, props, [], {})
            return [p.action["type"] for p in props]
        assert ask() == ["scan_entrances", "open_gates"], ask()
        assert ask(armed=False) == ["scan_entrances", "open_gates"]          # one bridge was still up
        assert ask(reach=True) == ["scan_entrances"] and ask(saved_closed=None) == ["scan_entrances"]
        clear[0] = False
        assert ask() == ["scan_entrances"]
    finally:
        PG.all_clear = real


# --- the shelter ------------------------------------------------------------------------------

INSIDE = {"id": 7, "name": "Titan", "great": True, "inside": True, "x": 9, "y": 20, "z": 150}


@test("a flight goes only to a level farther from the danger than the shelter it leaves")
def _():
    sp = splan([cand(150, 18, wells=1), cand(160, 12, wells=1)], dangers=[dict(INSIDE, to_shelter=18)], current=[150])
    p, n = run(state(sp, alert=True))
    assert not p and any("farther" in x and "stay where they are" in x for x in n), ([x.action for x in p], n)
    sp = splan([cand(150, 18, wells=1), cand(160, 40, wells=1)], dangers=[dict(INSIDE, to_shelter=18)], current=[150])
    p, _n = run(state(sp, alert=True))
    assert p and p[0].action["levels"] == [160]


@test("a forgotten beast on one of the shelter's levels and nowhere else to go: that level is left")
def _():
    real = PS._line_levels
    PS._line_levels = lambda s, near=True: {149, 150, 151} if near else {150}
    try:
        def go(drink):
            sp = splan([cand(149, 9, drink=drink), cand(150, 0, drink=100)], dangers=[dict(INSIDE, to_shelter=0)], current=[149, 150])
            return run(state(sp, alert=True))
        p, n = go(100)
        assert [x.action.get("levels") for x in p] == [[149]], n
        p, n = go(0)
        assert not p and any("hold too little" in x for x in n), n
    finally:
        PS._line_levels = real


@test("a walk cut short, or a level most can't reach, is not the safest of all")
def _():
    cfg = S0["CFG"]
    good = cand(160, 45, wells=1)
    assert PS.choose_shelter(splan([dict(cand(150, None, wells=1), capped=True), good]), cfg, citizens=20)["main"] == 160
    assert PS.choose_shelter(splan([dict(cand(150, None, wells=1, reached=1), civ_unreached=19), good]), cfg, citizens=20)["main"] == 160
    lone = PS.choose_shelter(splan([dict(cand(150, None, wells=1, reached=1), civ_unreached=19)]), cfg, citizens=20)
    assert lone and lone["main"] == 150                    # nothing better: as before


@test("a plan walked while nobody was inside is walked again the moment somebody is")
def _():
    lua, env, w = S0["fake"]()
    S0["civ"](lua, w, 3, 3, 98)
    u = S0["titan"](lua, w, 0, 1, 100)
    r = S0["py"](env.report())
    assert r["danger"] is True and not r.get("any_inside") and r["intruders_walked"] == 0
    u.pos = T(lua, {"x": 5, "y": 5, "z": 99})
    r = S0["py"](env.report())
    assert r.get("any_inside") and r["intruders_walked"] == 1, r["intruders_walked"]


@test("a breaker behind a cavern hatch can come, though every surface gate is a drawbridge")
def _():
    lua, env, w = S0["fake"]()
    S0["civ"](lua, w, 3, 3, 98)
    u = S0["titan"](lua, w, 5, 5, 97)
    lua.execute("""local e = ...
        e.destroyer_of = function() return true end
        e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        e.dfhack.maps = {getTileFlags = function(x, y, z) return {hidden = false, outside = false, feature_global = z == 97} end,
                         getWalkableGroup = function(p) return p.z == 97 and 9 or 5 end}""", env)

    def ents(kind):
        return T(lua, [{"id": 1, "kind": "surface", "x": 1, "y": 1, "z": 100},
                       {"id": 2, "kind": kind, "x": 5, "y": 5, "z": 97, "door_only": kind == "cavern"}])
    assert len(list(env.dangers(None, ents("cavern"))[0].values())) == 1
    assert len(list(env.dangers(None, ents("surface"))[0].values())) == 0
    assert u.id == 900


finish()
