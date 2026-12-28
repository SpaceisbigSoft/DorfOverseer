"""(0.109.1 birdsquads) Agitated birds: the squad that goes, how long it stays, a second crossbow squad.

B, 24 Dec 2026, year 255: its squads as the summer and winter states had them. The crossbow squad (200)
lost six; squad 192 (ten recruits, power 17) was sent in its place seven times; 203, 206, 214 and 215
(power 78 to 125) stayed home. F: "it flies and the party has no crossbows", four times, of its
crossbow squad (205) with 4 of 9 out of bolts.

    python tests/test_1091_birds.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

from planner import Memory, PLANNER_CONFIG, plan, select  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
import planner_birds as PB  # noqa: E402
import planner_fliers as F  # noqa: E402
import planner_hunt as PH  # noqa: E402
import planner_muster as PM  # noqa: E402
import planner_siege as PS  # noqa: E402
import planner_squad_owner as SO  # noqa: E402
from planner_military_squads import _ranged_squad_rule  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, wild_flier_melee_on=False, second_crossbow_squad_on=False)
WAS = dict(CFG, arrivals_birds_on=False)      # (0.110) before package 1.11: tests/test_110_birds_answered.py has the new way
AXES = "Melee, metal armor |weapon:ITEM_WEAPON_AXE_BATTLE"
BOWS = "Crossbows, metal armor"
DAY = 1200


def sq(i, members, melee, ranged=0.0, shoot=0, held=None, **kw):
    held = members if held is None else held
    return dict({"id": i, "name": f"squad {i}", "members": members, "size": 10, "ai_orders": 0, "orders": 0,
                 "uniform": True, "ai_uniform": BOWS if ranged else AXES,
                 "power": {"armed": members, "armored": members, "coverage": 1.0, "in_hand": held,
                           "melee_power": melee, "power": round(melee + ranged, 1), "ranged": shoot,
                           "ranged_power": ranged, "weapons": {"iron": held} if held else {}}}, **kw)


def b255(**bows):
    """B's eight squads, summer 255."""
    return [sq(192, 10, 17.2), sq(200, 7, 4.0, 23.4, 5, **bows), sq(201, 10, 17.9), sq(203, 10, 116.0),
            sq(206, 10, 113.1), sq(214, 9, 95.4), sq(215, 8, 77.8), sq(216, 3, 14.0)]


def bird(i=18971, d=8, **kw):
    return dict({"id": i, "name": "Agitated Giant Sparrow", "agitated": True, "animal": True, "flier": True,
                 "attacks": {"best": "edged", "count": 3, "edge": 3, "latch": 1, "main": 1}, "facts": 1, "facts_v": 2,
                 "great_danger": False, "hostile": True, "invader": False, "layer": "upper_levels", "strength": 1000,
                 "size": 20112, "distance_to_nearest_dwarf": d, "pos": {"x": 110, "y": 100, "z": 172}}, **kw)


def field(b, **kw):
    return dict({"id": b["id"], "name": b["name"], "wild": True, "flier": True, "outside": True, "size": b["size"],
                 "distance": b["distance_to_nearest_dwarf"], "distance_outside": b["distance_to_nearest_dwarf"]}, **kw)


HIT = {"attacking": True, "spot": {"x": 112, "y": 101, "z": 169}}


def fort(squads, birds=(), wild=(), **kw):
    s = copy.deepcopy(BASE)
    s["date"]["season"] = "summer"
    s["civ_alert"] = False
    s["military"]["squads"] = squads
    s["others_on_map"]["threats"] = list(birds)
    s["field_watch"] = {"wild": list(wild), "caravan": [], "merchants": 0}
    s["muster"] = {"squads": {}, "outside": [b["id"] for b in birds]}
    s.pop("hunt", None)
    s.update(kw)
    return s


def wild_rule(s, m=None, cfg=CFG, muster=True):
    m = m if m is not None else Memory()
    props, notes = [], []
    PS._wild_rule(s, m, cfg, props, notes)
    if muster:
        PM.muster_filter(s, m, cfg, props, notes)
    return [p for p in props if p.rule == "wild_hunt"], notes


# --- which squad ------------------------------------------------------------------------------

