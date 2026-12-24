"""(0.109 s3) No feeder links: a workshop takes the nearest material by itself
and a link only forbids it every other pile, so the AI links no feeder and
takes its old links off (feeder_links_on, ai-pile-links LINKS_ON); and the
hauling report names its longest waiting job.

    python tests/test_109_s3_feeders.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import test_b6_floorpiles as B6  # noqa: E402
import test_r41_hauling as H  # noqa: E402
import planner_piles as PP  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402

# the pile_links sections of four forts of the 5 Dec 2026 run (0.105.150)
REAL = json.loads((ROOT / "tests" / "fixtures" / "f109" / "feeders_5dec.json").read_text(encoding="utf-8"))


def links(section, on=False):
    props = []
    PP._feeder_links(section, dict(PLANNER_CONFIG, feeder_links_on=on), props)
    return [p.action for p in props if p.rule == "feeder_link"]


@test("real forts: the AI's standing links come off one by one, then nothing: no feeder is linked again")
def _():
    assert PLANNER_CONFIG["feeder_links_on"] is False
    for name, n in (("A 251 summer", 4), ("B 252 autumn", 3), ("F 251 winter", 4), ("C 255 spring", 0)):
        sec = json.loads(json.dumps(REAL[name]["pile_links"]))
        off = 0
        while True:
            a = links(sec)
            if not a:
                break
            assert len(a) == 1 and a[0].get("unlink") is True, (name, a)
            row = next(r for r in sec["feeders"] if r["pile_id"] == a[0]["pile_id"])
            assert row["linked"], (name, row)
            row["linked"] = False                       # (no `unlinked` mark: still never linked)
            off += 1
            assert off <= n, name
        assert off == n, (name, off)


@test("a starved shop (work waits, its one pile empty) is unlinked first")
def _():
    row = {"kind": "Masons", "linked": True, "used": 9, "jobs": 1}
    a = links({"feeders": [dict(row, pile_id=1), dict(row, pile_id=2, used=0)]})
    assert a == [{"type": "feeder_link", "pile_id": 2, "unlink": True}], a


@test("the switch on: as before (a full feeder linked, a working one's link left)")
def _():
    row = {"pile_id": 1, "kind": "Masons", "linked": False, "used": 9, "jobs": 0}
    assert links({"feeders": [row]}, on=True) == [{"type": "feeder_link", "pile_id": 1}]
    assert links({"feeders": [row]}) == []
    assert links({"feeders": [dict(row, linked=True)]}, on=True) == []


@test("a finished floor's pile is booked as its shop's feeder and not linked (LINKS_ON false); true: linked")
def _():
    for on, want in ((False, (1, 0)), (True, (1, 1))):
        B6._reset()
        B6.TB.W.reset()
        env, w, pile, shop, p = B6.real_links("Masons", "stone", links_on=on)     # False: the module's own value
        assert B6.B.floor_book_piles(p) == want, on
        assert len(B6.py(env.registry())["feeders"]) == 1
        assert (B6.py(w.list(shop.profile.links.take_from_pile)) or []) == ([pile.id] if on else []), on


@test("hauling report: the longest waiting haul named (job, item, days)")
def _():
    lua, env, w = H.world()
    H.fort(lua, w)
    w.job(H.T(lua, {"item": {"id": 501, "kind": "TOOL"}}))
    assert H.py(env.report())["backlog"].get("oldest") is None        # nothing waits a day yet
    env.df["global"].cur_year_tick = 3 * H.DAY
    w.job(H.T(lua, {"item": {"id": 502, "kind": "BOULDER"}}))
    o = H.py(env.report())["backlog"]["oldest"]
    assert (o["item"], o["item_id"], o["days"]) == ("TOOL", 501, 3) and o["job"], o


if __name__ == "__main__":
    finish()
