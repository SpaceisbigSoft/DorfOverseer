"""(0.118u) What two outside readers of the people's joined lanes found and that held.

    python tests/test_118u_people_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_mood_help as MH  # noqa: E402
import planner_moods as PM  # noqa: E402
from effects import health_wounded as EW  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from test_1091_gearout import stage  # noqa: E402
from test_118_moods_round2 import fort  # noqa: E402
from test_118p2_trade_feel import bridge  # noqa: E402
from test_118q_wounded_fate import BLED, SHOT, _rep  # noqa: E402


@test("a forbidden cloth the bridge can't let go is no cloth: the hospital sets out its own for the mood")
def _():
    s, m = fort(), Memory()
    x = {"item": "CLOTH", "quantity": 1, "flags": ["plant"], "avail": {"forbidden": 1, "forbidden_reach": 1, "hospital": 2}}
    s["moods"]["list"] = [{"unit_id": 7, "craft": True, "missing": [x], "workshop": "Clothiers"}]
    s["locations"] = {"count": {"HOSPITAL": 1}}

    def asked():
        out = []
        PM.mood_hospital_rule(s, m, CFG, out, [])
        return [p.action for p in out]
    assert not asked(), "it is freed first"
    m.mood_help = {"free_none": {"7": MH.free_items_sig([x])}}
    assert [a.get("cloth") for a in asked()] == [1], asked()


@test("a wounded dwarf beside a corridor one tile wide of the shelter, off his own row and column's step, may be fetched")
def _():
    for tiles in ("for x = 60, 94 do SHELTER.tiles[x .. ',2'] = true end", "for y = 2, 20 do SHELTER.tiles['94,' .. y] = true end"):
        L, g = stage()
        g.ALERT = 1
        L.execute("WOUNDED.x = 95 SHELTER.tiles = {} " + tiles)
        n = g.tiles()
        g.RES.look()
        assert g.tiles() > n, tiles


@test("died for want of care: not one shot 30 hours after his wound, but one who bled 30 hours with the last look at 20")
def _():
    late = {q["name"]: q["read"] for q in EW.MEASURES}["died for want of care (the last 30 lost)"]
    assert late(_rep([dict(SHOT, hours=30, lived=31)])) == 0
    assert late(_rep([dict(BLED, hours=20, lived=30)])) == 1
    assert late(_rep()) == 0 and late({}) is None


@test("two jobs for one dwarf: carried in counts, the drink beside it doesn't hide it; one of the order's own dead is no success")
def _():
    both = {"units": [{"id": 1, "what": "carry"}, {"id": 1, "what": "water", "thirst": 30000}]}
    after = _rep(beds=[1])
    after["thirst"] = {"list": [{"id": 1, "timer": 32000}]}
    assert EW._fetched(_rep(ids=[1]), after, {}, both) is True
    two = {"units": [{"id": 1, "what": "carry"}, {"id": 2, "what": "care"}]}
    assert EW._fetched(_rep(ids=[1]), _rep([dict(BLED, id=2)], beds=[1]), {}, two) is False


@test("of two caravans in one year the later one is the last, read backwards too; the first year read stays the same")
def _():
    env, h = bridge()
    h.visit(1, 257, 300, 9000, 5000, -1)
    h.visit(2, 257, 300, 10000, 11500, -1)
    r = h.report()
    assert (r.civs["300"].last["from"], r.civs["300"].last.to, r.since) == (10000, 11500, 249)
    env.df["global"].cur_year = 259                      # the new year, some days before the fort's own
    assert h.report().since == 249
    h.visit(3, 257, 300, 700, 800, -1)
    assert h.report().civs["300"].last["from"] == 700


if __name__ == "__main__":
    sys.exit(finish())
