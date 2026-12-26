"""(0.111 openfort) Three years of a welcoming fort, on the night's own reports made a Monastery: what its guests cost and
what they may never do. A small stand-in for DF takes the answers: residents come by its standing orders, petitions leave the
list as they are answered, doors read as they were set.

    python tests/test_111_openfort_years.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_guests as G  # noqa: E402
import planner_taverns as T  # noqa: E402
import planner_visitors as V  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG, note_cycle, plan, record  # noqa: E402
from planner_military_squads import soldiers_wanted  # noqa: E402
from planner_petitions import hall_left  # noqa: E402
from test_110_taverns_doors import OPEN, Fort  # noqa: E402

MONASTERY = {"piety": 150, "welfare": 80, "outsiders": 60, "grandeur": 60, "craftsmanship": 40, "militarism": -60, "justice": -60,
             "greed": -60, "trade": -30, "industriousness": -20, "size": -50}
CFG["taverns_petitions_on"] = False      # (0.118) the stand-in's orders are of the old reading, 1 accepts: test_118_openfort_petition_code
OFF = {**CFG, "taverns_guests_on": False}
REASON = {"performer": "Entertain", "scholar": "study", "mercenary": "make_a_living_as_a_warrior", "monster_hunter": "hunt monsters",
          "sanctuary": "flight"}


class Abbey(Fort):
    def __init__(self, name="a-y252-autumn", visitors=0, residents=0):
        super().__init__("open", name, outsiders=60, flags=OPEN)
        self.s["settings"]["traits"] = dict(MONASTERY)
        self.s["settings"].update(attack_policy="never", preset="Monastery", extreme=[])
        self.s["others_on_map"]["visitors"] = visitors
        self.s["petitions"] = {"orders": dict.fromkeys(V.PETITION_KINDS, 0), "residents": [], "residents_n": residents, "pending": []}
        self.n = 1000

    def report(self):
        return normalize(copy.deepcopy(self.s))

    def ask(self, kind, **more):
        self.n += 1
        p = self.s["petitions"]
        if p["orders"].get(kind) == 1 and not more:
            p["residents_n"] += 1
            return None
        p["pending"].append({"id": self.n, "type": "Residency", "reason": REASON[kind], "days": 0, "name": f"{kind} {self.n}",
                             "applicant": {"unit": self.n, "hf": self.n, "on_map": True}, **more})
        return self.n

    def day(self, days, cfg=CFG):
        self.pass_days(days)
        for e in self.s["petitions"]["pending"]:
            e["days"] += days
        s, done, p = self.report(), [], self.s["petitions"]
        note_cycle(s, self.m)
        out, notes = plan(s, self.m, cfg)[:2]
        for q in out:
            a = q.action
            r = {"ok": True}
            if a["type"] == "petition_orders":
                p["orders"].update(a["orders"])
            elif a["type"] == "answer_petition":
                ids = a.get("ids") or [a["id"]]
                p["pending"] = [e for e in p["pending"] if e["id"] not in ids]
            elif a["type"] == "location_access":
                for e in self.s["locations"]["list"]:
                    if e["id"] in a["ids"]:
                        e["flags"] = [k for k, on in zip(OPEN, (a["visitors"], a.get("non_citizens", True))) if on]
                r["changed"] = a["ids"]
            else:
                continue
            done.append((q, r))
        record(done, s, self.m)
        return [q.action for q, _r in done], out, notes


@test("a year of guests: residents stop at a quarter of the citizens (without the switch they never stop), no petition grows old, "
      "DF's orders are not set to and fro")
def _():
    for cfg in (CFG, OFF):
        f, orders, oldest = Abbey(visitors=10), 0, 0
        for i in range(56):
            f.ask(list(REASON)[i % 5])
            did, _o, _n = f.day(6, cfg)
            orders += sum(a["type"] == "petition_orders" for a in did)
            oldest = max([oldest] + [e["days"] for e in f.s["petitions"]["pending"]])
        n, pop = f.s["petitions"]["residents_n"], f.s["dwarves"]["total"]
        if cfg is CFG:
            assert pop // 4 - 1 <= n <= pop // 4 + 1 and orders <= 3 and oldest <= 34, (n, pop, orders, oldest)
        else:
            assert n > pop // 4 + 8, (n, pop)


@test("the drink: residents drink as dwarves do, a visitor in an open tavern a third; meals for the residents alone; a closed fort, "
      "the switch off or an odd report: the citizens and nobody else")
def _():
    f = Abbey(visitors=30, residents=10)
    s = f.report()
    assert G.mouths(s, 64, CFG, True) == 64 + 10 + 11 and G.mouths(s, 64, CFG) == 74 and G.mouths(s, 64, OFF, True) == 64
    for e in f.s["locations"]["list"]:
        e["flags"] = []
    assert G.mouths(f.report(), 64, CFG, True) == 74, "no visitor is served in a private tavern"
    for bad in ({"others_on_map": {"visitors": "many"}, "petitions": {"error": "x"}}, {"others_on_map": None, "petitions": None, "locations": 3}):
        assert G.mouths(normalize({**f.s, **bad}), 64, CFG, True) == 64
    # the brew order's own target
    f = Abbey(visitors=30, residents=10)
    f.s["stocks"]["drink"] = 0

    def brews(cfg):
        return next((p.reason for p in f.day(1, cfg)[1] if p.rule == "drink"), "") + " ".join(f.day(1, cfg)[2])
    import re
    want = [int(re.search(r"below the target of (\d+)", brews(c)).group(1)) for c in (CFG, OFF)]
    assert want[0] * 64 == want[1] * 85, want


@test("the taverns shut before the guests drink the fort dry, the temples and library stay open; open again well over the line, once")
def _():
    f = Abbey(visitors=30)
    drink = f.s["stocks"]["drink"]
    f.day(1)
    f.s["stocks"]["drink"] = 100                      # 1.3 a mouth
    _d, _o, notes = f.day(1)
    assert set(f.doors("INN_TAVERN").values()) == {"residents"}, f.doors()
    assert set(f.doors("TEMPLE").values()) | set(f.doors("LIBRARY").values()) == {"everybody"}
    assert any("drink runs low" in n and "until that is over" in n for n in notes + f.day(1)[2]), notes
    f.s["stocks"]["drink"] = 250                      # 3.3: over the first line, under the second
    for _i in range(5):
        assert not [a for a in f.day(1)[0] if a["type"] == "location_access"]
    f.s["stocks"]["drink"] = drink
    f.day(1)
    assert set(f.doors().values()) == {"everybody"}
    assert not f.m.ext["taverns"].get("guests") and not f.m.ext["taverns"]["yours"]


@test("a hundred visitors on sixty dwarves: all but the library shut to more, open again at half; a small crowd shuts nothing")
def _():
    f = Abbey(visitors=24)
    f.day(1)
    assert set(f.doors().values()) == {"everybody"}
    f.s["others_on_map"]["visitors"] = 100
    f.day(1)
    lib = f.doors("LIBRARY")
    assert set(lib.values()) == {"everybody"} and {v for k, v in f.doors().items() if k not in lib} == {"residents"}, f.doors()
    f.s["others_on_map"]["visitors"] = 40
    f.day(1)
    assert "residents" in f.doors().values()
    f.s["others_on_map"]["visitors"] = 15
    f.day(1)
    assert set(f.doors().values()) == {"everybody"}


@test("the guard: three, one more for each dozen visitors, by the season's most, six at most; none more in a private fort")
def _():
    def want(f, cfg=CFG, pop=64):
        s = f.report()
        s["dwarves"].update(total=pop, adults=pop)
        return soldiers_wanted(s, pop, {**cfg, "guard_min_soldiers": 3}, memory=f.m, floor={"soldiers": 0})
    calm = want(Abbey(visitors=0))
    f = Abbey(visitors=40)
    f.day(1)
    assert want(f) == max(calm, 6) and want(f, OFF) == calm, (want(f), calm)
    f.s["others_on_map"]["visitors"] = 5
    f.day(1)
    assert want(f) == max(calm, 6), "nobody is sent home as the guests go"
    f.day(90)
    assert want(f) == calm
    p = Fort("private")
    p.s["others_on_map"]["visitors"] = 40
    assert G.guard(normalize(p.s), CFG, 90, 3, p.m) == 3
    assert G.guard(Abbey(visitors=40).report(), CFG, 20, 3) == 3, "one adult in eight at most, never under three"


@test("a werebeast known among the guests: no petition is taken by DF's order while it is about, its own is declined; so is a vampire's")
def _():
    f = Abbey(visitors=5)
    f.day(1)
    assert f.s["petitions"]["orders"]["performer"] == 1 and f.s["petitions"]["orders"]["mercenary"] == 0
    f.s["threats"]["were"] = {"outsiders": [{"id": 77, "hfid": 5, "name": "Thob", "visitor": True}]}
    s = f.report()
    assert not any(V.petition_orders_wanted(s, CFG).values()) and V.petition_orders_wanted(s, OFF)["performer"] == 1
    pet = {"id": 9, "type": "Residency", "reason": "Entertain", "applicant": {"unit": 77, "hf": 5, "on_map": True}}
    assert V.residency_verdict(pet, s, CFG, "accept") == (False, "a werebeast")
    other = {**pet, "applicant": {"unit": 78, "hf": 6, "on_map": True}}
    assert V.residency_verdict(other, s, CFG, "accept")[0] is True
    assert V.residency_verdict({**other, "vampire": True}, s, CFG, "accept") == (False, "a vampire")


@test("citizenship is open though the residents are many: a resident made a citizen leaves a place")
def _():
    f = Abbey(visitors=5, residents=30)
    f.s["petitions"]["orders"]["performer"] = 1
    s = f.report()
    w = V.petition_orders_wanted(s, CFG)
    assert w["performer"] == w["scholar"] == w["sanctuary"] == 0 and w["citizenship"] == V.petition_orders_wanted(s, OFF)["citizenship"]


@test("a promised hall: a place of its own from 224 days before its year is out (halls took 66 to 218 days), not from 112")
def _():
    from planner_locations import _location_petition_rules
    assert hall_left(CFG) == 224 and hall_left({**CFG, "homes_hall_left": 112}) == 112
    f = Abbey("a-y256-autumn")
    s = f.report()
    s["projects"]["open"] = [{"kind": "bedrooms", "id": i} for i in range(int(s["projects"].get("max_open") or 2))]
    for days, urgent in ((100, None), (115, True)):
        s["petitions"] = {"agreed": [{"id": 5, "loc": "GUILDHALL", "tier": 1, "profession": "MINER", "days": days}], "pending": []}
        p: list = []
        _location_petition_rules(s, CFG, p, [], {"answer_locations": True, "levels": {}}, Memory())
        got = [x.action.get("urgent") for x in p if x.rule == "petition_build"]
        assert got == ([True] if urgent else []), (days, p)


@test("an alarm in a fort full of guests: the doors shut to new ones and no gate opens sooner for those left outside")
def _():
    f = Abbey(visitors=20)
    f.day(1)
    foe = {"id": 5, "name": "a goblin", "can_reach_dwarves": True, "invader": True, "distance_to_nearest_dwarf": 9}
    f.s["others_on_map"].update(threats=[foe], threats_that_can_reach_dwarves=1)
    f.day(1)
    assert set(f.doors().values()) == {"residents"}
    assert G.quiet_gate(CFG, 39) == 0 and G.quiet_gate(OFF, 39) == 39


@test("the jail: a prisoner nobody feeds is let go as a thirsty one is")
def _():
    from planner_society import _prisoner_water_rule
    import planner_wells
    was, planner_wells.usable_wells = planner_wells.usable_wells, lambda s: [1]
    try:
        for row, says in (({"thirst": 100, "hunger": 60000}, "hunger"), ({"thirst": 10 ** 6, "hunger": 0}, "thirst"),
                          ({"thirst": 100, "hunger": 100}, None), ({"thirst": 100}, None)):
            p: list = []
            _prisoner_water_rule({"justice": {"prisoners": [{"id": 4, "name": "Urist", "days": 30, **row}]}}, CFG, p, [])
            assert bool(p) == bool(says) and (not p or p[0].action["ids"] == [4] and f"die of {says}" in p[0].reason), (row, p)
    finally:
        planner_wells.usable_wells = was



@test("outside reader: a thief who kills the same day is in the killings' book too, so the library shuts; one killing once")
def _():
    f = Abbey()
    f.day(1)
    s = f.report()
    spotted = {"kind": "report", "text": 'Itvid was spotted sneaking around!  "You will not stand between me and Nettlewalk!"'}
    death = {"kind": "citizen_died", "killer": "Itvid", "killer_visitor": True, "killer_kind": "outsider"}
    was, V.citizen_death = V.citizen_death, lambda e: e.get("kind") == "citizen_died"
    try:
        assert V.note_heists(s, f.m, [spotted, death, death]) == 1
    finally:
        V.citizen_death = was
    assert len(f.m.heists) == 1 and [k[1] for k in f.m.visitor_kills] == ["Itvid"], f.m.visitor_kills
    f.day(1)
    assert set(f.doors().values()) == {"residents"}


@test("outside reader: who asks for sanctuary is told from the others; a vampire asking for it holds that order at ask")
def _():
    for r, k in (("seek_sanctuary", "sanctuary"), ("flight", "sanctuary"), ("fear_of_persecution", "sanctuary"), ("entertain_people", "performer"),
                 ("study", "scholar"), ("eradicate_beasts", "monster_hunter"), ("make_a_living_as_a_warrior", "mercenary"), ("whim", "other")):
        assert V.residency_kind({"reason": r}) == k, r
    f = Abbey()
    f.ask("sanctuary", vampire=True)
    f.s["petitions"]["pending"][0]["reason"] = "seek_sanctuary"
    p: list = []
    V._petition_rules(f.report(), CFG, p, [], f.m)
    assert p and "sanctuary" not in p[0].action["orders"] and p[0].action["orders"]["performer"] == 1, p


@test("outside reader: a tavern you keep to the residents stays so after an alarm; the lockout's length holds in a report without settings")
def _():
    f = Abbey()
    f.run(3)
    i = next(iter(f.doors("INN_TAVERN")))
    f.flags(i, ["NON_CITIZENS_ALLOWED"])
    f.run(2)
    assert str(i) in f.m.ext["taverns"]["yours"]
    f.s["others_on_map"].update(threats=[{"id": 5, "name": "a goblin", "can_reach_dwarves": True, "invader": True,
                                          "distance_to_nearest_dwarf": 9}], threats_that_can_reach_dwarves=1)
    f.run(2)
    f.s["others_on_map"].update(threats=[], threats_that_can_reach_dwarves=0)
    f.run(12)
    d = f.doors()
    assert d.pop(i) == "residents" and set(d.values()) == {"everybody"}, (i, f.doors())
    s = f.report()
    s.pop("settings")
    assert V.heist_lockout_days(s, CFG, f.m) == V.heist_lockout_days(f.report(), CFG) == 28



@test("the sliders' reader: a save that gave empty dicts back as [] loses no note of the orders; sanctuary is taken by the verdict as by "
      "the order; claimed artifacts shut no door of an open fort even with planner_taverns off")
def _():
    f = Abbey()
    f.m.petition_orders = {"set": [], "at": [], "before": [], "swept": [], "yours": []}
    s = f.report()
    V.orders_set_by_ai(s, f.m, {"performer": 1, "scholar": 0}, 1000)
    assert f.m.petition_orders["set"] == {"performer": 1, "scholar": 0} and f.m.petition_orders["at"] == {"performer": 1000}
    f.m.petition_orders["yours"] = []
    s["petitions"]["orders"]["performer"] = 0                  # changed by you
    V.note_petition_orders(s, f.m)
    assert list(f.m.petition_orders["yours"]) == ["performer"], f.m.petition_orders
    s["settings"]["traits"]["outsiders"] = -20
    s["stocks"].update(drink=5000, prepared_meals=5000)
    was, V.residency_room = V.residency_room, lambda *_a: None
    try:
        pet = {"id": 9, "type": "Residency", "reason": "seek_sanctuary", "applicant": {"unit": 7, "hf": 5, "on_map": True}}
        assert V.petition_orders_wanted(s, CFG)["sanctuary"] == 1 and V.residency_verdict(pet, s, CFG, "weigh")[0] is True
        assert V.residency_verdict({**pet, "reason": "whim"}, s, CFG, "weigh")[0] is False
    finally:
        V.residency_room = was
    from test_110_taverns_doors import raw
    cfg = {**CFG, "taverns_on": False}
    f = Abbey("a-y256-autumn")
    f.s["artifacts"] = raw()["artifacts"]
    assert V.claimed_shut(f.report(), f.m, cfg), "someone may come for one"
    f.run(4, cfg)
    assert set(f.doors().values()) == {"everybody"}, f.doors()


finish()
