"""(0.106 muster) Squads have owners, gather before they go, and only the armed go.

The 5 Dec run (tests/fixtures/f106/muster.json, trimmed from its journals and
states): 66 squads called back "no more threats" within two minutes of being
sent; C's cyclops and squads.

    python tests/test_106_muster.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, skip  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import actuator_claims  # noqa: E402
import planner_muster as MU  # noqa: E402
import planner_squad_owner as SO  # noqa: E402
from planner import Memory, PLANNER_CONFIG, select  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
from planner_military_threats import _fight_outcome, _note_fight, fight_or_hide  # noqa: E402

FX = json.loads((ROOT / "tests" / "fixtures" / "f106" / "muster.json").read_text(encoding="utf-8"))
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, squadown_on=False, muster_on=False)
ARMED = {"power": 60, "melee_power": 60, "ranged_power": 0, "armed": 10, "armored": 10, "coverage": 0.8,
         "ranged": 0, "weapons": {"iron": 10}}


def squad(i, **kw):
    return dict({"id": i, "members": 10, "size": 10, "ai_orders": 0, "orders": 0, "power": dict(ARMED)}, **kw)


def fort(squads, threats=(), wild=(), wall=1000.0):
    s = copy.deepcopy(BASE)
    s["date"]["season"] = "spring"
    s["military"]["squads"] = squads
    s["military"]["soldiers"] = sum(q["members"] for q in squads)
    s["others_on_map"]["threats"] = list(threats)
    s["field_watch"] = {"wild": list(wild), "caravan": []}
    s["entrances"] = {"scanned": True, "entrances": [{"id": 3, "kind": "surface", "lid": True, "sealed": True,
                                                       "x": 108, "y": 149, "z": 170}]}
    s["wall_time"] = wall
    s["muster"] = {"squads": {}, "outside": [t["id"] for t in threats if not t.get("inside")]}
    return s


def order(a) -> dict:
    """How the report shows a squad on this order."""
    t = a["type"]
    if t == "squad_orders":
        return {"ai_orders": 1, "orders": 1, "kill_ids": list(a["kill"])}
    if t == "squad_station":
        return {"ai_orders": 1, "orders": 1, "sheltering": True, "stationed": {k: a[k] for k in ("x", "y", "z")}}
    return {"ai_orders": 1, "orders": 1, "guarding": True}


def sent(m, p, at):
    """The planner's own way an order goes (select), at this real second."""
    old, actuator_claims._clock = actuator_claims._clock, lambda: at
    try:
        ok, held = select([p], fort([squad(i) for i in actuator_claims.ordered_squads(p.action)], wall=at), m, CFG)
        assert ok == [p], held
    finally:
        actuator_claims._clock = old


def recall(s, m, cfg=CFG):
    props, notes = [], []
    SO.recall_rule(s, m, cfg, s["military"]["squads"], props, notes)
    return {p.action["squad_id"] for p in props}, notes


# --- 1. owners ------------------------------------------------------------------------------

@test("replay, 5 Dec: 66 squads called back within 2 minutes of being sent; now only the ones whose job is over")
def _():
    old, new, by = 0, 0, {}
    for r in FX["reversals"]:
        a = dict(r["action"])
        sid = r["squad"]
        if a["type"] == "squad_orders":
            a["squad_id"] = sid
        m = Memory()
        if r["rule"] == "archer_post":
            a.setdefault("entrance_id", 1)
        sent(m, Proposal(r["rule"], a, "as sent on 5 Dec", 0), 1000.0)
        q = squad(sid, **order(a), kill_dead=r["dead"] or None)
        # B's titan stood outside the gates the whole while; the others' targets were in no list any more
        s = fort([q], [FX["titan"]] if r["rule"] == "archer_post" else [], wall=1000.0 + r["gap"])
        old += len(recall(s, m, OFF)[0])
        n = len(recall(s, m)[0])
        new += n
        by.setdefault(r["rule"], [0, 0])
        by[r["rule"]][0] += 1
        by[r["rule"]][1] += n
    print("        replay:", old, "->", new, by)
    assert old == len(FX["reversals"]) == 66, old
    assert by["archer_post"] == [28, 0], by          # the besieger was still there
    assert by["squad_attack"][1] == 0, by
    dead = sum(1 for r in FX["reversals"] if r["action"].get("kill") and set(r["action"]["kill"]) <= set(r["dead"]))
    # whether the intruder had been seen isn't in the journals: taken as over, so its six recalls stand
    assert new == dead + by["intruder_guard"][0], (new, dead, by)


@test("each order writes its owner, purpose and end condition; the recall and a refusal take it back")
def _():
    m = Memory()
    sent(m, Proposal("wild_hunt", {"type": "squad_orders", "squad_id": 7, "kill": [50]}, "a wolf", 1), 1000.0)
    r = SO.owners(m)["7"]
    assert (r["rule"], r["what"], r["ids"]) == ("wild_hunt", "kill", [50]) and "dead" in r["end"], r
    post = {"type": "archer_post", "entrance_id": 1, "squads": [7]}
    sent(m, Proposal("archer_post", post, "besiegers", 0), 1010.0)
    assert SO.owners(m)["7"]["rule"] == "archer_post"
    SO.note_answer(m, post, {"ok": False})
    assert SO.owners(m)["7"]["rule"] == "wild_hunt", SO.owners(m)      # its order still stands in the game
    json.dumps(m.claims)
    sent(m, Proposal("squad_recall", {"type": "squad_orders", "squad_id": 7, "clear": True}, "back", 1), 1020.0)
    SO.note_answer(m, {"type": "squad_orders", "squad_id": 7, "clear": True}, {"ok": True})
    assert SO.owners(m) == {}


