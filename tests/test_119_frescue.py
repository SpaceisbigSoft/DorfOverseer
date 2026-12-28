"""(0.119 round2 rescue) The armies game of 28 Dec: how the first goblins came in by the wagon road's gate.

- battle 4: the gate opened for one messenger 135 tiles out with the army 60 tiles off; a goblin was in 879 ticks later;
- battle 5: the road's mouth (x137 y123 z165) lies at the foot of a hill. Goblins on it (x136 y136 z171, tick 148894) were
  more than three levels up, so "nowhere" to the watcher; this gate and the hatch beside it shut at tick 150901 only, five
  ticks before one stood in the mouth.

    python3 tests/test_119_frescue.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()

import test_r33_fix_gates as F  # noqa: E402


def lua_rig():
    ns = {"__file__": str(ROOT / "tests" / "test_r32_gatesplit.py"), "__name__": "rig"}
    src = (ROOT / "tests" / "test_r32_gatesplit.py").read_text(encoding="utf-8")
    exec(compile(src[:src.index("\ndef lst")], "r32rig", "exec"), ns)
    return ns


R = lua_rig()
LUA, K = R["LUA"], R["K"]
t = LUA.table_from


def ground(E, rock):
    E.dfhack.maps.getTileFlags = LUA.eval("function(r) return function() return {subterranean = r, feature_global = false} end end")(rock)


@test("a goblin up the hill beside the road's mouth is 13 tiles off; under rock, or for a cavern's gate, nowhere as before")
def _():
    E, _G = R["rig"]()
    road = {"id": 1, "kind": "surface", "outs": t({K(137, 123, 165): True}), "equipment": t({}), "outer": t({})}
    hill = t({"x": 136, "y": 136, "z": 171})
    ground(E, False)
    assert E.distance_to(t(road), hill) == 13, E.distance_to(t(road), hill)
    assert E.distance_to(t(road), t({"x": 137, "y": 123, "z": 185})) == 20, "levels count as tiles"
    assert E.distance_to(t(road), t({"x": 137, "y": 133, "z": 168})) == 10, "within three levels as before"
    assert E.distance_to(t(dict(road, kind="cavern")), hill) == float("inf")
    ground(E, True)
    assert E.distance_to(t(road), hill) == float("inf")


@test("the watcher's look shuts the gate while he is still up there")
def _():
    def look(rock):
        E, G = R["rig"]()
        ground(E, rock)
        G.units[1] = t({"id": 20194, "danger": True, "flags1": t({"caged": False, "chained": False}),
                        "pos": t({"x": 107, "y": 162, "z": 177})})        # (as far from this rig's hatch as he was from the mouth)
        E.GATES.armed = True
        E.check()
        return bool(G.blds[7].door_flags.closed)
    assert look(False) is True
    assert look(True) is False


def battle4(row, army=98, gate_danger=60):
    s = F.stranded_state({"invader": True, "pos": {"x": 86, "y": 172, "z": 169}})
    one = s["others_on_map"]["threats"][0]
    s["others_on_map"]["threats"] = [dict(one, id=20000 + i, name="Goblin Pikeman") for i in range(army)]
    e = {"id": 1, "kind": "surface", "x": 137, "y": 123, "z": 165}
    s["entrances"]["entrances"] = [dict(s["entrances"]["entrances"][0], **e)]
    base = s["entrances"]["stranded"][0]
    s["entrances"]["stranded"] = [dict(base, id=17400 + i, entrance=e, out_ticks=315, out_days=0, danger_near=140,
                                       gate_danger=gate_danger, z=161, **r) for i, r in enumerate(row)]
    return F.opens(s)


FAR, NEAR = {"x": 186, "y": 1}, {"x": 150, "y": 110}


@test("the messenger 122 tiles from the gate, 98 enemies on the map: no gate opened, and said")
def _():
    got, notes = battle4([FAR])
    assert got == [] and any("opens no gate for them" in n for n in notes), (got, notes)


@test("one near the gate is let in as before, with or without the far one; so is the far one with no army, or an army far away")
def _():
    assert battle4([NEAR])[0] == ["open_entrance"]
    got, notes = battle4([FAR, NEAR])
    assert got == ["open_entrance"] and any("opens no gate for them" in n for n in notes), (got, notes)
    assert battle4([FAR], army=2)[0] == ["open_entrance"]
    assert battle4([{"x": 197, "y": 123}], gate_danger=150)[0] == ["open_entrance"], "60 tiles out, the army 150 off"
    assert battle4([{"x": 197, "y": 123}], gate_danger=110)[0] == []


if __name__ == "__main__":
    finish()
