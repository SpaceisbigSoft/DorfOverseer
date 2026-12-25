"""(0.112 4.9) A land without open water (brain/planner_dryland.py): F's first autumn, its pond and river taken away.

    python tests/test_112_ground_dryland.py
"""
from __future__ import annotations

import copy
import gzip
import json
import sys

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import planner_dryland as D  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402

F250 = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1071/f-y250-autumn.json.gz").read_bytes()))
CFG = dict(PLANNER_CONFIG)


def fort(dry=True, drink=5.0, pop=12, soldiers=0, salt=False, **cfg):
    s = copy.deepcopy(F250)
    s["dwarves"].update(total=pop, adults=pop)
    s["dwarves"]["needs_medical_care"] = 0
    s["society"]["parched"] = 0
    s["stocks"]["drink"] = int(drink * pop)
    s["buildings"]["other"].pop("Well", None)
    s["projects"].update(open=[], well_lids=[], cavern_wells=[])
    s["military"]["squads"] = [{"id": 1, "members": soldiers, "power": {"armed": soldiers}}] if soldiers else []
    w = s["water"]
    if dry:
        w["bodies"] = [b for b in w["bodies"] if b["kind"] == "cavern"]
        w.pop("river_seen", None)
        if salt:
            w["bodies"].append({"kind": "surface", "tiles": 30000, "salt_share": 100, "nearest": {"x": 1, "y": 1, "z": 170, "d": 20}})
    return s


def well(s, tried=True, cfg=CFG):
    m = Memory()
    m.cavern_shaft_stairs = m.well_floor_retried = True
    if tried:
        m.well_failure = "no open drop from a free floor inside the fort to clean water"
    ps, notes = plan(s, m, cfg)
    return next((p for p in ps if p.rule == "well"), None), notes


@test("dry land: only cavern, salt or iced water, and only once the survey has said so")
def _():
    assert "no open water" in D.dry_land(fort()) and "salt" in D.dry_land(fort(salt=True))
    assert not D.dry_land(fort(dry=False)), "a pond is water"
    for w in ({}, {"none": True}, {"error": "x"}, None, dict(fort()["water"], frozen_river=True)):
        assert not D.dry_land(dict(fort(), water=w)), w
    assert D.short(fort(), CFG) and not D.short(fort(drink=9), CFG)
    assert not D.short(fort(), dict(CFG, dryland_on=False))
    s = fort()
    s["stocks"].pop("drink")
    assert not D.short(s, CFG), "unread is not short"


@test("with 5 drinks a dwarf left and soldiers, the shaft to the cavern begins now; before, it waited for 3 a dwarf")
def _():
    s = fort(soldiers=5, pop=22)
    p, notes = well(s)
    assert p and p.action.get("cavern") and p.action.get("urgent"), (p and p.action, [n for n in notes if "well" in n])
    q, _n = well(s, cfg=dict(CFG, dryland_on=False))
    assert not (q and q.action.get("cavern")), q and q.action
    q, _n = well(fort(dry=False, soldiers=5, pop=22))
    assert not (q and q.action.get("cavern")), "a fort with a pond keeps the old patience"


@test("seven dwarves have no squad: the first cavern is opened without one only when dryland_small_on is on")
def _():
    s = fort(pop=7, drink=2)
    p, notes = well(s)
    assert not (p and p.action.get("cavern")) and any("armed soldier" in n for n in notes), notes[:5]
    on = dict(CFG, dryland_small_on=True)
    p, _n = well(s, cfg=on)
    assert p and p.action.get("cavern") and p.action.get("urgent"), p and p.action
    p, _n = well(fort(pop=12, drink=2), cfg=on)
    assert not (p and p.action.get("cavern")), "twelve can have a squad: they wait for it"
    never = copy.deepcopy(s)
    never["settings"]["open_caverns"] = "never"
    p, _n = well(never, cfg=on)
    assert not (p and p.action.get("cavern")), "the Rules tab's never holds"


@test("the land's lack is said while it is so")
def _():
    assert any("no open water on this land" in n for n in well(fort())[1])
    assert not any("open water on this land" in n for n in well(fort(dry=False))[1])


if __name__ == "__main__":
    finish()