@test("end conditions: target dead, held off by the gates, long unseen: called; alive near the dwarves or unread: not; thirsty: always")
def _():
    m = Memory()
    sent(m, Proposal("wild_hunt", {"type": "squad_orders", "squad_id": 7, "kill": [50]}, "a wolf", 1), 1000.0)
    q = squad(7, ai_orders=1, orders=1, kill_ids=[50])
    wolf = {"id": 50, "name": "Wolf", "distance": 10, "distance_outside": 10, "reach": True, "size": 40000}
    assert recall(fort([q], wild=[wolf], wall=1300.0), m)[0] == set()
    assert SO.owners(m)["7"]["seen"] == 1300.0
    assert recall(fort([q], wall=1360.0), m)[0] == set()
    assert recall(fort([q], wall=1400.0), m)[0] == {7}                      # 100 s unseen
    assert recall(fort([dict(q, kill_dead=[50])], wall=1310.0), m)[0] == {7}
    assert recall(fort([dict(q, parched=2)], wall=1310.0), m)[0] == {7}
    s = fort([q], wall=9000.0)
    s["_errors"] = {"others_on_map": "timeout"}
    assert recall(s, m)[0] == set()
    m2 = Memory()
    sent(m2, Proposal("squad_attack", {"type": "squad_orders", "squad_id": 7, "kill": [16485]}, "t", 0), 1000.0)
    held = squad(7, ai_orders=1, orders=1, kill_ids=[16485])
    assert recall(fort([held], [FX["titan"]], wall=1010.0), m2)[0] == {7}   # the gates have it


@test("the archer post ends with the siege; a squad off to drink isn't posted again at once")
def _():
    m = Memory()
    sent(m, Proposal("archer_post", {"type": "archer_post", "entrance_id": 1, "squads": [204]}, "t", 0), 1000.0)
    q = squad(204, ai_orders=1, orders=1, guarding=True)
    assert recall(fort([q], [FX["titan"]], wall=2500.0), m)[0] == set()
    assert recall(fort([q], wall=2500.0), m)[0] == {204}
    ext, notes = {}, []
    p = [Proposal("archer_post", {"type": "archer_post", "entrance_id": 1, "squads": [204]}, "t", 0)]
    SO.rest_filter(fort([squad(204, parched=3)], wall=2510.0), ext, CFG, p, notes)
    assert p == [] and notes
    p = [Proposal("archer_post", {"type": "archer_post", "entrance_id": 1, "squads": [204, 205]}, "t", 0)]
    SO.rest_filter(fort([squad(204), squad(205)], wall=2540.0), ext, CFG, p, notes)
    assert p[0].action["squads"] == [205], p[0].action
    p = [Proposal("archer_post", {"type": "archer_post", "entrance_id": 1, "squads": [204]}, "t", 0)]
    SO.rest_filter(fort([squad(204)], wall=2600.0), ext, CFG, p, notes)
    assert len(p) == 1


# --- 2. readiness -----------------------------------------------------------------------------

@test("ready counts weapons held, and for crossbows bolts carried; an older bridge as before")
def _():
    given = dict(ARMED, weapons=None)
    given.pop("weapons")
    assert MU.ready_n(squad(1, power=given)) == 0                 # 10 "armed", none in hand (F, 17 Granite)
    assert not MU.may_go(squad(1, power=given), CFG)
    assert MU.ready_n(squad(1, power=dict(ARMED, weapons={"iron": 2, "steel": 2}))) == 4
    xbow = squad(2, ai_uniform="Crossbows, metal armor", power=dict(ARMED, weapons={"wood": 9}, ranged=2))
    assert MU.ready_n(xbow) == 2 and not MU.may_go(xbow, CFG)
    assert MU.ready_n(squad(3, power={"power": 60, "armed": 10})) == 10
    c = {q["id"]: MU.ready_n(q) for q in FX["c_squads"]}
    assert c == {182: 10, 198: 8, 204: 9, 206: 9, 211: 0}, c
    v = MU.held_view(squad(1, power=given))
    assert v["power"]["power"] == 24.0 and squad(1)["power"]["power"] == 60


# --- 3. the muster ----------------------------------------------------------------------------

def attack(squads, kill, rule="squad_attack", pri=0):
    return [Proposal(rule, {"type": "squad_orders", "squad_id": q["id"], "kill": list(kill)}, "enemies outside", pri)
            for q in squads]


def cycle(m, squads, threats, wall, wild=(), rule="squad_attack", cfg=CFG, sec=None, kill=None):
    s = fort(squads, threats, wild, wall)
    if sec:
        s["muster"]["squads"] = sec
    ids = kill or [t["id"] for t in list(threats) + list(wild)]
    MU.note_cycle(s, m, cfg)
    props, notes = attack(squads if rule == "squad_attack" else squads[:1], ids, rule), []
    MU.muster_filter(s, m, cfg, props, notes)
    return props, notes


def kinds(props):
    return sorted((p.action["type"], p.action.get("squad_id")) for p in props)


FAR = dict(FX["cyclops"], distance_to_nearest_dwarf=90)


@test("C's cyclops: the squads gather at one spot inside, then go together; before, each went alone at once")
def _():
    m, sq = Memory(), [squad(1), squad(2), squad(3)]
    MU._book(m)["last"] = 986.0
    p, notes = cycle(m, sq, [FAR], 1000.0)
    assert kinds(p) == [("squad_station", 1), ("squad_station", 2), ("squad_station", 3)], kinds(p)
    assert len({(x.action["x"], x.action["y"], x.action["z"]) for x in p}) == 1
    at = {k: p[0].action[k] for k in "xyz"}
    on = [dict(q, ai_orders=1, orders=1, sheltering=True, stationed=at) for q in sq]
    # 14 s on, the last still on its way: they wait
    p, _n = cycle(m, on, [FAR], 1014.0, sec={"1": {"n": 10, "near": 10}, "2": {"n": 10, "near": 3}, "3": {"n": 10, "near": 2}})
    assert p == [], kinds(p)
    # the next cycle would pass the limit: they go, all in the same cycle
    p, _n = cycle(m, on, [FAR], 1028.0)
    assert kinds(p) == [("squad_orders", 1), ("squad_orders", 2), ("squad_orders", 3)], kinds(p)
    # off: the orders as they were
    q = attack(sq, [FAR["id"]])
    MU.muster_filter(fort(sq, [FAR]), Memory(), OFF, q, [])
    assert kinds(q) == [("squad_orders", 1), ("squad_orders", 2), ("squad_orders", 3)]


@test("they set out as soon as they stand together")
def _():
    m, sq = Memory(), [squad(1), squad(2)]
    p, _n = cycle(m, sq, [FAR], 1000.0)
    at = {k: p[0].action[k] for k in "xyz"}
    on = [dict(q, ai_orders=1, orders=1, sheltering=True, stationed=at) for q in sq]
    p, _n = cycle(m, on, [FAR], 1010.0, sec={"1": {"n": 10, "near": 9}, "2": {"n": 10, "near": 8}})
    assert kinds(p) == [("squad_orders", 1), ("squad_orders", 2)], kinds(p)


