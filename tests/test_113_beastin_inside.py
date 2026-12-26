"""0.113 beastin: a beast whose breath kills is INSIDE the fort (fort B's Smoxspu, 28 Slate 258, had the squads not died first).

    python tests/test_113_beastin_inside.py
"""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("tests", "brain", "tools"):
    sys.path.insert(0, str(ROOT / d))

import planner_army as PA  # noqa: E402
import planner_beast_strike as BS  # noqa: E402
import planner_military as PM  # noqa: E402
import planner_shelter as PS  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402
from test_112_mend_log import BEAST, squad  # noqa: E402

TESTS = []
ON = {"beast_waves_on": True}


def test(name):
    def deco(fn):
        TESTS.append((name, fn))
        return fn
    return deco


def level(z, tiles, beast, walk, **kw):
    # d_threat 14: the surface hatch, which the beast is nowhere near (the log's own number)
    return dict({"z": z, "tiles": tiles, "d_threat": 14, "d_inside": beast, "civ_p90": walk, "civ_med": walk // 2, "civ_reached": 60,
                 "civ_exposed": 0, "drink": 0, "food": 0, "wells": 0, "chokes": [],
                 "way_in": {"id": 3, "kind": "surface", "x": 133, "y": 127, "z": 165}}, **kw)


def fort(tick=68666, near=45, room=8, stair=None, levels=None, to=None, cur=None, squads=None, total=70, beast=None):
    row = {"id": 16696, "name": "Smoxspu", "great": True, "destroyer": True, "x": 133, "y": 131, "z": 141, "inside": True, "room": room, "stair": stair, "to_shelter": to}
    plan = {"danger": True, "any_inside": True, "intruders_walked": 1, "civilians": 48, "dangers": [row], "current": {"levels": cur or []},
            "candidates": levels if levels is not None else [level(155, 34, 60, 40), level(168, 900, 150, 80), level(142, 500, 4, 30)],
            "barracks": [{"x": 124, "y": 164, "z": 168, "walkable": True, "squads": [192, 203]}]}
    sq = squads if squads is not None else [squad(192, 20.4), squad(200, 52.0, 52.0), squad(203, 129.3), squad(214, 101.6), squad(215, 87.4)]
    return {"date": {"year": 258, "tick": tick}, "map": {"elevation_offset": -129}, "shelter_plan": plan, "civ_alert": True, "civ_alert_ready": True,
            "civ_alert_shelter": "ai", "dwarves": {"total": total, "adults": total - 9}, "settings": {"traits": {"militarism": 124}},
            "others_on_map": {"threats": [dict(beast or BEAST, distance_to_nearest_dwarf=near, pos={"x": 133, "y": 131, "z": 141})]},
            "military": {"squads": sq}, "entrances": {}}


def civs(s, m=None, **cfg):
    p, n = [], []
    PS._shelter_pick_rule(s, {**PLANNER_CONFIG, **cfg}, p, n, m if m is not None else Memory())
    return p, n


def army(s, m, **cfg):
    p, n = [], []
    c = {**PLANNER_CONFIG, **ON, **cfg}
    PM._military_rules(s, m, c, s["settings"]["traits"], s["dwarves"]["total"], p, n, gate_rules=False)
    PA._shelter_squads_rule(s, m, c, p, n)
    return p, n


def sent(p):
    return [x.action["squad_id"] for x in p if x.action["type"] == "squad_orders" and x.action.get("kill")]


@test("no level holds them for a siege: the farthest one they reach before the BEAST, for two days; not the beast's own levels")
def _():
    p, n = civs(fort())
    assert [x.action.get("levels") for x in p] == [[168]] and p[0].rule == "shelter_flee", (p, n)
    p, n = civs(fort(), beast_short_shelter_on=False)
    assert not p and "stay where they are" in n[-1], (p, n)                 # 0.112's word to them
    p, _n = civs(fort(levels=[level(168, 900, 150, 80), level(173, 300, 110, 60)]))
    assert p[0].action["levels"] == [173], p                                 # not the barracks' level, where the squads wait, while there is another


