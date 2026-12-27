"""(0.118c) Few levels at once where few dig (features/f_dig_crew.turns_filter).

Eight first years of 26 Dec: 4 to 5 tiles a digger's day, with two levels open or with four.

    python tests/test_118c_tables_turns.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test  # noqa: E402
from features import f_dig_crew as F  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402

test = make_test()


def level(id_, kind="workshops", dug=5, total=150, phase="dig"):
    return {"id": id_, "kind": kind, "phase": phase, "dig": {"dug": dug, "total": total}}


def left(open_, asked, people=20, crew=2, causes=(), zones=None, **cfg):
    s = {"projects": {"open": open_}, "dwarves": {"total": people}, "dig_crew": {"n": crew, "size": crew},
         "buildings": {"zones": {"DiningHall": 1} if zones is None else zones}, "_dig_causes": list(causes)}
    props = [Proposal("r%d" % i, {"type": "start_project", **a}, "", 3) for i, a in enumerate(asked)]
    notes = []
    ctx = SimpleNamespace(cfg={**PLANNER_CONFIG, **cfg}, memory=SimpleNamespace(ext={"dig_crew": {}}), now=0)
    F.starts_filter(s, ctx, props, notes)
    return [p.action["kind"] + ("!" if p.action.get("urgent") or p.action.get("need") else "") for p in props], notes


ASK = [{"kind": "workshops", "shops": ["Loom"]}, {"kind": "dining", "tables": 8, "urgent": True}, {"kind": "bedrooms", "need": "beds"}]
TWO = [level(12, "bedrooms"), level(13)]


@test("day 215 of the Merchant city: two diggers, two levels being dug: the loom waits, what is urgent and the beds do not")
def _():
    got, notes = left(TWO, ASK)
    assert got == ["dining!", "bedrooms!"], got
    assert any("2 levels are being dug by 2 digger(s)" in n for n in notes), notes


@test("not held: one level being dug, one of two dug out or furnished, more diggers, a grown fort, the switch off")
def _():
    for open_, kw in ((TWO[:1], {}), ([TWO[0], level(13, dug=150)], {}), ([TWO[0], level(13, phase="furnish")], {}),
                      ([TWO[0], level(13, "well")], {}), (TWO, {"crew": 3}), (TWO, {"people": 30}), (TWO, {"dig_crew_open_on": False}), (TWO, {"crew": None})):
        assert left(open_, ASK, **kw)[0][0] == "workshops", (open_, kw)


@test("the feature is taken by the brain (a config name of another feature's would leave the whole crew out)")
def _():
    import features
    assert PLANNER_CONFIG.get("dig_crew_open_on", F.CONFIG["dig_crew_open_on"]) is True
    assert all(k.startswith("dig_crew_") for k in F.CONFIG), sorted(F.CONFIG)
    assert features


@test("a level nobody can get to, or that has stood for twelve weeks, holds nothing up")
def _():
    for c in ({"id": 13, "cause": "unreached", "days": 9}, {"id": 13, "cause": "food", "days": 84}):
        assert left(TWO, ASK, causes=[c])[0][0] == "workshops", c
    assert left(TWO, ASK, causes=[{"id": 13, "cause": "behind", "days": 9}])[0][0] == "dining!"


@test("the first dining hall waits for the bedrooms, for no other level; the second waits its turn")
def _():
    ask, other = [{"kind": "dining", "tables": 4}], [level(13), level(14)]
    assert left(other, ask, zones={})[0] == ["dining"]
    assert left(TWO, ask, zones={})[0] == []
    assert left(other, ask)[0] == []
    assert left(other + [level(15, "dining", phase="furnish")], ask, zones={})[0] == []


if __name__ == "__main__":
    sys.exit(finish())