@test("B 255: a sparrow on a dwarf, the crossbows short of bolts: a veteran squad stands where it struck; "
      "before, the ten recruits went")
def _():
    b = bird()
    s = fort(b255(held=1), [b], [field(b, **HIT)])
    old, _n = wild_rule(copy.deepcopy(s), cfg=OFF)
    assert [p.action["squad_id"] for p in old] == [192], old           # as the journal of 07:47 says
    p, n = wild_rule(s)
    assert len(p) == 1 and p[0].action["squad_id"] == 203, (p, n)
    assert p[0].action["type"] == "squad_station" and p[0].priority == 1, p[0].action
    assert {k: p[0].action[k] for k in "xyz"} == HIT["spot"], p[0].action


@test("B 255: five shooters of skill 5 are too weak for the sparrow alone (3.5x): the veterans; F's 4 of 9 of "
      "skill 13 are strong enough and go")
def _():
    b = bird()
    p, _n = wild_rule(fort(b255(), [b], [field(b, **HIT)]))
    assert [x.action["squad_id"] for x in p] == [203], p
    f = [sq(205, 9, 6.1, 37.6, 4), sq(184, 10, 90.0)]
    p, _n = wild_rule(fort(f, [b], [field(b, **HIT)]))
    assert [(x.action["type"], x.action["squad_id"]) for x in p] == [("squad_orders", 205)], p


@test("a bird only passing over: strong crossbows or nobody, never melee; one that came down: the veterans")
def _():
    b = bird()
    p, n = wild_rule(fort(b255(), [b], [field(b)]), cfg=WAS)
    assert not p and any("no squad free" in x for x in n), (p, n)
    p, _n = wild_rule(fort(b255(), [b], [field(b, reach=True, spot={"x": 110, "y": 100, "z": 169})]))
    assert [x.action["squad_id"] for x in p] == [203], p


@test("no veteran squad: the recruits are never sent alone, the crossbows go as before; thirsty veterans stay; "
      "an older bridge without the spot: a kill order")
def _():
    b = bird()
    green = [sq(192, 10, 17.2), sq(201, 10, 17.9)]
    assert wild_rule(fort(green, [b], [field(b, **HIT)]))[0] == []
    p, _n = wild_rule(fort(green + [sq(200, 7, 4.0, 23.4, 5)], [b], [field(b, **HIT)]), cfg=WAS)
    assert [x.action["squad_id"] for x in p] == [200], p
    p, _n = wild_rule(fort(green + [sq(200, 7, 4.0, 23.4, 5, held=1)], [b], [field(b, **HIT)]))
    assert p == [], p                                         # the muster's stand-in: none
    p, _n = wild_rule(fort([sq(203, 10, 116.0, parched=2), sq(215, 8, 77.8)], [b], [field(b, **HIT)]))
    assert [x.action["squad_id"] for x in p] == [215], p
    p, _n = wild_rule(fort(b255(), [b], [field(b, attacking=True)]))
    assert [(x.action["type"], x.action["squad_id"]) for x in p] == [("squad_orders", 203)], p


@test("a fire breather, webs, a great danger, an invader: no bird of these rules")
def _():
    assert PB.is_bird(bird(), CFG)
    for kw in ({"fire_breather": True}, {"webs": True}, {"great_danger": True}, {"invader": True},
               {"size": 250000}, {"flier": False}, {"breath": ["dust"]}):
        assert not PB.is_bird(bird(**kw), CFG), kw


# --- how long ---------------------------------------------------------------------------------

def sent(m, p, s):
    ok, held = select([p], s, m, CFG)
    assert ok == [p], held


def on_post(m):
    b = bird()
    s = fort(b255(), [b], [field(b, **HIT)])
    [p], _n = wild_rule(s, m)
    sent(m, p, s)
    squads = b255()
    squads[3] = dict(squads[3], ai_orders=1, orders=1, sheltering=True, stationed=dict(HIT["spot"]))   # (as the bridge says it)
    return squads


GOB = {"id": 9, "name": "goblin", "invader": True, "hostile": True, "can_reach_dwarves": True, "size": 60000,
       "distance_to_nearest_dwarf": 20, "layer": "upper_levels", "pos": {"x": 60, "y": 60, "z": 169}}


