"""(106 gear) Constant training and rests on Ready, gear by the pieces given,
the skilled kept, soldiers at the pace of the weapons, tools, barracks.

Real data: tests/fixtures/f106/gear_states.json, trimmed from six War-holds'
season reports of 5 Dec (A-F, winter 254) and D's summer 252. With `gear_on`
False the rules are 0.105.152's: each case shows the old answer beside the new.

    python tests/test_106_gear.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, have_lua, skip  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY, _traits, abs_tick, player_rules  # noqa: E402
import planner_military as MIL  # noqa: E402
import planner_gear_arms as GA  # noqa: E402
import planner_leisure as PL  # noqa: E402
from features.f_gear import FEATURE  # noqa: E402

STATES = json.loads((ROOT / "tests" / "fixtures" / "f106" / "gear_states.json").read_text(encoding="utf-8"))
NEW = {**FEATURE["config"], **PLANNER_CONFIG, "arrivals_birds_on": False}      # (0.110: the bolts' new order is test_110_birds_answered's)
OLD = dict(NEW, gear_on=False)
Y254 = [k for k in STATES if k.endswith("254-winter")]


def state(key):
    return normalize(copy.deepcopy(STATES[key]))


def mem(s):
    m = Memory()
    m.ext = {}
    m.squads_trained = [q["id"] for q in s["military"]["squads"]]
    return m


def run(s, cfg, m=None):
    m, p, n = m or mem(s), [], []
    MIL._military_rules(s, m, cfg, _traits(s), s["dwarves"]["total"], p, n, gate_rules=False)
    return p, n


def feature(s, cfg, proposals, m):
    notes = []
    ctx = SimpleNamespace(memory=m, cfg=cfg, traits=_traits(s), citizens=s["dwarves"]["total"],
                          rules=player_rules(s), now=None)
    for stage in ("needs", "works", "filter"):
        for sg, fn in FEATURE["rules"]:
            if sg == stage:
                fn(s, ctx, proposals, notes)
    return notes


def recipes(p):
    return {x.action["recipe"]: x.action["amount"] for x in p if x.action.get("type") == "work_order"}


def routines(p):
    return {x.action["squad_id"]: x.action["routine"] for x in p if x.action.get("type") == "squad_routine"}


@test("the six forts, winter 254: the AI's staggered squads go to Constant and none is ever sent to Staggered")
def _():
    for k in Y254:
        s = state(k)
        got = routines(run(s, NEW)[0])
        want = {q["id"] for q in s["military"]["squads"] if q["routine"] == "Staggered training"}
        assert {i for i, r in got.items() if r == "Constant training"} >= want, (k, got)
        assert "Staggered training" not in got.values(), (k, got)


@test("back from leave: Constant, not Staggered (the old rule); a month on Ready is left alone, then ends")
def _():
    s = state("C 254-winter")
    for q in s["military"]["squads"]:
        q["routine"] = "Constant training"
    q = s["military"]["squads"][0]
    q["routine"] = "Off duty"
    m = mem(s)
    m.squads_rested = [q["id"]]
    assert routines(run(s, OLD, copy.deepcopy(m))[0]) == {q["id"]: "Staggered training"}
    assert routines(run(s, NEW, copy.deepcopy(m))[0]) == {q["id"]: "Constant training"}
    q["routine"] = "Ready"
    m = mem(s)                                    # the player put it there: his for good
    s["date"]["year"] += 1
    m.rested_at = {str(q["id"]): 5}               # (an old off duty rest's date is not this one's)
    assert routines(run(s, NEW, m)[0]) == {}
    order = {"type": "squad_routine", "squad_id": q["id"], "routine": "Ready"}
    now = abs_tick(s)
    FEATURE["record"](order, {"ok": False}, m, now)
    assert routines(run(s, NEW, m)[0]) == {} and not m.ext["gear"]["rested_at"]
    FEATURE["record"](order, {"ok": True}, m, now - 23 * TICKS_PER_DAY)
    assert routines(run(s, NEW, m)[0]) == {}
    assert q["id"] not in m.squads_rested, m.squads_rested
    FEATURE["record"](order, {"ok": True}, m, now - 29 * TICKS_PER_DAY)
    assert routines(run(s, NEW, m)[0]) == {q["id"]: "Constant training"}
    FEATURE["record"](dict(order, routine="Constant training"), {"ok": True}, m, now)
    assert not m.ext["gear"]["rested_at"]


@test("a small fort's guard sent off duty by the AI, the answer lost: woken by enemies and once the fort has grown")
def _():
    from planner_record import record
    for reply in ({"ok": True}, {"ok": None, "error": "timed out"}):
        s = state("A 254-winter")
        q = s["military"]["squads"][0]
        s["military"]["squads"], q["routine"] = [q], "Constant training"
        m = mem(s)
        s["dwarves"]["total"] = 12
        # (0.107 x3: Ready since; off duty while a soldier is one of the last miners)
        s["labor"]["jobs"] = {"mining": {"doing": 1, "soldiers": 1}}
        p = [x for x in run(s, NEW, m)[0] if x.action.get("type") == "squad_routine"]
        assert [x.action["routine"] for x in p] == ["Off duty"], p
        record([(p[0], reply)], s, m)
        q["routine"] = "Off duty"
        grown = copy.deepcopy(s)
        grown["dwarves"]["total"] = 40
        assert routines(run(grown, NEW, copy.deepcopy(m))[0]) == {q["id"]: "Constant training"}, reply
        raid = copy.deepcopy(s)
        raid["others_on_map"].update(threats_that_can_reach_dwarves=1, threats=[
            {"id": 9, "name": "goblin", "invader": True, "can_reach_dwarves": True}])
        assert routines(run(raid, NEW, copy.deepcopy(m))[0]) == {q["id"]: "Constant training"}, reply
    # refused, or never the AI's order: the player's own off duty is left alone
    m = mem(s)
    record([(p[0], {"ok": False, "error": "no"})], s, m)
    assert routines(run(grown, NEW, m)[0]) == {}


@test("a squad the player puts back on Staggered after the AI moved it stays there")
def _():
    s, m = state("A 254-winter"), None
    m = mem(s)
    for q in s["military"]["squads"]:
        q["routine"] = "Constant training"
    run(s, NEW, m)
    s["military"]["squads"][0]["routine"] = "Staggered training"
    assert routines(run(s, NEW, m)[0]) == {}


@test("24 months of a War-hold short of company: rests on Ready, every squad back on Constant, half of them at most")
def _():
    from planner_record import record
    s, m = state("A 254-winter"), None
    m = mem(s)
    sq = s["military"]["squads"]
    for q in sq:
        q["routine"], q["members"], q["power"]["armed"] = "Constant training", 10, 10
    s["dwarves"]["in_squads"] = 70
    s["society"]["recreation"]["squads"] = {str(q["id"]): {"n": 10, "short": 8, "short_np": 8} for q in sq}
    s["needs"]["needs"]["MartialTraining"] = {"badly": 0, "badly_soldiers": 0}
    seen, start = set(), abs_tick(s)
    for day in range(0, 24 * 28, 7):
        s["date"]["year"], s["date"]["tick"] = divmod(start + day * TICKS_PER_DAY, 403200)
        p, _n = run(s, NEW, m)
        PL.war_leisure_rule(s, NEW, p, m)
        moves = [x for x in p if x.action.get("type") == "squad_routine"]
        for x in moves:
            next(q for q in sq if q["id"] == x.action["squad_id"])["routine"] = x.action["routine"]
        record([(x, {"ok": True}) for x in moves], s, m)
        now = [q["routine"] for q in sq]
        assert set(now) <= {"Constant training", "Ready"} and now.count("Ready") <= 7 // 2, (day, now)     # (0.110 6.2) half while most are short; 7 // 3 before
        seen |= {q["id"] for q in sq if q["routine"] == "Ready"}
    assert len(seen) == 7, seen                    # every squad had its rest


@test("no Ready routine: the rest is off duty as before, and never takes the only armed squad out of uniform")
def _():
    from planner_gear_train import keep_one_ready
    s = state("A 254-winter")
    s["military"]["routines"] = ["Off duty", "Staggered training", "Constant training"]
    sq = s["military"]["squads"] = s["military"]["squads"][:2]
    for q, armed in zip(sq, (8, 0)):
        q["routine"], q["power"]["armed"] = "Constant training", armed
    p = [Proposal("train", {"type": "squad_routine", "squad_id": sq[0]["id"], "routine": "Off duty"}, "x", 4)]
    keep_one_ready(sq, p, NEW)
    assert p == []
    p = [Proposal("train", {"type": "squad_routine", "squad_id": sq[1]["id"], "routine": "Off duty"}, "x", 4)]
    keep_one_ready(sq, p, NEW)
    assert len(p) == 1
    # the War-hold's leisure rule too: one armed squad short of company, two unarmed ones
    s = state("A 254-winter")
    s["military"]["routines"] = ["Off duty", "Staggered training", "Constant training"]
    sq = s["military"]["squads"] = s["military"]["squads"][:3]
    for q, armed in zip(sq, (10, 0, 0)):
        q["routine"], q["members"], q["power"]["armed"] = "Constant training", 10, armed
    s["dwarves"]["in_squads"] = 30
    s["needs"]["needs"]["MartialTraining"] = {"badly": 0, "badly_soldiers": 0}
    s["society"]["recreation"]["squads"] = {str(q["id"]): {"n": 10, "short": n, "short_np": n}
                                            for q, n in zip(sq, (10, 7, 2))}

    def rests(cfg):
        out = []
        PL.war_leisure_rule(s, cfg, out, mem(s))
        return routines(out)
    assert rests(OLD) == {sq[0]["id"]: "Off duty"}
    assert rests(NEW) == {sq[1]["id"]: "Off duty"}


@test("Militarism -60, every squad off duty: the best armed one stands on Ready; one ready: nothing more")
def _():
    s = state("A 254-winter")
    s["settings"]["traits"]["militarism"] = -60
    for q in s["military"]["squads"]:
        q["routine"] = "Off duty"
    m = Memory()
    m.ext = {}
    got = routines(run(s, NEW, m)[0])
    assert len(got) == 1 and set(got.values()) == {"Ready"}, got
    assert not routines(run(s, OLD, Memory())[0])
    next(q for q in s["military"]["squads"] if q["id"] in got)["routine"] = "Ready"
    assert routines(run(s, dict(NEW, gear_peace_drill_on=False), m)[0]) == {}      # (0.118: its turns of training, test_118t_squads_peace)


@test("orders, winter 254: no shirt, helm or shield where every soldier was given one; the gauntlets and boots at last")
def _():
    for k in Y254:
        s = state(k)
        g, got = s["military"]["gear"], recipes(run(s, NEW)[0])
        for kind, rec in (("body", "metal_mail_shirt"), ("helms", "metal_helm")):
            if g["kit"][kind]["given"] >= g["soldiers"]:
                assert rec not in got, (k, got)
        if g["shields"]["given"] >= g["soldiers"]:
            assert "metal_shield" not in got, (k, got)
    a, d, b = (state(f"{x} 254-winter") for x in "ADB")
    m = mem(d)
    m.gear_spare_since = {"body": abs_tick(d) - 40 * TICKS_PER_DAY}
    assert "metal_mail_shirt" in recipes(run(d, OLD, m)[0])    # D: 60 of 60 given, 33 worn, 10 more ordered
    assert "metal_gauntlets" not in recipes(run(a, OLD)[0])    # A: 17 iron lay waiting for 20
    assert recipes(run(a, NEW)[0]).get("metal_gauntlets") and recipes(run(d, NEW)[0]).get("metal_gauntlets")
    # B, all the tail empty and few bars: over two turns both boots and gauntlets
    b["military"]["gear"]["bars"] = {"IRON": 60}
    assert {"metal_high_boots", "metal_gauntlets"} & set(recipes(run(b, NEW)[0])), recipes(run(b, NEW)[0])


@test("the bars: never more ordered than they allow, steel kept for weapons and mail, the tail leaves a few")
def _():
    for k in STATES:
        s = state(k)
        bars, used = s["military"]["gear"]["bars"], {}
        for x in run(s, NEW)[0]:
            if x.rule in ("arms", "arms_kit") and x.action.get("material"):
                key = {"metal_mail_shirt": 2, "metal_greaves": 2}.get(x.action["recipe"], 1)
                m = x.action["material"].split(":")[1]
                used[m] = used.get(m, 0) + key * x.action["amount"]
        assert all(n <= bars[m] for m, n in used.items()), (k, used, bars)


@test("spare pieces nobody takes: one batch of 3 after a month, then none until one is given")
def _():
    s = state("A 254-winter")
    g = s["military"]["gear"]
    g["kit"]["helms"]["given"], g["spare"]["helms"] = 50, 46
    m = mem(s)
    start = abs_tick(s)

    def helms(day):
        s["date"]["year"], s["date"]["tick"] = divmod(start + day * TICKS_PER_DAY, 403200)
        truth = GA.arms_truth(s, m, NEW, player_rules(s), _traits(s), 100, s["military"]["squads"], False)
        out = "helms" in GA.spare_release(s, m, NEW, truth, [])
        if out and answer is not None:
            FEATURE["record"]({"type": "work_order", "recipe": "metal_helm"}, {"ok": answer}, m, abs_tick(s))
        return out
    answer = None                                            # held back by the limits: the batch isn't used up
    assert [helms(d) for d in (0, 29, 30)] == [False, True, True]
    answer = False                                           # refused: nor then
    assert helms(31) and helms(32)
    answer = True
    m.ext.clear()
    assert [helms(d) for d in (0, 10, 29, 30, 90, 200)] == [False, False, True, False, False, False]
    g["kit"]["helms"]["given"] = 52
    assert helms(210)


@test("drafting: D's summer 252 (27 soldiers, 3 weapons in hand) drafts no more until the weapons come")
def _():
    s = state("D 252-summer")
    rules_, sq = player_rules(s), s["military"]["squads"]
    g = s["military"]["gear"]
    g.update(melee_given=3, armed=3, ranged_armed=0, crossbows_total=0)
    g["spare_weapons"] = {}
    s["orders"] = []
    pace, why, _room = GA.draft_pace(s, mem(s), NEW, rules_, 50, sq)
    have = s["military"]["soldiers"]
    assert pace == have and "3 weapon(s) in hand" in why, (pace, why)
    p, notes = run(s, NEW)
    assert not [x for x in p if x.action.get("type") in ("squad_fill", "make_squad")]
    s["orders"] = [{"id": 1, "recipe": "metal_battle_axe", "amount_left": 7, "amount_total": 7, "by_ai": True}]
    s["buildings"]["workshops"]["MetalsmithsForge"], s["supplies"]["fuel"] = 1, 20
    assert GA.draft_pace(s, mem(s), NEW, rules_, 50, sq)[0] == have      # they arm those there are
    s["orders"][0].update(amount_left=have, amount_total=have)
    assert have < GA.draft_pace(s, mem(s), NEW, rules_, 50, sq)[0] <= have + 13
    assert GA.draft_pace(s, mem(s), OLD, rules_, 50, sq)[0] is None


@test("the guard of 3 from 15 adults is drafted with no weapon, forge or bar at all; an enemy about lifts the pace")
def _():
    s = state("D 252-summer")
    s["military"].update(squads=[dict(s["military"]["squads"][0], members=1)], soldiers=1, draft_pool=20)
    s["military"]["gear"] = {"soldiers": 1, "on_duty": 1, "armed": 0, "melee_given": 0, "forges": 0, "bars": {},
                             "spare": {}, "spare_weapons": {}, "kit": {"body": {"entries": 1, "given": 0}}}
    s["orders"] = []
    s["dwarves"].update(adults=16, total=16, in_squads=1)
    fill = [x for x in run(s, NEW)[0] if x.action.get("type") == "squad_fill"]
    assert fill and fill[0].action["count"] == 2, fill
    s["dwarves"].update(adults=40, total=40)
    assert [x for x in run(s, NEW)[0] if x.action.get("type") == "squad_fill"][0].action["count"] == 2
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
    s["others_on_map"]["threats"] = [{"id": 9, "name": "goblin", "invader": True, "can_reach_dwarves": True}]
    assert GA.draft_pace(s, mem(s), NEW, player_rules(s), 40, s["military"]["squads"])[0] is None


@test("the gear couldn't be read: no draft beyond the guard on a guess")
def _():
    s = state("A 254-winter")
    sq, rules_ = s["military"]["squads"], player_rules(s)
    for g in ({"error": "timed out"}, {}, {"soldiers": 57, "armed": 40}):       # failed, missing, half read
        s["military"]["gear"] = g
        assert GA.draft_pace(s, mem(s), NEW, rules_, 100, sq)[0] == 3, g
    s["bridge_version"] = "0.104.59"                       # (a bridge from before the count: as it was)
    assert GA.draft_pace(s, mem(s), NEW, rules_, 100, sq)[0] is None


@test("crossbows arm no melee squad: 3 axes for 3 fighters, 10 crossbows for an empty crossbow squad: only that one fills")
def _():
    s = state("A 254-winter")
    base = s["military"]["squads"]
    melee = dict(next(q for q in base if q["id"] == 181), members=3)
    bows = dict(next(q for q in base if q["id"] == 203), members=1)
    s["military"].update(squads=[melee, bows], soldiers=4)
    s["military"]["gear"].update(soldiers=4, melee_given=3, armed=3, ranged_armed=0, crossbows_total=10,
                                 spare_weapons={})
    s["orders"] = []

    def asks():
        return [(x.action["type"], x.action.get("squad_id"), x.action.get("count"))
                for x in run(s, NEW)[0] if x.action.get("type") in ("squad_fill", "make_squad")]
    got = asks()
    assert len(got) == 1 and got[0][:2] == ("squad_fill", 203), got
    bows["members"], bows["size"], s["military"]["soldiers"] = 10, 10, 13
    s["military"]["gear"]["soldiers"] = 13
    assert asks() == []                                    # no axe, no free crossbow: nobody, and no new squad
    s["military"]["gear"]["spare_weapons"] = {"ITEM_WEAPON_AXE_BATTLE": 2}
    assert asks() == [("squad_fill", 181, 2)], asks()


@test("the fill never puts the fort's soldiers in the training squad (the report's key is `training`)")
def _():
    s = state("A 254-winter")
    for q in s["military"]["squads"]:
        q["members"] = 10
    s["military"]["squads"][-1].update(members=2, training=True)
    s["military"]["gear"].update(melee_given=90)
    fills = [x for x in run(s, OLD)[0] if x.action.get("type") == "squad_fill"]
    assert fills and fills[0].action["squad_id"] == s["military"]["squads"][-1]["id"]      # the old slip
    assert not [x for x in run(s, NEW)[0] if x.action.get("type") == "squad_fill"]


@test("swaps: a skilled soldier stays and a greener one goes; at most a tenth of the army a year at Militarism 50+")
def _():
    s, m = state("A 254-winter"), None
    m = mem(s)
    st = s["needs"]["starved_soldiers"]
    s["military"]["skilled_ids"] = [st[0]["id"], st[1]["id"]]
    ask = lambda: [Proposal("soldier_swap", {"type": "squad_swap", "unit_id": st[0]["id"]}, "x", 4)]   # noqa: E731
    p = ask()
    feature(s, NEW, p, m)
    sw = [x.action["unit_id"] for x in p if x.action.get("type") == "squad_swap"]
    assert len(sw) == 1 and sw[0] not in s["military"]["skilled_ids"], sw
    m.swapped = {str(i): abs_tick(s) - 100 * TICKS_PER_DAY for i in range(5)}      # 57 soldiers: 5 a year
    p = ask()
    notes = feature(s, NEW, p, m)
    assert not [x for x in p if x.action.get("type") == "squad_swap"] and "keep their skill" in notes[0]
    p = ask()
    feature(s, OLD, p, m)
    assert [x.action["unit_id"] for x in p] == [st[0]["id"]]
    m.swapped = {}
    st[2]["name"] = "S, Axe Lord"
    s["military"].pop("skilled_ids")               # an older bridge: the title tells
    p = [Proposal("soldier_swap", {"type": "squad_swap", "unit_id": st[2]["id"]}, "x", 4)]
    feature(s, NEW, p, m)
    assert st[2]["id"] not in [x.action.get("unit_id") for x in p]


@test("barracks: A's 6, 1, 0, 0: one squad moves to an empty one; a refused barracks is left alone; even: nobody moves")
def _():
    s = state("A 254-winter")
    m = mem(s)

    def moves():
        p = []
        feature(s, NEW, p, m)
        return [x.action for x in p if x.action.get("type") == "gear_barracks_move"]
    a = moves()
    assert len(a) == 1 and a[0]["from"] == 335 and a[0]["to"] == 712, a
    FEATURE["record"](a[0], {"ok": False, "error": "x"}, m, abs_tick(s))
    assert moves()[0]["to"] == 965
    n = 0
    while moves() and n < 20:
        a, n = moves()[0], n + 1
        for b in s["military"]["barracks"]:
            if b["id"] == a["from"]:
                b["squads"].remove(a["squad_id"])
            if b["id"] == a["to"]:
                b["squads"].append(a["squad_id"])
    assert n < 6 and max(len(b["squads"]) for b in s["military"]["barracks"] if b["id"] != 712) <= 3, n


@test("soldiers on the miners' list (A: 14) come off it while two miners are left outside the squads")
def _():
    s = state("A 254-winter")
    p = []
    feature(s, NEW, p, mem(s))
    assert [x.action for x in p if x.rule == "gear_tools"] == [{"type": "gear_tools", "jobs": ["mining"]}], p
    s["labor"]["jobs"]["mining"]["doing"] = 1
    p = []
    feature(s, NEW, p, mem(s))
    assert not [x for x in p if x.rule == "gear_tools"]


@test("bolts: the combat reserve is split off in peace too; above it practice bolts are wood, below it metal may go")
def _():
    import planner_bolts as PB
    s = state("D 254-winter")
    q = next(q for q in s["military"]["squads"] if q.get("ammo"))
    q["ammo"].update(reserve=0, wanted=500)
    s["orders"] = []
    g = s["military"]["gear"]
    g.update(bars={"IRON": 60}, weapon_gaps=0, forges=1)
    g["armed"] = g["soldiers"]

    def order(cfg, bolts):
        g["bolts"], p = bolts, []
        PB.bolts_order(s, g, cfg, p, mem(s), 10, 500, True, 200)
        return [x.action.get("recipe") or x.action["type"] for x in p]
    assert order(NEW, 300) == ["split_bolts", "wooden_bolts"], order(NEW, 300)
    assert order(OLD, 300) == ["metal_bolts"]
    assert order(NEW, 100) == ["split_bolts", "metal_bolts"]


@test("a quiver goes before waterskins for the leather, under a rule of its own while the forge's is waiting")
def _():
    s = state("D 254-winter")
    p = [Proposal("arms", {"type": "work_order", "recipe": "leather_quiver", "amount": 1}, "q", 4, True),
         Proposal("flasks_order", {"type": "work_order", "recipe": "leather_waterskin", "amount": 5}, "w", 4, True)]
    m = mem(s)
    m.last_fired = {"arms": abs_tick(s) - 1200}             # an axe was ordered yesterday: `arms` waits
    feature(s, NEW, p, m)
    left = [(x.rule, x.action["recipe"], x.priority) for x in p if x.action.get("recipe")]
    assert left == [("quivers_order", "leather_quiver", 3)], left


@test("the journal gives both counts, in hand and given, once a month")
def _():
    s = state("E 254-winter")
    m = mem(s)
    r = FEATURE["journal"](s, m)
    assert r[0]["held"]["body"] == 20 and r[0]["given"]["body"] == 65, r
    assert FEATURE["journal"](s, m) == []


@test("(safety) the fort's own insane are never attacked: not when who is insane can't be read either")
def _():
    import types
    from planner_military_threats import _hazard_rules
    s = state("A 254-winter")
    s["hazards"] = {"berserk": [{"id": 5, "name": "Urist"}]}

    def sent():
        p = []
        _hazard_rules(s, mem(s), NEW, p, [], player_rules(s))
        return [x for x in p if x.rule == "squad_attack"]
    had = sys.modules.get("features.f_safety")
    try:
        sys.modules["features.f_safety"] = None                    # (an import of it fails: every berserk
        assert not sent()                                          # citizen is spared)
        s["hazards"]["berserk"][0]["changed"] = True               # (a were in beast form is no madman)
        assert sent()
        s["hazards"]["berserk"][0].pop("changed")
        fake = types.ModuleType("features.f_safety")
        fake.insane_ids = lambda state_: {5}
        sys.modules["features.f_safety"] = fake
        assert not sent()
    finally:
        sys.modules.pop("features.f_safety", None)
        if had is not None:
            sys.modules["features.f_safety"] = had


@test("a report without its buildings: the orders are made or waited for, nothing raised")
def _():
    s = state("A 254-winter")
    s["military"]["gear"]["bars"] = {"IRON": 1}
    s.pop("buildings")
    truth = GA.arms_truth(s, mem(s), NEW, player_rules(s), _traits(s), 100, s["military"]["squads"], False)
    p, notes = [], []
    GA.arms_orders(s, mem(s), NEW, truth, truth["short"], p, notes)
    assert not p and "waiting for" in notes[0], notes


@test("soldiers resting on Ready get recreation places, as those off duty do; with the switch off only the latter")
def _():
    from planner_society import _recreation_rule
    s = state("A 254-winter")
    s["military"]["squads"][0]["routine"] = "Ready"
    s["society"]["recreation"].update(members=0, squads={str(q["id"]): {"n": 10, "short": 9, "short_np": 9}
                                                         for q in s["military"]["squads"]})

    def places(cfg):
        p = []
        _recreation_rule(s, cfg, [], p, mem(s))
        return bool(p and p[0].action.get("soldiers"))
    assert places(NEW) and not places(OLD)


@test("the bridge is told the switch when it stands otherwise, and only then")
def _():
    s = state("A 254-winter")
    for mode, cfg, want in ((True, NEW, []), (True, OLD, [False]), (False, OLD, []), (False, NEW, [True])):
        s["military"]["gear"]["mode"] = mode
        assert [x.action["on"] for x in run(s, cfg)[0] if x.rule == "gear_mode"] == want, (mode, want)


# --- the bridge, in a real Lua engine -------------------------------------------------------

LUA_CASE = r"""
local mil_src, feat_src = ...
local function vec(t) return setmetatable(t or {}, {__len = function(v) local n = 0
    while rawget(v, n) ~= nil do n = n + 1 end return n end}) end