@test("nobody is sent past it, into a level too small, or to one it reaches first")
def _():
    assert not civs(fort(levels=[level(168, 900, 150, 80, civ_exposed=20)]))[0]
    assert not civs(fort(levels=[level(155, 34, 60, 40)]))[0]
    assert not civs(fort(levels=[level(168, 900, 70, 80)]))[0]
    s = fort()
    s["shelter_plan"]["intruders_walked"] = 0                                # its own walk not measured yet
    assert not civs(s)[0]


@test("kept while it lasts, moved when it comes near, over after two days, not again for a day; a level that holds them is the old rule's")
def _():
    m, t0 = Memory(), 68666
    civs(fort(t0), m)
    p, n = civs(fort(t0 + 1500, cur=[168], to=80), m)
    assert not p and "stay on level 168" in n[-1], (p, n)
    two = [level(168, 900, 150, 80), level(173, 300, 170, 90)]
    p, _n = civs(fort(t0 + 1600, cur=[168], to=10, levels=two), m)
    assert [x.action["levels"] for x in p] == [[173]], p
    p, n = civs(fort(t0 + 2600, cur=[173], to=80, levels=two), m)
    assert not any(x.action.get("levels") for x in p) and "ordinary rules again" in " ".join(n), (p, n)
    p, _n = civs(fort(t0 + 3700, levels=two), m)
    assert [x.action["levels"] for x in p] == [[173]], p
    good = [level(168, 900, 150, 80, d_threat=150, drink=900, food=900, wells=2)]
    p, _n = civs(fort(levels=good), Memory())
    assert "no drink" not in p[0].reason and p[0].action["levels"] == [168], p


@test("off as shipped: nobody is sent, as 0.112")
def _():
    from switches_off import TRIAL
    m = Memory()
    p, n = army(fort(near=3), m, beast_waves_on=False)
    assert PLANNER_CONFIG["beast_waves_on"] is False and "beast_waves_on" in TRIAL
    assert not sent(p) and m.beast_strike == {}, (p, n)


@test("on: one squad, the best armed, not all; the rest wait in the barracks; the next when half of it is down; never the crossbows")
def _():
    m = Memory()
    s = fort(near=3)
    p, n = army(s, m)
    assert sent(p) == [203], (sent(p), n)
    away = [x.action["squads"] for x in p if x.action["type"] == "shelter_squads"]
    assert away and 203 not in away[0] and 214 in away[0], away
    s = fort(69100, near=2)
    s["military"]["squads"][2].update(ai_orders=1, orders=1, kill_ids=[16696], members=6)
    p, n = army(s, m)
    assert not sent(p) and not [x for x in p if x.action.get("squad_id") == 203], [x.action for x in p]        # not called back, no other sent
    assert not any(203 in (x.action.get("squads") or []) for x in p)
    s["military"]["squads"][2]["members"] = 4
    s["date"]["tick"] = 69300
    p, n = army(s, m)
    assert sent(p) == [214], (sent(p), n)


@test("an order that did not take is given again; small squads go two together")
def _():
    m = Memory()
    army(fort(near=3), m)
    p, _n = army(fort(68900, near=3), m)
    assert sent(p) == [203], sent(p)
    small = [dict(squad(i, 40.0), members=3) for i in (1, 2, 3)]
    for q in small:
        q["power"].update(armed=3, members=3)
    m = Memory()
    p, _n = army(fort(near=3, squads=small), m)
    assert len(sent(p)) == 2, sent(p)