@test("the wait never passes the limit, whatever the cycle's length; a dwarf in danger: the shorter one")
def _():
    for near, limit in ((90, CFG.get("muster_limit_s", 30)), (10, CFG.get("muster_hurry_s", 20))):
        for step in (3, 7, 14, 17, 25, 40):
            m, sq, t = Memory(), [squad(1), squad(2)], 1000.0
            MU._book(m)["last"] = t - step
            foe, start = dict(FAR, distance_to_nearest_dwarf=near), t
            for _i in range(40):
                p, _n = cycle(m, sq, [foe], t)
                if any(x.action["type"] == "squad_orders" for x in p):
                    break
                for x in p:
                    q = next(q for q in sq if q["id"] == x.action["squad_id"])
                    q.update(ai_orders=1, orders=1, sheltering=True, stationed={k: x.action[k] for k in "xyz"})
                t += step
            assert t - start <= limit, (near, step, t - start)
            assert kinds(p) == [("squad_orders", 1), ("squad_orders", 2)]


@test("no waiting: an enemy inside, one at the spot, a changed dwarf, a small animal, a squad already out")
def _():
    sq = [squad(1), squad(2)]
    both = [("squad_orders", 1), ("squad_orders", 2)]
    assert kinds(cycle(Memory(), sq, [dict(FAR, inside=True)], 1000.0)[0]) == both
    assert kinds(cycle(Memory(), sq, [dict(FAR, pos={"x": 110, "y": 145, "z": 170})], 1000.0)[0]) == both
    assert kinds(cycle(Memory(), sq, [], 1000.0, kill=[777])[0]) == both          # no threat row
    skink = {"id": 70, "name": "Urist, Wereskink", "transformed": True, "kinds": ["NightCreature"], "size": 300000,
             "can_reach_dwarves": True, "distance_to_nearest_dwarf": 1, "pos": {"x": 10, "y": 10, "z": 171}}
    assert kinds(cycle(Memory(), sq, [skink], 1000.0)[0]) == both            # a were among them, not said to be inside
    rat = {"id": 60, "name": "Rat", "size": 2000, "distance_outside": 30, "attacking": True}
    p, _n = cycle(Memory(), sq, [], 1000.0, wild=[rat], rule="wild_hunt")
    assert [(x.rule, x.action["type"]) for x in p] == [("wild_hunt", "squad_orders")]
    out = [dict(q, ai_orders=1, orders=1, kill_ids=[1]) for q in sq]
    assert kinds(cycle(Memory(), out, [FAR], 1000.0)[0]) == both


@test("a squad with no weapon in hand never leaves: it stays at the spot; the unarmed of one that goes stay too")
def _():
    bare = {k: v for k, v in ARMED.items() if k != "weapons"}
    m, sq = Memory(), [squad(1, power=dict(ARMED, weapons={"iron": 6})), squad(2, power=bare)]
    p, _n = cycle(m, sq, [FAR], 1000.0)
    at = {k: p[0].action[k] for k in "xyz"}
    on = [dict(q, ai_orders=1, orders=1, sheltering=True, stationed=at) for q in sq]
    cycle(m, on, [FAR], 1014.0)
    p, notes = cycle(m, on, [FAR], 1028.0)
    assert kinds(p) == [("muster_stay", 1), ("squad_orders", 1)], kinds(p)
    assert {k: p[1].action[k] for k in "xyz"} == at
    assert MU.mustering(m) == {2} and any("squad 2" in n for n in notes), notes
    # its gear picked up meanwhile: it follows
    on2 = [dict(on[0], stationed=None, sheltering=None, kill_ids=[FAR["id"]]), dict(on[1], power=dict(ARMED))]
    s = fort(on2, [FAR], wall=1042.0)
    props = attack([on2[1]], [FAR["id"]])
    MU.muster_filter(s, m, CFG, props, [])
    assert kinds(props) == [("squad_orders", 2)], kinds(props)
    # nobody armed at all (F, 17 Granite: 0 of 14): nobody goes out however long it lasts
    m, t = Memory(), 1000.0
    lone = squad(5, power=bare)
    grip = {"id": 62, "name": "Giant Coyote", "size": 90000, "outside": True, "distance_outside": 20, "attacking": True}
    p, _n = cycle(Memory(), [squad(6)], [], 1000.0, wild=[grip], rule="wild_hunt")
    assert [(x.rule, x.action["type"]) for x in p] == [("wild_hunt", "squad_orders")]    # a rescue doesn't wait
    assert cycle(Memory(), [lone], [], 1000.0, wild=[grip], rule="wild_hunt")[0] == []   # nor go with empty hands
    pack = [{"id": 61, "name": "Giant Moose", "size": 900000, "outside": True, "distance_outside": 117}]
    for _i in range(12):
        p, _n = cycle(m, [lone], [], t, wild=pack, rule="wild_hunt")
        assert not any(x.action["type"] == "squad_orders" for x in p), kinds(p)
        for x in p:
            lone.update(ai_orders=1, orders=1, sheltering=True, stationed={k: x.action[k] for k in "xyz"})
        t += 14


@test("a lone rule's squad: the one that gathered goes, not another; the fight off: sent home once, after a while")
def _():
    m, sq = Memory(), [squad(1), squad(2)]
    moose = {"id": 61, "name": "Giant Moose", "size": 900000, "outside": True, "distance_outside": 60}
    p, _n = cycle(m, sq, [], 1000.0, wild=[moose], rule="wild_hunt")
    assert kinds(p) == [("squad_station", 1)] and p[0].rule == "squad_attack"
    at = {k: p[0].action[k] for k in "xyz"}
    one = dict(sq[0], ai_orders=1, orders=1, sheltering=True, stationed=at)
    # the rule sees squad 1 busy and picks 2
    p, _n = cycle(m, [sq[1], one], [], 1014.0, wild=[moose], rule="wild_hunt")
    assert p == [], kinds(p)
    p, _n = cycle(m, [sq[1], one], [], 1028.0, wild=[moose], rule="wild_hunt")
    assert kinds(p) == [("squad_orders", 1)], kinds(p)
    # the verdict turns while they gather
    m = Memory()
    cycle(m, sq, [FAR], 1000.0)
    on = [dict(q, ai_orders=1, orders=1, sheltering=True, stationed=at) for q in sq]
    got = []
    for t in range(1014, 1100, 14):   # (the enemy still there)
        s, props = fort(on, [FAR], wall=float(t)), []
        MU.muster_filter(s, m, CFG, props, [])
        got.append(kinds(props))
    assert got.count([("squad_orders", 1), ("squad_orders", 2)]) == 1 and got[0] == [], got
    assert MU.mustering(m) == set()


