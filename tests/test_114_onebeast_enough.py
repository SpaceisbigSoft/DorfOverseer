"""(0.114 onebeast) One enemy: enough squads, not the army. The recorded fights of forts A, B, C, F and of 25 Dec 2026 replayed.

    python3 tests/test_114_onebeast_enough.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_111_muster_fight as F  # noqa: E402  (puts brain/ on the path)

import planner_enough as EN  # noqa: E402
import planner_fight_record as FR  # noqa: E402
from features import f_muster  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_military_threats import threat_power  # noqa: E402

T, CFG = F.T, dict(PLANNER_CONFIG)
OFF = dict(CFG, muster_enough_on=False)
# the squads of fort B on 4 Limestone 257 (ev/game4rest, states/257-autumn), four days of play before the Minotaurs
B257 = ((192, 3, 10.2), (200, 10, 48.7), (203, 10, 133.4), (206, 10, 125.1), (214, 8, 88.3), (215, 7, 84.8))
# what the logs say of one big beast: who, judged so many times as strong, the squads' armed men, soldiers lost
FIGHTS = (("C 253 Giantess", 3.8, (10, 10, 10, 10, 10, 9, 5), 1), ("F 254 Cyclops", 5.0, (10, 7, 10, 10, 10, 10), 0),
          ("A 5 Dec Cyclops", 5.7, (9, 9, 9, 9, 8, 8), 0), ("C 255 Ettin", 10.5, (10, 10, 10, 10, 10, 10, 6), 0),
          ("game 4 Cyclops", 13.1, (3, 10, 10, 10, 8), 0), ("C 256 Ettin", 15.5, (10, 8, 10, 10, 10, 10, 9), 0),
          ("game 4 Minotaur", 19.4, None, 0), ("game 4 Minotaur 3", 18.4, None, 0))


def qs(rows=B257, **kw):
    return [F.squad(i, n, p, 20.0, None, **kw) for i, n, p in rows]


def beast(need=25.0, i=19725, name="Minotaur", **kw):
    """One of the Minotaur's kind, as strong as `need`."""
    size = max(1, 60000 * ((need - 8) / 2) ** 2)
    t = dict({"id": i, "name": name, "kinds": ["SemiMegabeast"], "size": size, "great_danger": False, "invader": True, "hostile": True,
              "can_reach_dwarves": True, "distance_to_nearest_dwarf": 25, "layer": "upper_levels", "pos": {"x": 112, "y": 90, "z": 165}}, **kw)
    return t


def go(squads, foes, m=None, cfg=CFG, ids=None):
    s = F.scene(foes, squads=squads)
    s["muster"]["march"], s["muster"]["where"] = {"given": 0}, {}
    m = m or Memory()
    F.MU._book(m).update(last=s["wall_time"] - 8.0, last_t=T.abs_tick(s) - 700)
    F.MU.note_cycle(s, m, cfg)
    kill = [t["id"] for t in foes]
    p = T.attack([q for q in squads if not set(q.get("kill_ids") or []) & set(kill) and (ids is None or q["id"] in ids)], kill)
    notes = []
    f_muster._filter(s, type("C", (), {"memory": m, "cfg": cfg}), p, notes)
    return p, m, notes


def sent(p):
    """The squads sent, or gathered to be sent."""
    return sorted(x.action["squad_id"] for x in p if x.rule == "squad_attack")


@test("the switches are the feature's own, so the planner knows them")
def _():
    assert CFG["muster_enough_on"] is True and set(EN.CONFIG) <= set(CFG)


@test("the four Minotaurs of game 4: two squads of six, 10x; before, all six")
def _():
    assert abs(threat_power(beast()) - 25) < 0.1
    p, m, n = go(qs(), [beast()], cfg=OFF)
    assert sent(p) == [192, 200, 203, 206, 214, 215]
    p, m, n = go(qs(), [beast()])
    assert sent(p) == [203, 206], sent(p)
    assert any("4 squad(s) stay ready at home" in x for x in n), n


@test("the recorded fights: at 5x and more never under 5x nor under two squads; what was not safe or is not known gets everyone")
def _():
    for who, ratio, men, lost in FIGHTS:
        rows = B257 if men is None else tuple((i + 1, n, 10.0 * n) for i, n in enumerate(men))
        need = sum(r[2] for r in rows) / ratio
        p, _m, _n = go(qs(rows), [beast(need)])
        got = sent(p)
        x = sum(r[2] for r in rows if r[0] in got) / need
        if ratio <= 5.0:
            assert len(got) == len(rows), (who, got)
        else:
            assert len(got) >= 2 and x >= 5.0 and lost == 0 and (ratio < 7 or len(got) < len(rows)), (who, got, x)


