"""(0.110 2.1) A second cavern well goes into another cavern layer (planner_wells_layers.py, place_well other_layer),
and the reserve is begun in time for the first winter.  python tests/test_110_water_layers.py"""
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner import PLANNER_CONFIG, Memory  # noqa: E402
import planner_lake_cistern as P  # noqa: E402
import planner_wells_layers as L  # noqa: E402

NOW = {"year": 148, "tick": 100}


@test("bridge: the first cavern has a well: other_layer passes it by, digs 34 levels to the next one, and never the first again")
def _():
    need_lua()
    import test_builder as TB
    B, W, LUA = TB.B, TB.W, TB.LUA
    TB._reset(True)
    TB.cavern_column()
    B.cavern_feature = LUA.eval("function(x, y, z) return z > 50 and 7 or z > 30 and 9 or nil end")
    ask = lambda **k: B.place_well(LUA.table_from({"cavern": True, "gallery": 0, **k}), LUA.table_from(NOW), False)  # noqa: E731
    r = ask(other_layer=True)
    assert not r.ok and "no cavern well stands" in r.error and B.CAVERN_USED is None
    first = ask()
    assert first.ok and first.x == 70
    data = B.load_projects()
    data.list[1].phase = "done"
    B.save_projects(data)
    TB.cavern_column(x=76, y=62)                      # more of the first cavern's water, free
    r = ask(other_layer=True)
    assert not r.ok and "has a well already" in r.error, r.error
    for z in range(66, 70):                          # solid rock under a floor over the second cavern alone
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                W.set(50 + dx, 58 + dy, z, LUA.table_from({"shape": "WALL", "material": "STONE"}))
    W.set(50, 58, 35, LUA.table_from({"shape": "EMPTY", "feature": True}))
    W.set(50, 58, 34, LUA.table_from({"shape": "EMPTY", "feature": True, "liquid": True, "depth": 6}))
    plain = B.find_cavern_well_spot(LUA.table_from([]))
    assert not isinstance(plain, tuple) and plain.x == 76, "the ordinary search knows nothing of it"
    B.CAVERN_NO_SPOT = None                          # (a refusal is kept until the next survey)
    r = ask(other_layer=True)
    assert r.ok and (r.x, r.y) == (50, 58) and r.shaft == 34, (r.ok, r.error, r.x, r.shaft)
    assert B.CAVERN_USED is None


def world(gates=("closed", "open"), hz=145, **k):
    lids = [{"project_id": i, "x": 10 * i, "y": 5, "gate": g, "shaft_hatch": {"x": 10 * i, "y": 5, "z": hz}}
            for i, g in enumerate(gates, 1)]
    s = {"date": {"year": 253, "tick": 5000, "season": "spring"}, "dwarves": {"total": 60}, "settings": {},
         "projects": {"open": [], "max_open": 2, "well_lids": lids}, "others_on_map": {},
         "lake_cistern": {"none": "no solid rock beside it", "none_at": 1},
         "map": {"layers": [{"name": "Cavern1", "z_top": 150, "z_bottom": 140, "discovered": True},
                            {"name": "Cavern2", "z_top": 118, "z_bottom": 114, "discovered": True}]},
         "water": {"waters": [{"kind": "cavern", "cavern": "Cavern1", "tiles": 900, "nearest": {"x": 1, "y": 1, "z": 145}},
                              {"kind": "cavern", "cavern": "Cavern2", "tiles": 900, "nearest": {"x": 9, "y": 9, "z": 115}}]}}
    s.update(k)
    return s


def rule(s, m=None, **cfg):
    p = []
    L.layers_rule(s, SimpleNamespace(cfg={**PLANNER_CONFIG, **cfg}, memory=m or Memory()), p, [])
    return [x.action for x in p]


@test("the brain: two wells on one layer and no reserve to be had: one into the other layer; not with a reserve, two layers, a "
      "small fort, a well being dug, a threat, or switched off")
def _():
    act = rule(world())
    assert act == [{"type": "place_well", "cavern": True, "other_layer": True, "gallery": act[0]["gallery"],
                    "toward": [{"x": 9, "y": 9, "z": 115}]}], act
    for row in ({}, {"stage": "dig"}, {"stage": "done", "depth": 6}, {"searching": True}):
        assert not rule(world(lake_cistern=row)), row
    assert rule(world(lake_cistern={"stage": "capped"}))
    s = world()
    s["projects"]["well_lids"][0]["shaft_hatch"]["z"] = 116
    assert not rule(s)
    assert not rule(world(dwarves={"total": 12})) and not rule(world(), water_two_layers_on=False)
    assert not rule(world(others_on_map={"threats_that_can_reach_dwarves": 2}))
    s = world()
    s["projects"]["open"] = [{"kind": "well"}]
    assert not rule(s)


@test("the brain: a layer nobody has seen: never under 'never'; at 'ai' with the soldiers wanted; asked once a season, a cut search in a week")
def _():
    s = world()
    s["map"]["layers"][1]["discovered"] = False
    assert not rule(s), "no soldiers"
    s["military"] = {"squads": [{"members": 8, "power": {"armed": 8}}]}
    assert rule(s)[0]["open_caverns"] is True
    s["settings"] = {"open_caverns": "never"}
    assert not rule(s)
    m, s, act = Memory(), world(), {"type": "place_well", "other_layer": True}
    from planner_core import abs_tick
    L.layers_record(act, {"ok": False}, m, abs_tick(s))
    assert not rule(s, m)
    s["date"]["tick"] += 113 * 1200
    assert rule(s, m)
    L.layers_record(act, {"ok": False, "timed_out": True}, m, abs_tick(s))
    s["date"]["tick"] += 8 * 1200
    assert rule(s, m)


@test("the first winter: seven founders begin the reserve from the first summer where the water freezes, not in spring and not "
      "where it never does; in autumn it goes before ordinary works")
def _():
    def ask(season, freezes, pop=7, row=None):
        s, m, p = world(lake_cistern=row or {}, dwarves={"total": pop}), Memory(), []
        s["date"]["season"] = season
        s["env_hazards"] = {"frost": {"wells": [], "zones": []}}
        m.climate_freezes = freezes
        P.reserve_rule(s, SimpleNamespace(cfg=dict(PLANNER_CONFIG, water_reserve_on=True), memory=m), p, [])
        return [x.priority for x in p if x.rule == P.RULE]
    assert ask("summer", True) and ask("autumn", True)
    assert not ask("spring", True) and not ask("summer", False) and ask("spring", False, pop=12)
    row = {"stage": "try_open", "gate": "shut"}
    assert ask("autumn", True, row=row) == [3] and ask("summer", True, row=row) == [4]


if __name__ == "__main__":
    finish()
