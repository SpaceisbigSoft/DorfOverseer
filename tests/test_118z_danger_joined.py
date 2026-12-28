"""(0.118z danger) Tonight's mends on alarms, gates and squads against each other: an attack out of a starved fort and the odds
of the whole army; the practice stacks lent and an army at the shut gates.

    python tests/test_118z_danger_joined.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import harness  # noqa: E402
_keep = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in vars(harness).items() if isinstance(v, (int, list, dict))}
with contextlib.redirect_stdout(io.StringIO()):
    import importlib
    W = importlib.import_module("test_118y_r-army_whole")
    import test_118y_skill_quiver as Q  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)

ALL, foes, strength, Fight, ids, DAY = W.ALL, W.foes, W.strength, W.Fight, W.ids, W.DAY


@test("no food, all go at 0.15x; the next look finds one meal in store: they are not called back half way, nor the last kept home")
def _():
    army = foes(160)
    w = 0.15 / strength(army)
    f = Fight().look(army, power=w, prep=W.dry)
    assert len(f.kills) >= 6, (f.kills, f.notes)
    late, out = ALL[-1], {i: ids(army[:50]) for i in ALL[:-1]}
    f.look(army, out=out, sent=[late], power=w)
    assert not f.back and set(f.kills) == {late}, (f.back, f.kills, f.notes)
    f.look(army, out={i: ids(army[:50]) for i in ALL}, sent=[], power=w)
    assert not f.back, f.notes
    f.look(army, out=out, sent=[late], power=w, after=DAY + 200)
    assert f.back and f.kills == {}, "a day after, with food in store: the odds count again"


@test("an army at the shut gates with the alarm down: no practice stack is lent; those in the caverns don't count")
def _():
    s, g = Q.winter()
    assert Q.sorts(s, g, Q.Memory())
    s["others_on_map"] = {"threats": [{"id": 9, "invader": True, "can_reach_dwarves": False, "layer": "upper_levels"}]}
    assert Q.sorts(s, g, Q.Memory()) == []
    s["others_on_map"] = {"threats": [{"id": 9, "invader": True, "layer": "Cavern1"}]}
    assert Q.sorts(s, g, Q.Memory())


if __name__ == "__main__":
    finish()