def posted(s, m, cfg=CFG):
    """The whole plan: (squads called off their post or sent in, the bird orders)."""
    props, _n = plan(s, m, cfg)
    return ({p.action["squad_id"] for p in props if p.rule == "squad_recall" and p.action.get("clear")},
            [(p.action["type"], p.action["squad_id"]) for p in props if p.rule == "wild_hunt"])


@test("a post holds while an agitated flier lives within 60 tiles (no 'no more threats'); over when it is far or "
      "dead, or when they thirst")
def _():
    m = Memory()
    squads = on_post(m)

    def back(birds, sqs=squads, cfg=CFG):
        props = []
        SO.recall_rule(fort(sqs, birds), m, cfg, sqs, props, [])
        return [p.action["squad_id"] for p in props]
    assert back([bird(d=55)]) == [] and back([bird(i=5, d=40)]) == []
    assert back([bird(d=75)]) == [203] and back([]) == [203]
    dry = copy.deepcopy(squads)
    dry[3]["parched"] = 1
    assert back([bird(d=10)], dry) == [203]
    assert back([bird(d=10)], cfg=OFF) == [203]


@test("a squad on its kill order is not called back while its bird is within 60 tiles (0.110: 25, no chase "
      "after one up and away); before, after 90 s")
def _():
    m = Memory()
    s = fort(b255(), [bird()])
    sent(m, Proposal("wild_hunt", {"type": "squad_orders", "squad_id": 203, "kill": [18971]}, "a sparrow", 1), s)
    squads = b255()
    squads[3] = dict(squads[3], ai_orders=1, orders=1, kill_ids=[18971])
    r = SO.owners(m)["203"]

    def back(d, cfg):
        r["seen"] = r["t"] = 1000.0
        s = fort(squads, [bird(d=d)], wall_time=6000.0)
        props = []
        SO.recall_rule(s, m, cfg, squads, props, [])
        return [p.action["squad_id"] for p in props]
    assert back(55, OFF) == [203] and back(55, WAS) == [] and back(75, WAS) == [203]
    assert back(20, CFG) == [] and back(55, CFG) == [203]


@test("a bird by the post: no second squad; one far from it: another veteran, and with two out the older post moves")
def _():
    m = Memory()
    squads = on_post(m)
    b = bird()
    p, n = wild_rule(fort(squads, [b], [field(b, **HIT)]), m)
    assert p == [] and any("stands guard there already" in x for x in n), (p, n)
    far = {"attacking": True, "spot": {"x": 170, "y": 60, "z": 161}}
    s = fort(squads, [b], [field(b, **far)])
    p, _n = wild_rule(s, m)
    assert [x.action["squad_id"] for x in p] == [206] and p[0].action["x"] == 170, p
    one = dict(CFG, wild_flier_posts=1)
    p, n = wild_rule(s, m, one)
    assert p == [] and any("just been sent" in x for x in n), (p, n)
    later = copy.deepcopy(s)
    later["date"]["tick"] += 700
    p, _n = wild_rule(later, m, one)
    assert [(x.action["squad_id"], x.action["x"]) for x in p] == [(203, 170)], p


@test("plan(): a were the melee squads are kept from, or invaders outside the gates: the post is called in, no "
      "filter drops that, and none is posted again; a bird alone: it stays")
def _():
    were = {"id": 700, "name": "Weregiraffe", "hostile": True, "transformed": True, "were_curse": True, "size": 200000,
            "strength": 2000, "can_reach_dwarves": None, "distance_to_nearest_dwarf": 10, "layer": "upper_levels",
            "pos": {"x": 60, "y": 60, "z": 169}}
    b = bird()
    for foes, want in (([], set()), ([were], {203}), ([dict(GOB, id=900 + i, can_reach_dwarves=False) for i in range(20)], {203})):
        m = Memory()
        squads = on_post(m)
        back, orders = posted(fort(squads, [b] + foes, [field(b, **HIT)]), m)
        assert back == want and not orders, (len(foes), back, orders)
    assert wild_rule(fort(b255(held=1), [b] + [dict(GOB, can_reach_dwarves=False)], [field(b, **HIT)]))[0] == []
    assert wild_rule(fort(b255(), [b] + [dict(GOB, can_reach_dwarves=False)], [field(b, **HIT)]), cfg=WAS)[0][0].action[
        "squad_id"] == 200                    # invaders outside: crossbows as before, no veterans posted


