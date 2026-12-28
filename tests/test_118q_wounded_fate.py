"""(0.118q, 2.9) How the lost wounded ended, whom an order was for, and one who fell in the strip the shelter leaves out.

    python tests/test_118q_wounded_fate.py

Fort B with armies, 27 Dec, 134249: eleven of the wounded died. Eight were killed in the fight itself, two choked outside minutes
to hours after it, one bled 19 hours by the open way in with nothing asked for him; none for want of a bed. The rows of
`wounded.lost` said none of that. Another waited 215 hours: 904 tiles round two open ways in were out of the shelter.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import effect_ledger as EL  # noqa: E402
from effects import health_wounded as EW, ledger_118 as L8  # noqa: E402
from features import f_health as FH  # noqa: E402
from test_1091_gearout import stage  # noqa: E402
from test_110_health_people import ask, real, world  # noqa: E402

NOW = 104_334_000
# as the rows would have read (states/259-spring.json with the deaths of the journal)
SHOT = {"id": 20483, "name": "Asën", "at": NOW, "hours": 0, "lived": 1, "blood": 100, "cause": "SHOT", "foe": True, "job": "RecoverWounded", "need": "diagnosis"}
CHOKED = {"id": 18314, "name": "Dastot", "at": NOW, "hours": 6, "lived": 11, "blood": 99, "cause": "SUFFOCATE", "job": "RecoverWounded", "need": "diagnosis"}
BLED = {"id": 19859, "name": "Asmel", "at": NOW, "hours": 19, "lived": 19, "blood": 12, "bled": True, "cause": "BLEED", "out": True, "need": "diagnosis"}


@test("lua: the lost row says DF's cause, the hours he lived, whether his slayer still stood, where he lay; no incident: as before")
def _():
    env, w, t = world("ai-wounded")
    env.df.death_type = t({1: "SHOT", 2: "BLEED"})
    a, b, c = (w.unit(i, 5, t({"care": True})) for i in (1, 2, 3))
    foe, gone = w.unit(8, 5, t({})), w.unit(9, 5, t({}))
    env.report()
    y, tick = 0, w.now
    rows = {71: {"death_cause": 1, "event_year": y, "event_time": tick + 100, "criminal": 8},
            72: {"death_cause": 2, "event_year": y, "event_time": tick + 950, "criminal": 9}}
    env.df.incident = t({"find": lambda i: t(rows[i]) if i in rows else None})
    a.counters, b.counters = t({"death_id": 71}), t({"death_id": 72})
    a.dead = b.dead = c.dead = gone.dead = True
    w.now += 1000
    lost = {x.id: x for x in env.report().lost.values()}
    assert (lost[1].cause, lost[1].lived, lost[1].foe, lost[1].x) == ("SHOT", 2, True, 5), dict(lost[1])
    assert (lost[2].cause, lost[2].lived, lost[2].foe) == ("BLEED", 19, None), dict(lost[2])
    assert lost[3].cause is None and lost[3].hours == 0 and foe.id == 8


@test("lua: one who waits to be carried says who could reach him and that he lies out of the shelter; the answer names its patients in its key")
def _():
    env, w, t = world("ai-wounded")
    old = env.reqscript
    env.reqscript = lambda n: t({"left_out": lambda x, y, z: True}) if n == "ai-rescue-out" else old(n)
    env.dfhack.units.isAdult = lambda u: True
    env.df.unit_labor = t({"RECOVER_WOUNDED": 4})
    a = w.unit(1, 5, t({"care": True}))
    for i, x, lab, sq in ((1, 5, False, -1), (2, 6, True, -1), (3, 250, True, -1), (4, 6, True, 7), (5, 6, False, -1)):
        u = a if i == 1 else w.unit(i, x, t({}))
        u.status, u.military = t({"labors": t({4: lab})}), t({"squad_id": sq})
    w.job(10, 1, a)
    r = env.report().list[1]
    assert (r.reach, r.out, r.job) == (1, True, "RecoverWounded"), dict(r)
    assert env.first(t({})).key == "1 carry"


@test("the eleven told apart: killed in the fight, dead of the wound within a day, want of care")
def _():
    assert [FH.fate(r) for r in (SHOT, CHOKED, BLED)] == ["fight", "wound", "wound"]
    assert FH.fate({"hours": 0}) is None, "a row of an older bridge says nothing"
    assert FH.fate(dict(BLED, hours=30, lived=31)) == "care" and FH.fate({"hours": 90, "thirst": 60000}) == "care"
    assert "shot by an enemy" in FH.fate_words(SHOT) and "1 hour" in FH.fate_words(SHOT)
    assert "bled to death" in FH.fate_words(BLED) and "out of the shelter" in FH.fate_words(BLED) and "19 hours" in FH.fate_words(BLED)
    s = real(wounded={"waiting": 0, "lost": [SHOT, CHOKED, BLED]})
    said = [n for n in ask(FH.wounded_rule, s, now=NOW + 1200)[1] if "wounded lost" in n]
    assert len(said) == 1 and "1 killed in the fight" in said[0] and "2 died of the wound" in said[0], said
    m = {q["name"]: q["read"] for q in EW.MEASURES}
    assert m["killed in the fight itself (the last 30 lost)"](s) == 1 and m["killed in the fight itself (the last 30 lost)"]({}) is None


@test("the note says why nobody carries him: nobody can walk to him, or he lies out of the shelter")
def _():
    row = {"name": "Dodók", "hours": 195, "job": "RecoverWounded", "out": True, "reach": 25}
    note = ask(FH.wounded_rule, real(wounded={"waiting": 1, "list": [row]}))[1][0]
    assert "out of the shelter" in note and "25 can walk to him" in note, note
    assert "nobody who carries can walk to him" in FH.carry_words(dict(row, out=None, reach=0))


def _rep(lost=(), beds=(), ids=(), died=0):
    return {"wounded": {"waiting": len(ids), "died": died, "lost": list(lost), "list": [{"id": i} for i in ids],
                        "waits": [{"id": i, "at": 9} for i in beds]}}


@test("judged by the one the order was for: another's death is not his, his own is never, and both say why")
def _():
    for f in (EW._fetched, lambda b, n, a, r: L8._tended(b, n, a, r)):
        carry = {"units": [{"id": 1, "what": "carry"}], "first": 1}
        assert f(_rep(ids=[1]), _rep([dict(SHOT)], beds=[1], died=1), {}, carry) is True, "carried in, and another was shot meanwhile"
        assert f(_rep(ids=[1]), _rep([dict(SHOT, id=1)], died=1), {}, carry) is False
    carry = {"units": [{"id": 1, "what": "carry"}]}
    assert "shot by an enemy" in EW._why(_rep(ids=[1]), _rep([dict(SHOT, id=1)], died=1), {}, carry)
    now = _rep(ids=[1])
    now["wounded"]["list"][0].update(name="Dodók", hours=195, job="RecoverWounded", out=True, reach=25)
    assert "out of the shelter" in EW._why(_rep(ids=[1]), now, {}, carry)


@test("the ledger's line carries the words")
def _():
    e = {"within_days": 1, "hold_days": 3, "check": EW._fetched, "say": EW._why}
    x = {"e": e, "a": {}, "r": {"units": [{"id": 1, "what": "carry"}]}, "at": 5, "took": None, "told": False, "no": None, "back": 0}
    after = _rep([dict(SHOT, id=1)], died=1)
    assert EL._look(x, _rep(ids=[1]), after, 6) is None and EL._look(x, _rep(ids=[1]), after, 7) == "never"
    assert "shot by an enemy" in x["why"] and json.dumps(x["why"])
    x["e"] = dict(e, say=lambda *q: 1 / 0)
    EL._look(x, _rep(ids=[1]), after, 8)


def _inside(L, more=""):
    L.execute("""WOUNDED.x = 95                                -- five tiles within the gate at x100
        for x = 60, 87 do for y = -20, 20 do SHELTER.tiles[x .. ',' .. y] = true end end""" + more)


@test("one who fell inside, in the strip the shelter leaves out by an open way in, may be fetched while no enemy is near")
def _():
    L, g = stage()
    g.ALERT = 1
    _inside(L)
    n = g.tiles()
    g.RES.look()
    assert g.tiles() == n + 9 and "by an open way in" in g.NOTES[1], g.tiles() - n
    L.execute("DANGERS = {{id = 65, pos = {x = 110, y = 1, z = 5}}}")
    g.RES.look()
    assert g.tiles() == n, "an enemy near: the strip is out again"


@test("never with an enemy near, with the shelter on far levels, or deep inside away from any way in")
def _():
    for how in (" DANGERS = {{id = 65, pos = {x = 120, y = 1, z = 5}}}", " SHELTER.tiles = {}", " WOUNDED.x = 80 SHELTER.tiles['80,1'] = nil"):
        L, g = stage()
        g.ALERT = 1
        _inside(L, how)
        n = g.tiles()
        g.RES.look()
        assert g.tiles() == n, how


if __name__ == "__main__":
    finish()
