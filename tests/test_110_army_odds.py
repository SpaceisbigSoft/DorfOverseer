"""(0.110 5.7) The fights teach the odds (brain/planner_fight_record.py): forty enemies judged 1.01x and
beaten 40 to 0 are judged better the next time; a fight lost teaches the other way, and twice as much.

    python tests/test_110_army_odds.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_fight_record as FR  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_beast_factor import learned_factor  # noqa: E402
from planner_holdfast import _ratio  # noqa: E402
import test_1093_fight_record as T  # noqa: E402

DAY = T.DAY
OFF = dict(PLANNER_CONFIG, fightrec_learn_on=False)
SQUADS = (203, 206, 214, 215)


def fort(tick, n, power, out=(), dead=(), race="GOBLIN"):
    s = T.fort(tick, n, out=out, dead=dead, power=power)
    for t in s["others_on_map"]["threats"]:
        t["race"] = race
    return s


def fight(m, power, n=40, lost=0, dead=None, cfg=PLANNER_CONFIG, race="GOBLIN", at=1000):
    """One fight, `dead` enemies (all) and `lost` dwarves; (its line, the odds it was judged)."""
    ids = list(range(1, n + 1))
    dead = ids if dead is None else ids[:dead]
    s = fort(at, n, power, race=race)
    odds = _ratio(s["others_on_map"]["threats"], s["military"]["squads"], m)
    T.cycle(m, s, [(q, ids) for q in SQUADS], cfg=cfg)
    ev = [T.death(i) for i in dead] + [T.death(900 + i, killer=n, hostile=False, killer_kind=None) for i in range(lost)]
    e = T.cycle(m, fort(at + 300, n, power, out=SQUADS, dead=dead, race=race), events=ev, cfg=cfg)
    e += T.cycle(m, fort(at + 400 + DAY, n, power, dead=dead, race=race), cfg=cfg)
    return e[0], odds


def even():
    """Four squads at 1.01x against forty goblins."""
    s = fort(0, 40, T.POWER)
    r = _ratio(s["others_on_map"]["threats"], s["military"]["squads"], None)
    return {k: v * 1.01 / r for k, v in T.POWER.items()}


@test("40 judged 1.01x, beaten 40 to 0: 1.6x the next time, about 2x after two more; never past the bound")
def _():
    m, p = Memory(), even()
    e, odds = fight(m, p)
    assert round(odds, 2) == 1.01 and e["killed"] == 40 and "goblin 1 to 0.6" in e["learned"], (odds, e)
    seen = []
    for i in range(6):
        seen.append(fight(m, p, at=5000 * (i + 1))[1])
    assert 1.5 < seen[0] < 1.7 and seen[2] > 1.8 and seen[-1] <= 2.03, seen
    assert e["judged"] == {"1x to 2x": [1, 1]}, e


@test("lost: a third of the soldiers dead and the enemy still there: stronger, by more than one win takes off")
def _():
    m, p = Memory(), even()
    e, _odds = fight(m, p, lost=12, dead=5)
    f = m.fight_factor["race:GOBLIN"]
    assert f > 1.3 and e["learned"], e
    fight(m, p, at=9000)
    assert m.fight_factor["race:GOBLIN"] > 1.0, m.fight_factor


@test("no lesson: a crushing win, two stragglers, called back in time, a fight the traps won")
def _():
    m, p = Memory(), even()
    fight(m, {k: v * 5 for k, v in p.items()}, at=1000)
    fight(m, p, n=2, at=5000)
    fight(m, p, dead=4, at=9000)
    assert not m.fight_factor, m.fight_factor
    line = {"n": 40, "left": 0, "by_fort": 5, "lost": 0, "est_most": {"raw": 100, "army": 100, "soldiers": 36}}
    assert FR.lesson(line, 1.0) is None


@test("goblins only: not elves, not an animal, not a beast; switched off: nothing learned, nothing read")
def _():
    m, p = Memory(), even()
    fight(m, p)
    gob = {"race": "GOBLIN", "invader": True}
    assert learned_factor(m, gob) < 0.7
    for t in ({"race": "ELF", "invader": True}, {"race": "GOBLIN"}, dict(gob, great_danger=True), dict(gob, animal=True),
              {"invader": True}):
        assert learned_factor(m, t) == 1.0, t
    T.cycle(m, fort(90000, 0, p), cfg=OFF)
    assert not m.fight_factor and learned_factor(m, gob) == 1.0
    m2 = Memory()
    e, _odds = fight(m2, p, cfg=OFF)
    assert "learned" not in e and not m2.fight_factor and copy.deepcopy(e)["killed"] == 40


@test("review: more squads later: the enemies at their most against the army at its most")
def _():
    m, p = Memory(), even()
    ids = list(range(1, 41))
    T.cycle(m, fort(1000, 40, p), [(203, ids)])
    T.cycle(m, fort(1100, 40, p, out=(203,), dead=(1,)), [(q, ids[1:]) for q in SQUADS[1:]], events=[T.death(1)])
    f = m.ext["fightrec"]["open"][0]
    assert f["est_most"]["n"] == 40 and f["est_most"]["squads"] == 4, f["est_most"]
    assert f["est_most"]["army"] > 2 * f["est"]["army"] and abs(f["est_most"]["ratio"] - 1.01) < 0.02, f


@test("review: three goblins among seventeen others teach nothing; half of them, half as much")
def _():
    line = {"n": 20, "left": 0, "by_fort": 20, "lost": 0, "est_most": {"raw": 100, "army": 100, "soldiers": 36}}
    m = Memory()
    assert FR.learn(m, line, {"GOBLIN": 3}) == "" and not m.fight_factor
    FR.learn(m, line, {"GOBLIN": 10})
    half = m.fight_factor["race:GOBLIN"]
    m = Memory()
    FR.learn(m, line, {"GOBLIN": 20})
    assert m.fight_factor["race:GOBLIN"] < half < 1.0


@test("review: a target the bridge left off its list isn't in the fight; fightrec_on off: what was learned is forgotten")
def _():
    import features
    from types import SimpleNamespace
    m, s = Memory(), fort(1000, 5, even())
    T.cycle(m, s)
    now = 257 * 403200 + 1000
    features.record({"type": "squad_orders", "squad_id": 203, "kill": [1, 2, 3, 4, 5]},
                    {"ok": True, "targets": 3, "skipped": [2, 5]}, m, now, PLANNER_CONFIG)
    assert m.ext["fightrec"]["open"][0]["ids"] == [1, 3, 4] and m.ext["fightrec"]["open"][0]["races"] == {"GOBLIN": 3}
    m.fight_factor = {"race:GOBLIN": 0.6, "race:GOBLIN#n": 2, "ForgottenBeast": 1.5}
    features.run("safety", s, SimpleNamespace(cfg=dict(PLANNER_CONFIG, fightrec_on=False), memory=m, traits={}, now=now), [], [],
                 lambda fn, *a, **k: fn(*a, **k))
    assert m.fight_factor == {"ForgottenBeast": 1.5}, m.fight_factor


@test("review: lua: a race's name alone is no fact: the row stays unread, the race is there")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua/ai-threat-facts.lua").read_text(encoding="utf-8")
    body = src[src.index("function add_facts"):src.index("-- (r34b) A were by its curse")]
    f = LuaRuntime(unpack_returned_tuples=True).execute("""local body = ...
      return function(more)
        local env = setmetatable({raw_facts = function() return {race = 'GOBLIN', size = more} end,
                                  body_facts = function() return {} end}, {__index = _G})
        assert(load(body, 'f', 't', env))()
        local t = env.add_facts({}, {})
        return t.race, t.facts, t.facts_unread end""", body)
    assert f(None) == ("GOBLIN", None, True) and f(5) == ("GOBLIN", 1, None), (f(None), f(5))


if __name__ == "__main__":
    raise SystemExit(finish())
