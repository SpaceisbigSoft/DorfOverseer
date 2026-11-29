"""(0.105.138, G4) The odds against a great beast inside the fort.

The player (28-29 Nov): a great beast INSIDE the fort, among the dwarves, is
fought at about even odds (1.0). planner_matchup.fight_or_hide(..., inside=True)
(planner_military's fight_or_hide unchanged with inside=False): the bar about
even, never below ~0.8 (a fight going on, a wounded beast); the breath counted
once (in the beast's strength, not again as a cut of the melee share).

The live cases (the squads against the beast as the journals stated, the
beasts rebuilt as dust breathers that feel no pain, never tire, can't be
stunned: E's Fishveiled's recall said "it breathes dust (a syndrome)"):
A Paddlecrevice 59 against 70, C Beastcut 208 against 191 (crossbows 38),
E Fishveiled 161 against 129, F Deathlobster 100 against 198.

    python tests/test_r138_g4.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

from planner import Memory, PLANNER_CONFIG  # noqa: E402
import planner_matchup as PM  # noqa: E402
import planner_military as PMil  # noqa: E402
from planner_military_threats import threat_power, GREAT_BASE, GREAT_KIND  # noqa: E402

CFG = dict(PLANNER_CONFIG)
TOUGH = {"no_pain": True, "no_exert": True, "no_stun": True}


def state(threats, squads, soldiers=40):
    from test_k48_squad_orders import fort as kfort
    s = kfort()
    s["others_on_map"]["threats"] = threats
    s["others_on_map"]["threats_that_can_reach_dwarves"] = len(threats)
    s["military"]["squads"] = squads
    s["military"]["soldiers"] = soldiers
    return s


def sq(i, melee, ranged=0.0):
    return {"id": i, "name": f"Squad {i}", "members": 10, "size": 10, "orders": 0, "ai_orders": 0,
            "power": {"power": melee + ranged, "melee_power": melee, "ranged_power": ranged, "armed": 10,
                      "ranged": 10 if ranged else 0}}


def beast(need=None, breath=("dust",), size=None, **kw):
    """A forgotten beast with facts; `need`: its threat_power (the size worked back)."""
    t = dict({"id": 7001, "name": "beast", "great_danger": True, "kinds": ["ForgottenBeast"], "facts": 1,
              "breath": list(breath), "can_reach_dwarves": True, "layer": "upper_levels",
              "pos": {"x": 10, "y": 10, "z": 170}}, **TOUGH)
    t.update(kw)
    t["size"] = size or 1_000_000
    if need is not None:
        mult = threat_power(t) / (GREAT_BASE + 2 * math.sqrt(t["size"] / 60000))
        base = need / mult
        t["size"] = 60000 * ((base - GREAT_BASE) / 2) ** 2
    return t


def squads_for(army_out, t, ranged=0.0, n=3):
    """Melee squads (and `ranged` power of crossbows) whose outside army is `army_out`."""
    wm, wr, _ = PM.squad_weights(t)
    melee = (army_out - wr * ranged) / wm
    out = [sq(10 + k, melee / n) for k in range(n)]
    if ranged:
        out.append(sq(20, 0.0, ranged))
    return out


def ratio_of(squads, t, inside):
    return PM.judge([t], squads, inside=inside)["ratio"]


# --- the inside bar -------------------------------------------------------------------------

def even_case(ratio, breath=(), **kw):
    t = beast(breath=breath, **kw)
    need = PM.judge([t], [sq(1, 1.0)], inside=True)["need"]
    return t, [sq(10, need * ratio)]


@test("inside=True: squads about even (1.0x) with a great beast inside are sent")
def _():
    t, q = even_case(1.0)
    ok, why = PM.fight_or_hide(state([t], q), Memory(), CFG, [t], q, inside=True)
    assert ok, why
    assert "inside the fort" in why


@test("inside=True: below the bar (0.9x, 0.79x) no fight; the bar never under ~0.8 even with a fight on")
def _():
    for r in (0.9, 0.79):
        t, q = even_case(r)
        ok, why = PM.fight_or_hide(state([t], q), Memory(), CFG, [t], q, inside=True)
        assert not ok, (r, why)
    t, q = even_case(0.79)
    s = state([t], q)
    m = Memory()
    from planner_core import abs_tick
    m.fight = {"tick": abs_tick(s), "keys": ["ForgottenBeast"], "soldiers": 40}
    info = {}
    ok, why = PM.fight_or_hide(s, m, CFG, [t], q, info=info, inside=True)
    assert not ok and abs(info["bar"] - 0.8) < 1e-9, (why, info)          # 0.75 x 1.0 floored at 0.8
    t, q = even_case(0.85)
    ok, _w = PM.fight_or_hide(state([t], q), m, CFG, [t], q, inside=True)
    assert ok, _w


@test("inside=True: a wounded beast lowers the bar to 0.8, no further")
def _():
    t, q = even_case(0.82, blood_lost=0.3)
    info = {}
    ok, why = PM.fight_or_hide(state([t], q), Memory(), CFG, [t], q, info=info, inside=True)
    assert ok and abs(info["bar"] - 0.8) < 1e-9, (why, info)
    t, q = even_case(0.78, blood_lost=0.3)
    assert not PM.fight_or_hide(state([t], q), Memory(), CFG, [t], q, inside=True)[0]


@test("inside=True: no clear-win bar for a fire breather or abilities the AI can't read; held state ignored")
def _():
    cfg = dict(CFG, fight_ratio=2.0)
    for kw in ({"breath": ["fire"], "fire_breather": True}, {"breath": ["other"], "abilities": 1}):
        rows = [beast(**kw)]
        assert PM.fight_bar(rows, cfg)["bar"] == 2.0
        assert PM.fight_bar(rows, cfg, inside=True)["bar"] == 1.0
        assert PM.strike_bar(rows, cfg, inside=True)[0] == 1.0


@test("inside=True writes nothing to memory (no hold, no lesson, no fight booked)")
def _():
    t, q = even_case(1.5)
    m = Memory()
    before = (dict(m.fight or {}), dict(m.fight_factor or {}), dict(m.called_off or {}))
    PM.fight_or_hide(state([t], q), m, CFG, [t], q, inside=True)
    PM.fight_judged(state([t], q), m, CFG, [t], q, inside=True)
    assert (dict(m.fight or {}), dict(m.fight_factor or {}), dict(m.called_off or {})) == before


@test("inside=False: planner_matchup.fight_or_hide is planner_military's, unchanged; judge/bars unchanged by default")
def _():
    for r, br in ((0.9, ("dust",)), (1.3, ("dust",)), (2.5, ("poison_gas", "deadly")), (1.1, ())):
        t = beast(need=120, breath=br)
        q = squads_for(120 * r, t)
        a = PM.fight_or_hide(state([t], q), Memory(), CFG, [t], q)
        b = PMil.fight_or_hide(state([t], q), Memory(), CFG, [t], q)
        assert a == b, (a, b)
        assert PM.judge([t], q) == PM.judge([t], q, inside=False)
        assert PM.fight_bar([t], CFG) == PM.fight_bar([t], CFG, inside=False)
        assert PM.strike_bar([t], CFG) == PM.strike_bar([t], CFG, (), False)
        assert PM.squad_weights(t) == PM.squad_weights(t, False)


@test("inside: the breath counts once (no melee cut for dust, a cloud, webs, fire); flier and venom cuts stay")
def _():
    for br in (("dust",), ("poison_gas", "deadly"), ("web",), ("fire",)):
        t = beast(breath=br)
        wm, wr, why = PM.squad_weights(t, inside=True)
        assert (wm, wr) == (1.0, 1.0), (br, wm, wr)
        assert PM.squad_weights(t)[0] < 1.0
    t = beast(breath=("dust",), flier=True)
    assert PM.squad_weights(t, inside=True)[0] == PM.WEIGHT_FLIER[0]
    # the beast's strength is the same either way: only the melee share changes
    t = beast(need=150)
    q = squads_for(100, t)
    assert PM.judge([t], q)["need"] == PM.judge([t], q, inside=True)["need"]


# --- the live cases -------------------------------------------------------------------------
# (fort, beast, the stated army, need, crossbows' power, what happened)
CASES = [("A", "Paddlecrevice", 59, 70, 0.0, "killed by one Axedwarf in a brawl"),
         ("C", "Beastcut", 208, 191, 38.0, "killed by one Axe Lord"),
         ("E", "Fishveiled", 161, 129, 0.0, "killed by the queen consort"),
         ("F", "Deathlobster", 100, 198, 0.0, "killed by the militia captain alone")]


def case(army, need, ranged):
    t = beast(need=need)
    return t, squads_for(army, t, ranged)


@test("live cases: the rebuilt rows give the journals' numbers outside (old ratio as stated)")
def _():
    for f, name, army, need, rng, _ in CASES:
        t, q = case(army, need, rng)
        j = PM.judge([t], q)
        assert abs(j["army"] - army) < 0.5 and abs(j["need"] - need) < 0.5, (f, j)


@test("live cases: A, C, E now fought inside (>= 1.0); F at >= 0.8, fought once wounded or a fight is on")
def _():
    rows = []
    for f, name, army, need, rng, _ in CASES:
        t, q = case(army, need, rng)
        old, new = ratio_of(q, t, False), ratio_of(q, t, True)
        rows.append((f, name, round(old, 2), round(new, 2)))
        ok, why = PM.fight_or_hide(state([t], q), Memory(), CFG, [t], q, inside=True)
        if f == "F":
            assert 0.8 <= new < 1.0 and not ok, (f, new, why)
            tw = dict(t, blood_lost=0.3)
            assert PM.fight_or_hide(state([tw], q), Memory(), CFG, [tw], q, inside=True)[0]
        else:
            assert new >= 1.0 and ok, (f, new, why)
    print("   ", rows)


@test("live cases: outside (inside=False) they are held as before (the 2x near-gates bar, the even bar)")
def _():
    for f, name, army, need, rng, _ in CASES:
        t, q = case(army, need, rng)
        assert ratio_of(q, t, False) < 2.0, f


@test("Baitinsects (F 28 Nov, 29 soldiers dead): a beast far above the squads is held outside AND inside")
def _():
    # 0.105.137 sent all five squads at it without the odds (attack everything); its numbers were
    # never logged. A beast the squads are well short of (0.6x inside) stays held both ways.
    t = beast(need=300, breath=())
    q = squads_for(180, t)
    assert not PM.fight_or_hide(state([t], q), Memory(), CFG, [t], q)[0]
    assert not PM.fight_or_hide(state([t], q), Memory(), CFG, [t], q, inside=True)[0]


if __name__ == "__main__":
    finish()
