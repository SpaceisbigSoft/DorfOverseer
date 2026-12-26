"""(0.111) What the outside reader found in the rest of the merged branches, mended.

    python tests/test_111_mend_rest.py
"""

from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import test_110_dig_finished as D  # noqa: E402
import test_110_dig_works as DW  # noqa: E402
import test_110_taverns_doors as TD  # noqa: E402
import test_111_floors_pieces as FP  # noqa: E402
import test_111_oldforts_years as OY  # noqa: E402
import test_111_rules_loops as RL  # noqa: E402
import test_111_setup_check as SC  # noqa: E402
import test_111_sliders_late as SL  # noqa: E402
from harness import finish, make_test, test  # noqa: E402
import planner_labor as PL  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, abs_tick  # noqa: E402


@test("two old infections that stand still in their beds hide no third dwarf who is up and grows worse")
def _():
    m = OY.mem()
    for d in range(1, 60, 4):
        s = OY.infected(d)
        OY.PI.note(s, m, OY.CFG, abs_tick(s))
    s = OY.infected(75, rith=150)
    bed = s["infection"]["bed"]
    bed["who"], bed["rediag_waiting"], bed["ready_rediag"] = bed["who"][:1], 1, 1          # (the others lie in beds: not waiting)
    OY.PI.note(s, m, OY.CFG, abs_tick(s))
    p, notes = OY.care(s, m)
    assert [x.action["rediag"] for x in p if x.rule == "bed_rest"] == [True], (p, notes)


def free_time(narrowed, idle, jobs=None):
    real = PL.fort_idle_share
    try:
        PL.fort_idle_share = lambda s, c: idle
        s = {"needs": {"social": {"idle": 3, "citizens": 100}, "needs": {"BeWithFriends": {"badly": 40}}},
             "labor": {"narrowed": narrowed, "jobs": jobs or {j: {"mode": "EverybodyDoesThis"} for j in ("farming", "gathering")}}}
        out = []
        PL._free_time_rule(s, 100, dict(CFG), out, [])
        return [(p.action["job"], p.action.get("widen")) for p in out]
    finally:
        PL.fort_idle_share = real


@test("many long for friends: a detail is narrowed only while the fort is busy; idle, the one narrowed goes back, and none is narrowed")
def _():
    assert free_time({}, 0.05) == [("farming", None)] and free_time({"farming": True}, 0.05) == [("gathering", None)]
    own = {"farming": {"mode": "OnlySelectedDoesThis"}, "gathering": {"mode": "NobodyDoesThis"}}
    assert free_time({"farming": True}, 0.25, own) == [("farming", True)]
    assert free_time({"farming": True}, 0.25) == [("farming", True)] and free_time({}, 0.25) == [], "narrowed to be widened a week later"


@test("a library that had works before the scholars' first term: that term counts too, and four rest it")
def _():
    f = TD.Fort("private")
    f.s["taverns"]["study"], f.s["paper"] = {"n": 0}, {"writing": {"own": 3, "scholars": 3}}
    lib = next(e for e in f.s["locations"]["list"] if e["type"] == "LIBRARY")
    lib["jobs"], lib["have"]["paper"] = {"SCHOLAR": {"filled": 3, "posts": 3}}, 8
    f.s["dwarves"]["needs_medical_care"] = 0
    f.s["military"]["soldiers"] = 40         # (0.114) with 66 of 95 nobody is over the workers' share, and no term begins

    def asked():
        f.norm = TD.normalize(copy.deepcopy(f.s))
        TD.note_cycle(f.norm, f.m)
        f.m.crisis, f.m.recovery = {}, {}
        return [p for p in TD.plan(f.norm, f.m, CFG)[0] if p.rule == "taverns_study"]
    for i in range(4):
        p = asked()
        assert p, i
        TD.record([(p[0], {"ok": True})], f.norm, f.m)
        f.pass_days(90)
    assert not asked(), f.m.ext["taverns"]


