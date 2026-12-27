"""(0.118g) What the ninth game and the night after could not tell of a fight: who died from where, and a squad sent and done between two
looks of the bench (beast_inside: squad 206 ordered at 01:41:07, the beast dead at 01:41:10: "no squad was ever seen with an order").

    python tests/test_118g_fight_told.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import finish, test  # noqa: E402


def names_of(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod, real = importlib.util.module_from_spec(spec), harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


@test("the observer: where a dead one was at the alarm and at the last look; when each gate was read shut; squads sent at the enemy, as seen in the game")
def _():
    g = names_of("test_110_gauntlet_lua").Game()
    foe = g.W.unit(950, 80)
    g.W.rows = g.to([{"id": 1, "kind": "surface", "shut": False}, {"id": 2, "kind": "cavern", "shut": False}])
    g.W.outside_from = 13
    g.lua.eval("function(W) W.T.ordered = function(ids) return W.sent or {} end end")(g.W)
    g.W.start(g.to([950]))
    g.W.run(20)
    g.W.alarm = True
    g.W.run(60)
    man = g.men[4]                      # (x 14: outside)
    man.pos.x = 12
    g.W.rows[1].shut = True
    g.W.sent = g.to([950, 950])
    g.W.run(60)
    g.W.sent = g.to([])
    g.lua.eval("function(W, u) W.How.reqscript('exterminate').killUnit(u, 0) end")(g.W, man)
    g.W.run(60)
    h = g.how()
    assert h.get("error") is None, h
    assert h["sent"]["most"] == 2 and h["gates"][0]["id"] == 1 and len(h["gates"]) == 1, h
    assert foe is not None and len(h["lost"]) == 1, h
    lost = h["lost"][0]
    assert lost["id"] == man.id and lost["alarm"]["x"] == 14 and lost["alarm"]["out"] is True and lost["last"]["x"] == 12 and not lost["last"].get("out"), lost
    import scenario_gauntlet as SG
    assert f"{man.id} dead after" in SG.how_words(h) and "at the alarm outside x14" in SG.how_words(h)


@test("beast_inside: a squad sent between two looks of the bench is a wave; none in the game's own count either: void still")
def _():
    import scenario_beast as SB
    from types import SimpleNamespace

    def track():
        return SimpleNamespace(staged=[900], day=lambda: 1.5, note=lambda *_a, **_k: None)
    tr = track()
    SB._note_waves(tr, {"ordered": [], "how": {"sent": {"after": 1900, "most": 1}}})
    assert SB.waved(tr) is None
    tr = track()
    SB._note_waves(tr, {"ordered": [], "how": {}})
    assert SB.waved(tr)[0] == "void"


if __name__ == "__main__":
    finish()
