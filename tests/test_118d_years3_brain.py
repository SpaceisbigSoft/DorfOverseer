"""(0.118d, years3) The War-hold of 27 Dec (scn-20261227134355-2e6e): its soldiers' iron from the caravans while it has no forge, and
the mood that made a battle axe told as one that failed.

    python tests/test_118d_years3_brain.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner_trade_terms as T  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY as DAY  # noqa: E402
from features import f_health as FH  # noqa: E402

NONE = {"body": 0, "boots": 0, "gloves": 0, "helms": 0, "pants": 0, "shields": 0, "weapons": 0}


def hold(**gear):
    """Its counts on 1 Hematite 251, before the two caravans of that summer."""
    g = {"on_duty": 3, "armed": 3, "armored": 3, "helmed": 0, "shielded": 0, "forges": 0, "spare": dict(NONE), **gear}
    return {"stocks": {"prepared_meals": 118, "meat": 0, "fish": 0, "plants": 90, "drink": 330, "cloth": 15, "leather": 2, "seeds": 200,
                       "wood": 60, "thread": 5},
            "supplies": {"anvils": 1, "wood_reach": 50}, "dwarves": {"total": 19}, "buildings": {}, "military": {"gear": g}}


def keys(s, **cfg):
    m = SimpleNamespace(ext={"moods": {"wants": [{"kind": "leather", "n": 5}, {"kind": "BAR:METAL", "n": 3}, {"kind": "cut_gem", "n": 3}]}},
                        culture=None)
    return [(w["key"], w["count"]) for w in T.lacks(s, dict(PLANNER_CONFIG, **cfg), 19, {}, m)]


@test("no forge: three helms are asked for before the mood kit's cut gems; a forge, or a head covered: the old order")
def _():
    k = keys(hold())
    assert k[0] == ("HELM:METAL", 3) and k.index(("SMALLGEM", 3)) > 0, k[:5]
    assert [x[0] for x in k].count("HELM:METAL") == 1, k
    for s, cfg in ((hold(forges=1), {}), (hold(helmed=3), {}), (hold(spare=dict(NONE, helms=3)), {}), (hold(), {"trade_bare_first_on": False})):
        assert keys(s, **cfg)[0] == ("SKIN_TANNED", 5), (cfg, keys(s, **cfg)[:4])


@test("bare hands first, then heads, then bodies; no more than the first three men")
def _():
    k = keys(hold(on_duty=8, armed=1, armored=0))
    assert k[:3] == [("WEAPON:METAL", 2), ("HELM:METAL", 3), ("ARMOR:METAL", 3)], k[:5]


def look(rows, mine, book, now):
    return FH.mood_ends({"moods": {"list": rows}, "artifacts": {"counts": {"mine": mine}}}, book, now)


AXE = {"unit_id": 17275, "name": "Aban", "craft": True, "missing": [{"item": "BAR", "quantity": 2}], "workshop": "MetalsmithsForge", "mood": "Possessed"}


@test("the axe is there: done, though the last look still told two bars as missing; seen some days late too")
def _():
    book = {}
    look([AXE], 0, book, 0)
    look([AXE], 0, book, 5 * DAY)
    out = look([], 1, book, 6 * DAY)
    assert [(r["failed"], r["days"]) for r in out] == [(False, 6)], out
    book = {}
    look([AXE], 0, book, 0)
    assert look([], 0, book, 6 * DAY) == [] and look([], 0, book, 7 * DAY) == []
    out = look([], 1, book, 8 * DAY)
    assert [(r["failed"], r["days"]) for r in out] == [(False, 6)] and look([], 1, book, 9 * DAY) == [], out


@test("no artifact in three days: failed; mad: at once")
def _():
    book = {}
    look([AXE], 4, book, 0)
    assert look([], 4, book, 6 * DAY) == []
    out = look([], 4, book, 9 * DAY)
    assert out[0]["failed"] and out[0]["days"] == 6 and out[0]["missing"], out
    look([AXE], 4, book, 10 * DAY)
    assert look([{"unit_id": 17275, "craft": False, "mood": "Melancholy"}], 4, book, 11 * DAY)[0]["failed"]


@test("two caravans at the depot: each deal is written down to the one it was made with")
def _():
    import planner_trade_more as M
    m = SimpleNamespace(ext={}, culture=None)
    rows = [{"civ": "The Moral Wire", "state": "AtDepot", "id": 300}, {"civ": "The Stockade of Heat", "state": "AtDepot", "id": 286}]
    s = {"date": {"year": 251, "tick": 220000}, "trade": {"caravans": rows, "at_depot": 55, "trader": {"at_depot": True}}}
    M.note(s, m, PLANNER_CONFIG)
    for civ, bought in ((286, 813), (300, 104)):
        M.record({"type": "trade_deal", "civ": civ}, {"ok": True, "traded": True, "civ": civ, "buy_value": bought, "give_value": bought}, m, 0)
    M.note(dict(s, trade={"caravans": []}), m, PLANNER_CONFIG)
    assert {r["civ"]: r["bought"] for r in M.journal(s, m)} == {"The Moral Wire": 104, "The Stockade of Heat": 813}


if __name__ == "__main__":
    finish()
