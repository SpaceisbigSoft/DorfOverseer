"""(0.110) What the first game of 0.110 showed (25 Dec, a copy of fort B, Work/gauntlet-0.110/20261225-115556).

    python3 tests/test_110_first_game.py

Five goblins at the map's edge; a squad of ten sent at them, judged 3.9 times as strong; the gates shut with the squad
inside and two soldiers outside. The two made the goblins "able to reach the dwarves": no sortie, no open gate, both dead.
And the bench: five soldiers on their way to a site had "vanished".
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import alarm_year as Y  # noqa: E402  (puts brain/ on the path)
from harness import finish, need_lua, test  # noqa: E402

import planner  # noqa: E402
import planner_alarm_held as H  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_gates_lockdown import sortie_out  # noqa: E402

CFG = dict(PLANNER_CONFIG)
HOME, OUT = 2108, 1
IDS = [19700, 19701, 19702, 19703, 19704]


def night(change=None) -> dict:
    """The report of tick 164910: the fort shut, the squad with its orders inside, two soldiers outside with the goblins."""
    s = Y.base(90)
    s["date"].update(year=257, tick=164910)
    s["wall_time"] = 1e6
    s["civ_alert"], s["civ_alert_shelter"], s["perf"] = True, "ai", {"fps": 100}
    s["others_on_map"].update(threats_that_can_reach_dwarves=5, threats=[
        {"id": i, "name": "Goblin", "race": "GOBLIN", "invader": True, "hostile": True, "can_reach_dwarves": True, "walk_group": OUT,
         "distance_to_nearest_dwarf": 1 + n, "levels_from_nearest_dwarf": 0, "layer": "upper_levels", "size": 6000,
         "pos": {"x": 114 + n, "y": 139, "z": 169}} for n, i in enumerate(IDS)])
    q = s["military"]["squads"][0]
    q.update(ai_orders=1, orders=1, kill_ids=list(IDS))
    q["power"].update(power=125.4, melee_power=125.4, skill=35.4)        # (squad 203, as the fight's record has it)
    e = s["entrances"]
    e.update(armed=True, citizens_outside=2, scanned_tick=103787310, interior={"group": HOME, "what": "founding stair", "x": 133, "y": 127, "z": 165},
             stranded_total=2, stranded=[
                 {"id": i, "name": n, "x": 108, "y": y, "z": 170, "cause": "lockdown", "by_ai": True, "group": OUT, "out_days": 1, "out_ticks": 1300,
                  "danger_near": 1, "entrance": {k: e["entrances"][0].get(k) for k in ("id", "kind", "x", "y", "z")}, "gate_danger": 23}
                 for i, n, y in ((17493, "Ushat", 145), (19452, "Rimtar", 131))])
    for x in e["entrances"]:
        x["closed"] = True
    if change:
        change(s)
    return s


def gates_asked(s, cfg=CFG) -> list:
    m = Memory()
    m.ai_alert_raised = True
    planner.note_cycle(s, m, cfg)
    props, _notes = plan(s, m, cfg)
    return [p for p in planner.select(props, s, m)[0] if p.action.get("type") in ("open_gates", "arm_gates")], m


@test("a squad clearly the stronger, sent at enemies beside citizens shut out: the gates open for it; switched off, they stay shut")
def _():
    assert sortie_out(night(), CFG, Memory()) == IDS
    asked, _m = gates_asked(night())
    assert [p.action["type"] for p in asked] == ["open_gates"] and "sortie" in asked[0].reason, asked
    off = dict(CFG, alarm_relief_on=False)
    assert sortie_out(night(), off, Memory()) == [] and not gates_asked(night(), off)[0]


@test("once open they are not armed again while the squad is at them")
def _():
    _p, m = gates_asked(night())
    s = night(lambda s: s["entrances"].update(armed=False, stranded=[], stranded_total=0))
    s["date"]["tick"] += 300
    for x in s["entrances"]["entrances"]:
        x["closed"] = False
    planner.note_cycle(s, m, CFG)
    props, notes = plan(s, m, CFG)
    assert not [p for p in props if p.action.get("type") == "arm_gates"], "shut behind them"
    assert any("the gates stay open until the squads are back" in str(n) for n in notes)


@test("shut as before: at bad odds, never attack, the alarm down, one inside, a great danger, a flier, a breaker or a hidden one, "
      "ground not read, an enemy on the fort's own ground or counted but not listed, nobody of ours beside them")
def _():
    def t(**kw):
        return lambda s: s["others_on_map"]["threats"][0].update(kw)

    def e(**kw):
        return lambda s: s["entrances"].update(kw)

    def out(**kw):
        return lambda s: [r.update(kw) for r in s["entrances"]["stranded"]]
    bad = {
        "odds": lambda s: [x.update(size=400000) for x in s["others_on_map"]["threats"]],
        "no orders": lambda s: s["military"]["squads"][0].update(kill_ids=[], ai_orders=0),
        "the player's own order": lambda s: s["military"]["squads"][0].update(ai_orders=0),
        "never": lambda s: s["settings"].update(attack_policy="never"),
        "alarm down": lambda s: s.update(civ_alert=False),
        "one inside": e(intruders_inside=[19700]), "not mapped": e(scanned=False), "not armed": e(armed=False),
        "home unread": e(interior=None), "home 0": e(interior={"group": 0}),
        "great": t(great_danger=True), "flier": t(flier=True), "breaker": t(destroyer=True), "hidden": t(hidden=True),
        "no invader": t(invader=False), "on our ground": t(walk_group=HOME), "elsewhere": t(walk_group=77), "ground unread": t(walk_group=None),
        "more than listed": lambda s: s["others_on_map"].update(threats_that_can_reach_dwarves=6),
        "nobody out": e(stranded=[]), "in a cavern": out(in_cavern=True), "the player's gate": out(by_ai=False),
        "up a tree": out(cause="no_path"), "same ground": out(group=HOME),
        "unread": lambda s: s.setdefault("_errors", {}).update(entrances="x"),
    }
    for why, change in bad.items():
        assert H.relief(night(change), Memory(), CFG) == [], why
    assert H.relief(night(), None, CFG) == IDS, "no memory: only what is learned is missing"


LUA = r"""
local W = ...
local function find(t) return {find = function(id) return t[id] end} end
df = {historical_figure = find(W.figs), squad = find(W.squads)}
local E = {}
function reqscript(n) if n == 'ai-util' then return {fort_entity = function() return W.fort end} end error(n) end
dfhack = {}
"""


@test("the bench: a soldier with a mission and the messenger are away, the dead and those at home are not")
def _():
    need_lua()
    from lupa import lua53
    L = lua53.LuaRuntime(unpack_returned_tuples=True)
    world = L.eval("""{
      figs = {[1] = {died_year = -1, unit_id = 101}, [2] = {died_year = 257, unit_id = 102}, [3] = {died_year = -1, unit_id = 103},
              [4] = {died_year = -1, unit_id = 104, info = {whereabouts = {army_id = 9}}},
              [5] = {died_year = -1, unit_id = 105, info = {whereabouts = {army_id = -1}}}, [6] = {died_year = -1, unit_id = 106, info = nil}},
      squads = {[7] = {assigned_army_controller_id = 1930, positions = {{occupant = 1}, {occupant = 2}, {occupant = -1}}},
                [8] = {assigned_army_controller_id = -1, positions = {{occupant = 3}}}},
      fort = {squads = {7, 8, 99}, histfig_ids = {4, 5, 6, 77}}}""")
    L.eval("function(s, w) assert(load(s))(w) end")(LUA, world)
    away = L.eval("function(s) assert(load(s))() return away_units() end")((ROOT / "lua/ai-scenario-how.lua").read_text(encoding="utf-8"))
    assert sorted(away.keys()) == [101, 104], list(away.items())


@test("the bench's track: one away on a mission is no citizen vanished, and one back is known again")
def _():
    import scenario_defs as SD
    sc = SD.SCENARIOS["bodies"]
    base = {"year": 257, "tick": 1000, "citizens": [1, 2, 3], "soldiers": [2, 3]}
    tr = SD.Track(sc, {"units": []}, copy.deepcopy(base))
    f = dict(base, tick=1300, citizens=[1])
    tr.update(f)
    assert sorted(tr.missing(f)) == [2, 3]
    tr.fates([{"id": 2, "found": False, "away": True, "name": "unit 2"}, {"id": 3, "found": False}])
    assert tr.gone == {2} and tr.unknown == {3} and not tr.deaths, (tr.gone, tr.unknown)
    assert any(x["what"] == "away on a mission" for x in tr.timeline)
    tr.update(dict(base, tick=1600))
    assert not tr.gone and not tr.unknown


if __name__ == "__main__":
    finish()