@test("the squads out are enough: nobody follows them one by one")
def _():
    out = [dict(q, ai_orders=1, orders=1, kill_ids=[19725]) if q["id"] in (203, 206) else q for q in qs()]
    p, _m, n = go(out, [beast()])
    assert sent(p) == [] and any("are enough" in x for x in n), (sent(p), n)
    assert sent(go(out, [beast()], cfg=OFF)[0]) == [192, 200, 214, 215]


@test("those out weakened, or two dead: a second wave that is strong enough by itself")
def _():
    weak = [dict(F.squad(i, 3, 35.0, 20.0, None), ai_orders=1, orders=1, kill_ids=[19725]) if i in (203, 206) else F.squad(i, n, p, 20.0, None)
            for i, n, p in B257]
    p, _m, _n = go(weak, [beast()])
    assert sent(p) == [214, 215] and "the second wave" in p[0].reason, (sent(p), p[0].reason)
    m = Memory()
    dead = [dict(q, ai_orders=1, orders=1, kill_ids=[19725], members=9) if q["id"] in (203, 206) else q for q in qs()]
    m.holdfast = {"kill": {k: {"ids": [19725], "since": 0, "members": 10} for k in ("203", "206")}}
    p, _m, _n = go(dead, [beast()], m)
    assert sent(p) == [214, 215] and "2 dead" in p[0].reason, sent(p)
    # nobody at home is strong enough alone: all of them, together
    p, _m, _n = go([q for q in weak if q["id"] != 215], [beast(need=30.0)])
    assert sent(p) == [192, 200, 214], sent(p)


@test("one squad alone out at a big beast is never enough")
def _():
    out = [dict(q, ai_orders=1, orders=1, kill_ids=[19725]) if q["id"] == 203 else q for q in qs()]
    p, _m, _n = go(out, [beast()])
    assert len(sent(p)) >= 2, sent(p)


@test("the same squads from the gathering to the fight, though another grew stronger meanwhile")
def _():
    m = Memory()
    assert sent(go(qs(), [beast()], m)[0]) == [203, 206]
    assert sent(go(qs(((214, 8, 160.0),) + tuple(r for r in B257 if r[0] != 214)), [beast()], m)[0]) == [203, 206]
    assert sent(go(qs(tuple(r for r in B257 if r[0] != 206)), [beast()], m)[0]) == [203, 214]
    assert m.ext["muster"]["enough"]["party"] == [203, 214]


@test("no soldier counts who holds no weapon, no squad that must drink first")
def _():
    rows = qs()
    rows[2]["power"].update(weapons={"iron": 2}, in_hand=2)
    rows[3]["parched"] = 3
    p, _m, _n = go(rows, [beast()])
    assert sent(p) == [214, 215], sent(p)


@test("the last goblin: one squad; a titan, a flier, a web, one inside: every squad as before")
def _():
    assert sent(go(qs(), [beast(kinds=[], size=6000, name="Goblin")])[0]) == [203]
    for kw in ({"great_danger": True, "kinds": ["Titan"]}, {"flier": True}, {"facts": 1, "webs": True}, {"inside": True}):
        s = F.scene([beast(**kw)], squads=qs())
        p = T.attack(s["military"]["squads"], [19725])
        EN.trim(s, Memory(), CFG, p, [])
        assert len(p) == 6, kw
    three = [beast(10.0, i, "Goblin", kinds=[]) for i in (1, 2, 3)]
    s = F.scene(three, squads=qs())
    p = T.attack(s["military"]["squads"], [1, 2, 3])
    EN.trim(s, Memory(), CFG, p, [])
    assert len(p) == 6, "three and more: the matchup's own party"


@test("those at home keep the gates against a big beast, nobody weaker than it; not for a goblin")
def _():
    p, _m, _n = go(qs(), [beast()])
    at = {x.action.get("squad_id") for x in p if x.rule == "muster" and x.action["type"] == "squad_station"}
    assert at and at <= {200, 214, 215}, [x.action for x in p]
    p, _m, _n = go(qs(), [beast(kinds=[], size=6000, name="Goblin")])
    assert not [x for x in p if x.rule == "muster" and x.action["type"] == "squad_station"]


@test("the fight's record says how many of those sent were wounded by it")
def _():
    m, rows = Memory(), qs()
    rows[2]["power"]["wounded"] = 1                       # an old wound
    s = F.scene([beast()], squads=rows)
    FR.note_cycle(s, m, CFG)
    for i in (203, 206):
        FR.note_order({"type": "squad_orders", "squad_id": i, "kill": [19725]}, {"ok": True}, m, T.abs_tick(s))
    rows[2]["power"]["wounded"], rows[3]["power"]["wounded"] = 3, 1
    FR.note_deaths(m, [{"kind": "death", "unit_id": 19725, "killer_kind": "citizen"}])
    line = FR.closed(s, m)[0]
    assert line["hurt"] == 3 and line["lost"] == 0 and line["est"]["soldiers"] == 20, line


if __name__ == "__main__":
    finish()