@test("the recall leaves gathering squads be; the gathering order is the muster's in the owner book")
def _():
    m = Memory()
    p, _n = cycle(m, [squad(1)], [FAR], 1000.0)
    sent(m, p[0], 1000.0)
    assert SO.owners(m)["1"]["what"] == "muster", SO.owners(m)
    q = squad(1, ai_orders=1, orders=1, stationed={k: p[0].action[k] for k in "xyz"}, sheltering=True)
    assert recall(fort([q], wall=1010.0), m)[0] == set()
    m.ext["muster"]["m"] = {}
    assert recall(fort([q], wall=1010.0), m)[0] == {1}


# --- 4. losses --------------------------------------------------------------------------------

def beast():
    return {"id": 900, "name": "Giantess", "great_danger": True, "can_reach_dwarves": True,
            "kinds": ["SemiMegabeast"], "size": 800000, "layer": "upper_levels"}


@test("losses against the squads that fought: 4 of 10 lost in a fort of 60 calls the fight off")
def _():
    m = Memory()
    sq = [squad(i, power=dict(ARMED)) for i in range(1, 7)]
    s = fort(sq, [beast()])
    _note_fight(s, m, [beast()], True)
    s2 = fort([dict(sq[0], ai_orders=1, orders=1, kill_ids=[900], members=6)] + sq[1:], [beast()], wall=1014.0)
    assert MU.fight_losses(s2, m, m.fight, CFG) == (10, 4), m.fight
    go, why = fight_or_hide(s2, m, CFG, [beast()], s2["military"]["squads"])
    assert not go and "4 of the 10 soldiers who went are lost" in why, why
    assert "900" in m.called_off
    # as before with the switch off: 4 of 60 is no loss
    m2 = Memory()
    m2.fight = {"tick": abs_tick(s2), "keys": ["SemiMegabeast"], "soldiers": 60, "ids": [900], "melee": True}
    go, why = fight_or_hide(s2, m2, dict(CFG, muster_losses_on=False, muster_on=False), [beast()], s2["military"]["squads"])
    assert go, why


@test("a beast gone with no squad ever on it teaches nothing; losses filled up again still count")
def _():
    m, sq = Memory(), [squad(1), squad(2)]
    s = fort(sq, [beast()])
    _note_fight(s, m, [beast()], True)
    _fight_outcome(fort(sq), m, CFG)
    assert not m.fight_factor and m.fight == {}, m.fight_factor
    _note_fight(s, m, [beast()], True)
    hit = dict(sq[0], ai_orders=1, orders=1, kill_ids=[900])
    MU.note_engaged(fort([dict(hit, members=6), sq[1]], [beast()]), m, m.fight)
    MU.note_engaged(fort([dict(hit, members=10), sq[1]], [beast()]), m, m.fight)
    _fight_outcome(fort(sq), m, CFG)
    assert m.fight_factor.get("SemiMegabeast") == 1.5, m.fight_factor


@test("nobody waits unless the enemy is seen outside; nor for a thief, nor crossbows that shoot from inside")
def _():
    sq = [squad(1), squad(2)]
    both = [("squad_orders", 1), ("squad_orders", 2)]
    # B's Len Karaura: a visitor turned killer in the halls, no word of where in his row
    len_k = {"id": 80, "name": "Len Karaura, Human Axeman", "turned": True, "visitor": True, "size": 7000,
             "can_reach_dwarves": True, "distance_to_nearest_dwarf": 1, "layer": "upper_levels"}
    for sec in ({"squads": {}, "outside": []}, {"error": "x"}, None):
        s = fort(sq, [len_k])
        s["muster"] = sec
        p = attack(sq, [80])
        MU.muster_filter(s, Memory(), CFG, p, [])
        assert kinds(p) == both, (sec, kinds(p))
    p, _n = cycle(Memory(), sq, [dict(FAR, thief=True, id=81)], 1000.0)
    assert kinds(p) == both, kinds(p)
    bows = [squad(i, ai_uniform="Crossbows, metal armor", power=dict(ARMED, ranged=8, ranged_power=50)) for i in (1, 2)]
    assert kinds(cycle(Memory(), bows, [FX["titan"]], 1000.0)[0]) == both                   # breathes fire
    assert kinds(cycle(Memory(), bows, [FAR], 1000.0)[0]) == [("squad_station", 1), ("squad_station", 2)]


@test("review: only the squads that would leave count in the odds; the losses of those who went, not of those who stayed")
def _():
    bare = {k: v for k, v in ARMED.items() if k != "weapons"}
    need = beast()
    info: dict = {}
    fight_or_hide(fort([squad(1)], [need]), Memory(), CFG, [need], [squad(1)], info=info)
    one = info["army"]
    rows = [squad(1)] + [squad(i, power=dict(bare)) for i in (2, 3, 4)]
    fight_or_hide(fort(rows, [need]), Memory(), CFG, [need], rows, info=info)
    assert info["army"] == one, (info["army"], one)              # was 60 + 3 x 24
    m = Memory()
    few = squad(1, power=dict(ARMED, weapons={"iron": 3}))
    _note_fight(fort([few], [need]), m, [need], True)
    m.ext = {"muster": {"m": {"attack": {"stage": "out", "sent": {"1": 3}}}}}
    gone = dict(few, ai_orders=1, orders=1, kill_ids=[900], members=7)
    assert MU.fight_losses(fort([gone], [need]), m, m.fight, CFG) == (3, 3), m.fight