local function zl(...) local t = {}; for i, v in ipairs({...}) do t[i - 1] = v end return vec(t) end
local function zipairs(t)
    if getmetatable(t) then return function(v, i) i = i + 1; if rawget(v, i) ~= nil then return i, v[i] end end, t, -1 end
    return ipairs(t)
end
local LAB = {MINE = 1, CUTWOOD = 2, HUNT = 3, PLANT = 4, BREWER = 5}
local units, hfs, squads, zones = {}, {}, {}, {}
local site = {}
local function dwarf(id, o)
    o = o or {}
    local labors = {}
    for _, l in ipairs(o.labors or {}) do labors[LAB[l]] = true end
    local u = {id = id, hist_figure_id = id, stress = 4, skill = o.skill or {}, relationship_ids = {Mother = -1},
        military = {squad_id = o.squad or -1, squad_position = o.at or -1}, occupations = zl(), counters = {soldier_mood = -1},
        status = {labors = labors, current_soul = {skills = zl(), personality = {needs = zl()}}}}
    units[id], hfs[id] = u, {unit_id = id}
    return u
end
local base = setmetatable({}, {__index = _G})
base.ipairs = zipairs
base.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local added, dropped, rooms = {}, {}, {}
base.df = {squad = {find = function(id) return squads[id] end}, unit = {find = function(id) return units[id] end},
    historical_figure = {find = function(id) return hfs[id] end}, building = {find = function(id) return zones[id] end},
    civzone_type = {Barracks = 1}, need_type = {}, unit_labor = LAB, soldier_mood_type = {[-1] = 'None'},
    job_skill = {AXE = 'AXE', SWORD = 'SWORD', CROSSBOW = 'CROSSBOW'},
    global = {plotinfo = {group_id = 1}, cur_year = 100, cur_year_tick = 33600 * 4 + 5},
    historical_entity = {find = function() return {squads = zl(10)} end}}
