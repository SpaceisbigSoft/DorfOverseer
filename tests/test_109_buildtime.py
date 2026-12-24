"""(0.109 buildtime) Levels built sooner: brain/planner_build_time.py, brain/features/f_buildtime.py,
on season reports of the 5 Dec run (tests/fixtures/f106/states).

    python tests/test_109_buildtime.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner  # noqa: E402,F401  (loads the features)
from planner import Memory, PLANNER_CONFIG, plan, select  # noqa: E402

CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, buildtime_on=False)
YEAR = 403200


def state(name: str) -> dict:
    return json.loads(gzip.decompress((ROOT / "tests" / "fixtures" / "f106" / "states" / f"{name}.json.gz").read_bytes()))


def later(s: dict, days: int) -> dict:
    s = copy.deepcopy(s)
    t = s["date"]["tick"] + days * 1200
    s["date"]["year"], s["date"]["tick"] = s["date"]["year"] + t // YEAR, t % YEAR
    return s


def given_up(s: dict, cfg=CFG) -> set:
    return {p.action["project_id"] for p in plan(copy.deepcopy(s), Memory(), cfg)[0]
            if p.action.get("type") == "cancel_project"}


def orders(s: dict, m=None, cfg=CFG) -> dict:
    ps = plan(copy.deepcopy(s), m or Memory(), cfg)[0]
    return {p.action["recipe"]: p for p in ps if p.rule == "buildtime"}


@test("E, spring 254: a bedrooms and a barracks level in reach, the miners elsewhere: not given up at 56 days")
def _():
    s = later(state("e-y254-spring"), 12)               # 64 and 58 days old, nothing dug
    assert {54, 55} <= given_up(s, OFF), "the old rule gave them up"
    assert {54, 55} <= given_up(s, dict(CFG, buildtime_dig_waits=False))
    assert not {54, 55} & given_up(s)
    notes = plan(copy.deepcopy(s), Memory(), CFG)[1]
    assert any("project 54" in n and "keeps its place" in n for n in notes), notes


@test("still given up: out of reach, reach not read, no miner, no other level dug, or after 168 days")
def _():
    s = later(state("e-y254-spring"), 12)

    def with_(fn):
        t = copy.deepcopy(s)
        fn(t, {p["id"]: p for p in t["projects"]["open"]})
        return given_up(t)
    assert 54 in with_(lambda t, p: p[54]["dig"].update(reach={"checked": 46, "reachable": 0, "tiles": 46}))
    assert 54 in with_(lambda t, p: p[54]["dig"].pop("reach"))
    assert 54 in with_(lambda t, p: t["labor"].update(miners=0))
    assert 54 in with_(lambda t, p: t["labor"].pop("miners"))
    assert 54 in with_(lambda t, p: [q["dig"].update(digging=0) for q in p.values() if q.get("dig")])
    assert 54 in given_up(later(s, 110))


@test("an urgent level that finds no place at all: one waiting level gives way to it")
def _():
    from planner_build_time import dig_waits
    from planner_core import Proposal
    s = later(state("e-y254-spring"), 12)

    def left(cap, urgent):
        t = copy.deepcopy(s)
        t["projects"]["max_open"] = cap
        ps = [Proposal("project", {"type": "cancel_project", "project_id": i, "unreached": True}, "", 4) for i in (54, 55)]
        ps.append(Proposal("bottleneck", {"type": "start_project", "kind": "workshops", "urgent": urgent}, "", 4))
        dig_waits(t, CFG, ps, [])
        return len(ps) - 1
    n = len(s["projects"]["open"])
    assert left(n - 2, True) == 1 and left(n - 1, True) == 0 and left(n - 2, False) == 0


@test("F, summer 254: 24 beds waited for, 5 on order: the rest ordered beside them, once")
def _():
    s = state("f-y254-summer")
    beds = sum((p.get("furnish") or {}).get("waiting", {}).get("Bed", 0) for p in s["projects"]["open"]
               if isinstance((p.get("furnish") or {}).get("waiting"), dict))
    assert beds == 24 and sum(o["amount_left"] for o in s["orders"] if o.get("recipe") == "wooden_bed") == 5

    def new_beds(cfg):
        return sum(p.action["amount"] for p in plan(copy.deepcopy(s), Memory(), cfg)[0]
                   if p.action.get("recipe") == "wooden_bed" and p.rule in ("furniture", "planned_parts", "buildtime"))
    assert new_beds(OFF) == 0, "the old rules waited for the open order to end"
    got = orders(s)
    assert 18 <= got["wooden_bed"].action["amount"] <= 19, got["wooden_bed"].action
    m = Memory()
    ps = plan(copy.deepcopy(s), m, CFG)[0]
    assert any(p.rule == "buildtime" for p in select(ps, s, m, CFG)[0]), "it gets through the limits"
    s["orders"].append({"id": 99999, "by_ai": True, "recipe": "wooden_bed", "active": True, "validated": True,
                        "amount_left": got["wooden_bed"].action["amount"], "amount_total": 19})
    assert "wooden_bed" not in orders(s)


@test("beds only from logs in reach; a stone bench without stone: the piece waits")
def _():
    s = state("f-y254-summer")
    s["supplies"]["wood_reach"] = 5
    assert "wooden_bed" not in orders(s)
    s["stone_use"]["usable"] = 0
    assert not any(r.startswith("stone_") for r in orders(s))


@test("A, winter 251: a barracks well under way and idle benches: its pieces made now, once a level")
def _():
    s, m = state("a-y251-winter"), Memory()
    assert not orders(s, cfg=dict(CFG, buildtime_early=False))
    got = orders(s, m)
    assert got["stone_armor_stand"].action["amount"] == 4 and "early" in got["stone_armor_stand"].action, got
    import features
    from planner_core import abs_tick
    m.ext.setdefault("buildtime", {})
    for p in got.values():
        features.record(p.action, {"ok": True}, m, abs_tick(s), CFG)
    assert m.ext["buildtime"]["early"]["25"], m.ext
    assert not orders(s, m), "asked again for the same level"


@test("no piece made ahead beside a full bench, nor for a level hardly begun")
def _():
    s = state("a-y251-winter")
    t = copy.deepcopy(s)
    t["orders"] += [{"id": 7000 + i, "by_ai": True, "recipe": r, "active": True, "validated": True, "amount_left": 30,
                     "amount_total": 30} for i, r in enumerate(("stone_blocks", "wooden_barrel"))]
    assert not orders(t)
    for p in s["projects"]["open"]:
        if p.get("dig"):
            p["dig"]["dug"] = 5
    assert not orders(s)


@test("two orders of beds the levels wait for all of: the still one is no copy to cancel")
def _():
    from planner_build_time import copies_kept
    from planner_core import Proposal
    s = state("f-y254-summer")
    s["orders"] = [{"id": i, "by_ai": True, "recipe": "wooden_bed", "amount_left": n} for i, n in ((1, 5), (2, 19))]

    def left(cfg=CFG, **a):
        ps = [Proposal("stuck_order", dict({"type": "cancel_work_order", "order_id": 1}, **a), "copy", 6)]
        copies_kept(s, cfg, ps)
        return len(ps)
    assert left() == 0 and left(OFF) == 1
    assert left(stuck="wooden_bed") == 1, "a stuck order alone goes as before"
    s["orders"][1]["amount_left"] = 40
    assert left() == 1, "more on order than waited for: a copy"


if __name__ == "__main__":
    finish(__doc__)
