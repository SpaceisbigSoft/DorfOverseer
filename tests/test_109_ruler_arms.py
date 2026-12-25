"""The ruler's free arms (0.109, brain/ruler_arms.py) and a whole life with them (brain/ruler_loop.py).

    python tests/test_109_ruler_arms.py
"""

from __future__ import annotations

import json
import sys

from harness import test, finish
from ruler_fake import DAY, KINDS, YEAR, World, unlive
import ruler_arms as A
import ruler_charter as charter
import ruler_lease as lease
import ruler_turn as turn
from planner_core import Memory


def rows(**kw):
    w = World()
    w.blocked = set(kw.get("blocked", ()))
    return w.menu(None, None, None, 0)


@test("scripted: the charter's plan first, each kind once; then the need unmet longest, then the cheapest; nothing blocked or locked")
def _():
    b, now = lease.book({}), 100 * YEAR
    menu = rows()
    pick = lambda needs=None, m=menu: [x["row"] for x in A.scripted(b, m, [], now, {}, needs)["agenda"]]  # noqa: E731
    assert pick() == ["hall:bolts"]
    assert pick({"hall:tavern": now - 200 * DAY, "hall:bolts": now - 20 * DAY}) == ["hall:tavern"]
    assert pick({"hall:tavern": now + 5}) == ["hall:bolts"]                       # a need from an undone future is none
    for r in menu:
        r["cost"] = {"labour": 2, "stone": 0, "wood": 0, "days": 10}
    menu = [r for r in menu if r["kind"] != "ambush"]
    pick = lambda needs=None, m=menu: [x["row"] for x in A.scripted(b, m, [], now, {}, needs)["agenda"]]  # noqa: E731
    assert pick() == ["hall:archery"]                                             # all equal, no charter: by id
    b["charter"] = {"plan": ["library", "jail"], "stance": "craft"}
    assert pick() == ["hall:library"]
    b["locked"]["hall:library"] = [now + 9 * DAY, 60]
    at = lambda kind: next(r for r in menu if r["kind"] == kind)  # noqa: E731
    at("jail")["blockers"] = ["no cage"]
    assert pick() == ["hall:archery"]
    b["counts"] = {"archery": [1, 1]}
    assert pick() == ["hall:bait"], "each kind once before one comes again"
    b["counts"] = {}
    del at("archery")["cost"]                                      # no price known: never the cheap one
    assert pick() == ["hall:bait"]
    a = A.scripted(b, [], [], now, {})
    assert a["agenda"] == [] and a["stance"] == "craft"
    assert A.scripted(b, [None, {}, {"id": 5}, "x"], None, now, None)["agenda"] == []


@test("scripted: no more wood or stone than there is, nothing big without idle hands; what is not known is not there")
def _():
    b, now = lease.book({"ruler": {"charter": {"plan": ["bedrooms", "tavern", "jail"], "stance": "grow"}}}), 100 * YEAR
    price = {"bedrooms": (4, 60, 40), "tavern": (3, 40, 20), "jail": (2, 10, 5)}
    menu = [dict(r, cost=dict(zip(("labour", "stone", "wood"), price[r["kind"]]), days=60)) for r in rows() if r["kind"] in price]
    def pick(idle=5, wood=100, boulders=100, blocks=0):
        state = {"people": {"citizens": 80, "idle": idle}, "materials": {"wood": wood, "boulders": boulders, "blocks": blocks}}
        return [x["row"] for x in A.scripted(b, menu, [], now, {}, {}, state)["agenda"]]
    assert pick() == ["hall:bedrooms"] and pick(idle=0) == ["hall:tavern"] and pick(wood=30) == ["hall:tavern"]
    assert pick(boulders=5, blocks=36, idle=0) == ["hall:tavern"] and pick(boulders=5, blocks=6) == ["hall:jail"]
    assert pick(wood=0) == [] and pick(wood=None) == []


