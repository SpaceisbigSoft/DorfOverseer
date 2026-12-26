"""(0.109.4) The ruler followed step by step at the desk: his stance beside an open lease, what waits behind a
lease, an order given again, two orders of one council, a name the game can't show.

    python tests/test_1094_ruler_work.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

import digest  # noqa: E402
import planner  # noqa: E402
import ruler_catalog as C  # noqa: E402
import ruler_lease as lease  # noqa: E402
import ruler_loop as L  # noqa: E402
import ruler_turn as T  # noqa: E402
from planner_core import Memory, Proposal, abs_tick  # noqa: E402

# (0.110: 0.109's stances here, which only copy the fort's steps; those with orders of their own: test_110_ruler_stance)
CFG = {**planner.PLANNER_CONFIG, **C.RULER_CONFIG, "ruler_mode": "scripted", "ruler_stances_on": False}
DAY = 1200


def fort():
    f = ROOT / "tests" / "fixtures" / "f106" / "states" / "b-y252-winter.json.gz"
    s = digest.normalize(json.loads(gzip.open(f).read()))
    s["supplies"]["statues"] = 1
    return s


def answer(**over):
    return {"agenda": [], "stance": None, "decrees": [], "close": [], "line": "", "wish": "", **over}


def pushed(s, m, cfg=CFG, fort_steps=()):
    ps = list(fort_steps)
    L.push(s, SimpleNamespace(memory=m, cfg=cfg, now=abs_tick(s)), ps, [])
    return [p for p in ps if p.rule == "ruler"]


@test("a stance has the slot while the open lease has no step to send; the lease's own step goes first, and what the "
      "stance sent is not counted as the lease's")
def _():
    s, m = fort(), Memory()
    L.reset()
    b = lease.book(m.ext)
    row = next(r for r in C.menu(s, m, b, CFG) if r["kind"] == "temple")
    e = lease.open_lease(b, row, {"name": "The Work", "why": "wanted"}, abs_tick(s), "scripted", CFG)
    b["stance"] = {"name": "build", "until": abs_tick(s) + 84 * DAY}
    first = pushed(s, m)
    assert [p.action["type"] for p in first] == ["start_project"]
    L.record(first[0].action, {"ok": True, "project_id": 900}, m, abs_tick(s))
    assert m.ext["ruler"]["leases"][0]["did"] == 1
    got = pushed(s, m)
    assert [p.action["type"] for p in got] == ["place_in_zone"], got
    L.record(got[0].action, {"ok": True}, m, abs_tick(s))
    assert m.ext["ruler"]["leases"][0]["did"] == 1 and m.ext["ruler_slot"]["dressed"]
    m.ext["ruler_slot"].pop("dressed")
    # an order of the stance's, which the catalogue books on whatever lease is open
    m.ext["ruler"]["stance"]["name"] = "craft"
    order = Proposal("gem_cutting", {"type": "work_order", "recipe": "cut_gems", "amount": 1}, "c", 6, True)
    got = pushed(s, m, fort_steps=[order])
    assert [p.action["recipe"] for p in got] == ["cut_gems"]
    L.record(got[0].action, {"ok": True}, m, abs_tick(s))
    assert m.ext["ruler"]["leases"][0]["did"] == 1 and order.action.get("ruler") is None
    m.ext["ruler"]["stance"]["name"] = "build"
    assert pushed(s, m, dict(CFG, ruler_stance_beside_on=False)) == []
    m.ext["ruler"]["leases"][0].update(state="suspended", since=abs_tick(s))
    assert pushed(s, m) == [] and e["id"] == 1
    L.reset()


@test("what waits behind a lease does not age: its sixty days begin again when the lease has ended")
def _():
    now, b = 250 * lease.YEAR, lease.book({})

    def row(k, *blockers):
        return {"id": f"hall:{k}", "kind": k, "title": k, "measure": k, "now_value": 0, "target": 1, "deadline_days": 100,
                "stop_if": [], "levers": [k], "params": {}, "blockers": list(blockers), "repeat": True}
    b["agenda"] = [{"row": f"hall:{k}", "name": k, "why": "", "params": {}} for k in ("library", "temple")]
    menu = [row("library", "no hands"), row("temple")]
    item, got = lease.next_agenda(b, menu, now, CFG)
    assert item["row"] == "hall:temple"
    e = lease.open_lease(b, got, item, now, "live", CFG)
    b["agenda"] = [x for x in b["agenda"] if x["row"] != "hall:temple"]
    now += 80 * DAY
    lease.close(b, e["id"], "met", "", now, CFG)
    blocked = [row("library", "the ruler's last building work is not finished")]
    assert lease.next_agenda(b, blocked, now, CFG) is None
    assert [x["row"] for x in b["agenda"]] == ["hall:library"]          # was dropped the day the temple stood
    assert lease.next_agenda(copy.deepcopy(b), [row("library")], now + 9 * DAY, CFG)[0]["row"] == "hall:library"
    lease.next_agenda(b, blocked, now + 61 * DAY, CFG)
    assert b["agenda"] == []                                            # its own sixty days still count


@test("an order whose id comes again is given again, a new name for a refused one too; the very same is not doubled")
def _():
    now, b = 250 * lease.YEAR, lease.book({})
    offers = [{"id": "slab:raise", "kind": "slab", "title": "Slabs", "params": [1, 2]},
              {"id": "name_hall:7", "kind": "name_hall", "title": "Name it", "params": "name"}]

    def give(at, *orders):
        return L._apply(b, answer(decrees=[{"id": i, "param": p} for i, p in orders]), offers, at, "live", CFG)[-1]["decrees"]
    assert give(now, ("slab:raise", 2), ("name_hall:7", "Old Lantern")) == [["slab:raise", 2], ["name_hall:7", "Old Lantern"]]
    b["decrees"][0]["seen"] = now + DAY
    assert give(now + 30 * DAY, ("name_hall:7", "Old Lantern")) == []                 # still to be carried out
    assert give(now + 31 * DAY, ("name_hall:7", "New Lantern")) == [["name_hall:7", "New Lantern"]]
    assert give(now + 90 * DAY, ("slab:raise", 2)) == [["slab:raise", 2]]             # done before: other slabs now
    assert sorted((d["id"], d["what"], d["seen"]) for d in b["decrees"]) == [
        ("name_hall:7", "New Lantern", None), ("slab:raise", 2, None)]


@test("two orders of one council: the second is carried out though the game refuses the first for good")
def _():
    s, m = fort(), Memory()
    s["noble_rooms"] = {"free": {"bedroom": 5}, "nobles": []}        # (0.117: a room is given only while there is one to spare)
    s["needs"]["stressed"] = [{"id": u, "name": f"Urist {u}", "bedroom": False} for u in (11, 12)]
    L.reset()
    b, given = lease.book(m.ext), []
    b["decrees"] = [{"id": f"room:{u}", "kind": "room", "what": "bedroom", "at": abs_tick(s), "seen": None} for u in (11, 12)]
    for _day in range(40):
        ps = pushed(s, m)
        ok, _held = planner.select(ps, s, m, CFG)
        out = [(p, {"ok": p.action["unit_id"] == 12, "error": "no such dwarf"}) for p in ok if p.rule == "ruler"]
        planner.record(out, s, m)
        for p, r in out:
            L.record(p.action, r, m, abs_tick(s))
            given.append(p.action["unit_id"])
        s = copy.deepcopy(s)
        s["date"]["tick"] += DAY
        if s["date"]["tick"] >= lease.YEAR:
            s["date"].update(tick=s["date"]["tick"] - lease.YEAR, year=s["date"]["year"] + 1)
    seen = {d["id"]: d.get("did") for d in m.ext["ruler"]["decrees"]}
    assert given[0] == 11 and given.count(12) == 1, given
    assert seen["room:11"] is None and seen["room:12"] is not None
    L.reset()


@test("a name is given in letters the game shows: the curly apostrophe and the long o are put right, others refused aloud")
def _():
    rows = [{"id": "name_hall:7", "kind": "name_hall", "title": "Name it", "params": "name"}]

    def name(text):
        got, problems = T.check_council(json.dumps(answer(decrees=[{"id": "name_hall:7", "param": text}])), [], rows, {}, 9, CFG)
        return [d["param"] for d in got["decrees"]], problems
    assert name("Urist’s Hall") == (["Urist's Hall"], []) and name("Dōm of Åth") == (["Dom of Åth"], [])
    got, problems = name("Зал")
    assert got == [] and "letters the game can't show" in problems[0]
    lua = (ROOT / "lua" / "ai-feat-naming.lua").read_text(encoding="utf-8")
    assert set(lua.split("utf8.codes('")[1].split("'")[0]) == set(T._FONT)


finish()