local stuck = false
base.dfhack = {persistent = {getSiteData = function(k, d) return site[k] or d end,
                             saveSiteData = function(k, v) site[k] = v end}, units = {getCitizens = function() local t = {}; for _, u in pairs(units) do t[#t + 1] = u end; return t end,
        isAdult = function() return true end, isBaby = function() return false end, isDead = function() return false end,
        getNoblePositions = function() return {} end, getStressCategory = function(u) return u.stress end,
        getReadableName = function(u) return 'd' .. u.id end, getPosition = function(u) return 1, 1, 1 end,
        getNominalSkill = function(u, k) return u.skill[k] or 0 end},
    maps = {canWalkBetween = function(a, b) return b.x < 50 end}, buildings = {containsTile = function() return true end},
    military = {addToSquad = function(id) table.insert(added, id); return true end,
        updateRoomAssignments = function(sid, zid, flags)
            local v = zones[zid].squad_room_info
            if flags == 0 and stuck and zid == 1 then error('kept') end
            if type(flags) == 'table' and stuck and zid == 1 then error('kept') end
            if flags == 0 then
                local keep = {}
                for _, i in zipairs(v) do if i.squad_id ~= sid then keep[#keep + 1] = i end end
                zones[zid].squad_room_info = zl(table.unpack(keep))
            else v[#v] = {squad_id = sid} end
        end}}
local MIL
base.reqscript = function(name)
    if name == 'ai-military' then return MIL end
    if name == 'ai-util' then return {fort_entity = function() return {squads = zl(10)} end} end
    if name == 'ai-labor' then return {take_labors = function(u, toks)
        for _, t in ipairs(toks) do u.status.labors[LAB[t]] = nil end; dropped[u.id] = toks; return toks end} end
    error('no module ' .. name)
end
MIL = setmetatable({}, {__index = base})
assert(load(mil_src, 'ai-military', 't', MIL))()
local F = setmetatable({}, {__index = base})
assert(load(feat_src, 'ai-feat-gear', 't', F))()

-- the draft: 5 plain dwarves, 3 miners, the plain go first; the last two miners never
for i = 1, 3 do dwarf(i, {labors = {'MINE'}}) end
for i = 4, 8 do dwarf(i) end
squads[10] = {id = 10, orders = zl(), positions = zl({occupant = 99}, {occupant = -1}, {occupant = -1}, {occupant = -1},
    {occupant = -1}, {occupant = -1}, {occupant = -1}, {occupant = -1})}
local r = MIL.fill(10, 5, tostring)
table.sort(added)
assert(r.ok and table.concat(added, ',') == '4,5,6,7,8', table.concat(added, ','))
for i = 4, 8 do units[i] = nil end
added = {}
r = MIL.fill(10, 7, tostring)
assert(r.ok and #added == 1 and r.kept_last_hands == 2, #added)
assert(dropped[added[1]] and not MIL.tool_worker(units[added[1]]), 'the draftee keeps his pick work')

-- who is never swapped: the leader, skill 6+, a shot of 4+, the squad's best three
units, hfs = {}, {}
local ps = {}
local skills = {{}, {AXE = 7}, {CROSSBOW = 4}, {AXE = 3}, {AXE = 2}, {}, {AXE = 1}}
for i, sk in ipairs(skills) do dwarf(100 + i, {squad = 10, at = i - 1, skill = sk}); ps[i] = {occupant = 100 + i} end
squads[10].positions = zl(table.unpack(ps))
assert(table.concat(MIL.skilled_soldiers(), ',') == '101,102,103,104', table.concat(MIL.skilled_soldiers(), ','))

-- soldiers off the miners' list; none left: refused
units[103].status.labors[LAB.MINE] = true
units[105].status.labors[LAB.HUNT] = true
local A = F.FEATURE.actions
assert(A.gear_tools({jobs = {'mining'}, dry_run = true}).soldiers == 2 and MIL.tool_worker(units[103]))
r = A.gear_tools({jobs = {'mining'}})
assert(r.ok and r.soldiers == 2 and not MIL.tool_worker(units[103]) and not MIL.tool_worker(units[105]))
assert(A.gear_tools({jobs = {'mining'}}).rejected and A.gear_tools({jobs = {'brewing'}}).rejected)

-- a barracks move: out of the old, into the new; one nobody can walk to is refused
zones[1] = {type = 1, squad_room_info = zl({squad_id = 10}), x1 = 5, x2 = 6, y1 = 5, y2 = 6, z = 1}
zones[2] = {type = 1, squad_room_info = zl(), x1 = 8, x2 = 9, y1 = 5, y2 = 6, z = 1}
zones[3] = {type = 1, squad_room_info = zl(), x1 = 80, x2 = 81, y1 = 5, y2 = 6, z = 1}
r = A.gear_barracks_move({squad_id = 10, from = 1, to = 3})
assert(r.rejected and r.error:find('walk', 1, true) and #zones[1].squad_room_info == 1)
assert(A.gear_barracks_move({squad_id = 10, from = 1, to = 2, dry_run = true}).dry_run and #zones[2].squad_room_info == 0)
stuck = true                                     -- the old one keeps it: out of the new again, and no 'ok'
r = A.gear_barracks_move({squad_id = 10, from = 1, to = 2})
assert(not r.ok and r.error:find('old barracks', 1, true) and #zones[2].squad_room_info == 0
       and #zones[1].squad_room_info == 1, tostring(r.error))
stuck = false
r = A.gear_barracks_move({squad_id = 10, from = 1, to = 2})
assert(r.ok and r.left_old and #zones[1].squad_room_info == 0 and zones[2].squad_room_info[0].squad_id == 10, r.error)

-- the switch off, on the bridge too: miners drafted as anyone, their work kept, the skilled trimmed as before
assert(MIL.gear_mode() and A.gear_mode({on = true}).rejected and A.gear_mode({on = false, dry_run = true}).ok)
assert(MIL.gear_mode() and A.gear_mode({on = false}).ok and not MIL.gear_mode())
units, hfs, added, dropped = {}, {}, {}, {}
dwarf(1, {labors = {'MINE'}})
squads[10].positions = zl({occupant = 99}, {occupant = -1})
r = MIL.fill(10, 1, tostring)
assert(r.ok and added[1] == 1 and next(dropped) == nil and MIL.tool_worker(units[1]))
assert(A.gear_mode({on = true}).ok and MIL.gear_mode())
return 'ok'
"""

GEAR_CASE = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
env.df = {global = {cur_year_tick = 33600 * 4 + 5, world = {items = {other = {}}}}, job_skill = {AXE = 9}}
env.dfhack = {}
local mode = true
env.reqscript = function(name) return {gear_mode = function() return mode end} end
assert(load(src, 'ai-military-gear', 't', env))()
local function squad(mode) return {cur_routine_idx = 1, schedule = {routine = {[1] = {month = {[4] = {uniform_mode = mode}}}}}} end
assert(env.month_dressed(squad(0)) == true and env.month_dressed(squad(-1)) == true, 'dressed')
assert(env.month_dressed(squad(1)) == false, 'a civilian month')
assert(env.month_dressed({}) == nil and env.month_dressed(squad(nil)) == nil, 'unread is not a guess')
local function axe(id, sk) return {id = id, subtype = {skill_melee = sk or 9}} end
env.df.global.world.items.other.WEAPON = {axe(1), axe(2), axe(3, 5)}
local pool = {{it = axe(1)}, {it = axe(2)}, {it = axe(3, 5)}}
env.keep_axes(pool, {})
assert(#pool == 1 and pool[1].it.id == 3, #pool)                 -- no woodcutter holds one: both stay out
pool = {{it = axe(1)}, {it = axe(2)}}
env.df.global.world.items.other.WEAPON = {axe(1), axe(2), axe(8), axe(9)}
env.keep_axes(pool, {[8] = true, [9] = true})
assert(#pool == 2, #pool)                                        -- two in the woodcutters' hands
assert(env.axes_owed({}) == 2 and env.axes_owed({[8] = true}) == 1)
mode = false                                                     -- the switch off: as before
env.keep_axes(pool, {})
assert(#pool == 2 and env.axes_owed({}) == 0)
return 'ok'
"""


def lua(case, *sources):
    if not have_lua():
        skip("lupa is not installed (pip install lupa)")
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True).execute(case, *sources)


@test("lua: the draft takes tool workers last and never the last two; who is skilled; gear_tools; the barracks move")
def _():
    feat = (ROOT / "lua" / "ai-feat-gear.lua").read_text(encoding="utf-8")
    assert lua(LUA_CASE, module_src("ai-military.lua"), feat) == "ok"


@test("lua: a civilian month is not on duty, an unread one is; the woodcutters' two axes stay out of the hand-out")
def _():
    assert lua(GEAR_CASE, module_src("ai-military-gear.lua")) == "ok"


if __name__ == "__main__":
    finish()