@test("a bird that is not agitated, or in no threats row: the post at it holds while it strikes; a flier in the "
      "caverns holds none")
def _():
    m = Memory()
    squads = on_post(m)
    b = bird(agitated=None)

    def back(birds, wild):
        props = []
        SO.recall_rule(fort(squads, birds, wild), m, CFG, squads, props, [])
        return [p.action["squad_id"] for p in props]
    assert back([], [field(b, **HIT)]) == [] and back([b], [field(b, reach=True)]) == []
    assert back([], [field(b)]) == [203]
    assert back([bird(d=50, layer="Cavern1")], []) == [203]


@test("a squad let off its post to rest is not posted again: the next veterans take the turn")
def _():
    m = Memory()
    b = bird()
    s = fort(b255(held=1), [b], [field(b, **HIT)])
    m.shelter_rest = {"203": abs_tick(s) + DAY, "206": abs_tick(s) - 1}
    assert [p.action["squad_id"] for p in wild_rule(s, m)[0]] == [206]
    assert PB.stand_in(s, b255(), [b], CFG, m)["id"] == 206


@test("a squad standing elsewhere than its record says is not on our post")
def _():
    m = Memory()
    squads = on_post(m)
    assert [q["id"] for q, _a, _t in PB.posts(fort(squads), m)] == [203]
    squads[3]["stationed"] = {"x": 1, "y": 2, "z": 3}
    assert PB.posts(fort(squads), m) == []


@test("three birds on the ground (the alarm up for them): the veterans, as in the air, not the crossbow squad with "
      "one weapon; with the switch off as before")
def _():
    bs = [bird(i, can_reach_dwarves=True) for i in (1, 2, 3)]
    for alarm in (False, True):
        s = fort(b255(held=1), bs, [field(b, reach=True, **HIT) for b in bs], civ_alert=alarm)
        props, _n = plan(copy.deepcopy(s), Memory())
        sent_ = [(p.rule, p.action["type"], p.action["squad_id"]) for p in props
                 if p.rule in ("squad_attack", "wild_hunt") and "squad_id" in p.action]
        assert sent_ == [("wild_hunt", "squad_station", 203)], (alarm, sent_)
        props, _n = plan(copy.deepcopy(s), Memory(), OFF)
        assert not [p for p in props if p.rule == "wild_hunt"], alarm


@test("a caravan in a fort of two squads: the only squad fit to guard it goes for a dwarf under attack, not for a bird "
      "that only came down, nor while the caravan is attacked; posted already, it comes back for that")
def _():
    b = bird()
    two = [sq(200, 7, 4.0, 23.4, 1, held=1), sq(203, 10, 116.0)]
    s = fort(two, [b], [field(b, **HIT)])
    assert [p.action["squad_id"] for p in wild_rule(copy.deepcopy(s))[0]] == [203]
    s["field_watch"]["merchants"] = 5
    p, n = wild_rule(copy.deepcopy(s))
    assert [(x.action["type"], x.action["squad_id"]) for x in p] == [("squad_station", 203)], (p, n)
    hit = copy.deepcopy(s)
    hit["field_watch"]["caravan"] = [{"id": 800, "name": "goblin", "distance": 5, "outside": True}]
    down = fort(two, [b], [field(b, reach=True, spot=HIT["spot"])])
    down["field_watch"]["merchants"] = 5
    for x in (hit, down):
        p, n = wild_rule(x)
        assert p == [] and any("stays in for the caravan" in y for y in n), (p, n)
    m = Memory()
    squads = [q for q in on_post(m) if q["id"] == 203] + two[:1]
    s = fort(squads, [b], [field(b, **HIT)])
    s["field_watch"].update(merchants=5, caravan=[{"id": 800, "name": "goblin", "distance": 5, "outside": True}])
    props = []
    PB.release(s, m, CFG, props)
    assert [p.action["squad_id"] for p in props] == [203] and "caravan" in props[0].reason, props
    s["field_watch"]["caravan"][0]["distance"] = 30
    props = []
    PB.release(s, m, CFG, props)
    assert props == []


