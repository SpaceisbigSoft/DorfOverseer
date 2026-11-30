"""(FB fix, the 0.105.141 verifier's 3 and 6, and the melee minors)

3. The 2x melee bar for a forgotten beast was bypassed right after the
   crossbows engaged: their post or kill order noted a fight (_note_fight), and
   fight_on read any fight under 3 days old as "a melee fight going". Now only a
   fight the military rules marked melee, on the same beasts, with a melee squad
   still on them, keeps the hold (1.1x, the crossbows engage, next cycle: still
   no melee).
6. A forgotten beast inside with no ranged answer (no crossbow squad, too weak,
   no safe spot, never attack) was answered by nobody. Now
   (planner_beast_posture.no_answer): webs, dust, breath, fire or a body of flame
   -> no melee ever, "no answer: waiting for crossbows", the crossbows wanted;
   else the melee squads hold the choke between it and the shelter, all-out after
   `beast_no_answer_days` (2) or at once when the shelter runs short. The shelter
   in a small fort: never on the beast's level.
   Minors: flame_body only for a body of one burning material (not every
   FIREIMMUNE_SUPER creature, a magma crab).

    python tests/test_fb_fixmelee.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

from planner import Memory, plan  # noqa: E402
from planner_core import TICKS_PER_DAY  # noqa: E402
import planner_beast_posture as PBP  # noqa: E402
from planner_military_threats import _note_fight  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

FB = {"id": 900, "name": "Ozothnu", "can_reach_dwarves": True, "great_danger": True, "kinds": ["ForgottenBeast"],
      "size": 1_000_000, "facts": True, "pos": {"x": 123, "y": 154, "z": 155}, "inside": True}
WEBS = dict(FB, name="Crawledace", webs=True, attacks={"latch": 1, "venom": "disable"})

CHOKE = {"x": 120, "y": 160, "z": 156, "to_shelter": 30, "width": 1, "from_src": 6}
CAND = {"z": 140, "civ_reached": 194, "d_threat": 80, "civ_p90": 10, "tiles": 900, "drink": 900, "wells": 2,
        "food": 900, "chokes": [CHOKE], "way_in": {"kind": "stair", "x": 123, "y": 154, "z": 155}}
PLAN = {"danger": True, "current": {"levels": []}, "candidates": [CAND],
        "dangers": [{"id": 900, "name": "x", "inside": True, "to_shelter": 80}]}


def fort(threat, ratio, crossbows=False, shelter=PLAN, kill=None):
    from test_fb_melee import fort as ffort
    return ffort(threat, ratio, kill=kill, crossbows=crossbows, shelter=copy.deepcopy(shelter) if shelter else None)


def later(s, days):
    s2 = copy.deepcopy(s)
    s2["date"]["tick"] = int(s2["date"]["tick"]) + int(days * TICKS_PER_DAY)
    return s2


def melee_at(props, s, i=900):
    from test_fb_melee import melee_at as m
    return m(props, s, i)


def stations(props):
    return [p for p in props if p.action.get("type") == "squad_station"]


def run(s, m):
    r = plan(s, m)
    return r[0], [n for n in (r[1] if len(r) > 1 else []) if isinstance(n, str)]


# --- 3: the bar holds after the crossbows engage -------------------------------------

@test("(proof 2) 1.1x, the crossbows engaged (a ranged fight noted): the next cycles still no melee")
def _():
    m = Memory()
    s = fort(FB, 1.1)
    _note_fight(s, m, [FB])                       # the crossbows' post or kill order (_no_melee_beasts)
    assert m.fight.get("melee") is False
    for d in (0.02, 0.5, 1.5):
        s2 = later(s, d)
        assert not PBP.fight_on(s2, m, {"fight_freeze_days": 3}, {900})
        props, notes = run(s2, m)
        assert not melee_at(props, s2), (d, [(p.rule, p.reason) for p in melee_at(props, s2)])
        assert any("clearly favourable" in n for n in notes), notes
    # before the fix: fight_on read any fight under 3 days old as a melee fight going
    assert PBP.clear_odds({"ratio": 1.1}, {}, going=PBP.fight_on(s, m, {}, {900}))[0] is False


@test("fight_on: only a melee fight on the same beasts with a melee squad still on them")
def _():
    from test_fb_melee import fort as ffort
    s = ffort(FB, 1.5, kill=[900])
    m = Memory()
    _note_fight(s, m, [FB], True)
    assert m.fight["melee"] is True and m.fight["ids"] == [900]
    assert PBP.fight_on(s, m, {"fight_freeze_days": 3}, {900})
    assert not PBP.fight_on(s, m, {"fight_freeze_days": 3}, {901})          # another beast
    s_none = ffort(FB, 1.5)                                                # no melee squad on it now
    assert not PBP.fight_on(s_none, m, {"fight_freeze_days": 3}, {900})
    assert not PBP.fight_on(later(s, 4), m, {"fight_freeze_days": 3}, {900})   # over 3 days
    m2 = Memory()
    _note_fight(s, m2, [FB])                                              # a ranged record
    assert not PBP.fight_on(s, m2, {"fight_freeze_days": 3}, {900})
    _note_fight(s, m2, [FB], True)                                        # the melee fight meets it
    assert m2.fight["melee"] is True and PBP.fight_on(s, m2, {"fight_freeze_days": 3}, {900})
    m3 = Memory()
    m3.fight = {"tick": 0, "keys": ["ForgottenBeast"], "soldiers": 20}    # an old record: no melee mark
    assert not PBP.fight_on(s, m3, {"fight_freeze_days": 3}, {900})


@test("a melee fight begun at 2.5x goes on at 1.6x (no chattering) with its squad still on the beast")
def _():
    m = Memory()
    s = fort(FB, 2.5, shelter=None)
    props, notes = run(s, m)
    assert melee_at(props, s), notes
    assert m.fight.get("melee") is True, m.fight
    s2 = later(fort(FB, 1.6, kill=[900], shelter=None), 0)
    s2["date"] = copy.deepcopy(s["date"])
    s2["date"]["tick"] += 200
    props, notes = run(s2, m)
    assert not [p for p in props if p.rule == "squad_recall" and p.action.get("squad_id") ==
                s2["military"]["squads"][0]["id"]], notes


# --- 6: never unanswered -------------------------------------------------------------

@test("a clean beast inside, no crossbows, 1.2x: melee held at the choke (no kill order), then all-out after 2 days")
def _():
    m = Memory()
    s = fort(FB, 1.2)
    props, notes = run(s, m)
    assert not melee_at(props, s), [(p.rule, p.reason) for p in melee_at(props, s)]
    st = [p for p in stations(props) if "between the beast and the shelter" in str(p.action.get("what"))]
    assert st, (notes, [(p.rule, p.action) for p in props if "squad" in p.action.get("type", "")])
    assert {st[0].action[k] for k in ("x", "y", "z")} == {120, 160, 156}
    assert m.line_beast["stage"]["900"] == "hold", m.line_beast
    s2 = later(s, 1.0)
    props, notes = run(s2, m)
    assert not melee_at(props, s2)
    s3 = later(s, 2.2)
    props, notes = run(s3, m)
    assert melee_at(props, s3), notes
    assert m.line_beast["stage"]["900"] == "all_out" and m.fight.get("melee") is True, (m.line_beast, m.fight)
    assert any("all-out" in n for n in notes), notes


@test("the all-out squads are not called back on the next cycle (no chattering)")
def _():
    m = Memory()
    s = fort(FB, 1.2)
    run(s, m)
    s3 = later(s, 2.2)
    props, notes = run(s3, m)
    sent = {p.action["squad_id"] for p in melee_at(props, s3)}
    assert sent
    s4 = later(s, 2.3)
    for q in s4["military"]["squads"]:
        if q["id"] in sent:
            q.update(ai_orders=1, orders=1, kill_ids=[900])
    props, notes = run(s4, m)
    back = [p for p in props if p.rule == "squad_recall" and (p.action.get("squad_id") in sent
                                                            or set(p.action.get("squads") or []) & sent)]
    assert not back, [(p.rule, p.action, p.reason) for p in back]


@test("all-out at once when the shelter runs short, or a citizen died of thirst behind it")
def _():
    m = Memory()
    m.shelter_supply = {"no_food": "no food on the shelter levels"}
    s = fort(FB, 1.2)
    s["civ_alert"] = True
    props, notes = run(s, m)
    assert melee_at(props, s), notes
    m = Memory()
    s = fort(FB, 1.2)
    run(s, m)
    s2 = later(s, 0.3)
    from planner_core import abs_tick
    s2["thirst"] = {"deaths": [{"tick": abs_tick(s2) - 10, "reason": "thirst"}]}
    props, notes = run(s2, m)
    assert melee_at(props, s2), notes


@test("webs (or dust, breath, fire, flame): no melee ever, even after 10 days; waiting for crossbows; crossbows wanted")
def _():
    m = Memory()
    s = fort(WEBS, 1.2)
    for d in (0, 1, 3, 10):
        s2 = later(s, d)
        props, notes = run(s2, m)
        assert not melee_at(props, s2), (d, [(p.rule, p.reason) for p in melee_at(props, s2)])
    assert any("waiting for crossbows" in n for n in notes), notes
    assert "forgotten beast" in str(m.ranged_need.get("why")), m.ranged_need


@test("the wait begins again: the beast gone clears the record; 3 days unjudged (or a reload back) resets its start")
def _():
    m = Memory()
    s = fort(FB, 1.2)
    run(s, m)
    assert m.line_beast
    gone = copy.deepcopy(s)
    gone["others_on_map"]["threats"] = []
    gone["others_on_map"]["threats_that_can_reach_dwarves"] = 0
    run(gone, m)
    assert not m.line_beast, m.line_beast
    m = Memory()
    run(s, m)
    s5 = later(s, 5)                 # not judged since (no cycles): no instant all-out
    props, notes = run(s5, m)
    assert not melee_at(props, s5), notes
    assert m.line_beast["stage"]["900"] == "hold"
    back = later(s, -1)              # a reload to an older save
    props, notes = run(back, m)
    assert not melee_at(props, back), notes


@test("a fight called off for its losses: the melee squads hold, all-out again only after 2 more days")
def _():
    m = Memory()
    s = fort(FB, 0.8)                # below fight_or_hide's own bar: the called-off mark stays
    run(s, m)
    from planner_core import abs_tick
    s2 = later(s, 3)
    m.called_off = {"900": abs_tick(s2) - 100}
    props, notes = run(s2, m)
    assert not melee_at(props, s2), notes
    s3 = later(s, 5.5)
    props, notes = run(s3, m)
    assert melee_at(props, s3), notes


@test("no_answer_stage: clean -> hold, then all_out; bad traits -> wait (pure)")
def _():
    from planner_core import abs_tick
    s = fort(FB, 1.2)
    now = abs_tick(s)
    assert PBP.no_answer_stage(s, Memory(), {}, FB, now)[0] == "hold"
    assert PBP.no_answer_stage(s, Memory(), {}, FB, now - 3 * TICKS_PER_DAY)[0] == "all_out"
    assert PBP.no_answer_stage(s, Memory(), {"beast_no_answer_days": 5}, FB, now - 3 * TICKS_PER_DAY)[0] == "hold"
    for bad in (WEBS, dict(FB, breath=["dust"]), dict(FB, fire_breather=True), dict(FB, flame_body=True)):
        assert PBP.no_answer_stage(s, Memory(), {}, bad, now - 30 * TICKS_PER_DAY)[0] == "wait", bad


# --- the shelter in a small fort -----------------------------------------------------

def shelter_fort(cands, cur):
    from test_k48_squad_orders import fort as kfort
    s = kfort()
    s["others_on_map"]["threats"] = [dict(FB)]
    s["shelter_plan"] = {"danger": True, "current": {"levels": cur}, "candidates": cands, "dangers": []}
    s["civ_alert_shelter"] = "ai"
    return s


def cand(z):
    return dict(CAND, z=z, d_threat=None, chokes=[])


@test("small fort: only the beast's next level is left: taken (never its own level)")
def _():
    from planner_shelter import _shelter_pick_rule
    s = shelter_fort([cand(156), cand(155)], [])
    props, notes = [], []
    _shelter_pick_rule(s, {}, props, notes, Memory())
    picks = [p for p in props if p.action.get("type") == "shelter_pick" and p.action.get("levels")]
    assert picks and 155 not in picks[0].action["levels"] and 156 in picks[0].action["levels"], \
        ([p.action for p in props], notes)


@test("small fort: no level but the beast's own: the shelter keeps its other levels, never the beast's")
def _():
    from planner_shelter import _shelter_pick_rule
    s = shelter_fort([cand(155)], [155, 160])
    props, notes = [], []
    _shelter_pick_rule(s, {}, props, notes, Memory())
    picks = [p for p in props if p.action.get("type") == "shelter_pick"]
    assert picks and picks[0].action.get("levels") == [160], ([p.action for p in props], notes)


# --- flame_body (Lua) ----------------------------------------------------------------

@test("flame_body_of: FIREIMMUNE_SUPER and a burning body only (a magma crab of flesh is not)")
def _():
    need_lua()
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute("local src = ...; local env = setmetatable({}, {__index = _G}); "
                      "assert(load(src, 'ai-threat-facts', 't', env))(); return env",
                      module_src("ai-threat-facts.lua"))
    f = env.flame_body_of
    sup = lua.table(FIREIMMUNE_SUPER=True)
    assert f(sup, "CREATURE_MAT:FORGOTTEN_BEAST_3:FIRE", 60001) is True
    assert f(sup, "INORGANIC:FLAME_X", None) is True
    assert f(sup, "CREATURE_MAT:FORGOTTEN_BEAST_9:BODY", 11000) is True      # a burning fixed temperature
    assert f(sup, "CREATURE_MAT:MAGMA_CRAB:SHELL", 60001) is False           # magma crab: ordinary tissue
    assert f(sup, None, None) is False                                       # no one body material
    assert f(lua.table(FIREIMMUNE=True), "CREATURE_MAT:X:FIRE", 60001) is False
    # flag_facts no longer says flame_body from the flag alone
    out = env.flag_facts(sup)
    assert out.flame_body is None and out.immune_fire is True


if __name__ == "__main__":
    finish()