@test("nobody hurt and the civilians away: left alone a day; on a stair still waited for; a death ends the waiting")
def _():
    m = Memory()
    lv = {"cur": [168], "to": 90}
    m.beast_strike = {"short": {"since": 68666, "levels": [168]}}
    p, n = army(fort(stair=True, room=2, **lv), m)
    assert not sent(p) and "nobody is sent yet" in " ".join(n), (sent(p), n)
    p, n = army(fort(68666 + 1300, stair=True, room=2, **lv), m)
    assert not sent(p) and "on a stair" in " ".join(n), (sent(p), n)
    m2 = copy.deepcopy(m)
    p, _n = army(fort(68666 + 1300, **lv), m2)
    assert sent(p) == [203]                                                   # in the open, a day gone
    p, _n = army(fort(68666 + 1300, stair=True, room=2, total=68, **lv), m)
    assert sent(p) == [203]                                                   # two dead: stair or no stair


@test("it is dead or below again: all of it forgotten; a clean beast and one below are the old rules'")
def _():
    m = Memory()
    army(fort(near=3), m)
    s = fort()
    s["others_on_map"]["threats"], s["shelter_plan"] = [], {"danger": False, "calm_ticks": 10}
    assert m.beast_strike.get("wave")
    PS._shelter_pick_rule(s, PLANNER_CONFIG, [], [], m)
    assert m.beast_strike == {}, m.beast_strike
    clean = {k: v for k, v in BEAST.items() if k not in ("breath", "breath_fx")}
    assert not BS.breathers_inside(fort(beast=clean))
    s = fort()
    s["shelter_plan"]["dangers"][0]["inside"] = None
    assert not BS.breathers_inside(s)


@test("the bridge's word on the ground round it (the open, a stair)")
def _():
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua/ai-shelter-plan.lua").read_text(encoding="utf-8")
    a = src.index("function room_at(")
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute("WALK, UP, DOWN, RAMP, INSIDE = 1, 2, 4, 8, 16\nfunction K(x, y, z) return x + y * 1024 + z * 1048576 end\n"
                "local function has(f, bit) return f ~= nil and (f // bit) % 2 == 1 end\n" + src[a:src.index("\nend", a) + 4])
    assert lua.eval("(function() local g = {}; for x = 1, 3 do for y = 1, 3 do g[K(x, y, 5)] = 17 end end; "
                    "return room_at(g, {x = 2, y = 2, z = 5}) end)()") in (8, (8, None))
    assert lua.eval("(function() local g = {[K(2, 2, 5)] = 23, [K(2, 3, 5)] = 17}; return room_at(g, {x = 2, y = 2, z = 5}) end)()") == (1, True)


@test("the bench's beast_inside: set down on the fort's own ground, the switch on for that copy alone")
def _():
    import test_106_scenario as T
    from scenario_defs import SCENARIOS
    ask, _w, env, _back = T.lua_world()
    env.reqscript("ai-spawn").standable = lambda *_a: True
    r = ask("beast_cavern", args={"inside": True}, dry=True)
    assert r["ok"] is True and r["spot"]["x"] < 50, r                          # (x 50 and up is outside in that world)
    r = ask("beast_cavern", args={"inside": True, "deadly": True}, dry=True)
    assert r["ok"] is False, r                                                 # none whose breath kills in it: said, not another one
    assert SCENARIOS["beast_inside"]["config"] == {"beast_waves_on": True}


@test("the sum: with B's one fight as its measure, a squad at a time costs less than all at once")
def _():
    import beast_inside_sim as SIM
    out = SIM.play(draws=600, runs=8)
    assert out["kept"] >= 40, out["kept"]
    dead = {h: r["dead"] for h, r in out["rows"].items()}
    assert dead["waves 10"] + 5 < dead["all at once"] and 24 <= dead["stair (0.111)"] <= 34, dead


@test("(review) the civilians told to go this very cycle: no wave for want of a place; where there is no level at all it goes")
def _():
    m, s = Memory(), fort()
    assert civs(s, m)[0]
    p, n = army(s, m)
    assert not sent(p) and "nobody is sent yet" in " ".join(n), (sent(p), n)
    m, s = Memory(), fort(levels=[level(155, 34, 60, 40)])
    civs(s, m)
    p, n = army(s, m)
    assert sent(p) == [203], (sent(p), n)


