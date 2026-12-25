"""(0.111) The outside review's faults of the gates that were real, each with the case that failed before.

    python3 tests/test_111_gatekeep_review.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402
import test_110_first_game as FG  # noqa: E402
import test_110_defence_works as DW  # noqa: E402
import planner_gates as PG  # noqa: E402
import planner_killzone as KZ  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_gates_lockdown import main_gate, sortie_out  # noqa: E402

CFG = dict(PLANNER_CONFIG)


@test("a great danger that comes while the gates stand open for a sortie ends it (it is held off by nothing, so it was not seen)")
def _():
    s = FG.night(lambda s: s["entrances"].update(armed=False))
    assert sortie_out(s, CFG, Memory(), held_only=False)
    s["others_on_map"]["threats"].append({"id": 77, "name": "a titan", "great_danger": True, "can_reach_dwarves": True, "layer": "surface",
                                          "pos": {"x": 10, "y": 10, "z": 169}})
    assert sortie_out(s, CFG, Memory(), held_only=False) == []


@test("the main gate is one to the surface, though a cavern's opening lies nearer the stair on the map")
def _():
    m = Memory()
    m.atlas = {"plan": {"spine": {"x": 100, "y": 100}}}
    s = {"entrances": {"entrances": [{"id": 1, "kind": "cavern", "x": 101, "y": 100, "z": 10}, {"id": 2, "kind": "surface", "x": 110, "y": 100, "z": 100}]}}
    assert main_gate(s, m)["id"] == 2
    s["entrances"]["entrances"].pop()
    assert main_gate(s, m)["id"] == 1


def gate(**kw):
    return {"id": 1, "kind": "surface", "x": 50, "y": 50, "z": 100, "sealed": True,
            "equipment": [{"id": 5, "kind": "bridge", "lever_away": False, "levers": []}], **kw}


def levers(*lv, free=5):
    s = {"date": {"year": 250, "tick": 1000}, "others_on_map": {}, "map": {}, "military": {}, "orders": [],
         "entrances": {"free_levers": [{"id": 9 + i, "x": x, "y": 50, "z": 100} for i, x in enumerate(lv)], "free_mechanisms": free}}
    out: list = []
    PG._lever_rule(s, Memory(), CFG, [gate()], 1000, out)
    return [p.action["type"] for p in out]


@test("a free lever that stands at the gate itself: another is placed; one far enough is linked, and none is placed beside it")
def _():
    assert levers(52) == ["place_gate_lever"]
    assert levers(90) == ["link_lever"] and levers(52, 90) == ["link_lever"]
    assert levers() == ["place_gate_lever"]


@test("the kill zone's bridge: its link not asked for without two mechanisms (they are ordered once), nor again at once after a refusal")
def _():
    kz = {"entrances": [{"id": 1, "x": 50, "y": 50, "z": 100, "drawbridge": {"id": 5, "x": 50, "y": 50, "z": 100, "built": True, "linked": False}}]}
    s = {"date": {"year": 250, "tick": 1000}, "orders": [], "entrances": {"free_levers": [{"id": 9, "x": 90, "y": 50, "z": 100}], "free_mechanisms": 1}}

    def ask(m=None):
        out: list = []
        return KZ._link_rule(s, kz, out, m or Memory(), CFG), [p.action["type"] for p in out]
    assert ask() == (False, ["work_order"])
    s["entrances"]["free_mechanisms"] = 2
    assert ask() == (True, ["link_lever"])
    m = Memory()
    from planner_core import abs_tick
    m.gate_failure_ticks["lever:9>5"] = abs_tick(s) - 10
    assert ask(m) == (False, [])


@test("the refuge: raised with one of ours at its bridge whom the danger has overtaken; waited for while he is ahead, on its own level only")
def _():
    w = DW.World()
    t = w.lua.table_from

    def wants(foe, own, own_z=90):
        p = lambda x, z=90: t({"x": x, "y": 50, "z": z, "inside": True})  # noqa: E731
        r = w.W.WK.refuge_wants(t({"up": False, "in_use": True, "dangers": t([p(foe)]), "hiders": t([p(3), p(own, own_z)]), "bridge": p(20),
                                   "safe": t({"x1": 0, "x2": 10, "y1": 40, "y2": 60, "z": 90})}))
        return (r[0] if isinstance(r, tuple) else r) is True
    assert wants(30, 24) is False, "he is 4 from it, the danger 10"
    assert wants(23, 25) is True, "the danger 3, he 5"
    assert wants(30, 20, 91) is True, "one on the level above waits for nothing"


@test("a lever linked anew after its bridge was lost is written down: another work's step does not forget it")
def _():
    w = DW.line()
    b = next(b for b in w.W.bld.values() if b.n == "bridge")
    w.lua.execute("""local W = ...
        local kept = ''
        local function copy(t) if type(t) ~= 'table' then return t end local o = {} for k, v in pairs(t) do o[k] = copy(v) end return o end
        local D = copy(W.WK.GAME.load())
        W.WK.GAME.load = function() return copy(D) end
        W.WK.GAME.save = function(d) D = copy(d) end
        W.disk = function() return D end""", w.W)
    b.gone = True
    w.W.changed()
    w.row("line")
    w.step("line")
    w.W.work()
    w.step("line")
    w.W.work()
    w.row("line")
    assert next(iter(w.W.disk().works.values())).linked_seen is True


@test("a second way that took longer to dig than the retry days: the entrances are mapped again first, no third hole is dug")
def _():
    import planner_gates
    from planner_core import TICKS_PER_DAY
    s = {"date": {"year": 250, "tick": 200000}, "dwarves": {"total": 60}, "others_on_map": {}, "projects": {"open": []}, "registry": [], "map": {},
         "settings": {}, "entrances": {"scanned": True, "entrances": [{"id": 1, "kind": "surface", "x": 10, "y": 10, "z": 50}]}}
    from planner_core import abs_tick
    for days in (30, 90):
        m = Memory()
        m.second_way = {"ok": True, "project_id": 5, "tick": abs_tick(s) - days * TICKS_PER_DAY}
        out: list = []
        planner_gates._second_way_rule(s, m, CFG, {}, out, [], {})
        assert not out and m.rescan_entrances is True and m.second_way.get("rescanned"), (days, out)


@test("a gatehouse's bridge the AI raised, unbooked since: who stands before it is shut out by the AI's gate, not the player's")
def _():
    import test_1063_gate as TG
    E, G, F = TG.rig(up=True, hatch_shut=False, booked=False)
    rows = list(E.stranded_citizens().list.values())
    assert rows and rows[0].by_ai is True, [dict(r) for r in rows]
    E.GATES.mine = TG.t({})
    rows = list(E.stranded_citizens().list.values())
    assert not (rows and rows[0].by_ai), "the player's own stays the player's"


@test("a kill zone's channel whose dig mark was lost is ready for a step (the mark again); one marked still is waited for")
def _():
    import test_killzones as TK
    for marked, ready in ((True, None), (False, True)):
        lua, env, w = TK.world()
        TK.fort(lua, w)
        TK.entrance(lua, w)
        TK.entrance(lua, w, eid=2, x=5, y=3)
        TK.py(env.build_killzone(1, 2, "mixed", True, False))
        rec = env.records()[next(iter(TK.py(env.records())))]
        rec.stage = "channel"
        w.now[f"7,10,{TK.Z}"] = TK.T(lua, {"walk": True, "shape": "FLOOR", "designated": marked})
        assert TK.py(env.record_state(rec))["bridge"].get("step_ready") is ready, marked


if __name__ == "__main__":
    finish()
