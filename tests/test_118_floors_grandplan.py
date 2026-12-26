"""(0.118 9.2) Is the grand plan followed? What goes into it, what is counted, what a `long` is judged by.

tools/grandplan_years.py over the reports of forts B and F showed: bedrooms asked for with need = "beds" (14 of the
seventh game's 22 bedrooms levels) were never offered to it; it was drawn for 50 dwarves in forts that had 78 to 97
two years later; its void was told in the journal once a ring; and "60% of its rooms dug" could not come true in a
fort of eight years, which begins one to four levels a year.

    python tests/test_118_floors_grandplan.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import features  # noqa: E402
import planner_grandplan as P  # noqa: E402
from effects import court_grandplan as E  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG  # noqa: E402

features.load()
YEAR = 336 * 1200
T0 = 252 * YEAR


def report(step="build", t=T0, used=0, void="wait", **kw):
    return {"date": {"year": t // YEAR, "tick": t % YEAR}, "society": {"pop_cap": 100},
            "grand_plan": {"step": step, "void": void, "levels": [{"family": "homes", "used": used, "free": 40 - used}, {"family": "works", "used": 0, "free": 9}]}, **kw}


def begin(m, reply, **kw):
    a = {"type": "start_project", "kind": "bedrooms", **kw}
    P.record(a, {"ok": True, **reply}, m, T0)


def rule(s, m, t=T0):
    ps = []
    P.plan_rule(s, NS(memory=m, cfg=dict(PLANNER_CONFIG, grandplan_on=True), traits={}, citizens=32, now=t), ps, [])
    return ps


@test("bedrooms for those without a room, and a shop for a need, are offered to it; the urgent, a mood's, the ruler's never")
def _():
    def offered(**kw):
        p = NS(action={"type": "start_project", "kind": "bedrooms", **kw})
        P.offer(report(), None, [p], [])
        return p.action.get("grand") is True
    assert offered() and offered(need="beds") and offered(kind="workshops", need="paper")
    for k in ("urgent", "mood", "crossbows", "dormitory", "ruler"):
        assert not offered(**{k: True}) and not offered(need="drink", **{k: True}), k
    assert not offered(join="band") and not offered(kind="hospital")


@test("drawn for what the fort will be: its population cap; fewer once no place was found for that many")
def _():
    assert P.size(32) == 50 and P.size(32, 100) == 100 and P.size(32, 60) == 60 and P.size(90, 60) == 100
    assert P.size(32, 100, True) == 50 and P.size(32, 9) == 50 and P.size(32, 999) == 100 and P.size(5, None) == 30
    m = Memory()
    P.record({"type": "grand_plan", "step": "compose"}, {"ok": True, "step": "composing"}, m, T0)
    P.record({"type": "grand_plan", "step": "compose"}, {"ok": False, "error": "the void waits"}, m, T0)
    assert not m.ext.get("grandplan", {}).get("refused")
    m.ext["grandplan"] = {}
    P.record({"type": "grand_plan", "step": "compose"}, {"ok": False, "error": "no place for a plan: no 5 levels of sound rock"}, m, T0)
    assert m.ext["grandplan"]["refused"] is True


@test("counted since it was drawn: in it, why not, what could not wait apart; rooms that stood already, refusals and dry runs are none")
def _():
    m = Memory()
    begin(m, {"grand": {"level": 1}}, grand=True)
    assert "book" not in m.ext.get("grandplan", {}), "not drawn yet"
    rule(report("compose"), m)
    assert "book" not in m.ext["grandplan"]
    s = report()
    rule(s, m)
    assert s["_grand"] == {"drawn": T0, "asked": 0, "in": 0, "held": 0, "why": {}}
    for _i in range(3):
        begin(m, {"grand": {"level": 1}}, grand=True)
    begin(m, {"not_in_plan": "the plan has no room left for it"}, grand=True)
    begin(m, {}, urgent=True)
    begin(m, {"how": "free_room", "joined": 4}, kind="workshops", grand=True)
    begin(m, {"reused": 3}, grand=True)
    begin(m, {"ok": False}, grand=True)
    begin(m, {"dry_run": True}, grand=True)
    begin(m, {}, kind="hospital")
    s = report(used=24)
    rule(s, m)
    assert s["_grand"] == {"drawn": T0, "asked": 4, "in": 3, "held": 1, "why": {"the plan has no room left for it": 1}}, s["_grand"]
    got = {x["name"]: x["read"](s) for x in E.MEASURES}
    assert got == {"levels begun since the plan was drawn that stand in it, of those that could wait (%)": 75,
                   "levels begun since the plan was drawn that could wait": 4, "levels begun since that could not": 1,
                   "rooms of the plan dug (%)": 49, "levels of the plan begun": 1}, got
    rule(report("compose"), m)
    assert "book" not in m.ext["grandplan"], "an older save: gone with the plan"


@test("three levels are too few to judge by: no measure of the plan says met or not met")
def _():
    from effects import good_test
    s = report(used=2, _grand={"asked": 3, "in": 0, "held": 5, "why": {}})
    assert all(x["read"](s) is None for x in E.MEASURES if good_test(x["good"]))
    assert all(x["read"]({}) is None for x in E.MEASURES)


@test("the journal: drawn once, its void done once whatever the rings, and once a year how it was followed")
def _():
    m = Memory()
    rule(report(), m)
    told = []
    for i, (step, void) in enumerate((("build", "wait"), ("void", "hollow"), ("build", "cutting"), ("void", "void"), ("build", "cutting"), ("build", "done"), ("build", "done"))):
        told += [(r["step"], r.get("void")) for r in P.journal(report(step, T0 + i, void=void), m)]
    assert told == [("build", "wait"), ("build", "done")], told
    begin(m, {"grand": {"level": 1}}, grand=True)
    begin(m, {"not_in_plan": "nobody can walk to the plan's staircase"}, grand=True)
    assert P.journal(report(t=T0 + YEAR - 1, void="done"), m) == []
    (r,) = P.journal(report(t=T0 + YEAR, used=12, void="done"), m)
    assert (r["years"], r["asked"], r["in"], r["used"], r["free"]) == (1, 2, 1, 12, 37) and "1 of the 2 levels" in r["text"], r
    assert P.journal(report(t=T0 + YEAR + 9, void="done"), m) == []
    m.ext["grandplan"]["told"] = ["void", "void"]
    assert P.journal(report(t=T0 + YEAR + 9, void="cutting"), m) == [], "told before 0.118"
    assert P.journal({"date": report()["date"]}, m) == []


@test("the real builder: bedrooms asked for with a need stand in the plan, the need kept on the project")
def _():
    need_lua()
    import test_109_grandplan as T
    g = T.boot()
    T.composed(g, "open", 2, n=100)
    r = T.py(g.S.start(g.t(dict(kind="bedrooms", rooms=8, room_size=3, need="beds"))))
    assert r["ok"] and r.get("grand") and r.get("need") == "beds", r


@test("on the model: a season of a grown fort's report, the whole cycle and the real builder: the plan is asked for and drawn, its book begins")
def _():
    need_lua()
    import os
    import tempfile
    os.environ["DFAI_LOG_DIR"] = tempfile.mkdtemp(prefix="dfai-plan-")
    os.environ.setdefault("DFAI_STRATEGIST_SHADOW", "0")
    sys.path.insert(0, str(ROOT / "tools"))
    import grandplan_years as Y
    import play_forward as PF
    was = PLANNER_CONFIG["grandplan_on"]
    r = Y.run([PF.read(ROOT / "tests/fixtures/f110/states/f-y253-summer.json.gz")], None, 0.2, 3, 20, 2, say=lambda x: None)
    assert r["drawn"] is not None and r["asked"]["grand_plan"], r["asked"].most_common(9)
    assert r["book"]["book"]["asked"] == 0 and [j["step"] for j in r["journal"]] == ["build"], (r["book"], r["journal"])
    assert PLANNER_CONFIG["grandplan_on"] is was


if __name__ == "__main__":
    sys.exit(finish())