@test("review: an unread report counts nobody lost and ends no fight; a switched-off fight still learns")
def _():
    m, sq = Memory(), squad(1, ai_orders=1, orders=1, kill_ids=[900])
    _note_fight(fort([sq], [beast()]), m, [beast()], True)
    s = fort([sq])
    del s["military"]["squads"]
    MU.note_engaged(s, m, m.fight)
    _fight_outcome(s, m, CFG)
    assert m.fight and m.fight["sq"]["1"][1] == 0, m.fight
    s = fort([dict(sq, ai_orders=0, kill_ids=None)])
    s["others_on_map"] = None
    _fight_outcome(s, m, CFG)
    assert m.fight
    _fight_outcome(fort([dict(sq, ai_orders=0, kill_ids=None)]), m, dict(CFG, muster_losses_on=False))
    assert m.fight_factor.get("SemiMegabeast") == 0.9 and not m.fight, m.fight_factor


@test("review: a recall the game refuses leaves the owner; unread targets or an unknown way hold the squad")
def _():
    m = Memory()
    sent(m, Proposal("wild_hunt", {"type": "squad_orders", "squad_id": 7, "kill": [50]}, "a wolf", 1), 1000.0)
    back = {"type": "squad_orders", "squad_id": 7, "clear": True}
    sent(m, Proposal("squad_recall", back, "back", 1), 1010.0)
    SO.note_answer(m, back, {"ok": None})
    assert SO.owners(m)["7"]["what"] == "clearing"
    SO.note_answer(m, back, {"ok": False})
    assert SO.owners(m)["7"]["rule"] == "wild_hunt" and SO.owners(m)["7"]["what"] == "kill"
    q = squad(7, ai_orders=1, orders=1)
    assert recall(fort([q], wall=2000.0), m)[0] == set()                   # kill_ids missing
    titan = {k: v for k, v in FX["titan"].items() if k != "can_reach_dwarves"}
    m2 = Memory()
    sent(m2, Proposal("squad_attack", {"type": "squad_orders", "squad_id": 7, "kill": [16485]}, "t", 0), 1000.0)
    assert recall(fort([dict(q, kill_ids=[16485])], [titan], wall=2000.0), m2)[0] == set()
    hunt = {"type": "hunt_recall", "squad_ids": [7]}
    sent(m, Proposal("hunt", hunt, "back", 1), 1020.0)
    SO.note_answer(m, hunt, {"ok": True})
    assert "7" not in SO.owners(m)


@test("review: the lone rule wouldn't send any more (never attack, the alarm, too far): the gathered squad doesn't go")
def _():
    moose = {"id": 61, "name": "Giant Moose", "size": 900000, "outside": True, "distance_outside": 30}
    for spoil in (lambda s: s.update(civ_alert=True),
                  lambda s: s["field_watch"]["wild"][0].update(distance_outside=400)):
        m = Memory()
        p, _n = cycle(m, [squad(1)], [], 1000.0, wild=[moose], rule="wild_hunt")
        assert kinds(p) == [("squad_station", 1)], kinds(p)
        q = squad(1, ai_orders=1, orders=1, sheltering=True, stationed={k: p[0].action[k] for k in "xyz"})
        s = fort([q], wild=[dict(moose)], wall=1028.0)
        s["civ_alert"] = False
        ok = copy.deepcopy((s, m.ext))
        spoil(s)
        props = []
        MU.muster_filter(s, m, CFG, props, [])
        assert props == [], kinds(props)
        s, m.ext = ok
        MU.muster_filter(s, m, CFG, props, [])
        assert kinds(props) == [("squad_orders", 1)] and props[0].rule == "wild_hunt", kinds(props)


def rec_of(m, sid, rule, a, at=1000.0):
    sent(m, Proposal(rule, a, "x", 0), at)
    assert SO.owners(m)[str(sid)]["rule"] == rule


@test("cross: a gathered squad that took the gate, or another rule's post on the same tile, isn't the muster's to send or clear")
def _():
    moose = {"id": 61, "name": "Giant Moose", "size": 900000, "outside": True, "distance_outside": 30}
    m = Memory()
    p, _n = cycle(m, [squad(1), squad(2)], [], 1000.0, wild=[moose], rule="wild_hunt")
    at = {k: p[0].action[k] for k in "xyz"}
    # A holds the gate now, the rule picks B: A's guard order isn't replaced, B gathers
    guard = squad(1, ai_orders=1, orders=1, guarding=True)
    p, _n = cycle(m, [squad(2), guard], [], 1014.0, wild=[moose], rule="wild_hunt")
    assert kinds(p) and all(k[1] == 2 for k in kinds(p)), kinds(p)
    # an old target that no longer qualifies isn't carried along
    m = Memory()
    p, _n = cycle(m, [squad(1)], [], 1000.0, wild=[moose], rule="wild_hunt")
    on = squad(1, ai_orders=1, orders=1, sheltering=True, stationed=at)
    far, new = dict(moose, distance_outside=400), dict(moose, id=62)
    p, _n = cycle(m, [on], [], 1028.0, wild=[far, new], rule="wild_hunt", kill=[62])
    assert [x.action["kill"] for x in p if x.action["type"] == "squad_orders"] == [[62]], [x.action for x in p]
    # the cavern hunt posts the squad on the very tile the muster used: the muster's end leaves it there
    m = Memory()
    cycle(m, [squad(1)], [FAR], 1000.0)
    rec_of(m, 1, "beast_hunt", dict(at, type="squad_station", squad_id=1, what="the cavern door"), 1005.0)
    for t in (1014.0, 1050.0, 1090.0):
        s, props = fort([on], wall=t), []
        MU.muster_filter(s, m, CFG, props, [])
        assert props == [], (t, kinds(props))
    assert MU.mustering(m) == set()


