"""(0.119, night of 28 Dec) An alarm that protected nobody any more, by the night's own numbers.

  * the Monastery, 253: one ettin over the fort's roof behind raised bridges, 62.4 days of alarm;
  * battle 5: goblins dead, five giant cave swallows in the air, 8.1 days more; the War-hold's falcon folk, 5 days each time;
  * battle 2: 39 of 40 watched dead, Kib the Marksdwarf not found, 3.2 days more; battles 1, 3, 4: a day's wait on an empty map;
  * the gallery's beast: kill orders for five squads that could not walk to it.

    python tests/test_119_nalarm_days.py        (--table: the days, with and without)
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import alarm_year as Y  # noqa: E402  (puts brain/ on the path)
from harness import finish, test  # noqa: E402
import test_118y_alarm_length as L  # noqa: E402
import planner_alarm_held as H  # noqa: E402
import planner_alarm_walled as W  # noqa: E402
import planner_bait_leave as B  # noqa: E402
import planner_war_hold as WH  # noqa: E402
from features import f_alarm as F  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

CFG = {**PLANNER_CONFIG, **F.CONFIG}
OFF = dict(CFG, alarm_walled_on=False, wild_fliers_in_on=False, wild_fliers_mounts_on=False, alarm_beaten_on=False, alarm_many_days=1)
DAY = 1200
BRIDGE = {"equipment": [{"id": 195, "kind": "bridge"}], "bridges_unworked": []}
LID = {"equipment": [{"id": 5, "kind": "hatch"}], "outer": [{"id": 308, "kind": "bridge"}], "gatehouse": "standing", "bridges_unworked": []}
HATCH = {"equipment": [{"id": 511, "kind": "hatch"}], "outer": [], "gatehouse": "none", "bridges_unworked": []}


class Scene(Y.World):
    """`change(world, day, report)` after the world's own report."""

    def __init__(self, n, foe, days, change, cfg):
        super().__init__(n, foe, days, cfg=cfg)
        self.change = change

    def state(self, d):
        s = super().state(d)
        self.change(self, d, s)
        return s


def ettin(ways, **kw):
    def change(w, d, s):
        s["settings"]["attack_policy"] = "never"
        for e, x in zip(s["entrances"]["entrances"], ways * 9):
            e.update(x, kind="surface")
        for t in s["others_on_map"]["threats"]:
            # over the roof: 9 tiles from the dwarves under its feet
            t.update(dict({"name": 'Shezpa "Smilepoems", Ettin', "invader": False, "destroyer": True, "kinds": ["SemiMegabeast"], "size": 824319,
                           "distance_to_nearest_dwarf": 9}, **kw))
    return change


Y.FOES["ettin"] = dict(n=1, pos=lambda d: 40 if 3 <= d < 65 else None, wary=True)
Y.FOES["mounts"] = dict(n=5, pos=lambda d: 40 if 3 <= d < 21 else None, wary=True, dist=lambda d: 20)


def swallows(w, d, s):
    """Battle 5: the goblins fall on day 12 of 18, the swallows go on day 21."""
    rows = s["others_on_map"]["threats"]
    for t in rows:
        t.update(name="Amxu, Giant Cave Swallow", animal=True, flier=True, invader=True, can_reach_dwarves=None, size=160000)
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 0
    if 3 <= d < 12:
        rows += [{"id": 700 + i, "name": "Goblin Maceman", "invader": True, "can_reach_dwarves": True, "distance_to_nearest_dwarf": 20,
                  "layer": "upper_levels", "size": 6000, "pos": {"x": 60, "y": 149, "z": 170}, "hostile": True} for i in range(12)]
        s["others_on_map"]["threats_that_can_reach_dwarves"] = 12
    for k in s["alarm_foes"]["watch"]:
        if 700 <= int(k) < 720:
            s["alarm_foes"]["watch"][k] = "here" if d < 12 else "dead"


def days(foe, change, cfg, n=90, most=66):
    w = Scene(n, foe, most, change, cfg)
    w.run()
    assert not getattr(w, "fails", None), w.fails
    return w


@test("the ettin over the roof, 62 days, both ways shut by raised bridges: the alarm three days, and three for migrants shut out with it; before, till it died")
def _():
    now, was = days("ettin", ettin([BRIDGE, LID]), CFG), days("ettin", ettin([BRIDGE, LID]), OFF)
    assert was.r["alarm"] >= 60, was.r
    assert now.log == [(3, True), (6, False), (15, True), (21, False)], (now.log, now.r)      # (the migrants of day 14)
    assert not [x for x in now.whys if x[1] == "open_gates" and x[0] < 65], now.whys
    assert now.r["danger"] == 0 and now.r["outside"] <= 6, now.r       # (no work outside while it is about)


