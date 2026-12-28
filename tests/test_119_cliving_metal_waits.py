"""(0.119 cross-check living) What the metal level's wait held up that it must not.

    python tests/test_119_cliving_metal_waits.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402


def helpers(name: str) -> SimpleNamespace:
    """The other file's fort and helpers, without its tests."""
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    ns = {"__name__": name[:-3], "__file__": str(ROOT / "tests" / name)}
    exec(compile(src[:src.index("\n@test(")], name, "exec"), ns)
    return SimpleNamespace(**ns)


GW, Y = helpers("test_118v_gear_waits.py"), helpers("test_119_yearone_metal_later.py")
import planner_growth  # noqa: E402
import planner_type_first as F  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import _traits  # noqa: E402

C = Y.C


def with_(way, day=100, **change):
    s = Y.fort(day)
    s[way].update(change)
    return s


@test("no pick for a miner: one built into a trap or in a soldier's hands is none; an axe out of every walk is none; an unread list says nothing")
def _():
    for s in (with_("labor", picks=0, built_picks=2), with_("labor", picks=0, soldier_picks=1), with_("wood", axes={"all": 1, "far": 1})):
        assert not Y.look(Memory(), s)
    for s in (with_("wood", axes={"all": 2, "far": 1}), with_("wood", axes={"all": 0, "unread": True}), with_("wood", axes={})):
        assert Y.look(Memory(), s)


@test("a strange mood that wants a bar lets smelter and ore begin; one that wants wood doesn't")
def _():
    for item, held in (("BAR", False), ("WOOD", True)):
        s = Y.fort(100)
        s["moods"] = {"list": [{"unit_id": 1, "craft": True, "workshop": "Masons", "missing": [{"item": item, "quantity": 1}]}]}
        assert bool(Y.look(Memory(), s)) is held, item


@test("soldiers with no weapon let it begin off duty too; men who want crossbows, or with a weapon lying there, don't")
def _():
    def gear(**kw):
        s = Y.fort(100)
        s["military"]["gear"].update({"soldiers": 3, "on_duty": 0, "armed": 0, "spare": {"weapons": 0}, **kw})
        return Y.look(Memory(), s)
    assert not gear(weapon_gaps=3)
    assert gear(weapon_gaps=3, weapon_gaps_ranged=3) and gear(weapon_gaps=2, spare={"weapons": 2}) and gear(weapon_gaps=0)


@test("a Deep mine's own level: its mason's while the smelter waits, and then nothing, so that the other levels have their turn")
def _():
    basics, down = planner_growth.first_basics, F._nobody_down
    planner_growth.first_basics, F._nobody_down = (lambda *a, **k: True), (lambda s: True)
    try:
        m, s = Memory(), Y.fort(100)
        assert Y.look(m, s)

        def own(memory):
            r = F.level(s, _traits(s), C, memory, {}, [])
            return r and r[0]["shops"]
        assert own(m) == ["Masons"], own(m)
        s["buildings"]["workshops"]["Masons"] = 2
        assert own(m) is None, own(m)
        assert own(Memory()) == ["Smelter"]            # (nothing waits: as before)
    finally:
        planner_growth.first_basics, F._nobody_down = basics, down


@test("wooden shields for men whose leather is whole, and for men with bars but no forge")
def _():
    s = GW.bare()
    s["leather_gear"]["wanted"] = {}
    assert GW.made(s) == [("wooden_shield", 3)], GW.made(s)
    assert GW.made(GW.bare(why={"wrong material": 3})) == []            # (a batch lies there and the uniform won't take it: no second one)
    s = GW.bare()
    s["military"]["gear"]["bars"] = {"IRON": 90}
    assert GW.made(s) == [("wooden_shield", 3)], GW.made(s)


if __name__ == "__main__":
    raise SystemExit(finish())