@test("cross: `near` counts only for squads on the muster's own spot; a dead or spared target is no fight to wait for")
def _():
    m, sq = Memory(), [squad(1), squad(2)]
    p, _n = cycle(m, sq, [FAR], 1000.0)
    at = {k: p[0].action[k] for k in "xyz"}
    sec = {"1": {"n": 10, "near": 10}, "2": {"n": 10, "near": 10}}
    on = squad(1, ai_orders=1, orders=1, sheltering=True, stationed=at)
    other = squad(2, ai_orders=1, orders=1, sheltering=True, stationed=dict(at, x=at["x"] + 9))
    p, _n = cycle(m, [on, other], [FAR], 1010.0, sec=sec)
    assert not [x for x in p if x.action["type"] == "squad_orders"], kinds(p)
    for gone in ({"kill_dead": [FAR["id"]]}, {"kill_spared": [FAR["id"]]}, {}):
        m = Memory()
        MU._book(m)["m"] = {"attack": {"t": 900.0, "at": at, "stage": "out", "squads": [1], "kill": [FAR["id"]]}}
        out = squad(2, ai_orders=1, orders=1, kill_ids=[FAR["id"]], **gone)
        got = []
        for t in (1014.0, 1050.0):
            props = []
            MU.muster_filter(fort([on, out], wall=t), m, CFG, props, [])
            got += kinds(props)
        assert got == ([("squad_orders", 1)] if gone else []), (gone, got)


@test("cross: a thirsty gate guard goes to drink though a siege stands outside, and isn't put straight back")
def _():
    gob = {"id": 90, "name": "goblin", "invader": True, "can_reach_dwarves": False, "layer": "upper_levels", "size": 6000}
    m = Memory()
    q = squad(3, ai_orders=1, orders=1, guarding=True)
    assert recall(fort([q], [gob]), m)[0] == set()
    dry = fort([dict(q, parched=4)], [gob])
    assert recall(dry, m)[0] == {3} and recall(dry, m, OFF)[0] == set()
    ext = {}
    SO.rest_filter(dry, ext, CFG, [], [])
    p = [Proposal("gate_guard", {"type": "guard_gate", "x": 1, "y": 1, "z": 1, "squads": [3, 4]}, "g", 0)]
    SO.rest_filter(fort([squad(3), squad(4)], [gob], wall=1030.0), ext, CFG, p, [])
    assert p[0].action["squads"] == [4], p[0].action


@test("cross: the hunt's station taken off the squad is sent again; one not shown yet, or refused to the thirsty, waits")
def _():
    import planner_beast_commit as BC
    at, h = {"x": 1, "y": 2, "z": 3}, {}
    BC.note_sent({"wall_time": 1000.0}, h, 7, at)
    q = squad(7)
    assert not BC.station_due({"wall_time": 1014.0}, h, q, at, CFG)
    assert BC.station_due({"wall_time": 1030.0}, h, q, at, CFG)
    assert not BC.station_due({"wall_time": 1030.0}, h, dict(q, stationed=at), at, CFG)
    assert not BC.station_due({"wall_time": 1030.0}, h, dict(q, parched=2), at, CFG)
    assert not BC.station_due({"wall_time": 1030.0, "_errors": {"military": "x"}}, h, q, at, CFG)


@test("the strength scale, on the 5 Dec run's squad fights: 6,000 for DWARF_SIZE would refuse won fights and hide from a dozen goblins")
def _():
    import planner_military_threats as PT
    fights = json.loads((ROOT / "tests" / "fixtures" / "f106" / "fights.json").read_text(encoding="utf-8"))["fights"]

    def odds(f):
        return f["power"] / PT.threat_power({"size": f["size"], "kinds": ["SemiMegabeast"] if f["semi"] else []})
    won = [f for f in fights if f["killed"]]
    assert len(won) >= 40 and all(odds(f) >= 1.0 for f in won), [f for f in won if odds(f) < 1.0]
    goblin, army = {"size": 6000}, 105                  # F's whole army, 254 autumn: 61 soldiers
    assert 30 * PT.threat_power(goblin) <= army
    old = PT.DWARF_SIZE
    PT.DWARF_SIZE = 6000
    try:
        assert [f for f in won if odds(f) < 1.0] and 11 * PT.threat_power(goblin) > army
    finally:
        PT.DWARF_SIZE = old


# --- the game's side -------------------------------------------------------------------------

LUA_SOLDIERS = r"""local env = ...
    local ipairs = env.ipairs
    local sq = env.df.squad.find(7)
    env.df.squad_order_kill_listst = {is_instance = function(_, o) return type(o) == 'table' and rawget(o, 'kills') == true end}
    local W, Q = env.df.item_type.WEAPON, env.df.item_type.QUIVER
    local axe = {getType = function() return W end, subtype = {id = 'ITEM_WEAPON_AXE_BATTLE', ranged_ammo = ''}}
    local U = {}
    local ids = {}
    for i, pos in ipairs(sq.positions) do
        if pos.occupant ~= -1 then
            pos.orders = env.VEC()
            local u = {id = pos.occupant, inventory = {}, counters2 = {thirst_timer = 0, hunger_timer = 0}, x = 10, y = 20, z = 100}
            U[pos.occupant] = u
            table.insert(ids, pos.occupant)
        else pos.orders = env.VEC() end
    end
    U[ids[1]].inventory = {{item = axe, mode = 1}}
    env.df.historical_figure = {find = function(id) return U[id] and {unit_id = id} or nil end}
    env.df.unit.find = function(id) return U[id] end
    env.dfhack.units.isDead = function() return false end
    env.dfhack.units.getPosition = function(u) return u.x, u.y, u.z end
    env.dfhack.units.isActive = function() return true end
    env.dfhack.units.isCitizen = function(u) return u.id < 900 end
    env.dfhack.units.isDanger = function(u) return u.id >= 900 end
    env.dfhack.units.isInvader = function() return false end
    env.dfhack.maps.getTileFlags = function(x) return {outside = x == 1} end
    local foes = {[901] = {id = 901, x = 1, y = 1, z = 170}, [902] = {id = 902, x = 2, y = 1, z = 165}}
    env.reqscript('ai-util').report_units = function() return {foes[901], foes[902]} end
    env.TIMERS = {}
    env.dfhack.timeout = function(n, unit, fn) table.insert(env.TIMERS, fn) return #env.TIMERS end
    env.UNITS, env.IDS = U, ids
    sq.id = 7
    sq.orders:insert('#', {kills = true, title = env.AI_ORDER_TITLE, delete = function() end})
"""


