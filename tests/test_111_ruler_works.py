"""(0.111, 4.6 and 8.6) Works that get finished: the last pieces of a hall closed too soon, two works side by side, and a bigger menu
of what this fort can finish.

    python tests/test_111_ruler_works.py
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
import harness  # noqa: E402
_all, harness._SHARD = harness._SHARD, (999_998, 999_999)
import test_110_ruler_honest as T  # noqa: E402
import test_109_ruler_works as TW  # noqa: E402
harness._SHARD = _all
from harness import RESULTS, finish, test  # noqa: E402
RESULTS.clear()
import ruler_arms as arms  # noqa: E402
import ruler_card as K  # noqa: E402
import ruler_catalog as C  # noqa: E402
import ruler_facts as F  # noqa: E402
import ruler_lease as lease  # noqa: E402
import ruler_loop as L  # noqa: E402
import ruler_offers  # noqa: E402
import ruler_push as P  # noqa: E402
import ruler_turn as turn  # noqa: E402
from ruler_fake import World, unlive  # noqa: E402

CFG, D = T.CFG, 1200


@test("the bench of 24 Dec: the library closed with 11 of 13 pieces: the two missing are ordered (before: nothing for a month, then 'part')")
def _():
    s, m, b, now, cfg = T.library(waiting={"Table": 1, "Statue": 9, "Chair": 1})
    s["projects"]["open"] = [p for p in s["projects"]["open"] if not p.get("ruler")]
    s["orders"] = []
    s["stocks"].update(boulders=200, wood=100)
    e = b["leases"][0]
    got = P._start_hall(s, m, e, cfg, now)
    assert {p.action["recipe"]: p.action["amount"] for p in got}.items() >= {"stone_table": 1, "stone_chair": 1}.items() or \
        {p.action["recipe"] for p in got} >= {"wooden_table"}, [p.action for p in got]
    assert all(p.action["type"] == "work_order" and "House of Ink" in p.reason for p in got)
    assert P._start_hall(s, m, e, dict(cfg, ruler_last_pieces_on=False), now) == []
    s["projects"]["ruler_halls"][0]["done"] = 13                                     # whole: nothing more
    assert P._start_hall(s, m, e, cfg, now) == []


@test("one hall and one order side by side: each sort has its seat, never two of one; switched off: one in all")
def _():
    row = lambda k, now=0: {"id": f"x:{k}", "kind": k, "measure": k, "now_value": now, "target": 2, "deadline_days": 90, "levers": [f"own:{k}"], "blockers": [],   # noqa: E731
                            "stop_if": [], "repeat": True, "title": f"A {k}", "params": {}}
    for on in (True, False):
        cfg, b = {"ruler_beside_on": on}, lease.book({})
        for k, want in (("temple", True), ("jail", False), ("bolts", on), ("missions", False), ("landmark", False)):
            ok, why = lease.can_open(b, row(k), 100, cfg)
            assert ok is want, (on, k, why)
            if ok:
                lease.open_lease(b, row(k), {"name": "The longest name that a hall may ever have", "why": "w" * 120}, 100, "live", cfg)
        assert lease.seat_free(b, cfg) is False and len(b["leases"]) == (2 if on else 1)
        assert len(json.dumps(b).encode()) < 4000


@test("the made-up fort, two years by the free chooser: more works end met with two seats, at one step a cycle as before, each step on its own work")
def _():
    got = {}
    for on in (False, True):
        w = World().install()
        w.cfg["ruler_beside_on"] = on
        try:
            most, wrong = 0, []
            for _ in range(672):
                _notes, ps = w.day()
                most = max(most, len(w.book["leases"]))
                for e in w.book["leases"]:
                    if e["did"] > w.have[e["kind"]]:
                        wrong.append(e["row"])
            met = [r for r in w.what("closed") if r["result"] == "met" and r["did"]]
            assert not wrong, wrong
            got[on] = (len(met), most, {r["row"].partition(":")[2] in lease.SMALL for r in met})
        finally:
            unlive()
    assert got[False][1] == 1 and got[True][1] == 2, got
    assert got[True][0] >= 1.5 * got[False][0] and got[True][2] == {True, False}, got


@test("two works in the real catalogue: their steps go by turns and are counted each on its own lease")
def _():
    s, m, b, now, cfg = T.library(waiting={"Table": 1})
    s["projects"]["open"] = []
    b["leases"].append({**copy.deepcopy(b["leases"][0]), "id": 4, "row": "work:bolts", "kind": "bolts", "measure": "bolts", "start": 10, "target": 250, "last": 10,
                        "name": "Full Quiver", "levers": ["own:work:bolts"], "did": 0})
    a = [P._proposal({"type": "work_order", "recipe": "stone_table", "amount": 1}, "x")]
    c = [P._proposal({"type": "work_order", "recipe": "bone_bolts", "amount": 5}, "y")]
    had, danger = P._lease_steps, L.danger
    P._lease_steps = lambda s_, m_, e, *_a: a if e["id"] == 3 else c
    P_danger, P.danger, L.danger = P.danger, lambda *_a: "", lambda *_a: False
    try:
        first = set()
        for day in (0, 4):
            ctx, out = SimpleNamespace(memory=m, cfg=cfg, now=(now // (8 * D)) * 8 * D + day * D), []
            L.push(s, ctx, out, [])
            assert [p.action["recipe"] for p in out if p.action.get("recipe")] in (["stone_table", "bone_bolts"], ["bone_bolts", "stone_table"]), out
            first.add(next(p.action["recipe"] for p in out if p.action.get("recipe")))
        assert first == {"stone_table", "bone_bolts"}
        L.record(c[0].action, {"ok": True}, m, now)
        assert [e["did"] for e in b["leases"]] == [2, 1], b["leases"]
        L.record(a[0].action, {"ok": True}, m, now)
        assert [e["did"] for e in b["leases"]] == [3, 1]
    finally:
        P._lease_steps, L.danger, P.danger = had, danger, P_danger
        L.reset()


@test("the card shows both, the hall first; the council's instructions are no longer than they were, and say so")
def _():
    s, m, b, now, cfg = T.library()
    b["leases"].insert(0, {**copy.deepcopy(b["leases"][0]), "id": 4, "row": "work:bolts", "kind": "bolts", "start": 10, "target": 250, "last": 60,
                           "name": "Full Quiver", "title": "Bolts for the crossbows"})
    card = K.build(b, "scripted", now)
    assert card["now"]["name"] == "House of Ink" and card["beside"][0]["name"].startswith("Full Quiver"), card
    page = K.section(card)
    assert "<b>Beside it:</b> Full Quiver (Bolts for the crossbows)" in page and "60 bolts, 250 promised" in page, page
    names = ("build", "craft", "arm")
    old, new = turn.front(names), turn.front(names, True)
    assert "one at a time" not in new and "a hall, and beside it a renewal" in new and "take one of each sort" in new and len(new) <= len(old), (len(old), len(new))


@test("the great hall stands in the dining row's place where the plan keeps one and the fort can dig it: as many rows, no longer a page")
def _():
    import masterplan
    s, m = T.report(), T.Memory()
    s["labor"], s["stocks"]["boulders"] = {"adults": 60, "miners": 5, "dig": 10}, 300      # (0.118: hands, not idle ones)
    s["buildings"]["dining"]["hall"] = 30
    masterplan._plan(m)["slots"] = [{"kind": "great hall", "district": "halls"}]
    row = lambda cfg, s_=s: next(r for r in C.menu(s_, m, {}, cfg) if r["kind"] == "dining")          # noqa: E731
    got, plain = row(CFG), row(dict(CFG, ruler_great_hall_on=False))
    assert got["title"] == "The great hall" and got["params"]["hall"] == ["great hall"] and plain["title"] == "A large dining hall"
    assert got["id"] == plain["id"] and got["measure"] == plain["measure"] and len(got["why_now"]) <= 100, got
    assert len(C.menu(s, m, {}, CFG)) == len(C.menu(s, m, {}, dict(CFG, ruler_great_hall_on=False)))
    assert ruler_offers.great_hall(s, m, CFG, 105) and ruler_offers.great_hall(s, m, CFG, 40) is None
    for change in ({"labor": {"miners": 1}}, {"stocks": {"boulders": 40, "blocks": 10}}):
        t = copy.deepcopy(s)
        for k, v in change.items():
            t[k].update(v)
        assert "The great hall" not in json.dumps([r["title"] for r in C.menu(t, m, {}, CFG)]), change
    e = {"id": 7, "kind": "dining", "params": {"tables": 30, "hall": "great hall"}, "measure": "hall_tables", "start": 30, "target": 45, "name": "Long Bench"}
    a = P._hall_action(s, e, m)
    assert a == {"kind": "dining", "tables": 30, "set_piece": "great hall"}, a
    import ruler_works as W
    act = {"type": "start_project", **a, "ruler": True}
    W.record(act, {"ok": False, "waiting": True, "error": "a danger is about"}, m)
    assert P._hall_action(s, e, m) == a
    W.record(act, {"ok": False, "rejected": True, "error": "no site"}, m)
    assert P._hall_action(s, e, m) == {"kind": "dining", "tables": 30} and row(CFG)["title"] == "A large dining hall"


@test("mist: on the menu only where the forts may build one, and there it waits for his word; what is begun is not touched")
def _():
    W, s, m = TW.W, TW.fort(), T.Memory()
    cfg = {**TW.CFG, "ruler_mist_if_on": True}
    on = {**cfg, "mist_on": True}
    assert W.row("mist", s, m, cfg) is None and W.row("mist", s, m, on)["block"] == [] and W.row("mist", s, m, TW.CFG)
    assert W.row("magma", s, m, cfg)                                         # (the others as they were)
    assert W.apply(s, m, on)["mist_on"] is False
    for c in ({"ruler_mode": "off"}, {"ruler_works_rows": 0}, {"ruler_mist_if_on": False}, {"ruler_works_on": False}):
        assert W.apply(s, T.Memory(), {**on, **c})["mist_on"] is True, c
    begun = TW.fort(waterworks=TW.mist("digging", dig_left=4))
    assert W.apply(begun, T.Memory(), on)["mist_on"] is True
    b = lease.book(m.ext)
    r = W.row("mist", s, m, on)
    lease.open_lease(b, C._row("mist", r["now"], r["target"], r["why"], r["block"], b, "great:mist", repeat=False), {"name": "Veil"}, TW.abs_tick(s), "live", on)
    assert W.apply(s, m, on)["mist_on"] is True and W.apply(s, m, on)["ruler_water"] == "mist"


@test("read again in the last days: a promise reached then is kept, not 'could not be measured'")
def _():
    row = {"id": "work:bolts", "kind": "bolts", "measure": "bolts", "now_value": 0, "target": 5, "deadline_days": 20, "levers": ["own:b"], "blockers": [],
           "stop_if": [], "repeat": True, "title": "Bolts", "params": {}}
    b, out = lease.book({}), []
    lease.open_lease(b, row, {"name": "x"}, 0, "live", {})
    for day in range(1, 60):
        v = None if 19 <= day < 29 else 5 if day >= 29 else 1
        out += [(day, e["row"]["result"]) for e in lease.step(b, {"bolts": v}, {}, day * D, {}) if e["event"] == "closed"]
    assert [r for _day, r in out] == ["met"], out


@test("a work that waits is not lost for one report that could not be read; gone from the menu for good, it goes after three days")
def _():
    row = {"id": "hall:jail", "kind": "jail", "measure": "jail_cells", "now_value": 0, "target": 2, "deadline_days": 90, "levers": ["x"], "blockers": [],
           "stop_if": [], "repeat": True, "title": "A jail", "params": {}}
    b = lease.book({})
    b["agenda"] = [{"row": "hall:jail", "name": "Cold Door", "why": "x", "params": {}}]
    assert lease.next_agenda(b, [], 100 * D, {}) is None and b["agenda"], b
    assert lease.next_agenda(b, [row], 101 * D, {})[0]["name"] == "Cold Door"
    assert lease.next_agenda(b, [], 102 * D, {}) is None and lease.next_agenda(b, [], 106 * D, {}) is None and not b["agenda"]


@test("small faults an outside reader found: a hall's name in the game's letters, the stop sign of a hurried work, no charter of works switched off")
def _():
    menu = [{"id": "hall:jail", "params": {}}]
    say = lambda n: turn.check_council(json.dumps({"agenda": [{"row": "hall:jail", "name": n, "why": "x"}]}), menu, [], {}, 1, {})      # noqa: E731
    assert say("Urist\u2019s Gate")[0]["agenda"][0]["name"] == "Urist's Gate" and say("Hall of \u014cth")[0]["agenda"][0]["name"] == "Hall of Oth"
    got, problems = say("\u6c49\u5b57")
    assert got["agenda"] == [] and "letters the game can't show" in problems[-1]
    import ruler_night as N
    text = "\n".join(N._stops([{"result": "stopped", "why": "food_low; the fort hurried it"}], []))
    assert "- food_low: food runs low: ended 1" in text and "suspended too long" not in text, text
    assert K.result_words({"result": "stopped", "why": "food_low; the fort hurried it"}) == "given up: food runs low"
    kinds = C.offered_kinds(dict(CFG, ruler_works_on=False))
    assert not set(kinds) & {"mist", "magma", "landmark"} and "temple" in kinds
    assert "mist" not in C.offered_kinds(CFG) and "mist" in C.offered_kinds(dict(CFG, mist_on=True)) and "magma" in C.offered_kinds(dict(CFG, ruler_trial_works_on=True))


if __name__ == "__main__":
    finish()