@test("(review 2) somebody else comes at them on the short stay's level: away from him too, never onto his level")
def _():
    two = [level(168, 900, 150, 80), level(173, 300, 170, 90), level(180, 300, 110, 60)]
    m = Memory()
    m.beast_strike = {"short": {"since": 258 * 403200 + 68666, "levels": [168], "asked": 0}}
    s = fort(69000, cur=[168], to=80, levels=two)
    s["shelter_plan"]["dangers"].append({"id": 5, "name": "a goblin", "inside": True, "z": 173, "to_shelter": 9})
    p, n = civs(s, m)
    assert [x.action["levels"] for x in p] == [[180]], (p, n)
    s["shelter_plan"]["dangers"][1]["to_shelter"] = 70
    m.beast_strike = {"short": {"since": 258 * 403200 + 68666, "levels": [168], "asked": 0}}
    assert not civs(s, m)[0]


@test("(review 2) told to go and not there a cycle later: that is no place to be, however often it is asked for")
def _():
    m = Memory()
    civs(fort(68666), m)
    civs(fort(68766), m)
    assert m.beast_strike["short"]["asked"] == 258 * 403200 + 68666


@test("(review 2) two of them inside: each has its own wave, no squad in both; one dead, the other's stands")
def _():
    m, cfg = Memory(), {**PLANNER_CONFIG, **ON}
    def look(tick, ids=(16696, 7)):
        s = fort(tick, near=3)
        p, n, ordered = [], [], set()
        for i in ids:
            BS.strike(s, m, cfg, dict(BEAST, id=i, distance_to_nearest_dwarf=3), 68666, s["military"]["squads"], ordered, p, n)
        return sent(p)
    assert look(68666) == [203, 214]
    assert look(68700) == [] and look(68800) == [203, 214]
    assert BS.striking({"id": 203, "kill_ids": [16696]}, m) and BS.striking({"id": 214, "kill_ids": [7]}, m)
    assert not BS.striking({"id": 215, "kill_ids": [7]}, m)
    BS.forget(fort(68900), m)
    assert list(m.beast_strike["wave"]) == ["16696"] and BS.striking({"id": 203, "kill_ids": [16696]}, m)


@test("(review) a look a moment after the order: the wave is not called to the barracks; both squads of one are told again")
def _():
    m = Memory()
    army(fort(near=3), m)
    p, _n = army(fort(68700, near=3), m)
    assert not sent(p) and not any(203 in (x.action.get("squads") or []) for x in p), [x.action for x in p]
    small = [dict(squad(i, 40.0), members=3) for i in (1, 2, 3)]
    for q in small:
        q["power"].update(armed=3, members=3)
    m = Memory()
    first = sent(army(fort(near=3, squads=small), m)[0])
    again = sent(army(fort(68900, near=3, squads=small), m)[0])
    assert len(first) == 2 and sorted(again) == sorted(first), (first, again)


@test("(review) a cycle in which the creatures were not read forgets nothing")
def _():
    m = Memory()
    army(fort(near=3), m)
    was = copy.deepcopy(m.beast_strike)
    s = fort()
    s["others_on_map"], s["_errors"] = {}, {"others_on_map": "x"}
    PS._shelter_pick_rule(s, PLANNER_CONFIG, [], [], m)
    assert was.get("wave") and m.beast_strike == was, m.beast_strike


if __name__ == "__main__":
    bad = 0
    for name, fn in TESTS:
        try:
            fn()
            print("ok  ", name)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL", name, type(e).__name__, str(e)[:700])
    print(f"{len(TESTS) - bad} passed, {(len(TESTS)) - (len(TESTS) - bad)} failed")
    sys.exit(1 if bad else 0)
