"""(0.118, lane game8) The farm level of a new fort is placed before its first shops: on a hillside they took the only soil
under a roof (three of seven new forts of 26 Dec: first plots on day 41, 67 and 68).

    python tests/test_118_game8_farm_first.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import embark_world as EW  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402
from planner_newfields import farm_first  # noqa: E402

STYLE = {"hall": "cruciform", "arms": "cross", "motif": "ring", "orient": 0, "spacing": -60}
# the War-hold's own words of 26 Dec
WANT = {"near": 1.68, "water": 1.48, "soil": 0.8, "trees": 0.5, "rock": 0.7, "deep": 1.32, "ore": 0.66, "room": 0.7, "hill": 1.28, "hold": 2.16,
        "road": 0.0, "hide": 1.0, "fire": 0.6}
SHOPS = {"type": "start_project", "kind": "workshops", "shops": ["Still", "Kitchen", "Carpenters", "Masons", "Craftsdwarfs", "Butchers"], "urgent": True, "style": STYLE}
FARM = {"type": "farm_plots", "tiles": 41, "dig": True, "underground": True, "last": False, "style": STYLE}      # (0.120: no field down a hall)


def hill(rise):
    """A hillside, rock from one level on, whatever the ground over it: two levels of soil at its foot."""
    if "hill" not in EW.MAPS:
        EW.MAPS = EW.MAPS + ("hill",)
        EW.PLAIN = EW.ENGINE
    EW.ENGINE = EW.PLAIN.replace("function COL.brook_sand(", "function COL.hill(x, y) local h = 60 + math.floor(" + rise[0] + ") return {h = h, soil = math.max(0, h - "
                                 + str(rise[1]) + "), top = hyp(x, y, 30, 100) < 5 and 'pool' or trees(x, y, 13) and 'tree' or 'grass'} end\nfunction COL.brook_sand(", 1)
    E = EW.Embark("hill")
    for _ in range(300):
        r = E.act("found_fort", site={"want": WANT, "seed": 1, "share": [0, 6], "shallow": True})
        if not r.get("searching"):
            break
        E.W.tick(30)
    assert r.get("ok") and "hillside" in r["chosen"], r
    E.work()                                  # (the staircase is dug first, as in the game)
    return E


HILLS = (("math.max(-1, math.min(5, (x + 143 - y - 160) / 9))", 58), ("math.max(-2, math.min(6, (x + 143 - y - 150) / 7))", 57))


def act(E, a):
    return E.act(a["type"], **{k: v for k, v in a.items() if k != "type"})


@test("lua, the real bridge on two hillsides: shops first, the farm has no place; the farm first: both have, the shops deeper")
def _():
    need_lua()
    for rise in HILLS:
        E = hill(rise)
        assert act(E, SHOPS)["ok"]
        r = act(E, FARM)
        assert not r["ok"] and ("no farm level" in r["error"] or "no safe spot" in r["error"]), r
        E = hill(rise)
        r, w = act(E, FARM), act(E, SHOPS)
        assert r["ok"] and r["level"]["ok"] and w["ok"] and w["elevation"] < r["level"]["elevation"], (r, w)
        assert not E.danger() and not E.errors, (E.danger()[:3], E.errors)


def _of(pr, cfg=None, dig=True, errors=()):
    ps = [Proposal("new_pasture", {"type": "make_pasture"}, "", 3), Proposal("build", dict(SHOPS), "", 1),
          Proposal("quarry", {"type": "quarry"}, "", 2), Proposal("farms", {**FARM, "dig": dig}, "", 2)]
    farm_first({"projects": pr, "_errors": dict.fromkeys(errors, "x")}, {**PLANNER_CONFIG, **(cfg or {})}, ps)
    return [p.rule for p in sorted(ps, key=lambda p: p.priority)], [p.rule for p in ps]


@test("the brain: a fort's first levels alone; switched off, a level open or finished, plots without a level, no word on the levels: as before")
def _():
    new = {"open": [], "done_total": 0}
    assert _of(new) == (["farms", "build", "quarry", "new_pasture"], ["new_pasture", "farms", "build", "quarry"])
    old = ["build", "quarry", "farms", "new_pasture"]
    for pr, kw in ((new, {"cfg": {"farm_first_on": False}}), ({"open": [{"id": 1}], "done_total": 0}, {}), ({"open": [], "done_total": 3}, {}),
                   ({"open": []}, {}), (new, {"dig": False}), (new, {"errors": ("projects",)})):
        assert _of(pr, **kw)[0] == old, (pr, kw)


if __name__ == "__main__":
    finish()