def lua_side():
    try:
        import lupa  # noqa: F401
    except ImportError:
        skip("needs the lupa package (pip install lupa)")
    import test_military as TM
    import test_k48_squad_orders as K
    lua, n, env, eq, sq7, sq8 = TM.army()
    lua.execute(K.STRICT_MOVE, env)
    load = lua.eval("""function(env, src)
        env.VEC = function() local v = {}
            return setmetatable({}, {__len = function() return #v end,
                __index = function(_, k)
                    if k == 'insert' then return function(_, _i, o) v[#v + 1] = o end end
                    if k == 'erase' then return function(_, j) table.remove(v, j + 1) end end
                    if type(k) == 'number' then return v[k + 1] end end,
                __ipairs = function(t) return function(_, i) i = i + 1; if v[i + 1] then return i, v[i + 1] end end, t, -1 end}) end
        local e = setmetatable({}, {__index = env})
        e._ENV = e
        assert(load(src, 'ai-feat-muster', 't', e))()
        local rq = env.reqscript
        env.reqscript = function(name) if name == 'ai-feat-muster' then return e end return rq(name) end
        return e end""")
    f = load(env, (ROOT / "lua" / "ai-feat-muster.lua").read_text(encoding="utf-8"))
    lua.execute(LUA_SOLDIERS, env)
    count = lua.eval("function(env) return function(sq) local c = 0 "
                     "for _, p in env.ipairs(sq.positions) do c = c + #p.orders end return c end end")(env)
    return lua, env, f, sq7, count, len(list(env.IDS.values()))


@test("lua: the unarmed stay by an order of their own, taken off when the kill order goes or on thirst; one timer")
def _():
    lua, env, f, sq7, count, members = lua_side()
    assert members >= 2, members
    a = lua.table_from({"squad_id": 7, "x": 10, "y": 20, "z": 100, "dry_run": True})
    r = f.stay(a)
    assert r.ok and r.stay == members - 1 and count(sq7) == 0, dict(r)
    a.dry_run = None
    r = f.stay(a)
    assert r.ok and r.stay == members - 1 and count(sq7) == members - 1, dict(r)
    assert f.stay(a).stay == 0                                    # not twice
    f.arm()
    assert len(list(env.TIMERS.values())) == 1                    # a second stay neither adds nor puts off a timer
    rep = f.report()
    assert rep.squads["7"].n == members and rep.squads["7"].held == 1, dict(rep.squads["7"])
    assert list(rep.outside.values()) == [901], list(rep.outside.values())        # the one under a roof isn't
    # the player's own order on the very same tile, given to the armed soldier: left alone
    lua.execute("""local env = ...
        for _, p in env.ipairs(env.df.squad.find(7).positions) do
            if #p.orders == 0 and p.occupant ~= -1 then
                local o = env.MOVEST(10, 20, 100); o.year, o.year_tick = 260, 1000
                p.orders:insert('#', o) return end end""", env)
    assert count(sq7) == members
    env.UNITS[env.IDS[2]].counters2.thirst_timer = 30000          # thirsty: let go at the next beat; the rest stay
    f.sweep()
    assert count(sq7) == members - 1, count(sq7)
    # the kill order gone: everyone of ours; the watch ends
    lua.execute("local env = ... ; env.df.squad.find(7).orders:erase(0)", env)
    env.TIMERS[len(list(env.TIMERS.values()))]()
    assert count(sq7) == 1 and f.WATCH.token is None and f.WATCH.errors == 0, (count(sq7), f.WATCH.error)
    assert not f.stay(a).ok                                       # on no kill order: refused


@test("lua: a soldier far from the gate his squad is to hold is told with his job, path and gear; not one near it, nor in quiet")
def _():
    lua, env, f, sq7, count, members = lua_side()
    lua.execute("""local env = ...
        local sq = env.df.squad.find(7)
        sq.orders:erase(0)
        env.df.squad_order_defend_burrowsst = {is_instance = function(_, o) return type(o) == 'table' and rawget(o, 'guard') == true end}
        sq.orders:insert('#', {guard = true, burrows = {3}})
        env.reqscript('ai-military').ai_order = function() return true end
        env.xyz2pos = env.xyz2pos or function(x, y, z) return {x = x, y = y, z = z} end
        env.df.burrow = {find = function(id) return id == 3 and {id = 3, name = 'AI gate guard'} or nil end}
        env.dfhack.burrows = env.dfhack.burrows or {}
        local B = env.dfhack.burrows
        B.listBlocks = function() return {{map_pos = {x = 96, y = 144, z = 170}}} end
        B.isAssignedBlockTile = function(_, _, x, y) return x == 12 and y == 5 end       -- x108 y149
        B.isAssignedTile = function(_, p) return p.x == 108 and p.y == 149 and p.z == 170 end
        env.dfhack.maps.getWalkableGroup = function() return 5 end
        env.df.job_type, env.df.unit_path_goal = {[9] = 'Fish'}, {[4] = 'StartFish'}
        for i, id in ipairs(env.IDS) do
            local u = env.UNITS[id]
            u.x, u.y, u.z, u.name = 110, 149, 170, 'x'
            u.job, u.path, u.uniform = {}, {goal = -1, dest = {x = -30000}}, {uniform_pickup = {}}
        end
        local s = env.UNITS[env.IDS[2]]
        s.x, s.z = 159, 167
        s.job.current_job = {job_type = 9}
        s.path = {goal = 4, dest = {x = 170, y = 150, z = 167}}
        s.uniform.uniform_pickup = {1, 2}""", env)
    far = list(f.report().far.values())
    assert len(far) == 1, [dict(r) for r in far]
    r = far[0]
    assert (r.id, r.squad, r.x, r.d, r.order, r.post.x) == (env.IDS[2], 7, 159, 60, "AI gate guard", 108), dict(r)
    assert (r.job, r.goal, r.dest.x, r.way, r.held, r.pickup) == ("Fish", "StartFish", 170, True, False, 2), dict(r)
    lua.execute("local env = ... ; env.UNITS[env.IDS[2]].path = nil", env)          # a field unread: left out, the row stands
    assert list(f.report().far.values())[0].goal is None
    lua.execute("local env = ... ; env.reqscript('ai-util').report_units = function() return {} end", env)
    assert f.report().far is None                                                    # no enemy outside: nothing looked at


