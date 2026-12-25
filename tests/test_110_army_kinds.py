"""(0.110 7.4) Squads with weapons of their own (brain/planner_squad_arms.py).

    python tests/test_110_army_kinds.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_squad_arms as SA  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_gear_arms import arms_truth  # noqa: E402
from planner_core import player_rules  # noqa: E402
import test_110_army_size as A  # noqa: E402
import test_1091_drafts as D  # noqa: E402

CFG = D.PLANNER_CONFIG
AXE, MACE, SPEAR = "ITEM_WEAPON_AXE_BATTLE", "ITEM_WEAPON_MACE", "ITEM_WEAPON_SPEAR"


def fort(steel=60, spare=None, arms=None, militarism=124):
    """Fort A with bars and every soldier fully dressed; `arms` {squad: {AXE: (n, sum)}}."""
    s = A.fort_a(militarism=militarism)
    mil = s["military"]
    n = mil["soldiers"]
    slot = {"given": n, "entries": n, "no_entry": 0}
    mil["gear"] = {"soldiers": n, "on_duty": n, "armed": n, "armored": n, "helmed": n, "shielded": n, "booted": n,
                   "gloved": n, "legged": n, "melee_given": n - 7, "ranged_armed": 7, "forges": 2, "squads": 8,
                   "squads_with_uniform": 8, "bars": {"STEEL": steel}, "crossbows_total": 11, "mode": True,
                   "kit": {k: dict(slot) for k in ("body", "helms", "boots", "gloves", "pants", "shields")},
                   "shields": dict(slot), "spare": {"weapons": 0},
                   "spare_weapons": dict({AXE: 0}, **(spare or {}))}
    base = {q["id"]: {"AXE": (q["members"], round(q["power"]["skill"] * q["members"]))} for q in mil["squads"]}
    for r in s["army"]["squads"]:
        rows = dict(base[r["id"]], **(arms or {}).get(r["id"], {}))
        r["arms"] = {k: {"n": v[0], "sum": v[1]} for k, v in rows.items() if v[1]}
    mil["uniform_templates"] = ["Melee, metal armor", "Crossbows, metal armor"]
    s["dwarves"].update(total=139, adults=135)                  # (an army of its size: none goes home)
    return s


def got(s, m=None, cfg_off=False):
    m = m or Memory()
    m.squads_made = list(A.MADE)
    CFG["gear_kinds_on"] = not cfg_off
    try:
        p = plan(s, m)[0]
    finally:
        CFG["gear_kinds_on"] = True
    return [x.action for x in p if x.rule in ("arms_kinds", "squad_kinds")], p


@test("run200's seven axe squads: the greenest gets maces, forged from idle bars, then handed over whole")
def _():
    a, _p = got(fort())
    assert a == [{"type": "work_order", "recipe": "metal_mace", "amount": 10, "material": "INORGANIC:STEEL"}], a
    a, _p = got(fort(spare={MACE: 10}))
    assert a == [{"type": "set_uniform_weapon", "squad_id": 211, "weapon": MACE, "kind": "mace"}], a
    s = fort(spare={MACE: 10})
    s["dwarves"].update(total=105, adults=101)                  # too big an army: 211 goes home first
    assert got(s)[0] == []
    assert got(fort(steel=15))[0] == [] and got(fort(), cfg_off=True)[0] == []
    s = fort(militarism=45)                                     # a quieter fort, big enough for its 69 soldiers
    s["dwarves"].update(total=294, adults=290)
    assert got(s)[0][0]["recipe"] == "metal_spear"
    s = fort()
    s["military"]["squads"] = s["military"]["squads"][:4]               # three melee squads: all axes
    assert got(s)[0] == []


@test("the soldiers' own arms on order too: only from plenty of bars")
def _():
    from planner_core import Proposal
    q, cfg = {"id": 211, "name": "x"}, dict(CFG)
    gear = {"forges": 1, "bars": {"STEEL": 25}}
    own = [Proposal("arms", {"type": "work_order", "recipe": "metal_battle_axe"}, "", 3)]
    s = fort()
    assert SA._order(s, cfg, gear, "mace", 10, q, "", []) and not SA._order(s, cfg, gear, "mace", 10, q, "", list(own))
    gear["bars"]["STEEL"] = 40
    assert SA._order(s, cfg, gear, "mace", 10, q, "", list(own))


@test("effects/army_7_4: seen when the squad's uniform has it and most hold one; the kinds counted")
def _():
    from effects import army_7_4 as E
    act = {"type": "set_uniform_weapon", "squad_id": 211, "weapon": MACE, "kind": "mace"}
    s, chk = fort(), E.EFFECTS[0]["check"]
    assert chk(None, s, act, {}) is False and chk(None, {}, act, {}) is None and E.MEASURES[0]["read"]({}) is None
    q = next(q for q in s["military"]["squads"] if q["id"] == 211)
    n = E.MEASURES[0]["read"](s)
    q["ai_uniform"] = "Melee, metal armor |weapon:" + MACE
    q["power"]["armed"] = 3
    assert chk(None, s, act, {}) is False and E.MEASURES[1]["read"](s) == 7
    q["power"]["armed"] = 10
    assert chk(None, s, act, {}) is True and E.MEASURES[0]["read"](s) == n + 1 and E.MEASURES[1]["read"](s) == 0


@test("a squad that knows the spear gets spears; no axe lord changes his weapon")
def _():
    a, _p = got(fort(spare={SPEAR: 10}, arms={213: {"SPEAR": (8, 400)}}))
    assert a == [{"type": "set_uniform_weapon", "squad_id": 213, "weapon": SPEAR, "kind": "spear"}], a
    s = fort(arms={i: {"AXE": (9, 200)} for i in A.MADE})
    assert got(s)[0] == []


@test("once it has them: the old rule leaves it its maces, its recruits get maces, the fort makes no axes for them")
def _():
    m = Memory()
    act = {"type": "set_uniform_weapon", "squad_id": 211, "weapon": MACE, "kind": "mace"}
    SA.book_kind(act, {"ok": True}, m, 1)

    def changed(spare=None, armed=10):
        s = fort(spare=spare)
        q = next(q for q in s["military"]["squads"] if q["id"] == 211)
        q["ai_uniform"] = "Melee, metal armor |weapon:" + MACE
        q["power"]["armed"] = armed
        s["military"]["gear"]["melee_given"] -= 10 - armed
        s["military"]["gear"]["armed"] -= 10 - armed
        return s
    a, p = got(changed({AXE: 20}), m)
    assert not a and not [x for x in p if x.action.get("type") == "set_uniform_weapon"], a
    _a, p = got(changed({AXE: 20}), m, cfg_off=True)
    assert [x.action["weapon"] for x in p if x.action.get("type") == "set_uniform_weapon"] == [AXE]
    s = changed(armed=8)
    a, _p = got(s, m)
    assert a and a[0]["recipe"] == "metal_mace" and a[0]["amount"] == 2, a
    s2 = changed(armed=8)                                       # filling off, a trim last week: replaced all the same
    s2["settings"]["fill_squads"] = False
    m.trimmed = {"5": D.abs_tick(s2) - D.DAY}
    a, _p = got(s2, m)
    m.trimmed = {}
    assert player_rules(s2)["fill_squads"] is False and a and a[0]["amount"] == 2, a
    squads = s["military"]["squads"]
    t = arms_truth(s, m, CFG, player_rules(s), {}, 105, squads, False)
    assert t["rows"]["weapons"]["empty"] == 0, t["rows"]["weapons"]
    assert SA.room_of(m, CFG, {"spare_weapons": {MACE: 5}}, squads[3]) == 3
    assert SA.room_of(m, CFG, {"spare_weapons": {MACE: 5}}, squads[2]) is None


if __name__ == "__main__":
    raise SystemExit(finish())