@test("one lost piece the game never lets go keeps no spent statue waiting: each ask has its own week")
def _():
    w = {"planned": True, "wants": ["1 Statue"]}
    s = FP.rows({"id": 1, "kind": "Statue", "days": 340, **w}, {"id": 2, "kind": "Table", "days": 900, "reach": False}, **{k: FP.ON for k in "12"})
    m, now, got = D.Memory(), 10 ** 8, []
    for day in range(0, 200):
        for a in D.ask(copy.deepcopy(s), m, now + day * D.TICKS_PER_DAY)[0]:
            if a["type"] == "pieces_drop":
                got.append((day, a["ids"]))
                D.F.record(a, {"ok": False, "rejected": True}, m, now + day * D.TICKS_PER_DAY)
    lost, spent = [d for d, i in got if i == [2]], [d for d, i in got if i == [1]]
    assert len(lost) >= 2 and spent[-1] > lost[0] and len({d for d, _i in got}) == len(got), got
    assert all(b - a >= CFG["finished_again_days"] for x in (lost, spent) for a, b in zip(x, x[1:])), got


@make_test(before=lambda: DW.LuaRuntime is not None)("lua: a lake cistern with its room a level lower: the shaft and the stair on the lake's level are its own too")
def _():
    lua, G, E_ = DW.world()
    lua.execute("""G.lake = {stage = 'dig', plan = {x = 20, y = 20, zr = 2, zb = 1, zw = 5, tunnel = {{x = 24, y = 20}}, stair = {x = 21, y = 20}}}
        E.act({on = true})""")
    assert [E_.at(*t) for t in ((19, 21, 1), (24, 20, 2), (21, 20, 2), (20, 20, 2), (20, 20, 4), (19, 21, 2))] == ["lake_cistern"] * 5 + [None]


@test("a new set-up: DF's own 'current' folder is no second fort; the one save damaged is named, not 'can't be told which'")
def _():
    import dfhack
    import revive
    from unittest.mock import patch
    with SC.Pc() as pc:
        pc.install()
        save = pc.game / "save"
        for n, name in enumerate(("region1", "current")):
            (save / name).mkdir(parents=True)
            (save / name / "world.sav").write_text("x")
            os.utime(save / name / "world.sav", (1000 + n, 1000 + n))
        old = dfhack.CONFIG_PATH
        dfhack.CONFIG_PATH = pc.root / "config.json"
        dfhack.CONFIG_PATH.write_text(json.dumps({"df_launch": str(pc.game / SC.C.EXE), "df_save_dir": str(save)}))
        try:
            assert revive.load_candidates() == (["region1"], None)
            with patch("save_check.damage", lambda c: "all zeros"):
                t, said = [0.0], []
                rv = revive.Reviver(said.append, dfhack=object(), launcher=lambda c: None, clock=lambda: t[0])
                rv.probe, rv.session_ending = lambda: "title", lambda: None
                for _i in range(10):
                    t[0] += 60
                    rv.tick()
            assert any("region1" in x and "damaged" in x for x in said) and not any("which save is meant" in x for x in said), said
        finally:
            dfhack.CONFIG_PATH = old
            revive.LAST_DAMAGED.clear()
            revive.LAST_FORT.unlink(missing_ok=True)


@test("all the brews named is another ask than some: it does not rest for theirs")
def _():
    store = lambda d: {"supplies": {"drink_by_kind": {"PLUMP": 977, "TAIL": 4}}}  # noqa: E731
    went, _n, m = RL.play({"type": "farms_brew_kinds"}, store, days=8)
    assert went == [0, 2, 4]
    assert RL.play({"type": "farms_brew_kinds", "all": True}, store, days=2, memory=m, start=108)[0] == [0]


@test("a quirk that makes room names the new one as this fort calls it")
def _():
    n = 0
    for i in range(1, 4):
        _out, h = SL.live(9, True, i)
        log = next(v for v in h.values() if isinstance(v, list) and any(isinstance(e, dict) and e.get("change") == "faded" for e in v))
        for a, b in zip(log, log[1:]):
            if " made room for " in str(a.get("why")) and b["change"] == "earned" and SL.quirks.data()["quirks"][b["quirk"]].get("names"):
                want = SL.L.own_name(SL.quirks.data()["quirks"][b["quirk"]], h["seed"])
                assert a["why"].endswith(" made room for " + want), (a, want)
                n += 1
    assert n


if __name__ == "__main__":
    sys.exit(finish())
