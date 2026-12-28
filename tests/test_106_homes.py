"""(0.106 homes) Rooms, prayer, clothes, ghosts and the stressed: brain/planner_comfort.py,
brain/features/f_homes.py, lua/ai-feat-homes.lua. Three season reports of fort B's 5 Dec
run (tests/fixtures/f106/homes, trimmed): 42-44 dwarves without a room beside a level
whose beds all stood.

    python tests/test_106_homes.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner  # noqa: E402,F401  (loads the features)
import features  # noqa: E402
import planner_comfort as pc  # noqa: E402
import planner_homes as PH  # noqa: E402
import planner_society as PS  # noqa: E402
from planner import Memory, PLANNER_CONFIG, TICKS_PER_DAY, abs_tick, note_cycle, plan, record, select  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_visitors import _location_access_rule  # noqa: E402

CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, homes_on=False)


def b(name: str) -> dict:
    p = ROOT / "tests" / "fixtures" / "f106" / "homes" / f"b-y{name}.json.gz"
    return json.loads(gzip.decompress(p.read_bytes()))


def mem() -> Memory:
    m = Memory()
    m.ext = {"homes": {}}
    return m


def days(s: dict, n: int) -> dict:
    s = copy.deepcopy(s)
    t = s["date"]["tick"] + n * TICKS_PER_DAY
    s["date"]["year"] += t // 403200
    s["date"]["tick"] = t % 403200
    return s


def homes(s, cfg=CFG) -> list:
    props: list = []
    PH._homes_rules(s, cfg, {}, props, [])
    return [p for p in props if p.rule == "homes_dig"]


def level(phase="furnish", beds=32, waiting=None, dorm=False, **kw) -> dict:
    p = {"id": 48, "kind": "bedrooms", "phase": phase, "summary": {"beds": beds, "rooms": beds, "room_size": 3},
         "furniture": {"Bed": beds, "Door": beds + 1}}
    if dorm:
        p["summary"]["dormitory"] = True
    if phase == "furnish":
        p["furnish"] = {"waiting": waiting or {}, "days": 64}
    return dict(p, **kw)


@test("the feature loads: its config, rules and classes are in the tables")
def _():
    features.load()
    assert "homes" in features.FEATURES, features.ERRORS
    assert all(PLANNER_CONFIG[k] == v for k, v in pc.CONFIG.items())
    assert PLANNER_CONFIG["homes_on"] and PLANNER_CONFIG["homes_citizens_only"], "on in every fort by default"


@test("B, winter 253 to summer 254: the next level is asked while the open one waits for cabinets and doors; the old code never")
def _():
    for name, roomless in (("253-winter", 39), ("254-spring", 39), ("254-summer", 39)):
        s = b(name)
        d = homes(s)
        assert s["homes"]["rooms_wanted"] == roomless
        assert len(d) == 1 and d[0].action["rooms"] == 32, (name, d)
        assert homes(s, OFF) == [], name


@test("a level still dug, or short of more than a quarter of its beds, blocks; a dormitory never; three open block; an unread level blocks")
def _():
    base = {"homes": {"rooms_wanted": 20, "free_bedrooms": 0, "rooms_reachable": 0}, "settings": {}}

    def asked(*levels, cfg=CFG):
        return bool(homes(dict(base, projects={"open": list(levels)}), cfg))
    assert not asked(level("dig"))
    assert not asked(level(waiting={"Bed": 9}))
    assert asked(level(waiting={"Bed": 8, "Door": 33}))
    assert asked(level("dig", dorm=True)) and asked(level(waiting={"Bed": 20}, dorm=True))
    assert not asked(level("dig", dorm=True), cfg=OFF)
    assert not asked(level(), level(), level())
    unread = level()
    del unread["furnish"]
    assert not asked(unread)
    for f in ({}, {"waiting": {"Bed": None}}, {"waiting": {"Bed": 4}}):
        bad = level(furnish=f)
        if f.get("waiting", {}).get("Bed"):
            bad["summary"], bad["furniture"] = {}, {}
        assert not asked(bad), f
    assert not homes(dict(base, projects={})), "a partial projects section is unread"


@test("many roomless for 28 days: the level goes past the slots' cap (urgent); not before; a save loaded back starts the count again")
def _():
    s, m = b("254-spring"), mem()
    pc.note_homes(s, m, CFG)

    def ask(st):
        p = [Proposal("homes_dig", {"type": "start_project", "kind": "bedrooms", "rooms": 32}, "x", 4)]
        pc.urgent_homes(st, m, CFG, p)
        return p[0]
    assert "urgent" not in ask(days(s, 27)).action
    late = ask(days(s, 28))
    assert late.action["urgent"] is True and late.priority == 3
    unread = days(s, 29)
    unread["homes"] = {"error": "x"}
    pc.note_homes(unread, m, CFG)
    assert "short_since" in m.ext["homes"], "an unread report ends nothing"
    few = days(s, 30)
    few["homes"]["rooms_wanted"] = 5
    pc.note_homes(few, m, CFG)
    assert "short_since" not in m.ext["homes"]
    m.ext["homes"]["short_since"] = abs_tick(s) + 99
    pc.note_homes(s, m, CFG)
    assert m.ext["homes"]["short_since"] == abs_tick(s)


@test("the whole planner, B spring 254: the level is asked past the cap after 28 days; with homes_on off no bedrooms are asked")
def _():
    m, s = Memory(), b("254-spring")
    note_cycle(s, m, CFG)
    s = days(s, 28)
    note_cycle(s, m, CFG)
    props, _n = plan(s, m, CFG)
    d = [p for p in props if p.rule == "homes_dig"]
    assert len(d) == 1 and d[0].action.get("urgent") is True, [(p.rule, p.action) for p in props if "home" in p.rule]
    props, _n = plan(s, Memory(), OFF)
    assert not [p for p in props if p.rule.startswith("homes_") and p.rule not in ("homes_liked", "homes_furnish")]


def dig_state(dug=60, **su) -> dict:
    return {"projects": {"open": [level("dig", beds=12, dig={"dug": dug, "total": 100})]}, "orders": [],
            "supplies": dict({"beds": 2, "doors": 0, "wood_reach": 40}, **su), "stocks": {"wood": 60},
            "stone_use": {"usable": 100}, "buildings": {"workshops": {"Masons": 1, "Carpenters": 1}}}


@test("beds and doors are ordered while the level is dug, less those in store; not early, not twice; doors in wood without stone")
def _():
    def run(s, cfg=CFG):
        p: list = []
        pc.furniture_early(s, cfg, p)
        return [(x.action["recipe"], x.action["amount"]) for x in p]
    assert run(dig_state()) == [("wooden_bed", 10), ("stone_door", 13)]
    # (0.119: from the first tile; 40% before)
    assert run(dig_state(dug=1)) == run(dig_state()) and run(dig_state(dug=0)) == [] and run(dig_state(), OFF) == []
    assert run(dig_state(beds=None)) == [("stone_door", 13)], "an unread stock orders nothing"
    s = dig_state()
    s["orders"] = [{"recipe": "wooden_bed", "amount_left": 1, "by_ai": True}, {"recipe": "wooden_door", "amount_left": 3}]
    assert run(s) == [("wooden_bed", 9), ("stone_door", 10)], "(0.119) the rest beside a small open order"
    s["orders"] = [{"recipe": "wooden_bed", "amount_left": 9, "by_ai": True}, {"recipe": "wooden_door", "amount_left": 11}]
    assert run(s) == [], "one or two short: no order beside the open one"
    s = dig_state(wood_reach=20)
    s["stone_use"]["usable"] = 3
    assert run(s) == [("wooden_bed", 10), ("wooden_door", 5)]


@test("bedrooms' furniture: beds and doors before boxes and cabinets, unless another level waits for those")
def _():
    def order(open_):
        p = [Proposal("furniture", {"type": "work_order", "recipe": r}, "x", 3, True)
             for r in ("wooden_bed", "stone_chest", "stone_cabinet", "stone_door")]
        pc.furniture_order({"projects": {"open": open_}}, CFG, p)
        return [x.action["recipe"] for x in sorted(p, key=lambda x: x.priority)]
    w = {"Bed": 2, "Box": 26, "Cabinet": 31, "Door": 33}
    assert order([level(waiting=w)]) == ["wooden_bed", "stone_door", "stone_chest", "stone_cabinet"]
    other = {"id": 9, "kind": "hospital", "phase": "furnish", "furnish": {"waiting": {"Box": 1}}}
    assert order([level(waiting=w), other]) == ["wooden_bed", "stone_chest", "stone_door", "stone_cabinet"]
    assert order([other]) == ["wooden_bed", "stone_chest", "stone_cabinet", "stone_door"]


def temple(s, m=None, cfg=CFG):
    p, notes = [], []
    pc.temple_by_need(s, m or mem(), cfg, 91, p, notes)
    return p, notes


@test("prayer: B, no Piety, 19 badly missing it: a second temple to every god, then a shrine to the god most miss; the old rule none")
def _():
    from planner_building_rooms import more_temple
    s = b("254-summer")
    assert more_temple(s, {"piety": 0}, CFG) is None
    s["locations"]["list"] = [e for e in s["locations"]["list"] if e["id"] != 5]
    p, _n = temple(s)
    assert len(p) == 1 and p[0].action == {"type": "start_project", "kind": "temple", "size": "shrine", "by_need": "prayer",
                                              "asked": {"badly": 19, "temples": 1}}
    p, _n = temple(b("254-summer"))
    assert len(p) == 1 and p[0].action["deity_hf"] == 533 and "Furgig" in p[0].reason, p
    assert temple(b("254-summer"), cfg=OFF)[0] == []
    assert temple(b("253-winter"))[0] == [], "7 badly: no"
    s = b("254-summer")
    s["_errors"] = {"locations": "x"}
    assert temple(s)[0] == []


@test("prayer: a temple is judged half a year after it OPENS; two that changed nothing end it; a helpful one, one given up, an older save")
def _():
    def with_(s, n, badly=19, building=False, extra=False):
        s = days(s, n)
        s["needs"]["needs"]["PrayOrMeditate"]["badly"] = badly
        if building:
            s["projects"]["open"].append({"id": 70, "kind": "temple", "phase": "dig"})
        if extra:
            s["locations"]["list"].append({"id": 9, "type": "TEMPLE", "flags": [], "deity_hf": 533})
        return s

    def step(s, m):
        note_cycle(s, m, CFG)
        return temple(s, m)

    def start(tries=0):
        s, m = b("254-summer"), Memory()
        note_cycle(s, m, CFG)
        if tries:
            m.ext["homes"]["temple"] = {"at": 1, "tries": tries, "judged": abs_tick(s)}
        act = temple(s, m)[0][0].action
        record([(Proposal("homes_temple", act, "x", 5), {"ok": True, "project_id": 70})], s, m)
        return s, m
    s, m = start()
    t = lambda: m.ext["homes"]["temple"]  # noqa: E731
    assert (t()["id"], t()["badly"], t()["tries"]) == (70, 19, 0)
    assert step(with_(s, 200, building=True), m)[0] == [] and "opened" not in t(), "200 days of digging prove nothing"
    assert step(with_(s, 201, extra=True), m)[0] == [] and t()["opened"]
    assert step(with_(s, 360, extra=True), m)[0] == [] and "judged" not in t()
    assert step(with_(s, 370, extra=True), m)[0] and t()["tries"] == 1
    s, m = start(tries=1)
    step(with_(s, 1, extra=True), m)
    p, notes = step(with_(s, 170, extra=True), m)
    assert p == [] and t()["tries"] == 2 and "not the place" in notes[0]
    s, m = start(tries=1)
    step(with_(s, 1, extra=True), m)
    step(with_(s, 170, badly=12, extra=True), m)
    assert t()["tries"] == 0
    s, m = start()                                       # given up unbuilt
    step(with_(s, 1), m)
    assert "gone" in t()
    step(with_(s, 9), m)
    assert "temple" not in m.ext["homes"]
    s, m = start()                                       # an older save
    step(with_(s, -5), m)
    assert "temple" not in m.ext["homes"]


def access(s, cfg=CFG, m=None):
    p: list = []
    _location_access_rule(s, m or mem(), cfg, p, [])
    return [x.action for x in p]


BOTH, RESIDENTS = ["VISITORS_ALLOWED", "NON_CITIZENS_ALLOWED"], ["NON_CITIZENS_ALLOWED"]
NO_RULE = dict(CFG, homes_citizens_only=False)


def fort(outsiders, *flags) -> dict:
    kinds = ("INN_TAVERN", "TEMPLE", "LIBRARY", "HOSPITAL")
    flags = flags or (BOTH,) * 4
    s = b("254-summer")
    return {"date": s["date"], "settings": {"traits": {"outsiders": outsiders}},
            "locations": {"list": [{"id": i, "type": k, "flags": list(f)} for i, (k, f) in enumerate(zip(kinds, flags))]}}


@test("citizens only: no visitors and no residents in tavern, temple, library, in every fort (a War-hold's too); never the hospital; yours stays")
def _():
    for o in (0, 100, -80):
        got = access(fort(o))
        assert len(got) == 1 and got[0]["ids"] == [0, 1, 2], got
        assert got[0]["visitors"] is False and got[0]["non_citizens"] is False
    assert access(fort(0), dict(CFG, homes_on=False)) == [] == access(fort(0), NO_RULE), "as before: open"
    assert "non_citizens" not in access(fort(-80), NO_RULE)[0], "a closed fort as before: residents welcome"
    assert access(fort(0, RESIDENTS, [], [], BOTH))[0]["ids"] == [0], "residents alone are shut out too"
    m = mem()
    m.locations_yours = [0]
    assert access(fort(0), m=m)[0]["ids"] == [1, 2]


@test("citizens only switched off: each location lets in exactly whom it did; residents let in again by you: yours")
def _():
    from planner_visitors import note_locations

    def shut_all():
        m, s = Memory(), fort(0, BOTH, RESIDENTS, [], BOTH)
        note_cycle(s, m, CFG)
        a = access(s, m=m)[0]
        assert a["ids"] == [0, 1]
        record([(Proposal("location_access", a, "x", 6),
                 {"ok": True, "changed": [0, 1], "was": {"0": [True, True], "1": [False, True]}})], s, m)
        assert m.ext["homes"]["access"] == {"0": [True, True], "1": [False, True]} and m.locations_closed == [0, 1]
        return m
    m, shut = shut_all(), days(fort(0, [], [], [], BOTH), 10)
    note_locations(shut, m, CFG)
    assert access(shut, m=m) == []
    a = access(shut, NO_RULE, m)[0]
    assert (a["ids"], a["visitors"], a["non_citizens"]) == ([0], True, True), a
    half = days(fort(0, BOTH, [], [], BOTH), 10)
    note_locations(half, m, NO_RULE)
    a = access(half, NO_RULE, m)[0]
    assert (a["ids"], a["visitors"], a["non_citizens"]) == ([1], False, True), a
    done = days(fort(0, BOTH, RESIDENTS, [], BOTH), 20)
    note_locations(done, m, NO_RULE)
    assert access(done, NO_RULE, m) == [] and m.ext["homes"]["access"] == {} and m.locations_closed == []
    m = shut_all()
    note_locations(days(fort(0, RESIDENTS, [], [], BOTH), 10), m, CFG)
    assert m.locations_yours == [0] and "0" not in m.ext["homes"]["access"]


@test("lua location_access: both bits cleared, the ones before told; without non_citizens as before")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    i = src.index("function act_location_access")
    lua.globals().SRC = src[i:src.index("\nend\n", i) + 5]
    act, tav, res = lua.execute("""
      local tav = {id = 4, flags = {VISITORS_ALLOWED = true, NON_CITIZENS_ALLOWED = true}, getType = function() return 2 end}
      local res = {id = 5, flags = {VISITORS_ALLOWED = false, NON_CITIZENS_ALLOWED = true}, getType = function() return 2 end}
      local hos = {id = 6, flags = {VISITORS_ALLOWED = true, NON_CITIZENS_ALLOWED = true}, getType = function() return 1 end}
      df = {abstract_building_type = {'HOSPITAL', 'INN_TAVERN'}}
      dfhack = {world = {getCurrentSite = function() return {buildings = {tav, res, hos}} end}}
      reject = function(w) return {ok = false, error = w} end
      whole_number = math.tointeger
      load(SRC)()
      return act_location_access, tav.flags, res.flags""")
    ids = lua.table(4, 5, 6)
    r = act(lua.table(ids=ids, visitors=False, non_citizens=False, dry_run=True))
    assert r.ok and tav.VISITORS_ALLOWED and list(r.changed.values()) == [4, 5]
    r = act(lua.table(ids=ids, visitors=False, non_citizens=False))
    assert not (tav.VISITORS_ALLOWED or tav.NON_CITIZENS_ALLOWED or res.NON_CITIZENS_ALLOWED)
    assert list(r.was["4"].values()) == [True, True] and list(r.was["5"].values()) == [False, True]
    assert not act(lua.table(ids=ids, visitors=False, non_citizens="x")).ok
    r = act(lua.table(ids=ids, visitors=True))
    assert r.ok and r.was is None and tav.VISITORS_ALLOWED and tav.NON_CITIZENS_ALLOWED is False


@test("clothes: B, 53 barefoot, 9 cloth: shoes are ordered (the old code wanted 10); no more bags sewn while many lack clothes")
def _():
    s = b("253-winter")

    def shoes(cfg):
        p: list = []
        PS._comfort_rules(s, cfg, p, [])
        return [(x.action["recipe"], x.action["amount"]) for x in p if "shoes" in x.action.get("recipe", "")]
    assert s["stocks"]["cloth"] == 9 and shoes(CFG) == [("cloth_shoes", 9)] and shoes(OFF) == [], shoes(CFG)
    s["supplies"]["bag_use"] = {"bags": 28, "empty": 0}

    def bags(st, cfg=CFG):
        p = [Proposal("bags", {"type": "work_order", "recipe": "cloth_bag", "amount": 2}, "x", 4, True)]
        pc.bags_wait(st, cfg, p, [])
        return len(p)
    assert bags(s) == 0 and bags(s, OFF) == 1
    s["supplies"]["bag_use"]["bags"] = 10
    assert bags(s) == 1, "few bags: sewn"
    s["supplies"]["bag_use"]["bags"] = 28
    s["needs"]["clothing"]["without"] = {"shoes": 5, "legs": 3, "body": 0}
    assert bags(s) == 1, "most are dressed"


@test("a ghost with no slab: its blank goes through the hold of an earlier stuck order; two blanks kept otherwise, never the last stone")
def _():
    s = b("253-winter")
    s["orders"] = []
    m = Memory(stuck_cancelled={"stone_slab": {"tick": abs_tick(s) - 40 * TICKS_PER_DAY, "n": 2}})

    def slabs(st, mm, cfg=CFG):
        p: list = []
        pc.slab_rule(st, mm, cfg, 93, p)
        return p
    p = slabs(s, m)
    assert [(x.rule, x.action["amount"]) for x in p] == [("homes_ghost_slab", 1)], p
    old = [Proposal("slabs", dict(p[0].action), "x", 3, True)]
    allowed, held = select(old, s, m, OFF)
    assert not allowed and "got stuck" in held[0], held
    assert [x.rule for x in select(p, s, m, CFG)[0]] == ["homes_ghost_slab"]
    assert slabs(s, Memory()) == [], "no hold: the slabs rule's own order"
    s["stone_use"]["usable"] = 0
    assert slabs(s, m) == []
    s["dead"]["ghosts"], s["supplies"]["ghosts_unslabbed"], s["stone_use"]["usable"] = 0, 0, 100
    assert [(x.rule, x.action["amount"]) for x in slabs(s, m)] == [("homes_slabs", 2)]
    s["stone_use"]["usable"] = 15
    assert slabs(s, m) == []


def danger(s, m=None, cfg=CFG):
    p: list = []
    pc.danger_release(s, m or mem(), cfg, p)
    return [x.action["unit_id"] for x in p]


@test("B's Obok (very unhappy, long-term 13,674, longs to fight) leaves the squad; not with enemies, the alarm, an unread report or 3 soldiers")
def _():
    s = b("253-winter")
    s["civ_alert"], s["others_on_map"] = False, {"threats_that_can_reach_dwarves": 0}
    p: list = []
    PS._stress_cases(s, OFF, s["needs"]["stressed"], p, Memory())
    assert not [x for x in p if x.action["type"] == "squad_release"], "the old code keeps him in"
    assert danger(s) == [17011] and danger(s, cfg=OFF) == []
    for k, v in (("civ_alert", True), ("civ_alert", None), ("others_on_map", {"threats_that_can_reach_dwarves": 1}),
                 ("others_on_map", None), ("others_on_map", {}), ("military", {"soldiers": 3}), ("military", {})):
        assert danger(dict(s, **{k: v})) == [], (k, v)
    calm = copy.deepcopy(s)
    calm["needs"]["stressed"] = [dict(x, longterm=9000) for x in s["needs"]["stressed"] if x["stress"] != "miserable"]
    assert danger(calm) == []
    lead = copy.deepcopy(s)
    lead["needs"]["stressed"] = [dict(x, leader=True) for x in s["needs"]["stressed"]]
    assert danger(lead) == []


@test("one let go is never drafted again (the fill's own avoid list)")
def _():
    from planner_training import never_draft_ids
    s, m = b("253-winter"), Memory()
    note_cycle(s, m, CFG)
    pr = Proposal("stress_danger", {"type": "stress_release", "unit_id": 17011}, "x", 2)
    record([(pr, {"ok": False, "error": "not near breaking"})], s, m)
    assert never_draft_ids(s, m) == []
    record([(pr, {"ok": True})], s, m)
    assert never_draft_ids(s, m) == [17011]


@test("stress care sees to three dwarves a cycle, no more rooms than are free; one with the switch off")
def _():
    rows = [{"id": i, "name": f"D{i}", "stress": "miserable", "bedroom": False, "unmet": []} for i in range(1, 6)]
    s = {"date": b("254-summer")["date"], "needs": {"stressed": rows}, "dwarves": {"total": 90}, "buildings": {},
         "settings": {}, "noble_rooms": {"free": {"bedroom": 2}}}

    def given(cfg):
        p: list = []
        PS._stress_cases(s, cfg, rows, p, Memory())
        return [x.action["unit_id"] for x in p]
    assert given(CFG) == [1, 2] and given(OFF) == [1]
    s["noble_rooms"]["free"]["bedroom"] = 9
    assert given(CFG) == [1, 2, 3]
    p: list = []
    PS._stress_cases(s, CFG, rows, p, Memory())
    m = Memory()
    assert len([x for x in select(p, dict(s, orders=[]), m, CFG)[0] if x.rule == "stress_care"]) == 3


@test("several stress releases in a cycle never leave under three soldiers")
def _():
    rows = [{"id": i, "name": f"D{i}", "stress": "miserable", "bedroom": True, "squad": True, "unmet": []}
            for i in range(1, 4)]
    s = {"date": b("254-summer")["date"], "needs": {"stressed": rows}, "dwarves": {"total": 90}, "buildings": {},
         "settings": {}, "noble_rooms": {}, "others_on_map": {"threats_that_can_reach_dwarves": 0}}

    def out(n):
        p: list = []
        PS._stress_cases(dict(s, military={"soldiers": n}), CFG, rows, p, Memory())
        return [x.action["unit_id"] for x in p if x.action["type"] == "squad_release"]
    assert out(4) == [1] and out(5) == [1, 2] and out(40) == [1, 2, 3] and out(None) == [1]
    p = [Proposal("stress_care", {"type": "squad_release", "unit_id": 9}, "x", 3)]
    pc.danger_release(dict(s, military={"soldiers": 4}, civ_alert=False), Memory(), CFG, p)
    assert len(p) == 1


@test("chronic tantrum cases after the worst: off their posts too")
def _():
    import planner_tantrums as T
    rows = [{"id": i, "name": f"D{i}", "year": 9 - i, "posts": [{"type": "INN_TAVERN", "job": "TAVERN_KEEPER"}],
             "stress": "miserable", "unmet": [], "ticks": []} for i in range(1, 6)]
    s = {"date": b("254-summer")["date"], "tantrums": {"dwarves": rows}, "needs": {}, "buildings": {}, "settings": {}}

    def down(cfg):
        p: list = []
        T._chronic_rule(s, cfg, p, [], Memory())
        return [x.action["unit_id"] for x in p if x.rule == "chronic_posts"]
    assert down(CFG) == [1, 2, 3] and down(OFF) == [1]
    for r in rows[:3]:
        r["posts"] = []
    assert down(CFG) == [4, 5], "those with nothing to do for them take no place"


@test("the journal: one line in 28 days with the roomless, the clothes, the prayer and the two worst thoughts")
def _():
    s, m = b("254-summer"), mem()
    j = pc.journal_line(s, m, CFG)
    assert len(j) == 1 and j[0]["roomless"] == 39 and j[0]["blocked"] is None and j[0]["pray_badly"] == 19, j
    assert j[0]["top"][0]["thought"] == "LackBedroom" and json.dumps(j)
    assert pc.journal_line(days(s, 27), m, CFG) == [] and pc.journal_line(days(s, 28), m, CFG)


LUA = r"""
local units, squads, removed = {}, {}, {}
local env = setmetatable({}, {__index = _G})
LIVE = {alarm = 0, reach = 0}
env.reqscript = function(n) assert(n == 'ai-bridge') return {get_others_on_map = function() return {threats_that_can_reach_dwarves = LIVE.reach} end} end
env.df = {global = {plotinfo = {alerts = setmetatable({}, {__index = function() return LIVE.alarm end})}}, unit = {find = function(i) return units[i] end}, squad = {find = function(i) return squads[i] end}}
env.dfhack = {df2utf = function(s) return s end,
  military = {removeFromSquad = function(i) removed[#removed + 1] = i return true end},
  units = {isCitizen = function(u) return u.citizen ~= false end, getReadableName = function(u) return 'U' .. u.id end,
           isAdult = function(u) return not u.child end, isSane = function(u) return not u.mad end,
           getStressCategory = function(u) if u.cat == nil then error('unread') end return u.cat end,
           getCitizens = function() local o = {} for _, u in pairs(units) do o[#o + 1] = u end return o end}}
local function add(id, cat, lt, pos, sq)
  units[id] = {id = id, cat = cat, military = {squad_id = sq or 5, squad_position = pos or id},
               status = {current_soul = {personality = {longterm_stress = lt}}}}
end
squads[5], squads[6] = {id = 5, orders = {}}, {id = 6, orders = {1}}
add(1, 1, 13674) add(2, 1, 9000) add(3, 0, -500) add(4, 0, 0, 0) add(7, nil, 0) add(8, 0, 0, 1, 6) add(9, 3, 90000)
assert(load(SRC, 'ai-feat-homes', 't', env))()
return env, units, removed
"""


@test("lua stress_release: lets go the miserable and the very unhappy past 10,000; refuses the rest, a leader, a squad on orders, an unread mood, the last three")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().SRC = (ROOT / "lua" / "ai-feat-homes.lua").read_text(encoding="utf-8")
    env, units, removed = lua.execute(LUA)

    def act(i, dry=False):
        r = env.FEATURE.actions.stress_release(lua.table(unit_id=i, dry_run=dry))
        return bool(r.ok), r.error
    live = lua.globals().LIVE
    for k, v, why in (("alarm", 1, "alarm is up"), ("alarm", None, "alarm could not"), ("reach", 1, "can reach"),
                      ("reach", None, "could not be read")):
        old = live[k]
        live[k] = v
        assert why in (act(1)[1] or ""), (k, v, act(1))
        live[k] = old
    for k in ("mad", "child"):
        units[1][k] = True
        assert "sane adult" in act(1)[1]
        units[1][k] = None
    assert act(1, True) == (True, None) and len(removed) == 0
    assert act(1)[0] and act(3)[0] and list(removed.values()) == [1, 3]
    for i, why in ((2, "not near breaking"), (9, "not near breaking"), (4, "leader"), (7, "could not be read"),
                   (8, "on orders"), (99, "no such citizen")):
        ok, err = act(i)
        assert not ok and why in err, (i, err)
    for i in (2, 4, 7, 9):
        units[i].military.squad_id = -1
    assert "fewer than 3" in act(1)[1]


if __name__ == "__main__":
    finish()