@test("a gathering squad short of weapons does not hold back the ready one its rule finds")
def _():
    at = {"x": 31, "y": 140, "z": 173}
    a = sq(200, 7, 4.0, 23.4, 1, held=1, ai_orders=1, orders=1, sheltering=True, stationed=at)
    s = fort([a, sq(203, 10, 116.0)])
    s["field_watch"].update(merchants=5, caravan=[{"id": 800, "name": "goblin", "distance": 5, "outside": True}])
    m = Memory()
    PM._book(m)["m"] = {"caravan_guard": {"t": PM._wall(s) - 5, "at": at, "limit": 20, "stage": "gather",
                                          "squads": [200], "kill": [800], "why": "x", "rule": "caravan_guard", "pri": 1}}
    p = Proposal("caravan_guard", {"type": "squad_orders", "squad_id": 203, "kill": [800]}, "a goblin", 1)
    props = [p]
    PM.muster_filter(s, m, CFG, props, [])
    assert [x.action["squad_id"] for x in props if x.action.get("squad_id") == 203], [x.action for x in props]


@test("an enemy that is no bird in reach: the post is given up for it")
def _():
    m = Memory()
    squads = on_post(m)
    gob = GOB
    props = []
    PB.release(fort(squads, [bird()]), m, CFG, props)
    assert props == []
    PB.release(fort(squads, [bird(), gob]), m, CFG, props)
    assert [(p.action["squad_id"], p.action.get("clear")) for p in props] == [(203, True)], props


@test("plan() whole: the post's order comes out of it, and no recall of it beside")
def _():
    b = bird()
    props, _n = plan(fort(b255(), [b], [field(b, **HIT)]), Memory())
    w = [p for p in props if p.rule == "wild_hunt"]
    assert [(p.action["type"], p.action["squad_id"]) for p in w] == [("squad_station", 203)], w


# --- the hunts ----------------------------------------------------------------------------------

def hunt(kills=None, since=4 * DAY, d=30, shoot=4, m=None, cfg=CFG, half=False, **row):
    b = bird(d=d, **({"kills": kills} if kills else {}))
    now = abs_tick(fort([]))
    t = dict(b, region="surface", why="danger", kinds=[], near_workers=0, kill_ok=True,
             route={"ok": True, "length": 60, "blocked_by": "none"})
    home = [{"id": 205, "name": "bows", "soldiers": 9, "power": 43.7, "armed": 9, "melee_power": 6.1,
             "ranged_power": 37.6, "ranged": half, "at_home": False, "hunting": b["id"], "sheltering": False}]
    s = fort([sq(205, 9, 6.1, 37.6, shoot, ai_orders=1, orders=1, kill_ids=[b["id"]])], [b],
             hunt={"targets": [t], "squads": home, "history": [], "hunts": [dict(
                 {"squad_id": 205, "target_id": b["id"], "since_tick": now - since, "soldiers_at_start": 9,
                  "soldiers_now": 9, "wounded": 0, "target_alive": True}, **row)]})
    m = m if m is not None else Memory()
    props, notes = [], []
    PH._hunt_rule(s, dict(cfg), props, notes, m)
    return [p for p in props if p.action["type"] == "hunt_recall"], m, s, notes


@test("F: 4 of its 9 crossbow soldiers have bolts left: no 'no crossbows' (four hunts were); 2 of 9: back for "
      "bolts, the bird not given up")
def _():
    r, m, _s, n = hunt(since=DAY)
    assert r == [] and not PH.hunt_seen(m).get("off"), (r, n)
    r, m, _s, _n = hunt(since=DAY, shoot=2)
    assert len(r) == 1 and "2 of its crossbow soldiers have bolts" in r[0].reason, r
    assert "no crossbows" not in r[0].reason and not PH.hunt_seen(m).get("off"), m.hunt_seen