@test("one way held by a hatch alone, a titan too (by bridges alone: test_119_fcross1_beasts), or one that flies: the alarm stays as before")
def _():
    near = Y.base(90)["entrances"]["entrances"][1]            # (0.119 n5: the hatch 30 tiles from it; far off is test_119_n5_alarm's)
    at = {"pos": {"x": near["x"] - 30, "y": near["y"], "z": near["z"]}}
    for ways, kw in (([BRIDGE, HATCH], at), ([BRIDGE, HATCH], {"great_danger": True, **at}), ([BRIDGE], {"flier": True})):
        assert days("ettin", ettin(ways, **kw), CFG, most=30).r["alarm"] >= 26, (ways, kw)


def over_roof(**row):
    s = Y.base(30)
    s["others_on_map"]["threats"] = [dict({"id": 9, "name": "Ettin", "destroyer": True, "kinds": ["SemiMegabeast"], "can_reach_dwarves": False,
                                           "distance_to_nearest_dwarf": 9, "layer": "upper_levels", "pos": {"x": 1, "y": 1, "z": 170}}, **row)]
    s["entrances"].update(armed=True, citizens_outside=0)
    for e in s["entrances"]["entrances"]:
        e.update(BRIDGE, kind="surface", closed=True)
    return s


@test("up again at once when it can walk in, a way opens, or it is inside; quiet while it only walks overhead; up before squads go at it")
def _():
    from planner_alarm import reach_raise_held
    m = Memory()
    s = over_roof()
    m.alarm_gov = {"reach_capped": abs_tick(s), "held_down": abs_tick(s)}
    m.lockdown = {"new": abs_tick(s) - DAY}
    import planner_gates as G
    real, G._lockdown = G._lockdown, lambda _m: {"new": abs_tick(s) - DAY}
    try:
        assert W.walled_ids(s, CFG) == {9} and reach_raise_held(s, m, CFG, [9])
        s2 = over_roof(can_reach_dwarves=True)
        assert not reach_raise_held(s2, m, CFG, [9])
        s3 = over_roof()
        s3["entrances"]["entrances"][0]["closed"] = False
        s4 = over_roof()
        s4["entrances"]["intruders_inside"] = [9]
        assert not reach_raise_held(s3, m, CFG, [9]) and not reach_raise_held(s4, m, CFG, [9])
    finally:
        G._lockdown = real
    assert W.raise_for_squads(s, m, CFG) == ""
    s["military"]["squads"] = [{"id": 1, "ai_orders": 1, "kill_ids": [9]}]
    assert "civilians in" in W.raise_for_squads(s, m, CFG) and not H.held_rows(W.view(s, CFG), CFG)


@test("the long alarm's note: 'inside the fort' only of one that is inside")
def _():
    def why(s):
        s["civ_alert"], m = True, Memory()
        s["settings"]["attack_policy"] = "never"
        m.ai_alert_raised = True
        m.alarm_gov = {"on": {"tick": abs_tick(s) - 33 * DAY, "cause": "reach"}}
        return WH.unfought(s, m, CFG, [9])
    s = over_roof(can_reach_dwarves=True)
    assert "is outside, near the dwarves" in why(s)["why"], why(s)
    s["entrances"]["intruders_inside"] = [9]
    assert "is inside the fort near the dwarves" in why(s)["why"]
    assert why(over_roof())["mode"] == "lift"


@test("battle 5: the goblins dead, five swallows in the air for nine days more: two days of alarm, not nine; the civilians kept in meanwhile")
def _():
    now, was = days("mounts", swallows, CFG, most=30), days("mounts", swallows, OFF, most=30)
    assert was.r["alarm"] >= 17, (was.log, was.r)
    assert now.r["alarm"] <= was.r["alarm"] - 6 and now.r["raises"] == 1, (now.log, now.r)
    import planner_fliers as P
    m, inside = Memory(), []
    m.ai_alert_raised = True
    for d in range(12):
        s = Y.base(30)
        s["date"].update(year=260, tick=(100 + d) * DAY)
        s["near_gates"] = {"on": False, "radius": 25, "members": 0, "gates": 1, "far": [], "far_total": 0}
        s["others_on_map"]["threats"] = [{"id": 5, "name": "Giant Cave Swallow", "animal": True, "flier": True, "invader": True,
                                          "distance_to_nearest_dwarf": 10, "layer": "upper_levels", "size": 160000}]
        s["civ_alert"] = d <= 1
        P.note(s, m, CFG)
        inside.append(bool(P.keep_in(s, m, CFG)))
    assert inside == [False] + [True] * 4 + [False] * 7, inside