@test("a soldier far from his post: one line, again when his job changes or a day later, not each cycle; off by its switch")
def _():
    row = {"id": 16990, "squad": 192, "name": "Sodel", "x": 159, "y": 149, "z": 167, "d": 60, "order": "AI gate guard",
           "post": {"x": 108, "y": 149, "z": 170}, "job": "Fish", "goal": "StartFish", "way": True, "held": False, "pickup": 2}
    m, s = Memory(), fort([squad(192)])

    def say(tick, cfg=CFG, **kw):
        s["date"]["tick"] = tick
        s["muster"]["far"] = [dict(row, **kw)] if kw.pop("there", True) else []
        return MU.note_cycle(s, m, cfg) or []
    a = say(1000)
    assert len(a) == 1 and "Sodel (squad 192) at x159 y149 z167" in a[0] and "job Fish" in a[0], a
    assert say(1100) == [] and say(1200, job="none") == []        # another job, too soon
    assert say(1400, job="none") and say(1500, there=False) == [] and say(1600, job="none") == []
    assert say(2700, job="none") and say(9000, cfg=dict(CFG, muster_far_log_on=False)) == []
    assert say(20000, job=None, held=None, pickup=None, goal=None, post=None)     # nothing read: still a line


@test("lua: the kill order and the stays go together, or neither does")
def _():
    lua, env, f, sq7, count, members = lua_side()
    lua.execute("""local env = ...
        local sq = env.df.squad.find(7)
        sq.orders:erase(0)
        env.kill_target_ok = function() return true end
        env.UNITS[900] = {id = 900}
        local K = env.df.squad_order_kill_listst
        K.new = function() return {kills = true, units = env.VEC(), delete = function() end} end
        env.WALK = 0
        env.dfhack.maps.getWalkableGroup = function(p) return p.x == 10 and p.y == 20 and env.WALK or 3 end
        env.dfhack.maps.getTileFlags = function() return {outside = env.OUT} end
        for _, id in ipairs(env.IDS) do env.UNITS[id].x = 50 end""", env)
    lt, n_ = lua.table_from, lua.eval("function(v) return #v end")
    at = lt({"x": 10, "y": 20, "z": 100})
    env.OUT = True                                                # the spot shut, the soldiers out in the open
    r = env.orders(7, lt([900]), False, at)
    assert not r.ok and "cannot be kept inside" in r.error and n_(sq7.orders) == 0 and count(sq7) == 0, dict(r)
    env.OUT = False                                               # inside: each stays where he is
    r = env.orders(7, lt([900]), False, at)
    assert r.ok and r.stay == members - 1 and n_(sq7.orders) == 1 and count(sq7) == members - 1, dict(r)
    r = env.orders(7, lt([900]), False)                           # no stay_at: as before
    assert r.ok and r.stay is None


KILL_FAKES = """local env = ...
    local sq = env.df.squad.find(7)
    sq.orders:erase(0)
    env.kill_target_ok = function() return true end
    env.UNITS[900] = {id = 900}
    env.df.squad_order_kill_listst.new = function() return {kills = true, units = env.VEC(), delete = function() end} end
    env.dfhack.maps.getTileFlags = function() return {outside = false} end"""


@test("lua, cross: the stay mark not saved: the squad keeps the station it had; DF's copies of that station don't hide the unarmed")
def _():
    lua, env, f, sq7, count, members = lua_side()
    lua.execute(KILL_FAKES, env)
    size, lt = lua.eval("function(v) return #v end"), lua.table_from
    at = lt({"x": 10, "y": 20, "z": 100})
    assert env.station(7, 10, 20, 100, False).ok
    lua.execute("""local env = ...
        for _, p in env.ipairs(env.df.squad.find(7).positions) do
            if p.occupant ~= -1 then p.orders:insert('#', env.MOVEST(10, 20, 100)) end end
        local U = env.reqscript('ai-util')
        env.REAL_PUT = U.site_put
        U.site_put = function(k, v) if k == 'ai-overseer/muster-stay' then return false, 'disk full' end return env.REAL_PUT(k, v) end""", env)
    r = env.orders(7, lt([900]), False, at)
    assert not r.ok and "disk full" in r.error, dict(r)
    assert size(sq7.orders) == 1 and env.station_of(sq7.orders[0], 7) is not None and count(sq7) == members
    lua.execute("local env = ...; env.reqscript('ai-util').site_put = env.REAL_PUT", env)
    r = env.orders(7, lt([900]), False, at)
    assert r.ok and r.stay == members - 1 and r.stay_error is None, dict(r)
    assert size(sq7.orders) == 1 and count(sq7) == members - 1, count(sq7)


@test("lua, cross: no stay beside a berserk dwarf of the fort's; removed from a live map, the feature lifts its stays")
def _():
    lua, env, f, sq7, count, members = lua_side()
    lua.execute(KILL_FAKES, env)
    lua.execute("""local env = ...
        env.berserk_at = function(x, y, z) return x == 10 end
        for _, id in ipairs(env.IDS) do env.UNITS[id].x = 50 end""", env)
    lt = lua.table_from
    r = env.orders(7, lt([900]), False, lt({"x": 10, "y": 20, "z": 100}))
    xs = lua.eval("""function(env) local out = {}
        for _, p in env.ipairs(env.df.squad.find(7).positions) do
            for j = 0, #p.orders - 1 do out[#out + 1] = p.orders[j].pos.x end end return out end""")
    assert r.ok and list(xs(env).values()) == [50] * (members - 1), (dict(r), list(xs(env).values()))
    f.FEATURE.on_unload("map")
    assert count(sq7) == members - 1                              # the save keeps them, and the next load watches them
    f.FEATURE.on_load()
    f.FEATURE.on_unload("removed")
    assert count(sq7) == 0 and f.WATCH.token is None
    src = (ROOT / "lua" / "ai-bridge-features.lua").read_text(encoding="utf-8")
    assert "pcall(on.feature.on_unload, reason)" in src and "feature_off(name, 'removed')" in src


@test("the feature files hold to the contract")
def _():
    import importlib.util
    for name in ("muster", "squadown"):
        sp = importlib.util.spec_from_file_location(f"f_{name}", ROOT / "brain" / "features" / f"f_{name}.py")
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
        F = mod.FEATURE
        assert F["name"] == name and all(k.startswith(name + "_") for k in F["config"])
    m = Memory()
    cycle(m, [squad(i) for i in range(1, 9)], [FAR], 1000.0)
    assert len(json.dumps(m.ext)) < 4096


if __name__ == "__main__":
    finish()