@test("a killer near the dwarves: the hunt goes on past 3 days (6 at most), and is rested, never given up")
def _():
    r, _m, _s, _n = hunt()
    assert len(r) == 1 and "over 3 days" in r[0].reason, r
    assert hunt(kills=2)[0] == [] and len(hunt(kills=2, d=90)[0]) == 1
    m = Memory()
    for _i in range(4):
        r, _m, s, _n = hunt(kills=2, since=7 * DAY, m=m)
        assert len(r) == 1 and "over 6 days" in r[0].reason and "not hunted again" not in r[0].reason, r
    assert m.hunt_seen["off"]["18971"]["why"] == "time", m.hunt_seen
    r, _m, s, _n = hunt(kills=2, since=DAY, m=m, soldiers_now=5)          # a lost hunt too
    assert "are lost" in r[0].reason and m.hunt_seen["off"]["18971"]["why"] == "time", (r, m.hunt_seen)
    m.hunt_seen["off"]["18971"] = {"tick": abs_tick(s) - 6 * DAY, "why": "reach", "tries": 2}   # an older mark
    assert PH.hunt_off_ids(s, m, CFG) == {} and PH.hunt_off_ids(s, m, OFF) == {18971: "reach"}


@test("a harmless bird out of reach twice is still given up, as before")
def _():
    m = Memory()
    hunt(m=m)
    r, _m, _s, _n = hunt(m=m, since=5 * DAY)                             # (0.118: another hunt, not one recall asked twice)
    assert "not hunted again" in r[0].reason and m.hunt_seen["off"]["18971"]["why"] == "reach", r


# --- the second crossbow squad --------------------------------------------------------------------

TEMPLATES = ["Melee, leather armor", "Melee, metal armor", "Crossbows, leather armor", "Crossbows, metal armor"]


def full255():
    """(0.119) ...its crossbow squad full: no second one before that."""
    return [dict(q, members=10) if q["id"] == 200 else q for q in b255()]


def uniforms(squads, birds, m, cfg=CFG, later=0, made=(200,), bows=20, bolts=300):
    s = fort(squads, birds)
    s["date"]["year"] += later
    props = []
    _ranged_squad_rule(s, {"crossbows_total": bows, "bolts": bolts}, squads, TEMPLATES, cfg, props, list(made), False, m, {})
    return [(p.action["squad_id"], bool(p.action.get("ranged"))) for p in props if p.rule == "uniform"]


@test("a killer bird or a flock of three: the green squad 201 becomes a second crossbow squad (never the first "
      "squad or a veteran one), kept a year, then given back")
def _():
    m = Memory()
    made = [q["id"] for q in b255()]
    assert uniforms(full255(), [bird()], m) == []
    assert uniforms(full255(), [bird(kills=1)], m, OFF) == []
    flock = [bird(1), bird(2), bird(3)]

    def gone(squads, birds, m, **kw):                                        # (0.119) nobody changes his arms with them about: once they went
        assert uniforms(squads, birds, m, **kw) == []
        return uniforms(squads, [], m, **kw)
    assert gone(full255(), flock, Memory()) == [(201, True)]
    # (0.119) the first of 7 in 10 places, or no crossbows or bolts for the second: nobody lays his axe down
    assert gone(b255(), flock, Memory()) == []
    assert gone(full255(), flock, Memory(), bows=19) == gone(full255(), flock, Memory(), bolts=199) == []
    m = Memory()
    assert gone(full255(), [bird(kills=1)], m, made=made) == [(201, True)]
    two = b255()
    two[2] = dict(sq(201, 10, 5.0, 12.0, 3))
    assert uniforms(two, [], m, made=[200, 201]) == []                       # the birds gone: kept
    assert uniforms(two[1:4], [], m, made=[200, 201]) == []                  # one squad fewer: kept
    assert uniforms(two, [], m, later=2, made=[200, 201]) == [(201, False)]  # a year on: the second gives back
    only_vets = [q for q in full255() if q["id"] in (200, 203, 206, 214, 215)]
    assert gone(only_vets, flock, Memory(), made=[200, 203, 206, 214, 215]) == []


# --- with the defence and the alarm ------------------------------------------------------------------

def all_policy(s):
    s = copy.deepcopy(s)
    s["settings"]["attack_policy"] = "all"
    return s