@test("a swallow with one goblin left beside it, or a hidden one, is an army's still")
def _():
    import planner_fliers as P
    bird = {"id": 5, "animal": True, "flier": True, "invader": True, "layer": "upper_levels", "size": 160000}
    for more, lurk, want in (([], 0, True), ([L.gob(6)], 0, False), ([], 1, False)):
        s = {"others_on_map": {"threats": [dict(bird)] + more}, "alarm_foes": {"lurk": lurk}}
        P._mark_mounts(s, CFG)
        assert P.small_flier(s["others_on_map"]["threats"][0], CFG) is want


def battle2(cfg=CFG, fate="unknown", **kw):
    """The first day the alarm is over, of the days after the last of them was seen."""
    m = L.up_for(L.ARMY[:30], "30 threat(s) can reach the dwarves")
    s = L.report(0, True, L.ARMY)
    F.note_cycle(s, m, cfg)
    m.last_threat_tick = abs_tick(s)
    return L.over_at(m, 10, cfg=cfg, watch=dict(L.fates(), **{"122": fate}), **kw)


@test("battle 2: 39 of 40 dead, Kib not found (or alive and nowhere listed): over a day later; before, by the quiet rule's three days alone")
def _():
    # (with him alone `_lone_gone` ends it on day 2, and it did not: two hidden ones with him, say; the log doesn't tell what more there was)
    for fate in ("unknown", "here"):
        d = battle2(fate=fate, lurk=2)
        assert d is not None and 1 <= d <= 1.4, (fate, d)
        assert battle2(OFF, fate, lurk=2) is None
    assert battle2(lurk=4) is not None and battle2(lurk=5) is None
    assert battle2(threats=[L.gob(122, can_reach_dwarves=False)]) is None


@test("five of forty not found: no beaten army; dead once is dead, its body cleared away or not")
def _():
    m = L.up_for(L.ARMY[:30], "30 threat(s) can reach the dwarves")
    m.last_threat_tick = abs_tick(L.report(0, True))
    assert L.over_at(m, 10, watch=dict(L.fates(), **{str(100 + i): "unknown" for i in range(5)})) is None
    m = L.up_for(L.ARMY[:3], "3 threat(s) can reach the dwarves")
    three = {str(100 + i): "dead" for i in range(3)}
    F.note_cycle(L.report(300, True, watch=three), m, CFG)
    F.note_cycle(L.report(600, True, watch=dict(three, **{"101": "unknown"})), m, CFG)
    assert m.ext["alarm"]["up"]["foes"]["101"][1] == "dead"


def gallery(now, up=True, layer="Cavern1", inside=(), squads=(), ext=None):
    s = {"caverns": {"choke": {"state": "ready", "hatch": up, "barrier": up, "target": {"id": 19718, "name": "Forgotten Beast"} if up else None}},
         "others_on_map": {"threats": [{"id": 19718, "name": "Forgotten Beast", "layer": layer, "can_reach_dwarves": True}]},
         "entrances": {"intruders_inside": list(inside)}, "military": {"squads": list(squads)}}
    ctx = SimpleNamespace(memory=SimpleNamespace(ext={} if ext is None else ext), cfg=dict(CFG, caverns_choke_on=True, bait_leave_on=True), now=now)
    ps = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": i, "kill": [19718]}, "send", 0) for i in (192, 203, 206, 214, 215)]
    B.gallery_alone(s, ctx, ps, [])
    return ps


@test("the gallery's beast: no kill order on it, one given is called back; out of the cavern, inside, or a quarter day after the bridge: fought")
def _():
    assert gallery(5000) == []
    back = gallery(5000, squads=[{"id": 192, "ai_orders": 1, "orders": 1, "kill_ids": [19718]}])
    assert [p.action for p in back] == [{"type": "squad_orders", "squad_id": 192, "clear": True}]
    assert len(gallery(5000, layer="upper_levels")) == 5 and len(gallery(5000, inside=[19718])) == 5
    ext = {}
    assert gallery(5000, ext=ext) == [] and gallery(5200, up=False, ext=ext) == [] and len(gallery(5400, up=False, ext=ext)) == 5


if __name__ == "__main__":
    if "--table" in sys.argv:
        for name, a in (("ettin, 62 days", ("ettin", ettin([BRIDGE, LID]))), ("swallows, battle 5", ("mounts", swallows))):
            print(name, [(k, days(*a, c).r["alarm"], days(*a, c).log) for k, c in (("before", OFF), ("after", CFG))])
        print("battle 2, days after the last was seen", battle2(OFF), battle2())
        sys.exit(0)
    finish()
