"""0.112, the longest game of 0.111 read whole (fort B alone, 21 Malachite 257 to 20 Felsite 258): what it showed, mended.

    python tests/test_112_mend_log.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))

import planner_army as PA  # noqa: E402
import planner_shelter as PS  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

TESTS = []


def test(name):
    def deco(fn):
        TESTS.append((name, fn))
        return fn
    return deco


# --- 28 Slate 258: Smoxspu (dust that kills) could reach the dwarves; five squads sent into the stair it came by ---

BEAST = {"id": 16696, "name": "Smoxspu, Forgotten Beast", "race": "FORGOTTEN_BEAST_29", "great_danger": True, "destroyer": True,
         "flier": True, "layer": "Cavern1", "kinds": ["ForgottenBeast"], "size": 1149985, "strength": 1280,
         "can_reach_dwarves": True, "distance_to_nearest_dwarf": 45, "breath": ["dust", "deadly"], "breath_fx": "kill",
         "facts": 1, "facts_v": 2, "pos": {"x": 150, "y": 110, "z": 133}}
CHOKE = {"x": 134, "y": 131, "z": 139, "from_src": 2, "to_shelter": 11, "width": 1}


def squad(i, power, ranged=0.0, **kw):
    return dict({"id": i, "name": f"squad {i}", "members": 9, "orders": 0, "ai_orders": 0,
                 "power": {"power": power, "melee_power": power - ranged, "ranged_power": ranged, "ranged": 10 if ranged else 0,
                           "armed": 9, "armor": 9, "members": 9}}, **kw)


def fort(beast=None, barracks=True, bows=52.0, **kw):
    plan = {"danger": True, "ready": True, "current": {"levels": [150]},
            "candidates": [{"z": 150, "tiles": 200, "d_threat": 13, "civ_p90": 5, "drink": 900, "food": 900, "wells": 1,
                            "way_in": {"x": 134, "y": 131, "z": 137, "kind": "cavern"}, "chokes": [CHOKE]}],
            "barracks": [{"x": 124, "y": 164, "z": 168, "walkable": True, "squads": [192, 203]}] if barracks else []}
    return {"date": {"year": 258, "tick": 66335}, "map": {"elevation_offset": -129}, "shelter_plan": plan, "civ_alert": True,
            "civ_alert_ready": True, "civ_alert_shelter": "ai", "dwarves": {"total": 99, "adults": 90},
            "settings": {"traits": {"militarism": 124}}, "others_on_map": {"threats": [beast or BEAST]},
            "military": {"squads": [squad(192, 20.4), squad(200, bows, bows), squad(203, 129.3), squad(214, 101.6), squad(215, 87.4)]}, **kw}


def shelter(s, **cfg):
    props, notes = [], []
    PA._shelter_squads_rule(s, Memory(), {**PLANNER_CONFIG, **cfg}, props, notes)
    return props, notes


@test("a beast whose dust kills: nobody is sent to the choke two steps from its cavern; the barracks, all five squads")
def _():
    p, _n = shelter(fort())
    posts = [(x.action["station"], x.action["squads"]) for x in p if x.action["type"] == "shelter_squads"]
    assert posts == [({"x": 124, "y": 164, "z": 168}, [192, 200, 203, 214, 215])], posts
    assert "so nobody waits for it at a choke" in p[0].reason and "stand back" in p[0].reason, p[0].reason
    old = [x.action["station"] for x in shelter(fort(), post_off_breath_on=False)[0]]
    assert old == [{"x": 134, "y": 131, "z": 139}], old


@test("those already at the choke leave it, with no barracks too; a beast with none of it is still held at the choke")
def _():
    s = fort(barracks=False)
    for q in s["military"]["squads"]:
        q.update(sheltering=True, stationed={"x": 134, "y": 131, "z": 139}, ai_orders=1, orders=1)
    p, _n = shelter(s)
    assert sorted(x.action["squad_id"] for x in p if x.action["type"] == "squad_orders") == [192, 200, 203, 214, 215], [x.action for x in p]
    assert not [x for x in p if x.action["type"] == "shelter_squads"], [x.action for x in p]
    plain = {k: v for k, v in BEAST.items() if k not in ("breath", "breath_fx")}
    s = fort(plain)
    s["military"]["squads"] = [squad(i, 9.0) for i in (192, 203)]           # (too few to go at it: they hide)
    p, _n = shelter(s)
    assert [x.action["station"] for x in p] == [{"x": 134, "y": 131, "z": 139}], [x.action for x in p]


@test("crossbows that match it alone keep the choke; called back from a lost fight, a squad goes to the barracks as well")
def _():
    p, _n = shelter(fort(bows=5000.0))
    assert [x.action["squads"] for x in p if x.action["type"] == "shelter_squads"] == [[192, 203, 214, 215]], [x.action for x in p]
    s = fort()
    assert PS.squad_station_spot(s, PLANNER_CONFIG, archers=True)["kind"] == "choke"
    back = PA.fall_back(s, PLANNER_CONFIG, [203], "a lost fight")
    assert [x.action["station"] for x in back] == [{"x": 124, "y": 164, "z": 168}], back


@test("the danger gone or out of reach: the choke rule is as it was")
def _():
    s = fort(dict(BEAST, can_reach_dwarves=False))
    assert PS.squad_station_spot(s, PLANNER_CONFIG)["kind"] == "choke"


if __name__ == "__main__":
    bad = 0
    for name, fn in TESTS:
        try:
            fn()
            print("ok  ", name)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL", name, "->", type(e).__name__, str(e)[:600])
    print(f"{len(TESTS) - bad}/{len(TESTS)} passed")
    sys.exit(1 if bad else 0)