def orders_of(s, m=None, cfg=CFG):
    props, _n = plan(s, m or Memory(), cfg)
    return [(p.rule, p.action["type"], p.action["squad_id"], p.action.get("kill")) for p in props
            if p.rule in ("squad_attack", "wild_hunt") and "squad_id" in p.action]


@test("attack policy 'all': one bird on a dwarf and one in the air, the alarm up: the veterans posted, no order of the "
      "defence at birds; a goblin with them stays the defence's")
def _():
    a, b = bird(1, 5), bird(2, 20, pos={"x": 130, "y": 100, "z": 172})
    s = all_policy(fort(b255(held=1), [a, b], [field(a, **HIT), field(b)], civ_alert=True))
    m = Memory()
    F.note(s, m, CFG)
    got = orders_of(s, m)
    assert [x[:3] for x in got] == [("wild_hunt", "squad_station", 203)], got
    s = all_policy(fort(b255(held=1), [a, b, dict(GOB)], [field(a, **HIT), field(b)], civ_alert=True))
    m = Memory()
    F.note(s, m, CFG)
    got = [x for x in orders_of(s, m) if x[0] == "squad_attack"]
    assert got and all(x[3] in (None, [9]) for x in got), got


@test("the defence keeps the great, the burning, bird folk and a bird inside the fort; switched off, or the wildlife "
      "hunts off, all of them")
def _():
    rows = [bird(1), bird(2, great_danger=True), bird(3, fire_breather=True), bird(4, animal=None), bird(5),
            bird(6, size=120)]
    s = fort(b255(), rows)
    s["entrances"]["intruders_inside"] = [5]
    ids = [1, 2, 3, 4, 5, 6]
    assert PB.not_the_defences(s, CFG, ids) == {1} and PB.not_the_defences(s, OFF, ids) == set()
    s["settings"]["wildlife_hunts"] = False
    assert PB.not_the_defences(s, CFG, ids) == set()


@test("a bird the alarm is up for, 50 tiles from anybody: the strong crossbows go, no veteran is posted there")
def _():
    named = 'Kithang "Scarcered", Agitated Giant Sparrow'
    b = bird(1, 50, name=named, can_reach_dwarves=True)
    for squads, want in (([sq(200, 9, 10.0, 90.0, 9), sq(203, 10, 116.0)], [200]), (b255(), [])):
        s = all_policy(fort(squads, [b], civ_alert=True))
        m = Memory()
        F.note(s, m, CFG)
        got = orders_of(s, m, WAS)
        assert [x[2] for x in got] == want, got


@test("select(): a kill order at a bird whose squad is taken goes to a veteran squad, never the recruits; at a wolf "
      "to the first free one, as before")
def _():
    from planner_select import free_squad_for
    for who, want in ((bird(), 203), (bird(flier=False, name="wolf"), 192)):
        s = fort(b255(), [who])
        p = Proposal("squad_attack", {"type": "squad_orders", "squad_id": 200, "kill": [who["id"]]}, "x", 0)
        assert free_squad_for(p, {200: p}, s, CFG, {200}, Memory())["id"] == want, who["name"]
    s = fort([q for q in b255() if q["id"] in (192, 200, 201)], [bird()])
    p = Proposal("squad_attack", {"type": "squad_orders", "squad_id": 200, "kill": [18971]}, "x", 0)
    assert free_squad_for(p, {200: p}, s, CFG, {200}, Memory()) is None


@test("ravens of 120 are no flock and hold up no draft, unless one has killed")
def _():
    from planner_draft_fight import danger_here
    tiny = [bird(i, 10, size=120, name="Agitated Raven") for i in (1, 2, 3)]
    s = fort(b255(), tiny)
    assert PB.agitated(s, CFG) == [] and uniforms(b255(), tiny, Memory()) == []
    assert "near the dwarves" not in danger_here(s, CFG)
    tiny[0]["kills"] = 1
    s = fort(b255(), tiny)
    assert len(PB.agitated(s, CFG)) == 1 and "Raven" in danger_here(s, CFG)


