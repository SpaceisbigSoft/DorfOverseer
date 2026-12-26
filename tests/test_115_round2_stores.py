"""(0.115 round 2, stores) Codex's findings on the hauled loads, the first places and the memory's keeper, each red before.

    python tests/test_115_round2_stores.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import test_109_donow as TD  # noqa: E402
import test_115_latebuild_parts as TP  # noqa: E402
import test_115_ram_short as TR  # noqa: E402
import test_115_refloads_hands as TH  # noqa: E402
from harness import finish, make_test, need_lua  # noqa: E402

test = make_test(before=TR.reset)
M, DAY = TR.M, 1200


@test("a patient waits: the few who can diagnose and the hospital's doctor carry nothing; the orderlies, everybody, do; none waits: all do")
def _():
    f = TH.crew(folk=9)
    f.fill()
    f.lua.execute("""local W = ...
        local env, was = W.A, W.A.reqscript
        env.df.unit_labor.DIAGNOSE, env.df.unit_labor.SUTURING = 60, 61
        env.df.occupation_type = {[7] = 'DOCTOR', [0] = 'TAVERN_KEEPER'}
        W.care = {hands = 9, waiting = 1}
        env.reqscript = function(n)
            if n == 'ai-military' then return {HOSPITAL_LABORS = {'DIAGNOSE', 'SUTURING'}, care_need = function() if not W.care then error('unread') end return W.care end} end
            return was(n)
        end
        for i, u in ipairs(W.folk) do u.occupations = {}; u.status.labors[61] = true end
        W.folk[1].status.labors[60] = true; W.folk[2].occupations = {{type = 7}}; W.folk[3].occupations = {{type = 0}}
        function W.names() local o = {} for _, u in ipairs(env.HANDS.free()) do o[#o + 1] = u.name end return table.concat(o, ' ') end""", f.W)
    rest = "U2 U3 U4 U5 U6 U7 U8"
    assert f.W.names() == rest, f.W.names()
    f.W.care = None
    assert f.W.names() == rest, "unread: as if one waited"
    f.W.care = f.lua.table_from({"hands": 9, "waiting": 0})
    assert f.W.names() == "U0 U1 " + rest


def dropped(f):
    f.W.drop = True
    out = []
    for _ in range(6):
        r = f.fill(meals=0)
        out.append((r["made"], f.w.fill.drink.gave, f.W.links))
        f.W.haul(99)
        f.W.tick += DAY
    return out


@test("no link where a full pile would leave the fort short; links off once the fort has drunk its own down")
def _():
    f = TH.crew(folk=60)                                    # 250 drink, 120 stay; eight free tiles take 200
    got = dropped(f)
    assert not f.W.links and any(g[1] for g in got) and got[-1][0] > 0, got      # (0.116: ordered again after a day, not left for two weeks)
    assert f.W.A.fill and "linked" not in (f.fill(meals=0)["why"]), "said as it is"
    f = TH.crew(folk=20)
    dropped(f)
    assert f.W.links == 1
    for i in range(1, 21):
        it = f.W["items"][i]
        if it.kind == "DRINK":
            it.n = 6                                         # (60 left, 40 stay)
    f.fill(meals=0)
    assert f.W.links == 0 and f.d.storage.max_barrels == 0


@test("what is booked lies in the fort's piles still: it is not counted as spare a second time")
def _():
    f = TH.crew(folk=100)                                   # 250 drink, 200 stay: two barrels, whatever is asked again
    n = [f.fill(meals=0)["made"] for _ in range(3)]
    assert n == [2, 0, 0], n


@test("given up only when none is on its way: not in the look that has just ordered six more")
def _():
    f = TH.crew()
    f.W.drop = True
    made = 0
    for _ in range(6):
        r = f.fill(meals=0)
        made += r["made"]
        if f.w.fill.drink.gave:
            assert r["made"] == 0 and len(TH.back(f.W.jobs) or []) == 0 and made >= 12, r
            return
        f.W.haul(99)
    raise AssertionError("never given up")


@test("one who took a load off DF's own board and let it go holds no place: it is given to another; a changed hand is seen")
def _():
    h = TH.hall()
    b, _d = h.load()
    b.job.flags = h.W.M.load("return {}")()
    b.job.worker = h.W.M.load("return {name = 'Kol', id = 3}")()
    h.W.run(60)
    assert h.W.asked == 0
    b.job.worker = None
    h.W.run(110)
    assert h.W.asked == 1 and h.total()["given"] == 1, (h.W.asked, h.total())
    b.job.worker = h.W.M.load("return {name = 'Ast', id = 4}")()
    h.W.run(60)
    h.W.put(b, 9, 90)
    h.W.run(50)
    assert h.row()["last_came"]["by"] == "Ast" and h.row()["last_came"]["way"] == "taken" and h.W.tired == 70, h.row()


@test("the last place before the food is the food's, whatever went before the guards; not when nobody would have it")
def _():
    f = TD.Fort(workers=24)                                 # six for the rest
    first, g, food = f.jobs(3), f.jobs(3), f.jobs(1)
    f.ask("weapons", first)
    f.ask("food", food)
    f.ask("guard", g)
    assert (TD.on(first), TD.on(g), TD.on(food)) == (3, 2, 1), (TD.on(first), TD.on(g), TD.on(food))
    f = TD.Fort(workers=4)                                  # one place
    g, food = f.jobs(1), f.jobs(1)
    f.ask("food", food)
    f.ask("guard", g)
    assert (TD.on(g), TD.on(food)) == (0, 1)
    for _ in range(4):
        f.later(DAY)
    assert (TD.on(g), TD.on(food)) == (1, 0), "nobody took it for three days: the gate's piece goes"


@test("a held-up mechanism job takes no place of the next one's")
def _():
    lua = TP.sim()
    lua.execute("W.piece(1, 'WeaponTrap', 'mechanism'); a, b, c = W.bench('ConstructMechanisms'), W.bench('ConstructMechanisms'), W.bench('ConstructMechanisms') "
                "a.flags.suspend = true; W.pass(2)")
    g = lua.globals()
    assert (bool(g.a.flags.do_now), g.b.flags.do_now, bool(g.c.flags.do_now)) == (False, True, False)


@test("memory: the last fort whose game still runs never closes, though the other's word is a minute old")
def _():
    TR.config(TR.ON)
    pc = TR.PC(free=0.5)
    real = M.books

    def dead():                                              # (F, the least important, is asked; A's game died a moment ago)
        return [{**b, "pid": 2 ** 22 + 5} if b["folder"].endswith("DF-AI") else b for b in real()]
    M.books = dead
    try:
        assert pc.run(20) == {}, pc.said
    finally:
        M.books = real
    assert any("Only this one runs" in x for x in pc.said), pc.said
    assert list(pc.run(5)) == ["DF-AI-F"]


@test("memory: two keepers over one old claim: one gets it; a failed close leaves another's claim alone")
def _():
    M.books_dir().mkdir(parents=True, exist_ok=True)
    f, now, real, got = M.books_dir() / "closing.json", TR.T0, M.closing, []
    f.write_text(json.dumps({"folder": "old", "at": now - 9999}))

    def closing(t):                                          # (the second asks between the first one's look and its writing)
        v = real(t)
        if not got:
            got.append(None)
            got[0] = M.claim("B", t)
        return v
    M.closing = closing
    try:
        mine = M.claim("A", now)
    finally:
        M.closing = real
    assert [mine, got[0]].count(True) == 1, (mine, got)
    owner = json.loads(f.read_text())["folder"]
    assert owner == ("A" if mine else "B") and not M.claim("C", now)
    pc = TR.PC()
    pc.g["DF-AI"].done(False)
    assert f.exists() and os.path.getsize(f)


if __name__ == "__main__":
    finish()
