"""(0.118h, lane mine) The Deep mine of 27 Dec had no field in two years: no soil in reach of its stair, and the field under
the sky taken off every ask. 12.4 drinks a head on day 151 of the second year, 0.4 on day 674 of the game.

    python tests/test_118h_mine_field.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from planner import Memory, _deep_surface_filter  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402
from planner_core_base import TICKS_PER_DAY, abs_tick  # noqa: E402
from planner_core_outcomes import _record_any_outcome  # noqa: E402
from planner_farms import _farm_rule  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
YEAR = ["spring", "summer", "autumn", "winter"]
WHY = ("no free soil or muddy floor near the dwarves; there is soil at elevation 38 to 42, but no safe spot for a farm level "
       "there (not soil (crops need soil) at x104 y211 z38)")
DEEP = {"surface": -100, "verticality": 120}


def mine(pop=22, drink=250, plots=(), sky=57):
    """The Deep mine's own numbers of autumn 251."""
    s = copy.deepcopy(BASE)
    s["_errors"] = {}
    s["dwarves"]["total"] = pop
    s["stocks"].update(drink=drink, prepared_meals=183)
    s["supplies"] = {**(s.get("supplies") or {}), "brewable_plants": 0, "brewable_growths": 0}
    s["projects"] = {"open": [], "max_open": 2, "done_total": 20}
    s["farms"] = {"plots": len(plots), "tiles": sum(p["tiles"] for p in plots), "season": "autumn", "plot_list": list(plots),
                  "plots_underground": sum(1 for p in plots if p["underground"]), "plots_surface": sum(1 for p in plots if not p["underground"]),
                  "crops": {"MUSHROOM_HELMET_PLUMP": {"brews": "plant", "seeds": 40, "seasons": YEAR, "underground": True},
                            "BARLEY": {"brews": "plant", "seeds": sky, "seasons": YEAR, "underground": False}}}
    return s


def refused(s, n=10, days_ago=1, outside=False):
    m = Memory()
    m.atlas = {"entrances": {"102,210,170": {"kind": "surface", "elevation": 41}}}
    from planner_retry_wait import note_fail
    m.farm_failure, m.farm_failure_tick = WHY, abs_tick(s) - days_ago * TICKS_PER_DAY
    for _ in range(n):
        note_fail(m, "farms", m.farm_failure_tick, 28 * TICKS_PER_DAY)
    if outside:
        m.ext["farm_sky"] = {"at": m.farm_failure_tick}
    return m


def ask(s, m, traits=DEEP, cfg=None):
    out = []
    _farm_rule(s, m, traits, s["dwarves"]["total"], {**PLANNER_CONFIG, **(cfg or {})}, out, [])
    out = _deep_surface_filter(s, traits, m, out, [])
    return out[0].action if out else None


def book(s, m, a, r):
    _record_any_outcome(a, r, s, m, abs_tick(s))


@test("no soil below: the Deep mine's field goes under the sky, and at once, though ten asks for the ground below were refused")
def _():
    s = mine()
    a = ask(s, refused(s))
    assert a and a.get("outside") is True and not a.get("underground") and a["max_elev"] == 40, a
    assert ask(s, refused(s, outside=True)) is None                   # the sky was looked at too: the wait holds
    assert ask(s, refused(s), cfg={"farm_sky_last_on": False}) is None   # as before


@test("before the ground was searched, and without seeds for the sky, the Deep mine still asks below alone")
def _():
    s = mine()
    m = Memory()
    m.atlas = {"entrances": {"102,210,170": {"kind": "surface", "elevation": 41}}}
    a = ask(s, m)
    assert a and "outside" not in a, a
    s = mine(sky=4)
    a = ask(s, refused(s, n=0, days_ago=40))
    assert a and "outside" not in a, a


@test("a fort with its field under the sky grows it with its numbers, any type; one with a field below is asked as before")
def _():
    up = {"id": 1, "tiles": 30, "underground": False, "sown": True, "crops": ["BARLEY"] * 4, "options": 4}
    for traits in (DEEP, {}):
        s = mine(pop=80, plots=[up])
        a = ask(s, refused(s), traits)
        assert a and a.get("outside") is True and not a.get("underground") and a["tiles"] >= 40, (traits, a)
        s = mine(pop=80, plots=[{**up, "underground": True}])
        a = ask(s, refused(s, n=0, days_ago=40), traits)
        assert a and "outside" not in a, (traits, a)


@test("the outcome: a refusal that saw the sky is kept, one of the ground below is not, a field laid clears it")
def _():
    s, m = mine(), Memory()
    no, a = {"ok": False, "error": WHY}, {"type": "farm_plots", "tiles": 30, "dig": True}
    book(s, m, a, no)
    assert m.farm_failure and "farm_sky" not in m.ext
    book(s, m, {**a, "outside": True}, no)
    assert m.ext["farm_sky"] == {"at": abs_tick(s)}
    book(s, m, {**a, "outside": True}, {"ok": True, "tiles": 30})
    assert "farm_sky" not in m.ext and not m.farm_failure


@test("lua, the real bridge: rock right under the grass: refused below, laid under the sky")
def _():
    need_lua()
    import embark_world as EW
    EW.MAPS = EW.MAPS + ("skin",)
    EW.ENGINE = EW.ENGINE.replace("function COL.brook_sand(", "function COL.skin(x, y) return {h = 60, soil = 0, top = trees(x, y, 13) and "
                                  "'tree' or 'grass'} end\nfunction COL.brook_sand(", 1)
    E = EW.Embark("skin")
    for _ in range(300):
        r = E.act("found_fort", wide=True)
        if not r.get("searching"):
            break
        E.W.tick(30)
    E.work()
    r = E.act("farm_plots", tiles=30, dig=True, max_elev=59)
    assert r.get("ok") is False, r
    r = E.act("farm_plots", tiles=30, dig=True, max_elev=59, outside=True)
    assert r.get("ok") is True and r["tiles"] >= 24, r


if __name__ == "__main__":
    finish()