@test("scripted: a lease without a step forward in 60 working days is let go, not one nearly finished, young or held back by danger")
def _():
    b, now = lease.book({}), 100 * YEAR
    x = lease.open_lease(b, rows()[0], {"name": "Hall"}, now - 90 * DAY, "scripted", {})
    def close(**work):
        return A.scripted(b, rows(), [], now, {}, {}, {"_leases": {x["id"]: work}})
    assert close(still_days=60, nearly=False)["close"] == [x["id"]]
    assert x["row"] not in [i["row"] for i in close(still_days=60, nearly=False)["agenda"]]
    for work in ({"still_days": 59, "nearly": False}, {"still_days": 80, "nearly": True}, {}, {"still_days": True}):
        assert close(**work)["close"] == [], work
    x["opened"] = now - 20 * DAY
    assert close(still_days=80, nearly=False)["close"] == []
    x["opened"] = now - 90 * DAY
    lease.suspend(b, now)
    assert close(still_days=80, nearly=False)["close"] == []


@test("scripted: a name and a reason of its own for each kind, never the last one's; a squad is not called a hall")
def _():
    b, now, seen = lease.book({}), 100 * YEAR, []
    menu = [dict(rows()[0], why_now="2 temples for 90 dwarves; 60 miss praying")]
    for i in range(3):
        a = A.scripted(b, menu, [], now, {}, {})["agenda"][0]
        assert "2 temples" in a["why"] and len(a["why"]) <= 120 and a["name"] in A.WORDS["temple"][0], a
        seen.append(a["name"])
        x = lease.open_lease(b, menu[0], a, now, "scripted", {})
        lease.close(b, x["id"], "danger", "", now, {})
    assert len(set(seen)) == 3, seen
    d = A.scripted(b, menu, [{"id": "name_squad:4", "params": "name"}], now, {}, {})["decrees"]
    assert d[0]["param"] in A.SQUAD_NAMES


@test("frozen: the plan's order; a kind tried once waits for the others; an unknown kind is no step")
def _():
    b, now = lease.book({}), 100 * YEAR
    b["charter"] = {"plan": ["temple", "garden", "jail", "temple"]}
    pick = lambda: [x["row"] for x in A.frozen(b, rows(), [], now, {})["agenda"]]  # noqa: E731
    assert pick() == ["hall:temple", "hall:jail"]
    b["counts"] = {"temple": [1, 1]}
    assert pick() == ["hall:jail", "hall:temple"]
    b["counts"] = {"temple": [2, 1], "jail": [1, 1]}
    assert pick() == ["hall:jail", "hall:temple"]
    b["charter"] = None
    assert pick() == []


@test("both arms' answers pass the same check as the model's, and every scripted charter the founding's")
def _():
    b, now = lease.book({}), 100 * YEAR
    b["charter"] = {"plan": ["library", "jail"], "stance": "arm"}
    decrees = [{"id": "name_hall:1", "kind": "name_hall", "title": "x", "params": "name"}]
    for arm in (A.scripted, A.frozen):
        a = arm(b, rows(), decrees, now, {})
        got, problems = turn.check_council(json.dumps(a), rows(), decrees, b, now, {})
        assert got == a and not problems, problems
        assert a["decrees"] and a["agenda"]
    b["decrees"] = [{"id": "name_hall:1", "kind": "k", "what": "", "at": now - 90 * DAY, "seen": None}]
    assert A.scripted(b, rows(), decrees, now, {})["decrees"] == []               # not the same one twice
    s = World().state()
    facts = charter.facts(s, list(KINDS))
    for i in range(12):
        c = charter.scripted_charter(s, f"run-{i}")
        got, problems = turn.check_founding(json.dumps(c), facts, {})
        assert got == c and not problems, problems


def _life(mode, years, **kw):
    w = World(**kw).install()
    w.cfg["ruler_mode"] = mode
    try:
        w.run(years * 336)
    finally:
        unlive()
    return w


