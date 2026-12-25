"""(0.111 5.8) Fort A as its copy read on 25 Dec, handed over by 0.109.3: hatch linked and shut, the drawbridge placed and never begun
(stage 0), its steps given up "over 15 days", the only tile that touches the stair a dead end. 0.110's own files bring it to the end.

    python tests/test_111_cavern_given_up.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
from test_110_caverns_open import DAY, READY, SITE, Fort  # noqa: E402


def fort_a(given_up_days=2):
    """0.109.3's way (the switch off is its code) until its drawbridge was given up; then the update."""
    f = Fort(open_on=False, lag=0)
    f.play(200, lambda w: w["state"] == "hatch")
    p = f.W.site[SITE].plan
    f.tiles[p.top.x + 1, p.top.y, 12] = f.lua.table_from({"shape": "FLOOR", "material": "STONE"})
    assert f.play(250, lambda w: w["state"] == "bridge_given_up") is not None, (f.report(), f.log[-9:])
    f.W.now += given_up_days * DAY
    w = f.report()
    assert "over 15 days" in w["bridge_given_up"]["why"] and w["gate"] == "closed" and w["joined"], w
    br = f.bld((p.tunnel[1].x, p.tunnel[1].y, p.tunnel[1].z))
    assert br is not None and not br.built, "the bridge stands placed, not begun"
    f.W.mods["ai-cavern-ways"].set_switches(f.lua.table_from({"open": True}), False)
    f.cfg["caverns_open_on"] = True
    return f


@test("A: given up by an older version, days or months ago: tried again within a week, the gate opened for the bridge's builders, and "
      "the way stands on its drawbridge")
def _():
    for days in (2, 40):
        f = fort_a(days)
        at = f.W.now
        n = f.play(150, READY)
        w = f.report()
        assert n is not None and w["guard"] == "bridge" and w["breached"] and not w.get("bridge_given_up"), (days, w, f.log[-12:])
        assert f.count("open_for_bridge") >= 1, f.log
        first = next(d for d, _s, r in f.log if r == "open_for_bridge")
        assert first - at // DAY <= 8, (first, at // DAY)


@test("A with a beast below and the caverns sealed: the bridge is built all the same, only the last tile waits")
def _():
    f = fort_a()
    f.W.sealed = f.lua.table_from({"all caverns": f.lua.table_from({"ids": f.lua.table_from([])})})
    s = {"threats": {"sealed": {"all caverns": {"days": 9}}}}
    assert f.play(150, lambda w: w["state"] == "breach" and w["gate"] == "closed" and w["bridge_linked"], **s) is not None, (f.report(), f.log[-9:])
    f.play(30, **s)
    assert f.report()["breached"] is False


if __name__ == "__main__":
    finish()
