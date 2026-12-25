"""(0.112 4.8) What the brain read under a name the bridge never wrote (found by tests/test_112_bridge_both_sides.py).

    python tests/test_112_bridge_reads.py
"""

from __future__ import annotations

import sys

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
from planner_config import PLANNER_CONFIG as CFG  # noqa: E402


@test("bones are in `needs`: the ruler's market and arms stances use them")
def _():
    import ruler_stance as R
    s = {"buildings": {"workshops": {"Craftsdwarfs": 1}}, "stocks": {"wood": 0, "boulders": 0}, "needs": {"bones": 40}, "supplies": {},
         "stone_use": {}, "military": {"gear": {"bolts": 10}, "squads": [{"id": 1, "members": 10, "uniform": "crossbow"}]}}
    makers = [f for n, f in vars(R).items() if n in ("_market", "_trade", "_craft", "_sell", "_arm") and callable(f)]
    assert "bone_bolts" in [x[0] for f in makers if f.__name__ == "_arm" for x in f(s, 60)]


@test("a siege is `disposal.siege`: nothing is given up as stuck in one")
def _():
    import fresh_start
    why, threat = fresh_start.calm_verdict({"others_on_map": {"threats": []}, "disposal": {"siege": True}})
    assert "a siege" in why and threat is True, (why, threat)
    import thinking
    assert "under siege" in str([v for n, v in _danger(thinking, {"others_on_map": {"threats": []}, "disposal": {"siege": True}})])


def _danger(mod, s):
    out = []
    for n, f in vars(mod).items():
        if callable(f) and getattr(f, "__module__", "") == mod.__name__:
            try:
                out.append((n, f(s)))
            except Exception:  # noqa: BLE001  (it takes other arguments)
                pass
    return out


@test("a hospital is in `locations.count`: a peaceful fort of 50 with one wants water in it")
def _():
    from planner_wells_caverns import cavern_well_need
    s = {"dwarves": {"total": 50}, "stocks": {"drink": 900}, "locations": {"count": {"HOSPITAL": 1}}}
    assert "hospital" in cavern_well_need(s, dict(CFG), 0)
    s["locations"]["count"] = {"TEMPLE": 1}
    assert cavern_well_need(s, dict(CFG), 0) == ""


@test("thirst deaths are rows: counted")
def _():
    import calibrate
    import inspect
    f = next(f for n, f in vars(calibrate).items() if callable(f) and "a fort in a pinch" in (inspect.getdoc(f) or ""))
    a, b = f({"thirst": {"deaths": []}}), f({"thirst": {"deaths": [{"id": 1}, {"id": 2}]}})
    assert a != b, (a, b)


@test("levers at a gate are ids: counted, and whose they are is not guessed")
def _():
    from scorecard import lever_counts
    ents = [{"equipment": [{"id": 5, "levers": [7, 8]}, {"id": 6, "levers": [8]}]}]
    assert lever_counts({}, ents, True) == (2, None)
    assert lever_counts({}, [{"equipment": [{"levers": [{"id": 7, "name": "AI gate"}, {"id": 9}]}]}], True) == (2, 1)


@test("a lever's link job is `link`: the audit says that its place can't be walked to")
def _():
    from planner_defence_audit import parts
    s = {"date": {"year": 1, "tick": 0}, "entrances": {"entrances": [], "unlinked_levers": [{"id": 9, "x": 1, "y": 2, "z": 3, "link": {"reach": False}}]}}
    row = next(r for r in parts(s, {}, 0) if r["key"] == "l9")
    assert row["reach"] is False and "walked" in row["why"], row


@test("a cursed dwarf's own squad is known: it never guards his door")
def _():
    src = (ROOT / "lua/ai-threats.lua").read_text(encoding="utf-8")
    assert "squad_id = squad_of(u)" in src


finish()