@test("a hunt is not called home because birds are in reach: nobody else goes for them; a goblin in reach does call it")
def _():
    _r, _m, s, _n = hunt(since=DAY)
    s = copy.deepcopy(s)
    s["others_on_map"]["threats"].append(bird(77, 8, can_reach_dwarves=True))
    F.note(s, Memory(), CFG)

    def back(s):
        props = []
        PH._hunt_rule(s, dict(CFG), props, [], Memory())
        return [p.action["type"] for p in props]
    assert "hunt_recall" not in back(s)
    s["others_on_map"]["threats"].append(dict(GOB, invader=False))
    assert "hunt_recall" in back(s)


@test("bolts short: the first crossbow squad's bolts are ordered before the second one's crossbows; with the bolts there "
      "or on their way, the crossbows")
def _():
    two = [sq(200, 10, 10.0, 40.0, 9), sq(201, 10, 5.0, 12.0, 0), sq(203, 10, 116.0), sq(206, 10, 113.0)]

    def recipes(bolts, m, orders=()):
        s = fort(two)
        s["buildings"]["workshops"] = dict(s["buildings"].get("workshops") or {}, Bowyers=1)
        s["stocks"] = dict(s.get("stocks") or {}, wood=300)
        s["orders"] = list(orders)
        g = {"soldiers": 40, "armed": 30, "ranged_armed": 10, "spare_crossbows": 0, "crossbows_total": 10, "bolts": bolts,
             "bars": {}, "forges": 0}
        s["military"]["gear"] = g
        props = []
        _ranged_squad_rule(s, g, two, TEMPLATES, CFG, props, [200, 201], False, m, {})
        return [p.action["recipe"] for p in props if p.action.get("type") == "work_order"
                and "quiver" not in p.action["recipe"]]
    m = Memory()
    uniforms(full255(), [bird(kills=1)], m)
    uniforms(full255(), [], m)
    assert m.ext["birds"]["second"] == 201
    assert recipes(150, m) == ["wooden_bolts"], recipes(150, m)
    assert recipes(500, m) == ["wooden_crossbow"]
    assert recipes(150, m, [{"id": 1, "recipe": "wooden_bolts", "amount_left": 5, "by_ai": True}]) == ["wooden_crossbow"]


@test("a crossbow squad called to eat is not gathered again the same day; after that it is")
def _():
    at = {"x": 31, "y": 140, "z": 173}
    ext = {}

    def left(wall, parched):
        s = fort([sq(200, 7, 4.0, 23.4, 5, **({"parched": 2} if parched else {}))], wall_time=wall)
        p = Proposal("squad_attack", {"type": "squad_station", "squad_id": 200, **at, "what": SO.MUSTER_WHAT}, "x", 0)
        props = [p]
        SO.rest_filter(s, ext, CFG, props, [])
        return props == [p]
    assert left(1000.0, False) and not left(1003.0, True) and not left(1006.0, False) and left(1200.0, False)


# --- the bridge -------------------------------------------------------------------------------------

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

if LuaRuntime is not None:
    @test("field_watch: a flier's spot is the dwarf it went for, else the ground under it; none where nobody walks")
    def _():
        from lua_modules_util import module_src
        src = (ROOT / "tests" / "test_siege.py").read_text(encoding="utf-8")
        fake = re.search(r'^FAKE = r"""(.*?)"""', src, re.S | re.M).group(1)
        lua = LuaRuntime(unpack_returned_tuples=True)
        env, _w = lua.execute(fake, module_src("ai-siege.lua"))
        spot = lua.execute("""local env = ...
            env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
            env.dfhack.maps.getWalkableGroup = function(p) return (p.z == 100 and p.x < 50) and 3 or (p.z == 100 and 8 or 0) end
            return function(x, z, target)
                local cits = {[1] = {pos = {x = 22, y = 5, z = 100}}}
                local p = env.flier_spot({opponent = {unit_id = target}}, {x = x, y = 5, z = z}, cits, {[3] = true})
                return p and (p.x .. ',' .. p.z) or 'none'
            end""", env)
        assert spot(25, 104, 1) == "22,100"          # beside the dwarf
        assert spot(40, 104, 1) == "40,100"          # he is far off now: under the bird
        assert spot(25, 104, -1) == "25,100" and spot(60, 104, -1) == "none" and spot(25, 130, -1) == "none"


if __name__ == "__main__":
    finish()