@test("four years scripted: leases open, are kept, fail and lock out; two decrees seen; the rules' own work is not claimed")
def _():
    w = _life("scripted", 4, broken={"jail"})
    ended = [x["result"] for x in w.what("closed")]
    assert ended.count("met") >= 8 and "missed" in ended, ended
    plan = w.book["charter"]["plan"]
    assert [x["row"].split(":")[1] for x in w.what("opened")][:len(plan)] == plan, (w.what("opened"), plan)
    assert w.what("opened")[0]["by"] == "scripted"
    assert all(x["did"] >= 1 for x in w.what("closed") if x["result"] == "met"), w.what("closed")
    jail = [t for t, x in w.log if x["what"] == "opened" and x["row"] == "hall:jail"]
    assert 1 <= len(jail) <= 2, jail                                              # missed twice: locked for three years
    assert {x["row"] for x in w.what("opened")} == {f"hall:{k}" for k in KINDS}   # each need gets its turn
    assert sum(d.get("did") is not None for d in w.book["decrees"]) >= 2, w.book["decrees"]
    assert len(w.what("opened")) - len(w.what("closed")) in (0, 1)
    said = [e["t"] for e in w.memory.chronicle["entries"] if e["t"].startswith("The ruler")]
    assert any(": kept" in t for t in said) and any("not kept in time: still 0 prison cells, 2 promised" in t for t in said), said


@test("the free chooser lets a dead lease go by itself, in the middle of its time")
def _():
    w = World(broken=set(KINDS)).install()
    m = sys.modules["ruler_catalog"]
    m.slice_ = lambda s, memory, cfg, book, now: {
        "_leases": {x["id"]: {"still_days": (now - x["opened"]) // DAY, "nearly": False} for x in book["leases"]}}
    try:
        w.run(80)
    finally:
        unlive()
    c = w.what("closed")
    assert c and c[0]["result"] == "missed" and "let it go" in c[0]["why"], c


@test("three years frozen: the plan in its order, no call")
def _():
    w = World().install()
    w.cfg["ruler_mode"] = "frozen"
    try:
        w.run(30)
        plan = w.book["charter"]["plan"]
        w.run(3 * 336)
    finally:
        unlive()
    opened = [x["row"].split(":")[1] for x in w.what("opened")]
    assert opened[:len(plan)] == plan, (opened, plan)
    assert len(opened) >= 6 and not w.what("answer", "no_answer")


@test("a siege in the middle: the lease waits, its deadline moves, it goes on a day after; no blame")
def _():
    w = World().install()
    try:
        w.run(30)
        l0 = dict(w.book["leases"][0])
        w.siege = True
        _, ps = w.day()
        assert not ps and w.book["leases"][0]["state"] == "suspended"
        w.run(29)
        w.siege = False
        w.day()
        assert w.book["leases"][0]["state"] == "suspended"
        w.run(2)
        l1 = w.book["leases"][0]
        assert l1["state"] == "open" and l1["id"] == l0["id"] and 30 * DAY <= l1["deadline"] - l0["deadline"] <= 33 * DAY
        w.siege = True
        w.run(130)
        assert w.what("closed")[-1]["result"] == "danger" and not w.book["locked"]
    finally:
        unlive()


@test("its own stop, the ruler away for a month, and the threats unread: each as it should be")
def _():
    w = World().install()
    try:
        w.run(5)
        w.flags = {"food_low": True}
        w.day()
        c = w.what("closed")[-1]
        assert c["result"] == "stopped" and "food runs low" in c["text"], c
        w.flags = {}
        w.run(30)
        assert w.book["leases"]
        w.now += 40 * DAY
        w.day()
        assert w.what("closed")[-1]["result"] == "owner"
        w.run(20)
        s = w.state()
        s["others_on_map"] = {"error": "no"}
        import ruler_loop
        assert ruler_loop.danger(s) is True and ruler_loop.danger(w.state()) is False
    finally:
        unlive()


@test("a save from the middle loaded again: the clock goes back and nothing stays stuck")
def _():
    w = World().install()
    try:
        w.run(200)
        saved, then = json.dumps(w.memory.to_dict()), w.now
        w.run(400)
        n = len(w.log)
        w.now = then                                    # the memory kept (the worst case), the game back
        w.run(300)
        assert [x for t, x in w.log[n:] if x["what"] == "closed" and x["result"] == "met"]
        w.memory = Memory.from_dict(json.loads(saved))  # and as it goes: the save's own memory
        w.now, n = then, len(w.log)
        w.run(300)
        assert [x for t, x in w.log[n:] if x["what"] == "closed" and x["result"] == "met"]
    finally:
        unlive()


if __name__ == "__main__":
    finish()
